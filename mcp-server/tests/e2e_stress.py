"""부하, 동시성, 예외 입력의 E2E. 실제 서버와 CLI를 실행해 확인한다."""
from __future__ import annotations

import base64
import http.client
import json
import os
import socket
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / ("stress-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", POLICY_MODEL="fake:1")
RESULTS: list[tuple[str, bool, str]] = []


def check(name):
    def wrap(fn):
        def run(*args):
            start = time.monotonic()
            try:
                note = fn(*args) or ""
                RESULTS.append((name, True, f"{note} ({time.monotonic() - start:.1f}초)"))
            except Exception:  # noqa: BLE001 - 모든 항목을 끝까지 확인한다
                RESULTS.append((name, False, traceback.format_exc().strip().splitlines()[-1][:220]))
            print(("PASS " if RESULTS[-1][1] else "FAIL ") + name + " · " + RESULTS[-1][2], flush=True)
        return run
    return wrap


def start(db: Path, port: int = 0, log=None, llm_port: int = 0):
    cmd = [sys.executable, "-m", "terms_rights_mcp.policy_cli", "--db", str(db), "serve", "--port", str(port)]
    if llm_port:  # 실제 Ollama 대신 가짜 서버로 연결한다
        code = ("import http.client, sys; from terms_rights_mcp import local_llm, policy_cli; "
                "real = http.client.HTTPConnection; "
                f"local_llm.http.client.HTTPConnection = lambda h, p, **k: real(h, {llm_port} if p == 11434 else p, **k); "
                "sys.exit(policy_cli.main(sys.argv[1:]))")
        cmd = [sys.executable, "-c", code, *cmd[3:]]
    return subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=log or subprocess.DEVNULL,
                            text=True, encoding="utf-8", env=ENV)


def stop(proc) -> None:
    proc.terminate()
    proc.wait(timeout=10)


def call(port: int, method: str, path: str, body=None, headers=None, timeout: float = 30):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        raw = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
        conn.request(method, path, raw, headers or ({"Content-Type": "application/json"} if body is not None else {}))
        res = conn.getresponse()
        return res.status, res.read()
    finally:
        conn.close()


def doc(title: str, data: bytes, version: str = "v1", filename: str = "a.txt", **extra) -> dict:
    return dict(filename=filename, title=title, kind="사내 규정", version=version, effective="2026-01-01",
                data=base64.b64encode(data).decode(), **extra)


def register(port: int, *args, timeout: float = 30, **kwargs):
    return call(port, "POST", "/api/register", doc(*args, **kwargs), timeout=timeout)


def error_of(reply, status: int = 400) -> str:
    assert reply[0] == status, (reply[0], reply[1][:200])
    message = json.loads(reply[1])["error"]
    # 사용자에게 보이는 오류는 한글 문장이어야 한다
    assert any("가" <= c <= "힣" for c in message), message
    return message


@check("동시 등록 40건")
def concurrent_register(port):
    with ThreadPoolExecutor(20) as pool:
        replies = list(pool.map(lambda i: register(
            port, f"동시 문서 {i}", f"제1조 담당자는 기록 {i}을 {i + 1}일간 보관해야 한다.".encode()), range(40)))
    bad = [r for r in replies if r[0] != 200]
    assert not bad, (len(bad), bad[0])
    return "40건 모두 200"


@check("같은 문서·버전 동시 등록 20건")
def duplicate_register(port):
    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(lambda _: register(port, "중복 문서", b"same text")[0], range(20)))
    assert sorted(codes) == [200] + [400] * 19, codes
    return "1건 성공, 19건 400"


@check("조회 300건(동시 30) 중 등록 20건")
def read_write_load(port):
    with ThreadPoolExecutor(30) as pool:
        reads = [pool.submit(call, port, "GET", "/api/view", timeout=90) for _ in range(300)]
        writes = [pool.submit(register, port, f"부하 문서 {i}", b"Staff must retain logs for 30 days.", timeout=90)
                  for i in range(20)]
        codes = [f.result()[0] for f in reads + writes]
    assert set(codes) == {200}, {c: codes.count(c) for c in set(codes)}
    return "320건 모두 200"


@check("동시 검토 저장 40건")
def concurrent_review(port):
    register(port, "검토 대상", "제1조 담당자는 사고를 신속히 보고해야 한다.".encode())
    finding = json.loads(call(port, "GET", "/api/view")[1])["findings"][0]["id"]
    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(lambda i: call(port, "POST", "/api/review", dict(
            id=finding, status="검토 중", reviewer=f"담당 {i}", note="확인"), timeout=90)[0], range(40)))
    assert set(codes) == {200}, codes
    history = json.loads(call(port, "GET", "/api/view")[1])["history"]
    assert len(history) == 40, len(history)
    return "이력 40건"


