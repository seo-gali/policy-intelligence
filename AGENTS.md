# Repository Guidelines

## 프로젝트 구조

약관 속 내 권리는 한국어와 영어 약관에서 검토할 조항을 찾아 관련 법 기준과 함께 한 장짜리 초안으로 정리합니다.

- `mcp-server/terms_rights_mcp/`에서 `analyzer.py`는 조항 분리와 키워드 탐지, `laws.py`는 법 기준과 범주 연결을 담당합니다. `cli.py`와 `server.py`는 같은 분석기를 호출합니다. 정책 워크스페이스는 `documents.py`(추출), `rules.py`·`analysis.py`(분석), `workspace.py`(저장), `web.py`·`static/`(화면), `policy_cli.py`로 나뉩니다. 루트의 `index.html`은 프로젝트 소개, `guide.html`, `README.html`, `mcp-server/POLICY.html`, `mcp-server/TERMS.html`은 생성 파일입니다. `docs/images/`의 화면은 `scripts/capture_readme.py`로 찍습니다.
- `mcp-server/tests/`에는 기존 테스트와 두 언어의 샘플 약관이 있습니다.
- `skill/terms-rights/`에는 작업 절차, 법 기준표(`references/laws.md`), 요약 양식(`templates/one-page.md`)이 있습니다. 완성 예시는 `examples/`에서 확인하고, 오프라인 안내서는 브라우저로 `guide.html`을 열어 읽으세요.

## 설치와 실행

Python 3.10 이상을 사용하세요. 저장소 루트에서 `cd mcp-server`로 이동한 뒤 실행합니다. CLI와 기존 테스트는 별도 빌드나 MCP 설치 없이 실행할 수 있습니다.

```powershell
python tests/test_analyzer.py
python -m terms_rights_mcp.cli --app 가상앱 --file tests/sample_ko.txt --out draft.md --json result.json
```

첫 명령은 기존 테스트를 실행합니다. 두 번째 명령은 로컬 약관을 분석해 Markdown 초안과 JSON 결과를 저장합니다. MCP 서버를 실행하려면 가상환경에서 `python -m pip install -e .`로 패키지와 의존성을 설치한 뒤 `python run_server.py`를 실행하세요.

## 코드 스타일과 명명

공백 4칸으로 들여쓰고 함수와 변수에는 `snake_case`, 클래스에는 `PascalCase`, 상수에는 `UPPER_CASE`를 사용하세요. 공개 함수에는 타입 힌트를 작성하고 한글 파일은 UTF-8로 저장하세요. 별도 포매터나 린터 설정은 없습니다.

범주를 추가할 때는 `analyzer.PATTERNS`와 `laws.CATEGORIES`에 같은 키를 사용하고, 연결한 법 기준 ID가 `laws.REFS`에 있는지 확인하세요.

## 테스트와 결과 검토

기존 `unittest` 테스트는 `tests/test_analyzer.py`의 `test_*` 메서드로 구성됩니다. 커버리지 최솟값은 정해져 있지 않습니다. 새 테스트는 실제 사용자 흐름을 검증하는 E2E로만 작성하세요.

위 CLI 명령을 `tests/sample_en.txt`에도 실행하고 언어별로 출력 파일명을 달리해 결과를 보관하세요. 두 초안에서 자동갱신 조항과 법률 자문 안내문을 확인하고 JSON의 `categories_found.auto_renewal` 값이 1 이상인지 검사하세요. 탐지되지 않은 조항이 없다고 단정하거나 조항의 유효성을 판정하지 마세요.

## 커밋과 풀 리퀘스트

`분석기: 영문 자동갱신 탐지 개선`처럼 변경 영역과 내용을 요약하는 제목을 권장합니다.

PR에는 변경 이유, 관련 이슈가 있다면 링크, 실행한 명령과 검증 결과를 적으세요. 탐지 규칙을 바꿨다면 같은 샘플에서 달라진 조항을 보여 주세요. 법 기준을 수정했다면 출처와 확인일을 `laws.py`와 `references/laws.md`에 함께 반영하세요.
