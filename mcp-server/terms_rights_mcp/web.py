"""루프백 전용 문서 검토 UI."""
from __future__ import annotations

import base64
import json
import os
import sqlite3
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from . import report
from .workspace import Workspace, dump

STATIC = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
          "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/mark.svg": ("mark.svg", "image/svg+xml"),
          "/favicon.ico": ("mark.svg", "image/svg+xml"), "/papers.svg": ("papers.svg", "image/svg+xml")}
ASSETS = Path(__file__).parent / "static"


def number(value: str) -> int:
    if not value.isascii() or not value.isdigit() or len(value) > 18:
        raise ValueError("문서 번호를 확인하세요.")
    return int(value)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # 본문을 보내지 않는 연결이 스레드를 계속 잡지 않게 한다

    def send(self, data, mime="application/json", code=200, filename=""):
        if not isinstance(data, bytes):
            data = dump(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + ("; charset=utf-8" if mime != "application/octet-stream" else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if filename:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(filename, safe=""))
        self.end_headers()
        self.wfile.write(data)

    def local(self) -> bool:
        host = self.headers.get("Host", "")
        port = self.server.server_port
        return (host in (f"127.0.0.1:{port}", f"localhost:{port}")
                and self.headers.get("Origin") in (None, "http://" + host)
                and self.headers.get("Sec-Fetch-Site") in (None, "none", "same-origin"))

    def target(self) -> tuple[str, int, int]:
        url = urlsplit(self.path)
        q = parse_qs(url.query)
        doc, base = (number(q.get(key, ["0"])[0]) for key in ("doc", "base"))
        return url.path, doc, base

    def body(self) -> dict:
        length = number(self.headers.get("Content-Length", "0"))
        if length > 7_000_000:
            # 남은 본문을 읽지 않고 닫으면 클라이언트가 오류 문구 대신 연결 끊김을 받는다
            left = min(length, 20_000_000)
            while left and (chunk := self.rfile.read(min(left, 65536))):
                left -= len(chunk)
        if self.headers.get("Content-Type") != "application/json" or not 0 < length <= 7_000_000:
            raise ValueError("요청 크기 또는 형식 오류")
        try:
            body = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict) or not all(isinstance(x, str) for x in body.values()):
            raise ValueError("입력 형식 오류")
        return body

    def get(self):
        path = urlsplit(self.path).path
        if path in STATIC:
            filename, mime = STATIC[path]
            return self.send((ASSETS / filename).read_bytes(), mime)
        if not path.startswith("/api/"):
            return self.send((ASSETS / "404.html").read_bytes(), "text/html", code=404)
        store = self.server.store
        path, doc, base = self.target()
        if path == "/api/original":
            name, content = store.original(doc)
            return self.send(content, "application/octet-stream", filename=name)
        if path == "/api/document":
            return self.send(store.document(doc))
        if path in ("/api/view", "/api/report", "/api/json"):
            data = store.view(doc, base)
            if path == "/api/report":
                return self.send(report.markdown(data).encode(), "text/markdown", filename="policy-review.md")
            return self.send(data, filename="policy-review.json" if path == "/api/json" else "")
        self.send({"error": "경로를 찾을 수 없습니다."}, code=404)

    def post(self):
        body = self.body()
        store = self.server.store
        path, doc, base = self.target()
        if path == "/api/register":
            try:
                data = base64.b64decode(body.get("data", ""), validate=True)
            except ValueError:
                raise ValueError("파일 내용을 읽을 수 없습니다. 다시 선택해 주세요.") from None
            meta = {k: body.get(k, "") for k in ("filename", "title", "kind", "version", "effective", "source", "parent")}
            return self.send({"id": store.register(data, **meta)})
        if path == "/api/review":
            return self.send(store.review(*(body.get(k, "") for k in ("id", "status", "reviewer", "note")), doc, base))
        if path == "/api/llm":
            model = os.getenv("POLICY_MODEL")
            if not model or body.get("model") != model:
                raise ValueError("POLICY_MODEL 설정을 확인하세요.")
            return self.send(store.classify(doc, model))
        self.send({"error": "경로를 찾을 수 없습니다."}, code=404)

    def handle_safely(self, action):
        try:
            if not self.local():
                return self.send({"error": "로컬 접근만 허용됩니다."}, code=403)
            action()
        except (ConnectionError, TimeoutError):
            pass
        except UnicodeError:
            self.send({"error": "사용할 수 없는 문자가 있습니다."}, code=400)
        except ValueError as exc:
            self.send({"error": str(exc)}, code=400)
        except sqlite3.Error:
            self.send({"error": "저장소에 접근할 수 없습니다."}, code=500)
        except Exception:  # noqa: BLE001 - 응답 없이 끊지 않는다
            traceback.print_exc()
            self.send({"error": "요청을 처리하지 못했습니다."}, code=500)

    def do_GET(self):
        self.handle_safely(self.get)

    def do_POST(self):
        self.handle_safely(self.post)


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # 기본값 5는 동시 요청이 몰리면 연결을 거부한다
    allow_reuse_address = os.name != "nt"  # Windows에서는 켜면 같은 포트에 서버가 둘 뜬다


def serve(store: Workspace, port: int = 8765) -> None:
    with Server(("127.0.0.1", port), Handler) as server:
        server.store = store
        print(f"Policy Intelligence  http://127.0.0.1:{server.server_port}", flush=True)
        print(f"저장소  {store.path}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
