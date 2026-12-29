"""로컬 문서 원본, 등록 버전, 담당자 판단의 추가 전용 저장소."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path

from . import analysis, documents, local_llm, rules

STATUSES = ("검토 중", "확정", "기각")
META = "id,title,kind,version,effective,source,parent,filename,digest,created,count,warnings"
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL, version TEXT NOT NULL,
    effective TEXT NOT NULL, source TEXT NOT NULL, parent TEXT NOT NULL,
    filename TEXT NOT NULL, digest TEXT NOT NULL, created TEXT NOT NULL, count INTEGER NOT NULL,
    warnings TEXT NOT NULL, original BLOB NOT NULL, text TEXT NOT NULL, clauses TEXT NOT NULL,
    UNIQUE(title,version)
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY, finding_id TEXT NOT NULL, status TEXT NOT NULL, reviewer TEXT NOT NULL,
    note TEXT NOT NULL, created TEXT NOT NULL, snapshot TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inferences (
    id INTEGER PRIMARY KEY, doc INTEGER NOT NULL REFERENCES documents(id),
    created TEXT NOT NULL, model TEXT NOT NULL, entries TEXT NOT NULL
);
"""


def default_db() -> Path:
    home = Path(__file__).resolve().parents[1]
    if not (home / "pyproject.toml").is_file():  # 패키지로 설치한 경우
        home = Path.home()
    return home / ".policy-intelligence" / "workspace.sqlite3"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def field(value: str, name: str, maximum: int = 120, optional: bool = False) -> str:
    if not isinstance(value, str) or len(value) > maximum or (not optional and not value.strip()):
        raise ValueError(f"{name} 입력을 확인하세요. 최대 {maximum}자입니다.")
    return value.strip()


