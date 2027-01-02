from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import APIRouter, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pypdf import PdfReader

from app.auth.session import User
from app.documents.formats import LIMIT, MIME, extract_text, hangul_image
from app.storage import originals

router = APIRouter(prefix="/api")


class QueryFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str = Field("", max_length=120)
    department_id: UUID | None = None
    document_type_id: UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    manage: bool = False
    page: int = Field(1, ge=1)
    size: int = Field(10, ge=1, le=100)


def search(user, f):
    params = f.model_dump(mode="json")
    term = f.q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    query = dict(
        c=user.c,
        q=term,
        dept=params["department_id"],
        kind=params["document_type_id"],
        since=params["date_from"],
        until_date=params["date_to"],
        manage=f.manage,
    )
    res = user.request(
        "POST",
        "rpc/search_documents",
        json=query,
        headers={"Prefer": "count=exact"},
        params={"offset": (f.page - 1) * f.size, "limit": f.size},
    )
    return dict(
        items=res.json(), total=int(res.headers["content-range"].split("/")[-1])
    )


@router.get("/documents")
def listing(user: User, f: QueryFilter = Query()):
    if f.q:
        user.audit("search")
    return search(user, f)


@router.post("/search")
def filtered(user: User, f: QueryFilter):
    user.audit("search")
    return search(user, f)


class Part(BaseModel):
    content: str = Field(min_length=1, max_length=200000)
    page_number: int | None = Field(None, ge=1)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str | None = Field(None, min_length=1, max_length=160)
    department_id: UUID | None = None
    document_type_id: UUID | None = None
    document_date: date | None = None
    visibility: Literal["church", "department", "restricted"] | None = None
    status: Literal["reviewing", "published", "draft", "archived"] | None = None
    keywords: list[str] | None = None
    description: str | None = None
    event_key: str | None = None
    external_ai_allowed: bool | None = None
    readers: list[UUID] | None = None
    parts: list[Part] | None = Field(None, min_length=1, max_length=500)


class Create(Change):
    title: str = Field(min_length=1, max_length=160)
    department_id: UUID
    document_type_id: UUID
    document_date: date
    status: Literal["reviewing", "published"] = "reviewing"


def check_editor(user, dep=None):
    if not user.admin and (
        not user.can_edit(dep) if dep else "staff" not in user.teams.values()
    ):
        raise HTTPException(403, "담당 부서만 등록하거나 수정할 수 있습니다.")


def extract(file, layout=None):
    raw = file.file.read(10485761)
    if not raw or len(raw) > 10485760:
        raise HTTPException(413, "비어 있지 않은 10MB 이하 파일을 선택하세요.")
    ext = Path(file.filename or "").suffix.lower().lstrip(".")
    if ext not in MIME:
        raise HTTPException(422, "지원하지 않는 형식입니다. PDF, DOCX 또는 TXT로 저장해 주세요.")
    try:
        if ext == "pdf":
            if not raw.lstrip().startswith(b"%PDF-"):
                raise ValueError()
            pdf = PdfReader(BytesIO(raw))
            if pdf.is_encrypted:
                raise HTTPException(422, "암호가 없는 PDF를 선택하세요.")
            if not 1 <= len(pdf.pages) <= 100:
                raise HTTPException(422, "PDF는 1~100쪽씩 나눠 등록해 주세요.")
            pages = []
            total = 0
            for number, page in enumerate(pdf.pages, 1):
                content = page.extract_text() or ""
                total += len(content)
                if total > LIMIT:
                    raise OverflowError()
                pages.append(dict(content=content.replace("\0", ""), page_number=number))
        else:
            content = extract_text(raw, ext, layout if ext in ("hwp", "hwpx") else None)
            if len(content) > LIMIT:
                raise OverflowError()
            pages = [dict(content=content.replace("\0", ""), page_number=None)]
    except HTTPException:
        raise
    except OverflowError:
        raise HTTPException(422, "본문이 20만 자를 넘습니다. 파일을 나누어 등록해 주세요.")
    except Exception:
        raise HTTPException(
            422, f"{ext.upper()} 본문을 읽지 못했습니다. 파일 형식과 암호·배포용 설정을 확인하고 일반 문서나 PDF로 다시 저장해 주세요."
        )
    return raw, MIME[ext], pages


def split(pages):
    if sum(len(p["content"]) for p in pages) > 200000:
        raise HTTPException(422, "20만 자 이하로 나눠 주세요.")
    parts = []
    for p in pages:
        text = p["content"].strip()
        parts.extend(
            dict(content=text[i : i + 1800], page_number=p.get("page_number"))
            for i in range(0, len(text), 1800)
        )
    if not 1 <= len(parts) <= 500:
        raise HTTPException(
            422, "본문이 없거나 너무 깁니다. 스캔 파일은 본문을 직접 입력하세요."
        )
    return parts


