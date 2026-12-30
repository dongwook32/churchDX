import { useEffect, useState, type FormEvent } from "react";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { UploadCloud, ArrowLeft, Download, Eye, SquarePen } from "lucide-react";
import { useData, useMe } from "../hooks/data";
import { Button } from "../components/ui/button";
import { Options, Status } from "../features/common";
import { api, original } from "../services/api";
import { label, day } from "../lib/labels";
import type { Doc, Member, Part } from "../types";

export function Document() {
  const { id } = useParams(),
    me = useMe(),
    [params] = useSearchParams();
  const { value: d, error, reload } = useData<Doc>("/documents/" + id);
  const [preview, open] = useState(params.has("preview")),
    [edit, toggle] = useState(false);
  const [url, setURL] = useState(""),
    [text, setText] = useState(""),
    [issue, fail] = useState("");
  useEffect(() => {
    if (!d || !preview) return;
    let link = "",
      active = true;
    original(d.id)
      .then(async (blob) => {
        const content = d.mime_type === "text/plain" ? await blob.text() : "";
        if (active) {
          setText(content);
          link = URL.createObjectURL(blob);
          setURL(link);
        }
      })
      .catch((e) => fail(e.message));
    return () => {
      active = false;
      if (link) URL.revokeObjectURL(link);
      setURL("");
      setText("");
    };
  }, [d, preview]);
  if (!d)
    return (
      <div className="container-page">
        <Status error={error} />
      </div>
    );
  if (edit)
    return (
      <Editor
        doc={d}
        close={(changed) => {
          toggle(false);
          if (changed) reload();
        }}
      />
    );
  const editable =
    me.role === "admin" ||
    (me.teams[d.department_id] === "staff" && d.visibility !== "restricted");
  return (
    <div className="container-page narrow">
      <Link to="/documents" className="inline-flex gap-2 items-center mb-6">
        <ArrowLeft size={17} />
        문서함
      </Link>
      <div className="page-title">
        <div>
          <h1>{d.title}</h1>
          <p>
            {day(d.document_date)} ·{" "}
            {me.departments.find((t) => t.id === d.department_id)?.name} ·{" "}
            {me.types.find((t) => t.id === d.document_type_id)?.name}
          </p>
        </div>
        {editable && (
          <Button variant="outline" onClick={() => toggle(true)}>
            <SquarePen size={17} />
            수정·검수
          </Button>
        )}
      </div>
      <section className="panel mb-5">
        <div className="flex flex-wrap gap-2 items-center mb-5">
          {[
            label[d.status],
            label[d.visibility],
            "외부 AI " + (d.external_ai_allowed ? "허용" : "금지"),
          ].map((s) => (
            <span className="chip" key={s}>
              {s}
            </span>
          ))}
        </div>
        <div className="flex flex-wrap gap-3 items-center">
          <strong className="mr-auto">{d.file_name}</strong>
          <Button variant="outline" onClick={() => open(!preview)}>
            <Eye size={18} />
            {preview ? "미리보기 닫기" : "원본 미리보기"}
          </Button>
          <Button
            onClick={async () => {
              try {
                const a = document.createElement("a");
                a.href = URL.createObjectURL(await original(d.id));
                a.download = d.file_name;
                a.click();
                setTimeout(() => URL.revokeObjectURL(a.href), 1000);
              } catch (e) {
                fail((e as Error).message);
              }
            }}
          >
            <Download size={18} />
            다운로드
          </Button>
        </div>
        {me.mode === "live" &&
          me.role === "admin" &&
          d.external_ai_allowed &&
          d.status === "published" && (
            <Button
              className="mt-4"
              variant="outline"
              onClick={async () => {
                if (!confirm("외부 AI에 검수 본문을 보내 색인할까요?")) return;
                try {
                  const r = await api<{ indexed: number }>(
                    "/admin/documents/" + id + "/index",
                    "POST",
                  );
                  alert(r.indexed + "개 문단을 색인했습니다.");
                } catch (e) {
                  fail((e as Error).message);
                }
              }}
            >
              의미 검색 색인 생성
            </Button>
          )}
        {issue && <p role="alert">{issue}</p>}
        {preview &&
          !issue &&
          (url ? (
            text ? (
              <pre className="raw">{text}</pre>
            ) : (
              <iframe
                className="w-full h-[60vh] mt-5"
                title="원본 PDF"
                src={url}
              />
            )
          ) : (
            <Status />
          ))}
      </section>
      <section className="panel">
        <h2>추출 본문</h2>
        {d.parts.map((p, i) => (
          <div className="mt-5 leading-8 whitespace-pre-wrap" key={i}>
            {p.page_number && <small>{p.page_number}쪽</small>}
            {p.content}
          </div>
        ))}
        <div className="flex gap-3 mt-6 flex-wrap text-teal-700">
          {d.keywords.map((k, i) => (
            <span key={i}>#{k}</span>
          ))}
        </div>
      </section>
    </div>
  );
}

