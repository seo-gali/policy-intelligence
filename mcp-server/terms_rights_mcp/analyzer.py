"""약관 수집·조항 분리·범주 표시 (표준 라이브러리만 사용).

이 모듈은 '판단'을 하지 않습니다. 조항을 찾아 범주를 붙이고 관련 법 기준을 옆에 놓을 뿐입니다.
무효인지 아닌지는 사람(또는 Claude)이 원문과 법 조문을 함께 읽고 판단해야 합니다.
"""
from __future__ import annotations

import codecs
import datetime as _dt
import html
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from .laws import CATEGORIES, CHECKED_ON, LAWS, ref_by_id

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 terms-rights-mcp/0.1"
)
MAX_BYTES = 5_000_000
THIN_TEXT_CHARS = 1500  # 이보다 짧으면 자바스크립트로 그리는 페이지일 가능성이 큼

# ---------------------------------------------------------------- HTML → 텍스트


class _TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
             "section", "article", "table", "ul", "ol", "dt", "dd", "td", "th"}
    SKIP = {"script", "style", "noscript", "svg", "head", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(raw_html: str) -> str:
    p = _TextExtractor()
    p.feed(raw_html)
    text = html.unescape("".join(p.parts))
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def fetch_url(url: str, timeout: int = 30, *, include_original: bool = False) -> dict:
    """URL 을 받아 텍스트로 바꿉니다. 실패하면 이유를 그대로 돌려줍니다(추측하지 않음)."""
    if not url.lower().startswith(("http://", "https://")):
        return {"ok": False, "url": url, "error": "http(s) 주소만 받습니다."}
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
        "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.5",
    }
    fetched_at = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            final_url = resp.geturl()
            ctype = resp.headers.get("Content-Type", "")
            body = resp.read(MAX_BYTES + 1)
            if include_original and len(body) > MAX_BYTES:
                return {"ok": False, "url": url, "error": "원본이 5 MB를 넘습니다. 문서를 나누어 파일로 등록해 주세요."}
            body = body[:MAX_BYTES]
            charset = resp.headers.get_content_charset() or "utf-8"
    except Exception as e:  # noqa: BLE001 - 원래 오류도 함께 보여 준다
        if isinstance(e, urllib.error.HTTPError):
            error = f"페이지를 열 수 없습니다 (HTTP {e.code})."
        else:
            error = f"주소에 연결할 수 없습니다. 주소와 인터넷 연결을 확인해 주세요. ({type(e).__name__}: {e})"
        return {"ok": False, "url": url, "fetched_at": fetched_at, "error": error,
                "hint": "사이트가 자동 접속을 막았을 수 있습니다. 브라우저에서 약관을 열어 전체 복사 후 "
                        "analyze_terms(text=...) 로 넣거나, 파일로 저장해 file_path 로 넘기세요."}
    try:
        raw = body.decode(charset, errors="replace")
    except LookupError:
        raw = body.decode("utf-8", errors="replace")
    text = html_to_text(raw) if "html" in ctype or "<html" in raw[:2000].lower() else raw
    res = {"ok": True, "url": url, "final_url": final_url, "status": status,
           "fetched_at": fetched_at, "chars": len(text), "text": text}
    if include_original:
        res.update(original=body, content_type=ctype, charset=charset)
    if len(text) < THIN_TEXT_CHARS:
        res["warning"] = ("본문이 매우 짧습니다. 자바스크립트로 약관을 그리는 페이지일 수 있습니다. "
                          "브라우저에서 전체 복사해 text 로 넣어 주세요.")
    return res


def decode(data: bytes, charset: str = "", partial: bool = False) -> str | None:
    """BOM이 있는 UTF-16, 지정 인코딩, UTF-8, CP949 순으로 읽습니다. partial이면 잘린 마지막 글자를 버립니다."""
    codecs_to_try = [charset or "utf-8-sig", "utf-8-sig", "cp949", "euc-kr"]
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        codecs_to_try.insert(0, "utf-16")
    for codec in codecs_to_try:
        try:
            return codecs.getincrementaldecoder(codec)().decode(data, not partial).lstrip("\ufeff")
        except (UnicodeError, LookupError):
            continue
    return None


