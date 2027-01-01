"""Pair active catalog entries without treating different model codes as equivalent."""
from collections import defaultdict
from decimal import Decimal

def compare(groups, values):
    def norm(s):
        return ' '.join(s.upper().split())
    items=[]
    for g,prices in zip(groups,values):
        brand=g['brand'].removesuffix(' Push Model')
        for row,v in zip(g['rows'],prices):
            if row.get('inactive'):continue
            items.append(dict(brand=brand,region=g['region'],model=row['model'],code=row['code'],
                              date=g['date'],phase=row.get('phase_out',False),prices=[v[0],*v[2:6]]))
    rows=[]
    def emit(l,m,method):
        delta=[None]*5
        status=method
        if method in ('Code','Name'):
            delta=[None if a is None or b is None else float(Decimal(str(a))-Decimal(str(b)))
                   for a,b in zip(l['prices'],m['prices'])]
            status='Equal' if l['prices']==m['prices'] else 'Different'
        rows.append(dict(brand=(l or m)['brand'],l=l,m=m,status=status,method=method,delta=delta))
    buckets=defaultdict(list)
    names=defaultdict(list)
    for x in items:
        key=(norm(x['brand']),norm(x['code']))
        if key[1]:buckets[key].append(x)
        else:names[(key[0],norm(x['model']))].append(x)
    for by_code,grouped in ((True,buckets),(False,names)):
        for key,entries in grouped.items():
            l=[x for x in entries if x['region']=='Luzon']
            m=[x for x in entries if x['region']=='Mindanao']
            if len(l)==len(m)==1:
                method='Code' if by_code else 'Review' if l[0]['code'].strip() or m[0]['code'].strip() else 'Name'
                emit(l[0],m[0],method)
            elif by_code and len(entries)==1:
                x=entries[0]
                names[(key[0],norm(x['model']))].append(x)
            else:
                for x in entries:
                    emit(x if x in l else None,x if x in m else None,
                         'Review' if len(entries)>1 else x['region']+' only')
    return sorted(rows,key=lambda r:(r['brand'],norm((r['l'] or r['m'])['model'])))
