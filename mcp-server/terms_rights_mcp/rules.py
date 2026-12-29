"""문장에 명시된 표현과 구조적 검토 후보."""
from __future__ import annotations

import re

from . import analyzer

LIMITS = {
    "키워드": "문구 일치만 확인합니다. 부정·인용과 실제 적용 여부는 원문을 확인하세요.",
    "구조 규칙": "문장 패턴과 대상·행위 비교입니다. 생략된 주어, 동의어, 위임 범위와 조문 참조를 놓칠 수 있습니다.",
    "버전 비교": "조항 번호와 본문을 기준으로 대응합니다. 분할·병합 및 번호 변경은 원문을 확인하세요.",
    "로컬 LLM": "인용 일치만 검증한 모델의 분류 제안입니다. 모델은 맥락과 적용 조건을 오해할 수 있습니다.",
}
MODES = [
    ("금지", r"금지|불가|[할을될릴볼갈질]\s*수\s*없|(?:해|하여)서는\s*(?:안|아니)|하지\s*(?:마|말|못|않)|안\s*된다|must not|shall not|may not|prohibited|forbidden|cannot"),
    ("의무", r"해야|하여야|의무|필수|하도록\s*한다|받아야|[아어]야\s*(?:한|합|된)|\b(?:must|shall|required to)\b"),
    ("권리", r"권리|[을할될릴볼갈질]?\s*수\s*있|허용|가능|보장|\b(?:may|can|entitled to|permitted)\b"),
    ("제한", r"제한|한정|에\s*한해|경우에만|만\s*(?:허용|가능)|only|limited to"),
]
AMBIGUOUS = re.compile(
    r"적절(?:히|한|하게)?|신속(?:히|하게)?|가급적|필요(?:한\s*경우|시|에\s*따라)|상당한|합리적인?|"
    r"최대한|지체\s*없이|조속히|원칙적으로|가능한\s*한|적시에|promptly|reasonable|as needed|as soon as possible", re.I)
DEADLINE = (r"(?:(?:매월|매년|매주|매일|within|for)\s*)?(?<!\d)\d{1,8}\s*(?:영업일|시간|개월|분|일|주|년|시|business days?|days?|hours?|months?|years?)"
            r"\s*(?:이내|내에?|이상|이하|간|까지|전|이후|동안|이전|후)?|즉시|매일|매월|매주|매년|익일|영업일\s*기준")
EXCEPTION = r"다만|단[,，]|예외|제외|하지\s*아니한|unless|except|however"
SCOPE = (r"(?:국내|국외|해외|전체|모든|전사|외부|내부|정규직|계약직|미성년|유료|무료|신규|기존)"
         r"(?:\s*(?:직원|회원|고객|임직원|사용자|계약|거래|사업장))?|[가-힣A-Za-z]{1,40}(?:에 한해|에 대하여|에 적용)|"
         r"\b(?:all|domestic|overseas|external|internal)\s+\w+")
APPROVAL = (r"(?:[가-힣A-Za-z]{1,40}(?:의|장|자|팀|부서|위원회)\s+)?(?:사전\s*|사후\s*|서면\s*)?(?:승인|허가|결재|동의)"
            r"(?:을?\s*없이|가?\s*없는)?|(?:prior |written )?approval")
