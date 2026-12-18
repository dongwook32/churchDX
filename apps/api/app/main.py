import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.admin import router as admin
from app.auth.session import User
from app.core.config import settings
from app.documents import router as documents
from app.rag import router as chat

app = FastAPI(title="휘경교회 · 교회GPT", version="1.0")
for module in [admin, documents, chat]:
    app.include_router(module.router)


@app.middleware("http")
async def prevent_cache(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(httpx.HTTPError)
async def unavailable(request, exc):
    return JSONResponse({"detail": "자료 저장소의 응답이 지연되고 있습니다."}, 503)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "입력 형식이나 길이를 확인해 주세요."}, 422)


@app.get("/health")
def health():
    return {"ok": True, "mode": "live" if settings.live else "demo"}


@app.get("/api/me")
def me(user: User):
    return dict(
        **user.one("profiles", id=user.uid),
        church=user.one("churches", id=user.c),
        teams=user.teams,
        role="admin"
        if user.admin
        else "staff"
        if "staff" in user.teams.values()
        else "member",
        mode=health()["mode"],
        **user.catalog(),
    )
