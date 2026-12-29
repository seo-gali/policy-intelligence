# Policy Intelligence 사용 및 검증 안내

모든 명령은 `mcp-server`에서 실행합니다. 최초 설치는 [루트 안내](../README.md)를 참고하세요. 기존 `terms-rights`, `terms-rights-mcp`, `run_server.py`도 계속 사용할 수 있습니다.

## 어떤 상황에 사용하나요?

부서마다 문서를 따로 관리하면 상위 규정의 개정이 현장의 절차나 고객과의 약속에 반영되지 않을 수 있습니다. 담당자는 문서 한 개의 누락 가능성, 여러 문서 사이의 충돌 가능성, 개정 때문에 다시 검토해야 할 업무를 구분해서 확인할 수 있습니다.

| 담당 업무 | 비교할 자료 | 검토할 질문 |
|---|---|---|
| 계약 관리 | 고객 계약과 사고 대응 매뉴얼 | 통지 시한의 시작점과 수신자가 같은가? |
| 정보보호 | 반출 규정과 자료 처리 절차 | 팀장 사전 승인이라는 예외 조건이 현장에 반영되었는가? |
| 고객 지원 | 개정 약관과 열람 신청 안내 | 변경된 권리가 기존 회원에게도 적용되는가? |

[앱 첫 사용 안내](http://127.0.0.1:8765/#guide-start) 또는 [오프라인 안내서](../guide.html)에서 가상 문서를 내려받아 검토 과정을 연습하세요. 빈 저장소에서는 **가상 문서로 시작하기**, 작업 중에는 **화면 도움말**을 누릅니다. 앱에서 안내서를 열어도 선택한 문서와 비교 기준은 유지됩니다.

## 문서 등록과 검토

1. `.\.venv\Scripts\policy.exe serve`를 실행하고 [문서 관리](http://127.0.0.1:8765/)를 엽니다. 파일을 끌어 놓거나 **문서 등록**을 누릅니다. 문서명, 유형, 버전, 시행일을 입력합니다. 출처를 생략하면 파일명을 씁니다. 상위 규정은 먼저 등록하세요.
2. **정책 분석**에서 원문, 추출된 주체·대상·기한·승인 조건과 판별 표현을 대조합니다. 위험 표시를 누르면 검토 이유와 근거가 열립니다. 약관 키워드에는 기존 법 기준표의 출처, 기록된 확인일과 관할이 연결됩니다. 현행성이나 개별 적용 여부는 별도 확인이 필요합니다.
3. **충돌 분석**에서 내부·문서 간·상하위 관계를 필터링합니다. 선택한 한 버전과 나머지 문서별 최신 버전(시행일 기준)을 대조합니다. **마지막 등록본은 시행일로 결정한 현행본과 다를 수 있습니다.** 상하위 관계는 등록자가 지정하며 문서 유형으로 추측하지 않습니다.
4. **등록 이력 → 새 버전 등록**에서 개정본을 추가합니다. 같은 이름은 같은 문서입니다. 문서명과 버전의 조합은 중복 등록할 수 없습니다. 다른 문서에 같은 제목을 사용하려면 부서명 등을 더해 구분하세요.
5. **버전 비교**에서 선택본보다 시행일이 앞선 버전을 기준으로 고릅니다. **변경 영향**은 해당 두 버전의 변경과 연관된 다른 문서의 업무를 표시합니다. 원문 인용을 누르면 조항 전체를 볼 수 있습니다.
6. **검토 관리**에서 후보를 선택하고 담당자와 이유를 적어 검토 중·확정·기각을 기록합니다. 이전 판단은 이력에 남습니다. 확정은 조직의 검토 결과입니다. 담당자 이름은 직접 입력하며 신원 인증 기능은 없습니다.
7. **보고서 내보내기**에서 Markdown 또는 JSON을 받습니다. Markdown은 분석 범위, 선택본의 규범과 변경, 검토 항목별 인용·판단, 법 기준을 포함합니다. JSON은 선택 문서의 추출문, 모든 등록 메타데이터와 과거 검토 근거도 포함합니다. 외부 공유 전에 내용을 확인하세요.

## 가상 데이터로 재현

처음 사용할 별도 DB 경로를 지정합니다. 예제는 실제 기업 약관이나 법률 판단을 포함하지 않습니다. 이미 실행한 경우에는 다른 DB 이름을 사용하거나 마지막 명령으로 저장된 결과를 여세요.

```powershell
$policy = ".\.venv\Scripts\policy.exe"
$db = ".policy-intelligence\demo.sqlite3"
& $policy --db $db add --file tests/fixtures/policy-v1.md --title "자료 관리 규정" --kind "사내 규정" --version v1 --effective 2026-01-01
& $policy --db $db add --file tests/fixtures/manual.txt --title "자료 매뉴얼" --kind "업무 매뉴얼" --version v1 --effective 2026-01-10 --parent "자료 관리 규정"
& $policy --db $db add --file tests/fixtures/policy-v2.md --title "자료 관리 규정" --kind "사내 규정" --version v2 --effective 2026-02-01
& $policy --db $db view --doc 3 --base 1 --out demo.json
& $policy --db $db report --doc 3 --base 1 --out demo.md
& $policy --db $db serve --port 8766
```

[예제 저장소](http://127.0.0.1:8766/)에서 30일에서 90일로 바뀐 보관 기한과 45일 내 삭제 의무를 비교합니다. 제3조의 예외, 제4조 삭제, 제5조 열람 권리 변경, 제6조의 모호한 기한도 확인합니다.

- 파일 대신 `add --url`에 직접 지정한 HTTP(S) 주소로 HTML·TXT·PDF를 수집할 수 있습니다. 응답 원본과 최종 URL을 보존합니다. 신뢰하는 공개 주소만 사용하세요. 로그인·스크립트 렌더링은 지원하지 않습니다.
- 검토 기록 예시는 `& $policy --db $db review --doc 3 --base 1 --id <후보ID> --status 확정 --reviewer 검토팀 --note "동일 기산일 확인"`입니다. 후보 ID는 JSON의 `findings[].id`를 사용합니다. 내보내기는 기존 파일을 덮어쓰지 않습니다.
- MCP의 `analyze_policy`는 `text`, 선택적 `previous_text`, `related_text`, `title`, `related_title`, `subordinate`를 받습니다. 입력만 처리하고 DB를 읽거나 쓰지 않습니다. MCP 클라이언트의 외부 전송 정책도 확인하세요.

## 분석 방식과 경계

[시스템 구성도](../guide.html#guide-arch) · [분석 흐름도](../guide.html#guide-flow)

웹 화면과 정책 CLI는 같은 DB 경로를 지정하면 원본과 판단 이력을 공유합니다. 등록 시 문서를 읽어 조항과 위치를 저장합니다. 분석 화면을 열 때 선택한 버전으로 후보를 계산하고, 검토 결과를 저장할 때 그 시점의 후보와 인용을 함께 보관합니다. MCP의 `analyze_policy`는 별도 입력으로 동작합니다.

| 방식 | 근거와 한계 |
|---|---|
| 키워드 | 기존 한·영 약관 패턴과 모호한 표현의 일치 문구입니다. 인용이나 부정에 의한 오탐이 가능합니다. |
| 구조 규칙 | 문장 안의 규범 표현, 주체·행위·대상과 조건을 대조합니다. 명시적 예외와 일반 규정의 차이는 같은 문서에서 자동 충돌로 보지 않습니다. 보관·삭제 기간은 동일 단위와 주체·대상이 식별된 경우에만 비교합니다. 기산일과 위임 관계는 사람이 확인해야 합니다. |
| 버전 및 영향 | 동일 본문을 우선 연결한 뒤 조항 번호나 제목으로 대응합니다. 공통 행위·대상 또는 문서명과 조항 번호의 직접 참조를 찾습니다. 재번호 부여, 문단 분할·병합, 동의어를 놓칠 수 있습니다. |
| 로컬 LLM | 선택한 버전의 조항을 분류합니다. 허용된 다섯 분류와 원문에 실제 존재하는 인용만 받습니다. 인용 일치는 해석의 정확성을 보장하지 않습니다. |

LLM은 기본 비활성입니다. 로컬에서 관리하는 Ollama의 설치된 텍스트 생성 모델만 사용합니다. `$env:POLICY_MODEL="모델명:태그"`를 설정해 서버를 시작하고 **정책 분석**에서 별도 실행하거나 `& $policy --db $db llm --doc 3 --model "모델명:태그"`를 사용하세요. 자동 다운로드나 클라우드 대체 호출은 없습니다. 연결은 `127.0.0.1:11434`에 고정됩니다. 로컬 서비스의 설정과 데이터 처리 정책은 운영자가 확인하세요. 한 번에 6,000자·80조항 이하를 지원합니다.

## 저장과 제약

- SQLite 기본 경로는 실행 폴더와 무관하게 `mcp-server/.policy-intelligence/workspace.sqlite3`입니다(패키지로 설치했다면 사용자 홈 아래). 서버를 시작하면 사용 중인 경로를 출력합니다. `--db` 또는 `POLICY_DB`로 변경할 수 있습니다. 원본 바이트, SHA-256, 추출문, 규칙 추출 결과와 이력을 저장합니다. 단일 사용자 로컬 용도이며 자체 DB 암호화, 역할별 권한 및 감사 서명 기능은 없습니다. 접근 제한된 폴더를 사용하세요.
- 파일당 5,000,000바이트, 추출문 30만 자, 1,500조항까지 지원합니다. PDF는 비암호화 텍스트 기반 250쪽 이하, DOCX는 본문과 표의 문단을 읽습니다. OCR, 머리글, 각주, 복잡한 다단 레이아웃은 원본과 대조하세요. TXT·Markdown은 행, HTML은 추출문 행을 표시합니다. 문자 위치는 정규화된 추출문에서 0부터 세고 끝은 제외합니다.
- 충돌은 20만 쌍 또는 후보 1,500건, 영향은 후보 1,000건을 넘으면 경고합니다. 원문에 없는 사항의 부재, 법적 유효성, 위법성을 자동 확정하지 않습니다.

## 검증

Chrome이 설치된 환경에서 다음을 실행합니다. 다른 Playwright 브라우저 채널은 `BROWSER_CHANNEL`로 선택할 수 있습니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[e2e]"
.\.venv\Scripts\python.exe tests/test_analyzer.py
.\.venv\Scripts\python.exe tests/e2e_interfaces.py
.\.venv\Scripts\python.exe tests/e2e_workspace.py
.\.venv\Scripts\python.exe tests/e2e_mobile.py
.\.venv\Scripts\python.exe tests/e2e_fixes.py
.\.venv\Scripts\python.exe tests/e2e_stress.py
```

`e2e_mobile.py`는 320·390·1366px 화면과 루트의 HTML 문서를 확인하며 `BROWSER_ENGINE`에 `firefox`나 `webkit`을 지정할 수 있습니다. `e2e_stress.py`는 동시 요청, 비정상 입력, 큰 입력을 확인합니다.

각 E2E는 `build/` 아래에 독립된 결과 폴더를 만듭니다. 인터페이스 검증은 로컬 HTTP 예제와 MCP 표준 입출력을 사용합니다. 브라우저 검증은 PDF와 DOCX 생성, 5개 형식 등록, 원본 바이트 대조, 후보 인용 위치 확인, 검토 저장과 보고서 다운로드를 수행합니다. 실행 결과는 `checks.txt`, `review.md`, `view.json`, `mcp.json`과 서버 로그로 확인합니다.

## 안내서 갱신

`README.md`나 이 문서를 고쳤다면 `.\.venv\Scripts\python.exe -m pip install -e ".[docs]"` 후 `.\.venv\Scripts\python.exe scripts/export_docs.py`로 `README.html`과 `POLICY.html`을 다시 만드세요.

사용 안내서의 본문은 `terms_rights_mcp/static/index.html`의 `template#handbook`에 있습니다. 이 본문, `style.css`의 사용 안내서 영역 또는 `tests/fixtures/`의 실습 문서를 수정했다면 `.\.venv\Scripts\python.exe scripts/export_guide.py`를 실행하세요. 앱의 다운로드 링크와 루트의 단일 파일 `guide.html`이 갱신됩니다. 기존 [약관 도구 원본 안내서](../guide-terms-rights.html)는 별도로 유지합니다.