@router.post("/documents/extract")
def inspect(user: User, file: UploadFile, visual: bool = False):
    check_editor(user)
    if not visual:
        return extract(file)[2]
    blocks = []
    raw, mime, pages = extract(file, blocks)
    ext = next((e for e in ("hwp", "hwpx") if MIME[e] == mime), None)
    return dict(pages=pages, blocks=blocks, png=hangul_image(raw, ext) if ext else None)


@router.get("/documents/{doc}/preview")
def preview(user: User, doc: UUID):
    row = user.one("documents", id=doc)
    ext = next((e for e in ("hwp", "hwpx") if MIME[e] == row["mime_type"]), None)
    if not ext:
        raise HTTPException(422, "한글 문서만 지원합니다.")
    raw = originals.download(user, row["storage_path"])
    user.audit("view", str(doc))
    blocks = []
    try:
        extract_text(raw, ext, blocks)
    except Exception:
        raise HTTPException(422, "원본 미리보기를 만들 수 없습니다.")
    return dict(blocks=blocks, png=hangul_image(raw, ext))


def save(user, doc, meta, parts, readers):
    if not user.admin and (
        readers is not None or meta.get("visibility") == "restricted"
    ):
        raise HTTPException(403, "제한 문서는 관리자만 설정할 수 있습니다.")
    user.rpc("save_document", doc=doc, meta=meta, parts=parts, readers=readers)
    return {"id": doc}


@router.post("/documents", status_code=201)
def create(user: User, file: UploadFile, metadata: str = Form(...)):
    check_editor(user)
    try:
        f = Create.model_validate_json(metadata)
    except ValidationError:
        raise HTTPException(422, "문서 정보와 본문을 확인해 주세요.")
    check_editor(user, f.department_id)
    meta = f.model_dump(mode="json", exclude_none=True)
    readers = meta.pop("readers", None)
    if not user.admin and (readers is not None or f.visibility == "restricted"):
        raise HTTPException(403, "권한이 없습니다.")
    user.one("departments", id=f.department_id)
    user.one("document_types", id=f.document_type_id)
    for reader in readers or []:
        user.one("church_memberships", user_id=reader, church_id=user.c)
    raw, mime, pages = extract(file)
    if (
        mime == "application/pdf"
        and f.parts
        and any(not p.page_number or p.page_number > len(pages) for p in f.parts)
    ):
        raise HTTPException(422, "PDF 원본의 페이지 번호를 확인하세요.")
    parts = split(meta.pop("parts", pages))
    if mime != "application/pdf":
        for p in parts:
            p["page_number"] = None
    meta.update(file_name=Path(file.filename).name, mime_type=mime)
    doc = str(uuid4())
    originals.upload(f"{user.c}/{user.uid}/{doc}", raw, mime)
    return save(user, doc, meta, parts, readers)


@router.patch("/documents/{doc}")
def edit(user: User, doc: UUID, f: Change):
    old = user.one("documents", id=doc)
    check_editor(user, old["department_id"])
    meta = f.model_dump(mode="json", exclude_none=True)
    parts = split(meta.pop("parts")) if f.parts else None
    if parts and old["mime_type"] != "application/pdf":
        for p in parts:
            p["page_number"] = None
    readers = meta.pop("readers", None)
    if parts and old["mime_type"] == "application/pdf":
        previous = user.rows("document_chunks", "page_number", document_id=doc)
        if not all(
            p["page_number"] in {r["page_number"] for r in previous} for p in parts
        ):
            raise HTTPException(422, "원본과 일치하는 쪽 번호를 사용하세요.")
    return save(user, str(doc), meta, parts, readers)


@router.get("/documents/{doc}")
def detail(user: User, doc: UUID):
    row = user.one("documents", id=doc)
    row["parts"] = user.rows(
        "document_chunks",
        "id,content,page_number",
        document_id=doc,
        order="chunk_index",
    )
    if user.admin:
        row["readers"] = [
            r["user_id"] for r in user.rows("document_access_rules", document_id=doc)
        ]
    user.audit("view", str(doc))
    return row


@router.get("/documents/{doc}/download")
def original(user: User, doc: UUID):
    row = user.one("documents", id=doc)
    data = originals.download(user, row["storage_path"])
    user.audit("download", str(doc))
    return Response(
        data,
        media_type=row["mime_type"],
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''"
            + quote(row["file_name"], safe=""),
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/overview")
def overview(user: User):
    return user.rpc("document_overview").json()
