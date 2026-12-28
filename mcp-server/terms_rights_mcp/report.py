"""검토 스냅샷 내보내기."""
from __future__ import annotations

import html
import re


def safe(s: str) -> str:
    return re.sub(r"([\\\[\]()*_!#|~>+\x60])", r"\\\1", html.escape(s, quote=False)).replace("\n", " ")


def quotes(refs: list) -> list[str]:
    lines = []
    for r in refs:
        label = f"{r['title']} · {r['version']} · {r['no']} · {r['location']} · 추출문 {r['start']}–{r['end']}"
        lines += [f"- {safe(label)} ({safe(r['source'])})", "", "> " + safe(r["quote"]), ""]
    return lines


def markdown(view: dict) -> str:
    lines = ["# Policy Intelligence 검토 보고서", "",
             "법률 자문이 아닙니다. 인용은 추출문이며 분류·충돌·영향은 검토 후보입니다. "
             "확정은 담당자의 기록입니다. 기준표의 현행성과 관할 적용 여부를 별도로 확인하세요.", "",
             "## 분석 범위", ""]
    for v in view["versions"]:
        selected = v["id"] in view["active"].values()
        if selected or v["id"] == view["base"]:
            role = "분석" if selected else "비교 기준"
            lines.append(f"- {role} · {safe(v['title'])} · {safe(v['version'])} · 시행 {v['effective']} · "
                         f"{safe(v['source'])} · SHA-256 {v['digest']}")
    lines += [""] + [safe(w) for w in view["warnings"]]
    for k, limit in view["methods"].items():
        lines.append(f"- {k} · {limit}")
    doc = view["document"]
    if doc:
        lines += ["", f"## {safe(doc['title'])} · {safe(doc['version'])}의 권리와 의무", ""]
        for c in doc["clauses"]:
            for f in c["facts"]:
                labels = ["/".join(f["modes"]), f["actor"], f["scope"], f["object"], f["action"],
                          f["approval"], f["deadline"], f["condition"], f["exception"]]
                lines.extend([f"- {safe(c['no'])} · {c['location']} · 구조 규칙 · " +
                              safe(" / ".join(filter(None, labels))), "", "> " + safe(f["quote"]), ""])
    lines += ["## 버전 비교", ""]
    for change in view["changes"]:
        lines += ["### " + change["kind"], ""] + quotes(change["evidence"])
        for k, label in (("before", "이전"), ("after", "이후")):
            lines.append(f"- {label} · {safe(' / '.join(change[k]) or '식별된 규범 없음')}")
        lines.append("")
    for group in ("위험", "충돌", "영향"):
        items = [i for i in view["findings"] if i["group"] == group]
        lines += [f"## {group} 검토 ({len(items)}건)", ""]
        for item in items:
            lines += [f"### {safe(item['title'])} · {item['status']}", "",
                      f"{item['method']} · {safe(item['reason'])}", ""] + quotes(item["evidence"])
            if item["law_ids"]:
                lines += ["비교 기준 " + ", ".join(item["law_ids"]), ""]
            for h in item["history"]:
                lines += [f"- {h['created']} · {safe(h['reviewer'])} · {h['status']} · {safe(h['note'])}", ""]
    lines += ["## 연결된 법 기준", ""]
    for r in view["laws"].values():
        lines += [f"- {r['id']} · {r['law']} {r['article']} · {r['jurisdiction']} · {r['checked_on']} · "
                  f"{r['checked_source']}", safe(r["summary"]), ""]
    return "\n".join(lines)
