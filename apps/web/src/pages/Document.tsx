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

const extensions = [
  "hwp", "hwpx", "doc", "docx", "pdf", "txt", "rtf", "odt",
  "xls", "xlsx", "csv", "tsv", "ods", "pptx", "odp", "md", "markdown", "log",
];
const accept = [
  ...extensions.map((ext) => "." + ext),
  "application/pdf", "application/msword", "application/x-hwp", "application/hwp+zip",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  "application/vnd.ms-excel", "text/plain", "text/csv", "text/markdown",
  "text/tab-separated-values", "application/rtf",
  ...["text", "presentation", "spreadsheet"].map((kind) => "application/vnd.oasis.opendocument." + kind),
].join(",");
const tooLong = "본문이 20만 자를 넘습니다. 나누어 등록해 주세요.";

// Count Unicode code points like Python, without allocating an array for large files.
function overTextLimit(texts: string[]) {
  let remaining = 200000;
  for (const text of texts) {
    if (text.length > remaining * 2) return true;
    for (const _ of text) if (--remaining < 0) return true;
  }
  return false;
}

// Use the same encoding order as the server without modifying the stored original.
async function readText(blob: Blob) {
  const data = new Uint8Array(await blob.arrayBuffer());
  if (data[0] === 255 && data[1] === 254) return new TextDecoder("utf-16le").decode(data);
  if (data[0] === 254 && data[1] === 255) return new TextDecoder("utf-16be").decode(data);
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(data);
  } catch {
    return new TextDecoder("euc-kr").decode(data);
  }
}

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
    fail("");
    if (d.mime_type !== "application/pdf" && d.mime_type !== "text/plain") return;
    let link = "",
      active = true;
    original(d.id)
      .then(async (blob) => {
        const content = d.mime_type === "text/plain" ? await readText(blob) : "";
        if (active) {
          setText(content);
          link = URL.createObjectURL(blob);
          setURL(link);
        }
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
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
  const showReviewed = !["application/pdf", "text/plain"].includes(d.mime_type);
  const editable =
    me.role === "admin" ||
    (me.teams[d.department_id] === "staff" && d.visibility !== "restricted");
  return (
    <div className="container-page narrow">
      <Link
        to={d.status === "published" ? "/documents" : "/documents?manage=true"}
        className="inline-flex gap-2 items-center mb-6"
      >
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
        {editable && d.status === "reviewing" && (
          <p className="mb-4 rounded-lg bg-teal-50 p-4 text-sm leading-6 text-teal-900">
            검수 중인 문서는 문서함의 ‘검수·보관 포함’에서 확인할 수 있습니다.
            ‘수정·검수’에서 게시하면 열람 권한이 있는 교인이 검색하고 질문할 수 있습니다.
          </p>
        )}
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
            {preview ? "미리보기 닫기" : showReviewed ? "검수 본문 미리보기" : "원본 미리보기"}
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
        {preview && showReviewed && (
          <div className="mt-5">
            <h2>검수 본문 미리보기</h2>
            <small>검수한 텍스트를 표시합니다. 서식과 이미지는 원본을 다운로드해 확인하세요.</small>
            <pre className="raw">{d.parts.map((p) => p.content).join("")}</pre>
          </div>
        )}
        {preview && (d.mime_type === "text/plain" || d.mime_type === "application/pdf") &&
          !issue &&
          (url ? (
            d.mime_type === "text/plain" ? (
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
      {(!preview || !showReviewed) && (
        <section className="panel">
          <h2>추출 본문</h2>
          {d.parts.map((p, i) => (
            <div className="mt-5 leading-8 whitespace-pre-wrap" key={i}>
              {p.page_number && <small>{p.page_number}쪽</small>}
              {p.content}
            </div>
          ))}
        </section>
      )}
      {d.keywords.length > 0 && (
        <div className="flex gap-3 mt-6 flex-wrap text-teal-700">
          {d.keywords.map((k, i) => (
            <span key={i}>#{k}</span>
          ))}
        </div>
      )}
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
  const [kind, setKind] = useState(doc?.document_type_id || "");
  const [suggested, setSuggested] = useState(false);
  const [busy, wait] = useState(false),
    [fileIssue, fileError] = useState(""),
    [issue, fail] = useState(""),
    [state, select] = useState(doc?.status || "reviewing");
  const hasText = pages.some((p) => p.content.trim());
  const [extracting, setExtracting] = useState(false);
  async function extract(files: FileList | null) {
    if (!files?.length || busy) return;
    const f = files[0];
    fileError("");
    fail("");
    if (files.length !== 1) return fileError("파일을 한 개씩 선택해 주세요.");
    const extension = /\.([a-z0-9]+)$/i.exec(f.name)?.[1].toLowerCase();
    if (!extension || !extensions.includes(extension))
      return fileError("지원하지 않는 파일입니다. 아래 지원 형식을 확인하거나 PDF로 저장해 등록해 주세요.");
    if (!f.size || f.size > 10 * 1024 * 1024)
      return fileError("비어 있지 않은 10MB 이하 파일을 선택하세요.");
    wait(true);
    setExtracting(true);
    try {
      const form = new FormData();
      // Extraction only needs the format. Send the original name once at registration.
      form.append("file", f, "document." + extension);
      const data = await api<Part[]>("/documents/extract", "POST", form);
      if (!data.length) return fileError("페이지가 없는 파일입니다. 원본을 확인해 주세요.");
      if (overTextLimit(data.map((p) => p.content))) return fileError(tooLong);
      pick(f);
      name(f.name.replace(/\.[^.]+$/, "").slice(0, 160));
      parts(data);
      // A new original always starts in review. Suggest only an unambiguous type.
      select("reviewing");
      const hint = (f.name + " " + data[0].content.slice(0, 100)).replace(/\s/g, "");
      const matches = me.types.filter((t) => hint.includes(t.name.replace(/\s/g, "")));
      const guess = matches.length === 1 ? matches[0].id : "";
      setKind(guess || me.types.find((t) => t.name === "내부자료")?.id || "");
      setSuggested(!!guess);
    } catch (e) {
      fileError((e as Error).message);
    } finally {
      setExtracting(false);
      wait(false);
    }
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy || (!doc && !file) || !hasText) return;
    if (!title.trim()) return fail("문서 제목을 입력해 주세요.");
    if (overTextLimit(pages.map((p) => p.content))) return fail(tooLong);
    const data = new FormData(e.currentTarget);
    const meta = {
      title: title.trim(),
      department_id: data.get("department_id"),
      document_type_id: data.get("document_type_id"),
      document_date: data.get("document_date"),
      visibility: data.get("visibility"),
      event_key: data.get("event_key"),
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
        go("/documents/" + r.id, { replace: true });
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
  if (!teams.length || !me.types.length)
    return (
      <div className="container-page narrow">
        <h1>{doc ? "수정 및 검수" : "문서 등록"}</h1>
        <p role="alert">
          {teams.length ? "등록할 문서 유형이 없습니다." : "등록할 수 있는 담당 부서가 없습니다."}
          {" "}관리자에게 문의해 주세요.
        </p>
        <Link to="/documents">문서함으로 돌아가기</Link>
      </div>
    );
  return (
    <div className="container-page narrow">
      <div className="page-title">
        <h1>{doc ? "수정 및 검수" : "문서 등록"}</h1>
      </div>
      <form className="panel editor" onSubmit={submit}>
        {!doc && (
          <div className="min-w-0">
            <label
              className="drop text-center"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                void extract(e.dataTransfer.files);
              }}
            >
              <UploadCloud size={32} />
              <strong className="break-all">
                {file?.name || "파일을 끌어 놓거나 클릭해서 선택하세요"}
              </strong>
              <small>한글 HWP·HWPX · Word DOC·DOCX · PDF · TXT 등</small>
              <small>최대 10MB · 본문 20만 자 · PDF 100쪽 이하</small>
              <span className="rounded-lg bg-teal-700 px-4 py-2 text-sm text-white">
                {file ? "다른 파일 선택" : "파일 선택"}
              </span>
              <input
                aria-label="파일 선택"
                className="sr-only"
                type="file"
                accept={accept}
                disabled={busy}
                onChange={(e) => {
                  void extract(e.currentTarget.files);
                  // 같은 파일을 다시 선택해도 추출을 재시도합니다.
                  e.currentTarget.value = "";
                }}
              />
            </label>
            <details className="mt-3 text-sm leading-6">
              <summary className="cursor-pointer font-semibold text-teal-800">지원 형식과 등록 방법</summary>
              <p>문서 · HWP 5, HWPX, DOC, DOCX, PDF, RTF, ODT</p>
              <p>표와 발표 자료 · XLS, XLSX, CSV, TSV, ODS, PPTX, ODP</p>
              <p>텍스트 · TXT, MD, MARKDOWN, LOG</p>
              <p>암호와 배포용 보호가 없는 문서를 선택하세요. 이미지 속 글자는 본문에 직접 입력할 수 있습니다.</p>
            </details>
            {fileIssue && <p role="alert">{fileIssue}{file && " 기존에 선택한 파일은 유지됩니다."}</p>}
            <p className="mt-3 text-sm text-teal-800" role="status">
              {extracting
                ? "파일에서 본문을 추출하고 있습니다…"
                : file
                  ? hasText
                    ? "파일을 읽었습니다. 부서와 문서 유형, 본문을 확인한 뒤 저장하거나 게시하세요."
                    : "읽을 수 있는 글자가 없습니다. 아래 본문 검수란에 내용을 직접 입력하세요."
                  : null}
            </p>
          </div>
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
            <select required name="department_id" defaultValue={doc?.department_id}>
              <Options items={teams} />
            </select>
          </label>
          <label>
            문서 유형
            <select
              required
              name="document_type_id"
              value={kind}
              onChange={(e) => { setKind(e.target.value); setSuggested(false); }}
            >
              <option value="" disabled>유형 선택</option>
              <Options items={me.types} />
            </select>
            {suggested && <small>파일명과 본문 첫 부분에서 찾은 유형입니다.</small>}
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
              추출된 텍스트를 확인하고 빠진 내용은 직접 입력하세요.{" "}
              본문 수정은 보관된 원본 파일에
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
        <small>
          {state === "published"
            ? "게시하면 공개 범위에 따라 문서함과 교회GPT에서 검색할 수 있습니다."
            : "저장 후 문서함에서 ‘검수·보관 포함’을 선택하면 찾을 수 있습니다. 교회GPT는 게시된 문서만 검색합니다."}
        </small>
        {issue && <p role="alert">{issue}</p>}
        <div className="flex justify-end gap-2">
          <Button
            variant="outline"
            type="button"
            onClick={() => (close ? close(false) : go("/documents"))}
          >
            취소
          </Button>
          <Button type="submit" disabled={busy || !hasText}>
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
