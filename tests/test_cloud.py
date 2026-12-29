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
    def test_live_and_legacy_reset(self):
        self.login()
        s=self.call('load').json()
        g=s['data'][0]
        g['rows'][0]['inputs'][0]+=1000
        g['rows'][1]['inactive']=True
        live=self.call('live',dict(rows=g['rows'][:2],rates=g['rates'])).json()
        self.assertEqual(self.call('versions').json(),[])
        edited=self.call('save',dict(index=0,version=0,group=g)).json()
        self.assertEqual(live[0]['values'],edited['values'][0][0])
        self.assertTrue(edited['data'][0]['rows'][1]['inactive'])
        self.assertEqual(self.call('history',dict(index=0)).json()[0]['count'],49)
        reset=dict(index=0,scope='all',version=1,undo=False)
        self.call('reset-legacy',reset,400)
        reset['confirm']='CLEAR'
        self.assertEqual(self.call('reset-legacy',reset).json()['count'],1)
        self.assertFalse(self.call('history',dict(index=0)).json())
        self.assertEqual(self.call('backup').json()['groups'][0],g)
        self.assertEqual(len(self.call('versions').json()),1)
        g['rows'][0]['inputs'][0]+=500
        self.call('save',dict(index=0,version=1,group=g))
        info=self.call('legacy-info',dict(index=0)).json()
        self.assertEqual(info['items'][0]['count'],48)
        self.assertEqual(info['cleared'],1)
        reset.update(version=2,scope='brand',undo=True)
        self.call('reset-legacy',reset)
        self.assertEqual(len(self.call('history',dict(index=0)).json()),2)

    def test_save_fails_if_legacy_fails(self):
        from unittest.mock import patch
        self.login()
        before=self.call('backup').json()
        group=copy.deepcopy(before['groups'][0])
        group['rows'][0]['inputs'][0]+=1000
        with patch('pricelist.storage.Store.archive',side_effect=RuntimeError('test failure')):
            self.call('save',dict(index=0,version=0,group=group),503)
        self.assertEqual(self.call('backup').json(),before)
        self.assertEqual(self.call('versions').json(),[])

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
        self.assertEqual(self.client.get('/previous-pdf/Both').status_code,401)
        self.assertEqual(self.client.get('/pricelist/original.json').status_code,404)
        self.assertEqual(self.client.post('/login',json={'password':PW}).status_code,403)
        self.assertEqual(self.client.post('/login',json={'password':'bad'},headers=HEAD).status_code,401)
        self.login()
        self.assertIn('MC Price Manager',self.client.get('/').text)
        self.assertEqual(self.client.get('/assets/muti.jpg').status_code,200)
        self.assertEqual(self.client.get('/assets/hondasoc.jpg').status_code,200)
        self.assertTrue(self.client.get('/previous-pdf/Both').content.startswith(b'%PDF'))
        s=self.call('load').json()
        self.assertEqual(len(s['data']),14)
        self.assertEqual(sum(len(g['rows']) for g in s['data']),251)
        self.assertTrue(all(a['source_match'] for arr in s['audit'] for a in arr))
        self.assertEqual(sum(len(g['rows']) for g in s['data'] if g['region']=='Luzon'),108)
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
        hist=self.call('history',{'index':0}).json()
        self.assertEqual(len(hist),1);self.assertEqual(hist[0]['date'],old['date'])
        self.assertTrue(self.call('legacy',{'index':0,'id':hist[0]['id']}).content.startswith(b'%PDF'))
        self.call('legacy',{'index':1,'id':hist[0]['id']},400)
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
        self.assertEqual(len(self.call('history',{'index':0}).json()),3)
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
