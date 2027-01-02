"""Run against local web+API processes. Requires Playwright and Chromium."""

import json
from base64 import b64decode
from io import BytesIO
from zipfile import ZipFile
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from dotenv import dotenv_values
from playwright.sync_api import sync_playwright
from supabase import create_client

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from fixtures.word import DOCX_MIME, make_docx
sys.path.insert(0, str(root / "apps/api"))
from fixtures.formats import MIME, sample

env = dotenv_values(root / ".env")
if (
    env.get("APP_ENV") != "development"
    or env.get("SUPABASE_URL") != "http://127.0.0.1:54321"
):
    raise SystemExit("로컬 데모 전용")
url = os.getenv("TEST_URL", "http://127.0.0.1:5173")
if url not in ("http://127.0.0.1:5173", "http://127.0.0.1:3000"):
    raise SystemExit("로컬 Vite 서버만 사용할 수 있습니다.")
out = root / "browser-results"
out.mkdir(exist_ok=True)
with TemporaryDirectory(prefix="church-dx-check-") as profiles, sync_playwright() as engine:
    for width, height in [(1440, 900), (768, 1024), (360, 800)]:
        # Chrome disables web app installation checks in incognito contexts.
        context = engine.chromium.launch_persistent_context(
            str(Path(profiles) / str(width)),
            executable_path=os.getenv("CHROMIUM_PATH"), headless=True,
            viewport={"width": width, "height": height}, locale="ko-KR"
        )
        page = context.pages[0]
        errors = []
        page.on("pageerror", lambda err: errors.append(err))

        def capture(name):
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                name
            )
            page.screenshot(path=str(out / f"{width}-{name}.png"))

        def login(account="admin"):
            page.goto(url + "/dashboard")
            page.wait_for_url("**/login")
            page.get_by_role("button", name="앱 설치", exact=True).wait_for()
            page.locator("input[name=email]").fill(account + "@example.test")
            page.locator("input[name=password]").fill(env["DEMO_PASSWORD"])
            page.get_by_role("button", name="로그인", exact=True).click()
            page.get_by_text("최근 등록 문서").wait_for()

        page.goto(url + "/login")
        page.evaluate("""() => new Promise((resolve, reject) => {
            const sw = navigator.serviceWorker;
            if (sw.controller) return resolve();
            const timer = setTimeout(() => reject(Error("서비스 워커 등록 실패")), 15000);
            sw.addEventListener("controllerchange", () => {
                clearTimeout(timer);
                resolve();
            }, {once:true});
        })""")
        assert page.evaluate("navigator.serviceWorker.controller.scriptURL") == url + "/sw.js"
        assert page.locator('link[rel="manifest"]').get_attribute("href") == "/manifest.webmanifest"
        devtools = page.context.new_cdp_session(page)
        app = devtools.send("Page.getAppManifest")
        assert not app["errors"], app["errors"]
        manifest = json.loads(app["data"])
        assert manifest["display"] == "standalone" and manifest["scope"] == "/"
        assert manifest["id"] == "/dashboard" and manifest["start_url"] == "/login"
        icons = manifest["icons"]
        assert {"192x192", "512x512"} <= {i["sizes"] for i in icons if i.get("purpose", "any") == "any"}
        assert any(i.get("purpose") == "maskable" for i in icons)
        for icon in icons + [{"src": "/apple-touch-icon.png", "sizes": "180x180"}]:
            size = page.evaluate("""async src => {
                const image = new Image();
                image.src = src;
                await image.decode();
                return image.naturalWidth + 'x' + image.naturalHeight;
            }""", icon["src"])
            assert size == icon["sizes"]
        problems = devtools.send("Page.getInstallabilityErrors")["installabilityErrors"]
        assert not problems, problems
        capture("login")
        login()
        page.goto(url + "/login")
        resume = page.get_by_role("button", name="기존 계정으로 계속")
        resume.wait_for()
        assert page.url == url + "/login"
        capture("switch")
        resume.click()
        page.get_by_text("최근 등록 문서").wait_for()
        page.get_by_role("button", name="앱 설치", exact=True).wait_for()
        capture("home")
        page.get_by_text("2026년 3월 주보를 보여줘", exact=True).click()
        page.get_by_text("출처 5건").wait_for()
        capture("chat")
        page.get_by_text("원본 열람", exact=True).first.click()
        page.locator("pre").wait_for()
        assert "가상 시연 자료" in page.locator("pre").inner_text()
        capture("original")
        with page.expect_download() as download:
            page.get_by_role("button", name="다운로드", exact=True).click()
        assert (
            download.value.path().read_text(encoding="utf8")
            == page.locator("pre").text_content()
        )
        page.get_by_role("link", name="문서함", exact=True).click()
        page.get_by_label("문서 검색").fill("연탄나눔")
        page.get_by_role("button", name="검색", exact=True).click()
        page.get_by_text("총 1건", exact=True).wait_for()
        page.get_by_label("카드 보기").click()
        capture("documents")
        page.reload()
        page.get_by_text("총 1건", exact=True).wait_for()
        for path in ("admin", "documents/upload", "settings"):
            page.goto(url + "/" + path)
            page.locator(".panel").first.wait_for()
            capture(path.split("/")[-1])
        page.locator("main").get_by_text("로그아웃").click()
        page.wait_for_url("**/login")
        login()
        page.goto(url + "/chat")
        page.locator(".history button").nth(1).wait_for(state="attached")
        assert page.evaluate("caches.keys()") == []
        page.context.set_offline(True)
        try:
            offline = page.goto(url + "/dashboard")
            assert offline.status == 503
            page.get_by_text("서버에 연결할 수 없습니다", exact=True).wait_for()
            assert not page.locator("article, .doc-row, .profile").count()
            capture("offline")
        finally:
            page.context.set_offline(False)
        page.get_by_role("link", name="다시 시도").click()
        page.get_by_text("최근 등록 문서").wait_for()
        page.goto(url + "/settings")
        page.locator("main").get_by_text("로그아웃").click()
        page.wait_for_url("**/login")
        login("member")
        assert not page.locator('a[href="/admin"]').count()
        assert page.evaluate("caches.keys()") == []
        # Exercise the single-use prompt without installing anything on the PC.
        install = page.get_by_role("button", name="앱 설치", exact=True)
        page.evaluate("""() => {
            window.promptCalls = 0;
            const event = new Event("beforeinstallprompt", { cancelable: true });
            event.prompt = async () => { window.promptCalls++ };
            event.userChoice = Promise.resolve({ outcome: "dismissed" });
            window.dispatchEvent(event);
        }""")
        install.click()
        assert page.evaluate("window.promptCalls") == 1
        install.click()
        guide = page.get_by_role("dialog", name="교회GPT 앱 설치")
        guide.wait_for()
        capture("install")
        page.keyboard.press("Escape")
        guide.wait_for(state="hidden")
        page.evaluate('window.dispatchEvent(new Event("appinstalled"))')
        install.wait_for(state="hidden")
        page.goto(url + "/documents/upload")
        page.get_by_text("문서 등록 권한이 필요합니다").wait_for()
        assert not page.locator('input[type=file]').count()
        page.get_by_role("link", name="다른 계정으로 로그인").click()
        page.locator("input[name=email]").fill("youth-staff@example.test")
        page.locator("input[name=password]").fill(env["DEMO_PASSWORD"])
        page.get_by_role("button", name="로그인", exact=True).click()
        picker = page.get_by_label("파일 선택", exact=True)
        picker.wait_for(state="attached")
        assert page.url == url + "/documents/upload"
        if width == 1440:
            term = "별숲" + uuid4().hex[:10].translate(str.maketrans("0123456789", "ghijklmnop"))
            raw = make_docx(marker=" " + term)
            picker.set_input_files({"name": "빈파일.txt", "mimeType": "text/plain", "buffer": b""})
            page.get_by_role("alert").filter(has_text="비어 있지").wait_for()
            allowed = picker.get_attribute("accept").split(",")
            for ext in MIME:
                assert "." + ext in allowed
            for ext in ("hwp", "hwpx", "doc", "xlsx", "pptx", "csv"):
                data, expected = sample(ext)
                with page.expect_response(lambda r: r.url.split("?")[0].endswith("/api/documents/extract")) as result:
                    picker.set_input_files({"name": "가상 자료." + ext, "mimeType": MIME[ext], "buffer": data})
                assert result.value.status == 200, (ext, result.value.status)
                page.locator("textarea").wait_for(state="attached")
                page.locator('input[type=file]:enabled').wait_for(state="attached")
                assert expected in page.locator("textarea").input_value()
                if ext == "hwpx":
                    assert page.locator(".paper-sheet td").first.get_attribute("colspan") == "2"
                    page.get_by_text("오전 11시", exact=True).wait_for()
                    page.get_by_role("button", name="확대", exact=True).click()
                    page.get_by_text("125%", exact=True).wait_for()
                    capture("hangul")

            # A file with an embedded first page should also offer its full table.
            buf = BytesIO(sample("hwpx")[0])
            with ZipFile(buf, "a") as package:
                package.writestr("Preview/PrvImage.png", b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
                ))
            picker.set_input_files({"name": "그림.hwpx", "mimeType": MIME["hwpx"], "buffer": buf.getvalue()})
            page.locator(".paper-image").wait_for()
            assert page.locator(".paper-image").evaluate("img => img.decode().then(() => img.naturalWidth)") == 1
            page.get_by_role("button", name="전체 문서", exact=True).click()
            page.locator(".paper-sheet td").filter(has_text="오전 11시").wait_for()
            page.get_by_role("button", name="검수 본문", exact=True).click()
            page.get_by_text("검색용 본문 검수·수정").click()
            page.locator("textarea").fill("검수 완료")
            page.locator(".paper-sheet").filter(has_text="검수 완료").wait_for()
            picker.set_input_files({"name": "가상 회의록.docx", "mimeType": DOCX_MIME, "buffer": raw})
            page.get_by_text("가상 회의록.docx", exact=True).wait_for()
            page.locator(".paper-sheet td").filter(has_text="교육관").wait_for()
            page.get_by_text("검색용 본문 검수·수정").click()
            reviewed = page.locator("textarea").input_value()
            assert term in reviewed and "장소\t교육관" in reviewed
            assert page.locator('select[name=document_type_id] option:checked').inner_text() == "회의록"
            capture("review")
            with page.expect_response(lambda r: r.url.endswith("/api/documents") and r.request.method == "POST") as saved:
                page.get_by_role("button", name="저장", exact=True).click()
            assert saved.value.status == 201, saved.value.status
            doc = saved.value.json()["id"]
            session = None
            try:
                page.get_by_text("검수 중", exact=True).wait_for()
                page.get_by_role("link", name="문서함", exact=True).click()
                page.wait_for_url("**/documents?manage=true")
                page.get_by_label("문서 검색").fill(term)
                page.get_by_role("button", name="검색", exact=True).click()
                page.locator('main a[href="/documents/' + doc + '"]').first.click()
                page.get_by_role("button", name="수정·검수").click()
                page.get_by_label("처리 상태").select_option("published")
                page.get_by_role("button", name="검수 완료 및 게시").click()
                page.get_by_text("게시 완료", exact=True).wait_for()
                page.goto(url + "/chat")
                page.get_by_label("질문", exact=True).fill(term + " 알려줘")
                with page.expect_response(lambda r: r.url.endswith("/api/chat")) as chat:
                    page.get_by_role("button", name="질문 보내기").click()
                session = chat.value.json()["session_id"]
                page.locator(".evidence p").filter(has_text=term).wait_for()
                page.get_by_text("원본 열람", exact=True).click()
                page.locator(".paper-sheet td").filter(has_text="교육관").wait_for()
                assert term in page.locator(".paper-sheet").inner_text()
                with page.expect_download() as original:
                    page.get_by_role("button", name="다운로드", exact=True).click()
                assert original.value.path().read_bytes() == raw
                assert original.value.suggested_filename == "가상 회의록.docx"
                print("Word 등록 → 검수 → 게시 → 질문 → 원본 일치 OK", flush=True)
            finally:
                # Only remove the local fixture created in this browser run.
                sb = create_client(env["SUPABASE_URL"], env["SUPABASE_SECRET_KEY"])
                if session:
                    sb.table("chat_sessions").delete().eq("id", session).execute()
                row = sb.table("documents").select("storage_path").eq("id", doc).single().execute().data
                sb.storage.from_("church-originals").remove([row["storage_path"]])
                sb.table("documents").delete().eq("id", doc).execute()
        if width < 1440:
            data, _ = sample("hwpx")
            picker.set_input_files({"name": "예배 순서.hwpx", "mimeType": MIME["hwpx"], "buffer": data})
            page.locator(".paper-sheet td").filter(has_text="오전 11시").wait_for()
            page.get_by_role("button", name="확대", exact=True).click()
            page.locator(".paper-view").scroll_into_view_if_needed()
            capture("hangul")
        assert not errors, errors
        print(width, "OK", flush=True)
        context.close()
