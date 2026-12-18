import calendar
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.documents.router import QueryFilter, search


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Literal["document_search", "compare"] = "document_search"
    document_type: str | None = None
    department: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    terms: list[str] = []
    search_type: Literal["keyword", "structured", "semantic", "hybrid"] = "keyword"


def parse(question, catalog):
    q = question.strip()
    f = Intent()
    if ("예산" in q and re.search("지출|결산|비교|차액|차이", q)) or "차액" in q:
        f.intent = "compare"
    for field, items in [
        ("department", catalog["departments"]),
        ("document_type", catalog["types"]),
    ]:
        for item in sorted(items, key=lambda i: -len(i["name"])):
            if item["name"] in q and not (
                field == "document_type" and f.intent == "compare"
            ):
                setattr(f, field, item["name"])
                q = q.replace(item["name"], " ")
                break
    match = re.search(
        r"(20\d\d)\s*(?:년|[-./])?\s*(?:(\d{1,2})\s*(?:월|[-./])?\s*(?:(\d{1,2})\s*일?)?)?",
        q,
    )
    if match:
        y, m, d = match.groups()
        y = int(y)
        f.date_from = date(y, int(m or 1), int(d or 1))
        end = int(m or 12)
        f.date_to = date(y, end, int(d or calendar.monthrange(y, end)[1]))
        q = q[: match.start()] + " " + q[match.end() :]
    if f.department or f.document_type or f.date_from:
        f.search_type = "structured"
    q = q.replace("여름", "하계").replace("겨울", "동계").replace("수련회", " 수련회 ")
    terms = []
    for word in re.findall(r"[가-힣A-Za-z0-9]+", q):
        word = re.sub(
            r"(에서는|에서|으로|하고|이랑|와|과|을|를|은|는|에|의|도|이|가|로)$",
            "",
            word,
        )
        if len(word) < 2 or re.fullmatch(
            r"(알려|보여|찾아|비교|정리|검색|부탁|얼마|무엇|어떻게|어떤|궁금|있|했|인가|관련|대해|요약|해주|주세요|해줘|할까|전부|모두|최근|지난|전체|내용|목록|자료|문서|정보|우리|대한|좀|중에서|실제|차액|차이|편성|금액|각각|확인|원본).*",
            word,
        ):
            continue
        if f.intent == "compare" and re.match("예산|지출|결산|사용", word):
            continue
        terms.append(word)
    f.terms = list(dict.fromkeys(terms))
    return f


def retrieve(user, f, catalog):
    def lookup(key, label):
        return next((i["id"] for i in catalog[key] if i["name"] == label), None)

    terms = f.terms or [""]
    if not f.terms and f.search_type == "keyword":
        return []
    candidates = {}
    if len(terms) > 5 or any(len(t) > 120 for t in terms):
        return []
    for term in terms:
        filters = QueryFilter(
            q=term,
            department_id=lookup("departments", f.department),
            document_type_id=lookup("types", f.document_type),
            date_from=f.date_from,
            date_to=f.date_to,
            size=100,
        )
        rows = search(user, filters)["items"]
        matches = {d["id"]: d for d in rows}
        candidates = (
            matches
            if term == terms[0]
            else {k: v for k, v in candidates.items() if k in matches}
        )
        if not candidates:
            break
    if not candidates:
        return []
    params = {
        "select": "id,content,page_number,document_id",
        "document_id": "in.(" + ",".join(candidates) + ")",
        "order": "chunk_index",
    }
    chunks = user.request("GET", "document_chunks", params=params).json()
    return rerank(list(candidates.values()), chunks, f.terms)


def rerank(documents, chunks, terms):
    """One strongest paragraph per document, ordered by coverage and date."""
    ranked = []
    for doc in documents:
        parts = [k for k in chunks if k["document_id"] == doc["id"]]
        if not parts:
            continue

        def score(p):
            return sum(t.lower() in p["content"].lower() for t in terms)

        best = max(parts, key=score)
        points = score(best) + 2 * sum(t in doc["title"] for t in terms)
        ranked.append((points, doc, best))
    return [
        (d, p)
        for _, d, p in sorted(
            ranked, key=lambda r: (r[0], r[1]["document_date"]), reverse=True
        )
    ]
