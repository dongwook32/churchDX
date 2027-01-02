"""Disposable demo rows only. Every API request uses an actual GoTrue access token."""

import json
import os
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

import httpx
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from supabase import create_client

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
if (
    os.getenv("APP_ENV") != "development"
    or os.getenv("SUPABASE_URL") != "http://127.0.0.1:54321"
):
    pytest.skip("격리된 CLI 프로젝트에서만 실행", allow_module_level=True)
from io import BytesIO

from app.core.config import settings
from app.documents.router import extract
from app.main import app
from app.rag import answer as rag
from fastapi import UploadFile
from pypdf import PdfWriter
from fixtures.formats import MIME, sample
from fixtures.word import DOCX_MIME, make_docx

API = settings.supabase_url
KEY = settings.supabase_publishable_key
QUESTION = "청소년부 수련회 예산과 실제 지출을 비교해줘"


def login(user):
    r = httpx.post(
        API + "/auth/v1/token?grant_type=password",
        headers={"apikey": KEY},
        json={"email": user + "@example.test", "password": os.environ["DEMO_PASSWORD"]},
    )
    r.raise_for_status()
    return TestClient(
        app, headers={"Authorization": "Bearer " + r.json()["access_token"]}
    )


@pytest.fixture(scope="module")
def people():
    return {
        u: login(u)
        for u in [
            "admin",
            "youth-staff",
            "young-adult-staff",
            "member",
            "pending",
            "other-church",
        ]
    }


def raw(client, path, method="GET", **kw):
    headers = {"apikey": KEY}
    if client:
        headers["Authorization"] = client.headers["Authorization"]
    return httpx.request(method, API + path, headers=headers, **kw)


def chat(client, question, **args):
    r = client.post("/api/chat", json=dict(question=question, **args))
    assert r.status_code == 200, r.text
    return r.json()


def find(client, term):
    r = client.get("/api/documents", params={"q": term})
    assert r.status_code == 200, r.text
    return r.json()["items"]


def test_bulletins(people):
    u = people["member"]
    hit = chat(u, "2026년 12월 13일 주보를 찾아줘")
    assert [s["document_date"] for s in hit["sources"]] == ["2026-12-13"]
    rows = chat(u, "2026년 3월 주보를 보여줘")
    assert rows["search_type"] == "structured"
    assert sorted(s["document_date"] for s in rows["sources"]) == [
        "2026-03-" + d for d in ["01", "08", "15", "22", "29"]
    ]
    for source in rows["sources"]:
        assert source["page_number"] is None
        assert u.get(source["original_url"]).content.decode() == source["content"]


def test_compare(people):
    for u in ["admin", "youth-staff"]:
        result = chat(people[u], QUESTION)
        assert "220,000원" in result["answer"] and len(result["sources"]) == 2
    for u in ["young-adult-staff", "member"]:
        r = chat(people[u], QUESTION)
        assert (
            r["status"] == "insufficient"
            and "220,000" not in str(r)
            and not r["sources"]
        )


def test_clarification_and_absence(people):
    u = people["member"]
    assert chat(u, "2030년 달나라 탐사 계획서")["status"] == "insufficient"
    r = chat(u, "수련회 알려줘")
    assert r["clarification_question"]
    result = chat(u, "청소년부 하계", session_id=r["session_id"])
    assert (
        len(result["sources"]) == 1 and "청소년부 하계" in result["sources"][0]["title"]
    )
    assert len(u.get("/api/chat/sessions/" + r["session_id"]).json()) == 2
    assert (
        people["admin"].get("/api/chat/sessions/" + r["session_id"]).status_code == 404
    )