ACTIONS = {
    "제공": r"제공|공유|전달|share\b|disclose\b", "반출": r"반출|export\b",
    "전송": r"전송|송부|발송|send\b|transmit\b", "보관": r"보관|보존|저장|retain\b|keep\b|store\b",
    "삭제": r"삭제|파기|폐기|delete\b|destroy\b", "보고": r"보고|신고|report\b",
    "통지": r"통지|고지|통보|알려|알리|안내|notify\b|inform\b", "제출": r"제출|submit\b",
    "열람": r"열람|조회|access\b|view\b", "환불": r"환불|환급|refund\b",
    "해지": r"해지|철회|탈퇴|cancel\b|terminate\b", "사용": r"사용|이용|use\b",
    "점검": r"점검|검사|검토|review\b|check\b", "지급": r"지급|납부|결제|pay\b",
    "수집": r"수집|collect\b", "처리": r"처리|process\b", "승인": r"승인|결재|approve\b",
    "등록": r"등록|register\b", "기록": r"기록|기재|record\b|log\b", "접속": r"접속|로그인|log in\b",
    "변경": r"변경|수정|change\b|modify\b", "갱신": r"갱신|renew\b",
}
VERBS = re.compile("|".join(f"(?P<a{i}>{rx})" for i, rx in enumerate(ACTIONS.values())), re.I)
HEADER = re.compile(r"^(?:#+\s*)?(?:(?:제\s*\d+\s*조(?:의\d+)?|article\s+\d+)\s*(?:\([^)]+\)|【[^】]+】)?|\d+(?:\.\d+)*\.)\s*", re.I)
SENTENCES = re.compile(r".+?(?:[.!?。;](?=\s|$)|(?=\n|$))")
SUBJECT = re.compile(r"(?:^|(?<=[\s,①-⑳]))((?:(?:모든|전체|국내|해외|계약직|정규직|유료|무료|해당|담당|개인정보|보안|업무)\s+)?[가-힣A-Za-z]{1,24})(은|는|이|가)(?=\s|,)")
EN_SUBJECT = re.compile(r"(?:^|,\s*)(?:the\s+)?([a-z ]{2,40}?)\s+(?:must|may|shall|can|cannot|is required|are required|are prohibited)\b", re.I)

# 뒤에 이런 말이 오면 행위가 아니라 명사의 일부이거나 수식이다
NOUN_USE = re.compile(r"(?:된|한|하는|되는)\s|자|팀|부서|서(?=[을를은는이가의\s])|의|과\s|와\s|수단|료|권|기간|내역|방법|목적|일(?=[을를은는이가에\s])|계약|약관|"
                      r"을?\s*없이|\s+(?:shall|must|may|can|is|are)\b")
GRANT = re.compile(r"[을를]\s*[받얻]|이\s*필요")
MODAL = re.compile(r"(?:할|될)\s*수\s*(?:있|없)(?![는을도])|(?:해|하여|되어)야\s*(?:합|한|하며|하고)|(?:해|하여)서는|"
                   r"[하되]지\s*(?:않는다|않습|못한다|못합|아니한다|마)|하도록\s*한다|[은는이가을를]?\s*(?:불가|금지|가능)")
THING = re.compile(r"(?:기간|이용권|멤버십|서비스|이용료|구독료|요금|금액|비용|대금|수수료|약관|규정|계정|자료|정보|문서|기록|내용|책임|"
                   r"효력|권리|의무|조건|기한|이력|콘텐츠|쿠폰|포인트|사고|문제|오류|사항|목적|범위|사유|결과|손해|경우|때|조|수|필요)$")
AGENT = re.compile(r"(?:자|원|팀|부|부서|회사|당사|수탁사|제휴사|센터|기관|법인|고객|업체|본부|팀장|부서장)$")
PASSIVE = re.compile(r"(?:(?<!안)(?<!안\s)(?:됩니다|된다)|되지\s*(?:않|아니|못)\S*)[\s.。]*$")
SUBORDINATE = re.compile(r"\s*(?:\S+\s+){0,4}?\S*(?:면|경우\S*|때\S*|전까지|전에|후에?|시)(?=[\s,])")


def match(pattern: str, text: str) -> str:
    m = re.search(pattern, text, re.I)
    return m.group().strip() if m else ""


