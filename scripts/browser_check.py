"""Run against local web+API processes. Requires Playwright and Chromium."""

import os
from pathlib import Path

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
with sync_playwright() as engine:
    browser = engine.chromium.launch(
        executable_path=os.getenv("CHROMIUM_PATH"), headless=True
    )
    for width, height in [(1440, 900), (360, 800)]:
        page = browser.new_page(
            viewport={"width": width, "height": height}, locale="ko-KR"
        )
        errors = []
        page.on("pageerror", lambda err: errors.append(err))

        def capture(name):
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                name
            )
            page.screenshot(path=str(out / f"{width}-{name}.png"))

        def login():
            page.goto(url + "/login")
            page.locator("input[name=email]").fill("admin@example.test")
            page.locator("input[name=password]").fill(env["DEMO_PASSWORD"])
            page.get_by_role("button", name="로그인", exact=True).click()
            page.get_by_text("최근 등록 문서").wait_for()

        login()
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
        assert not errors, errors
        print(width, "OK", flush=True)
        page.close()
    browser.close()
