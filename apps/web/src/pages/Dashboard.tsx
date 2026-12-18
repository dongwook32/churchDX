import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  MessagesSquare,
  Sparkles,
  Plus,
  FolderOpen,
} from "lucide-react";
import { useMe, useData } from "../hooks/data";
import { Docs, Composer, Status } from "../features/common";
import { label, prompts } from "../lib/labels";
import type { List } from "../types";
import { Button } from "../components/ui/button";
export function Dashboard() {
  const me = useMe(),
    go = useNavigate();
  const { value: data, error } = useData<
    List & { counts: Record<string, number> }
  >("/overview");
  const ask = (question: string) => go("/chat", { state: { question } });
  const teams = me.departments
    .filter((d) => me.teams[d.id])
    .map((d) => d.name)
    .join(" · ");
  const types = me.types
    .map((t) => ({ ...t, count: data?.counts[t.id] || 0 }))
    .sort((a, b) => b.count - a.count);
  return (
    <div className="container-page">
      <div className="page-title">
        <div>
          <h1>{me.name}님, 안녕하세요</h1>
          <p>
            {me.church.name} · {teams && teams + "  ·  "}
            {label[me.role]}
          </p>
        </div>
        {me.role !== "member" && (
          <Button asChild>
            <Link to="/documents/upload">
              <Plus size={19} />
              문서 등록
            </Link>
          </Button>
        )}
      </div>
      <section className="hero">
        <img src="/church.svg" alt="" />
        <h2>
          <Sparkles />
          무엇이 궁금하신가요?
        </h2>
        <p>열람할 수 있는 교회 문서에서 답변과 출처를 찾아드려요.</p>
        <Composer send={ask} />
      </section>
      <div className="suggestions">
        {prompts.map((p) => (
          <button key={p} onClick={() => ask(p)}>
            <MessagesSquare size={16} />
            {p}
          </button>
        ))}
      </div>
      {!data ? (
        <Status error={error} />
      ) : (
        <div className="summary">
          <section className="panel">
            <div className="section-head">
              <h2>최근 등록 문서</h2>
              <Link to="/documents">
                전체 보기
                <ArrowRight size={16} />
              </Link>
            </div>
            <Docs short items={data.items} />
          </section>
          <section className="panel breakdown">
            <h2>문서 현황</h2>
            <div className="count">
              <FolderOpen />
              <span>열람 가능 문서</span>
              <strong>
                {data.total}
                <small>건</small>
              </strong>
            </div>
            <div className="bar">
              {types.map((t, i) => (
                <i
                  key={t.id}
                  style={{ flex: t.count, background: colors[i] }}
                />
              ))}
            </div>
            {types.map((t, i) => (
              <Link key={t.id} to={"/documents?document_type_id=" + t.id}>
                <i style={{ background: colors[i] }} />
                {t.name}
                <b>{t.count}건</b>
              </Link>
            ))}
          </section>
        </div>
      )}
    </div>
  );
}
const colors = [
  "#087d70",
  "#315a79",
  "#71bfad",
  "#e8b56b",
  "#8995ce",
  "#b1cddc",
  "#b6bebf",
];