def activity(sentence: str) -> tuple[str, str]:
    verbs = [v for v in VERBS.finditer(sentence) if not NOUN_USE.match(sentence, v.end())]
    done = [v for v in verbs if not GRANT.match(sentence, v.end())]
    # 의무·권리 표현이 바로 붙은 행위가 문장의 서술어다
    verb = next((v for v in done if MODAL.match(sentence, v.end())), None)
    verb = verb or (done or verbs or [None])[-1]
    if verb:
        action = list(ACTIONS)[int(verb.lastgroup[1:])]
        before, after = sentence[:verb.start()], sentence[verb.end():]
    else:
        m = re.search(r"([가-힣]{2,10})(?:해야|하여야|할 수|해서는|을 금지|를 금지)", sentence)
        if not m:
            return "", ""
        action, before, after = m.group(1), sentence[:m.start()], ""
    objects = re.findall(r"([가-힣a-zA-Z0-9]{1,60})(?:을|를)(?=\s|$)", before)
    obj = next((s for s in reversed(objects) if s not in ("승인", "동의", "허가", "결재", "권리")), "")
    if not obj and verb and verb.group().isascii():
        obj = match(r"^(?:(?:the|a|an)\s+)?[a-z]+(?:\s+(?!within|for|to|by|unless|after|before|only|in\b)[a-z]+)?", after.strip())
    if not obj:
        obj = match(r"[가-힣a-zA-Z0-9]{1,60}(?=\s*$)", before.rstrip())
        if re.search(r"(?:은|는|이|가|에|로|만|없이|즉시|내|후|전|히|게|의|경우|때|일간|에도|에서|까지|부터|하여|하고)$|"
                     r"^(?:자동|별도|부분|전부|일부|추가|직접|계속|서면|무료|유료|정기|수시|상시|매월|매년|매일|매주|각각|모두|외부|내부|국내|국외|해외)$", obj):
            obj = ""
    return action, obj


def subject(body: str) -> tuple[str, str]:
    """(주체, 주제). 사물이나 행위를 가리키는 말은 주체가 아니라 주제로 돌려줍니다."""
    passive = PASSIVE.search(body)
    topic = ""
    found = [(m.group(1), m.group(2), m.end()) for m in SUBJECT.finditer(body)]
    for particles in ("은는", "이가"):
        for name, particle, end in found:
            last = name.split()[-1]
            if particle not in particles or last[-1] in "하되있없않받같많높낮" or (len(last) == 1 and last not in "갑을"):
                continue
            if particles == "이가" and SUBORDINATE.match(body, end):
                continue
            activity_noun = any(v.end() == len(last) for v in VERBS.finditer(last))
            if activity_noun or THING.search(last) or last in ("승인", "동의", "신청") or (passive and not AGENT.search(last)):
                topic = topic or ("" if activity_noun or last in ("경우", "때", "책임", "동의", "신청") else name)
                continue
            return name, topic
    return "", topic


def parse(sentence: str) -> dict:
    body = HEADER.sub("", sentence).strip(" -*①②③④⑤")
    modes, markers = [], []
    for mode, pattern in MODES:
        marker = match(pattern, body)
        if marker and (not modes or mode == "제한"):
            modes.append(mode)
            markers.append(marker)
    actor, topic = subject(body)
    if not actor and not topic:
        actor = next((m.group(1) for m in EN_SUBJECT.finditer(body)), "")
    action, obj = activity(body)
    if action and not obj:
        obj = topic
    exception = match(EXCEPTION, body)
    condition = match(r"[^,，.]{1,55}(?:경우(?:에만)?|하는 때|했을 때|발생 시|요청 시|에 한해)|(?:if|when|unless) [^,.]{1,60}", body)
    approval = match(APPROVAL, body)
    ambiguity = list(dict.fromkeys(AMBIGUOUS.findall(body)))
    deadline = match(DEADLINE, body)
    scope = match(SCOPE, body)
    return dict(quote=sentence, method="구조 규칙", modes=modes, markers=markers, actor=actor, action=action, object=obj,
                scope=scope, deadline=deadline, approval=approval, condition=condition,
                exception=exception, ambiguity=ambiguity)


def enrich(clauses: list[dict]) -> None:
    for c in clauses:
        c["facts"] = []
        for m in SENTENCES.finditer(c["text"]):
            s = m.group().strip()
            if not s:
                continue
            f = parse(s)
            if not f["exception"] and re.match(r"^(?:적용\s*)?예외", c["heading"]):
                f["exception"] = c["heading"]
            if any(f[k] for k in ("modes", "scope", "exception", "approval", "deadline", "ambiguity", "condition")):
                f["offset"] = m.start() + m.group().index(s)
                c["facts"].append(f)
    for h in analyzer.flag_clauses(clauses):
        clauses[h["clause_index"]].setdefault("hits", []).append(h)


