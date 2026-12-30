"""Run against local web+API processes. Requires Playwright and Chromium."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import dotenv_values
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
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
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        assert page.evaluate("navigator.serviceWorker.controller.scriptURL") == url + "/sw.js"
        assert page.locator('link[rel="manifest"]').get_attribute("href") == "/manifest.webmanifest"
        devtools = page.context.new_cdp_session(page)
        app = devtools.send("Page.getAppManifest")
        assert not app["errors"], app["errors"]
        manifest = json.loads(app["data"])
        assert manifest["display"] == "standalone" and manifest["scope"] == "/"
        assert manifest["id"] == manifest["start_url"] == "/dashboard"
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
        assert not errors, errors
        print(width, "OK", flush=True)
        context.close()