@check("비정상 요청")
def bad_requests(port):
    cases = [("GET", "/api/view?doc=abc", None), ("GET", "/api/view?doc=" + "9" * 30, None),
             ("GET", "/api/original?doc=999999", None), ("GET", "/api/document?doc=-1", None),
             ("POST", "/api/register", b"{"), ("POST", "/api/register", []),
             ("POST", "/api/register", {}), ("POST", "/api/register", dict(doc("x", b"a"), data="@@@")),
             ("POST", "/api/register", b"[" * 100_000 + b"]" * 100_000),
             ("POST", "/api/register", dict(doc("x", b"a"), filename="a.exe")),
             ("POST", "/api/register", dict(doc("x", b"a"), effective="2026-13-40")),
             ("POST", "/api/register", doc("\ud800", b"a")),
             ("POST", "/api/review", {"id": "none"})]
    failed = []
    for method, path, body in cases:
        try:
            error_of(call(port, method, path, body, timeout=10))
        except Exception as exc:  # noqa: BLE001
            failed.append((path[:30], str(body)[:30], type(exc).__name__, str(exc)[:80]))
    assert not failed, (len(failed), failed)
    error_of(call(port, "GET", "/api/view", headers={"Host": "evil.example"}), 403)
    error_of(call(port, "GET", "/api/view", headers={"Origin": "http://evil.example"}), 403)
    return f"{len(cases) + 2}건에 한글 오류 응답"


@check("7 MB 초과 요청")
def oversized(port):
    error_of(call(port, "POST", "/api/register", b"x" * 7_500_000, {"Content-Type": "application/json"}))
    return "400 응답"


@check("본문을 보내지 않는 연결 30개")
def stalled(port):
    head = (f"POST /api/register HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
            "Content-Type: application/json\r\nContent-Length: 100\r\n\r\n").encode()
    socks = [socket.create_connection(("127.0.0.1", port)) for _ in range(30)]
    try:
        for s in socks:
            s.sendall(head)
            s.settimeout(45)
        assert call(port, "GET", "/api/view")[0] == 200
        began = time.monotonic()
        for s in socks:
            while s.recv(4096):
                pass
        return f"서버가 {time.monotonic() - began:.0f}초 안에 모두 닫음"
    finally:
        for s in socks:
            s.close()


def worker_stats(pid: int) -> tuple[int, int]:
    """venv 실행기가 띄운 실제 서버 프로세스의 메모리(MB)와 핸들 수."""
    script = (f"$p=@(Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}' | ? Name -like 'python*');"
              f"$id=if($p.Count){{$p[0].ProcessId}}else{{{pid}}};$s=Get-Process -Id $id;"
              "\"$([int]($s.WorkingSet64/1MB)) $($s.HandleCount)\"")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, check=True)
    return tuple(map(int, out.stdout.split()))


@check("조회 1,000건 뒤 메모리·핸들 증가")
def leaks(port, pid):
    def burst(n):
        with ThreadPoolExecutor(10) as pool:
            paths = ["/api/view", "/api/document?doc=1", "/api/original?doc=1", "/nothing", "/api/view?doc=x"]
            list(pool.map(lambda i: call(port, "GET", paths[i % 5], timeout=90), range(n)))
    burst(200)
    before = worker_stats(pid)
    burst(1000)
    after = worker_stats(pid)
    assert after[0] - before[0] < 60 and after[1] - before[1] < 60, (before, after)
    return f"메모리 {before[0]}→{after[0]} MB, 핸들 {before[1]}→{after[1]}개"


@check("같은 포트로 서버 두 번 실행")
def same_port(port, db):
    second = start(db, port)
    try:
        assert second.wait(timeout=8) != 0
        return "두 번째 실행 거부"
    except subprocess.TimeoutExpired:
        raise AssertionError(f"포트 {port}에 서버가 두 개 실행됨") from None
    finally:
        second.kill()
        second.wait()


@check("UTF-16 DOCTYPE이 든 DOCX")
def docx_doctype(port):
    xml = ('<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE d [<!ENTITY a "x">]>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body><w:p><w:r><w:t>&a;</w:t></w:r></w:p></w:body></w:document>').encode("utf-16")
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", xml)
    error_of(register(port, "docx", buffer.getvalue(), filename="a.docx"))
    return "거부"


