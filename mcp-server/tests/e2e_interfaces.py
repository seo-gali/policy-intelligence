"""CLI, 웹 수집과 MCP 표준 입출력 사용자 흐름."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from mcp import ClientSession, StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / ("interfaces-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
FIX = ROOT / "tests" / "fixtures"


def cli(*args, legacy=False):
    module = "terms_rights_mcp.cli" if legacy else "terms_rights_mcp.policy_cli"
    command = [sys.executable, "-m", module]
    if not legacy:
        command += ["--db", str(OUT / "policy.sqlite3")]
    result = subprocess.run(command + list(map(str, args)), cwd=ROOT, capture_output=True,
                            encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=35)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


def cli_fails(expected, *args, legacy=False):
    try:
        cli(*args, legacy=legacy)
    except RuntimeError as exc:
        message = str(exc)
        assert expected in message and "Errno" not in message and "Traceback" not in message, message
        print("  ", message.strip().splitlines()[0])
    else:
        raise AssertionError(f"실패해야 합니다: {args}")


def cli_errors(url: str) -> None:
    meta = ("--title", "오류", "--kind", "약관", "--effective", "2026-01-01", "--version", "v1")
    empty = OUT / "empty.txt"
    empty.write_text("  ", encoding="utf-8")
    port = url.split(":")[2].split("/")[0]
    cli_fails("파일을 찾을 수 없습니다", "add", "--file", "nofile.txt", *meta)
    cli_fails("파일을 읽을 수 없습니다", "add", "--file", FIX, *meta)
    cli_fails("HTTP 404", "add", "--url", url + ".none", *meta)
    cli_fails("주소에 연결할 수 없습니다", "add", "--url", "http://127.0.0.1:1/", *meta)
    cli_fails("덮어쓰지 않습니다", "report", "--out", OUT / "review.md")
    cli_fails("저장할 수 없습니다", "report", "--out", OUT / "none" / "r.md")
    cli_fails("0~65535", "serve", "--port", "99999")
    cli_fails(f"포트 {port}번", "serve", "--port", port)
    cli_fails("파일을 읽을 수 없습니다", "--file", "nofile.txt", legacy=True)
    cli_fails("원문이 비어 있습니다", "--file", empty, legacy=True)
    print("CLI errors PASS")


async def mcp_check(url: str) -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "run_server.py")])
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        names = [t.name for t in (await session.list_tools()).tools]
        assert set(names) >= {"analyze_terms", "split_terms", "fetch_terms", "law_reference",
                              "list_categories", "analyze_policy"}
        answers = {}
        for name, args in [
            ("fetch_terms", {"url": url}),
            ("analyze_terms", {"text": (FIX.parent / "sample_ko.txt").read_text(encoding="utf-8")}),
            ("analyze_policy", {"text": (FIX / "policy-v2.md").read_text(encoding="utf-8"),
                                "previous_text": (FIX / "policy-v1.md").read_text(encoding="utf-8"),
                                "related_text": (FIX / "manual.txt").read_text(encoding="utf-8"),
                                "subordinate": True})]:
            result = await session.call_tool(name, args)
            raw = result.model_dump(by_alias=True, mode="json")
            assert not raw.get("isError"), raw["content"]
            answers[name] = raw.get("structuredContent") or json.loads(raw["content"][0]["text"])
        for name, args, expected in [
            ("law_reference", {"category": "no_such"}, "없는 범주입니다: no_such"),
            ("law_reference", {"ids": ["ZZ"]}, "기준표에 없는 기준 id입니다: ZZ"),
            ("law_reference", {}, "category 또는 ids"),
            ("analyze_policy", {"text": ""}, "선택본 원문이 비어 있습니다"),
            ("analyze_policy", {"text": "제1조 보관한다.", "related_text": "제1조 보관한다.",
                                "related_title": "정책"}, "related_title"),
            ("analyze_policy", {"text": "가" * 300_001}, "30만 자"),
            ("analyze_terms", {"text": "   "}, "내용을 넣어 주세요"),
            ("analyze_terms", {"file_path": str(OUT / "empty.txt")}, "원문이 비어 있습니다")]:
            result = await session.call_tool(name, args)
            raw = result.model_dump(by_alias=True, mode="json")
            message = raw["content"][0]["text"]
            assert expected in message, (name, args.keys(), message)
            assert raw.get("isError") or json.loads(message)["ok"] is False, message
        print("MCP errors PASS")
        (OUT / "mcp.json").write_text(json.dumps(answers, ensure_ascii=False, indent=2), encoding="utf-8")
        assert "갱신" in answers["fetch_terms"]["text"]
        assert "자동갱신" in answers["analyze_terms"]["summary_markdown"]
        assert "상하위 규정" in str(answers["analyze_policy"]["findings"])
        assert len(answers["analyze_policy"]["changes"]) == 4
        print("MCP stdio PASS", names)


def main() -> None:
    OUT.mkdir(parents=True)
    print(OUT, flush=True)
    for lang in ("ko", "en"):
        md, result = OUT / f"{lang}.md", OUT / f"{lang}.json"
        cli("--app", "가상앱", "--file", f"tests/sample_{lang}.txt", "--out", md, "--json", result, legacy=True)
        text = md.read_text(encoding="utf-8")
        assert "자동갱신" in text and "법률 자문이 아닙니다" in text
        assert json.loads(result.read_text(encoding="utf-8"))["categories_found"]["auto_renewal"] >= 1
    print("Legacy CLI ko/en PASS")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(FIX)))
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/terms.html"
    try:
        cli("add", "--url", url, "--title", "가상 약관", "--kind", "약관", "--effective", "2026-01-01", "--version", "v1")
        view = json.loads(cli("view"))
        assert view["document"]["source"] == url and "숨은 내용" not in view["document"]["text"]
        assert view["laws"]["T9"]["jurisdiction"] == "대한민국"
        cli("review", "--id", view["findings"][0]["id"], "--status", "검토 중", "--reviewer", "검토팀", "--note", "출처 확인")
        cli("report", "--out", OUT / "review.md")
        assert "출처 확인" in (OUT / "review.md").read_text(encoding="utf-8")
        print("Policy CLI URL, law, review, Markdown PASS")
        cli_errors(url)
        asyncio.run(mcp_check(url))
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
