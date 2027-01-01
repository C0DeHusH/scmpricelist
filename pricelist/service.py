"""Application operations shared by the HTTP endpoints."""
import copy
from . import changes as audit_log
import math
from datetime import date
from .catalog import REGIONS
from .engine import price,lp_code
from .comparison import compare
from .printing import pdf,highlight,print_stats,factorial_info,POSITIONS,arrange
from .catalog import upgrade,read_json

class ConflictError(Exception): pass

def require(ok,message):
    if not ok:raise ValueError(message)

def text(v,n):
    return isinstance(v,str) and len(v)<=n

def rates_ok(rates):
    require(isinstance(rates,list) and len(rates)==7 and all(type(r) in (int,float) and 0<r<=1 for r in rates),'Use seven numeric factors above 0 and up to 1.')

def logos_ok(logos,pages=True):
    if logos is None:return
    require(isinstance(logos,dict),'Invalid logo settings.')
    def pair(p,allowed):
        require(isinstance(p,dict) and set(p)<= {'muti','hondasoc'} and all(x in allowed for x in p.values()),'Invalid logo position.')
    if not pages:pair(logos,POSITIONS);return
    for key,p in logos.items():
        require(key=='default' or (key.isdigit() and 1<=int(key)<=500),'Invalid logo page.')
        pair(p,POSITIONS if key=='default' else (*POSITIONS,'default'))

def validate_row(row):
    require(isinstance(row,dict),'Invalid model.')
    require(all(text(row.get(k),1000) for k in ('model','code','remarks','promo')),'Model, code, remarks and promo must be text of up to 1,000 characters.')
    require(isinstance(row.get('inputs'),list) and len(row['inputs'])==5 and all(type(n) in (int,float) and math.isfinite(n) and abs(n)<1e9 for n in row['inputs']),'Enter five valid numeric internal inputs.')
    require(isinstance(row.get('f'),list) and len(row['f'])==7 and all(text(f,180) for f in row['f']),'Enter seven valid formulas.')
    require(type(row.get('cash')) is bool and type(row.get('nearest')) is bool,'Invalid installment options.')
    flags=row.get('highlight','auto')
    require(flags in ('auto','changed','new','push','none') or
            (isinstance(flags,list) and len(flags)<=4 and
             all(f in ('auto','changed','new','push') for f in flags) and
             len(flags)==len(set(flags))), 'Invalid highlight selection.')
    require(type(row.get('inactive',False)) is bool,'Invalid model status.')
    require(type(row.get('phase_out',False)) is bool,'Invalid phase-out tag.')
    require(type(row.get('omit',False)) is bool,'Invalid print inclusion.')

def validate_group(group):
    require(isinstance(group,dict),'Invalid brand list.')
    require(group.get('region') in REGIONS and text(group.get('brand'),100),'Unknown brand or region.')
    require(type(group.get('print_start',0)) is int and -1<=group.get('print_start',0)<=5000,'Invalid starting page.')
    rates_ok(group.get('rates'))
    require(type(group.get('page_limit')) is int and 0<=group['page_limit']<=100,'Enter 0–100 pages (0 = automatic).')
    labels=group.get('input_labels')
    require(isinstance(labels,list) and len(labels)==5 and all(text(s,60) and s.strip() for s in labels),'Enter an input name of 1–60 characters.')
    date.fromisoformat(group['date'])
    require(text(group.get('notes'),5000) and text(group.get('extra',''),5000),'Shorten the printed list notes.')
    logos_ok(group.get('logos'))
    require(isinstance(group.get('rows'),list) and len(group['rows'])<=500,'A brand list can contain up to 500 models.')
    values=[]
    for row in group['rows']:
        validate_row(row)
        try:values.append(price(row,group['rates']))
        except Exception as e:raise ValueError(row['model']+' — '+str(e)) from e
    return values

