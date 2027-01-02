import { createRoot } from "react-dom/client";
import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate, Link, useLocation } from "react-router-dom";
import "pretendard/dist/web/variable/pretendardvariable.css";
import "./style.css";
import { Shell } from "./layouts/Shell";
import { Login } from "./pages/Login";
import { Dashboard } from "./pages/Dashboard";
import { Admin, Settings } from "./pages/Admin";
import { Document, Editor } from "./pages/Document";
import { Documents } from "./pages/Documents";
import { Chat } from "./pages/Chat";
import { auth } from "./services/api";
import { Context, useData } from "./hooks/data";
import { Status } from "./features/common";
import { Button } from "./components/ui/button";
import type { Me } from "./types";

if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" })
    .catch(() => console.warn("오프라인 안내를 등록하지 못했습니다."));
}

function Protected() {
  const { value: me, error, reload } = useData<Me>("/me");
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    setSlow(false);
    if (me || error) return;
    const timer = window.setTimeout(() => setSlow(true), 3500);
    return () => window.clearTimeout(timer);
  }, [me, error]);
  if (error)
    return (
      <div className="empty flex-col">
        <p role="alert">{error}</p>
        <Button onClick={reload}>다시 시도</Button>
        <Link to="/login">로그인으로 돌아가기</Link>
      </div>
    );
  if (!me) return slow ? (
    <div className="empty flex-col px-6 text-center" role="status">
      <strong>교회 서버에 연결하고 있습니다.</strong>
      <span>오랜만에 접속하면 서버 준비에 약 1분이 걸릴 수 있습니다.</span>
    </div>
  ) : <Status />;
  return (
    <Context.Provider value={{ me, refresh: reload }}>
      <Routes>
        <Route element={<Shell />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/documents" element={<Documents />} />
          <Route path="/documents/:id" element={<Document />} />
          <Route
            path="/documents/upload"
            element={
              me.role === "member" ? (
                <div className="container-page narrow">
                  <section className="panel">
                    <h1>문서 등록 권한이 필요합니다</h1>
                    <p className="my-4">
                      현재 일반 교인 계정으로 로그인했습니다. 문서는 해당 부서 업무 담당자나
                      관리자가 등록할 수 있습니다.
                    </p>
                    <div className="flex flex-wrap gap-3">
                      <Button asChild>
                        <Link to="/login" state={{ from: "/documents/upload" }}>
                          다른 계정으로 로그인
                        </Link>
                      </Button>
                      <Button asChild variant="outline">
                        <Link to="/documents">문서함으로 이동</Link>
                      </Button>
                    </div>
                  </section>
                </div>
              ) : (
                <Editor />
              )
            }
          />
          <Route path="/chat" element={<Chat />} />
          <Route path="/settings" element={<Settings />} />
          {me.role === "admin" && <Route path="/admin" element={<Admin />} />}
          <Route path="*" element={<Navigate replace to="/dashboard" />} />
        </Route>
      </Routes>
    </Context.Provider>
  );
}
function App() {
  const { pathname, search } = useLocation();
  useEffect(() => {
    // Wake the API once while the user is choosing a login. No keep-alive polling.
    if (pathname === "/login") void fetch("/health", { cache: "no-store" }).catch(() => {});
  }, [pathname]);
  const [session, setSession] = useState<{ uid: string; signedOut: boolean }>();
  useEffect(() => {
    const { data } = auth.onAuthStateChange((event, s) => {
      setSession({ uid: s?.user.id || "", signedOut: event === "SIGNED_OUT" });
    });
    return () => data.subscription.unsubscribe();
  }, []);
  if (!session) return <Status />;
  // A restored session must not redirect a user who explicitly opened /login.
  return (
    <Routes>
      <Route path="/" element={<Navigate replace to="/login" />} />
      <Route path="/login" element={<Login signedIn={!!session.uid} />} />
      <Route
        path="*"
        element={
          session.uid ? (
            <Protected key={session.uid} />
          ) : (
            <Navigate
              replace
              to="/login"
              state={session.signedOut ? null : { from: pathname + search }}
            />
          )
        }
      />
    </Routes>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
