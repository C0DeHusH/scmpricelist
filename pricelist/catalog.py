"""Catalog upgrades, promo period separation, and print settings."""
import re,json
from pathlib import Path
BASE=Path(__file__).resolve().parent
REGIONS=('Mindanao','Luzon')
ALIASES=['SRP','SUPPORT','C','D','E']
LABELS={
 'Honda':['SRP','Support','Freight + TPL','LTO','Other'],
 'Kawasaki':['SRP','Promo','TPL','LTO','Discount by OP'],
 'Suzuki':['SRP','Support','TPL','LTO','Discount by OP'],
 'Skygo':['SRP','Promo','TPL','LTO','SP disc by OP'],
 'Yamaha':['SRP','Promo','Other','TPL','LTO'],
 'Yamaha Push Model':['SRP','Promo','Cost','TPL','LTO'],
 'Suzuki Push Model':['SRP','Promo','Cost','TPL','LTO'],
 'Bajaj':['SRP','Promo','TPL / other charge','LTO / other charge','Other']
}
MON=r'(?:JAN(?:UARY)?|FEB(?:RUARY)?|MAR(?:CH)?|APR(?:IL)?|MAY|JUN(?:E)?|JUL(?:Y)?|AUG(?:UST)?|SEP(?:T(?:EMBER)?)?|OCT(?:OBER)?|NOV(?:EMBER)?|DEC(?:EMBER)?)'
PERIOD=re.compile(r'\b'+MON+r'(?:\s*\.?\s*(?:\d{1,4})?\s*[-–]\s*'+MON+r'\.?\s*(?:\d{1,4})?|\.?\s*\d{2,4})\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|UNTIL\s+SUPPL(?:Y|IES)\s+LASTS?',re.I)
# "UNTIL" should stay with the period, as should explicit promo text until
# the source's closing parenthesis or field divider.
def split_promo(row,group):
    if 'promo' in row:return
    promos=[]
    def remove(m):
        s=m.group(0).strip('() ')
        if re.search(r'\b(?:PROMO|PRO)\b',s,re.I) and PERIOD.search(s):
            promos.append(re.sub(r'^\s*(?:PROMO|PRO)\s*:?\s*','',s,flags=re.I).strip().rstrip(':'))
            return ''
        return m.group(0)
    code=re.sub(r'\([^()]*\)',remove,row.get('code',''))
    chunks=code.split(' / ')
    new=[]
    for part in chunks:
        if re.search(r'\b(?:PROMO|PRO)\b',part,re.I) and PERIOD.search(part):
            hit=re.search(r'\(?\s*(?:PROMO|PRO)\s*:?\s*',part,re.I)
            prefix=part[:hit.start()].strip()
            promos.append(part[hit.end():].strip('() '))
            if prefix:new.append(prefix)
        elif part.strip():new.append(part.strip())
    row['code']=' / '.join(new)
    remarks=[]
    for part in row.get('remarks','').split(' / '):
        if PERIOD.search(part) and re.search(r'PROMO|UNTIL',part,re.I):
            promos.append(re.sub(r'^\s*(?:PROMO|PRO)\s*:?\s*','',part,flags=re.I).strip())
        elif part:remarks.append(part)
    row['remarks']=' / '.join(remarks)
    if not promos and 'Promo: Until Supply Last' in group.get('notes',''):
        promos.append('Until Supply Last')
    row['promo']=' / '.join(dict.fromkeys(s for s in promos if s))

def defaults(g):
    g.setdefault('region','Mindanao')
    labels=LABELS.get(g['brand'],ALIASES).copy()
    if g['region']=='Luzon' and g['brand']=='Yamaha':
        labels=['SRP','Promo','TPL','LTO','Other']
    g.setdefault('input_labels',labels)
    g.setdefault('page_limit',0)
    for r in g['rows']:split_promo(r,g)
    return g

def read_json(name):return json.loads((BASE/name).read_text('utf8'))

def upgrade(raw):
    if isinstance(raw,list):
        state={'groups':raw,'settings':{}}
    else:state=raw
    groups=state['groups']
    if not any(g.get('region')=='Luzon' for g in groups):
        groups.extend(read_json('luzon.json'))
    original=read_json('original.json')
    for g in groups:
        if g.get('region','Mindanao')=='Mindanao':
            ref=next((x for x in original if x['brand']==g['brand']),None)
            if ref:
                for row in g['rows']:
                    if 'source_lp' in row or row.get('created_in_app') or row.get('baseline','missing') is None:continue
                    hits=[r for r in ref['rows'] if r['model']==row['model'] and r['code']==row['code']]
                    if len(hits)==1:
                        for key in ('source_row','source_lp','source_code'):row[key]=hits[0][key]
        defaults(g)
    from .engine import price
    sources={(region,g['brand'],row['source_row']):[row['inputs'][0],*price(row,g['rates'])]
             for region,name in zip(REGIONS,['original.json','luzon.json'])
             for g in read_json(name) for row in g['rows']} if any('baseline' not in row for g in groups for row in g['rows']) else {}
    for g in groups:
        g.setdefault('logos',{'default':{'muti':'top-right','hondasoc':'top-right' if g['region']=='Mindanao' and g['brand']=='Honda' else 'hidden'}})
        for row in g['rows']:
            if g['brand'].endswith(' Push Model') and 'highlight' not in row and row.get('baseline',True) is not None:
                row['highlight']='push'
            if 'baseline' not in row:
                ref=sources.get((g['region'],g['brand'],row.get('source_row')))
                row['baseline']=ref if ref else [row['inputs'][0],*price(row,g['rates'])]
    settings=state.setdefault('settings',{})
    for region in REGIONS:
        s=settings.setdefault(region,{})
        s.setdefault('decimals',9)
        s.setdefault('factorial_notes',False)
    return state

def load_catalog(file):
    return upgrade(json.loads(file.read_text('utf8')) if file.exists() else read_json('original.json'))
