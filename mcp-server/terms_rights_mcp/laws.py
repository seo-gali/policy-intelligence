"""법령 기준 데이터 (단일 출처).

- quote 는 원문 중 짧게 옮긴 부분만 넣었습니다. 전문은 law.go.kr 에서 확인하세요.
- checked_source 는 이 데이터를 만들 때 실제로 읽은 페이지입니다(2026-12-11 확인).
- law.go.kr 은 본문을 자바스크립트로 불러와서 자동 수집이 어려웠고, 조문 문구는
  한국법제연구원 국가법령 영문/국문 서비스(elaw.klri.re.kr), 찾기쉬운 생활법령(easylaw.go.kr)
  등에서 확인했습니다. 항목마다 어디서 확인했는지 남겨 두었습니다.
- 여기 없는 조문 번호를 만들어 쓰지 마세요. 모르면 "모름"으로 두세요.
"""

CHECKED_ON = "2026-12-11"

LAWS = {
    "약관규제법": {
        "full_name": "약관의 규제에 관한 법률",
        "version": "법률 제20240호 (2024. 2. 6. 일부개정, 2024. 2. 9. 시행) — law.go.kr 현행 페이지 기준",
        "law_go_kr": "https://law.go.kr/LSW/lsInfoP.do?lsiSeq=260031",
    },
    "전자상거래법": {
        "full_name": "전자상거래 등에서의 소비자보호에 관한 법률",
        "version": "제13조 제6항·제21조의2는 2025. 2. 14. 시행 개정분(정부 보도자료·언론 기준). 현행 법률 번호는 이 환경에서 확인하지 못함(모름)",
        "law_go_kr": "https://www.law.go.kr/법령/전자상거래등에서의소비자보호에관한법률",
        "law_go_kr_note": "이 주소 형식은 이 환경에서 열어 확인하지 못했습니다. 안 열리면 law.go.kr 에서 법령명으로 검색하세요.",
    },
    "개인정보보호법": {
        "full_name": "개인정보 보호법",
        "version": "2023. 3. 14. 개정(법률 제19234호) 반영분 기준. 그 뒤 개정 여부는 확인하지 못함(모름)",
        "law_go_kr": "https://www.law.go.kr/법령/개인정보보호법",
        "law_go_kr_note": "이 주소 형식은 이 환경에서 열어 확인하지 못했습니다. 안 열리면 law.go.kr 에서 법령명으로 검색하세요.",
    },
}

_ELAW_TERMS = "https://elaw.klri.re.kr/kor_service/lawViewMultiContent.do?hseq=64981"
_EASYLAW_ECOM = "https://www.easylaw.go.kr/CSA/template/hwp/csm/2985/2-3-1-1/parsed/content.view.html"
_EASYLAW_PRIVACY = "https://www.easylaw.go.kr/CSA/template/hwp/csm/1257/2-1-2-7/parsed/content.view.html"
_KOREA_KR_DARK = "https://www.korea.kr/news/policyNewsView.do?newsId=148939436"
_LAWTIMES_DARK = "https://www.lawtimes.co.kr/news/articleView.html?idxno=205545"
_NEWSIS_DARK = "https://www.newsis.com/view/NISX20250213_0003063585"
_KOREALEGAL_37 = "https://korea.legal/wiki/%ea%b0%9c%ec%9d%b8%ec%a0%95%eb%b3%b4-%eb%b3%b4%ed%98%b8%eb%b2%95-%ec%a0%9c37%ec%a1%b0/"
_KOREALEGAL_17 = "https://korea.legal/wiki/%ec%a0%84%ec%9e%90%ec%83%81%ea%b1%b0%eb%9e%98-%eb%93%b1%ec%97%90%ec%84%9c%ec%9d%98-%ec%86%8c%eb%b9%84%ec%9e%90%eb%b3%b4%ed%98%b8%ec%97%90-%ea%b4%80%ed%95%9c-%eb%b2%95%eb%a5%a0/"