def read_file(path: str) -> dict:
    p = Path(path).expanduser()
    try:
        with p.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
    except (OSError, ValueError):
        return {"ok": False, "error": f"파일을 읽을 수 없습니다: {p}"}
    cut = len(raw) > MAX_BYTES
    raw = raw[:MAX_BYTES]
    s = decode(raw, partial=cut)
    if s is None:
        s = raw.decode("utf-8", errors="replace")
    text = html_to_text(s) if p.suffix.lower() in {".html", ".htm"} else s
    res = {"ok": True, "path": str(p), "chars": len(text), "text": text}
    if cut:
        res["warning"] = "파일이 5 MB를 넘어 앞의 5 MB만 읽었습니다."
    return res


# ---------------------------------------------------------------- 조항 분리

# 줄 앞 공백에 \s를 쓰면 빈 줄이 많은 문서에서 시간이 제곱으로 늘어난다
_KO_ARTICLE = re.compile(r"(?m)^[^\S\n]*(제\s*\d+\s*조(?:\s*의\s*\d+)?)\s*(\([^)\n]{1,60}\)|【[^】\n]{1,60}】)?")
_NUM_SECTION = re.compile(r"(?m)^[^\S\n]*(\d{1,2}(?:\.\d{1,2}){0,2})\.?\s+(?=\S)")


def clause_title(no: str, heading: str) -> str:
    """번호 조항의 제목은 번호로 시작하므로 번호를 한 번만 씁니다."""
    return heading if heading.startswith(no) else f"{no} {heading}".strip()


def split_clauses(text: str) -> list[dict]:
    """'제N조' 단위로 나누고, 없으면 '1.', '2.1.' 같은 번호, 그것도 없으면 문단으로 나눕니다."""
    text = text.replace("\r\n", "\n")
    marks = list(_KO_ARTICLE.finditer(text))
    kind = "article"
    if not marks:
        marks = list(_NUM_SECTION.finditer(text))
        kind = "numbered"
    clauses: list[dict] = []
    if marks:
        if marks[0].start() > 0 and text[: marks[0].start()].strip():
            clauses.append({"no": "머리말", "heading": "", "text": text[: marks[0].start()].strip()})
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            body = text[m.start():end].strip()
            no = re.sub(r"\s+", "", m.group(1))
            heading = (m.group(2) or "").strip("()【】 ") if kind == "article" else body.split("\n", 1)[0][:80]
            clauses.append({"no": no, "heading": heading, "text": body})
    else:
        for i, para in enumerate(p for p in re.split(r"\n\s*\n", text) if p.strip()):
            clauses.append({"no": f"문단{i + 1}", "heading": para.strip().split("\n", 1)[0][:80],
                            "text": para.strip()})
    for i, c in enumerate(clauses):
        c["index"] = i
    return clauses


# ---------------------------------------------------------------- 범주 표시

