"""정책 저장소 명령줄 인터페이스."""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from . import analyzer, report
from .documents import KINDS
from .workspace import Workspace, dump


def register_source(store: Workspace, file: str = "", url: str = "", **meta) -> int:
    if bool(file) == bool(url):
        raise ValueError("파일 또는 URL 하나를 지정하세요.")
    if url:
        response = analyzer.fetch_url(url, include_original=True)
        if not response["ok"]:
            raise ValueError(response["error"])
        ctype = response["content_type"].lower()
        if "html" in ctype:
            filename = "web.html"
        elif "pdf" in ctype:
            filename = "web.pdf"
        elif "text/plain" in ctype:
            filename = "web.txt"
        else:
            raise ValueError("HTML, TXT, PDF 주소만 지원합니다.")
        return store.register(response["original"], filename, source=response["final_url"],
                              charset=response["charset"], warning=response.get("warning", ""),
                              **{k: v for k, v in meta.items() if k != "source"})
    path = Path(file)
    with path.open("rb") as f:
        return store.register(f.read(analyzer.MAX_BYTES + 1), path.name, **meta)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Policy Intelligence")
    parser.add_argument("--db", default="", help="SQLite 저장소")
    subs = parser.add_subparsers(dest="command", required=True)
    add = subs.add_parser("add", help="파일 또는 공개 웹 원본 등록")
    source = add.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", default="")
    source.add_argument("--url", default="")
    for arg in ("title", "version", "effective"):
        add.add_argument("--" + arg, required=True)
    add.add_argument("--kind", choices=KINDS, required=True)
    add.add_argument("--parent", default="")
    add.add_argument("--source", default="")
    for name in ("view", "report", "review"):
        cmd = subs.add_parser(name)
        cmd.add_argument("--doc", type=int, default=0)
        cmd.add_argument("--base", type=int, default=0)
        if name == "review":
            for arg in ("id", "status", "reviewer", "note"):
                cmd.add_argument("--" + arg, required=True)
        else:
            cmd.add_argument("--out")
    llm = subs.add_parser("llm")
    llm.add_argument("--doc", type=int, required=True)
    llm.add_argument("--model", required=True)
    web = subs.add_parser("serve")
    web.add_argument("--port", type=int, default=8765)
    args = vars(parser.parse_args(argv))
    command = args.pop("command")
    try:
        store = Workspace(args.pop("db"))
        if command == "serve":
            from .web import serve
            serve(store, args["port"])
            return 0
        if command == "add":
            output = dump({"id": register_source(store, **args)})
        elif command == "llm":
            output = dump(store.classify(args["doc"], args["model"]))
        elif command == "review":
            output = dump(store.review(args["id"], args["status"], args["reviewer"],
                                       args["note"], args["doc"], args["base"]))
        else:
            view = store.view(args["doc"], args["base"])
            output = report.markdown(view) if command == "report" else dump(view)
        if args.get("out"):
            with Path(args["out"]).open("x", encoding="utf-8") as f:
                f.write(output)
        else:
            sys.stdout.reconfigure(encoding="utf-8")
            print(output)
        return 0
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except sqlite3.Error:
        print("저장소에 접근할 수 없습니다. --db 파일을 확인하세요.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
