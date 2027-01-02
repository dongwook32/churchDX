"""Idempotent provisioning for an isolated local CLI project only."""

import argparse
import os
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from dotenv import load_dotenv

from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fixtures.catalog import CHURCHES, DEPTS, TYPES, USERS, catalog


def key(label):
    return str(uuid5(NAMESPACE_URL, "church-dx-demo/" + label))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="격리된 회귀 테스트용 자료 41건 생성")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    url = os.environ["SUPABASE_URL"]
    if (
        os.getenv("APP_ENV") != "development"
        or url != "http://127.0.0.1:54321"
        or len(os.getenv("DEMO_PASSWORD", "")) < 12
    ):
        raise SystemExit("로컬 개발 전용입니다. URL과 12자 이상 비밀번호를 확인하세요.")
    sb = create_client(url, os.environ["SUPABASE_SECRET_KEY"])

    def up(name, rows, conflict="id"):
        sb.table(name).upsert(rows, on_conflict=conflict).execute()

    churches = [key(f"church{i}") for i in range(2)]
    for i, c in enumerate(churches):
        up("churches", dict(id=c, name=CHURCHES[i]))
        for name, labels in [("departments", DEPTS), ("document_types", TYPES)]:
            up(
                name,
                [dict(id=key(c + label), church_id=c, name=label) for label in labels],
            )
    existing = {u.email: u for u in sb.auth.admin.list_users(per_page=1000)}
    for prefix, (name, role, status, teams) in USERS.items():
        c = churches[int(prefix == "other-church")]
        email = prefix + "@example.test"
        user = existing.get(email)
        if user and not user.app_metadata.get("church_dx_seed"):
            raise SystemExit("기존 계정과 충돌합니다.")
        if not user:
            user = sb.auth.admin.create_user(
                dict(
                    email=email,
                    password=os.environ["DEMO_PASSWORD"],
                    email_confirm=True,
                    app_metadata={"church_dx_seed": True},
                )
            ).user
        uid = str(user.id)
        if prefix == "admin":
            admin = uid
        if prefix == "other-church":
            other = uid
        up("profiles", dict(id=uid, name=name, email=email))
        up(
            "church_memberships",
            dict(church_id=c, user_id=uid, role=role, status=status),
            "church_id,user_id",
        )
        for idx, level in teams.items():
            up(
                "department_memberships",
                dict(
                    church_id=c,
                    user_id=uid,
                    department_id=key(c + DEPTS[idx]),
                    role=level,
                ),
                "department_id,user_id",
            )
    bucket = sb.storage.from_("church-originals")
    docs = catalog()
    # Preserve the original numbering so compact and full seeds share IDs.
    selected = {12, 13, 26, 27, 31, 40}  # 주보, 설교, 계획·결산, 봉사, 다른 교회
    for i, row in enumerate(docs):
        if not args.full and i not in selected:
            continue
        c = churches[row.pop("church")]
        doc = key(f"document{i}")
        uploader = admin if c == churches[0] else other
        path = f"{c}/{uploader}/{doc}"
        raw = row.pop("text")
        bucket.upload(
            path,
            raw.encode(),
            {"content-type": "text/plain", "upsert": "true", "cache-control": "0"},
        )
        up(
            "documents",
            dict(
                id=doc,
                church_id=c,
                uploaded_by=uploader,
                external_ai_allowed=False,
                department_id=key(c + DEPTS[row.pop("department")]),
                document_type_id=key(c + TYPES[row.pop("kind")]),
                file_name=row["title"] + ".txt",
                storage_path=path,
                mime_type="text/plain",
                **row,
            ),
        )
        up(
            "document_chunks",
            dict(
                id=key(raw), document_id=doc, chunk_index=0, content=raw, embedding=None
            ),
            "document_id,chunk_index",
        )
    print(f"{len(USERS)}개 계정, {len(docs) if args.full else len(selected)}개 문서와 원본 준비 완료")


if __name__ == "__main__":
    main()
