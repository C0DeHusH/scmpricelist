"""Generate immutable cloud archive records in Philippine time."""
from datetime import datetime,timezone,timedelta
import uuid
from .printing import pdf
PH=timezone(timedelta(hours=8))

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

def snapshot(g,why,stamp=None):
    stamp=stamp or datetime.now(PH)
    tag=stamp.strftime('%Y%m%d_%H%M%S_%f')+'_'+uuid.uuid4().hex[:8]
    count=sum(not r.get('omit') and not r.get('inactive') for r in g['rows'])
    meta=dict(id=tag,reason=why,stamp=stamp.strftime('%d %b %Y · %H:%M:%S'),date=g['date'],count=count)
    return meta,pdf([g]) if count else None