PATTERNS: dict[str, list[str]] = {
    "auto_renewal": [r"자동\s*갱신", r"자동으로\s*(갱신|연장|결제)", r"정기\s*결제", r"자동\s*결제",
                     r"자동\s*연장", r"automatically\s+renew", r"auto-?renew", r"recurring"],
    "price_change": [r"(요금|가격|이용료|구독료|회비)[^.\n]{0,30}(변경|인상|조정)", r"price\s+change",
                     r"change[^.\n]{0,30}price", r"changes?\s+to\s+(our\s+)?(the\s+)?(price|subscription plan)"],
    "free_trial": [r"무료\s*체험", r"무료\s*이용\s*기간", r"유료\s*(로\s*)?전환", r"free\s+trial", r"introductory\s+offer"],
    "refund_limit": [r"환불[^.\n]{0,20}(불가|되지\s*않|하지\s*않|없)", r"환급[^.\n]{0,20}(불가|되지\s*않|하지\s*않)",
                     r"non-?refundable", r"no\s+refunds?", r"일할\s*계산", r"부분\s*환불"],
    "cancellation": [r"해지", r"탈퇴", r"청약\s*철회", r"\bcancel", r"terminat"],
    "third_party_sharing": [r"제\s*3\s*자", r"제공받는\s*자", r"third[- ]part", r"share[^.\n]{0,40}(partner|affiliate)"],
    "overseas_transfer": [r"국외\s*(로\s*)?이전", r"해외\s*이전", r"international\s+transfer", r"transfer[^.\n]{0,40}outside"],
    "liability_exclusion": [r"책임[^.\n]{0,10}(지지\s*않|없|면제)", r"면책", r"as\s+is", r"not\s+be\s+liable",
                            r"in\s+no\s+event", r"disclaim"],
    "unilateral_change": [r"사전\s*(통지|고지)\s*없이", r"일방적", r"(변경|중단|중지)할\s*수\s*있", r"sole\s+(and\s+absolute\s+)?discretion",
                          r"may[^.\n]{0,20}(change|modify|suspend|discontinue)"],
    "deemed_consent": [r"동의(한|하신|하는)\s*것으로\s*(보|봅|본|간주)", r"계속\s*(이용|사용)하(는|면)", r"이의[^.\n]{0,20}(없|제기하지\s*않)", r"거부\s*의사를\s*표시하지\s*않",
                       r"deemed", r"continued\s+use", r"have\s+accepted\s+these"],
    "dispute": [r"관할\s*법원", r"재판\s*관할", r"중재", r"준거법", r"arbitrat", r"governing\s+law", r"jurisdiction",
                r"class\s+action", r"jury"],
    "account_suspension": [r"이용[^.\n]{0,6}(제한|정지)", r"자격[^.\n]{0,6}(상실|박탈)", r"(계정|아이디)[^.\n]{0,10}(정지|삭제|해지)",
                           r"(suspend|terminate|restrict)[^.\n]{0,30}(account|use|access)", r"put\s+your\s+account\s+on\s+hold"],
}
_COMPILED = {k: [re.compile(p, re.IGNORECASE) for p in v] for k, v in PATTERNS.items()}


def _snippet(text: str, m: re.Match, width: int = 110) -> str:
    s = max(0, m.start() - width)
    e = min(len(text), m.end() + width)
    out = text[s:e].replace("\n", " ").strip()
    return ("…" if s > 0 else "") + out + ("…" if e < len(text) else "")


def flag_clauses(clauses: list[dict], categories: list[str] | None = None) -> list[dict]:
    """조항마다 맞는 범주를 붙입니다. 키워드 일치일 뿐이므로 오탐·누락이 있습니다."""
    cats = categories or list(_COMPILED)
    hits = []
    for c in clauses:
        for cat in cats:
            for rx in _COMPILED.get(cat, []):
                m = rx.search(c["text"])
                if m:
                    hits.append({
                        "clause_index": c["index"], "clause_no": c["no"], "clause_heading": c["heading"],
                        "category": cat, "category_label": CATEGORIES[cat][0],
                        "matched": m.group(0), "snippet": _snippet(c["text"], m),
                        "law_refs": CATEGORIES[cat][1], "review_question": CATEGORIES[cat][2],
                    })
                    break
    return hits


def law_reference(ids: list[str] | None = None, category: str | None = None) -> list[dict]:
    if category:
        if category not in CATEGORIES:
            raise ValueError(f"없는 범주입니다: {category}. 사용할 수 있는 범주: {', '.join(CATEGORIES)}")
        ids = CATEGORIES[category][1]
    ids = ids or []
    out = []
    for rid in ids:
        r = dict(ref_by_id(rid))
        r["law_full_name"] = LAWS[r["law"]]["full_name"]
        r["law_go_kr"] = LAWS[r["law"]]["law_go_kr"]
        r.update(checked_on=CHECKED_ON, jurisdiction="대한민국", version=LAWS[r["law"]]["version"])
        out.append(r)
    return out


# ---------------------------------------------------------------- 보고서

DISCLAIMER = ("※ 이 문서는 법률 자문이 아닙니다. 키워드로 조항을 찾아 관련 법 기준을 나란히 놓은 참고 자료이며, "
              "조항의 유·무효는 법원·공정거래위원회 등이 개별 사정을 보고 판단합니다. 중요한 결정 전에는 "
              "1372 소비자상담센터나 변호사 등 전문가와 상담하세요.")


