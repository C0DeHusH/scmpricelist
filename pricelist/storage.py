"""Shared, transactional storage. Postgres on Vercel; explicit SQLite for local runs."""
import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from .catalog import upgrade,read_json

def dump(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))

class SetupError(Exception): pass
class StorageError(Exception): pass

class Store:
    def __init__(self,url='',local=''):
        self.pg=bool(url)
        self.url=url
        self.local=local
        self.ready=False
        self.lock=threading.Lock()

    def connect(self):
        if self.pg:
            import psycopg
            return psycopg.connect(self.url,connect_timeout=10)
        return sqlite3.connect(self.local,timeout=20)

    def execute(self,c,sql,args=()):
        return c.execute(sql if self.pg else sql.replace('%s','?'),args)

    @contextmanager
    def transaction(self,write=False,initial=False):
        if not initial:self.initialize()
        conn=None
        try:
            conn=self.connect()
            if not self.pg:
                conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield conn
            conn.commit()
        except Exception:
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:conn.close()

    def initialize(self):
        if self.ready:return
        with self.lock:
            if self.ready:return
            with self.transaction(write=True,initial=True) as c:
                if self.pg:
                    # Prevent simultaneous cold starts racing to create tables.
                    c.execute('SELECT pg_advisory_xact_lock(604772109)')
                c.execute('CREATE TABLE IF NOT EXISTS scm_price_state (id INTEGER PRIMARY KEY, version BIGINT NOT NULL, payload TEXT NOT NULL)')
                c.execute('CREATE TABLE IF NOT EXISTS scm_price_versions (id TEXT PRIMARY KEY, meta TEXT NOT NULL, payload TEXT NOT NULL)')
                c.execute('CREATE TABLE IF NOT EXISTS scm_legacy_cleared (id TEXT PRIMARY KEY)')
                binary='BYTEA' if self.pg else 'BLOB'
                c.execute(f'CREATE TABLE IF NOT EXISTS scm_price_history (id TEXT PRIMARY KEY, region TEXT NOT NULL, brand TEXT NOT NULL, meta TEXT NOT NULL, payload TEXT NOT NULL, document {binary})')
                c.execute('CREATE INDEX IF NOT EXISTS scm_history_brand ON scm_price_history (region, brand, id)')
                c.execute('CREATE TABLE IF NOT EXISTS scm_login_attempts (client TEXT PRIMARY KEY, attempts INTEGER NOT NULL, expires BIGINT NOT NULL)')
                if not c.execute('SELECT id FROM scm_price_state WHERE id=1').fetchone():
                    seed=upgrade(read_json('original.json'))
                    self.execute(c,'INSERT INTO scm_price_state (id,version,payload) VALUES (1,0,%s) ON CONFLICT (id) DO NOTHING',(dump(seed),))
            self.ready=True

    def read_state(self,c,write=False):
        sql='SELECT version,payload FROM scm_price_state WHERE id=1'
        if self.pg and write:sql+=' FOR UPDATE'
        version,payload=c.execute(sql).fetchone()
        return upgrade(json.loads(payload)),int(version)

    def save_state(self,c,state,version):
        self.execute(c,'UPDATE scm_price_state SET payload=%s,version=%s WHERE id=1',(dump(state),version))

    def archive(self,c,g,meta,document):
        self.execute(c,'INSERT INTO scm_price_history (id,region,brand,meta,payload,document) VALUES (%s,%s,%s,%s,%s,%s)',
                     (meta['id'],g['region'],g['brand'],dump(meta),dump(g),document))

    def history(self,c,g):
        cur=self.execute(c,'SELECT meta FROM scm_price_history WHERE region=%s AND brand=%s AND id NOT IN (SELECT id FROM scm_legacy_cleared) ORDER BY id DESC',(g['region'],g['brand']))
        return [json.loads(row[0]) for row in cur.fetchall()]

    def legacy_scope(self,c,g):
        where=' WHERE region=%s AND brand=%s' if g else ''
        args=(g['region'],g['brand']) if g else ()
        return 'SELECT id FROM scm_price_history'+where,args

    def legacy_count(self,c,g):
        query,args=self.legacy_scope(c,g)
        return self.execute(c,'SELECT COUNT(*) FROM scm_legacy_cleared WHERE id IN ('+query+')',args).fetchone()[0]

    def reset_legacy(self,c,g,undo):
        query,args=self.legacy_scope(c,g)
        if undo:
            sql='DELETE FROM scm_legacy_cleared WHERE id IN ('+query+')'
        else:
            sql='INSERT INTO scm_legacy_cleared (id) SELECT id FROM ('+query+') AS h WHERE id NOT IN (SELECT id FROM scm_legacy_cleared)'
        return self.execute(c,sql,args).rowcount

    def archived_pdf(self,c,g,tag):
        row=self.execute(c,'SELECT document FROM scm_price_history WHERE region=%s AND brand=%s AND id=%s',(g['region'],g['brand'],tag)).fetchone()
        if not row or row[0] is None:raise ValueError('This archived PDF is unavailable.')
        return bytes(row[0])

    def snapshot(self,c,state,version,label,manual=False):
        from .history import PH,datetime,uuid
        now=datetime.now(PH)
        tag=now.strftime('%Y%m%d%H%M%S%f')+'_'+uuid.uuid4().hex
        meta=dict(id=tag,version=version,stamp=now.strftime('%d %b %Y · %H:%M:%S'),
                  label=label,manual=manual,count=sum(len(g['rows']) for g in state['groups']))
        self.execute(c,'INSERT INTO scm_price_versions (id,meta,payload) VALUES (%s,%s,%s)',(tag,dump(meta),dump(state)))
        return meta

    def versions(self,c):
        return [json.loads(x[0]) for x in c.execute('SELECT meta FROM scm_price_versions ORDER BY id DESC').fetchall()]

    def retrieve(self,c,tag):
        row=self.execute(c,'SELECT payload FROM scm_price_versions WHERE id=%s',(tag,)).fetchone()
        if not row:raise ValueError('Backup not found.')
        return json.loads(row[0])

    def login_attempt(self,key):
        now=int(time.time())
        with self.transaction(write=True) as c:
            self.execute(c,'DELETE FROM scm_login_attempts WHERE expires<=%s',(now,))
            # Atomic even when simultaneous requests go to separate functions.
            row=self.execute(c,'INSERT INTO scm_login_attempts (client,attempts,expires) VALUES (%s,1,%s) ON CONFLICT (client) DO UPDATE SET attempts=scm_login_attempts.attempts+1 RETURNING attempts',(key,now+600)).fetchone()
            return row[0]<=10

    def clear_attempts(self,key):
        with self.transaction(write=True) as c:
            self.execute(c,'DELETE FROM scm_login_attempts WHERE client=%s',(key,))

def cloud():
    return bool(os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV'))

@lru_cache(maxsize=4)
def get_store_for(url,local,deployed):
    if url:
        if not url.startswith(('postgresql://','postgres://')):
            raise SetupError('DATABASE_URL must be a PostgreSQL connection string.')
        return Store(url=url)
    if local and not deployed:
        return Store(local=str(Path(local).expanduser().resolve()))
    raise SetupError('Connect a PostgreSQL database and set DATABASE_URL in the project environment.')

def get_store():
    return get_store_for(os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL') or '',os.environ.get('SCM_LOCAL_DB',''),cloud())
