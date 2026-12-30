import { useEffect, useRef, useState } from "react";
import { Download, Monitor, Smartphone } from "lucide-react";
import { Button } from "../components/ui/button";

interface InstallPrompt extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

// The event is single-use and can arrive before login or while /me is loading.
let pending: InstallPrompt | undefined;
let installed = false;
window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  pending = event as InstallPrompt;
});
window.addEventListener("appinstalled", () => {
  pending = undefined;
  installed = true;
});

export function InstallApp() {
  const help = useRef<HTMLDialogElement>(null);
  const [done, setDone] = useState(installed);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const complete = () => setDone(true);
    window.addEventListener("appinstalled", complete);
    return () => window.removeEventListener("appinstalled", complete);
  }, []);

  if (done || (navigator as Navigator & { standalone?: boolean }).standalone)
    return null;

  async function install() {
    if (busy) return;
    if (!pending) {
      help.current?.showModal();
      return;
    }
    const event = pending;
    pending = undefined;
    setBusy(true);
    try {
      await event.prompt();
      await event.userChoice;
    } catch {
      help.current?.showModal();
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button type="button" className="install-app" variant="secondary"
        onClick={install} disabled={busy}>
        <Download size={17} aria-hidden="true" />
        앱 설치
      </Button>
      <dialog ref={help} className="install-guide" aria-labelledby="install-title">
        <img src="/mark.svg" alt="" width="44" height="44" />
        <h2 id="install-title">교회GPT 앱 설치</h2>
        {!window.isSecureContext ? (
          <p>앱을 설치하려면 HTTPS로 연결된 사이트에서 열어 주세요.</p>
        ) : (
          <>
            <p>이미 설치했다면 기기에서 교회GPT 아이콘을 찾아 열어 주세요.</p>
            <h3><Monitor size={18} />컴퓨터 · Chrome</h3>
            <p>주소창의 설치 아이콘을 누르거나 ⋮ 메뉴에서 ‘전송, 저장 및 공유’ → ‘페이지를 앱으로 설치’를 선택하세요.</p>
            <h3><Smartphone size={18} />Android · Chrome</h3>
            <p>⋮ 메뉴에서 ‘홈 화면에 추가’ 또는 ‘설치 및 바로가기 만들기’를 누르고 ‘설치’를 선택하세요.</p>
            <h3><Smartphone size={18} />iPhone · Safari</h3>
            <p>공유 → ‘홈 화면에 추가’를 선택하고 ‘웹 앱으로 열기’가 표시되면 켠 뒤 추가하세요.</p>
          </>
        )}
        <Button type="button" className="w-full mt-6" onClick={() => help.current?.close()}>
          닫기
        </Button>
      </dialog>
    </>
  );
}