def analyze(text: str, source: str, app_name: str = "", fetched_at: str = "") -> dict:
    clauses = split_clauses(text)
    hits = flag_clauses(clauses)
    by_cat: dict[str, list[dict]] = {}
    for h in hits:
        by_cat.setdefault(h["category"], []).append(h)
    return {
        "app_name": app_name, "source": source, "fetched_at": fetched_at,
        "clause_count": len(clauses), "hit_count": len(hits),
        "categories_found": {k: len(v) for k, v in by_cat.items()},
        "categories_missing": [k for k in CATEGORIES if k not in by_cat],
        "hits": hits, "clauses": clauses,
    }


def render_markdown(result: dict, max_per_cat: int = 4) -> str:
    """한 장 요약 '초안'. 결론 칸은 비워 두고, 사람이 원문을 읽고 채우게 합니다."""
    app = result.get("app_name") or "(앱 이름)"
    lines = [f"# {app} 약관 한 장 요약 (초안)", "",
             f"- 원문: {result['source']}",
             f"- 읽은 시각: {result.get('fetched_at') or '(직접 입력)'}",
             f"- 조항 수: {result['clause_count']} / 표시된 조항: {result['hit_count']}", "",
             DISCLAIMER, "",
             "## 1. 내가 동의한 의외의 조항 (검토 후보)", ""]
    by_cat: dict[str, list[dict]] = {}
    for h in result["hits"]:
        by_cat.setdefault(h["category"], []).append(h)
    order = ["auto_renewal", "price_change", "free_trial", "refund_limit", "third_party_sharing",
             "overseas_transfer", "deemed_consent", "unilateral_change", "liability_exclusion",
             "dispute", "account_suspension", "cancellation"]
    for cat in order:
        if cat not in by_cat:
            continue
        label, refs, q = CATEGORIES[cat]
        lines.append(f"### {label}")
        for h in by_cat[cat][:max_per_cat]:
            head = clause_title(h["clause_no"], h["clause_heading"])
            lines.append(f"- **{head}**: {h['snippet']}")
        if len(by_cat[cat]) > max_per_cat:
            lines.append(f"- 외 {len(by_cat[cat]) - max_per_cat}건")
        lines.append(f"- 비교 기준: {', '.join(refs)} · 검토 질문: {q}")
        lines.append("- 판단: (원문과 법 조문을 읽고 작성)")
        lines.append("")
    missing = [CATEGORIES[c][0] for c in result["categories_missing"]]
    if missing:
        lines += [f"찾지 못한 범주: {', '.join(missing)} (없다는 뜻이 아니라 키워드로 못 찾았다는 뜻)", ""]
    lines += ["## 2. 내가 쓸 수 있는 환불·해지 권리", "",
              "- 전자상거래법 제17조: 원칙 7일 청약철회. 디지털콘텐츠는 제공 개시 후 제한될 수 있으나, "
              "사업자가 표시 등 조치를 안 했으면 가능. 표시·광고와 다르면 3개월/30일.",
              "- 전자상거래법 제18조: 철회 시 3영업일 이내 환급, 지연 시 지연이자.",
              "- 전자상거래법 제13조 제6항: 정기결제 증액·무료→유료 전환 전 동의와 해지 방법 고지.",
              "- 개인정보 보호법 제37조: 처리정지 요구·동의 철회.",
              "- 약관규제법 제9조: 법정 해지권을 막거나 환급 의무를 부당하게 줄이는 조항은 무효.",
              "- 이 앱에서 실제로 하는 방법: (약관·고객센터 안내를 읽고 작성)", "",
              "## 3. 출처", "",
              f"- 약관 원문: {result['source']}",
              f"- 법 기준: 대한민국 · 기준표 확인일 {CHECKED_ON} · 현행성 및 적용 여부 별도 확인",
              f"- 법령 원문: {LAWS['약관규제법']['law_go_kr']} 외 (references/laws.md 참조)", ""]
    ids = list(dict.fromkeys(rid for h in result["hits"] for rid in h["law_refs"]))
    for ref in law_reference(ids):
        lines.append(f"- {ref['id']} · {ref['law']} {ref['article']} · {ref['checked_source']}")
    return "\n".join(lines)
