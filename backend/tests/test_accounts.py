"""Account security tests use synthetic identities and an in-memory Mongo test double."""
import pytest
import mongomock
from datetime import timedelta
from uuid import uuid4
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.main import app, requests_by_ip
from app import auth, database, identity
from app.config import settings


class Cursor:
    def __init__(self, cursor): self.cursor=cursor
    def sort(self,*a): self.cursor=self.cursor.sort(*a);return self
    def skip(self,n): self.cursor=self.cursor.skip(n);return self
    def limit(self,n): self.cursor=self.cursor.limit(n);return self
    async def to_list(self,n): return list(self.cursor.limit(n))


class Collection:
    def __init__(self, collection):self.collection=collection
    def find(self,*a,**kw):return Cursor(self.collection.find(*a,**kw))
    def __getattr__(self,name):
        async def method(*a,**kw):return getattr(self.collection,name)(*a,**kw)
        return method


class Database:
    def __init__(self):self.raw=mongomock.MongoClient(tz_aware=True).test
    def __getattr__(self,name):return Collection(self.raw[name])


@pytest.fixture
def accounts(monkeypatch):
    db=Database();calls=[]
    async def connect(app):app.state.database=db;app.state.database_client=None
    async def sign_in(email,password):
        if password!='SYNTHETIC password 123!':raise HTTPException(401,'Email or password is incorrect, or the account is unavailable.')
        return {'uid':email,'email':email,'verified':email!='unverified@example.org','token':'SYNTHETIC_PROVIDER_TOKEN','name':'Synthetic member'}
    async def call(action,body):
        calls.append((action,body))
        if body.get('oobCode')=='invalid-code':raise HTTPException(400,'This email link is invalid, expired or already used.')
        return {'email':'alice@example.org'}
    async def register(*args):calls.append(('register',args))
    async def reset(email):calls.append(('reset',email))
    monkeypatch.setattr(database,'connect',connect)
    monkeypatch.setattr(identity,'sign_in',sign_in)
    monkeypatch.setattr(identity,'call',call)
    monkeypatch.setattr(identity,'register',register)
    monkeypatch.setattr(identity,'reset',reset)
    monkeypatch.setattr(identity,'verification',lambda token:call('verify-mail',{'idToken':token}))
    monkeypatch.setattr(settings,'firebase_web_api_key','SYNTHETIC_TEST_KEY')
    monkeypatch.setattr(settings,'deployment_mode','private-local')
    monkeypatch.setattr(settings,'auth_cookie_secure',False)
    monkeypatch.setattr(settings,'frontend_url','http://127.0.0.1:5173')
    monkeypatch.setattr(settings,'rate_limit_per_minute',10000)
    monkeypatch.setattr(settings,'groq_api_key','')
    requests_by_ip.clear()
    with TestClient(app) as client:
        client.headers['Origin']='http://127.0.0.1:5173'
        yield client,db,calls
    requests_by_ip.clear()


def login(client,email='alice@example.org'):
    r=client.post('/auth/login',json={'email':email,'password':'SYNTHETIC password 123!'})
    assert r.status_code==200,r.text
    client.headers['X-CSRF-Token']=r.json()['csrf']
    return r


def enable_history(client):
    assert client.post('/auth/preferences',json={'history_enabled':True}).status_code==200


def test_verified_login_http_only_session_no_provider_token(accounts):
    client,db,calls=accounts
    r=login(client)
    assert 'httponly' in r.headers['set-cookie'].lower() and 'samesite=lax' in r.headers['set-cookie'].lower()
    assert 'SYNTHETIC_PROVIDER_TOKEN' not in r.text and 'SYNTHETIC password' not in r.text
    assert client.get('/auth/session').json()['user']['email_verified'] is True
    saved=db.raw.sessions.find_one()
    assert saved['_id']!=client.cookies.get(auth.cookie_name())
    assert not db.raw.users.find_one().get('password')


def test_unverified_email_and_wrong_password_rejected(accounts):
    client,db,_=accounts
    assert client.post('/auth/login',json={'email':'unverified@example.org','password':'SYNTHETIC password 123!'}).status_code==403
    assert client.post('/auth/login',json={'email':'alice@example.org','password':'wrong'}).status_code==401
    assert db.raw.sessions.count_documents({})==0


def test_origin_and_csrf_required(accounts):
    client,db,_=accounts
    client.headers['Origin']='https://attacker.example'
    assert client.post('/auth/login',json={'email':'alice@example.org','password':'SYNTHETIC password 123!'}).status_code==403
    client.headers['Origin']='http://127.0.0.1:5173'
    login(client);client.headers.pop('X-CSRF-Token')
    assert client.post('/auth/preferences',json={'history_enabled':True}).status_code==403
    assert client.post('/auth/logout',json={}).status_code==403
    assert client.post('/chat',json={'question':'hello'}).status_code==403


