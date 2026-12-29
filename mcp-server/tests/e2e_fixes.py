"""첫 사용자 QA에서 나온 문제의 회귀 E2E.

선택 칸 되돌림, 팝업 오류 위치, 시행일 순 비교, 도움말 위치, 유형 선택, 검토 필터와 담당자 유지,
후보 범위, 검색 결과 없음, 좁은 화면의 전후 구분,
기본 저장소 위치, Esc 입력 보존, 새로고침 뒤 선택 유지, UTF-16 등록.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

SERVER = Path(__file__).resolve().parents[1]
FIX = SERVER / "tests" / "fixtures"


def register(page, url, file, title, version, effective):
    page.goto(url + "#docs")
    page.locator("main [data-act=new]").first.click()
    page.set_input_files("#register [name=file]", FIX / file)
    page.fill("#register [name=title]", title)
    page.fill("#register [name=version]", version)
    page.fill("#register [name=effective]", effective)
    page.select_option("#register [name=kind]", "사내 규정")
    page.click("#register button.primary")
    expect(page.locator("#modal")).to_be_hidden()
    expect(page.locator("main h1")).to_have_text("정책 분석")


def check_default_db(tmp: str) -> None:
    env = {k: v for k, v in os.environ.items() if k != "POLICY_DB"} | {"PYTHONPATH": str(SERVER)}
    code = "from terms_rights_mcp.workspace import default_db; print(default_db())"
    out = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", code], cwd=tmp, env=env,
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()
    assert Path(out) == SERVER / ".policy-intelligence" / "workspace.sqlite3", out


def snap(page, name):
    page.evaluate("document.querySelector('#notice').hidden = true")
    page.screenshot(path=str(SERVER / "build" / "fix-shots" / name), full_page=True, animations="disabled")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server = subprocess.Popen(
            [sys.executable, "-B", "-X", "utf8", "-m", "terms_rights_mcp.policy_cli",
             "--db", str(Path(tmp) / "fix.db"), "serve", "--port", "0"],
            cwd=SERVER, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        browser = None
        check_default_db(tmp)
        try:
            url = re.search(r"http://\S+", server.stdout.readline())[0]
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)

            # 새 판을 먼저, 옛 판을 나중에 등록해도 전후는 시행일을 따른다
            register(page, url, "policy-v2.md", "자료 관리 규정", "2.0", "2026-06-01")
            register(page, url, "policy-v1.md", "자료 관리 규정", "1.0", "2025-01-01")
            page.goto(url + "#docs")
            expect(page.locator("tr[data-row] [data-label='최신 버전']")).to_have_text("2.0")
            page.goto(url + "#compare")
            expect(page.locator("main .empty")).to_contain_text("시행일이 앞선 버전이 없습니다")
            page.select_option("#selected", label="자료 관리 규정 · 2.0")
            expect(page.locator(".compareHead h3")).to_have_text(["이전 · 1.0", "이후 · 2.0"])

            register(page, url, "manual.txt", "자료 매뉴얼", "1.0", "2026-01-10")
            for width, height in ((1280, 800), (390, 640)):
                page.set_viewport_size({"width": width, "height": height})
                page.goto(url + "#conflict")
                page.locator("#items .item").first.click()
                page.fill("#decision [name=reviewer]", "   ")
                page.fill("#decision [name=note]", "확인")
                page.click("#decision button.primary")
                expect(page.locator("#modal .error")).to_contain_text("담당자")
                expect(page.locator("#modal .error")).to_be_in_viewport(ratio=1)
                page.click("#modal [data-act=close]")
                expect(page.locator("#modal")).to_be_hidden()

                for anchor in ("guide-conflict", "guide-start"):
                    page.goto(url + "#docs")
                    page.goto(url + "#" + anchor)
                    heading = page.locator(f"#{anchor}").locator("h2, h3").first
                    expect(heading).to_be_in_viewport()
                    top = heading.bounding_box()["y"]
                    bottom = page.locator("header").bounding_box()
                    assert top >= bottom["y"] + bottom["height"], (width, anchor, top, bottom)

            page.set_viewport_size({"width": 1280, "height": 800})
            # 입력이 있으면 Esc를 거듭 눌러도 남고, 빈 팝업은 닫힌다
            page.goto(url + "#docs")
            page.click("main [data-act=new]")
            page.keyboard.press("Escape")
            expect(page.locator("#modal")).to_be_hidden()
            page.click("main [data-act=new]")
            expect(page.locator("#register [name=kind]")).to_have_value("")
            page.fill("#register [name=title]", "입력 중")
            page.keyboard.press("Escape")
            page.keyboard.press("Escape")
            expect(page.locator("#modal")).to_be_visible()
            expect(page.locator("#register [name=title]")).to_have_value("입력 중")
            page.click("#modal [data-act=close]")
            expect(page.locator("#modal")).to_be_hidden()

            utf16 = Path(tmp) / "utf16.txt"
            utf16.write_text("제1조(보관)\n담당자는 기록을 30일간 보관해야 한다.\n", encoding="utf-16")
            register(page, url, utf16, "UTF16 문서", "1", "2026-01-01")
            expect(page.locator(".clauses blockquote").first).to_contain_text("보관해야 한다")

            # 검토를 저장해도 필터가 남고 담당자 이름이 채워진다
            page.goto(url + "#review")
            page.select_option("#status", "미검토")
            page.fill("#query", "자료")
            page.locator("#items .item:visible").first.click()
            page.fill("#decision [name=reviewer]", "법무팀")
            page.fill("#decision [name=note]", "확인")
            page.click("#decision button.primary")
            expect(page.locator("#modal")).to_be_hidden()
            expect(page.locator("#status")).to_have_value("미검토")
            expect(page.locator("#query")).to_have_value("자료")
            page.locator("#items .item:visible").first.click()
            expect(page.locator("#decision [name=reviewer]")).to_have_value("법무팀")
            page.click("#modal [data-act=close]")

            # 검색 결과가 없으면 안내하고 건수를 0으로 적는다
            page.goto(url + "#policy")
            page.select_option("#selected", label="자료 관리 규정 · 2.0")
            expect(page.locator("#modal")).to_be_hidden()
            for name in ("docs", "policy", "conflict", "review"):
                page.goto(url + "#" + name)
                page.fill("#query", "없는말zzz")
                expect(page.locator("#noresult")).to_be_visible()
                if name != "docs":
                    expect(page.locator("#count")).to_have_text("0")
                page.fill("#query", "")
                expect(page.locator("#noresult")).to_be_hidden()

            # 충돌 분석은 선택 문서가 근거에 있는 후보만 먼저 보여 준다
            register(page, url, "terms.html", "서비스 약관", "1", "2026-01-01")
            page.goto(url + "#docs")
            total = page.locator(".metrics a[href='#conflict'] strong").inner_text()
            page.goto(url + "#conflict")
            for item in page.locator("#items .item:visible").all():
                expect(item).to_contain_text("서비스 약관")
            assert int(page.inner_text("#count")) < int(total)
            page.select_option("#scope", "")
            expect(page.locator("#count")).to_have_text(total)
            page.goto(url + "#docs")
            page.click(".metrics a[href='#conflict']")
            expect(page.locator("#scope")).to_have_value("")
            expect(page.locator("#count")).to_have_text(total)

            page.goto(url + "#compare")
            page.select_option("#selected", label="자료 관리 규정 · 2.0")
            expect(page.locator(".side").first).to_be_hidden()
            page.set_viewport_size({"width": 390, "height": 800})
            expect(page.locator(".change .side").first).to_have_text("이전 · 1.0")
            expect(page.locator(".change .side").nth(1)).to_have_text("이후 · 2.0")
            expect(page.locator(".change .side").first).to_be_visible()
            snap(page, "compare-390.png")
            page.goto(url + "#conflict")
            snap(page, "conflict-390.png")
            page.fill("#query", "없는말zzz")
            snap(page, "noresult-390.png")
            page.set_viewport_size({"width": 1280, "height": 800})
            page.goto(url + "#docs")
            page.goto(url + "#conflict")
            snap(page, "conflict-1280.png")

            page.goto(url + "#compare")
            page.select_option("#selected", label="자료 관리 규정 · 2.0")
            expect(page.locator("#base")).to_be_visible()
            kept = page.input_value("#selected")
            page.reload()
            expect(page.locator("#selected")).to_have_value(kept)
            page.evaluate("sessionStorage.setItem('selection', '[999999, 0]')")
            page.reload()
            expect(page.locator("#selected")).to_be_visible()
            page.select_option("#selected", label="자료 관리 규정 · 2.0")
            expect(page.locator("#base")).to_be_visible()
            selected, base = page.input_value("#selected"), page.input_value("#base")
            page.goto(url + "#policy")
            server.terminate()
            server.wait(10)
            other = next(v for v in page.locator("#selected option").evaluate_all("o => o.map(x => x.value)") if v != selected)
            page.select_option("#selected", other)
            expect(page.locator("#notice")).to_contain_text("서버에 연결하지 못했습니다")
            expect(page.locator("#selected")).to_have_value(selected)
            page.evaluate("location.hash = 'compare'")
            expect(page.locator("#base")).to_have_value(base)
            assert not errors, errors
        finally:
            if browser:
                browser.close()
            if server.poll() is None:
                server.terminate()
                server.wait(10)
    print("회귀 E2E 통과")


if __name__ == "__main__":
    main()
