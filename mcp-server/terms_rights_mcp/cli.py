"""MCP 없이 쓰는 명령줄 도구.

예) py -m terms_rights_mcp.cli --app 넷플릭스 --url https://help.netflix.com/ko/legal/termsofuse --out netflix.md
    py -m terms_rights_mcp.cli --app 쿠팡 --file 쿠팡약관.txt --out coupang.md
"""
from __future__ import annotations

import argparse
import json
import sys

from . import analyzer


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="약관 조항 범주 표시 + 법 기준 비교 초안")
    ap.add_argument("--app", default="")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--url")
    src.add_argument("--file")
    ap.add_argument("--out", help="markdown 저장 경로 (없으면 화면 출력)")
    ap.add_argument("--json", help="전체 결과 JSON 저장 경로")
    a = ap.parse_args(argv)

    if a.url:
        r = analyzer.fetch_url(a.url)
    else:
        r = analyzer.read_file(a.file)
    if not r["ok"]:
        print(r["error"], file=sys.stderr)
        if a.url:
            print("브라우저에서 약관을 열어 파일로 저장한 뒤 --file로 지정할 수 있습니다.", file=sys.stderr)
        return 1
    if r.get("warning"):
        print("경고:", r["warning"], file=sys.stderr)
    if not r["text"].strip():
        print("원문이 비어 있습니다.", file=sys.stderr)
        return 1
    res = analyzer.analyze(r["text"], source=r.get("final_url") or r.get("path", ""),
                           app_name=a.app, fetched_at=r.get("fetched_at", ""))
    md = analyzer.render_markdown(res)
    try:
        save(a, md, res)
    except OSError as exc:
        print(f"저장하지 못했습니다: {exc.filename}", file=sys.stderr)
        return 1
    return 0


def save(a: argparse.Namespace, md: str, res: dict) -> None:
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"저장: {a.out}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(md)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    raise SystemExit(main())
