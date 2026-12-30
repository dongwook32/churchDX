import { useContext, useState } from "react";
import { Link } from "react-router-dom";
import { LogOut, ArrowUpRight } from "lucide-react";
import { Context, useMe, useData } from "../hooks/data";
import { Button } from "../components/ui/button";
import { Status } from "../features/common";
import type { Member, Stats } from "../types";
import { label, time } from "../lib/labels";
import { api, auth } from "../services/api";

export function Admin() {
  const { me, refresh } = useContext(Context);
  const users = useData<Member[]>("/admin/users"),
    stats = useData<Stats>("/admin/stats");
  const [error, fail] = useState(""),
    [tab, select] = useState(0),
    [busy, wait] = useState(false);
  async function save(path: string, body: unknown) {
    wait(true);
    fail("");
    try {
      await api(
        "/admin/" + path,
        path === "departments" ? "POST" : "PATCH",
        body,
      );
      if (path === "departments") refresh();
      else {
        stats.reload();
        users.reload();
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const people = users.value,
    s = stats.value;
  if (!people || !s) return <Status error={users.error || stats.error} />;
  return (
    <div className="container-page">
      <div className="page-title">
        <h1>관리자</h1>
        <Button asChild variant="outline">
          <Link to="/documents?manage=true">
            문서 권한 관리 <ArrowUpRight size={16} />
          </Link>
        </Button>
      </div>
      <div className="stats">
        {Object.entries(s.counts).map(([k, v]) => (
          <div key={k} className="panel">
            {label[k]}
            <strong>{v}건</strong>
          </div>
        ))}
      </div>
      <div className="flex gap-2 my-5">
        {["사용자", "부서", "관리 이력"].map((s, i) => (
          <Button
            variant={i === tab ? "default" : "outline"}
            key={s}
            onClick={() => select(i)}
          >
            {s}
          </Button>
        ))}
      </div>
      {error && <p role="alert">{error}</p>}
      <section className="panel">
        {tab === 0 &&
          people.map((p) => (
            <details key={p.id}>
              <summary>
                {p.name} · {label[p.role]} · {label[p.status]}
                <small>{p.email}</small>
              </summary>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const { status, role, ...teams } = Object.fromEntries(
                    new FormData(e.currentTarget),
                  );
                  void save("users/" + p.id, {
                    status,
                    role,
                    teams: Object.fromEntries(
                      Object.entries(teams).filter(([, v]) => v),
                    ),
                  });
                }}
              >
                <fieldset className="pair" disabled={p.id === me.id || busy}>
                  {Object.entries({
                    status: ["approved", "pending", "disabled"],
                    role: ["admin", "member"],
                  }).map(([k, values]) => (
                    <label key={k}>
                      {k === "status" ? "상태" : "교회 역할"}
                      <select
                        name={k}
                        defaultValue={k === "status" ? p.status : p.role}
                      >
                        {values.map((v) => (
                          <option key={v} value={v}>
                            {label[v]}
                          </option>
                        ))}
                      </select>
                    </label>
                  ))}
                  {me.departments.map((d) => (
                    <label key={d.id}>
                      {d.name}
                      <select name={d.id} defaultValue={p.teams[d.id] || ""}>
                        <option value="">미소속</option>
                        <option value="member">부서원</option>
                        <option value="staff">업무 담당자</option>
                      </select>
                    </label>
                  ))}
                  {p.id !== me.id && <Button>변경 저장</Button>}
                </fieldset>
              </form>
            </details>
          ))}
        {tab === 1 &&
          [...me.departments, { id: "", name: "" }].map((d) => (
            <form
              key={d.id}
              className="search mb-3"
              onSubmit={(e) => {
                e.preventDefault();
                void save("departments", {
                  id: d.id || null,
                  name: new FormData(e.currentTarget).get("name"),
                });
              }}
            >
              <input
                aria-label={d.name || "새 부서"}
                required
                maxLength={40}
                name="name"
                defaultValue={d.name}
                placeholder="새 부서 이름"
              />
              <Button disabled={busy}>{d.id ? "변경" : "추가"}</Button>
            </form>
          ))}
        {tab === 2 &&
          s.logs.map((l) => (
            <div className="py-3 border-b border-slate-100" key={l.id}>
              {people.find((p) => p.id === l.user_id)?.name} ·{" "}
              {l.action === "department"
                ? "부서 설정"
                : l.action === "member"
                  ? "사용자 설정"
                  : label[l.action]}
              <small>
                {time(l.created_at)} {l.target && " · " + l.target}
              </small>
            </div>
          ))}
      </section>
    </div>
  );
}
export function Settings() {
  const me = useMe();
  return (
    <div className="container-page narrow">
      <div className="page-title">
        <h1>내 설정</h1>
      </div>
      <div className="panel">
        <h2>{me.name}</h2>
        <p className="sub">{me.email}</p>
        <h3 className="mt-6 mb-2">소속 교회</h3>
        {me.church.name} · {label[me.role]}
        <h3 className="mt-6 mb-2">소속 부서</h3>
        {me.departments
          .filter((t) => me.teams[t.id])
          .map((t) => (
            <p key={t.id}>
              {t.name} · {me.teams[t.id] === "staff" ? "업무 담당자" : "부서원"}
            </p>
          ))}
        {!Object.keys(me.teams).length && "소속 부서 없음"}
        <div className="mt-8">
          <Button
            variant="outline"
            onClick={() => auth.signOut({ scope: "local" })}
          >
            <LogOut size={18} />
            로그아웃
          </Button>
        </div>
      </div>
    </div>
  );
}