def test_history_opt_in_and_private_owner_isolation(accounts):
    client,db,_=accounts
    login(client)
    client.post('/chat',json={'question':'hello'})
    assert db.raw.conversations.count_documents({})==0
    enable_history(client)
    saved=client.post('/chat',json={'question':'What is anemia?'}).json()
    cid=saved['conversation_id']
    assert saved['history_saved'] is True
    assert db.raw.conversations.find_one()['turns'][0]['sources'][0]['summary']==''
    assert len(client.get('/history/'+cid).json()['messages'])==2
    second=client.post('/chat',json={'question':'thank you','conversation_id':cid}).json()
    assert second['conversation_id']==cid
    assert len(client.get('/history/'+cid).json()['messages'])==4
    login(client,'bob@example.org')
    assert client.get('/history').json()['conversations']==[]
    assert client.get('/history/'+cid).status_code==404
    assert client.post('/chat',json={'question':'hello','conversation_id':cid}).status_code==404
    assert client.post('/history/'+cid+'/delete',json={}).status_code==404


def test_delete_one_all_and_account_are_owner_scoped(accounts):
    client,db,calls=accounts
    login(client);enable_history(client)
    cid=client.post('/chat',json={'question':'hello'}).json()['conversation_id']
    assert client.post('/history/'+cid+'/delete',json={}).status_code==200
    assert client.get('/history/'+cid).status_code==404
    client.post('/chat',json={'question':'hello'})
    assert client.post('/history/delete-all',json={}).status_code==200
    client.post('/chat',json={'question':'hello'})
    assert client.post('/auth/delete-account',json={'password':'wrong'}).status_code==401
    assert client.post('/auth/delete-account',json={'password':'SYNTHETIC password 123!'}).status_code==200
    assert db.raw.users.count_documents({})==0 and db.raw.conversations.count_documents({})==0 and db.raw.sessions.count_documents({})==0
    assert any(c[0]=='delete' for c in calls)


def test_logout_revokes_session_and_password_reset_revokes_all(accounts):
    client,db,_=accounts
    login(client);cookie=client.cookies.get(auth.cookie_name())
    assert client.post('/auth/logout',json={}).status_code==200
    client.cookies.set(auth.cookie_name(),cookie)
    assert client.get('/history').status_code==401
    client.cookies.clear();login(client)
    assert client.post('/auth/reset-password',json={'code':'SYNTHETIC_VALID_CODE','password':'New synthetic password 123!'}).status_code==200
    assert client.get('/history').status_code==401


def test_expired_session_is_rejected_even_before_ttl_cleanup(accounts):
    client,db,_=accounts
    login(client)
    db.raw.sessions.update_many({}, {'$set':{'expires_at':auth.now()-timedelta(seconds=1)}})
    assert client.get('/history').status_code==401


@pytest.mark.parametrize('body',[
    {'email':'bad','password':'short','name':'User'},
    {'email':{'$ne':None},'password':'Long password 123!','name':'User'},
    {'email':'alice@example.org','password':'short','name':'User'},
    {'email':'alice@example.org','password':'Long password 123!','name':'   '},
    {'email':'alice@example.org','password':'Long password 123!','name':'User','uid':'someone-else'}])
def test_validation_does_not_echo_passwords(accounts,body):
    client,_,calls=accounts
    r=client.post('/auth/register',json=body)
    assert r.status_code==422 and body.get('password','') not in r.text
    assert not calls


def test_verification_reset_and_rate_limits(accounts):
    client,db,calls=accounts
    r=client.post('/auth/register',json={'email':'alice@example.org','password':'SYNTHETIC password 123!','name':'Alice'})
    assert r.status_code==200 and db.raw.sessions.count_documents({})==0
    assert client.post('/auth/verify-email',json={'code':'invalid-code'}).status_code==400
    assert client.post('/auth/verify-email',json={'code':'SYNTHETIC_VALID_CODE'}).status_code==200
    assert client.post('/auth/forgot-password',json={'email':'absent@example.org'}).status_code==200
    for _ in range(8):client.post('/auth/login',json={'email':'someone@example.org','password':'wrong'})
    assert client.post('/auth/login',json={'email':'someone@example.org','password':'wrong'}).status_code==429


def test_history_limits_and_invalid_identifiers(accounts,monkeypatch):
    client,db,_=accounts
    login(client);enable_history(client)
    monkeypatch.setattr(settings,'history_max_conversations',1)
    monkeypatch.setattr(settings,'history_max_turns',1)
    first=client.post('/chat',json={'question':'hello'}).json()
    second=client.post('/chat',json={'question':'hello','conversation_id':first['conversation_id']}).json()
    assert 'could not be saved' in second['history_notice']
    assert 'limit' in client.post('/chat',json={'question':'hello'}).json()['history_notice']
    assert client.get('/history/not-a-uuid').status_code==422
    assert client.get('/history?limit=999').status_code==422
