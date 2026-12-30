import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUp,
  FileText,
  BookOpen,
  NotebookText,
  FileChartColumn,
  CalendarDays,
  FileLock2,
  ClipboardList,
  ChevronRight,
  LoaderCircle,
} from "lucide-react";
import type { Doc, Item } from "../types";
import { day, label } from "../lib/labels";
import { useMe } from "../hooks/data";
import { Button } from "../components/ui/button";

export function Status({ error }: { error?: string }) {
  return error ? (
    <p role="alert">{error}</p>
  ) : (
    <div className="empty">
      <LoaderCircle className="animate-spin" />
      불러오는 중…
    </div>
  );
}
export function Composer({
  send,
  busy = false,
}: {
  send: (text: string) => void;
  busy?: boolean;
}) {
  const [text, change] = useState("");
  return (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim() && !busy) {
          send(text.trim());
          change("");
        }
      }}
    >
      <input
        aria-label="질문"
        placeholder="교회 문서에 대해 질문해 보세요"
        value={text}
        maxLength={500}
        onChange={(e) => change(e.target.value)}
      />
      <Button
        size="icon"
        disabled={busy || !text.trim()}
        aria-label="질문 보내기"
      >
        <ArrowUp size={23} />
      </Button>
    </form>
  );
}
export function DocIcon({ name }: { name: string }) {
  const i = [
    "주보",
    "설교문",
    "회의록",
    "행사계획서",
    "결산서",
    "사역보고서",
    "내부자료",
  ].indexOf(name);
  const Icon =
    [
      FileText,
      BookOpen,
      NotebookText,
      CalendarDays,
      FileChartColumn,
      ClipboardList,
      FileLock2,
    ][i] || FileText;
  return (
    <span className={"file-icon file" + i}>
      <Icon size={20} />
    </span>
  );
}
export function Options({ items }: { items: Item[] }) {
  return items.map((v) => (
    <option key={v.id} value={v.id}>
      {v.name}
    </option>
  ));
}
export function Docs({
  items,
  cards = false,
  short = false,
}: {
  items: Doc[];
  cards?: boolean;
  short?: boolean;
}) {
  const me = useMe();
  if (!items.length)
    return <div className="empty">표시할 문서가 없습니다.</div>;
  return (
    <div className={cards ? "cards" : "doc-list"}>
      {items.map((d) => {
        const type =
          me.types.find((t) => t.id === d.document_type_id)?.name || "";
        const team = me.departments.find((t) => t.id === d.department_id)?.name;
        return (
          <Link key={d.id} className="doc-row" to={"/documents/" + d.id}>
            <DocIcon name={type} />
            <div className="min-w-0">
              <strong>{d.title}</strong>
              <small>
                {team} · {type}
                {d.status !== "published" && " · " + label[d.status]}
              </small>
            </div>
            {!short && !cards && (
              <span className="desktop sub">{label[d.visibility]}</span>
            )}
            <time>{day(d.document_date)}</time>
            {!cards && !short && <ChevronRight size={17} className="desktop" />}
          </Link>
        );
      })}
    </div>
  );
}
