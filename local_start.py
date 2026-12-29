"""Run this Vercel edition safely on a single computer using SQLite."""
import getpass
import os
import secrets
from pathlib import Path

if __name__=='__main__':
    if os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV'):
        raise SystemExit('Use app.py, not local_start.py, when deploying to Vercel.')
    os.environ.setdefault('SCM_LOCAL_DB',str(Path(__file__).resolve().parent/'local-prices.sqlite3'))
    if not os.environ.get('SCM_ADMIN_PASSWORD'):
        while True:
            password=getpass.getpass('Choose a local session password (12+ characters): ')
            if len(password)>=12:break
            print('Use at least 12 characters.')
        os.environ['SCM_ADMIN_PASSWORD']=password
    os.environ.setdefault('SCM_SESSION_SECRET',secrets.token_urlsafe(48))
    import uvicorn
    print('Open http://127.0.0.1:8000 in your browser. Keep this terminal open.')
    uvicorn.run('app:app',host='127.0.0.1',port=8000)
