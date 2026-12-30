"""Serve the PWA and the existing API on one origin."""
from html import escape
from pathlib import Path
from urllib.parse import urlparse

from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.main import app

assets = Path(__file__).resolve().parent / "web"
url = urlparse(settings.supabase_url)
key = settings.supabase_publishable_key
if settings.app_env == "production" and (
    url.scheme != "https" or not url.hostname or url.hostname in {"127.0.0.1", "localhost"}
):
    raise RuntimeError("배포용 Supabase HTTPS 주소를 확인하세요.")
if not key or key == settings.supabase_secret_key or key.startswith("sb_secret_"):
    raise RuntimeError("Supabase 공개 키 설정을 확인하세요.")
if not key.startswith("sb_publishable_"):
    import jwt

    # Classify a legacy public configuration value, never authenticate a user here.
    if jwt.decode(key, options={"verify_signature": False}).get("role") != "anon":
        raise RuntimeError("기존 키 형식은 anon 키만 사용할 수 있습니다.")

config = (
    f'<meta name="church-url" content="{escape(settings.supabase_url)}">'
    f'<meta name="church-key" content="{escape(key)}">'
)
html = (assets / "index.html").read_text("utf8").replace("</head>", config + "</head>")


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
@app.get("/login", include_in_schema=False)
@app.get("/dashboard", include_in_schema=False)
@app.get("/chat", include_in_schema=False)
@app.get("/admin", include_in_schema=False)
@app.get("/settings", include_in_schema=False)
@app.get("/documents", include_in_schema=False)
@app.get("/documents/{document}", include_in_schema=False)
def web_entry():
    return HTMLResponse(html, headers={"X-Robots-Tag": "noindex, nofollow"})


app.mount("/", StaticFiles(directory=assets), name="web")
