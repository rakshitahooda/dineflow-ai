"""Authentication, order ownership and request-hardening integration regressions.

All clients use isolated DB/security fixtures. Test passwords are never production defaults.
"""
import hashlib
import io
import time
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from app.main import app
from app.core import security
from app.core.config import settings

HEADERS = {'X-Dineflow-Request': '1'}
PASSWORD = 'Test-only-password-981!'

@pytest.mark.parametrize('path', ['/api/orders','/api/inventory','/api/operations/brief','/docs','/redoc','/openapi.json'])
def test_staff_get_requires_session(client,path):
    with TestClient(app,headers=HEADERS) as guest:
        assert guest.get(path).status_code == 401

@pytest.mark.parametrize('method,path,body', [
    ('post','/api/menu',{}),('patch','/api/menu/1',{}),('delete','/api/menu/1',None),
    ('patch','/api/orders/1/status',{'status':'preparing'}),('post','/api/inventory',{}),('post','/api/operations/ask',{'message':'stock'})])
def test_staff_mutation_requires_session(client,method,path,body):
    with TestClient(app,headers=HEADERS) as guest:
        r=guest.delete(path) if method=='delete' else getattr(guest,method)(path,json=body)
        assert r.status_code==401

def test_login_logout_and_cookie_flags(client):
    with TestClient(app,headers=HEADERS) as guest:
        assert guest.get('/api/auth/session').json()['authenticated'] is False
        assert guest.post('/api/auth/login',json={'password':'incorrect'}).status_code == 401
        r=guest.post('/api/auth/login',json={'password':PASSWORD})
        assert r.status_code==200
        cookie=r.headers['set-cookie'].lower()
        assert 'httponly' in cookie and 'samesite=strict' in cookie and 'max-age=28800' in cookie
        assert guest.get('/api/orders').status_code==200
        assert guest.post('/api/auth/logout').status_code==200
        assert guest.get('/api/orders').status_code==401

def test_unconfigured_fails_closed(client):
    config=security.get_config(); config['password_hash']=None; security.save_config(config)
    with TestClient(app,headers=HEADERS) as guest:
        assert guest.get('/api/auth/session').json()['configured'] is False
        assert guest.post('/api/auth/login',json={'password':PASSWORD}).status_code==503
        assert guest.get('/api/orders').status_code==401

def test_login_rate_limit(client):
    with TestClient(app,headers=HEADERS) as guest:
        for _ in range(5): assert guest.post('/api/auth/login',json={'password':'incorrect'}).status_code==401
        assert guest.post('/api/auth/login',json={'password':PASSWORD}).status_code==429
        security._ATTEMPTS.clear()
        assert guest.post('/api/auth/login',json={'password':PASSWORD}).status_code==200

def test_password_reset_and_expiration_invalidate_session(client):
    security.configure_password('Different-test-password-282!')
    assert client.get('/api/orders').status_code==401
    assert client.post('/api/auth/login',json={'password':'Different-test-password-282!'}).status_code==200
    token_hash=hashlib.sha256(client.cookies.get(security.STAFF_COOKIE).encode()).hexdigest()
    security._SESSIONS[token_hash]['expires']=time.time()-1
    assert client.get('/api/orders').status_code==401

def test_sessions_not_persisted_in_security_file(client):
    text=security.security_path().read_text()
    assert PASSWORD not in text and client.cookies.get(security.STAFF_COOKIE) not in text
    assert security.check_password(PASSWORD,security.get_config()['password_hash'])
    assert not security.check_password('wrong',security.get_config()['password_hash'])
    assert len(security.get_config()['key'])==64

def test_missing_csrf_header(client):
    assert client.post('/api/auth/logout',headers={'X-Dineflow-Request':''}).status_code==403
    assert client.get('/api/auth/session').json()['authenticated'] is True

@pytest.mark.parametrize('headers',[
    {'Origin':'https://evil.example'}, {'Sec-Fetch-Site':'cross-site'}, {'Origin':'http://localhost:9999'}, {'Origin':'null'}])
def test_cross_origin_rejected(client,headers):
    assert client.post('/api/auth/logout',headers=headers).status_code==403
    assert client.get('/api/auth/session').json()['authenticated'] is True

def test_loopback_origin_allowed_and_security_headers(client):
    r=client.get('/api/menu')
    assert r.headers['x-content-type-options']=='nosniff'
    assert r.headers['x-frame-options']=='DENY' and r.headers['cache-control']=='no-store'
    assert client.post('/api/auth/logout',headers={'Origin':'http://127.0.0.1:5173'}).status_code==200

def test_remote_host_and_connection_denied():
    with TestClient(app,base_url='http://evil.example') as c:
        assert c.get('/api/menu').status_code==400
    with TestClient(app,client=('192.0.2.5',1234),base_url='http://127.0.0.1') as c:
        assert c.get('/api/menu').status_code==403

def test_large_body_rejected(client):
    assert client.post('/api/orders',content=b'x'*65537).status_code==413

def test_guest_own_order_only_and_invoice_literal_text(client):
    menu=client.post('/api/menu',json={'name':'<img src="http://invalid.test/a"> & curry','category':'Test','price_paise':10000}).json()
    with TestClient(app,headers=HEADERS) as a, TestClient(app,headers=HEADERS) as b:
        r=a.post('/api/orders',json={'customer_name':'<b>A & B</b>','table_number':'<1>','items':[{'menu_item_id':menu['id'],'quantity':1,'special_instructions':'<img src="http://invalid.test/b">'}]})
        assert r.status_code==201,r.text
        oid=r.json()['id']
        assert a.get(f'/api/orders/{oid}').status_code==200
        assert b.get(f'/api/orders/{oid}').status_code==404
        assert b.get(f'/api/orders/{oid}/invoice').status_code==404
        pdf=a.get(f'/api/orders/{oid}/invoice')
        assert pdf.status_code==200 and pdf.content.startswith(b'%PDF')
        text=''.join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
        assert '<b>A & B</b>' in text and '<img src=' in text
        assert a.get('/api/orders').status_code==401
        assert a.patch(f'/api/orders/{oid}/status',json={'status':'preparing'}).status_code==401
        raw=a.cookies.get(security.ORDER_COOKIE)
        a.cookies.clear();a.cookies.set(security.ORDER_COOKIE,raw[:-1]+('a' if raw[-1]!='a' else 'b'))
        assert a.get(f'/api/orders/{oid}').status_code==404
        assert client.get(f'/api/orders/{oid}').status_code==200

def test_guest_order_rate_limit(client):
    with TestClient(app,headers=HEADERS) as guest:
        for _ in range(30): assert guest.post('/api/orders',json={}).status_code==422
        assert guest.post('/api/orders',json={}).status_code==429
