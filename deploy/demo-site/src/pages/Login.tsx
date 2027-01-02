import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff, ArrowRight, LockKeyhole } from "lucide-react";
import { Brand } from "../layouts/Shell";
import { auth } from "../services/api";
import { Button } from "../components/ui/button";
import { InstallApp } from "../features/InstallApp";
export function Login({ signedIn }: { signedIn: boolean }) {
  const navigate = useNavigate();
  const from = useLocation().state?.from;
  // Only resume known, same-app routes. Access is checked again by /me and each API.
  const destination = typeof from === "string" &&
    /^\/(?:dashboard|chat|settings|admin|documents(?:\/(?:upload|[\da-f-]{36}))?)\/?(?:\?.*)?$/i.test(from)
    ? from
    : "/dashboard";
  const [show, see] = useState(false),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  async function signOut() {
    wait(true);
    fail("");
    try {
      const { error } = await auth.signOut({ scope: "local" });
      if (error) throw error;
    } catch {
      fail("로그아웃하지 못했습니다. 연결 상태를 확인하고 다시 시도하세요.");
    } finally {
      wait(false);
    }
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    wait(true);
    fail("");
    const form = new FormData(e.currentTarget);
    try {
      const { error } = await auth.signInWithPassword({
        email: String(form.get("email")).trim(),
        password: String(form.get("password")),
      });
      if (error) {
        fail(
          !error.status || error.status >= 500
            ? "인증 서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요."
            : error.status === 429
              ? "로그인 요청이 많습니다. 잠시 후 다시 시도하세요."
              : "이메일과 비밀번호를 확인해 주세요.",
        );
        return;
      }
      navigate(destination, { replace: true });
    } catch {
      fail("인증 서버에 연결할 수 없습니다.");
    } finally {
      wait(false);
    }
  }
  return (
    <div className="login">
      <section>
        <Brand />
        <div className="pitch">
          <span>휘경교회 지식관리 플랫폼</span>
          <h1>
            교회 자료를 한곳에,
            <br />
            궁금한 건 교회GPT에.
          </h1>
          <p>
            주보부터 사역보고서까지, 질문으로 찾고
            <br />
            원본 문서에서 근거를 확인하세요.
          </p>
        </div>
        <img className="town" src="/church.svg" alt="" />
      </section>
      <form onSubmit={submit}>
        <div className="mobile mb-10">
          <Brand />
        </div>
        <h2>로그인</h2>
        {signedIn ? (
          <div className="mt-3 mb-6">
            <div className="flex flex-wrap gap-2 mb-3">
              <Button type="button" variant="secondary" disabled={busy}
                onClick={() => navigate(destination, { replace: true })}>
                기존 계정으로 계속
              </Button>
              <Button type="button" variant="outline" disabled={busy} onClick={signOut}>
                로그아웃
              </Button>
            </div>
            <p className="sub">다른 계정으로 로그인하려면 아래에 입력하세요.</p>
          </div>
        ) : (
          <p className="sub mt-2 mb-8">승인된 교회 계정으로 시작하세요.</p>
        )}
        <label>
          이메일
          <input
            name="email"
            autoComplete="username"
            type="email"
            placeholder="name@example.com"
            required
          />
        </label>
        <label>
          비밀번호
          <div className="relative">
            <input
              name="password"
              autoComplete="current-password"
              type={show ? "text" : "password"}
              placeholder="비밀번호 입력"
              required
            />
            <button
              type="button"
              aria-label="비밀번호 표시 전환"
              className="absolute right-4 top-4"
              onClick={() => see(!show)}
            >
              {show ? <EyeOff /> : <Eye />}
            </button>
          </div>
        </label>
        {error && <p role="alert">{error}</p>}
        <Button disabled={busy} className="w-full h-13 mt-3">
          {busy ? "접속 중…" : "로그인"}
          <ArrowRight />
        </Button>
        <InstallApp />
        <div className="flex items-center gap-2 justify-center mt-7 sub text-sm">
          <LockKeyhole size={15} />
          문서 등록은 부서 업무 담당자와 관리자만 가능합니다.
        </div>
      </form>
    </div>
  );
}
