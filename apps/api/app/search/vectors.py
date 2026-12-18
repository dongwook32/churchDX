"""Only explicitly opted-in, non-personal requests may use external inference."""

import re

from fastapi import HTTPException
from openai import OpenAI, OpenAIError

from app.core.config import settings

MODEL = "text-embedding-3-small"


def permitted(question, consent):
    if not settings.live or not consent:
        return False
    safe = re.sub(
        r"주보|설교문|회의록|행사계획서|수련회|청소년부|청년부|찬양팀|목회부|행정실|재정부|하계|동계|나눔|봉사|후원|예배|사역보고서|요약해줘|내용|알려줘|보여줘|20\d{2}년|\d{1,2}[월일]|[을를\s?]",
        "",
        question,
    )
    return not safe and not re.search(r"\d{5}", question)


def embed(texts):
    if not settings.live or settings.openai_embedding_model != MODEL:
        raise HTTPException(409, "임베딩 설정이 비활성화되어 있습니다.")
    try:
        client = OpenAI(api_key=settings.openai_api_key, timeout=20, max_retries=1)
        res = client.embeddings.create(model=MODEL, input=texts, dimensions=1536)
        return [d.embedding for d in sorted(res.data, key=lambda d: d.index)]
    except OpenAIError as exc:
        raise HTTPException(503, "임베딩 서비스가 응답하지 않습니다.") from exc


def index(user, doc):
    user.one("documents", id=doc, external_ai_allowed="true", status="published")
    rows = user.rows(
        "document_chunks", "id,content", document_id=doc, order="chunk_index"
    )
    for i in range(0, len(rows), 16):
        group = rows[i : i + 16]
        user.one("documents", id=doc, external_ai_allowed="true", status="published")
        for row, vec in zip(group, embed([r["content"] for r in group]), strict=True):
            user.rpc("index_chunk", part=row["id"], vec=vec)
    return {"indexed": len(rows)}


def semantic(user, question):
    # Check for real, visible, eligible embeddings before even sending the question.
    ready = user.request(
        "GET",
        "document_chunks",
        params={
            "select": "id,documents!inner(id)",
            "documents.external_ai_allowed": "eq.true",
            "documents.status": "eq.published",
            "embedding": "not.is.null",
            "embedding_model": "eq." + MODEL,
            "limit": 1,
        },
    ).json()
    if not ready:
        return None
    try:
        vec = embed([question])[0]
    except HTTPException:
        return None
    rows = user.rpc("semantic_search", query_vector=vec).json()
    hits = []
    for row in rows:
        if (row["score"] or 0) < 0.45:
            continue
        p = user.one("document_chunks", id=row["chunk_id"])
        d = user.one(
            "documents",
            id=p["document_id"],
            status="published",
            external_ai_allowed="true",
        )
        hits.append((d, p))
    return hits


def fuse(lexical, semantic_hits):
    # Reciprocal rank fusion by document with stable source IDs.
    scores = {}
    best = {}
    for lane in (lexical, semantic_hits):
        seen = set()
        for rank, (doc, p) in enumerate(lane, 1):
            k = doc["id"]
            if k in seen:
                continue
            seen.add(k)
            scores[k] = scores.get(k, 0) + 1 / (60 + rank)
            best.setdefault(k, (doc, p))
    return [best[k] for k in sorted(scores, key=scores.get, reverse=True)]
