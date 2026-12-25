import asyncio
import httpx
import pytest
from fastapi import HTTPException
from app import care


@pytest.fixture(autouse=True)
def no_live_key(monkeypatch):
    monkeypatch.setattr(care.settings,'google_places_api_key','')


def install_provider(monkeypatch, payload=None, malformed=False):
    calls=[]
    class Provider:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, url, **kwargs):
            calls.append(kwargs)
            return httpx.Response(200, json=payload, request=httpx.Request('GET',url)) if not malformed else httpx.Response(200, text='<html>Unavailable</html>',request=httpx.Request('GET',url))
    monkeypatch.setattr(care.httpx,'AsyncClient',Provider)
    care.cache.clear()
    return calls


def test_real_data_shape_missing_fields_and_cache(monkeypatch):
    calls=install_provider(monkeypatch, {'elements':[
        {'id':1,'type':'node','lat':12.01,'lon':77,'tags':{'name':'SYNTHETIC clinic','amenity':'clinic'}},
        {'id':1,'type':'way','center':{'lat':12.001,'lon':77},'tags':{'name':'SYNTHETIC hospital','amenity':'hospital','addr:street':'Fixture Street'}}]})
    result=asyncio.run(care.nearby(12,77))
    assert result['places'][0]['name']=='SYNTHETIC hospital'
    assert result['places'][0]['address']=='Fixture Street'
    assert len({p['id'] for p in result['places']})==2
    assert all(p['rating'] is None for p in result['places'])
    assert asyncio.run(care.nearby(12,77))==result and len(calls)==1
    assert set(calls[0]['params'])=={'data'}


def test_provider_html_error_has_honest_fallback(monkeypatch):
    calls=install_provider(monkeypatch,malformed=True)
    with pytest.raises(HTTPException) as error:
        asyncio.run(care.nearby(12,77))
    assert error.value.status_code==503
    assert 'Google Maps' in error.value.detail
    assert len(calls)==2
    assert not care.cache


def test_transient_error_recovers_without_fake_results(monkeypatch):
    calls=[]
    class Provider:
        def __init__(self,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def get(self,url,**kwargs):
            calls.append(url)
            if len(calls)==1:
                return httpx.Response(503,request=httpx.Request('GET',url))
            return httpx.Response(200,json={'elements':[]},request=httpx.Request('GET',url))
    monkeypatch.setattr(care.httpx,'AsyncClient',Provider)
    care.cache.clear()
    assert asyncio.run(care.nearby(12,77))['places']==[]
    assert len(calls)==2


def test_partial_provider_result_is_not_treated_as_complete(monkeypatch):
    install_provider(monkeypatch,{'elements':[],'remark':'runtime error: timeout'})
    with pytest.raises(HTTPException):
        asyncio.run(care.nearby(12,77))
    assert not care.cache


def google_provider(monkeypatch,status=200,payload=None):
    calls=[]
    class Provider:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,**kwargs):
            calls.append((url,kwargs))
            return httpx.Response(status,json=payload or {},request=httpx.Request('POST',url))
    monkeypatch.setattr(care.settings,'google_places_api_key','SYNTHETIC_TEST_KEY')
    monkeypatch.setattr(care.httpx,'AsyncClient',Provider)
    care.cache.clear()
    return calls


