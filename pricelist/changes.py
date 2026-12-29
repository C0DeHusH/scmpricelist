"""Append monetary differences in the same transaction as the catalog save."""
from datetime import datetime, timedelta, timezone
from itertools import zip_longest
import json
from .engine import price, terms

FIELDS = ['SRP','LP','Debit','Credit','COD','LCP','DP 1','DP 2']
FIELDS += [f'Plan {plan} · {term} mo' for plan in (1,2) for term in terms]
KINDS = ['price']*6 + ['dp']*2 + ['monthly']*14

def amounts(row, group):
    if row is None:
        return [None]*len(FIELDS)
    v = price(row, group['rates'])
    return [row['inputs'][0],v[0],*v[2:7],v[14],*v[7:14],*v[15:22]]

def pairs(old,new,replacement):
    if not replacement:
        # Saves only edit existing positions or append models.
        yield from zip_longest(old,new)
        return
    # Workbook editions can move rows. Never compare unrelated models by position.
    remaining = list(old)
    for row in new:
        prior = next((x for x in remaining if (x['model'],x['code']) ==
                      (row['model'],row['code'])),None)
        if prior is not None:
            remaining.remove(prior)
        yield prior,row
    for prior in remaining:
        yield prior,None

def record(store,c,before,after,version,actor,action):
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
    entries = []
    for a,b in zip(before['groups'],after['groups']):
        if a == b:
            continue
        for old,new in pairs(a['rows'],b['rows'],action in ('restore','january')):
            if old == new and a['rates'] == b['rates']:
                continue
            diffs = [(field,kind,x,y) for field,kind,x,y in
                     zip(FIELDS,KINDS,amounts(old,a),amounts(new,b)) if x!=y]
            if not diffs:
                continue
            row = new or old
            event = {'restore':'Restore','january':'January import'}.get(action,'Edit')
            if not old:event += ' · Added'
            if not new:event += ' · Removed'
            meta = dict(stamp=stamp,actor=actor,event=event,model=row['model'],
                        code=row['code'],region=b['region'],brand=b['brand'],
                        effective=b['date'],diffs=diffs)
            lookup=' '.join([row['model'],row['code'],actor,b['brand']]).casefold()
            flags=[int(any(d[1]==k for d in diffs)) for k in ('price','dp','monthly')]
            entries.append((version,len(entries),b['region'],b['brand'],lookup,*flags,json.dumps(meta)))
    if entries:
        sql='INSERT INTO scm_price_changes VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)'
        with_cursor=c.cursor()
        try:
            with_cursor.executemany(sql if store.pg else sql.replace('%s','?'),entries)
        finally:
            with_cursor.close()

def search(store,obj):
    params=[]
    conditions=[]
    for key in ('region','brand'):
        if obj.get(key):
            conditions.append(key+'=%s')
            params.append(obj[key])
    if obj.get('q'):
        q=obj['q'].strip().casefold().replace('!','!!').replace('%','!%').replace('_','!_')
        conditions.append("lookup LIKE %s ESCAPE '!'")
        params.append('%'+q+'%')
    if obj.get('kind'):
        conditions.append({'price':'has_price=1','dp':'has_dp=1','monthly':'has_monthly=1'}[obj['kind']])
    offset=int(obj.get('offset',0))
    if offset<0:raise ValueError('Invalid page.')
    where=' WHERE '+' AND '.join(conditions) if conditions else ''
    with store.transaction() as c:
        rows=store.execute(c,'SELECT payload FROM scm_price_changes'+where+
            ' ORDER BY version DESC, seq ASC LIMIT 41 OFFSET %s',(*params,offset)).fetchall()
    return dict(items=[json.loads(x[0]) for x in rows[:40]],more=len(rows)>40)
