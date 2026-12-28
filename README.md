# Policy Intelligence

**자료 관리 규정은 접속기록을 90일간 보관하라고 하는데, 운영 매뉴얼은 45일 이내에 삭제하라고 하면 어떻게 해야 할까요?**

각 부서가 자기 문서만 읽으면 서로 다른 기한을 놓칠 수 있습니다. Policy Intelligence는 약관, 계약서, 사내 규정, 업무 매뉴얼, 운영 정책을 로컬에서 분석해 함께 검토할 조항을 보여 줍니다. 담당자는 양쪽 원문과 시행일을 대조하고, 같은 대상과 기산일에 적용되는지 확인한 뒤 판단을 기록합니다.

## 문서 안내

처음이라면 [프로젝트 소개](index.html)부터 읽으세요.

| 알고 싶은 것 | 문서 |
|---|---|
| 웹 화면 사용법, 실습, 구성도 | [사용 안내서](guide.html) (실행 중이면 [앱 안에서도](http://127.0.0.1:8765/#guide)) |
| 약관 도구의 스킬·MCP 설치와 명령 | [약관 도구 안내서](guide-terms-rights.html) |
| 정책 CLI, 분석 방식과 한계, 검증 | [mcp-server/POLICY.md](mcp-server/POLICY.md) |
| 작업 규칙 | [AGENTS.md](AGENTS.md) |

분석 결과는 검토 후보입니다. 법적 효력이나 위법성을 자동 확정하지 않습니다. 원문과 검토 이력은 같은 로컬 저장소에 보관되며, 선택 기능인 LLM은 기본적으로 꺼져 있습니다.

## 정책 워크스페이스 시작

Python 3.10 이상이 필요합니다. PowerShell에서 저장소 루트를 기준으로 실행하세요. 이미 설치한 환경에서는 `mcp-server` 폴더에서 마지막 명령만 실행합니다.

```powershell
Set-Location mcp-server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\policy.exe serve
```

[로컬 워크스페이스 열기](http://127.0.0.1:8765) · [등록, 비교, 검토와 검증 안내](mcp-server/POLICY.md)

## 기존 약관 도구 · 약관 속 내 권리 (terms-rights)

앱 약관에서 자동결제·요금 변경·환불 제한·해지·개인정보 제3자 제공·국외 이전·면책·동의 간주·관할 조항을 찾아
약관규제법·전자상거래법·개인정보 보호법 기준과 나란히 놓고, 앱별 한 장 요약을 만드는 도구입니다.

> ※ 법률 자문이 아닙니다. 도구는 키워드로 조항을 **표시**하고 법 기준을 **옆에 놓을** 뿐, 유·무효를 판단하지 않습니다.

## 들어 있는 것

| 위치 | 내용 |
|---|---|
| `skill/terms-rights/` | Claude 스킬. `SKILL.md`(작업 순서·규칙), `references/laws.md`(법 기준표), `templates/one-page.md`(한 장 틀) |
| `mcp-server/` | 분석기, 정책 웹 화면, CLI, MCP 서버. MCP 도구 6개(`fetch_terms`, `split_terms`, `analyze_terms`, `law_reference`, `list_categories`, `analyze_policy`)와 리소스 `terms-rights://laws` |
| `examples/` | 앱별 한 장 요약 예시 4개(아래 표), 쿠팡은 읽지 못한 이유와 직접 하는 방법 |

설치와 연결 방법은 [약관 도구 안내서](guide-terms-rights.html)에 있습니다.

## 예시가 기준으로 삼은 문서

| 예시 | 읽은 문서 | 기준 버전 | 읽은 날 |
|---|---|---|---|
| 카카오페이지 | 유료서비스 이용약관(한국어) | 시행 2026-05-11 | 2026-12-11 |
| 구글플레이 | Google Play 서비스 약관(대한민국·한국어) | 2026-07-29 | 2026-12-11 |
| 넷플릭스 | Terms of Use — **미국판**(한국판은 못 읽음) | 2026-04-10 업데이트 | 2026-12-11 |
| 배달의민족 | 개인정보처리방침만(이용약관은 못 찾음) | 2026-12-09 시행안 | 2026-12-11 |
| 쿠팡 | 읽지 못함(사이트가 접속 차단) | — | 2026-12-11 시도 |

## 한계 (꼭 읽어 주세요)

- **키워드 표시**라 오탐·누락이 있습니다. "찾지 못한 범주"는 "없다"는 뜻이 아닙니다.
- 법 기준표는 2026-12-11 확인 기준입니다. law.go.kr 은 본문을 자바스크립트로 불러와서 이 작업 환경에서는 전문을 받지 못했고, 조문 문구는 한국법제연구원(elaw.klri.re.kr)·찾기쉬운 생활법령(easylaw.go.kr) 등에서 확인했습니다. 항목마다 확인한 곳을 적었고, 확인 못 한 부분은 "모름"으로 남겼습니다.
- 전자상거래법 제13조 제6항·제21조의2(2025. 2. 14. 시행)는 법 원문이 아니라 정부 보도자료·언론 기사로 확인했습니다.
- 넷플릭스는 접속 위치에 따라 다른 나라 약관이 보입니다. 예시는 미국판으로 만들었습니다. 한국 PC에서 다시 돌려 한국판으로 확인하세요.
- `fetch_terms` 는 로그인이 필요한 페이지, 자바스크립트로만 그리는 페이지는 못 읽습니다.
- MCP 연결은 2026-12-29에 Windows, mcp 2.4.0에서 확인했습니다. mcp 1.x 호환 코드는 시험하지 않았습니다.

## 법 기준 출처

- 약관의 규제에 관한 법률(현행, 법률 제20240호): https://law.go.kr/LSW/lsInfoP.do?lsiSeq=260031
- 약관규제법 국문 조문 확인: https://elaw.klri.re.kr/kor_service/lawViewMultiContent.do?hseq=64981
- 전자상거래법 제17조·제18조 해설(찾기쉬운 생활법령): https://www.easylaw.go.kr/CSA/template/hwp/csm/2985/2-3-1-1/parsed/content.view.html
- 개인정보 제3자 제공 해설(찾기쉬운 생활법령): https://www.easylaw.go.kr/CSA/template/hwp/csm/1257/2-1-2-7/parsed/content.view.html
- 다크패턴 규제 시행(정책브리핑, 2025-02-10): https://www.korea.kr/news/policyNewsView.do?newsId=148939436
- 다크패턴 규제 기사(법률신문, 2025-02-13): https://www.lawtimes.co.kr/news/articleView.html?idxno=205545
- 다크패턴 Q&A 기사(뉴시스, 2025-02-13): https://www.newsis.com/view/NISX20250213_0003063585
