"""Offline deployment smoke test via ASGI, durable SQLite used in place of Postgres."""
import copy
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from app import app
from pricelist.storage import get_store_for

PW='TEST-only-passphrase'
SECRET='test-session-key-do-not-use-in-production-123'
HEAD={'Origin':'http://testserver','X-SCM-Request':'1'}

class WebFlow(unittest.TestCase):
    def test_price_history(self):
        self.login()
        self.assertEqual(self.call('changes').json()['items'],[])
        group=self.call('load').json()['data'][0]
        row=group['rows'][0]
        row['inputs'][0]+=100
        row['f'][5]='4200'
        body=dict(index=0,group=group,version=0,actor='untrusted')
        self.call('save',body)
        self.call('save',body,409)
        record,=self.call('changes',dict(q='beat',kind='dp',region='Mindanao')).json()['items']
        self.assertEqual(record['actor'],'admin')
        self.assertIn(['DP 1','dp',5000,4200],record['diffs'])
        self.assertIn(['SRP','price',72400,72500],record['diffs'])
        self.assertEqual(len([d for d in record['diffs'] if d[1]=='monthly']),14)
        self.assertEqual(self.call('changes',dict(region='Luzon')).json()['items'],[])
        self.call('baseline',dict(index=0,version=1))
        self.assertEqual(len(self.call('changes').json()['items']),1)
        first=self.call('versions').json()[-1]['id']
        self.call('restore',dict(version=2,id=first))
        self.assertIn(['DP 1','dp',4200,5000],self.call('changes').json()['items'][0]['diffs'])
        ids=[x['id'] for x in self.call('versions').json()]
        self.call('clear-archive',dict(confirm='CLEAR',version=3,ids=ids))
        self.assertEqual(len(self.call('changes').json()['items']),2)

    def test_january_import_once(self):
        import sqlite3,json
        from pricelist.catalog import upgrade,read_json
        previous=upgrade(read_json('original.json'))
        honda=previous['groups'][8]['rows']
        honda[0]['inputs'][1]=3000
        honda.extend(copy.deepcopy(honda[:2]))
        path=os.environ['SCM_LOCAL_DB']
        with sqlite3.connect(path) as c:
            c.execute('CREATE TABLE scm_price_state (id INTEGER PRIMARY KEY,version BIGINT NOT NULL,payload TEXT NOT NULL)')
            c.execute('INSERT INTO scm_price_state VALUES (1,11,?)',(json.dumps(previous),))
        self.login()
        result=self.call('load').json()
        self.assertEqual(result['version'],12)
        self.assertEqual(len(result['data'][8]['rows']),35)
        self.assertEqual(result['values'][8][0][0],76150)
        self.assertEqual(result['data'],upgrade(read_json('original.json'))['groups'])
        backup,=self.call('versions').json()
        self.assertEqual(self.call('retrieve',{'id':backup['id']}).json(),previous)
        group=result['data'][8]
        group['rows'][0]['f'][5]='1800'
        self.call('save',dict(index=8,version=12,group=group))
        get_store_for.cache_clear()
        self.assertEqual(self.call('load').json()['values'][8][0][6],1800)

    def test_permissions(self):
        self.login()
        u=dict(name='test_staff',password=PW,role='viewer',create=True)
        self.call('staff',u)
        admin=self.client
        with TestClient(app) as client:
            def signin():
                self.assertEqual(client.post('/login',json=u,headers=HEAD).status_code,200)
            signin()
            self.client=client
            self.assertEqual(self.call('load').json()['role'],'viewer')
            self.call('pdf',{'region':'Mindanao'})
            for action in ('clear-archive','save','staff','versions','backup','restore','january'):
                self.call(action,{},403)
            self.client=admin
            self.call('staff',dict(name=u['name'],role='editor'))
            self.client=client
            self.call('load',expected=401)
            signin()
            self.call('snapshot',dict(version=0,label='Staff'))
            self.call('staff',{},403)
            self.call('clear-archive',{},403)
            self.client=admin
            self.call('staff',dict(name=u['name'],role='disabled'))
            self.assertEqual(client.post('/api/load',headers=HEAD).status_code,401)
            self.assertEqual(client.post('/login',headers=HEAD,json=u).status_code,401)

    def test_downpayments_and_clear(self):
        self.login()
        state=self.call('load').json()
        group=state['data'][0]
        row=group['rows'][0]
        row['f'][5:]=['999999','20000']
        self.call('save',dict(version=0,index=0,group=group),400)
        row['f'][5]='3500'
        saved=self.call('save',dict(version=0,index=0,group=group)).json()
        self.assertEqual(saved['values'][0][0][6],3500)
        self.assertEqual(saved['values'][0][0][14],20000)
        for k in (7,15):self.assertNotEqual(saved['values'][0][0][k],state['values'][0][0][k])
        reset=self.call('january',dict(version=1,confirm='JANUARY')).json()
        self.assertEqual(reset['values'],state['values'])
        clear=dict(version=2,confirm='CLEAR',ids=[])
        self.call('clear-archive',clear,400)
        clear['ids']=[x['id'] for x in self.call('versions').json()]
        self.call('clear-archive',clear)
        self.assertEqual(self.call('versions').json(),[])
        self.assertEqual(self.call('load').json()['values'],state['values'])

    def test_archive_and_batch(self):
        self.login()
        original=self.call('backup').json()
        tag=self.call('snapshot',dict(version=0,label='Before revisions')).json()['id']
        group=copy.deepcopy(original['groups'][0])
        for row in group['rows'][:2]:
            row['inputs'][0]+=500
        data=dict(version=0,index=0,group=group)
        preview=self.call('review',data).json()
        self.assertEqual(original,self.call('backup').json())
        self.assertEqual(preview['values'],self.call('save',data).json()['values'][0])
        self.call('restore',dict(version=0,id=tag),409)
        for row in group['rows']:
            row['inactive']=True
        data['version']=1
        self.assertEqual(self.call('save',data).json()['print_stats'][0]['pages'],0)
        self.call('pdf',dict(index=0,region='Mindanao'),400)
        self.assertTrue(self.call('edition',dict(id=tag)).content.startswith(b'%PDF'))
        self.call('restore',dict(version=2,id=tag))
        self.assertEqual(original,self.call('backup').json())
        backups=self.call('versions').json()
        self.assertEqual(len(backups),4)
        self.assertEqual(self.call('retrieve',dict(id=backups[0]['id'])).json()['groups'][0],group)

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for k in ('VERCEL','VERCEL_ENV','DATABASE_URL','POSTGRES_URL'):
            os.environ.pop(k,None)
        os.environ.update(SCM_LOCAL_DB=str(Path(self.tmp.name)/'state.sqlite3'),SCM_ADMIN_PASSWORD=PW,SCM_SESSION_SECRET=SECRET)
        get_store_for.cache_clear()
        self.client=TestClient(app)
        self.addCleanup(self.client.close)

    def call(self,action,obj=None,expected=200):
        r=self.client.post('/api/'+action,json=obj,headers=HEAD)
        self.assertEqual(r.status_code,expected,r.text[:300] if r.status_code!=expected else '')
        return r

    def login(self):
        r=self.client.post('/login',json={'password':PW},headers=HEAD)
        self.assertEqual(r.status_code,200,r.text)

    def test_workflow_and_restart(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertIn('Sign in',self.client.get('/').text)
        self.call('load',expected=401)
        self.assertEqual(self.client.get('/assets/muti.jpg').status_code,401)
        self.assertEqual(self.client.get('/pricelist/original.json').status_code,404)
        self.assertEqual(self.client.post('/login',json={'password':PW}).status_code,403)
        self.assertEqual(self.client.post('/login',json={'password':'bad'},headers=HEAD).status_code,401)
        self.login()
        self.assertIn('Motorcycle Pricing Management System',self.client.get('/').text)
        self.assertEqual(self.client.get('/assets/muti.jpg').status_code,200)
        self.assertEqual(self.client.get('/assets/hondasoc.jpg').status_code,200)
        s=self.call('load').json()
        self.assertEqual(len(s['data']),14)
        self.assertEqual(sum(len(g['rows']) for g in s['data']),247)
        self.assertTrue(all(a['source_match'] for arr in s['audit'] for a in arr))
        self.assertEqual(sum(len(g['rows']) for g in s['data'] if g['region']=='Luzon'),106)
        for region in ('Mindanao','Luzon','Both'):
            content=self.call('pdf',{'region':region}).content
            self.assertTrue(content.startswith(b'%PDF'))
            self.assertIn(b'/MediaBox [0 0 936 612]',content)
        fac=self.call('pdf',{'region':'Luzon','index':'factorial'}).content
        self.assertTrue(fac.startswith(b'%PDF'))
        g=copy.deepcopy(s['data'][0]);old=copy.deepcopy(g)
        self.assertEqual(self.call('preview',{'row':g['rows'][0],'rates':g['rates']}).json(),s['values'][0][0])
        g['date']='2027-02-01';g['rows'][0]['inputs'][0]+=1000
        g['page_limit']=2;g['input_labels'][1]='Promo support'
        g['rows'][0]['promo']='January 2027';g['rows'][0]['remarks']='New terms'
        model=copy.deepcopy(g['rows'][0]);model['model']='TEST NEW MODEL';g['rows'].append(model)
        self.call('plan',{'group':g})
        newer=self.call('save',{'index':0,'group':g,'version':s['version']}).json()
        self.assertEqual(newer['version'],1)
        self.assertEqual(newer['data'][0]['date'],'2027-02-01')
        self.assertEqual(newer['marks'][0][0],'changed')
        self.assertEqual(newer['marks'][0][-1],'new')
        self.assertEqual(newer['audit'][0][-1]['source_match'],None)
        self.assertLessEqual(newer['print_stats'][0]['pages'],2)
        self.assertEqual(newer['data'][8]['date'],s['data'][8]['date'])
        self.call('save',{'index':0,'group':old,'version':0},409)
        s2=self.call('save-settings',{'region':'Mindanao','settings':{'decimals':3,'factorial_notes':False,'logos':{'muti':'top-left','hondasoc':'hidden'}},'version':newer['version']}).json()
        self.assertEqual(s2['settings']['Mindanao']['decimals'],3)
        self.assertEqual(s2['settings']['Luzon']['decimals'],9)
        s3=self.call('logos',{'region':'Mindanao','version':s2['version'],'lists':{'0':{'default':{'muti':'hidden','hondasoc':'hidden'}}}}).json()
        self.assertEqual(s3['data'][0]['logos']['default']['muti'],'hidden')
        self.call('baseline',{'version':s3['version'],'index':0})
        self.assertTrue(self.call('backup').json()['groups'][0]['rows'][-1]['model']=='TEST NEW MODEL')
        # A new process/instance sees the same saved data and history, and old
        # revision tokens cannot overwrite it.
        get_store_for.cache_clear()
        saved=self.call('load').json()
        self.assertEqual(saved['version'],4)
        self.assertEqual(saved['data'][0]['date'],'2027-02-01')
        self.assertEqual(self.client.post('/logout',headers=HEAD).status_code,200)
        self.call('load',expected=401)

    def test_production_no_local_fallback(self):
        os.environ['VERCEL']='1'
        self.assertEqual(self.client.get('/').status_code,503)
        self.assertIn('Deployment setup required',self.client.get('/').text)
        self.assertEqual(self.client.get('/assets/muti.jpg').status_code,503)

    def test_password_rotation(self):
        self.login()
        os.environ['SCM_ADMIN_PASSWORD']='new-long-test-password'
        self.call('load',expected=401)

if __name__=='__main__':
    unittest.main()
