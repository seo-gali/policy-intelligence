"""README에 넣을 화면을 예제 문서로 찍습니다. 실제 저장소는 열지 않습니다."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mcp-server"))

from terms_rights_mcp.web import Server  # noqa: E402
from terms_rights_mcp.workspace import Workspace  # noqa: E402


def main() -> None:
    out = ROOT / "docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder, sync_playwright() as pw:
        server = Server(0, Workspace(str(Path(folder) / "empty.sqlite3")))
        Thread(target=server.serve_forever, daemon=True).start()
        url = server.open_practice()
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1010, "height": 1500}, device_scale_factor=2)

        def shot(name: str, first: str, last: str, pad: int = 0) -> None:
            """first부터 last까지의 영역만 찍는다."""
            page.mouse.move(0, 0)
            page.wait_for_timeout(500)  # 등장 움직임이 끝난 뒤 찍는다
            a, b = page.locator(first).first.bounding_box(), page.locator(last).last.bounding_box()
            clip = dict(x=a["x"] - pad, y=a["y"] - pad, width=a["width"] + pad * 2,
                        height=b["y"] + b["height"] - a["y"] + pad * 2)
            page.screenshot(path=str(out / name), animations="disabled", clip=clip)

        page.goto(url + "#conflict")
        expect(page.locator(".item:visible").first).to_be_visible()
        shot("conflict.png", "main .filters", "#items .item:visible")
        page.locator(".item:visible").filter(has_text="보관·삭제 의무 충돌").first.click()
        expect(page.locator("#decision")).to_be_attached()
        page.evaluate("document.activeElement.blur()")
        shot("evidence.png", "#modal .dialogTitle", "#modal .evidence")
        page.click("#modal [data-act=close]")
        page.goto(url + "#compare")
        expect(page.locator(".change").first).to_be_visible()
        page.evaluate("window.scrollTo(0, 0)")
        shot("compare.png", ".context", ".change:nth-of-type(3)", pad=10)
        browser.close()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
