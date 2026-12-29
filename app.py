"""Vercel FastAPI entrypoint. Private price editor and authenticated PDF APIs."""
from pricelist.access import role_for,verify,staff
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, RedirectResponse
from starlette.concurrency import run_in_threadpool
from pricelist.storage import get_store, SetupError, cloud
from pricelist.service import ACTIONS,process,ConflictError

app = FastAPI(title='MUTI Motorcycle Pricing Management System',docs_url=None,redoc_url=None,openapi_url=None)
BASE=Path(__file__).resolve().parent/'pricelist'
COOKIE='scm_price_session'
LIFETIME=12*60*60
MAX_BODY=3_000_000
log=logging.getLogger(__name__)

def credentials():
    password=os.environ.get('SCM_ADMIN_PASSWORD','')
    secret=os.environ.get('SCM_SESSION_SECRET','')
    if len(password)<12 or len(password)>1024 or len(secret)<32:
        raise SetupError('Set SCM_ADMIN_PASSWORD (at least 12 characters) and SCM_SESSION_SECRET (at least 32 characters).')
    return password,hmac.new(secret.encode(),password.encode(),hashlib.sha256).digest()

def configured():
    password,key=credentials()
    return password,key,get_store()

def sign(key,value):
    return hmac.new(key,value.encode(),hashlib.sha256).hexdigest()

def session(key,name,token):
    value=f'{int(time.time())}.{secrets.token_hex(24)}.{name}.{token}'
    return value+'.'+sign(key,value)

def authenticated(request,key):
    try:
        stamp,nonce,name,token,signature=request.cookies.get(COOKIE,'').split('.')
        age=time.time()-int(stamp)
        value='.'.join((stamp,nonce,name,token))
        if -30<=age<LIFETIME and len(nonce)==48 and hmac.compare_digest(sign(key,value),signature):
            return role_for(get_store(),name,token)
    except (ValueError,TypeError):return False

def secure(request):
    return cloud() or request.url.scheme=='https'

def permitted(request):
    try:
        origin=urlsplit(request.headers.get('origin',''))
        host=request.headers.get('host','').lower()
        expected_scheme='https' if secure(request) else request.url.scheme
        return origin.scheme==expected_scheme and origin.netloc.lower()==host and not origin.path and request.headers.get('x-scm-request')=='1'
    except ValueError:return False

def json_error(message,status):
    return JSONResponse(message,status_code=status)

def setup_page():
    return HTMLResponse((BASE/'setup.html').read_text('utf8'),status_code=503)

def db_error(exc):
    # Credentials and raw database exception messages are never sent to clients.
    log.error('Storage or application operation failed: %s',type(exc).__name__)
    return json_error('Unable to complete the request. Check the database connection and deployment logs.',503)

@app.middleware('http')
async def private_headers(request,call_next):
    response=await call_next(request)
    response.headers['Cache-Control']='private, no-store, max-age=0'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Robots-Tag']='noindex, nofollow, noarchive'
    response.headers['Content-Security-Policy']="default-src 'self'; base-uri 'none'; frame-ancestors 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src 'self' blob:; object-src 'self' blob:; form-action 'self'; connect-src 'self'"
    return response

async def read_body(request):
    size=0;chunks=[]
    async for chunk in request.stream():
        size+=len(chunk)
        if size>MAX_BODY:raise OverflowError('Request is too large.')
        chunks.append(chunk)
    raw=b''.join(chunks)
    return json.loads(raw) if raw else None

@app.get('/')
def home(request:Request):
    try:_,key,_=configured()
    except SetupError:return setup_page()
    name='editor.html' if authenticated(request,key) else 'login.html'
    return HTMLResponse((BASE/name).read_text('utf8'))

@app.get('/favicon.ico')
def favicon():
    return Response(status_code=204)

@app.get('/assets/{name}')
def asset(name:str,request:Request):
    try:_,key,_=configured()
    except SetupError:return json_error('Installation setup is incomplete.',503)
    if not authenticated(request,key):return json_error('Sign in required.',401)
    if name not in ('muti.jpg','hondasoc.jpg'):return json_error('Not found.',404)
    return Response((BASE/name).read_bytes(),media_type='image/jpeg')

@app.post('/login')
async def login(request:Request):
    if not permitted(request):return json_error('Request origin rejected.',403)
    try:password,key,store=configured()
    except SetupError:return json_error('Installation setup is incomplete.',503)
    try:
        obj=await read_body(request)
        name=obj.get('name','admin').strip().lower()
        guess=obj.get('password','')
        if not isinstance(guess,str) or len(guess)>1024:return json_error('Invalid password.',401)
    except (ValueError,TypeError,AttributeError,OverflowError):return json_error('Invalid request.',400)
    # Vercel supplies the real connecting IP; do not trust user-supplied
    # forwarding headers in local mode. The IP itself is not stored.
    ip=(request.headers.get('x-vercel-forwarded-for') if cloud() else None) or (request.client.host if request.client else 'unknown')
    identity=sign(key,'login:'+ip[:128])
    try:
        if not await run_in_threadpool(store.login_attempt,identity):
            return json_error('Too many attempts. Wait 10 minutes before trying again.',429)
        if name=='admin':
            token='owner' if hmac.compare_digest(guess.encode(),password.encode()) else None
        else:
            token=await run_in_threadpool(verify,store,name,guess)
        if not token:return json_error('Incorrect username or password.',401)
        await run_in_threadpool(store.clear_attempts,identity)
    except Exception as e:return db_error(e)
    result=JSONResponse({'ok':True})
    result.set_cookie(COOKIE,session(key,name,token),max_age=LIFETIME,httponly=True,secure=secure(request),samesite='lax',path='/')
    return result

@app.post('/logout')
def logout(request:Request):
    if not permitted(request):return json_error('Request origin rejected.',403)
    result=JSONResponse({'ok':True})
    result.delete_cookie(COOKIE,path='/',secure=secure(request),httponly=True,samesite='lax')
    return result

@app.post('/api/{action}')
async def api(action:str,request:Request):
    if not permitted(request):return json_error('Request origin rejected.',403)
    try:_,key,store=configured()
    except SetupError:return json_error('Installation setup is incomplete.',503)
    try:
        role=await run_in_threadpool(authenticated,request,key)
        if not role:return json_error('Sign in required or session expired.',401)
        if action not in ACTIONS|{'staff'}:return json_error('Not found.',404)
        if role!='admin' and action in ('staff','january','clear-archive','restore'):
            return json_error('Administrator access required.',403)
        if role=='viewer' and action not in ('load','pdf','changes'):
            return json_error('Read-only access.',403)
        obj=await read_body(request)
        if action=='staff':return JSONResponse(await run_in_threadpool(staff,store,obj))
        result=await run_in_threadpool(process,store,action,obj,request.cookies[COOKIE].split('.')[2])
        if action=='load':result['role']=role
        if action in ('pdf','edition'):return Response(result,media_type='application/pdf')
        return JSONResponse(result)
    except ConflictError as e:return json_error(str(e),409)
    except OverflowError:return json_error('Request is too large.',413)
    except (ValueError,TypeError,KeyError,IndexError,ArithmeticError,SyntaxError) as e:return json_error(str(e),400)
    except Exception as e:return db_error(e)
