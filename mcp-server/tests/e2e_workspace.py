"""브라우저에서 원본 등록부터 검토 내보내기까지의 E2E."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
OUT = ROOT / "build" / ("browser-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))


def create_files(browser) -> None:
    sample = browser.new_page()
    sample.set_content("<p>1. Staff must retain logs for 30 days.</p>"
                       "<p style='break-before:page'>2. Staff may review logs.</p>")
    sample.pdf(path=str(OUT / "contract.pdf"))
    sample.close()
    with ZipFile(OUT / "operations.docx", "w") as archive:
        archive.writestr("[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        archive.writestr("_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        archive.writestr("word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>제1조(점검) 관리자는 매일 시설을 점검해야 한다.</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>제2조(보고) 관리자는 점검표를 제출해야 한다.</w:t></w:r></w:p></w:body></w:document>')


def workflow(url: str, browser) -> None:
    create_files(browser)
    page = browser.new_page(viewport={"width": 1366, "height": 900}, accept_downloads=True)
    page.set_default_timeout(6500)
    errors, remote = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda req: remote.append(req.url) if not req.url.startswith(url + "/") else None)
    page.goto(url)
    main = page.locator("main")
    modal = page.locator("#modal")
    expect(main).to_contain_text("첫 정책 문서")
    log = []

    def record(msg):
        log.append(msg)
        print(msg, flush=True)
        (OUT / "checks.txt").write_text("\n".join(log) + "\n", encoding="utf-8")

    def nav(key):
        if page.viewport_size["width"] <= 870:
            page.locator("#menu").click()
            expect(page.locator("#mobileMenu")).to_be_visible()
        page.locator(f'nav a[href="#{key}"]').click()
        expect(page.locator("#mobileMenu")).not_to_be_visible()
        expect(page.locator(f'nav a[href="#{key}"]')).to_have_attribute("aria-current", "page")

    def download(locator, filename):
        with page.expect_download() as pending:
            locator.click()
        path = OUT / filename
        pending.value.save_as(str(path))
        return path

    samples = ("policy-v1.md", "manual.txt", "policy-v2.md")
    main.get_by_role("link", name="가상 문서로 시작하기").click()
    expect(page.locator("#guide-start")).to_be_in_viewport()
    expect(main.locator(".manual section")).to_have_count(8)
    for name in samples:
        path = download(main.locator(f'a[download="{name}"]'), name)
        assert path.read_bytes() == (FIX / name).read_bytes()
    for target in ("why", "cases", "methods", "arch", "flow", "ops"):
        main.locator(f'.manual-toc a[href="#guide-{target}"]').click()
        expect(main.locator(f"#guide-{target}")).to_be_in_viewport()
    expect(main.locator(".manual-arch")).to_contain_text("SQLite")
    expect(main.locator(".manual-flow")).to_contain_text("담당자 판단")
    record("앱 안내서 8개 장, 목차 이동, 구성도·흐름도 및 실습 파일 3개 확인")
    offline = browser.new_page(accept_downloads=True, viewport={"width": 390, "height": 844})
    offline.on("pageerror", lambda e: errors.append(str(e)))
    offline.on("request", lambda req: remote.append(req.url) if req.url.startswith("http") else None)
    offline.goto((ROOT.parent / "guide.html").as_uri())
    assert offline.locator(".manual h2").all_text_contents() == main.locator(".manual h2").all_text_contents()
    offline.locator(".manual-cta").click()
    expect(offline.locator("#guide-start")).to_be_in_viewport()
    assert offline.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for name in samples:
        with offline.expect_download() as local:
            offline.locator(f'a[download="{name}"]').click()
        local.value.save_as(str(OUT / ("offline-" + name)))
        assert (OUT / ("offline-" + name)).read_bytes() == (FIX / name).read_bytes()
    offline.get_by_role("link", name="기존 약관 도구 안내서").click()
    expect(offline.locator("h1")).to_contain_text("약관 속 내 권리")
    offline.close()
    record("오프라인 안내서 목차·실습 원본 일치 및 기존 약관 안내서 연결 확인")
    nav("docs")

    def upload(path, name, kind, expected, parent="", version="v1"):
        main.get_by_role("button", name="문서 등록", exact=True).click()
        modal.locator("input[type=file]").set_input_files(path)
        modal.locator("[name=title]").fill(name)
        modal.locator("[name=kind]").select_option(kind)
        modal.locator("[name=version]").fill(version)
        modal.locator("[name=effective]").fill("2026-01-01" if version == "v1" else "2026-02-01")
        if parent:
            modal.locator("[name=parent]").select_option(parent)
        modal.locator(".primary").click()
        expect(modal).not_to_be_visible()
        expect(main.locator("h1")).to_have_text("정책 분석")
        expect(main.locator(".box h2").first).to_contain_text(name)
        expect(main).to_contain_text(expected)
        saved = download(main.get_by_text("원본 저장"), "original-" + path.name)
        assert path.read_bytes() == saved.read_bytes()
        record(f"{path.name} · 원본 바이트 및 위치 확인")

    upload(OUT / "policy-v1.md", "자료 관리 규정", "사내 규정", "행 2")
    expect(main).to_contain_text("팀장의 사전 승인")
    nav("conflict")
    expect(main).to_contain_text("검토 후보를 찾지 못했습니다")
    record("동일 규정의 명시적 허용 예외는 충돌에서 제외")
    upload(OUT / "contract.pdf", "기록 계약", "계약서", "쪽 2")
    expect(main).to_contain_text("retain logs")
    upload(OUT / "operations.docx", "시설 운영", "운영 정책", "본문 문단 2")
    upload(FIX / "terms.html", "가상 약관", "약관", "추출문 행")
    expect(main).not_to_contain_text("숨은 내용")
    main.locator(".risk").filter(has_text="자동갱신").first.click()
    expect(modal).to_contain_text("법 기준 대조")
    modal.locator(".law summary").first.click()
    expect(modal).to_contain_text("대한민국")
    modal.locator("[data-act=close]").click()
    upload(OUT / "manual.txt", "자료 매뉴얼", "업무 매뉴얼", "행 2", "자료 관리 규정")
    nav("conflict")
    expect(main).not_to_contain_text("보관·삭제 의무 충돌")
    upload(OUT / "policy-v2.md", "자료 관리 규정", "사내 규정", "90일간", version="v2")
    expect(main).to_contain_text("모호한 표현")
    expect(main).to_contain_text("책임 주체 확인")
    main.locator("[data-act=history]").click()
    modal.locator("[data-version]").click()
    modal.locator("input[type=file]").set_input_files(FIX / "policy-v1.md")
    modal.locator("[name=version]").fill("v2")
    modal.locator("[name=effective]").fill("2026-03-01")
    modal.locator(".primary").click()
    expect(modal.locator(".error")).to_contain_text("이미 등록")
    modal.locator("[data-act=close]").click()
    record("중복 버전 덮어쓰기 거부")
    nav("docs")
    expect(main.locator("tbody tr")).to_have_count(5)
    main.locator("tbody tr").filter(has_text="자료 관리 규정").locator("[data-history]").click()
    expect(modal.locator(".record")).to_have_count(2)
    modal.locator("[data-act=close]").click()
    nav("compare")
    expect(main.locator(".change")).to_have_count(4)
    for text in ("추가", "삭제", "변경", "30일간", "90일간", "권리", "금지"):
        expect(main).to_contain_text(text)
    nav("impact")
    expect(main).to_contain_text("자료 매뉴얼")
    expect(main).to_contain_text("직접 참조")
    expect(main).not_to_contain_text("추가 영향")
    record("추가·삭제·변경 및 권리→금지, 기한 비교와 영향 참조 확인")
    nav("conflict")
    expect(main).to_contain_text("보관·삭제 의무 충돌")
    record("30일 보관과 45일 내 삭제는 제외, 90일 보관으로 개정한 뒤 충돌 후보 확인")
    for text in ("문서 내부", "상하위 규정", "기한 차이", "중복 의무", "상반된 규정", "예외 조건 차이", "적용 범위 차이"):
        expect(main).to_contain_text(text)
    item = main.locator(".item").filter(has_text="기한 차이").first
    for status in ("검토 중", "확정", "기각"):
        item.click()
        expect(modal.locator(".evidence")).to_have_count(2)
        modal.locator("[name=status]").select_option(status)
        modal.locator("[name=reviewer]").fill("검토팀")
        modal.locator("[name=note]").fill(status + " 근거 확인")
        if status == "확정":
            modal.locator(".evidence").first.click()
            expect(modal).to_contain_text("조항 전체")
            expect(modal.locator("[name=note]")).to_have_value(status + " 근거 확인")
        modal.locator(".primary").click()
        expect(modal).not_to_be_visible()
        expect(item).to_contain_text(status)
    page.reload()
    nav("review")
    expect(main).to_contain_text("전체 판단 이력 · 3건")
    for selector, filename in (("report", "review.md"), ("json", "view.json")):
        page.locator("#export summary").click()
        download(page.locator(f'#downloads a[href^="/api/{selector}"]'), filename)
    report = (OUT / "review.md").read_text(encoding="utf-8")
    assert all(x in report for x in ["기각 근거 확인", "자료 매뉴얼", "대한민국", "90일간"])
    data = json.loads((OUT / "view.json").read_text(encoding="utf-8"))
    assert len(data["history"]) == 3 and data["history"][-1]["status"] == "기각"
    sources = {v["id"]: page.request.get(f"{url}/api/document?doc={v['id']}").json()["text"]
               for v in data["versions"]}
    for i in data["findings"] + data["changes"]:
        assert i["evidence"]
        for r in i["evidence"]:
            assert r["quote"] == sources[r["doc"]][r["start"]:r["end"]]
    record(f"검토 3회 영속화, Markdown·JSON 다운로드, 후보 {len(data['findings'])}건의 전체 인용 범위 확인")
    for width in (390, 1366):
        page.set_viewport_size({"width": width, "height": 844})
        for key in ("docs", "policy", "compare", "conflict", "impact", "review", "guide"):
            nav(key)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, key)
            if width == 1366 and key != "guide":
                selection = page.locator("#selected").input_value() if key != "docs" else ""
                page.locator("#page-help").click()
                section = main.locator("#guide-" + key)
                expect(section).to_be_in_viewport()
                section.locator(".resume").click()
                expect(page.locator(f'nav a[href="#{key}"]')).to_have_attribute("aria-current", "page")
                if selection:
                    expect(page.locator("#selected")).to_have_value(selection)
    assert not errors and not remote, (errors, remote)
    record("6개 화면 도움말 왕복과 문서 선택 유지, 390·1366px에서 안내서 포함 7개 메뉴 가로 넘침 없음, 브라우저 오류·외부 요청 0건")
    page.close()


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
                browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome"), headless=True)
                workflow(url, browser)
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
