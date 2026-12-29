# Policy Intelligence

**자료 관리 규정은 접속기록을 90일간 보관하라고 하는데, 운영 매뉴얼은 45일 이내에 삭제하라고 합니다.**

부서마다 자기 문서만 읽으면 이런 차이를 놓치기 쉽습니다. Policy Intelligence는 약관, 계약서, 사내 규정, 업무 매뉴얼, 운영 정책을 내 PC에서 대조해 함께 검토할 조항을 찾아 줍니다.

![충돌 분석 화면. 서로 어긋나는 규정을 후보 목록으로 보여 준다](docs/images/conflict.png)

*이 문서의 화면은 앱에 들어 있는 가상 예제로 찍었습니다.*

## 시작하기

Python 3.10 이상이 필요합니다. PowerShell에서 실행합니다.

```powershell
git clone https://github.com/seo-gali/policy-intelligence.git
Set-Location policy-intelligence\mcp-server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\policy.exe serve
```

브라우저에서 <http://127.0.0.1:8765> 를 열고 **예제로 둘러보기**를 누르세요. 문서를 준비하지 않아도 모든 화면을 써 볼 수 있습니다. 다음부터는 `mcp-server` 폴더에서 마지막 명령만 실행합니다.

## 할 수 있는 일

| 화면 | 하는 일 |
|---|---|
| 문서 관리 | PDF, DOCX, TXT, Markdown, HTML 문서를 버전별로 등록 |
| 정책 분석 | 조항마다 주체, 대상, 행위, 기한, 승인 조건을 정리 |
| 충돌 분석 | 한 문서 안에서, 또는 문서 사이에서 어긋나는 규정을 대조 |
| 버전 비교 | 개정 전후의 조항과 달라진 권리·의무를 나란히 표시 |
| 변경 영향 | 개정 때문에 다시 확인할 문서를 추적 |
| 검토 관리 | 담당자의 판단과 이유를 기록하고 보고서로 저장 |

### 근거가 되는 원문을 바로 대조합니다

![충돌 후보 상세 화면. 두 문서의 원문 근거를 함께 보여 준다](docs/images/evidence.png)

### 개정 전후를 나란히 봅니다

![버전 비교 화면. 이전 조항과 이후 조항을 나란히 보여 준다](docs/images/compare.png)

## 알아 둘 점

- **법률 자문이 아닙니다.** 결과는 검토 후보이며, 법적 효력이나 위법성을 확정하지 않습니다.
- **놓치는 조항이 있습니다.** 정해진 문장 규칙으로 찾으므로, 표시되지 않은 조항도 원문에서 확인해야 합니다.
- **문서는 내 PC에 남습니다.** 원문과 검토 기록은 로컬 저장소에 보관합니다. AI 보조 분석은 기본으로 꺼져 있고, 켜도 이 PC에 설치한 모델만 사용합니다.

## 문서

| 알고 싶은 것 | 문서 |
|---|---|
| 정책 명령줄, 분석 방식과 한계, 검증 | [POLICY.md](mcp-server/POLICY.md) |
| 앱 약관을 한 장으로 요약하는 도구, 법 기준 출처 | [TERMS.md](mcp-server/TERMS.md) |
| 코드 구조와 작업 규칙 | [AGENTS.md](AGENTS.md) |
| 화면 사용법과 실습 | 앱의 **사용 안내서** 메뉴, 또는 `guide.html` |

저장소의 HTML 문서(`index.html`, `guide.html`, `guide-terms-rights.html`)는 GitHub에서 코드로 보입니다. 내려받은 폴더에서 브라우저로 여세요.
