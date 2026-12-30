import { createRoot } from "react-dom/client";
import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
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
        <button onClick={() => auth.signOut({ scope: "local" })}>
          로그인으로 돌아가기
        </button>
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
                <Navigate replace to="/documents" />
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
  const [uid, set] = useState<string>();
  useEffect(() => {
    const { data } = auth.onAuthStateChange((_, s) => set(s?.user.id || ""));
    return () => data.subscription.unsubscribe();
  }, []);
  if (uid === undefined) return <Status />;
  return uid ? (
    <Protected key={uid} />
  ) : (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="*" element={<Navigate replace to="/login" />} />
    </Routes>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
