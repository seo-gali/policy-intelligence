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
    try:
        with path.open("rb") as f:
            data = f.read(analyzer.MAX_BYTES + 1)
    except FileNotFoundError:
        raise ValueError(f"파일을 찾을 수 없습니다: {path}") from None
    except OSError:
        raise ValueError(f"파일을 읽을 수 없습니다: {path}") from None
    return store.register(data, path.name, **meta)


def save(path: str, text: str) -> None:
    try:
        with Path(path).open("x", encoding="utf-8") as f:
            f.write(text)
    except FileExistsError:
        raise ValueError(f"이미 있는 파일은 덮어쓰지 않습니다: {path}. 다른 이름을 지정해 주세요.") from None
    except OSError:
        raise ValueError(f"저장할 수 없습니다: {path}. 폴더와 쓰기 권한을 확인해 주세요.") from None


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
            port = args["port"]
            if not 0 <= port <= 65535:
                raise ValueError("포트는 0~65535 사이로 지정해 주세요.")
            try:
                serve(store, port)
            except OSError:
                raise ValueError(f"포트 {port}번을 열 수 없습니다. 이미 실행 중인지 확인하거나 "
                                 "--port로 다른 번호를 지정해 주세요.") from None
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
            save(args["out"], output)
        else:
            sys.stdout.reconfigure(encoding="utf-8")
            print(output)
        return 0
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error):
        print("저장소에 접근할 수 없습니다. --db 파일을 확인해 주세요.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
