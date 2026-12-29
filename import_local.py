"""Optional one-time migration of saved V6 prices and local legacy ZIPs.

Run from a trusted computer, never from a web request. The target database
must be unused (version zero and no archived records).
"""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile
from pricelist.catalog import upgrade
from pricelist.service import response,validate_group
from pricelist.storage import get_store

def migrate(source,store):
    file=source/'prices.json'
    state=upgrade(json.loads(file.read_text('utf8')))
    response(state,1)
    brands={(g['region'],g['brand']) for g in state['groups']}
    records=[]
    for path in sorted((source/'Legacy').glob('*/*/*.zip')):
        with ZipFile(path) as z:
            if any(n.file_size>4_000_000 for n in z.infolist()):raise ValueError('Oversize history archive: '+path.name)
            meta=json.loads(z.read('version.json'));g=json.loads(z.read('brand.json'))
            if (g['region'],g['brand']) not in brands:raise ValueError('Unknown archive brand: '+path.name)
            validate_group(g)
            if not re.fullmatch(r'[0-9]{8}_[0-9]{6}_[0-9]{6}_[0-9a-f]{8}',meta['id']):raise ValueError('Invalid archive ID: '+path.name)
            for field in ('reason','stamp','date','count'):
                if field not in meta:raise ValueError('Incomplete archive metadata: '+path.name)
            content=z.read('price-list.pdf') if 'price-list.pdf' in z.namelist() else None
            if content is not None and not content.startswith(b'%PDF'):raise ValueError('Invalid archived PDF: '+path.name)
            records.append((g,meta,content))
    with store.transaction(write=True) as c:
        _,version=store.read_state(c,write=True)
        if version!=0 or c.execute('SELECT COUNT(*) FROM scm_price_history').fetchone()[0]:
            raise ValueError('Migration refused: the destination already contains saved changes or history.')
        for g,meta,content in records:store.archive(c,g,meta,content)
        store.save_state(c,state,1)
    return sum(len(g['rows']) for g in state['groups']),len(records)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,help='Old V6 directory containing prices.json and Legacy/')
    parser.add_argument('--confirm',action='store_true',help='Confirm import into an unused database')
    args=parser.parse_args()
    if not args.confirm:parser.error('Review DATABASE_URL and add --confirm to import.')
    try:
        models,archives=migrate(args.source,get_store())
    except Exception as e:
        # Avoid printing raw DB connection details.
        raise SystemExit('Import failed. '+(str(e) if isinstance(e,(ValueError,FileNotFoundError)) else type(e).__name__))
    print(f'Imported {models} models and {archives} archived versions.')