def test_cross_tenant_and_review(people):
    admin = people["admin"]
    assert not find(admin, "테스트교회")
    assert chat(admin, "은하정원")["status"] == "insufficient"
    assert people["other-church"].get("/api/documents").json()["total"] == 1
    assert (
        admin.get("/api/admin/stats").json()["counts"]["published"]
        == admin.get("/api/documents").json()["total"]
    )
    assert not find(admin, "별무리")
    assert chat(people["youth-staff"], "별무리")["status"] == "insufficient"
    assert not find(people["member"], "달빛호수")
    assert not find(people["youth-staff"], "청년부 리더")
    assert not find(people["member"], "관리자 전용")


@pytest.mark.parametrize(
    "owner,term,blocked",
    [
        ("admin", "관리자 전용", "member"),
        ("admin", "청년부 리더", "youth-staff"),
        ("other-church", "은하정원", "admin"),
        ("admin", "12월 13일 주보", "pending"),
    ],
)
def test_rls_storage_direct(people, owner, term, blocked):
    d = find(people[owner], term)[0]
    endpoint = "/api/documents/" + d["id"]
    path = "/storage/v1/object/church-originals/" + d["storage_path"]
    u = people[blocked]
    assert raw(people[owner], path).is_success
    info = path.replace("/object/", "/object/info/authenticated/")
    assert raw(people[owner], info).is_success
    assert not raw(u, info).is_success
    assert not raw(
        people[owner],
        path.replace("/object/", "/object/sign/"),
        "POST",
        json={"expiresIn": 300},
    ).is_success
    for who in (None, u):
        for suffix in ("", "/download"):
            assert (who or TestClient(app)).get(endpoint + suffix).status_code in (
                401,
                403,
                404,
            )
        assert not raw(who, path).is_success
        for table, k in [("documents", "id"), ("document_chunks", "document_id")]:
            r = raw(who, f"/rest/v1/{table}?{k}=eq." + d["id"])
            assert r.status_code in (401, 403) or r.json() == []
    assert not chat(people["member"], "달빛호수")["sources"]


def test_escalation(people):
    u = people["member"]
    me = u.get("/api/me").json()
    assert people["pending"].get("/api/me").status_code == 403
    assert u.get("/api/admin/stats").status_code == 403
    assert (
        u.patch(
            "/api/admin/users/" + me["id"],
            json={"role": "admin", "teams": {}, "status": "approved"},
        ).status_code
        == 403
    )
    assert not raw(
        u,
        "/rest/v1/church_memberships?user_id=eq." + me["id"],
        "PATCH",
        json={"role": "admin"},
    ).is_success
    assert not raw(
        u,
        "/rest/v1/department_memberships",
        "POST",
        json={
            "church_id": me["church"]["id"],
            "department_id": me["departments"][0]["id"],
            "role": "staff",
            "user_id": me["id"],
        },
    ).is_success
    assert not raw(
        u,
        "/rest/v1/rpc/manage_member",
        "POST",
        json={
            "c": me["church"]["id"],
            "person": me["id"],
            "level": "admin",
            "state": "approved",
            "teams": {},
        },
    ).is_success


def test_admin_change(people):
    admin = people["admin"]
    pending = people["pending"]
    p = next(
        x
        for x in admin.get("/api/admin/users").json()
        if x["email"] == "pending@example.test"
    )
    dept = admin.get("/api/me").json()["departments"][0]["id"]

    def change(status, teams):
        r = admin.patch(
            "/api/admin/users/" + p["id"],
            json=dict(status=status, teams=teams, role="member"),
        )
        assert r.is_success, r.text

    try:
        change("approved", {dept: "staff"})
        assert pending.get("/api/me").json()["teams"] == {dept: "staff"}
        change("disabled", {})
        assert pending.get("/api/documents").status_code == 403
    finally:
        change("pending", {})


