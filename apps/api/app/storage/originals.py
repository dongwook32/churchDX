"""Isolate object storage. Only the validated upload requires elevated credentials."""

import httpx
from fastapi import HTTPException

from app.core.config import settings

BASE = "/storage/v1/object/church-originals/"


def upload(path, data, mime):
    key = settings.supabase_secret_key
    headers = {"apikey": key, "Content-Type": mime, "Cache-Control": "0"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    r = httpx.post(
        settings.supabase_url + BASE + path, content=data, headers=headers, timeout=30
    )
    if not r.is_success:
        raise HTTPException(502, "원본 보관에 실패했습니다.")


def download(user, path):
    r = user.client.get(BASE + path)
    if not r.is_success:
        raise HTTPException(404, "원본을 찾을 수 없습니다.")
    return r.content
