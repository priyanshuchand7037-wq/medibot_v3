"""Firebase Auth REST: managed passwords, verified emails and recovery.

Credentials and temporary Google tokens never reach the browser or MongoDB.
"""
import httpx
from fastapi import HTTPException
from .config import settings

BASE = 'https://identitytoolkit.googleapis.com/v1/accounts:'


async def call(action, body):
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(BASE + action, params={'key': settings.firebase_web_api_key}, json=body)
        data = response.json()
        if response.status_code != 200:
            code = str(data.get('error', {}).get('message', '')).split(':')[0].strip()
            if response.status_code == 429 or code in ('TOO_MANY_ATTEMPTS_TRY_LATER', 'QUOTA_EXCEEDED'):
                raise HTTPException(429, 'Account requests are temporarily limited. Try again later.')
            if code in ('INVALID_LOGIN_CREDENTIALS', 'EMAIL_NOT_FOUND', 'INVALID_PASSWORD', 'USER_DISABLED'):
                raise HTTPException(401, 'Email or password is incorrect, or the account is unavailable.')
            if code in ('EXPIRED_OOB_CODE', 'INVALID_OOB_CODE'):
                raise HTTPException(400, 'This email link is invalid, expired or already used. Request a new one.')
            if code in ('WEAK_PASSWORD', 'PASSWORD_DOES_NOT_MEET_REQUIREMENTS'):
                raise HTTPException(400, 'Choose a stronger passphrase with at least 12 characters.')
            if code == 'EMAIL_EXISTS':
                raise HTTPException(409, 'If this email already has an account, sign in or reset its password.')
            if code in ('UNAUTHORIZED_DOMAIN', 'INVALID_CONTINUE_URI', 'MISSING_CONTINUE_URI'):
                raise HTTPException(503, 'The email-link return address is not approved in Firebase. Use the live Medibot website, or ask the operator to configure its authorized domain.')
            raise HTTPException(503, 'The identity service could not complete this request. Check its configuration or try later.')
        return data
    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError, TypeError):
        raise HTTPException(503, 'The identity service is unavailable. Try later.') from None


async def sign_in(email, password):
    auth = await call('signInWithPassword', {'email': email, 'password': password, 'returnSecureToken': True})
    token = auth.get('idToken')
    data = await call('lookup', {'idToken': token})
    user = (data.get('users') or [{}])[0]
    if not user.get('localId') or not user.get('email'):
        raise HTTPException(503, 'The identity service returned an unusable account.')
    return { 'uid': user['localId'], 'email': user['email'].casefold(),
             'verified': user.get('emailVerified') is True, 'token': token, 'name': user.get('displayName', '') }


async def register(email, password, name):
    data = await call('signUp', {'email': email, 'password': password, 'returnSecureToken': True})
    await call('update', {'idToken': data['idToken'], 'displayName': name})
    await verification(data['idToken'])


async def verification(token):
    await call('sendOobCode', {'requestType': 'VERIFY_EMAIL', 'idToken': token,
                             'continueUrl': settings.frontend_url.rstrip('/')})


async def reset(email):
    try:
        await call('sendOobCode', {'requestType': 'PASSWORD_RESET', 'email': email,
                                 'continueUrl': settings.frontend_url.rstrip('/')})
    except HTTPException as error:
        if error.status_code != 401:
            raise
