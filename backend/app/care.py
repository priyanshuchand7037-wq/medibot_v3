import math
import time
import asyncio
import base64
import hashlib
import hmac
import json
import re
import secrets
from urllib.parse import urlparse
import httpx
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse
from .config import settings
router=APIRouter()
cache={}
Category = Literal['general','dental','hospital']
GOOGLE_TYPES = {'general':['doctor','hospital','medical_clinic'], 'dental':['dentist','dental_clinic'], 'hospital':['hospital']}
PHOTO_SECRET=secrets.token_bytes(32)


def photo_token(name):
    if not isinstance(name,str) or not re.fullmatch(r'places/[\w-]+/photos/[\w-]+',name) or len(name)>3000:return None
    payload=base64.urlsafe_b64encode(json.dumps({'name':name,'exp':int(time.time())+900}).encode()).decode().rstrip('=')
    signature=hmac.new(PHOTO_SECRET,payload.encode(),hashlib.sha256).hexdigest()
    return payload+'.'+signature


@router.get('/care/photo')
async def place_photo(token:str=Query(max_length=5000)):
    if not settings.google_places_api_key:raise HTTPException(503,'Place photos are not configured.')
    try:
        payload,signature=token.rsplit('.',1)
        if not hmac.compare_digest(signature,hmac.new(PHOTO_SECRET,payload.encode(),hashlib.sha256).hexdigest()):raise ValueError()
        decoded=json.loads(base64.urlsafe_b64decode(payload+'='*(-len(payload)%4)))
        name=decoded['name']
        if decoded['exp']<time.time() or not photo_token(name):raise ValueError()
    except (ValueError,KeyError,TypeError):
        raise HTTPException(400,'Photo link expired or is invalid. Search again.') from None
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            result=await client.get(f'https://places.googleapis.com/v1/{name}/media',
                params={'maxWidthPx':800,'skipHttpRedirect':'true'},headers={'X-Goog-Api-Key':settings.google_places_api_key})
        result.raise_for_status()
        uri=result.json()['photoUri']
        parsed=urlparse(uri)
        if parsed.scheme!='https' or not parsed.hostname or not any(parsed.hostname==h or parsed.hostname.endswith('.'+h) for h in ('googleusercontent.com','ggpht.com')) or settings.google_places_api_key in uri:
            raise ValueError()
        # Send only the key-free Google image URL to the browser; never persist photos/names.
        return RedirectResponse(uri,status_code=307,headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    except (httpx.HTTPError,ValueError,KeyError,TypeError,AttributeError):
        raise HTTPException(503,'Google photo unavailable. This key may not support Place Photos.') from None


@router.get('/care/config')
def configuration():
    return {'provider':'google' if settings.google_places_api_key else 'osm'}


async def google_nearby(lat,lon,category):
    # Never cache Google content or forward the user's free-text health problem.
    fields='places.id,places.displayName,places.formattedAddress,places.location,places.primaryTypeDisplayName,places.rating,places.userRatingCount,places.nationalPhoneNumber,places.regularOpeningHours,places.googleMapsUri,places.attributions,places.businessStatus,places.photos'
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            result=await client.post('https://places.googleapis.com/v1/places:searchNearby',
                headers={'X-Goog-Api-Key':settings.google_places_api_key,'X-Goog-FieldMask':fields},
                json={'includedTypes':GOOGLE_TYPES[category],'maxResultCount':20,'rankPreference':'DISTANCE',
                      'locationRestriction':{'circle':{'center':{'latitude':lat,'longitude':lon},'radius':5000.0}}})
        if result.status_code==429:
            raise HTTPException(429,'Google Places quota has been reached. Try later or open Google Maps below.')
        if result.status_code in (400,401,403):
            raise HTTPException(503,'Google Places could not authorize this request. Check the backend key, enable Places API (New), and check billing or Demo Key eligibility and key restrictions.')
        result.raise_for_status()
        payload=result.json()
        raw=payload.get('places',[])
        if not isinstance(raw,list) or payload.get('error'):raise ValueError('Invalid places response')
        places=[]
        for p in raw:
            loc=p.get('location',{})
            if 'latitude' not in loc or 'longitude' not in loc or not p.get('id'):continue
            photo=next(iter(p.get('photos') or []),{})
            token=photo_token(photo.get('name'))
            places.append({'id':p['id'],'name':p.get('displayName',{}).get('text','Unnamed place'),
                'address':p.get('formattedAddress') or 'Address not listed',
                'lat':loc['latitude'],'lon':loc['longitude'],'distance_km':distance(lat,lon,loc['latitude'],loc['longitude']),
                'kind':p.get('primaryTypeDisplayName',{}).get('text','Care facility'),
                'rating':p.get('rating'),'rating_count':p.get('userRatingCount'),
                'phone':p.get('nationalPhoneNumber') or 'Not listed',
                'hours':' · '.join(p.get('regularOpeningHours',{}).get('weekdayDescriptions',[])) or 'Not listed',
                'speciality':'Confirm treatment availability directly',
                'business_status':p.get('businessStatus','Unknown').replace('_',' ').title(),
                'maps_url':p.get('googleMapsUri'), 'attributions':p.get('attributions',[]),
                'photo_path':'/care/photo?token='+token if token else None,
                'photo_authors':photo.get('authorAttributions',[]) if token else []})
        return {'places':places,'provider':'google','attribution':'Google Maps'}
    except HTTPException:raise
    except (httpx.HTTPError,ValueError,KeyError,TypeError,AttributeError):
        raise HTTPException(503,'Google Places is unavailable or returned an unusable result. Open Google Maps below or try later.') from None

def distance(a,b,c,d):
    a,b,c,d=map(math.radians,[a,b,c,d])
    return round(6371*2*math.asin(min(1,math.sqrt(math.sin((c-a)/2)**2+math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2))),2)

@router.get('/care/nearby')
async def nearby(lat:float=Query(ge=-90,le=90),lon:float=Query(ge=-180,le=180),category:Category='general'):
    if settings.google_places_api_key:return await google_nearby(lat,lon,category)
    key=(round(lat,3),round(lon,3),category)
    if key in cache and cache[key][0]>time.monotonic()-300:return cache[key][1]
    types={'general':'hospital|clinic|doctors','dental':'dentist','hospital':'hospital'}[category]
    query=f'[out:json][timeout:20];nwr["amenity"~"^({types})$"](around:5000,{lat},{lon});out center tags 60;'
    elements=None
    async with httpx.AsyncClient(timeout=20) as client:
        for attempt in range(2):
            try:
                result=await client.get('https://overpass.private.coffee/api/interpreter',params={'data':query},headers={'User-Agent':'MedibotV3 educational care finder'})
                result.raise_for_status()
                payload=result.json()
                if not isinstance(payload,dict) or not isinstance(payload.get('elements'),list) or payload.get('remark'):
                    raise ValueError('Incomplete map response')
                elements=payload['elements']
                break
            except (httpx.HTTPError,ValueError):
                if attempt==0:await asyncio.sleep(.5)
    if elements is None:
        raise HTTPException(503,'The hospital-listing service is temporarily unavailable after retrying. Your location was accepted. Open Google Maps below to search nearby care.')
    places=[]
    for e in elements:
        t=e.get('tags',{});p=e.get('center',e)
        if not t.get('name') or 'lat' not in p:continue
        places.append({'id':str(e.get('type','place'))+str(e['id']),'name':t['name'],'lat':p['lat'],'lon':p['lon'],
                       'address':', '.join(t[k] for k in ['addr:housenumber','addr:street','addr:suburb','addr:city','addr:postcode'] if t.get(k)) or 'Address not supplied by the map source',
                       'distance_km':distance(lat,lon,p['lat'],p['lon']),'rating':None,'kind':t.get('amenity'),
                       'phone':t.get('phone',t.get('contact:phone','Not listed')),'hours':t.get('opening_hours','Not listed'),
                       'speciality':t.get('healthcare:speciality','Not verified')})
    response={'places':sorted(places,key=lambda p:p['distance_km'])[:20],'provider':'osm','attribution':'© OpenStreetMap contributors. Straight-line distances. Listings, hours and treatment availability are unverified. Ratings are unavailable from this source.'}
    if len(cache)>100:cache.clear()
    cache[key]=(time.monotonic(),response)
    return response
