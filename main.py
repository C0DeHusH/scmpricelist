"""Local, single-user price list editor. One data file for both regions."""
import history,copy
import threading,webbrowser,sys,secrets,shutil
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from printing import *
from catalog import load_catalog,REGIONS
from engine import lp_code
root=Path(__file__).resolve().parent
file=root/'prices.json'
token=secrets.token_urlsafe(24)
def load():return load_catalog(file)
def validate(state):
    results=[]
    for r in REGIONS:
        v=state['settings'][r]['decimals']
        if type(v)!=int or not 0<=v<=9:raise ValueError('Select 0–9 Factorial decimal places')
    for group in state['groups']:
        if group['region'] not in REGIONS:raise ValueError('Unknown region')
        if len(group['rates'])!=7 or not all(0<float(x)<=1 for x in group['rates']):raise ValueError('Use seven factors above 0 and up to 1')
        if type(group['page_limit'])!=int or not 0<=group['page_limit']<=100:raise ValueError('Enter 0–100 pages (0 = automatic)')
        if len(group['input_labels'])!=5 or any(not isinstance(s,str) or not s.strip() or len(s)>60 for s in group['input_labels']):raise ValueError('Enter an input name of 1–60 characters')
        date.fromisoformat(group['date'])
        values=[]
        for row in group['rows']:
            try:values.append(price(row,group['rates']))
            except Exception as e:raise ValueError(row['model']+' — '+str(e))
        results.append(values)
    return results

def response(state,version):
    values=validate(state)
    data=state['groups']
    return dict(data=data,values=values,version=version,settings=state['settings'],
        factorial={r:factorial_info([g for g in data if g['region']==r],state['settings'][r]['decimals']) for r in REGIONS},
        marks=[[highlight(r,v) for r,v in zip(g["rows"],vs)] for g,vs in zip(data,values)],
        print_stats=[print_stats(g) for g in data],
        audit=[[
            {'source_lp':row.get('source_lp'),'source_code':row.get('source_code'),
             'source_match':lp_code(row['source_lp'])==row['source_code'] if 'source_lp' in row and 'source_code' in row else None}
            for row in g['rows']] for g in data])

lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
    def reply(self,body,kind='application/json',status=200):
        self.send_response(status)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path==f'/{token}':
            return self.reply((root/'editor.html').read_bytes(),'text/html; charset=utf-8')
        for name in LOGOS:
            if self.path==f'/{token}/{name}.jpg':
                return self.reply((root/(name+'.jpg')).read_bytes(),'image/jpeg')
        return self.send_error(404)
    def do_POST(self):
        with lock:self.process_post()
    def process_post(self):
        if self.headers.get('X-Key')!=token or self.headers.get('Origin')!=origin:return self.send_error(403)
        try:
            obj=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            state=load()
            data=state['groups']
            if self.path=='/history':
                history.preserve_previous()
                out=history.entries(data[obj['index']])
            elif self.path=='/legacy':
                return self.reply(history.archived_pdf(data[obj['index']],obj['id']),'application/pdf')
            elif self.path=='/preview':out=price(obj['row'],obj['rates'])
            elif self.path=='/plan':
                out=print_stats(obj['group'])
            elif self.path=='/pdf':
                request={'index':obj,'region':'Mindanao'} if isinstance(obj,int) else obj
                index=request.get('index',-1)
                region=request.get('region','Mindanao')
                if region not in REGIONS and region!='Both':raise ValueError('Unknown region')
                groups=[g for g in data if g['region']==region or region=='Both']
                if index==-1:content=pdf(groups,include_factorial=True,region=None if region=='Both' else region,region_settings=state['settings'])
                elif index=='factorial':content=pdf(groups,factorial_only=True,region=region,region_settings=state['settings'])
                elif type(index)==int and 0<=index<len(data) and data[index]['region']==region:content=pdf([data[index]])
                else:raise ValueError('Unknown print selection')
                return self.reply(content,'application/pdf')
            elif self.path in ('/load','/save','/save-settings','/logos','/baseline'):
                if self.path!='/load':
                    if obj['version']!=server.version:raise ValueError('Prices changed in another tab. Reload before editing.')
                    before=copy.deepcopy(data)
                    if self.path=='/logos':
                        for key,logos in obj['lists'].items():
                            g=data[int(key)]
                            if g['region']!=obj['region']:raise ValueError('Region mismatch')
                            g['logos']=logos
                    elif self.path=='/baseline':
                        g=data[obj['index']]
                        for row in g['rows']:
                            row['baseline']=[row['inputs'][0],*price(row,g['rates'])]
                            row['highlight']='auto'
                    elif self.path=='/save':
                        old=data[obj['index']]
                        new=obj['group']
                        if old['region']!=new['region'] or old['brand']!=new['brand']:raise ValueError('Invalid list')
                        for row in new['rows'][len(old['rows']):]:row['baseline']=None
                        data[obj['index']]=new
                    else:
                        state['settings'][obj['region']]=obj['settings']
                out=response(state,server.version)
                if self.path!='/load':
                    tmp=file.with_suffix('.tmp')
                    tmp.write_text(json.dumps(state,indent=1),'utf8')
                    history.preserve_previous()
                    for last,updated in zip(before,data):
                        if last!=updated:
                            note={'/logos':'Logo placement updated','/baseline':'New comparison started'}.get(self.path,history.reason(last,updated))
                            history.snapshot(last,note)
                    if file.exists():shutil.copyfile(file,root/'previous.json')
                    history.ARCHIVE.mkdir(exist_ok=True)
                    (history.ARCHIVE/'.migrated').touch()
                    tmp.replace(file)
                    server.version+=1
                    out['version']=server.version
            else:return self.send_error(404)
            self.reply(json.dumps(out).encode())
        except Exception as e:self.reply(json.dumps(str(e)).encode(),status=400)
if __name__=='__main__':
    validate(load())
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.version=0
    origin='http://127.0.0.1:'+str(server.server_port)
    url=origin+'/'+token
    print('Open',url,'\nKeep this window open. Press Ctrl+C to quit.',flush=True)
    if '--test' not in sys.argv:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