def test_real_upload_and_revocation(people):
    u = people["youth-staff"]
    me = u.get("/api/me").json()
    dept = next(k for k, v in me["teams"].items() if v == "staff")
    term = "별새" + uuid4().hex[:8]
    data = dict(
        title=term,
        department_id=dept,
        document_date="2026-02-01",
        document_type_id=me["types"][0]["id"],
        status="reviewing",
        visibility="church",
    )

    def add(client, file="demo.txt"):
        return client.post(
            "/api/documents",
            files={"file": (file, (term + " 계획").encode())},
            data={"metadata": json.dumps(data)},
        )

    assert add(people["member"]).status_code == 403
    assert add(people["young-adult-staff"]).status_code == 403
    assert add(u, "test.hwp").status_code == 422
    assert add(u, "test.pdf").status_code == 422
    r = add(u)
    assert r.status_code == 201, r.text
    doc = r.json()["id"]
    path = "/api/documents/" + doc
    member = people["member"]
    try:
        assert not find(u, term) and not find(member, term)
        assert u.patch(path, json={"status": "published"}).is_success
        assert find(login("member"), term)[0]["id"] == doc
        assert term in member.get(path + "/download").content.decode()
        old = chat(member, term)
        sid = "/api/chat/sessions/" + old["session_id"]
        assert member.get(sid).json()[0]["sources"]
        assert u.patch(
            path, json={"parts": [dict(content=term + " 새본문")]}
        ).is_success
        assert "새본문" in chat(member, term)["answer"]
        assert member.get(sid).json() == []
        latest = chat(member, term)
        assert u.patch(path, json={"visibility": "department"}).is_success
        assert member.get(path + "/download").status_code == 404
        assert member.get("/api/chat/sessions/" + latest["session_id"]).json() == []
        assert not raw(
            member,
            "/storage/v1/object/church-originals/" + u.get(path).json()["storage_path"],
        ).is_success
    finally:
        sb = create_client(API, settings.supabase_secret_key)
        sb.storage.from_("church-originals").remove(
            [f"{me['church']['id']}/{me['id']}/{doc}"]
        )
        sb.table("documents").delete().eq("id", doc).execute()


def test_changed_amount(people):
    u = people["admin"]
    hit = find(u, "청소년부 하계 수련회 결산서")[0]
    path = "/api/documents/" + hit["id"]
    content = u.get(path).json()["parts"][0]["content"]
    assert "2,780,000" in content

    def replace(text):
        assert u.patch(path, json={"parts": [{"content": text}]}).is_success

    try:
        replace(content.replace("2,780,000", "2,640,000"))
        changed = chat(people["youth-staff"], QUESTION)
        assert "360,000원" in changed["answer"] and "2,640,000" in str(
            changed["sources"]
        )
    finally:
        replace(content)
    assert "220,000원" in chat(u, QUESTION)["answer"]


def test_external_block(people, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "live")
    monkeypatch.setattr(settings, "allow_external_ai", True)
    monkeypatch.setattr(settings, "openai_api_key", "test-placeholder")
    monkeypatch.setattr(rag, "OpenAI", lambda **kw: pytest.fail("외부 요청 시도"))
    assert chat(people["admin"], "주보", external_consent=True)["mode"] == "demo"
    assert not rag.external(
        "연락처 010-1234-5678", [({"external_ai_allowed": True}, {})], True
    )
    assert not rag.external("주보", [({"external_ai_allowed": True}, {})], False)


def test_pdf_page():
    buf = BytesIO()
    pdf = PdfWriter()
    pdf.add_blank_page(width=300, height=300)
    pdf.write(buf)
    buf.seek(0)
    assert extract(UploadFile(file=buf, filename="scan.pdf"))[2] == [
        dict(content="", page_number=1)
    ]


def test_overview_and_permissions(people):
    for key in ["member", "admin", "other-church", "youth-staff"]:
        u = people[key]
        stats = u.get("/api/overview").json()
        assert (
            sum(stats["counts"].values())
            == stats["total"]
            == u.get("/api/documents").json()["total"]
        )
        assert len(stats["items"]) == min(6, stats["total"])
    u = people["admin"]
    d = find(u, "성탄절 찬양예배 계획서")[0]
    assert u.post("/api/admin/documents/" + d["id"] + "/index").status_code == 404
    assert (
        people["member"].post("/api/admin/documents/" + d["id"] + "/index").status_code
        == 403
    )


