import asyncio
import httpx
import pytest
from fastapi import HTTPException
from app import identity


def provider(monkeypatch,responses):
    calls=[]
    class Client:
        def __init__(self,**kw):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*a):pass
        async def post(self,url,**kw):
            calls.append((url,kw))
            status,data=responses.pop(0)
            return httpx.Response(status,json=data,request=httpx.Request('POST',url))
    monkeypatch.setattr(identity.httpx,'AsyncClient',Client)
    return calls


def test_registration_sets_name_and_sends_verification_without_returning_token(monkeypatch):
    calls=provider(monkeypatch,[(200,{'idToken':'SYNTHETIC_PRIVATE_TOKEN'}),(200,{}),(200,{})])
    assert asyncio.run(identity.register('fixture@example.org','Synthetic password 123!','Fixture')) is None
    assert calls[1][1]['json']['displayName']=='Fixture'
    assert calls[2][1]['json']['requestType']=='VERIFY_EMAIL'


def test_login_takes_verified_uid_from_google_lookup_not_browser(monkeypatch):
    provider(monkeypatch,[(200,{'idToken':'SYNTHETIC_PRIVATE_TOKEN'}),(200,{'users':[{'localId':'verified-provider-uid','email':'Fixture@example.org','emailVerified':True}]})])
    account=asyncio.run(identity.sign_in('fixture@example.org','Synthetic password 123!'))
    assert account['uid']=='verified-provider-uid' and account['verified'] is True and account['email']=='fixture@example.org'


@pytest.mark.parametrize('status,code,expected',[(400,'INVALID_LOGIN_CREDENTIALS',401),(400,'INVALID_OOB_CODE',400),(429,'QUOTA_EXCEEDED',429),(400,'WEAK_PASSWORD',400),(403,'API_KEY_INVALID',503)])
def test_provider_errors_are_redacted(monkeypatch,status,code,expected):
    provider(monkeypatch,[(status,{'error':{'message':code+': SYNTHETIC_PRIVATE_DIAGNOSTIC'}})])
    with pytest.raises(HTTPException) as error:asyncio.run(identity.call('signInWithPassword',{}))
    assert error.value.status_code==expected and 'SYNTHETIC_PRIVATE_DIAGNOSTIC' not in error.value.detail


@pytest.mark.parametrize('code',['UNAUTHORIZED_DOMAIN','INVALID_CONTINUE_URI','MISSING_CONTINUE_URI'])
def test_email_return_domain_errors_have_actionable_safe_message(monkeypatch,code):
    provider(monkeypatch,[(400,{'error':{'message':code+' : SYNTHETIC_PRIVATE_DIAGNOSTIC'}})])
    with pytest.raises(HTTPException) as error:
        asyncio.run(identity.call('sendOobCode',{}))
    assert error.value.status_code==503
    assert 'return address is not approved' in error.value.detail
    assert 'SYNTHETIC_PRIVATE_DIAGNOSTIC' not in error.value.detail