def single(doc: dict):
    for c in doc["clauses"]:
        for h in c.get("hits", []):
            yield ("키워드", h["category_label"], f"‘{h['matched']}’ 일치 · {h['review_question']}",
                   c, h["matched"], h["law_refs"])
        for f in c["facts"]:
            if f["ambiguity"]:
                yield ("키워드", "모호한 표현", "기준이나 기한 확인 · " + ", ".join(f["ambiguity"]), c, f["quote"], [])
            if "의무" in f["modes"] and not f["actor"] and not f["exception"]:
                yield ("구조 규칙", "책임 주체 확인", "의무 문장 안에서 주체를 식별하지 못했습니다.", c, f["quote"], [])
            if f["approval"] and re.fullmatch(r"(?:사전\s*|서면\s*)?(?:승인|결재|허가)", f["approval"]):
                yield ("구조 규칙", "승인권자 확인", "승인권자가 다른 조항에 지정되어 있는지 확인하세요.", c, f["quote"], [])


def key(s: str) -> str:
    return re.sub(r"\s+", "", s).casefold()


def retention_overlap(a: dict, b: dict) -> tuple[str, str] | None:
    keep, erase = (a, b) if a["action"] == "보관" else (b, a)
    if any("의무" not in f["modes"] or f["exception"] for f in (keep, erase)):
        return None
    if not a["object"] or not a["actor"] or any(key(a[k]) != key(b[k]) for k in ("actor", "object", "scope")):
        return None
    limit = re.fullmatch(r"(\d+)(시간|일|개월|년)(?:간|이상|동안)", key(keep["deadline"]))
    due = re.fullmatch(r"(\d+)(시간|일|개월|년)(?:이내|내에?|까지)", key(erase["deadline"]))
    if limit and due and limit[2] == due[2] and int(limit[1]) > int(due[1]):
        return "보관·삭제 의무 충돌", (f"보관 {keep['deadline']} · 삭제 {erase['deadline']} · "
                               "같은 시점부터 계산하는 의무인지 확인하세요.")
    return None


def relation(a: dict, b: dict, same: bool) -> tuple[str, str] | None:
    if {a["action"], b["action"]} == {"보관", "삭제"}:
        return retention_overlap(a, b)
    if not a["modes"] or not b["modes"] or not a["action"] or a["action"] != b["action"]:
        return None
    if a["object"] and b["object"] and key(a["object"]) != key(b["object"]):
        return None
    actors = [f["actor"].lower().split()[-1] if f["actor"] else "" for f in (a, b)]
    if all(actors) and actors[0] != actors[1] and not set(actors) & {"임직원", "직원", "전직원", "모두"}:
        return None
    left, right = a["modes"][0], b["modes"][0]
    opposite = left != right and "금지" in (left, right)
    exception = a["exception"] or b["exception"]
    if exception and same and bool(a["exception"]) != bool(b["exception"]):
        return None
    if exception and opposite and (not same or a["approval"] != b["approval"]):
        return "예외 조건 차이", "명시적 예외가 다른 문서에도 허용되는지 확인하세요."
    if exception and (a["condition"], a["approval"]) != (b["condition"], b["approval"]):
        return None
    scope_diff = a["scope"] != b["scope"] or a["condition"] != b["condition"] or actors[0] != actors[1]
    if opposite:
        if scope_diff:
            return "적용 범위 차이", "허용·의무와 금지의 적용 대상 또는 조건이 겹치는지 확인하세요."
        return "상반된 규정", f"같은 행위의 {left}와 {right}가 함께 표시됩니다."
    if left == right and left in {"의무", "권리"}:
        for field, label in (("deadline", "기한"), ("approval", "승인 조건")):
            if key(a[field]) != key(b[field]):
                return label + " 차이", f"{a[field] or '미식별'} ↔ {b[field] or '미식별'}"
        if scope_diff:
            return "적용 범위 차이", "같은 행위의 적용 대상이나 조건이 다릅니다."
        if left == "의무" and not exception and (all(actors) or (a["object"] and b["object"])):
            return "중복 의무", "대상과 행위가 유사합니다. 중복 이행 여부를 확인하세요."
    return None
