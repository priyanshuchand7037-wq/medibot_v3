import {test} from 'node:test';
import assert from 'node:assert/strict';
import {onRequest} from '../functions/api/[[path]].ts';

test('proxy blocks unrelated routes, unsupported methods and insecure backends',async()=>{
  assert.equal((await onRequest({request:new Request('https://medibot.example/api/anything'),env:{BACKEND_ORIGIN:'https://backend.example'}})).status,404);
  assert.equal((await onRequest({request:new Request('https://medibot.example/api/auth/login',{method:'DELETE'}),env:{BACKEND_ORIGIN:'https://backend.example'}})).status,405);
  assert.equal((await onRequest({request:new Request('https://medibot.example/api/health'),env:{BACKEND_ORIGIN:'http://insecure.example'}})).status,503);
});

test('proxy forwards cookies and CSRF without trusting client proxy credentials; response is never cached',async()=>{
  const original=globalThis.fetch;let observed;
  globalThis.fetch=async(url,options)=>{observed={url,options};return new Response('{"ok":true}',{headers:{'Set-Cookie':'__Host-medibot-session=fixture; Secure; HttpOnly; Path=/; SameSite=Lax','Cache-Control':'public','Access-Control-Allow-Origin':'*'}});};
  try{
    const response=await onRequest({request:new Request('https://medibot.example/api/auth/preferences',{method:'POST',body:'{}',headers:{Cookie:'fixture_cookie','Content-Type':'application/json','X-CSRF-Token':'fixture_csrf','Origin':'https://medibot.example','X-Medibot-Proxy-Secret':'forged','CF-Connecting-IP':'192.0.2.1'}}),env:{BACKEND_ORIGIN:'https://backend.example',PROXY_SHARED_SECRET:'SYNTHETIC_PROXY_SECRET'}});
    assert.equal(observed.url.href,'https://backend.example/auth/preferences');
    assert.equal(observed.options.headers.get('Cookie'),'fixture_cookie');
    assert.equal(observed.options.headers.get('X-CSRF-Token'),'fixture_csrf');
    assert.equal(observed.options.headers.get('X-Medibot-Proxy-Secret'),'SYNTHETIC_PROXY_SECRET');
    assert.equal(observed.options.headers.get('X-Medibot-Client-IP'),'192.0.2.1');
    assert.equal(response.headers.get('Cache-Control'),'no-store');
    assert.match(response.headers.get('Set-Cookie'),/HttpOnly/);
    assert.equal(response.headers.has('Access-Control-Allow-Origin'),false);
  }finally{globalThis.fetch=original;}
});

test('proxy reports wake-up failures without exposing upstream exception',async()=>{
  const original=globalThis.fetch;
  globalThis.fetch=async()=>{throw new Error('SYNTHETIC_PRIVATE_DIAGNOSTIC');};
  try{
    const response=await onRequest({request:new Request('https://medibot.example/api/health'),env:{BACKEND_ORIGIN:'https://backend.example'}});
    assert.equal(response.status,503);assert.doesNotMatch(await response.text(),/PRIVATE_DIAGNOSTIC/);
  }finally{globalThis.fetch=original;}
});