# 각 기준: id, law, article, title, quote(짧은 원문, 없으면 None), summary(내 말로 요약), checked_source
REFS = [
    # ---------------- 약관규제법 ----------------
    dict(id="T3", law="약관규제법", article="제3조 제2항~제4항", title="약관의 작성 및 설명의무 등",
         quote="사업자가 제2항 및 제3항을 위반하여 계약을 체결한 경우에는 해당 약관을 계약의 내용으로 주장할 수 없다.",
         summary="사업자는 약관을 분명히 밝히고 중요한 내용을 설명해야 하며, 이를 어기면 그 조항을 계약 내용으로 주장할 수 없다(제4항).",
         checked_source=_ELAW_TERMS),
    dict(id="T5", law="약관규제법", article="제5조 제2항", title="약관의 해석",
         quote="약관의 뜻이 명백하지 아니한 경우에는 고객에게 유리하게 해석되어야 한다.",
         summary="뜻이 애매한 조항은 고객에게 유리하게 해석한다.",
         checked_source=_ELAW_TERMS),
    dict(id="T6", law="약관규제법", article="제6조 제2항 제1호~제3호", title="일반원칙",
         quote="고객에게 부당하게 불리한 조항 / 고객이 계약의 거래형태 등 관련된 모든 사정에 비추어 예상하기 어려운 조항",
         summary="신의성실 원칙에 어긋나 공정성을 잃은 조항은 무효. 부당하게 불리한 조항, 예상하기 어려운 조항, 본질적 권리를 제한하는 조항은 불공정한 것으로 추정된다.",
         checked_source=_ELAW_TERMS),
    dict(id="T7", law="약관규제법", article="제7조 제1호~제4호", title="면책조항의 금지",
         quote="사업자, 이행 보조자 또는 피고용자의 고의 또는 중대한 과실로 인한 법률상의 책임을 배제하는 조항",
         summary="고의·중과실 책임 배제, 상당한 이유 없는 손해배상 범위 제한·위험 전가, 담보책임 배제 등은 무효.",
         checked_source=_ELAW_TERMS),
    dict(id="T8", law="약관규제법", article="제8조", title="손해배상액의 예정",
         quote="고객에게 부당하게 과중한 지연 손해금 등의 손해배상 의무를 부담시키는 약관 조항은 무효로 한다.",
         summary="과도한 위약금·지연손해금 조항은 무효.",
         checked_source=_ELAW_TERMS),
    dict(id="T9", law="약관규제법", article="제9조 제1호~제6호", title="계약의 해제·해지",
         quote="법률에 따른 고객의 해제권 또는 해지권을 배제하거나 그 행사를 제한하는 조항",
         summary="고객의 법정 해제·해지권을 배제·제한하는 조항, 해지 시 사업자의 원상회복(환급) 의무를 부당하게 줄이는 조항(제5호), 계속계약에서 묵시적 연장·갱신을 부당하게 정한 조항(제6호, 원문 뒷부분은 law.go.kr 확인) 등은 무효.",
         checked_source=_ELAW_TERMS),
    dict(id="T10", law="약관규제법", article="제10조 제1호·제2호", title="채무의 이행",
         quote="상당한 이유 없이 급부(給付)의 내용을 사업자가 일방적으로 결정하거나 변경할 수 있도록 권한을 부여하는 조항",
         summary="상당한 이유 없이 서비스 내용을 일방적으로 바꾸거나 중지할 수 있게 한 조항은 무효.",
         checked_source=_ELAW_TERMS),
    dict(id="T11", law="약관규제법", article="제11조 제1호~제4호", title="고객의 권익 보호",
         quote="사업자가 업무상 알게 된 고객의 비밀을 정당한 이유 없이 누설하는 것을 허용하는 조항",
         summary="고객의 항변권·상계권 제한, 기한의 이익 박탈, 제3자와의 계약 부당 제한, 고객 비밀 누설 허용 조항은 무효.",
         checked_source=_ELAW_TERMS),
    dict(id="T12", law="약관규제법", article="제12조 제1호~제4호", title="의사표시의 의제",
         quote="일정한 작위(作爲) 또는 부작위(不作爲)가 있을 경우 고객의 의사표시가 표명되거나 표명되지 아니한 것으로 보는 조항.",
         summary="'아무 말 없으면 동의한 것으로 본다'는 식의 의사표시 의제, 의사표시 형식의 부당한 제한 등은 무효가 될 수 있다(제1호는 원문 단서 확인 필요).",
         checked_source=_ELAW_TERMS),
    dict(id="T14", law="약관규제법", article="제14조 제1호·제2호", title="소송 제기의 금지 등",
         quote="고객에게 부당하게 불리한 소송 제기 금지 조항 또는 재판관할의 합의 조항",
         summary="고객에게 부당하게 불리한 소송 제기 금지·재판관할 합의, 상당한 이유 없이 고객에게 입증책임을 지우는 조항은 무효.",
         checked_source=_ELAW_TERMS),

    # ---------------- 전자상거래법 ----------------
    dict(id="E13-6", law="전자상거래법", article="제13조 제6항 (2025. 2. 14. 시행)", title="정기결제 대금 증액·무료→유료 전환 시 동의",
         quote=None,
         summary="정기결제 대금을 올리거나 무료 서비스를 유료로 바꾸려면 사업자가 소비자 동의를 받고, 변동 전후 가격과 취소·해지 조건·방법을 알려야 한다. 시행령은 동의를 '증액·유료전환 전 30일 이내'에 받도록 정했다(언론·정부 보도 기준).",
         checked_source=f"{_KOREA_KR_DARK} ; {_LAWTIMES_DARK} ; {_NEWSIS_DARK}"),
    dict(id="E17", law="전자상거래법", article="제17조 제1항·제2항·제3항·제5항", title="청약철회등",
         quote="그 재화등을 공급받은 날부터 3개월 이내, 그 사실을 안 날 또는 알 수 있었던 날부터 30일 이내에",
         summary="원칙적으로 계약서면을 받은 날(공급이 늦으면 공급받은 날)부터 7일 이내 청약철회 가능(제1항). 디지털콘텐츠·용역 제공이 개시된 경우 등은 제한(제2항, 단 사업자가 표시 등 조치를 안 했으면 철회 가능). 표시·광고와 다르면 공급일부터 3개월·안 날부터 30일(제3항). 다툼이 있으면 사업자가 증명(제5항).",
         checked_source=f"{_EASYLAW_ECOM} ; {_KOREALEGAL_17}"),
    dict(id="E18", law="전자상거래법", article="제18조", title="청약철회등의 효과",
         quote=None,
         summary="청약철회 시 사업자는 3영업일 이내 환급해야 하고, 늦으면 지연이자(찾기쉬운 생활법령 기준 연 15%)를 내야 한다. 법정 기간 내 철회에 위약금·손해배상 청구 불가.",
         checked_source=_EASYLAW_ECOM),
    dict(id="E21-2", law="전자상거래법", article="제21조의2 제1항 (2025. 2. 14. 시행)", title="온라인 인터페이스(다크패턴) 금지행위",
         quote=None,
         summary="첫 화면에 총금액 일부만 표시(제1호), 이미 선택한 내용의 변경을 반복 요구(제5호) 등 금지. 정부 안내상 '취소·탈퇴 등의 방해'도 규제 유형에 포함. 나머지 호 번호별 내용은 이 데이터에서 확인하지 못함(모름).",
         checked_source=f"{_LAWTIMES_DARK} ; {_NEWSIS_DARK}"),

    # ---------------- 개인정보 보호법 ----------------
    dict(id="P17", law="개인정보보호법", article="제17조 제1항·제2항", title="개인정보의 제공",
         quote="개인정보를 제공받는 자",
         summary="제3자 제공은 동의 등 법정 사유가 있어야 하고, 동의를 받을 때 제공받는 자·이용 목적·항목·보유기간·동의 거부권과 거부 시 불이익을 알려야 한다. 바뀌면 다시 알리고 동의를 받아야 한다.",
         checked_source=_EASYLAW_PRIVACY),
    dict(id="P37", law="개인정보보호법", article="제37조 제1항·제3항", title="개인정보의 처리정지 등",
         quote="정보주체는 개인정보처리자에 대하여 자신의 개인정보 처리의 정지를 요구하거나 개인정보 처리에 대한 동의를 철회할 수 있다.",
         summary="처리정지 요구·동의 철회 가능. 철회하면 처리자는 지체 없이 파기 등 조치를 해야 한다(제3항, 2023. 3. 14. 신설). 거절하면 사유를 알려야 한다.",
         checked_source=_KOREALEGAL_37 + " (2차 출처, 원문은 law.go.kr 확인)"),
    dict(id="P28-8", law="개인정보보호법", article="제28조의8", title="개인정보의 국외 이전",
         quote=None,
         summary="국외 이전 근거 조문. 이 데이터에서는 배달의민족 개인정보처리방침이 근거로 인용한 것만 확인했고, 조문 원문은 확인하지 못함(모름).",
         checked_source="https://terms.baemin.com/content/BAEMIN_102?shotList=true (인용 확인만)"),
]

