from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.auth.session import User
from app.rag.answer import answer, source

router = APIRouter(prefix="/api/chat")


class Ask(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=500)
    session_id: UUID | None = None
    external_consent: bool = False
    route: Literal["auto", "semantic", "hybrid"] = "auto"


@router.get("/sessions")
def sessions(user: User):
    rows = user.rows(
        "chat_sessions",
        "id,created_at,chat_messages(question,created_at)",
        order="created_at.desc",
        limit=50,
    )
    return [
        {
            "id": s["id"],
            "title": min(s["chat_messages"], key=lambda m: m["created_at"])["question"],
        }
        for s in rows
        if s["chat_messages"]
    ]


@router.get("/sessions/{sid}")
def turns(user: User, sid: UUID):
    user.one("chat_sessions", id=sid)
    rows = user.rows("chat_messages", session_id=sid, order="created_at")
    for m in rows:
        evidence = []
        for k in m["sources"]:
            p = user.one("document_chunks", id=k)
            d = user.one("documents", id=p["document_id"], status="published")
            evidence.append(source(d, p))
        m["sources"] = evidence
    return rows


@router.post("")
def ask(user: User, f: Ask):
    question = f.question
    sid = str(f.session_id) if f.session_id else None
    if sid:
        user.one("chat_sessions", id=sid)
        prev = user.rows(
            "chat_messages", session_id=sid, order="created_at.desc", limit=1
        )
        if prev and prev[0]["status"] == "clarification":
            question = prev[0]["question"] + " " + question
    result = answer(
        user, question, f.external_consent and question == f.question, f.route
    )
    if not sid:
        sid = user.request(
            "POST",
            "chat_sessions",
            json={"church_id": user.c},
            headers={"Prefer": "return=representation"},
        ).json()[0]["id"]
    user.request(
        "POST",
        "chat_messages",
        json={
            **result,
            "session_id": sid,
            "question": f.question,
            "sources": [p["chunk_id"] for p in result["sources"]],
        },
    )
    user.audit("chat", sid)
    return dict(**result, session_id=sid, question=f.question)