def test_google_dental_category_ratings_and_no_cache(monkeypatch):
    calls=google_provider(monkeypatch,payload={'places':[{'id':'fixture-place',
        'displayName':{'text':'SYNTHETIC dentist'},'formattedAddress':'Fixture address',
        'location':{'latitude':12.001,'longitude':77},'rating':4.7,'userRatingCount':12,
        'regularOpeningHours':{'weekdayDescriptions':['Monday: 9–5']},
        'attributions':[{'provider':'Synthetic attribution','providerUri':'https://example.org'}],
        'photos':[{'name':'places/fixture-place/photos/fixture_photo','authorAttributions':[{'displayName':'Fixture Photographer','uri':'https://example.org'}]}]}]})
    result=asyncio.run(care.nearby(12,77,'dental'))
    p=result['places'][0]
    assert result['provider']=='google' and p['rating']==4.7 and p['rating_count']==12
    assert p['phone']=='Not listed' and p['hours']=='Monday: 9–5'
    assert p['attributions'][0]['provider']=='Synthetic attribution'
    assert p['photo_path'].startswith('/care/photo?token=') and 'SYNTHETIC_TEST_KEY' not in p['photo_path']
    assert p['photo_authors'][0]['displayName']=='Fixture Photographer'
    body=calls[0][1]['json']
    assert body['includedTypes']==['dentist','dental_clinic']
    assert 'problem' not in body and 'textQuery' not in body
    assert calls[0][1]['headers']['X-Goog-Api-Key']=='SYNTHETIC_TEST_KEY'
    assert 'places.rating' in calls[0][1]['headers']['X-Goog-FieldMask']
    assert not care.cache
    asyncio.run(care.nearby(12,77,'dental'))
    assert len(calls)==2  # Google content is never cached.


@pytest.mark.parametrize('status,expected,word',[(403,503,'authorize'),(429,429,'quota'),(500,503,'unavailable')])
def test_google_errors_do_not_leak_provider_or_key(monkeypatch,status,expected,word):
    google_provider(monkeypatch,status,payload={'error':{'message':'SYNTHETIC_TEST_KEY private diagnostic'}})
    with pytest.raises(HTTPException) as error:asyncio.run(care.nearby(12,77))
    assert error.value.status_code==expected and word in error.value.detail
    assert 'SYNTHETIC_TEST_KEY' not in error.value.detail


def test_google_missing_rating_is_not_invented(monkeypatch):
    google_provider(monkeypatch,payload={'places':[{'id':'fixture','location':{'latitude':12,'longitude':77}}]})
    result=asyncio.run(care.nearby(12,77))
    assert result['places'][0]['rating'] is None
    assert care.configuration()['provider']=='google'
    assert result['places'][0]['photo_path'] is None


def test_invalid_and_expired_photo_links_never_call_google(monkeypatch):
    monkeypatch.setattr(care.settings,'google_places_api_key','SYNTHETIC_TEST_KEY')
    token=care.photo_token('places/fixture/photos/fixture')
    for invalid in (token+'x','invalid'):
        with pytest.raises(HTTPException) as error:asyncio.run(care.place_photo(invalid))
        assert error.value.status_code==400
    monkeypatch.setattr(care.time,'time',lambda:10**11)
    with pytest.raises(HTTPException) as error:asyncio.run(care.place_photo(token))
    assert error.value.status_code==400
    assert care.photo_token('https://evil.example/key') is None


@pytest.mark.parametrize('uri,allowed',[
    ('https://lh3.googleusercontent.com/places/fixture',True),
    ('https://evil.example/fixture',False),
    ('https://googleusercontent.com.evil.example/fixture',False),
    ('https://lh3.googleusercontent.com/fixture?key=SYNTHETIC_TEST_KEY',False)])
def test_photo_redirect_never_exposes_key_or_arbitrary_host(monkeypatch,uri,allowed):
    calls=[]
    class Provider:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def get(self,url,**kwargs):
            calls.append((url,kwargs))
            return httpx.Response(200,json={'photoUri':uri},request=httpx.Request('GET',url))
    monkeypatch.setattr(care.settings,'google_places_api_key','SYNTHETIC_TEST_KEY')
    monkeypatch.setattr(care.httpx,'AsyncClient',Provider)
    token=care.photo_token('places/fixture/photos/fixture')
    if allowed:
        response=asyncio.run(care.place_photo(token))
        assert response.status_code==307 and response.headers['location']==uri
        assert response.headers['cache-control']=='no-store'
    else:
        with pytest.raises(HTTPException):asyncio.run(care.place_photo(token))
    assert calls[0][1]['headers']['X-Goog-Api-Key']=='SYNTHETIC_TEST_KEY'
    assert 'SYNTHETIC_TEST_KEY' not in calls[0][0]
