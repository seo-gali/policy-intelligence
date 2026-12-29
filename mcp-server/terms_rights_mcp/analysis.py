"""문서 간 관계, 개정 비교 및 인용 가능한 검토 항목."""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict, deque

from . import analyzer, rules


def evidence(doc: dict, clause: dict, quote: str = "", offset: int | None = None) -> dict:
    quote = quote or clause["text"]
    if offset is None:
        offset = clause["text"].index(quote)
    start = clause["start"] + offset
    if clause["text"][offset:offset + len(quote)] != quote:
        raise ValueError("원문과 근거가 일치하지 않습니다.")
    return dict(doc=doc["id"], title=doc["title"], version=doc["version"], source=doc["source"],
                clause=clause["index"], no=clause["no"], location=clause["location"],
                quote=quote, start=start, end=start + len(quote))


def finding(group: str, title: str, reason: str, refs: list, method: str = "구조 규칙",
            law_ids: list | None = None) -> dict:
    payload = json.dumps([group, title, reason, refs, method, law_ids], ensure_ascii=False)
    return dict(id=hashlib.sha256(payload.encode()).hexdigest()[:24], group=group, title=title,
                reason=reason, evidence=refs, method=method, limit=rules.LIMITS[method],
                law_ids=law_ids or [], status="미검토", history=[])


def risks(doc: dict) -> list[dict]:
    items = [finding("위험", title, reason, [evidence(doc, c, q)], method, laws)
             for method, title, reason, c, q, laws in rules.single(doc)]
    for entry in doc.get("suggestions", []):
        c = doc["clauses"][entry["index"]]
        items.append(finding("위험", entry["label"], f"{entry['model']} · 분류 제안",
                             [evidence(doc, c, entry["quote"])], "로컬 LLM"))
    return items


def ancestors(doc: dict, lookup: dict) -> set:
    titles = set()
    parent = doc["parent"]
    while parent and parent not in titles:
        titles.add(parent)
        parent = lookup.get(parent, {}).get("parent")
    return titles


def activities(docs: list[dict]):
    for doc in docs:
        for c in doc["clauses"]:
            for f in c["facts"]:
                if f["action"] and f["modes"]:
                    yield doc, c, f


def conflicts(docs: list[dict], warnings: list) -> list:
    lookup = {d["title"]: d for d in docs}
    hierarchy = {d["title"]: ancestors(d, lookup) for d in docs}
    by_action = defaultdict(list)
    items = []
    pairs = 0
    for doc, c, f in activities(docs):
        bucket = "보관·삭제" if f["action"] in {"보관", "삭제"} else f["action"]
        for other, oc, of in by_action[bucket]:
            pairs += 1
            if pairs > 200_000 or len(items) >= 1500:
                warnings.append("비교 한도에 도달했습니다. 일부 조항 쌍은 평가하지 않았습니다.")
                return items
            same = doc["id"] == other["id"]
            result = rules.relation(of, f, same)
            if not result:
                continue
            title, reason = result
            level = "문서 내부" if same else "문서 간"
            if other["title"] in hierarchy[doc["title"]] or doc["title"] in hierarchy[other["title"]]:
                level = "상하위 규정"
            topic = " ".join(filter(None, [f["object"] or of["object"], f["action"]]))
            refs = [evidence(other, oc, of["quote"], of["offset"]), evidence(doc, c, f["quote"], f["offset"])]
            item = finding("충돌", title, f"{level} · {topic} · {reason}", refs)
            item["level"] = level
            items.append(item)
        by_action[bucket].append((doc, c, f))
    return items


def summary(c: dict | None) -> list[str]:
    if not c:
        return []
    return [" · ".join(filter(None, ["/".join(f["modes"]), f["actor"], f["scope"], f["object"],
                                      f["action"], f["deadline"], f["approval"], f["exception"], f["condition"]]))
            for f in c["facts"] if f["modes"] or f["exception"]]


def align(old: dict, new: dict):
    pending = set(range(len(old["clauses"])))
    numbers, texts = defaultdict(deque), defaultdict(deque)
    for c in old["clauses"]:
        numbers[c["no"]].append(c["index"])
        texts[c["text"]].append(c["index"])
    matches = {}
    for lookup, field in ((texts, "text"), (numbers, "no")):
        for c in new["clauses"]:
            if c["index"] in matches:
                continue
            queue = lookup[c[field]]
            while queue and queue[0] not in pending:
                queue.popleft()
            if queue:
                idx = queue.popleft()
                pending.remove(idx)
                matches[c["index"]] = old["clauses"][idx]
    for c in new["clauses"]:
        prev = matches.get(c["index"])
        if not prev or prev["text"] != c["text"]:
            yield prev, c
    for idx in sorted(pending):
        yield old["clauses"][idx], None


def compare(old: dict, new: dict, docs: list, warnings: list) -> tuple[list, list]:
    older = (old.get("effective", ""), old["id"]) < (new.get("effective", ""), new["id"])
    if old["title"] != new["title"] or not older:
        raise ValueError("같은 문서에서 시행일 순서대로 두 버전을 선택하세요.")
    changes, impacts = [], []
    related = [d for d in docs if d["title"] != old["title"]]
    by_action = defaultdict(list)
    for d, c, f in activities(related):
        by_action[f["action"]].append((d, c, f))
    for before, after in align(old, new):
        kind = "추가" if not before else "삭제" if not after else "변경"
        refs = [evidence(d, c) for d, c in [(old, before), (new, after)] if c]
        change = dict(kind=kind, evidence=refs, before=summary(before), after=summary(after))
        changes.append(change)
        activities_changed = [f for c in (before, after) if c for f in c["facts"] if f["action"]]
        affected = {}
        for f in activities_changed:
            actions = ("보관", "삭제") if f["action"] in {"보관", "삭제"} else (f["action"],)
            targets = (entry for action in actions for entry in by_action[action])
            for d, c, other in targets:
                if f["object"] and other["object"] and rules.key(f["object"]) != rules.key(other["object"]):
                    continue
                key = (d["id"], c["index"])
                affected[key] = (d, c, " ".join(filter(None, [other["actor"], other["object"], other["action"]])))
        for d in related:
            for c in d["clauses"]:
                if old["title"] in c["text"] and any(
                    re.search(re.escape(old["title"]) + r"[」』》\s]*" + re.escape(r["no"]) + r"(?![0-9])", c["text"])
                    for r in refs
                ):
                    affected[(d["id"], c["index"])] = (d, c, "직접 참조")
        for d, c, topic in affected.values():
            if len(impacts) >= 1000:
                if "영향 후보 1,000건까지만 표시합니다." not in warnings:
                    warnings.append("영향 후보 1,000건까지만 표시합니다.")
                break
            reason = f"{old['version']} → {new['version']} · {topic} · 관련 절차와 책임을 확인하세요."
            impacts.append(finding("영향", f"{kind} 영향 · {d['title']}", reason, refs + [evidence(d, c)]))
    return changes, impacts


def review(docs: list, current: dict | None, old: dict | None, warnings: list) -> tuple[list, list]:
    """문서별 위험, 문서 간 충돌, 개정 영향을 모아 (변경 내역, 검토 항목)을 돌려줍니다."""
    items = [item for d in docs for item in risks(d)] + conflicts(docs, warnings)
    changes = []
    if current and old:
        changes, impacts = compare(old, current, docs, warnings)
        items.extend(impacts)
    return changes, items


def law_table(items: list) -> dict:
    ids = list(dict.fromkeys(i for item in items for i in item["law_ids"]))
    return {r["id"]: r for r in analyzer.law_reference(ids=ids)}