@check("잘못된 로컬 모델 응답")
def fake_ollama(tmp):
    class Fake(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"[1]")

        def log_message(self, *args):
            pass

    fake = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    Thread(target=fake.serve_forever, daemon=True).start()
    server = start(tmp / "llm.sqlite3", llm_port=fake.server_port)
    try:
        port = int(server.stdout.readline().strip().rsplit(":", 1)[1])
        register(port, "모델", b"text")
        error_of(call(port, "POST", "/api/llm?doc=1", {"model": "fake:1"}, timeout=10))
        return "400 응답"
    finally:
        stop(server)
        fake.shutdown()
        fake.server_close()


@check("CLI 예외 입력")
def cli_errors(tmp):
    broken = tmp / "broken.sqlite3"
    broken.write_bytes(b"not a database" * 100)
    cases = [["terms_rights_mcp.policy_cli", "--db", str(broken), "view"],
             ["terms_rights_mcp.policy_cli", "--db", str(tmp / "cli.sqlite3"), "view", "--doc", "1" * 30],
             ["terms_rights_mcp.cli", "--file", str(tmp)],
             ["terms_rights_mcp.cli", "--url", "http://["],
             ["terms_rights_mcp.cli", "--file", "tests/sample_ko.txt", "--out", str(tmp)]]
    failed = []
    for args in cases:
        r = subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, env=ENV,
                           encoding="utf-8", timeout=60)
        # view는 문서가 없으면 빈 결과를 돌려준다
        if "Traceback" in r.stderr or (r.returncode == 0 and "--doc" not in args):
            failed.append((args[-2:], r.returncode, r.stderr.strip().splitlines()[-1:]))
    assert not failed, (len(failed), failed)
    return f"{len(cases)}건 모두 안내 문구로 종료"


@check("5 MB를 넘는 UTF-8 파일")
def large_file(tmp):
    path = tmp / "large.txt"
    path.write_bytes(("가" * 1_700_000).encode())
    code = ("import sys; from terms_rights_mcp import analyzer; r=analyzer.read_file(sys.argv[1]);"
            "print(r['text'][:3], r['text'][-3:])")
    r = subprocess.run([sys.executable, "-c", code, str(path)], cwd=ROOT, capture_output=True, env=ENV,
                       encoding="utf-8", timeout=30, check=True)
    assert r.stdout.split() == ["가가가", "가가가"], r.stdout
    return "글자 깨짐 없음"


@check("빈 줄 6만 개 문서")
def blank_lines(port):
    reply = register(port, "빈 줄", b"x" + b"\n" * 60_000 + b"y", timeout=10)
    assert reply[0] == 200, reply
    return "200 응답"


@check("공백 없는 8만 자 문장")
def long_token(port):
    reply = register(port, "긴 단어", ("가" * 80_000 + " 보관해야 한다.").encode(), timeout=10)
    assert reply[0] == 200, reply
    return "200 응답"


@check("긴 영문 덩어리의 화면 표시")
def long_render(port, browser):
    reply = register(port, "긴 영문", b"Staff must retain " + b"a" * 200_000, timeout=20)
    assert reply[0] == 200, reply
    page = browser.new_page()
    try:
        page.goto(f"http://127.0.0.1:{port}/#docs")
        page.locator("[data-open]").filter(has_text="긴 영문").click(timeout=15_000)
        expect(page.locator("main h1")).to_have_text("정책 분석", timeout=15_000)
        return "화면 표시"
    finally:
        page.close()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True)
    print(OUT, flush=True)
    db = OUT / "stress.sqlite3"
    with (OUT / "server.log").open("w", encoding="utf-8") as log:
        server = start(db, log=log)
        try:
            port = int(server.stdout.readline().strip().rsplit(":", 1)[1])
            concurrent_register(port)
            duplicate_register(port)
            concurrent_review(port)
            read_write_load(port)
            bad_requests(port)
            oversized(port)
            leaks(port, server.pid)
            stalled(port)
            same_port(port, db)
            docx_doctype(port)
            fake_ollama(OUT)
            cli_errors(OUT)
            large_file(OUT)
        finally:
            stop(server)
        # 정규식 폭주는 서버를 붙잡으므로 항목마다 새 서버로 확인한다
        for number, probe in enumerate((blank_lines, long_token, long_render)):
            server = start(OUT / f"probe-{number}.sqlite3", log=log)
            try:
                port = int(server.stdout.readline().strip().rsplit(":", 1)[1])
                if probe is long_render:
                    with sync_playwright() as p:
                        browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL", "chrome"))
                        probe(port, browser)
                        browser.close()
                else:
                    probe(port)
            finally:
                stop(server)
    failed = [r for r in RESULTS if not r[1]]
    (OUT / "results.txt").write_text("".join(f"{'PASS' if ok else 'FAIL'} {n} · {d}\n" for n, ok, d in RESULTS),
                                     encoding="utf-8")
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
