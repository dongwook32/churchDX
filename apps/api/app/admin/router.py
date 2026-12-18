from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.auth.session import Admin

router = APIRouter(prefix="/api/admin")


class Member(BaseModel):
    status: Literal["approved", "disabled", "pending"]
    role: Literal["admin", "member"]
    teams: dict[UUID, Literal["member", "staff"]]


class Department(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    id: UUID | None = None


@router.get("/users")
def members(user: Admin):
    profiles = {p["id"]: p for p in user.rows("profiles")}
    roles = user.rows("department_memberships")
    return [
        dict(
            **profiles[m["user_id"]],
            role=m["role"],
            status=m["status"],
            teams={
                r["department_id"]: r["role"]
                for r in roles
                if r["user_id"] == m["user_id"]
            },
        )
        for m in user.rows("church_memberships", church_id=user.c)
    ]


@router.patch("/users/{uid}")
def change(user: Admin, uid: UUID, f: Member):
    user.rpc(
        "manage_member",
        person=str(uid),
        state=f.status,
        level=f.role,
        teams=f.model_dump(mode="json")["teams"],
    )
    return {"ok": True}


@router.post("/departments")
def department(user: Admin, f: Department):
    user.rpc("manage_department", label=f.name, dept=str(f.id) if f.id else None)
    return {"ok": True}


@router.get("/stats")
def stats(user: Admin):
    counts = {}
    for state in ["published", "reviewing", "draft", "archived"]:
        r = user.request(
            "GET",
            "documents",
            params={"status": "eq." + state, "select": "id", "limit": 1},
            headers={"Prefer": "count=exact"},
        )
        counts[state] = int(r.headers["content-range"].split("/")[-1])
    return dict(
        counts=counts, logs=user.rows("audit_logs", order="created_at.desc", limit=40)
    )


@router.post("/documents/{doc}/index")
def index_document(user: Admin, doc: UUID):
    from app.search.vectors import index

    return index(user, doc)
