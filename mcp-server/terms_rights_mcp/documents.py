"""원본 형식별 텍스트 추출 및 조항 위치."""
from __future__ import annotations

import re
from bisect import bisect_right
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from . import analyzer

KINDS = ("약관", "계약서", "사내 규정", "업무 매뉴얼", "운영 정책")
FORMATS = {".txt", ".md", ".markdown", ".html", ".htm", ".docx", ".pdf"}
MAX_TEXT = 300_000


class Rejected(ValueError):
    """사용자가 고칠 수 있는 이유로 거부한 문서."""


def _docx(data: bytes) -> list[str]:
    with ZipFile(BytesIO(data)) as archive:
        if archive.getinfo("word/document.xml").file_size > 12_000_000:
            raise Rejected("DOCX 본문이 너무 큽니다. 문서를 나누어 등록해 주세요.")
        xml = archive.read("word/document.xml")
    if b"<!DOCTYPE" in xml.replace(b"\0", b""):  # UTF-16 본문도 검사
        raise Rejected("지원하지 않는 DOCX입니다. Word에서 다시 저장한 파일을 등록해 주세요.")
    root = ElementTree.fromstring(xml)
    return ["".join(t.text or "" if t.tag.endswith("}t") else " "
                    for t in p.iter() if t.tag.endswith(("}t", "}tab", "}br")))
            for p in root.iterfind(".//{*}p")]


def _pdf(data: bytes) -> list[str]:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data), strict=False)
    if reader.is_encrypted:
        raise Rejected("암호가 걸린 PDF입니다. 암호를 푼 파일을 등록해 주세요.")
    if len(reader.pages) > 250:
        raise Rejected("PDF가 250쪽을 넘습니다. 문서를 나누어 등록해 주세요.")
    return [page.extract_text() or "" for page in reader.pages]


def extract(filename: str, data: bytes, charset: str = "") -> tuple[str, list[dict], list[str]]:
    ext = Path(filename).suffix.lower()
    if ext not in FORMATS:
        raise Rejected("지원하지 않는 형식입니다. PDF, DOCX, TXT, MD, HTML 파일을 선택해 주세요.")
    if not data:
        raise Rejected("내용이 없는 파일입니다. 파일을 확인해 주세요.")
    if len(data) > analyzer.MAX_BYTES:
        raise Rejected("파일이 5 MB를 넘습니다. 문서를 나누어 등록해 주세요.")
    warnings = []
    unit = "행"
    try:
        if ext == ".pdf":
            parts, unit = _pdf(data), "쪽"
            empty = [str(i) for i, p in enumerate(parts, 1) if not p.strip()]
            if empty:
                warnings.append("텍스트 없는 PDF 쪽 " + ", ".join(empty) + " · OCR 미지원")
        elif ext == ".docx":
            parts, unit = _docx(data), "본문 문단"
        else:
            raw = analyzer.decode(data, charset)
            if raw is None:
                raise Rejected("글자를 읽을 수 없습니다. 파일을 UTF-8로 저장한 뒤 다시 등록해 주세요.")
            if ext in {".html", ".htm"}:
                raw, unit = analyzer.html_to_text(raw), "추출문 행"
            parts = raw.splitlines()
    except ImportError as exc:
        raise Rejected("PDF를 읽으려면 pypdf를 설치해 주세요.") from exc
    except Rejected:
        raise
    except Exception as exc:
        raise Rejected("파일을 열 수 없습니다. 손상되었거나 확장자와 실제 형식이 다를 수 있습니다. 원본을 확인해 주세요.") from exc
    parts = [p.replace("\r\n", "\n").replace("\r", "\n") for p in parts]
    text = "\n".join(parts)
    if "\x00" in text:
        raise Rejected("텍스트 문서가 아닙니다. 원본 파일의 형식을 확인해 주세요.")
    if not text.strip():
        raise Rejected("글자를 찾지 못했습니다. 스캔한 문서는 문자 인식(OCR)을 마친 파일로 등록해 주세요.")
    if len(text) > MAX_TEXT:
        raise Rejected("본문이 30만 자를 넘습니다. 문서를 나누어 등록해 주세요.")
    offsets, pos = [], 0
    for part in parts:
        offsets.append(pos)
        pos += len(part) + 1
    clauses = segment(text)
    if len(clauses) > 1500:
        raise Rejected("조항이 1,500개를 넘습니다. 문서를 나누어 등록해 주세요.")
    cursor = 0
    for i, c in enumerate(clauses):
        start = text.index(c["text"], cursor)
        cursor = start + len(c["text"])
        first, last = bisect_right(offsets, start), bisect_right(offsets, cursor - 1)
        location = f"{unit} {first}" + (f"–{last}" if last != first else "")
        c.update(index=i, start=start, end=cursor, location=location)
    return text, clauses, warnings


def segment(text: str) -> list[dict]:
    marks = list(re.finditer(
        r"(?mi)^[ \t]*(?:#{1,6}[ \t]+)?(제[ \t]*\d+[ \t]*조(?:의\d+)?|article[ \t]+\d+\b)"
        r"[ \t]*(\([^\n)]{1,80}\)|【[^\n】]{1,80}】)?", text))
    if not marks:
        marks = list(re.finditer(r"(?m)^[ \t]*#{1,6}[ \t]+([^\n]+)", text))
    if not marks:
        return analyzer.split_clauses(text)
    clauses = []
    intro = text[:marks[0].start()].strip()
    if intro:
        clauses.append(dict(no="머리말", heading="", text=intro))
    for i, m in enumerate(marks):
        stop = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        heading = m.groups()[1] if m.lastindex == 2 else ""
        clauses.append(dict(no=m.group(1).strip(), heading=(heading or "").strip("()【】 "),
                            text=text[m.start():stop].strip()))
    return clauses
