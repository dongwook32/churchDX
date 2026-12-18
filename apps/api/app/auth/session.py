from typing import Annotated
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings


class Session:
    """One HTTP client per request. Never share or refresh a different user's token."""

    def __init__(self, client):
        self.client = client
        res = client.get("/auth/v1/user")
        if not res.is_success:
            raise HTTPException(401, "다시 로그인해 주세요.")
        self.uid = str(UUID(res.json()["id"]))
        rows = self.rows("church_memberships", user_id=self.uid)
        if not rows or rows[0]["status"] != "approved":
            raise HTTPException(
                403, "승인된 계정만 이용할 수 있습니다. 교회 관리자에게 문의해 주세요."
            )
        self.c = rows[0]["church_id"]
        self.admin = rows[0]["role"] == "admin"
        self.teams = {
            m["department_id"]: m["role"]
            for m in self.rows("department_memberships", user_id=self.uid)
        }

    def request(self, method, resource, **kwargs):
        res = self.client.request(method, "/rest/v1/" + resource, **kwargs)
        if res.status_code == 401:
            raise HTTPException(401, "로그인이 만료되었습니다.")
        if res.status_code == 403:
            raise HTTPException(403, "권한이 없습니다.")
        if not res.is_success:
            raise HTTPException(
                409 if res.status_code < 500 else 502,
                "자료 처리에 실패했습니다. 입력값과 권한을 확인해 주세요.",
            )
        return res

    def rows(self, table, select="*", order=None, limit=1000, **filters):
        params = {
            "select": select,
            "limit": limit,
            **{k: "eq." + str(v) for k, v in filters.items()},
        }
        if order:
            params["order"] = order
        return self.request("GET", table, params=params).json()

    def one(self, table, **filters):
        rows = self.rows(table, **filters)
        if not rows:
            raise HTTPException(404, "요청한 자료를 찾을 수 없습니다.")
        return rows[0]

    def rpc(self, name, **params):
        return self.request("POST", "rpc/" + name, json={"c": self.c, **params})

    def audit(self, action, subject=None):
        self.rpc("record_activity", activity=action, subject=subject)

    def catalog(self):
        return dict(
            departments=self.rows("departments", church_id=self.c, order="name"),
            types=self.rows("document_types", church_id=self.c, order="name"),
        )

    def can_edit(self, dept):
        return self.admin or self.teams.get(str(dept)) == "staff"


def authenticate(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
):
    headers = {
        "apikey": settings.supabase_publishable_key,
        "Authorization": f"Bearer {credentials.credentials}",
    }
    with httpx.Client(
        base_url=settings.supabase_url, headers=headers, timeout=15
    ) as client:
        yield Session(client)


User = Annotated[Session, Depends(authenticate)]


def require_admin(user: User):
    if not user.admin:
        raise HTTPException(403, "관리자만 이용할 수 있습니다.")
    return user


Admin = Annotated[Session, Depends(require_admin)]
