"""등록 거부 문구, 추출 결과, 배지, 내보내기 메뉴, 실습 화면과 좁은 화면 배치의 회귀 E2E."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from pypdf import PdfWriter

SERVER = Path(__file__).resolve().parents[1]
FIX = SERVER / "tests" / "fixtures"
SHOTS = SERVER / "build" / "detail-shots"


def fill(page, url, file, title, kind="약관", version="1", effective="2026-01-01"):
    page.goto(url + "#docs")
    page.locator("main [data-act=new]").first.click()
    page.set_input_files("#register [name=file]", file)
    page.fill("#register [name=title]", title)
    page.fill("#register [name=version]", version)
    page.fill("#register [name=effective]", effective)
    page.select_option("#register [name=kind]", kind)
    page.click("#register button.primary")


def register(page, *args, **kwargs):
    fill(page, *args, **kwargs)
    expect(page.locator("#modal")).to_be_hidden()
    expect(page.locator("main h1")).to_have_text("정책 분석")


def snap(page, name):
    page.evaluate("document.querySelector('#notice').hidden = true")
    page.screenshot(path=str(SHOTS / name), full_page=True, animations="disabled")


def rejects(page, url, tmp):
    locked = PdfWriter()
    locked.add_blank_page(100, 100)
    blank = PdfWriter()
    blank.add_blank_page(100, 100)
    locked.encrypt("secret")
    locked.write(tmp / "locked.pdf")
    blank.write(tmp / "scan.pdf")
    for name, data, message in [
        ("a.exe", b"MZ", "지원하지 않는 형식입니다"), ("noext", b"text", "지원하지 않는 형식입니다"),
        ("empty.txt", b"", "내용이 없는 파일입니다"), ("big.txt", b"a" * 5_000_001, "5 MB를"),
        ("broken.docx", b"broken", "파일을 열 수 없습니다"), ("long.txt", b"a " * 150_001, "30만 자를 넘습니다"),
        ("locked.pdf", None, "암호가 걸린 PDF"), ("scan.pdf", None, "글자를 찾지 못했습니다")]:
        if data is not None:
            (tmp / name).write_bytes(data)
        fill(page, url, tmp / name, "거부 " + name)
        expect(page.locator("#modal .error")).to_contain_text(message)
        page.click("#modal [data-act=close]")
        expect(page.locator("#modal")).to_be_hidden()


def facts(page, quote):
    return page.locator(".fact").filter(has_text=quote).first


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, sync_playwright() as pw:
        tmp = Path(folder)
        env = {k: v for k, v in os.environ.items() if k != "POLICY_MODEL"} | {"TEMP": folder, "TMP": folder}
        server = subprocess.Popen(
            [sys.executable, "-B", "-X", "utf8", "-m", "terms_rights_mcp.policy_cli",
             "--db", str(tmp / "details.db"), "serve", "--port", "0"],
            cwd=SERVER, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        browser = None
        try:
            url = re.search(r"http://\S+", server.stdout.readline())[0]
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(url)

            # 문서가 없어도 메뉴마다 그 화면의 결과 예시가 다르게 보인다
            seen = set()
            for name in ("policy", "conflict", "compare", "impact", "review"):
                page.goto(url + "#" + name)
                expect(page.locator(".hero")).to_have_count(0)
                expect(page.locator(".preview figure")).to_be_visible()
                seen.add(page.inner_text(".preview"))
                if name == "compare":  # 배지는 해당 버전 바로 아래에 있어야 한다
                    expect(page.locator(".preview .cols > div")).to_contain_text(["권리", "금지"])
                for width in (1280, 390):
                    page.set_viewport_size({"width": width, "height": 800})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
                    snap(page, f"empty-{name}-{width}.png")
                page.set_viewport_size({"width": 1280, "height": 800})
                with page.expect_popup() as opened:
                    page.click(".preview [data-act=practice]")
                expect(opened.value).to_have_url(re.compile("#" + name + "$"))
                expect(opened.value.locator("#selected")).to_be_visible()
                expect(opened.value.locator("#items .item:visible, .change, .clauses article").first).to_be_visible()
                opened.value.close()
            assert len(seen) == 5
            page.goto(url + "#docs")

            # 실습 화면은 예제가 등록된 채 새 탭으로 열리고 원래 저장소에는 쓰지 않는다
            snap(page, "welcome-1280.png")
            with page.expect_popup() as opened:
                page.locator(".hero [data-act=practice]").click()
            practice = opened.value
            practice.on("pageerror", lambda e: errors.append(str(e)))
            expect(practice.locator("tr[data-row]")).to_have_count(2)
            expect(practice.locator(".practice")).to_contain_text("서버를 끄면 지워집니다")
            expect(practice.locator("#storage")).to_have_text("실습용 임시 저장소")
            expect(page.locator("#storage")).to_have_text("이 PC에 원본과 이력 저장")
            snap(practice, "practice-1280.png")
            practice.goto(practice.url.split("#")[0] + "#conflict")
            expect(practice.locator("#items")).to_contain_text("보관·삭제 의무 충돌")
            practice.goto(practice.url.split("#")[0] + "#guide-start")
            expect(practice.locator("#guide-start [data-act=practice]")).to_have_count(0)
            practice.close()
            page.reload()
            expect(page.locator(".hero")).to_be_visible()
            page.goto(url + "#guide-start")
            with page.expect_popup() as opened:
                page.locator("#guide-start [data-act=practice]").click()
            expect(opened.value.locator("tr[data-row]")).to_have_count(2)
            opened.value.close()

            rejects(page, url, tmp)

            english = tmp / "english.txt"
            english.write_text("1. Renewal\nYour subscription renews automatically.\n2. Data\n"
                               "We may share your personal data with third parties.\n", encoding="utf-8")
            register(page, url, english, "영문 약관")
            expect(page.locator(".clauses h3").first).to_have_text("1. Renewal")
            page.get_by_role("link", name="연결 방법 보기").click()
            expect(page.locator("#guide-llm")).to_be_in_viewport()

            # 이용권과 환불은 주체가 아니다
            register(page, url, FIX / "terms.html", "서비스 약관")
            expect(facts(page, "이용권은 매월")).to_contain_text("대상 이용권")
            expect(facts(page, "부분 환불은 불가")).to_contain_text("행위 환불")
            expect(page.locator(".clauses")).not_to_contain_text("주체")
            register(page, url, SERVER / "tests" / "sample_ko.txt", "구독 약관")
            changed = facts(page, "회사는 이용료를 변경할 수 있으며")
            for text in ("주체 회사", "대상 이용료", "행위 변경"):
                expect(changed).to_contain_text(text)
            snap(page, "policy-1280.png")

            register(page, url, FIX / "policy-v1.md", "자료 관리 규정", "사내 규정", "1.0", "2025-01-01")
            register(page, url, FIX / "manual.txt", "자료 매뉴얼", "업무 매뉴얼", "1.0", "2025-01-10")
            register(page, url, FIX / "policy-v2.md", "자료 관리 규정", "사내 규정", "2.0", "2026-06-01")
            # 불러오는 동안 다른 메뉴로 옮기면 그 화면에 남는다
            page.goto(url + "#docs")
            page.route("**/api/view*", lambda route: (page.wait_for_timeout(400), route.continue_()))
            page.locator("[data-open]").filter(has_text="자료 관리 규정").click()
            page.evaluate("location.hash = 'compare'")
            with page.expect_response("**/api/view*"):
                pass
            page.wait_for_timeout(200)
            expect(page.locator("main h1")).to_have_text("버전 비교")
            page.unroute("**/api/view*")
            page.goto(url + "#policy")
            red, green = (page.locator(".fact .chip", has_text=t).first for t in ("금지", "권리"))
            assert red.evaluate("e => getComputedStyle(e).color") != green.evaluate("e => getComputedStyle(e).color")

            page.click("#export summary")
            expect(page.locator("#downloads")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.locator("#downloads")).to_be_hidden()
            expect(page.locator("#export summary")).to_be_focused()

            # 같은 분류의 배지는 목록과 상세에서 색이 같다
            for name, title in (("conflict", "충돌 후보"), ("impact", "영향 후보"), ("review", "검토 후보")):
                page.goto(url + "#" + name)
                expect(page.locator(".filters h2")).to_contain_text(title)
            for width in (1280, 1010, 880, 700, 390, 320):  # 필터가 좁아져도 제목은 한 줄이다
                page.set_viewport_size({"width": width, "height": 800})
                for name in ("conflict", "impact", "review"):
                    page.goto(url + "#" + name)
                    assert page.locator(".filters h2").bounding_box()["height"] < 40, (name, width)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
            page.set_viewport_size({"width": 1280, "height": 800})
            for group, tone in (("위험", "amber"), ("영향", "blue"), ("문서 간", "red")):
                item = page.locator(".item").filter(has=page.locator(f".chip.{tone}", has_text=group)).first
                item.click()
                expect(page.locator(f"#modal .chip.{tone}", has_text="후보").first).to_be_visible()
                page.click("#modal [data-act=close]")
                expect(page.locator("#modal")).to_be_hidden()
            snap(page, "review-1280.png")

            page.goto(url + "#impact")
            tops = page.locator(".context > *").evaluate_all("es => es.map(e => e.getBoundingClientRect().bottom)")
            assert max(tops) - min(tops) < 20, tops
            snap(page, "impact-1280.png")

            register(page, url, FIX / "ambiguous.txt", "긴 버전 문서", "운영 정책", "v" * 64)
            page.goto(url + "#docs")
            row = page.locator("tr[data-row]").filter(has_text="긴 버전 문서")
            assert row.bounding_box()["height"] < 110, row.bounding_box()
            snap(page, "docs-1280.png")
            page.set_viewport_size({"width": 320, "height": 800})
            snap(page, "docs-320.png")
            page.locator("main [data-act=new]").first.click()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "register-320.png"), animations="disabled")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.click("#modal [data-act=close]")

            page.set_viewport_size({"width": 1280, "height": 800})
            page.goto((SERVER.parent / "guide-terms-rights.html").as_uri())
            for seg in page.locator("td .seg, header .seg").all():
                assert seg.evaluate("e => e.getClientRects().length") == 1, seg.inner_text()
            for width in (1280, 390):
                page.set_viewport_size({"width": width, "height": 800})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                for code in page.locator("pre code").all():
                    # 좁은 화면에서도 명령과 코드의 줄바꿈이 남아야 한다
                    assert code.evaluate("e => getComputedStyle(e).whiteSpace").startswith("pre"), width
                page.screenshot(path=str(SHOTS / f"guide-terms-{width}.png"), full_page=True)
            assert not errors, errors
        finally:
            if browser:
                browser.close()
            server.terminate()
            server.wait(10)
    print("세부 회귀 E2E 통과")


if __name__ == "__main__":
    main()