export function Editor({
  doc,
  close,
}: {
  doc?: Doc;
  close?: (changed: boolean) => void;
}) {
  const me = useMe(),
    go = useNavigate(),
    admin = me.role === "admin";
  const { value: members, error: memberError } = useData<Member[]>(
    admin ? "/admin/users" : "",
  );
  const [file, pick] = useState<File>(),
    [title, name] = useState(doc?.title || ""),
    [pages, parts] = useState<Part[]>(doc?.parts || []);
  const [busy, wait] = useState(false),
    [issue, fail] = useState(""),
    [state, select] = useState(doc?.status || "reviewing");
  async function extract(f?: File) {
    if (!f || busy) return;
    wait(true);
    fail("");
    pick(undefined);
    parts([]);
    try {
      const form = new FormData();
      form.append("file", f);
      const data = await api<Part[]>("/documents/extract", "POST", form);
      pick(f);
      name(f.name.replace(/\.[^.]+$/, ""));
      parts(data);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const data = new FormData(e.currentTarget);
    const meta = {
      ...Object.fromEntries(data),
      title,
      status: state,
      parts: pages.filter((p) => p.content.trim()),
      external_ai_allowed: data.has("external_ai_allowed"),
      keywords: String(data.get("keywords"))
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean),
      readers: admin && members ? data.getAll("readers") : undefined,
    };
    wait(true);
    fail("");
    try {
      if (doc) {
        await api("/documents/" + doc.id, "PATCH", meta);
        close?.(true);
      } else if (file) {
        const form = new FormData();
        form.append("file", file);
        form.append("metadata", JSON.stringify(meta));
        const r = await api<{ id: string }>("/documents", "POST", form);
        go("/documents/" + r.id);
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const teams = me.departments.filter(
    (d) => admin || me.teams[d.id] === "staff",
  );
  return (
    <div className="container-page narrow">
      <div className="page-title">
        <h1>{doc ? "수정 및 검수" : "문서 등록"}</h1>
      </div>
      <form className="panel editor" onSubmit={submit}>
        {!doc && (
          <label
            className="drop"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              void extract(e.dataTransfer.files[0]);
            }}
          >
            <UploadCloud size={32} />
            {file?.name || "파일을 끌어 놓거나 클릭해서 선택하세요"}
            <small>텍스트 PDF · UTF-8 TXT / 최대 10MB</small>
            <input
              className="sr-only"
              type="file"
              accept=".txt,.pdf"
              disabled={busy}
              onChange={(e) => extract(e.target.files?.[0])}
            />
          </label>
        )}
        <label>
          문서 제목
          <input
            required
            maxLength={160}
            value={title}
            onChange={(e) => name(e.target.value)}
          />
        </label>
        <div className="pair">
          <label>
            작성일
            <input
              required
              type="date"
              name="document_date"
              defaultValue={
                doc?.document_date ||
                new Date().toLocaleDateString("sv-SE", {
                  timeZone: "Asia/Seoul",
                })
              }
            />
          </label>
          <label>
            담당 부서
            <select name="department_id" defaultValue={doc?.department_id}>
              <Options items={teams} />
            </select>
          </label>
          <label>
            문서 유형
            <select
              name="document_type_id"
              defaultValue={doc?.document_type_id}
            >
              <Options items={me.types} />
            </select>
          </label>
          <label>
            공개 범위
            <select
              name="visibility"
              defaultValue={doc?.visibility || "department"}
            >
              {(admin
                ? ["department", "church", "restricted"]
                : ["department", "church"]
              ).map((k) => (
                <option key={k} value={k}>
                  {label[k]}
                </option>
              ))}
            </select>
          </label>
          <label>
            키워드
            <input
              name="keywords"
              placeholder="쉼표로 구분"
              defaultValue={doc?.keywords.join(", ")}
            />
          </label>
          <label>
            행사 식별자
            <input
              name="event_key"
              placeholder="동일 행사는 같은 값 입력"
              defaultValue={doc?.event_key || ""}
            />
          </label>
        </div>
        {admin && (
          <details>
            <summary>추가 열람 사용자 지정</summary>
            {members ? (
              members
                .filter((m) => m.role !== "admin")
                .map((m) => (
                  <label className="check" key={m.id}>
                    <input
                      type="checkbox"
                      name="readers"
                      value={m.id}
                      defaultChecked={doc?.readers?.includes(m.id)}
                    />
                    {m.name} · {m.email}
                  </label>
                ))
            ) : (
              <Status error={memberError} />
            )}
          </details>
        )}
        <label className="check">
          <input
            type="checkbox"
            name="external_ai_allowed"
            defaultChecked={doc?.external_ai_allowed}
          />
          외부 AI에 이 문서 전송 허용
        </label>
        {pages.length > 0 && (
          <>
            <h3>본문 검수</h3>
            <small>
              스캔한 쪽은 직접 입력해 주세요. 본문 수정은 보관된 원본 파일에
              영향을 주지 않습니다.
            </small>
            {pages.map((p, i) => (
              <label key={i}>
                {p.page_number ? p.page_number + "쪽" : "본문"}
                <textarea
                  rows={6}
                  value={p.content}
                  onChange={(e) =>
                    parts(
                      pages.map((v, j) =>
                        i === j ? { ...v, content: e.target.value } : v,
                      ),
                    )
                  }
                />
              </label>
            ))}
          </>
        )}
        <label>
          처리 상태
          <select value={state} onChange={(e) => select(e.target.value)}>
            {(doc
              ? ["draft", "reviewing", "published", "archived"]
              : ["reviewing", "published"]
            ).map((s) => (
              <option key={s} value={s}>
                {s === "published" ? "검수 완료 후 게시" : label[s]}
              </option>
            ))}
          </select>
        </label>
        {issue && <p role="alert">{issue}</p>}
        <div className="flex justify-end gap-2">
          <Button
            variant="outline"
            type="button"
            onClick={() => (close ? close(false) : go("/documents"))}
          >
            취소
          </Button>
          <Button disabled={busy || !pages.some((p) => p.content.trim())}>
            {busy
              ? "처리 중…"
              : state === "published"
                ? "검수 완료 및 게시"
                : "저장"}
          </Button>
        </div>
      </form>
    </div>
  );
}
