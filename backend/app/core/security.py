"""Local-only staff sessions and order-scoped browser access.

Not a hosted identity provider. Run one worker on loopback; see SECURITY.md.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse
from app.core.config import settings

router = APIRouter(prefix='/api/auth', tags=['Local staff access'])
_LOCK = threading.RLock()
_SESSIONS = {}
_ATTEMPTS = {}
_PUBLIC_RATE = {}
STAFF_COOKIE = 'dineflow_staff'
ORDER_COOKIE = 'dineflow_orders'
SESSION_SECONDS = 8 * 60 * 60
ORDER_SECONDS = 7 * 24 * 60 * 60
LOOPBACK = {'localhost', '127.0.0.1', '::1'}


def security_path():
    path = Path(settings.security_file).expanduser()
    return path if path.is_absolute() else Path(__file__).resolve().parents[2] / path


def save_config(config):
    path = security_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.' + secrets.token_hex(6) + '.tmp')
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(config, stream)
        os.replace(tmp, path)
        try: os.chmod(path, 0o600)
        except OSError: pass
    finally:
        if tmp.exists(): tmp.unlink()


def get_config():
    with _LOCK:
        path = security_path()
        if not path.exists():
            save_config({'version': 1, 'key': secrets.token_hex(32), 'password_hash': None})
        config = json.loads(path.read_text(encoding='utf-8'))
        if config.get('version') != 1 or len(config.get('key', '')) != 64:
            raise ValueError('Invalid local security configuration. Restore its private backup.')
        return config


def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return salt.hex() + ':' + digest.hex()


def check_password(password, stored):
    if not stored: return False
    try:
        salt, expected = stored.split(':')
        return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)).split(':')[1], expected)
    except (ValueError, TypeError): return False


def configure_password(password):
    if len(password) < 12 or len(password) > 256:
        raise ValueError('Use a password of 12–256 characters.')
    with _LOCK:
        config = get_config()
        config['password_hash'] = hash_password(password)
        save_config(config)
        _SESSIONS.clear()
        _ATTEMPTS.clear()


def staff_session(request):
    token = request.cookies.get(STAFF_COOKIE, '')
    if not token: return False
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with _LOCK:
        entry = _SESSIONS.get(token_hash)
        if not entry: return False
        # Binding to current password hash invalidates sessions after a CLI reset.
        if entry['expires'] <= time.time() or entry['password_hash'] != get_config()['password_hash']:
            _SESSIONS.pop(token_hash, None)
            return False
        return True


def order_claims(request):
    raw = request.cookies.get(ORDER_COOKIE, '')
    if len(raw) > 3800: return []
    try:
        payload, signature = raw.split('.')
        key = bytes.fromhex(get_config()['key'])
        if not hmac.compare_digest(signature, hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()): return []
        data = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        if data['expires'] <= time.time(): return []
        return [i for i in data['orders'] if isinstance(i, int) and i > 0][-50:]
    except (ValueError, KeyError, TypeError): return []


def grant_order(request, response, order_id):
    ids = order_claims(request)
    ids = (ids + [order_id])[-50:]
    payload = base64.urlsafe_b64encode(json.dumps({'orders': ids, 'expires': int(time.time()) + ORDER_SECONDS}, separators=(',', ':')).encode()).decode().rstrip('=')
    signature = hmac.new(bytes.fromhex(get_config()['key']), payload.encode(), hashlib.sha256).hexdigest()
    response.set_cookie(ORDER_COOKIE, payload + '.' + signature, max_age=ORDER_SECONDS, httponly=True, samesite='strict', secure=request.url.scheme == 'https', path='/')


def allow_order(request, order_id):
    if not staff_session(request) and order_id not in order_claims(request):
        # Same response for nonexistent and somebody else's order.
        raise HTTPException(status_code=404, detail='Order not found in this browser. Staff can look it up after signing in.')


def blocked(status, text):
    return JSONResponse(status_code=status, content={'detail': text})


async def security_middleware(request, call_next):
    # This intentionally rejects LAN/public hosting rather than pretending to be production-ready.
    host = request.url.hostname
    if host not in LOOPBACK and host != 'testserver':
        return blocked(400, 'DineFlow is restricted to localhost.')
    client = request.client.host if request.client else ''
    if client not in LOOPBACK and client != 'testclient':
        return blocked(403, 'DineFlow is restricted to local connections.')
    path = request.url.path
    if path.startswith('/api/') and request.method not in ('GET', 'HEAD', 'OPTIONS'):
        origin = request.headers.get('origin')
        if origin:
            try:
                parsed = urlsplit(origin)
                if parsed.scheme not in ('http', 'https') or parsed.hostname not in LOOPBACK or parsed.port not in (None, 8000, 5173):
                    return blocked(403, 'Request origin is not allowed.')
            except ValueError:
                return blocked(403, 'Request origin is not allowed.')
        if request.headers.get('x-dineflow-request') != '1':
            return blocked(403, 'Missing DineFlow request header. Use the updated frontend.')
        if request.headers.get('sec-fetch-site') == 'cross-site':
            return blocked(403, 'Cross-site requests are not allowed.')
        content = bytearray()
        async for part in request.stream():
            content.extend(part)
            if len(content) > 65536: return blocked(413, 'Request is too large (maximum 64 KiB).')
        request._body = bytes(content)
    staff_required = (
        path.startswith('/api/inventory') or path.startswith('/api/operations') or
        (path.rstrip('/') == '/api/orders' and request.method in ('GET', 'HEAD')) or
        (path.startswith('/api/orders/') and path.rstrip('/').endswith('/status')) or
        (path.startswith('/api/menu') and request.method not in ('GET', 'HEAD', 'OPTIONS')) or
        path in ('/docs', '/redoc', '/openapi.json')
    )
    if staff_required and not staff_session(request):
        return blocked(401, 'Staff sign-in required.')
    if path.rstrip('/') in ('/api/orders', '/api/assistant/interpret') and request.method == 'POST':
        with _LOCK:
            now = time.time()
            timestamps = [x for x in _PUBLIC_RATE.get((client, path), []) if x > now - 60]
            if len(timestamps) >= 30: return blocked(429, 'Too many requests. Wait a minute and try again.')
            _PUBLIC_RATE[(client, path)] = timestamps + [now]
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Cache-Control'] = 'no-store'
    return response


class Login(BaseModel):
    password: str = Field(min_length=1, max_length=256)


@router.get('/session')
def session(request: Request):
    config = get_config()
    return {'configured': bool(config['password_hash']), 'authenticated': staff_session(request), 'session_hours': 8}


@router.post('/login')
def login(payload: Login, request: Request, response: Response):
    config = get_config()
    if not config['password_hash']:
        raise HTTPException(503, 'Set your staff password on this PC: python -m app.core.setup_staff')
    client = request.client.host if request.client else ''
    with _LOCK:
        now = time.time()
        attempts = [x for x in _ATTEMPTS.get(client, []) if x > now - 60]
        if len(attempts) >= 5:
            raise HTTPException(429, 'Too many sign-in attempts. Wait a minute.')
        if not check_password(payload.password, config['password_hash']):
            _ATTEMPTS[client] = attempts + [now]
            raise HTTPException(401, 'Incorrect staff password.')
        _ATTEMPTS.pop(client, None)
        # Bound memory and prune expired sessions before admitting another.
        for key in list(_SESSIONS):
            if _SESSIONS[key]['expires'] <= now: _SESSIONS.pop(key)
        if len(_SESSIONS) >= 100:
            raise HTTPException(429, 'Too many active staff sessions. Restart the local backend to clear them.')
        old = request.cookies.get(STAFF_COOKIE)
        if old: _SESSIONS.pop(hashlib.sha256(old.encode()).hexdigest(), None)
        token = secrets.token_urlsafe(32)
        _SESSIONS[hashlib.sha256(token.encode()).hexdigest()] = {'expires': now + SESSION_SECONDS, 'password_hash': config['password_hash']}
    response.set_cookie(STAFF_COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite='strict', secure=request.url.scheme == 'https', path='/')
    return {'authenticated': True}


@router.post('/logout')
def logout(request: Request, response: Response):
    token = request.cookies.get(STAFF_COOKIE, '')
    with _LOCK: _SESSIONS.pop(hashlib.sha256(token.encode()).hexdigest(), None)
    response.delete_cookie(STAFF_COOKIE, path='/', httponly=True, samesite='strict')
    return {'authenticated': False}
