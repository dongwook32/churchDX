// The build prepends a map of static public assets. Only configured servers can receive tokens.
const pages = /^\/(?:index\.html|dashboard|login|chat|admin|settings|documents(?:\/(?:upload|[\da-f-]{36}))?)?\/?$/i;
const routes = {
  GET: /^\/api\/(?:me|overview|documents(?:\/[\da-f-]{36}(?:\/(?:download|preview))?)?|chat\/sessions(?:\/[\da-f-]{36})?|admin\/(?:stats|users))$/,
  POST: /^\/api\/(?:chat|search|documents(?:\/extract)?|admin\/(?:departments|documents\/[\da-f-]{36}\/index))$/,
  PATCH: /^\/api\/(?:documents|admin\/users)\/[\da-f-]{36}$/,
};
const defaults = {
  "Cache-Control":"private, no-store",
  "Referrer-Policy":"no-referrer",
  "X-Content-Type-Options":"nosniff",
  "X-Robots-Tag":"noindex, nofollow",
};
function error(status, message) {
  return Response.json({detail:message, message}, {status, headers:defaults});
}
function render(path,head) {
  const file=files[pages.test(path)?"/index.html":path];
  if (!file) return error(404,"페이지를 찾을 수 없습니다.");
  const [type,base64]=file;
  const headers = new Headers(defaults);
  headers.set("Content-Type",type);
  if(path.startsWith("/assets/")) headers.set("Cache-Control","public,max-age=31536000,immutable");
  if(type.startsWith("text/html")) {
    headers.set("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src blob:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'");
  }
  const body=head ? null : Uint8Array.from(atob(base64),ch=>ch.charCodeAt(0));
  return new Response(body,{headers});
}
function origin(value) {
  const url=new URL(value);
  if (url.protocol!=="https:" || url.username || url.password || url.pathname!=="/" || url.search || url.hash)
    throw Error("Invalid origin");
  return url.origin;
}
export default {
  async fetch(request,env) {
    const url=new URL(request.url);
    const path=url.pathname;
    const method=request.method;
    const token=path==="/auth/v1/token" && method==="POST";
    const logout=path==="/auth/v1/logout" && method==="POST";
    const auth=token || logout || (path==="/auth/v1/user" && method==="GET");
    const health=path==="/health" && method==="GET";
    const api=Object.hasOwn(routes,method) && routes[method].test(path);
    if (!auth && !api && !health) {
      if (method!=="GET" && method!=="HEAD") return error(405,"허용되지 않는 요청입니다.");
      return render(path,method==="HEAD");
    }
    const source=request.headers.get("Origin");
    if (source && source!==url.origin) return error(403,"허용된 웹앱에서만 이용할 수 있습니다.");
    const bearer=request.headers.get("Authorization")||"";
    if (!token && !health && !/^Bearer [A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(bearer))
      return error(401,"로그인이 필요합니다.");
    const limit=auth?16384:(path==="/api/documents"||path==="/api/documents/extract"?13*1024*1024:1024*1024);
    if (Number(request.headers.get("Content-Length")||0)>limit) return error(413,"요청이 너무 큽니다.");
    const headers=new Headers();
    if(!token && !health) headers.set("Authorization",bearer);
    const contentType=request.headers.get("Content-Type");
    if(contentType) headers.set("Content-Type",contentType);
    let query=api?url.search:"";
    let body=method==="GET"?undefined:request.body;
    if(token) {
      const grant=url.searchParams.get("grant_type");
      if(grant!=="password"&&grant!=="refresh_token")return error(400,"지원하지 않는 인증 방식입니다.");
      query="?grant_type="+grant;
      let v;
      try {v=await request.json();} catch {return error(400,"로그인 입력을 확인하세요.");}
      if(grant==="password"){
        if(typeof v?.email!=="string"||typeof v?.password!=="string"||!v.email||!v.password)
          return error(400,"이메일과 비밀번호를 입력하세요.");
        body=JSON.stringify({email:v.email,password:v.password});
      }else{
        if(typeof v?.refresh_token!=="string"||!v.refresh_token) return error(400,"다시 로그인해 주세요.");
        body=JSON.stringify({refresh_token:v.refresh_token});
      }
      headers.set("Content-Type","application/json");
    }
    if(logout) query="?scope=local";
    const unavailable=()=>error(503,"교회 서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.");
    try {
      const upstream=origin(auth?env.SUPABASE_URL:env.CHURCH_API_URL);
      if(auth){
        const key=env.SUPABASE_PUBLISHABLE_KEY;
        if(!upstream.endsWith(".supabase.co")||!key?.startsWith("sb_publishable_"))return unavailable();
        headers.set("apikey",key);
      } else if(!upstream.endsWith(".onrender.com")) return unavailable();
      const r=await fetch(upstream+path+query,{method,headers,body,redirect:"manual"});
      // Distinguish a known application failure from a sleeping Render instance.
      // Never forward an upstream HTML error, internal traceback or storage details.
      if (api && (r.status===502 || r.status===503) &&
          r.headers.get("Content-Type")?.includes("application/json")) {
        const detail=(await r.json())?.detail;
        if (["원본 보관에 실패했습니다.","자료 저장소의 응답이 지연되고 있습니다.",
             "자료 처리에 실패했습니다. 입력값과 권한을 확인해 주세요."].includes(detail))
          return error(r.status,detail);
      }
      if(r.status>=500||r.status>=300&&r.status<400)return unavailable();
      const out=new Headers(defaults);
      for(const k of ["Content-Type","Content-Disposition","Retry-After"]){
        if(r.headers.has(k))out.set(k,r.headers.get(k));
      }
      if(r.status!==204 && !out.get("Content-Type")?.includes("application/json") &&
         !(path.endsWith("/download") && r.ok)) return unavailable();
      return new Response(r.body,{status:r.status,headers:out});
    }catch {return unavailable();}
  }
};
