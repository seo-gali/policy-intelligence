"""MCP 서버 (stdio). mcp 2.x(MCPServer)와 1.x(FastMCP) 둘 다 지원합니다."""
from __future__ import annotations

try:  # mcp >= 2.0
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server
    from mcp.server.fastmcp.exceptions import ToolError

from . import analyzer
from .laws import CATEGORIES, CHECKED_ON, laws_markdown

INSTRUCTIONS = (
    "약관 원문을 가져와 조항으로 나누고, 자동결제·제3자 제공·환불 제한 등 범주를 표시한 뒤 "
    "약관규제법·전자상거래법·개인정보 보호법 기준을 나란히 돌려줍니다. 정책 비교는 구조 규칙을 사용하며 "
    "유·무효를 판단하지 않습니다. 결과를 쓸 때는 원문 문구와 조문 번호를 그대로 인용하고, "
    "기준표에 없는 조문 번호를 만들지 말고, 확인 못 한 것은 '모름'이라고 쓰고, 법률 자문이 아니라는 문구를 넣으세요."
)

mcp = _Server("terms-rights", instructions=INSTRUCTIONS)


@mcp.tool()
def fetch_terms(url: str) -> dict:
    """약관 페이지 URL을 읽어 텍스트로 돌려줍니다. 막히거나 본문이 짧으면 이유와 대안을 함께 돌려줍니다."""
    return analyzer.fetch_url(url)


@mcp.tool()
def split_terms(text: str) -> list[dict]:
    """약관 텍스트를 '제N조' 또는 번호 단위 조항 목록으로 나눕니다."""
    return analyzer.split_clauses(text)


@mcp.tool()
def analyze_terms(app_name: str = "", url: str = "", text: str = "", file_path: str = "",
                  include_clauses: bool = False) -> dict:
    """URL·텍스트·파일 중 하나로 약관을 받아 조항별 범주 표시, 관련 법 기준, 한 장 요약 초안(markdown)을 돌려줍니다.

    url 이 막히면 브라우저에서 약관을 복사해 text 로 넣거나, 저장한 .txt/.html 경로를 file_path 로 넣으세요.
    """
    fetched_at, source, warning = "", "", ""
    if text.strip():
        source = url or "(직접 붙여넣은 텍스트)"
    elif file_path:
        r = analyzer.read_file(file_path)
        if not r["ok"]:
            return r
        text, source = r["text"], url or r["path"]
        warning = r.get("warning", "")
    elif url:
        r = analyzer.fetch_url(url)
        if not r["ok"]:
            return r
        text, source, fetched_at = r["text"], r["final_url"], r["fetched_at"]
        warning = r.get("warning", "")
    else:
        return {"ok": False, "error": "url, text, file_path 중 하나에 내용을 넣어 주세요."}
    if not text.strip():
        return {"ok": False, "error": f"원문이 비어 있습니다: {source}", **({"warning": warning} if warning else {})}
    res = analyzer.analyze(text, source=source, app_name=app_name, fetched_at=fetched_at)
    res["ok"] = True
    if warning:
        res["warning"] = warning
    res["summary_markdown"] = analyzer.render_markdown(res)
    res["law_refs"] = {cat: analyzer.law_reference(category=cat) for cat in res["categories_found"]}
    if not include_clauses:
        res.pop("clauses", None)
    return res


@mcp.tool()
def law_reference(category: str = "", ids: list[str] | None = None) -> list[dict]:
    """범주(예: refund_limit) 또는 기준 id(예: T9, E17)로 법 조문 기준을 돌려줍니다. 확인 출처 포함."""
    if not category and not ids:
        raise ToolError("category 또는 ids를 지정해 주세요.")
    try:
        return analyzer.law_reference(ids=ids, category=category or None)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool()
def list_categories() -> dict:
    """표시하는 범주, 관련 기준 id, 검토 질문 목록과 기준표 확인일을 돌려줍니다."""
    return {"checked_on": CHECKED_ON,
            "categories": {k: {"label": v[0], "law_refs": v[1], "question": v[2]} for k, v in CATEGORIES.items()}}


@mcp.resource("terms-rights://laws")
def laws_doc() -> str:
    """법령 기준표 전체(markdown)."""
    return laws_markdown()


@mcp.tool()
def analyze_policy(text: str, title: str = "정책", previous_text: str = "",
                   related_text: str = "", related_title: str = "관련 정책",
                   subordinate: bool = False) -> dict:
    """전달한 원문과 선택적인 이전본·관련 문서를 비교합니다. subordinate는 관련 문서가 하위 규정인 경우입니다. 저장소에는 접근하지 않습니다."""
    from . import analysis, documents, rules

    def make_doc(idx: int, name: str, version: str, raw: str, parent: str = "") -> dict:
        if not raw.strip():
            raise ToolError(f"{version} 원문이 비어 있습니다.")
        try:
            body, clauses, _ = documents.extract("input.md", raw.encode())
        except ValueError as exc:
            raise ToolError(f"{version}: {exc}") from exc
        rules.enrich(clauses)
        return dict(id=idx, title=name, version=version, source="MCP 입력", text=body,
                    clauses=clauses, parent=parent)

    current = make_doc(2, title, "선택본", text)
    docs = [current]
    if related_text:
        if related_title == title:
            raise ToolError("관련 문서의 이름이 정책 이름과 같습니다. related_title을 다르게 지정해 주세요.")
        docs.append(make_doc(3, related_title, "비교본", related_text, title if subordinate else ""))
    warnings = []
    old = make_doc(1, title, "이전본", previous_text) if previous_text else None
    changes, items = analysis.review(docs, current, old, warnings)
    if old:
        docs.append(old)
    return dict(documents=docs, changes=changes, findings=items, laws=analysis.law_table(items),
                methods=rules.LIMITS, warnings=warnings, disclaimer=analyzer.DISCLAIMER)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
