"""좁은 화면에서 문서 등록부터 보고서 저장까지의 E2E."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ENGINE = os.getenv("BROWSER_ENGINE", "chromium")
OUT = ROOT / "build" / (f"mobile-{ENGINE}-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
FIX = ROOT / "tests" / "fixtures"
SAMPLE = ("제1조(연락) 담당자는 접수 기록을 30일간 보관해야 한다.\n"
          "제2조(문의) 문의는 02-1234-5678 또는 help@example.com 으로 2026-01-01부터 접수한다.\n")


def fits(page, where) -> None:
    wide = page.evaluate("""() => [...document.querySelectorAll('body *')]
        .filter(e => e.getClientRects().length && !e.closest('dialog:not([open]),pre'))
        .filter(e => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1)
        .map(e => e.tagName + '.' + e.className).slice(0, 5)""")
    assert not wide and page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (where, wide)


def menu(page, key) -> None:
    page.locator("#menu").click()
    expect(page.locator("#mobileMenu nav")).to_be_visible()
    page.locator(f'#mobileMenu nav a[href="#{key}"]').click()
    expect(page.locator("#mobileMenu")).not_to_be_visible()


def workflow(url: str, browser, width: int) -> None:
    page = browser.new_page(viewport={"width": width, "height": 760}, accept_downloads=True, has_touch=True,
                            reduced_motion="reduce")
    page.set_default_timeout(6500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    main, modal = page.locator("main"), page.locator("#modal")
    expect(page.locator("#year")).to_have_text(str(datetime.now().year))
    if width == 390:
        expect(main).to_contain_text("첫 정책 문서")
        fits(page, "welcome")
        page.screenshot(path=str(OUT / "390-welcome.png"), full_page=True, animations="disabled")

    # 메뉴 열기와 닫기
    page.locator("#menu").click()
    expect(page.locator("#menu")).to_have_attribute("aria-expanded", "true")
    page.screenshot(path=str(OUT / f"{width}-menu.png"), animations="disabled")
    page.locator("#closeMenu").click()
    expect(page.locator("#mobileMenu")).not_to_be_visible()
    expect(page.locator("#menu")).to_have_attribute("aria-expanded", "false")

    # 등록: 실패 메시지를 확인한 뒤 성공
    main.get_by_role("button", name="문서 등록", exact=True).click()
    title = f"접수 규정 {width}"
    modal.locator("input[type=file]").set_input_files(
        {"name": "empty.txt", "mimeType": "text/plain", "buffer": b" "})
    modal.locator("[name=title]").fill(title)
    modal.locator("[name=version]").fill("v1")
    modal.locator("[name=kind]").select_option("약관")
    modal.locator("[name=effective]").fill("2026-01-01")
    modal.locator(".primary").click()
    expect(modal.locator(".error")).not_to_be_empty()
    fits(page, "register-error")
    modal.locator("input[type=file]").set_input_files(
        {"name": "intake.txt", "mimeType": "text/plain", "buffer": SAMPLE.encode()})
    modal.locator(".primary").click()
    expect(modal).not_to_be_visible()
    expect(page.locator("#notice")).to_have_text("원본을 저장하고 분석을 마쳤습니다.")
    expect(main.locator('a[href="tel:0212345678"]')).to_have_text("02-1234-5678")
    expect(main.locator('a[href="mailto:help@example.com"]')).to_have_count(1)
    expect(main.locator('a[href^="tel:"]')).to_have_count(1)
    fits(page, "policy")
    page.screenshot(path=str(OUT / f"{width}-policy.png"), full_page=True, animations="disabled")

    for key in ("docs", "compare", "conflict", "impact", "review", "guide"):
        menu(page, key)
        fits(page, key)
        if width == 390 and key in ("docs", "review"):
            page.screenshot(path=str(OUT / f"390-{key}.png"), full_page=True, animations="disabled")

    # 로고를 눌러 문서 관리로 이동
    if width > 360:
        page.locator(".compact-brand").click()
        expect(main.locator("h1")).to_have_text("문서 관리")
    else:
        menu(page, "docs")

    # 보고서 저장과 실패 메시지
    main.locator("[data-open]").first.click()
    for selector, suffix in (("report", "md"), ("json", "json")):
        page.locator("#export summary").click()
        fits(page, "export")
        with page.expect_download() as pending:
            page.locator(f'#downloads a[href^="/api/{selector}"]').click()
        assert pending.value.suggested_filename == f"policy-review.{suffix}"
        pending.value.save_as(str(OUT / f"{width}-report.{suffix}"))
        assert (OUT / f"{width}-report.{suffix}").stat().st_size > 100
        expect(page.locator("#notice")).to_contain_text("내려받았습니다")
    page.route("**/api/report*", lambda route: route.abort())
    page.locator("#export summary").click()
    page.locator('#downloads a[href^="/api/report"]').click()
    expect(page.locator("#notice.bad")).to_contain_text("서버에 연결하지 못했습니다")
    page.screenshot(path=str(OUT / f"{width}-error.png"), animations="disabled")

    # 첫 조회 실패와 다시 불러오기
    page.route("**/api/view*", lambda route: route.abort())
    page.reload()
    expect(main.locator(".failed")).to_contain_text("저장소를 불러오지 못했습니다")
    page.unroute("**/api/view*")
    main.locator("[data-act=retry]").click()
    expect(main.locator(".failed")).to_have_count(0)

    # 404
    response = page.goto(url + "/no-such-page")
    assert response.status == 404
    expect(page.locator("h1")).to_have_text("페이지를 찾을 수 없습니다")
    fits(page, "404")
    page.screenshot(path=str(OUT / f"{width}-404.png"), animations="disabled")
    page.get_by_role("link", name="문서 관리로 이동").click()
    expect(page.locator("main h1")).to_have_text("문서 관리")
    assert page.request.get(url + "/favicon.ico").headers["content-type"].startswith("image/svg+xml")
    assert not errors, errors

    # 앱 탭에는 CSP가 남아 안내서 스타일이 막히므로 새 탭에서 연다
    static = browser.new_page(viewport={"width": width, "height": 760})
    for name in ("README.html", "mcp-server/POLICY.html", "mcp-server/TERMS.html", "index.html", "guide.html", "guide-terms-rights.html", "learning-note-01.html"):
        # Firefox와 WebKit은 file:// 탐색을 막으므로 내용을 직접 넣는다
        static.set_content((ROOT.parent / name).read_text(encoding="utf-8"))
        assert static.title()
        expect(static.locator('meta[name="description"]')).to_have_count(1)
        expect(static.locator('link[rel="icon"]')).to_have_count(1)
        fits(static, name)
        if width == 390:
            static.screenshot(path=str(OUT / f"390-{Path(name).name}.png"), animations="disabled")
    static.close()
    page.close()
    print(f"{width}px · 메뉴, 등록 성공·실패, 연락처 링크, 보고서 저장, 404, HTML 7개 가로 넘침 확인", flush=True)


def versions(url: str, browser) -> None:
    """개정본을 등록한 뒤 비교·충돌·영향 화면과 팝업을 확인한다."""
    page = browser.new_page(viewport={"width": 390, "height": 760}, reduced_motion="reduce")
    page.set_default_timeout(6500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    main, modal = page.locator("main"), page.locator("#modal")
    for name, title, kind, version, parent in (
            ("policy-v1.md", "자료 관리 규정", "사내 규정", "v1", ""),
            ("manual.txt", "자료 매뉴얼", "업무 매뉴얼", "v1", "자료 관리 규정"),
            ("policy-v2.md", "자료 관리 규정", "사내 규정", "v2", "")):
        main.get_by_role("button", name="문서 등록", exact=True).click()
        # Firefox와 WebKit이 디스크 파일을 못 읽는 경우가 있어 내용을 넘긴다
        modal.locator("input[type=file]").set_input_files(
            {"name": name, "mimeType": "text/plain", "buffer": (FIX / name).read_bytes()})
        modal.locator("[name=title]").fill(title)
        modal.locator("[name=kind]").select_option(kind)
        modal.locator("[name=version]").fill(version)
        modal.locator("[name=effective]").fill("2026-02-01" if version == "v2" else "2026-01-01")
        if parent:
            modal.locator("[name=parent]").select_option(parent)
        modal.locator(".primary").click()
        expect(modal).not_to_be_visible()
        expect(main.locator(".box h2").first).to_contain_text(title)
    page.goto(url + "/#docs")
    page.reload()
    main.locator("[data-open]").filter(has_text="자료 관리 규정").click()
    for width in (390, 320, 1366):
        page.set_viewport_size({"width": width, "height": 760})
        for key in ("compare", "conflict", "impact"):
            page.goto(f"{url}/#{key}")
            # 주소만 바뀌므로 선택 문서가 유지된다
            expect(main.locator(".change, .item:visible").first).to_be_visible()
            fits(page, (key, width))
            page.screenshot(path=str(OUT / f"{width}-{key}.png"), full_page=True, animations="disabled")
        main.locator(".item:visible").first.click()
        expect(modal.locator(".evidence").first).to_be_visible()
        fits(page, ("detail", width))
        page.screenshot(path=str(OUT / f"{width}-popup-detail.png"), animations="disabled")
        modal.locator("[data-act=close]").click()
        expect(modal).not_to_be_visible()
        main.get_by_role("button", name="문서 등록", exact=True).click()
        expect(modal.locator("#register")).to_be_visible()
        fits(page, ("register", width))
        page.screenshot(path=str(OUT / f"{width}-popup-register.png"), animations="disabled")
        modal.locator("[data-act=close]").click()
        expect(modal).not_to_be_visible()
    assert not errors, errors
    page.close()
    print("버전 비교·충돌·영향 화면과 근거·등록 팝업 확인 (390·320·1366px)", flush=True)


def main() -> None:
    OUT.mkdir(parents=True)
    print(OUT, flush=True)
    cmd = [sys.executable, "-m", "terms_rights_mcp.policy_cli", "--db", str(OUT / "workspace.sqlite3"),
           "serve", "--port", "0"]
    with (OUT / "server.log").open("w", encoding="utf-8") as log:
        server = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8")
        try:
            url = server.stdout.readline().strip().split()[-1]
            with sync_playwright() as p:
                options = {"channel": os.getenv("BROWSER_CHANNEL", "chrome")} if ENGINE == "chromium" else {}
                browser = getattr(p, ENGINE).launch(headless=True, **options)
                for width in (390, 320):
                    workflow(url, browser, width)
                desktop = browser.new_page(viewport={"width": 1366, "height": 860}, reduced_motion="reduce")
                desktop.goto(url)
                expect(desktop.locator("main tbody tr")).to_have_count(2)
                fits(desktop, "desktop-docs")
                desktop.screenshot(path=str(OUT / "1366-docs.png"), full_page=True, animations="disabled")
                desktop.locator("main [data-open]").first.click()
                expect(desktop.locator("main h1")).to_have_text("정책 분석")
                fits(desktop, "desktop-policy")
                desktop.screenshot(path=str(OUT / "1366-policy.png"), full_page=True, animations="disabled")
                desktop.close()
                versions(url, browser)
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
