import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Plus,
  History,
  MessageSquare,
  FileText,
  ArrowUpRight,
  Search,
} from "lucide-react";
import { useMe, useData } from "../hooks/data";
import { Composer, Status } from "../features/common";
import { api } from "../services/api";
import { Button } from "../components/ui/button";
import { day, label, prompts } from "../lib/labels";
import type { Turn } from "../types";

export function Chat() {
  const me = useMe(),
    loc = useLocation(),
    end = useRef<HTMLDivElement>(null);
  const {
    value: sessions,
    error: loadError,
    reload,
  } = useData<{ id: string; title: string }[]>("/chat/sessions");
  const [rows, set] = useState<Turn[]>([]),
    [id, select] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [show, toggle] = useState(false),
    [consent, allow] = useState(false),
    [route, choose] = useState("auto");
  async function send(question: string) {
    if (busy) return;
    wait(true);
    fail("");
    try {
      const r = await api<Turn>("/chat", "POST", {
        question,
        session_id: id || undefined,
        external_consent: consent,
        route,
      });
      select(r.session_id);
      set([...rows, r]);
      reload();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
      allow(false);
    }
  }
  async function load(sid: string) {
    if (busy) return;
    toggle(false);
    set([]);
    select(sid);
    fail("");
    if (!sid) return;
    wait(true);
    try {
      set(await api<Turn[]>("/chat/sessions/" + sid));
    } catch (e) {
      fail((e as Error).message);
      select("");
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    if (loc.state?.question) {
      window.history.replaceState({}, "");
      void send(loc.state.question);
    }
  }, []);
  useEffect(() => {
    end.current?.parentElement
      ?.querySelector("article:last-of-type")
      ?.scrollIntoView({ block: "start" });
  }, [rows, busy]);
  return (
    <div className="chat-layout">
      <div className={"history " + (show ? "visible" : "")}>
        <Button className="w-full" disabled={busy} onClick={() => load("")}>
          <Plus size={18} />새 대화
        </Button>
        <h3>대화 내역</h3>
        {sessions ? (
          sessions.map((s) => (
            <button
              key={s.id}
              disabled={busy}
              className={id === s.id ? "selected" : ""}
              onClick={() => load(s.id)}
            >
              <MessageSquare size={16} />
              <span>{s.title}</span>
            </button>
          ))
        ) : (
          <Status error={loadError} />
        )}
      </div>
      <section className="conversation">
        <div className="mobile chat-tools">
          <Button size="sm" variant="outline" onClick={() => toggle(!show)}>
            <History size={16} />
            대화 내역
          </Button>
          <Button size="sm" onClick={() => load("")}>
            <Plus size={16} />새 대화
          </Button>
        </div>
        <div className="scroll">
          {!rows.length && !busy && (
            <div className="welcome">
              <img src="/mark.svg" width="54" alt="" />
              <h1>무엇을 찾아드릴까요?</h1>
              <p>교회 문서를 검색하고 근거 문단을 함께 확인하세요.</p>
              {prompts.map((q) => (
                <button key={q} onClick={() => send(q)}>
                  {q}
                  <ArrowUpRight size={17} />
                </button>
              ))}
            </div>
          )}
          {rows.map((r, i) => (
            <article key={i}>
              <div className="question">{r.question}</div>
              <div className="flex flex-wrap items-center gap-2 mb-3">
                <img width="28" src="/mark.svg" alt="" />
                <strong>교회GPT</strong>
                <small className="flex gap-1 items-center">
                  <Search size={14} />
                  {label[r.search_type]} ·{" "}
                  {r.mode === "demo" ? "문서 발췌" : "외부 AI 사용"}
                </small>
              </div>
              <div className="whitespace-pre-wrap leading-7">{r.answer}</div>
              {r.sources.length > 0 && (
                <h3 className="mt-5">출처 {r.sources.length}건</h3>
              )}
              {r.sources.map((s) => (
                <div className="evidence" key={s.chunk_id}>
                  <Link to={"/documents/" + s.document_id}>
                    <FileText size={18} />
                    {s.title}
                  </Link>
                  <small>
                    {day(s.document_date)}
                    {s.page_number ? " · " + s.page_number + "쪽" : ""}
                  </small>
                  <p>{s.content}</p>
                  <Link
                    to={"/documents/" + s.document_id + "?preview=1"}
                    className="text-sm"
                  >
                    원본 열람
                    <ArrowUpRight size={16} />
                  </Link>
                </div>
              ))}
            </article>
          ))}
          {busy && <Status />}
          {error && <p role="alert">{error}</p>}
          <div ref={end} />
        </div>
        <div className="chat-bottom">
          {me.mode === "live" && (
            <label className="check">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => allow(e.target.checked)}
              />
              이번 질문에 개인정보가 없으며 외부 AI 전송에 동의합니다
            </label>
          )}
          {me.mode === "live" && consent && (
            <select
              aria-label="검색 경로"
              value={route}
              onChange={(e) => choose(e.target.value)}
            >
              <option value="auto">기본 검색</option>
              <option value="semantic">의미 검색 우선</option>
              <option value="hybrid">통합 검색 우선</option>
            </select>
          )}
          <Composer busy={busy} send={send} />
          <small>
            {me.mode === "demo"
              ? "DEMO MODE · 검색한 원문과 규칙을 이용해 답합니다."
              : "허용된 자료에만 외부 AI를 사용합니다."}
          </small>
        </div>
      </section>
    </div>
  );
}
