"""Local, append-only snapshots of the previous price lists."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,re,uuid
from printing import pdf
from catalog import load_catalog
BASE=Path(__file__).resolve().parent
ARCHIVE=BASE/'Legacy'
PH=timezone(timedelta(hours=8))
def folder(g):
    return ARCHIVE/g['region']/re.sub('[^A-Za-z0-9_-]+','_',g['brand'])
def snapshot(g,reason,stamp=None):
    stamp=stamp or datetime.now(PH)
    path=folder(g)
    path.mkdir(exist_ok=True,parents=True)
    tag=stamp.strftime('%Y%m%d_%H%M%S_%f')+'_'+uuid.uuid4().hex[:8]
    dest=path/(tag+'.zip')
    temp=dest.with_suffix('.tmp')
    printable=sum(not r.get('omit') for r in g['rows'])
    meta=dict(id=tag,reason=reason,stamp=stamp.strftime('%d %b %Y · %H:%M:%S'),date=g['date'],count=printable)
    with ZipFile(temp,'x',ZIP_DEFLATED) as z:
        z.writestr('version.json',json.dumps(meta))
        z.writestr('brand.json',json.dumps(g,indent=2))
        if printable:z.writestr('price-list.pdf',pdf([g]))
    temp.replace(dest)
def entries(g):
    result=[]
    for path in sorted(folder(g).glob('*.zip'),reverse=True):
        with ZipFile(path) as z:result.append(json.loads(z.read('version.json')))
    return result
def archived_pdf(g,tag):
    if not re.fullmatch(r'[0-9]{8}_[0-9]{6}_[0-9]{6}_[0-9a-f]{8}',tag):raise ValueError('Invalid history entry')
    with ZipFile(folder(g)/(tag+'.zip')) as z:return z.read('price-list.pdf')
def reason(old,new):
    changes=[]
    if new['date']!=old['date']:changes.append('Effective date changed')
    if old['rates']!=new['rates']:changes.append('Factors updated')
    if len(new['rows'])>len(old['rows']):changes.append('Added '+new['rows'][-1]['model'])
    for a,b in zip(old['rows'],new['rows']):
        if a!=b:
            changes.append('Edited '+a['model'])
            break
    return ' · '.join(changes) or 'List settings changed'
def preserve_previous():
    previous=BASE/'previous.json'
    marker=ARCHIVE/'.migrated'
    if marker.exists() or not previous.is_file():return
    raw=json.loads(previous.read_text('utf8'))
    old=load_catalog(previous)
    for g in old['groups'][:len(raw if isinstance(raw,list) else raw['groups'])]:
        if not entries(g):snapshot(g,'Earlier local backup',datetime.fromtimestamp(previous.stat().st_mtime,PH))
    marker.touch()