def validate(state):
    for r in REGIONS:
        s=state['settings'][r];v=s['decimals']
        if 'factor_date' in s:
            d=s['factor_date']
            require(isinstance(d,str) and len(d)==10 and date.fromisoformat(d).isoformat()==d,'Choose a valid Factorial date.')
        require(type(v) is int and 0<=v<=9,'Select 0–9 Factorial decimal places.')
        require(type(s.get('factorial_notes',False)) is bool,'Invalid Factorial note setting.')
        logos_ok(s.get('logos'),False)
    return [validate_group(group) for group in state['groups']]

def response(state,version):
    values=validate(state)
    data=state['groups']
    return dict(data=data,values=values,comparison=compare(data,values),version=version,settings=state['settings'],
        factorial={r:factorial_info([g for g in data if g['region']==r],state['settings'][r]['decimals'],state['settings'][r].get('factor_date')) for r in REGIONS},
        marks=[[highlight(r,v) for r,v in zip(g["rows"],vs)] for g,vs in zip(data,values)],
        print_stats=[print_stats(g) for g in data],
        audit=[[
            {'source_lp':row.get('source_lp'),'source_code':row.get('source_code'),
             'source_match':lp_code(row['source_lp'])==row['source_code'] if 'source_lp' in row and 'source_code' in row else None}
            for row in g['rows']] for g in data])

def group_at(data,index):
    require(type(index) is int and 0<=index<len(data),'Unknown brand list.')
    return data[index]

def group_update(old,new):
    require(isinstance(new,dict) and old['region']==new.get('region') and old['brand']==new.get('brand'),'Invalid list.')
    require(isinstance(new.get('rows'),list) and len(new['rows'])>=len(old['rows']),'Use Exclude from PDF to retain the model in history.')
    if len(new['rows'])>500:raise ValueError('A brand list can contain up to 500 models.')
    for i,row in enumerate(new['rows']):
        # Source audit metadata and comparison baseline cannot be altered by
        # a client save; new models never inherit source identifiers.
        require(isinstance(row,dict),'Invalid model.')
        for key in ('source_lp','source_code','source_row','baseline','section','created_in_app'):
            row.pop(key,None)
            if i<len(old['rows']) and key in old['rows'][i]:row[key]=old['rows'][i][key]
        if i>=len(old['rows']):
            row['baseline']=None
            row['created_in_app']=True
    # Page assignments are managed as a complete regional set.
    new.pop('print_start',None)
    if 'print_start' in old:new['print_start']=old['print_start']
    new.pop('_phase_pdf',None)
    return new

WRITES={'arrange','clear-archive','january','snapshot','restore','save','save-settings','logos','baseline'}
ACTIONS=WRITES|{'changes','live','review','versions','retrieve','edition','load','preview','plan','pdf','backup'}

