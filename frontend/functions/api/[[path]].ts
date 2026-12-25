// Same-origin proxy: cookies stay first-party on the Pages domain.
interface Env { BACKEND_ORIGIN: string; PROXY_SHARED_SECRET?: string }
export const onRequest = async ({request,env}: {request:Request;env:Env}) => {
  if (!['GET','POST','OPTIONS'].includes(request.method)) return new Response('Method not allowed',{status:405});
  const incoming=new URL(request.url), path=incoming.pathname.slice(4);
  if (!/^\/(?:auth\/|history(?:\/|$)|health$|chat$|care\/|reports\/|skin$|sources$)/.test(path)) return new Response('Not found',{status:404});
  let base:URL;
  try {base=new URL(env.BACKEND_ORIGIN);if(base.protocol!=='https:')throw new Error();}
  catch {return Response.json({detail:'Backend proxy is not configured.'},{status:503});}
  const target=new URL(path+incoming.search,base.origin);
  const headers=new Headers();
  for(const name of ['content-type','cookie','x-csrf-token','origin','accept']) {
    const value=request.headers.get(name);if(value)headers.set(name,value);
  }
  if(env.PROXY_SHARED_SECRET){headers.set('X-Medibot-Proxy-Secret',env.PROXY_SHARED_SECRET);headers.set('X-Medibot-Client-IP',request.headers.get('CF-Connecting-IP')||'unknown');}
  try {
    const upstream=await fetch(target,{method:request.method,headers,body:request.method==='POST'?request.body:undefined,redirect:'manual'});
    const responseHeaders=new Headers(upstream.headers);
    responseHeaders.set('Cache-Control','no-store');
    responseHeaders.delete('access-control-allow-origin');
    responseHeaders.delete('access-control-allow-credentials');
    return new Response(upstream.body,{status:upstream.status,headers:responseHeaders});
  } catch {return Response.json({detail:'The backend may be waking up. Try again in a moment.'},{status:503,headers:{'Cache-Control':'no-store'}});}
};