class Workspace:
    def __init__(self, db: str = "") -> None:
        self.path = Path(db or os.getenv("POLICY_DB") or default_db()).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def register(self, data: bytes, filename: str, title: str, kind: str, version: str,
                 effective: str, source: str = "", parent: str = "", charset: str = "",
                 warning: str = "") -> int:
        name = field(Path(filename).name, "파일명", 250)
        title = field(title, "문서명")
        version = field(version, "버전", 64)
        parent = field(parent, "상위 규정", optional=True)
        source = field(source or name, "출처", 1500)
        if kind not in documents.KINDS:
            raise ValueError("문서 종류를 선택하세요.")
        try:
            effective = date.fromisoformat(effective).isoformat()
        except (ValueError, TypeError) as exc:
            raise ValueError("시행일은 YYYY-MM-DD로 입력하세요.") from exc
        text, clauses, warnings = documents.extract(name, data, charset)
        if warning:
            warnings.append(warning)
        rules.enrich(clauses)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            latest = {r["title"]: dict(r) for r in db.execute("SELECT title,kind,parent FROM documents ORDER BY effective,id")}
            if title in latest and latest[title]["kind"] != kind:
                raise ValueError("기존 문서와 문서 종류가 다릅니다.")
            if parent and (parent not in latest or parent == title or
                           title in analysis.ancestors(latest[parent], latest)):
                raise ValueError("상위 규정을 확인하세요. 순환 참조는 허용하지 않습니다.")
            try:
                cursor = db.execute("""
                    INSERT INTO documents(title,kind,version,effective,source,parent,filename,
                                          digest,created,count,warnings,original,text,clauses)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (title, kind, version, effective, source, parent, name, sha256(data).hexdigest(),
                     now(), len(clauses), dump(warnings), data, text, dump(clauses)))
            except sqlite3.IntegrityError as exc:
                raise ValueError("이미 등록한 문서명과 버전입니다. 새 버전을 지정하세요.") from exc
            return cursor.lastrowid

    def original(self, doc_id: int) -> tuple[str, bytes]:
        with self.connection() as db:
            r = self._row(db, "filename,original", doc_id)
            return r["filename"], r["original"]

    def document(self, doc_id: int) -> dict:
        with self.connection() as db:
            return self._document(db, doc_id)

    @staticmethod
    def _row(db, columns: str, doc_id: int) -> sqlite3.Row:
        row = None
        if 0 <= doc_id < 2**63:  # SQLite 정수 범위 밖은 조회하지 않는다
            row = db.execute(f"SELECT {columns} FROM documents WHERE id=?", (doc_id,)).fetchone()
        if not row:
            raise ValueError("문서를 찾을 수 없습니다.")
        return row

    def _document(self, db, doc_id: int) -> dict:
        doc = dict(self._row(db, f"{META},text,clauses", doc_id))
        for k in ("warnings", "clauses"):
            doc[k] = json.loads(doc[k])
        doc["suggestions"] = []
        doc["runs"] = []
        for r in db.execute("SELECT * FROM inferences WHERE doc=? ORDER BY id", (doc_id,)):
            entries = json.loads(r["entries"])
            doc["runs"].append(dict(created=r["created"], model=r["model"], count=len(entries)))
            doc["suggestions"].extend(entries)
        return doc

    def classify(self, doc_id: int, model: str) -> dict:
        doc = self.document(doc_id)
        entries = local_llm.classify(doc, model)
        with self.connection() as db:
            db.execute("INSERT INTO inferences(doc,created,model,entries) VALUES(?,?,?,?)",
                       (doc_id, now(), model, dump(entries)))
        return {"accepted": len(entries), "model": model, "doc": doc_id}

    def view(self, selected: int = 0, base: int = 0) -> dict:
        # 읽기만 끝내고 잠금을 푼 뒤 분석한다. 분석 중에도 등록과 검토 저장이 가능하다.
        with self.connection() as db:
            db.execute("BEGIN")
            versions = [dict(r) for r in db.execute(f"SELECT {META} FROM documents ORDER BY effective DESC,id DESC")]
            active = {}
            for item in versions:
                item["warnings"] = json.loads(item["warnings"])
                active.setdefault(item["title"], item["id"])
            chosen = old = None
            if versions:
                chosen = self._document(db, selected or max(v["id"] for v in versions))
                active[chosen["title"]] = chosen["id"]
                history = [v["id"] for v in versions if v["title"] == chosen["title"]]  # 시행일 내림차순
                previous = history[history.index(chosen["id"]) + 1:]
                base = base or (previous[0] if previous else 0)
                if base:
                    old = self._document(db, base)
            docs = [chosen if chosen["id"] == i else self._document(db, i) for i in sorted(active.values())]
            reviews = [dict(r) for r in db.execute("SELECT * FROM reviews ORDER BY id")]
        warnings = [f"{d['title']} · {w}" for d in docs for w in d["warnings"]]
        changes, items = analysis.review(docs, chosen, old, warnings)
        findings = {i["id"]: i for i in items}
        history = []
        for entry in reviews:
            snapshot = json.loads(entry.pop("snapshot"))
            item = findings.get(entry["finding_id"])
            if item:
                item["status"] = entry["status"]
                item["history"].append(entry)
            history.append(dict(**entry, snapshot=snapshot))
        return dict(versions=versions, active=active, document=chosen, base=base,
                    changes=changes, findings=list(findings.values()), history=history,
                    laws=analysis.law_table(items), warnings=warnings, methods=rules.LIMITS,
                    kinds=documents.KINDS, model=os.getenv("POLICY_MODEL", ""))

    def review(self, finding_id: str, status: str, reviewer: str, note: str,
               selected: int = 0, base: int = 0) -> dict:
        if status not in STATUSES:
            raise ValueError("검토 상태를 확인하세요.")
        reviewer = field(reviewer, "담당자", 80)
        note = field(note, "검토 의견", 2000)
        item = next((i for i in self.view(selected, base)["findings"] if i["id"] == finding_id), None)
        if item is None:
            raise ValueError("현재 비교에서 항목을 찾을 수 없습니다.")
        snapshot = {k: v for k, v in item.items() if k not in ("history", "status")}
        with self.connection() as db:
            db.execute("""INSERT INTO reviews(finding_id,status,reviewer,note,created,snapshot)
                          VALUES(?,?,?,?,?,?)""", (finding_id, status, reviewer, note, now(), dump(snapshot)))
        return dict(id=finding_id, status=status)
