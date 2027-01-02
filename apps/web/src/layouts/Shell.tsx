import { NavLink, Link, Outlet, useLocation } from "react-router-dom";
import {
  Menu,
  X,
  LayoutDashboard,
  MessagesSquare,
  FolderOpen,
  FilePlus2,
  Settings2,
  ShieldCheck,
  LogOut,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
} from "lucide-react";
import { useState, useEffect } from "react";
import { auth } from "../services/api";
import { InstallApp } from "../features/InstallApp";
import { label } from "../lib/labels";
import { useMe } from "../hooks/data";

export const Brand = () => (
  <span className="brand">
    <img width="38" height="38" src="/mark.svg" alt="" />
    교회GPT
  </span>
);
export function Shell() {
  const me = useMe(),
    { pathname } = useLocation();
  const [open, toggle] = useState(false),
    [compact, fold] = useState(false);
  const nav = [
    ["/dashboard", "홈", LayoutDashboard],
    ["/chat", "교회GPT", MessagesSquare],
    ["/documents", "통합 문서함", FolderOpen],
    ["/documents/upload", "문서 등록", FilePlus2],
    ["/admin", "관리자", ShieldCheck],
    ["/settings", "내 설정", Settings2],
  ] as const;
  const allowed = nav.filter(([url]) =>
    url === "/admin"
      ? me.role === "admin"
      : url === "/documents/upload"
        ? me.role !== "member"
        : true,
  );
  const current = nav.find(([u]) => u === pathname)?.[1] || "문서 상세";
  useEffect(() => {
    toggle(false);
    window.scrollTo(0, 0);
  }, [pathname]);
  return (
    <div
      className={"shell " + (compact ? "compact " : "") + (open ? "open" : "")}
      onKeyDown={(e) => {
        if (e.key === "Escape") toggle(false);
      }}
    >
      {open && (
        <button
          aria-label="메뉴 닫기"
          className="shade"
          onClick={() => toggle(false)}
        />
      )}
      <aside>
        <div className="flex items-center justify-between mb-9 px-2">
          <Link to="/dashboard">
            <Brand />
          </Link>
          <button
            className="mobile"
            aria-label="닫기"
            onClick={() => toggle(false)}
          >
            <X />
          </button>
        </div>
        <nav>
          {allowed.map(([url, name, Icon]) => (
            <NavLink end key={url} to={url} onClick={() => toggle(false)}>
              <Icon />
              {name}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto">
          <Link className="profile" to="/settings">
            <b>{me.name[0]}</b>
            <span>
              <strong>{me.name}</strong>
              <small>{label[me.role]}</small>
            </span>
            <ChevronRight size={17} className="ml-auto" />
          </Link>
          <button
            className="logout"
            onClick={() => auth.signOut({ scope: "local" })}
          >
            <LogOut size={17} />
            로그아웃
          </button>
        </div>
      </aside>
      <div className="workspace">
        <header>
          <button
            className="mobile"
            aria-label="메뉴"
            onClick={() => toggle(true)}
          >
            <Menu />
          </button>
          <button
            className="desktop"
            aria-label="사이드바 전환"
            onClick={() => fold(!compact)}
          >
            {compact ? <PanelLeftOpen /> : <PanelLeftClose />}
          </button>
          <span className="church-name">{me.church.name}</span>
          <ChevronRight size={15} />
          <strong>{current}</strong>
          <span className="mode ml-auto">
            {me.mode === "demo" ? "내부 검색" : "AI 사용 가능"}
          </span>
          <small className="desktop">가상 시연 자료</small>
          <InstallApp />
        </header>
        <main key={pathname}>
          {me.role === "member" && pathname === "/documents" && (
            <p className="bg-teal-50 text-teal-900 text-sm text-center px-4 py-3">
              일반 교인은 문서를 열람할 수 있습니다. 등록하려면{" "}
              <Link className="underline font-semibold" to="/login" state={{ from: "/documents/upload" }}>
                담당자 또는 관리자 계정으로 로그인
              </Link>
              하세요.
            </p>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
