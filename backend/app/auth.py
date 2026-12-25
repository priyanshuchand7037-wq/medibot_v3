import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StrictBool, field_validator
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from .config import settings
from . import identity

router = APIRouter(prefix='/auth', tags=['Accounts'])


def now():
    return datetime.now(timezone.utc)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def cookie_name():
    return '__Host-medibot-session' if settings.auth_cookie_secure else 'medibot_session'


def ready(request):
    configured = getattr(request.app.state, 'database', None) is not None and bool(settings.firebase_web_api_key)
    if settings.deployment_mode != 'private-local':
        configured = configured and settings.auth_cookie_secure and settings.frontend_url.startswith('https://')
    return bool(configured)


def client_address(request):
    supplied = request.headers.get('x-medibot-proxy-secret', '')
    if settings.proxy_shared_secret and supplied.isascii() and secrets.compare_digest(supplied, settings.proxy_shared_secret):
        return request.headers.get('x-medibot-client-ip', '')[:80] or 'unknown'
    return request.client.host if request.client else 'unknown'


def database(request):
    if not ready(request):
        raise HTTPException(503, 'Accounts are not connected yet. Guest chat is available; MongoDB and Firebase Auth need configuration.')
    return request.app.state.database


def origin(request: Request):
    allowed = {o.strip().rstrip('/') for o in settings.cors_origins.split(',') if o.strip()}
    allowed.add(settings.frontend_url.rstrip('/'))
    if request.headers.get('origin', '').rstrip('/') not in allowed:
        raise HTTPException(403, 'This website is not allowed to make account requests.')


async def limit(request, scope, email='', maximum=5):
    db = database(request)
    bucket = int(now().timestamp()) // 900
    ip = client_address(request)
    # Shared per-account and per-IP windows survive service restarts. No raw IP storage.
    for value, cap in ((ip, maximum * 4), (email.casefold() if email else ip, maximum)):
        key = digest(scope + str(bucket) + value)
        row = await db.auth_limits.find_one_and_update({'_id': key}, {
            '$inc': {'count': 1}, '$setOnInsert': {'expires_at': now() + timedelta(minutes=30)}
        }, upsert=True, return_document=ReturnDocument.AFTER)
        if row['count'] > cap:
            raise HTTPException(429, 'Too many account attempts. Please wait 15 minutes and try again.')


async def session(request, optional=False):
    token = request.cookies.get(cookie_name(), '')
    if not token:
        if optional:
            return None
        raise HTTPException(401, 'Please sign in.')
    db = database(request)
    if len(token) > 200:
        raise HTTPException(401, 'Please sign in again.')
    saved = await db.sessions.find_one({'_id': digest(token), 'expires_at': {'$gt': now()}})
    if saved:
        user = await db.users.find_one({'_id': saved['uid'], 'deleting': {'$ne': True}})
        if user:
            return {'user': user, 'session': saved}
    raise HTTPException(401, 'Your session expired. Please sign in again.')


def csrf(request, auth):
    origin(request)
    supplied = request.headers.get('x-csrf-token', '')
    if not supplied.isascii() or not secrets.compare_digest(supplied, auth['session']['csrf']):
        raise HTTPException(403, 'Refresh the page before changing account data.')


def public_user(user):
    return {'id': user['_id'], 'email': user['email'], 'name': user.get('name', ''),
            'email_verified': True, 'history_enabled': user.get('history_enabled', False)}


class StrictBody(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)


class Credentials(StrictBody):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator('email', mode='before')
    @classmethod
    def normalise_email(cls, value):
        return value.strip().casefold() if isinstance(value, str) else value


class Registration(Credentials):
    password: str = Field(min_length=12, max_length=128)
    name: str = Field(min_length=1, max_length=80)

    @field_validator('password')
    @classmethod
    def password_policy(cls, value):
        if not value.strip() or any(ord(c) < 32 for c in value):
            raise ValueError('Use a passphrase with at least 12 characters and no control characters.')
        return value

    @field_validator('name')
    @classmethod
    def name_policy(cls, value):
        value = value.strip()
        if not value or any(ord(c) < 32 for c in value):
            raise ValueError('Enter a display name without control characters.')
        return value


class EmailBody(StrictBody):
    email: EmailStr = Field(max_length=254)


class CodeBody(StrictBody):
    code: str = Field(min_length=10, max_length=2048)


class ResetBody(CodeBody):
    password: str = Field(min_length=12, max_length=128)


class Preferences(StrictBody):
    history_enabled: StrictBool


class DeleteAccount(StrictBody):
    password: str = Field(min_length=1, max_length=128)


@router.get('/session')
async def current(request: Request, response: Response):
    if not ready(request):
        return {'available': False, 'user': None, 'csrf': None}
    try:
        auth = await session(request, optional=True)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        auth = None
        response.delete_cookie(cookie_name(), path='/', secure=settings.auth_cookie_secure, httponly=True, samesite='lax')
    return {'available': True, 'user': public_user(auth['user']) if auth else None,
            'csrf': auth['session']['csrf'] if auth else None}


@router.post('/register', dependencies=[Depends(origin)])
async def register(body: Registration, request: Request):
    await limit(request, 'register', str(body.email), 3)
    await identity.register(str(body.email), body.password, body.name)
    # Only verified identities get local user records, on sign-in.
    return {'message': 'Check your email for a verification link, then sign in. Your account is not signed in yet.'}