def process(store,action,obj,actor='system'):
    if obj is None:obj={}
    require(isinstance(obj,dict),'Expected an object.')
    if action=='changes':return audit_log.search(store,obj)
    if action=='live':
        rates_ok(obj['rates'])
        rows=obj['rows']
        require(isinstance(rows,list) and 1<=len(rows)<=500,'Select up to 500 models.')
        results=[]
        for row in rows:
            try:
                validate_row(row)
                values=price(row,obj['rates'])
                results.append(dict(values=values,mark=highlight(row,values)))
            except (ValueError,ArithmeticError,SyntaxError) as e:
                results.append(dict(error=str(e)))
        return results
    if action=='preview':
        validate_row(obj['row']);rates_ok(obj['rates'])
        return price(obj['row'],obj['rates'])
    if action=='plan':
        validate_group(obj['group'])
        return print_stats(obj['group'])
    if action=='pdf':
        with store.transaction() as c:state,_=store.read_state(c)
        data=state['groups']
        index=obj.get('index',-1);region=obj.get('region','Mindanao')
        require(region in (*REGIONS,'Both'),'Unknown region.')
        groups=[g for g in data if g['region']==region or region=='Both']
        if index=='phase':return pdf(groups,phase=True)
        if index==-1:return pdf(groups,include_factorial=True,region=None if region=='Both' else region,region_settings=state['settings'])
        if index=='factorial':
            require(region in REGIONS,'Select one region for Factorial.')
            return pdf(groups,factorial_only=True,region=region,region_settings=state['settings'])
        g=group_at(data,index)
        require(g['region']==region,'Region mismatch.')
        return pdf([g])
    with store.transaction(write=action in WRITES) as c:
        state,version=store.read_state(c,write=action in WRITES)
        data=state['groups']
        if action=='versions':return store.versions(c)
        if action in ('retrieve','edition'):
            saved=store.retrieve(c,obj['id'])
            if action=='retrieve':return saved
            return pdf(saved['groups'],include_factorial=True,region_settings=saved['settings'])
        if action=='backup':return state
        if action=='load':return response(state,version)
        if obj.get('version')!=version:
            raise ConflictError('Prices changed in another session. Refresh the page before editing.')
        if action=='clear-archive':
            require(obj.get('confirm')=='CLEAR','Type CLEAR to remove all archived copies.')
            require(obj.get('ids')==[x['id'] for x in store.versions(c)],'The archive changed. Reopen it and try again.')
            store.clear_archive(c)
            return {'ok':True}
        if action=='snapshot':
            label=obj.get('label','')
            require(text(label,100) and label.strip(),'Enter a backup name.')
            return store.snapshot(c,state,version,label.strip(),True)
        if action=='review':
            g=group_update(group_at(data,obj['index']),obj['group'])
            values=validate_group(g)
            return dict(values=values,stats=print_stats(g),marks=[highlight(r,v) for r,v in zip(g['rows'],values)])
        before=copy.deepcopy(state)
        description={'logos':'Logo change','baseline':'New comparison','save-settings':'Factorial settings','restore':'Full restore'}.get(action,'List change')
        if action=='arrange':
            region=obj.get('region')
            require(region in REGIONS,'Unknown region.')
            local=[g for g in data if g['region']==region]
            starts=obj.get('starts')
            require(isinstance(starts,list) and len(starts)==len(local),'Provide all regional assignments.')
            blocks=[]
            for g,start in zip(local,starts):
                require(type(start) is int and -1<=start<=5000,'Invalid starting page.')
                g['print_start']=start
                blocks.append((g['brand'],[True]*print_stats(g)['pages'],start))
            arrange(blocks+[('Factorial',[True],0)])
            description=region+' print order'
        elif action=='january':
            require(obj.get('confirm')=='JANUARY','Confirm January replacement.')
            state=upgrade(read_json('original.json'))
            data=state['groups']
            description='January workbook replacement'
        elif action=='restore':
            state=store.retrieve(c,obj['id'])
            data=state['groups']
            require([(g['region'],g['brand']) for g in data]==[(g['region'],g['brand']) for g in before['groups']],'Backup lists differ.')
        elif action=='logos':
            require(obj['region'] in REGIONS and isinstance(obj['lists'],dict),'Invalid logo request.')
            for key,logos in obj['lists'].items():
                g=group_at(data,int(key));require(g['region']==obj['region'],'Region mismatch.')
                g['logos']=logos
        elif action=='baseline':
            g=group_at(data,obj['index'])
            for row in g['rows']:
                row['baseline']=[row['inputs'][0],*price(row,g['rates'])]
                row['highlight']='auto'
        elif action=='save':
            i=obj['index'];old=group_at(data,i);data[i]=group_update(old,obj['group'])
            changes=sum(a!=b for a,b in zip(old['rows'],data[i]['rows']))+len(data[i]['rows'])-len(old['rows'])
            description=old['region']+' · '+old['brand']+' · '+(str(changes)+' model(s) updated' if changes else 'List settings')
        elif action=='save-settings':
            require(obj.get('region') in REGIONS,'Unknown region.')
            state['settings'][obj['region']]=obj['settings']
        else:raise ValueError('Unknown operation.')
        if state==before:return response(state,version)
        out=response(state,version+1)
        store.snapshot(c,before,version,"Before "+description)
        audit_log.record(store,c,before,state,version+1,actor,action)
        store.save_state(c,state,version+1)
        return out