# 범주 → (설명, 관련 기준 id, 검토 질문)
CATEGORIES = {
    "auto_renewal": ("자동갱신·정기결제", ["E13-6", "T9", "T12"],
                     "해지 전까지 자동 결제되는가? 갱신 전에 알려주는가? 해지 방법이 가입만큼 쉬운가?"),
    "price_change": ("요금·플랜 변경", ["E13-6", "T10", "T12"],
                     "요금 인상 때 동의를 받는가, 아니면 '계속 쓰면 동의'로 보는가? 몇 일 전에 알리는가?"),
    "free_trial": ("무료체험→유료 전환", ["E13-6", "E21-2"],
                   "무료 기간이 끝나면 자동으로 유료가 되는가? 전환 전에 별도 동의를 받는가?"),
    "refund_limit": ("환불 제한", ["E17", "E18", "T9"],
                     "'환불 불가' 문구가 법정 청약철회(7일)나 미사용분 환급까지 막고 있는가? 예외는?"),
    "cancellation": ("해지·탈퇴·청약철회", ["E17", "E18", "T9", "E21-2"],
                     "언제·어디서 해지하나? 해지 즉시 끝나나, 결제 주기 끝까지 쓰나? 남은 기간 환급은?"),
    "third_party_sharing": ("개인정보 제3자 제공", ["P17", "P37", "T11"],
                            "누구에게, 무엇을, 왜, 언제까지 주는가? 선택 동의인가? 철회할 수 있는가?"),
    "overseas_transfer": ("개인정보 국외 이전", ["P28-8", "P17", "P37"],
                          "어느 나라·회사로 무엇이 가는가? 거부하면 어떻게 되는가?"),
    "liability_exclusion": ("책임 제한·면책", ["T7", "T8"],
                            "고의·중과실까지 면책하는가? 손해배상 범위를 상당한 이유 없이 제한하는가?"),
    "unilateral_change": ("서비스·약관 일방 변경", ["T10", "T12", "T6"],
                          "회사가 마음대로 내용을 바꾸거나 중단할 수 있게 했는가? 바꿀 때 어떻게 알리는가?"),
    "deemed_consent": ("동의 간주", ["T12", "E13-6"],
                       "'이의가 없으면 동의한 것으로 본다', '계속 이용하면 동의' 같은 문구가 있는가?"),
    "dispute": ("분쟁·관할·중재·준거법", ["T14"],
                "외국 법·외국 중재로만 다투게 하는가? 집단소송·배심 포기 같은 조항이 있는가?"),
    "account_suspension": ("회사의 이용 제한·계정 정지", ["T9", "T10"],
                           "어떤 경우에 정지·해지되는가? 사유가 넓고 모호한가? 남은 금액은 어떻게 되는가?"),
}