@router.post('/login', dependencies=[Depends(origin)])
async def login(body: Credentials, request: Request, response: Response):
    await limit(request, 'login', str(body.email), 8)
    account = await identity.sign_in(str(body.email), body.password)
    if not account['verified']:
        raise HTTPException(403, 'Verify your email first. Use Resend verification if you need another link.')
    db = database(request)
    user = await db.users.find_one_and_update({'_id': account['uid']}, {'$setOnInsert': {
        'email': account['email'], 'name': account.get('name') or account['email'].split('@')[0], 'history_enabled': False,
        'created_at': now(), 'deleting': False, 'conversation_count': 0
    }}, upsert=True, return_document=ReturnDocument.AFTER)
    if user.get('deleting'):
        raise HTTPException(403, 'This account is being deleted.')
    token, csrf_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    expires = now() + timedelta(days=min(max(settings.session_days, 1), 30))
    # Limit stale devices per account. Expiry is also checked explicitly on every request.
    sessions = await db.sessions.find({'uid': account['uid']}).sort('expires_at', -1).to_list(20)
    for old in sessions[9:]:
        await db.sessions.delete_one({'_id': old['_id']})
    await db.sessions.insert_one({'_id': digest(token), 'uid': account['uid'], 'csrf': csrf_token, 'expires_at': expires})
    response.set_cookie(cookie_name(), token, httponly=True, secure=settings.auth_cookie_secure,
                        samesite='lax', path='/', max_age=int((expires-now()).total_seconds()))
    return {'user': public_user(user), 'csrf': csrf_token}


@router.post('/resend-verification', dependencies=[Depends(origin)])
async def resend(body: Credentials, request: Request):
    await limit(request, 'resend', str(body.email), 3)
    account = await identity.sign_in(str(body.email), body.password)
    if not account['verified']:
        await identity.verification(account['token'])
    return {'message': 'If verification is needed, a fresh link has been sent.'}


@router.post('/forgot-password', dependencies=[Depends(origin)])
async def forgot(body: EmailBody, request: Request):
    await limit(request, 'forgot', str(body.email), 3)
    await identity.reset(str(body.email))
    return {'message': 'If this account exists, a password-reset email has been sent.'}


@router.post('/verify-email', dependencies=[Depends(origin)])
async def verify(body: CodeBody, request: Request):
    await limit(request, 'verify', maximum=10)
    await identity.call('update', {'oobCode': body.code})
    return {'message': 'Email verified. You can now sign in.'}


@router.post('/reset-password', dependencies=[Depends(origin)])
async def reset_password(body: ResetBody, request: Request):
    await limit(request, 'reset', maximum=5)
    result = await identity.call('resetPassword', {'oobCode': body.code, 'newPassword': body.password})
    email = result.get('email', '').casefold()
    db = database(request)
    user = await db.users.find_one({'email': email})
    if user:
        await db.sessions.delete_many({'uid': user['_id']})
    return {'message': 'Password changed. Previous Medibot sessions have been signed out. Sign in with your new password.'}


@router.post('/logout')
async def logout(request: Request, response: Response):
    auth = await session(request)
    csrf(request, auth)
    await database(request).sessions.delete_one({'_id': auth['session']['_id']})
    response.delete_cookie(cookie_name(), path='/', secure=settings.auth_cookie_secure, httponly=True, samesite='lax')
    return {'message': 'Signed out.'}


@router.post('/logout-all')
async def logout_all(request: Request, response: Response):
    auth = await session(request)
    csrf(request, auth)
    await database(request).sessions.delete_many({'uid': auth['user']['_id']})
    response.delete_cookie(cookie_name(), path='/', secure=settings.auth_cookie_secure, httponly=True, samesite='lax')
    return {'message': 'Signed out on all devices.'}


@router.post('/preferences')
async def preferences(body: Preferences, request: Request):
    auth = await session(request)
    csrf(request, auth)
    user = await database(request).users.find_one_and_update({'_id': auth['user']['_id']},
        {'$set': {'history_enabled': body.history_enabled}}, return_document=ReturnDocument.AFTER)
    return {'user': public_user(user)}


@router.post('/delete-account')
async def delete_account(body: DeleteAccount, request: Request, response: Response):
    auth = await session(request)
    csrf(request, auth)
    await limit(request, 'delete', auth['user']['email'], 3)
    account = await identity.sign_in(auth['user']['email'], body.password)
    if account['uid'] != auth['user']['_id'] or not account['verified']:
        raise HTTPException(403, 'Account confirmation failed.')
    db = database(request)
    await db.users.update_one({'_id': account['uid']}, {'$set': {'deleting': True}})
    try:
        await identity.call('delete', {'idToken': account['token']})
    except HTTPException:
        await db.users.update_one({'_id': account['uid']}, {'$set': {'deleting': False}})
        raise
    await db.sessions.delete_many({'uid': account['uid']})
    await db.conversations.delete_many({'uid': account['uid']})
    await db.users.delete_one({'_id': account['uid']})
    response.delete_cookie(cookie_name(), path='/', secure=settings.auth_cookie_secure, httponly=True, samesite='lax')
    return {'message': 'Account and saved chats deleted.'}