def test_no_fake_vectors(people, monkeypatch):
    monkeypatch.setattr(settings, "ai_mode", "live")
    monkeypatch.setattr(settings, "allow_external_ai", True)
    monkeypatch.setattr(settings, "openai_api_key", "test-placeholder")
    from app.search import vectors

    monkeypatch.setattr(
        vectors,
        "OpenAI",
        lambda **kw: pytest.fail("실제 임베딩이 없는 상태에서 질의 전송"),
    )
    for route in ["hybrid", "semantic"]:
        r = chat(
            people["member"], "2026년 3월 주보", route=route, external_consent=True
        )
        assert r["search_type"] == "structured" and r["mode"] == "demo"


def test_additional_readers(people):
    u = people["admin"]
    member = people["member"]
    uid = member.get("/api/me").json()["id"]
    d = find(u, "관리자 전용 내부자료")[0]
    path = "/api/documents/" + d["id"]
    before = u.get(path).json()["readers"]
    assert uid not in before
    try:
        assert u.patch(path, json={"readers": before + [uid]}).is_success
        assert member.get(path + "/download").is_success
        r = chat(member, "달빛호수")
        assert len(r["sources"]) == 1
    finally:
        assert u.patch(path, json={"readers": before}).is_success
    assert member.get(path).status_code == 404
    assert member.get("/api/chat/sessions/" + r["session_id"]).json() == []


@pytest.fixture
def text_pdf():
    from pypdf.generic import ContentStream, DictionaryObject, NameObject

    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    body = ContentStream(None, writer)
    body.set_data(b"BT /F1 14 Tf 10 100 Td (Fictional demo) Tj ET")
    page.replace_contents(body)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_pdf_text(text_pdf):
    pages = extract(UploadFile(file=BytesIO(text_pdf), filename="demo.pdf"))[2]
    assert pages[0] == dict(page_number=1, content="")
    assert pages[1]["page_number"] == 2 and "Fictional demo" in pages[1]["content"]