def ref_by_id(rid: str) -> dict:
    for r in REFS:
        if r["id"] == rid:
            return r
    raise ValueError(f"기준표에 없는 기준 id입니다: {rid}")


def laws_markdown() -> str:
    """스킬 references/laws.md 용 문서 생성."""
    out = [f"# 법령 기준표 (확인일 {CHECKED_ON})", "",
           "> 짧은 원문 인용과 요약입니다. 판단 전에 반드시 law.go.kr 현행 원문을 확인하세요. "
           "여기 없는 조문 번호를 지어내지 마세요.", ""]
    for key, meta in LAWS.items():
        out.append(f"## {meta['full_name']} ({key})")
        out.append(f"- 기준 버전: {meta['version']}")
        out.append(f"- 원문: {meta['law_go_kr']}")
        if meta.get("law_go_kr_note"):
            out.append(f"  - 참고: {meta['law_go_kr_note']}")
        out.append("")
        for r in REFS:
            if r["law"] != key:
                continue
            out.append(f"### [{r['id']}] {r['article']} ({r['title']})")
            if r["quote"]:
                out.append(f"- 원문 일부: “{r['quote']}”")
            out.append(f"- 요약: {r['summary']}")
            out.append(f"- 확인한 곳: {r['checked_source']}")
            out.append("")
    out.append("## 범주별 연결표")
    out.append("")
    out.append("| 범주 | 관련 기준 | 검토 질문 |")
    out.append("|---|---|---|")
    for cid, (label, refs, q) in CATEGORIES.items():
        out.append(f"| {label} (`{cid}`) | {', '.join(refs)} | {q} |")
    out.append("")
    return "\n".join(out)
