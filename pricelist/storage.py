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
                c.execute('''CREATE TABLE IF NOT EXISTS scm_price_changes (
                    version BIGINT NOT NULL, seq INTEGER NOT NULL, region TEXT NOT NULL,
                    brand TEXT NOT NULL, lookup TEXT NOT NULL, has_price INTEGER NOT NULL,
                    has_dp INTEGER NOT NULL, has_monthly INTEGER NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY(version,seq))''')
                c.execute('CREATE TABLE IF NOT EXISTS scm_staff (name TEXT PRIMARY KEY,role TEXT NOT NULL,token TEXT NOT NULL,salt TEXT NOT NULL,digest TEXT NOT NULL)')
                c.execute('CREATE TABLE IF NOT EXISTS scm_login_attempts (client TEXT PRIMARY KEY, attempts INTEGER NOT NULL, expires BIGINT NOT NULL)')
                c.execute('CREATE TABLE IF NOT EXISTS scm_catalog_imports (edition TEXT PRIMARY KEY)')
                self.install_january(c)
            self.ready=True

    def install_january(self,c):
        """Replace both lists once, including databases initialized by earlier releases."""
        edition='2027-01-mindanao-luzon-refresh'
        if self.execute(c,'SELECT edition FROM scm_catalog_imports WHERE edition=%s',(edition,)).fetchone():
            return
        from .service import validate
        from .changes import record
        catalog=upgrade(read_json('original.json'))
        counts=[sum(len(g['rows']) for g in catalog['groups'] if g['region']==r)
                for r in ('Mindanao','Luzon')]
        if counts != [141,106]:
            raise SetupError('Incomplete January workbook data.')
        validate(catalog)
        if c.execute('SELECT id FROM scm_price_state WHERE id=1').fetchone():
            prior,version=self.read_state(c,write=True)
            # Keep the user's display choices, never old prices or payment factors.
            catalog['settings']=prior['settings']
            by_brand={(g['region'],g['brand']):g for g in prior['groups']}
            for group in catalog['groups']:
                old=by_brand.get((group['region'],group['brand']),{})
                if 'logos' in old:group['logos']=old['logos']
            if prior != catalog:
                self.snapshot(c,prior,version,'Before January workbook refresh')
                record(self,c,prior,catalog,version+1,'System','january')
                self.save_state(c,catalog,version+1)
        else:
            self.execute(c,'INSERT INTO scm_price_state (id,version,payload) VALUES (1,0,%s)',(dump(catalog),))
        # The import, snapshot and marker commit or roll back together.
        self.execute(c,'INSERT INTO scm_catalog_imports (edition) VALUES (%s)',(edition,))

    def read_state(self,c,write=False):
        sql='SELECT version,payload FROM scm_price_state WHERE id=1'
        if self.pg and write:sql+=' FOR UPDATE'
        version,payload=c.execute(sql).fetchone()
        return upgrade(json.loads(payload)),int(version)

    def save_state(self,c,state,version):
        self.execute(c,'UPDATE scm_price_state SET payload=%s,version=%s WHERE id=1',(dump(state),version))

    def clear_archive(self,c):
        c.execute('DELETE FROM scm_price_versions')
        # Include retired tables when upgrading an older installation.
        for table in ('scm_price_history','scm_legacy_cleared'):
            sql="SELECT to_regclass(%s)" if self.pg else "SELECT name FROM sqlite_master WHERE type='table' AND name=%s"
            found=self.execute(c,sql,(table,)).fetchone()
            if found and found[0]:c.execute('DELETE FROM '+table)

    def snapshot(self,c,state,version,label,manual=False):
        from datetime import datetime,timezone,timedelta
        import uuid
        PH=timezone(timedelta(hours=8))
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
