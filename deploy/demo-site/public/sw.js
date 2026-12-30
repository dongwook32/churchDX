// Only an offline notice lives in the worker. Never store documents or responses.
self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET" || request.mode !== "navigate") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin ||
      !/^\/(?:login|dashboard|chat|settings|admin|documents(?:\/[^/]+)?)?\/?$/.test(url.pathname)) return;

  event.respondWith(
    fetch(request, { cache: "no-store" }).catch(() => new Response(
      `<!doctype html><html lang="ko"><head>
        <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>교회GPT · 연결 확인</title>
        <style>
          body{margin:0;min-height:100dvh;display:grid;place-items:center;background:#f6f8fa;
            color:#17384d;font:16px/1.6 system-ui;word-break:keep-all;text-align:center}
          main{padding:24px}b{color:#087d70}h1{font-size:24px}p{max-width:340px}
          a{display:inline-block;background:#087d70;color:white;text-decoration:none;
            border-radius:10px;padding:12px 24px;margin-top:8px}
        </style></head><body><main><b>교회GPT</b><h1>서버에 연결할 수 없습니다</h1>
        <p>문서와 대화는 연결된 상태에서만 열 수 있습니다. 네트워크 연결을 확인해 주세요.</p>
        <a href="">다시 시도</a></main></body></html>`,
      { status: 503, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } },
    )),
  );
});