@pytest.mark.parametrize("invalid", ["unrelated_zip", "doctype"])
def test_invalid_docx(people, invalid):
    if invalid == "unrelated_zip":
        buf = BytesIO()
        with ZipFile(buf, "w", compression=ZIP_DEFLATED) as package:
            package.writestr("notes.txt", "가상 안내문")
        content = buf.getvalue()
    else:
        content = make_docx('<!DOCTYPE w:document [<!ENTITY label "test">]>')
    response = people["admin"].post(
        "/api/documents/extract", files={"file": ("자료.docx", content, DOCX_MIME)}
    )
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("extension", sorted(MIME))
def test_admin_review_and_publish(people, text_pdf, extension):
    admin, member = people["admin"], people["member"]
    me = admin.get("/api/me").json()
    if extension == "pdf":
        original, mime, page, text = text_pdf, "application/pdf", 2, "Fictional demo"
    elif extension == "docx":
        original, mime, page = make_docx(), DOCX_MIME, None
        text = "가상안내문\n토요일 모임\n장소\t교육관"
    elif extension != "txt":
        original, expected = sample(extension)
        mime, page, text = MIME[extension], None, None
    else:
        text = "가상 안내문"
        original, mime, page = text.encode("utf-8-sig"), "text/plain", None
    files = {"file": (f"검수 자료.{extension}", original, mime)}
    extracted = admin.post("/api/documents/extract", files=files)
    assert extracted.status_code == 200, extracted.text
    # Match the editor: skip empty pages, retaining the original page numbers.
    pages = extracted.json()
    if extension == "hwpx":
        visual = admin.post("/api/documents/extract?visual=true", files=files).json()
        assert visual["pages"] == pages
        assert visual["blocks"][1][0][0]["cols"] == 2
        assert "말씀\t오전 11시" in pages[0]["content"]
    if extension == "docx":
        assert len(pages) == 1 and pages[0]["page_number"] is None
    parts = [p for p in pages if p["content"].strip()]
    assert len(parts) == 1 and parts[0]["page_number"] == page
    if text is None:
        text = parts[0]["content"].strip()
        assert expected in text
    else:
        assert list(filter(None, parts[0]["content"].splitlines())) == text.splitlines()
    # The unique term appears only in the reviewed text, never in the original.
    letters = str.maketrans("0123456789", "ghijklmnop")  # Avoid date parsing.
    term = "별빛검수" + uuid4().hex[:12].translate(letters)
    parts[0]["content"] = f"{text} {term}"
    metadata = dict(
        title="가상 검수 자료",
        document_date="2026-02-01",
        department_id=me["departments"][0]["id"],
        document_type_id=me["types"][0]["id"],
        status="reviewing",
        visibility="department",
        keywords=["가상"],
        event_key="",
        external_ai_allowed=False,
        parts=parts,
        readers=[],
    )
    created = admin.post(
        "/api/documents",
        files=files,
        data={"metadata": json.dumps(metadata, ensure_ascii=False)},
    )
    assert created.status_code == 201, created.text
    doc = created.json()["id"]
    path = "/api/documents/" + doc
    session = None
    try:
        review = admin.get("/api/documents", params={"q": term, "manage": "true"})
        assert review.status_code == 200, review.text
        assert [d["id"] for d in review.json()["items"]] == [doc]
        assert not find(admin, term) and not find(member, term)
        assert member.get(path + "/download").status_code == 404
        assert member.get(path + "/preview").status_code == 404
        if extension == "hwpx":
            assert admin.get(path + "/preview").json()["blocks"] == visual["blocks"]
        published = admin.patch(
            path, json={"status": "published", "visibility": "church", "readers": []}
        )
        assert published.status_code == 200, published.text
        assert [d["id"] for d in find(member, term)] == [doc]
        answer = chat(member, term)
        session = answer["session_id"]
        assert answer["status"] == "answered" and term in answer["answer"]
        (source,) = answer["sources"]
        assert source["document_id"] == doc and source["page_number"] == page
        assert source["content"] == parts[0]["content"]
        assert source["original_url"] == path + "/download"
        download = member.get(source["original_url"])
        assert download.status_code == 200 and download.content == original
        assert download.headers["content-type"].split(";")[0] == mime
    finally:
        sb = create_client(API, settings.supabase_secret_key)
        if session:
            sb.table("chat_sessions").delete().eq("id", session).execute()
        sb.storage.from_("church-originals").remove(
            [f"{me['church']['id']}/{me['id']}/{doc}"]
        )
        sb.table("documents").delete().eq("id", doc).execute()


def test_hangul_table_and_thumbnail():
    from base64 import b64decode
    from struct import pack
    from zipfile import ZipFile
    from app.documents.legacy import hwp_blocks
    from app.documents.formats import hangul_image, table_rows

    def record(tag, level, data):
        return pack("<I", tag | level << 10 | len(data) << 20) + data

    section = record(77, 2, bytes(20))
    for i, value in enumerate(["부서", "청년부"]):
        section += record(72, 2, bytes(6) + pack("<4H", i, 0, 1, 1))
        section += record(67, 4, value.encode("utf-16le"))
    section += record(67, 1, "안내".encode("utf-16le"))
    table, text = hwp_blocks(section)
    assert text == "안내"
    assert [c["text"] for c in table_rows(table)[0]] == ["부서", "청년부"]
    png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    for data, expected in [(b"<svg/>", None), (b64decode(png), png)]:
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("Preview/PrvImage.png", data)
        assert hangul_image(buf.getvalue(), "hwpx") == expected
