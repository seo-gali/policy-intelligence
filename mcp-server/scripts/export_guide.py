"""앱 안내서와 실습 파일을 오프라인 HTML로 내보내기."""
import base64
import re
from pathlib import Path
from textwrap import dedent
from urllib.parse import quote

SERVER = Path(__file__).resolve().parents[1]
STATIC = SERVER / "terms_rights_mcp" / "static"
SAMPLES = SERVER / "tests" / "fixtures"


def main() -> None:
    index = STATIC / "index.html"
    original = index.read_text(encoding="utf-8")
    content = original
    for name in ("policy-v1.md", "manual.txt", "policy-v2.md"):
        payload = base64.b64encode((SAMPLES / name).read_bytes()).decode("ascii")
        link = f'<a download="{name}" href="data:text/plain;charset=utf-8;base64,{payload}">'
        content, count = re.subn(f'<a download="{re.escape(name)}"[^>]*>', link, content)
        if count != 1:
            raise ValueError(f"안내서의 예제 링크 확인 필요 · {name}")
    if content != original:
        index.write_text(content, encoding="utf-8")
    article = content.split('<template id="handbook">', 1)[1].split("</template>", 1)[0]
    css = (STATIC / "style.css").read_text(encoding="utf-8").split("/* 사용 안내서 */", 1)[1]
    icon = "data:image/svg+xml," + quote((STATIC / "mark.svg").read_text(encoding="utf-8").strip())
    guide = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Policy Intelligence 사용 안내서</title>
<meta name="description" content="Policy Intelligence의 문서 등록, 규정 대조, 버전 비교, 검토 기록 방법을 설명하는 오프라인 안내서입니다.">
<link rel="icon" href="{icon}">
<style>
body {{margin:0;background:#f6f6fb;color:#203747;font:15px/1.65 "Segoe UI","Malgun Gothic",sans-serif;letter-spacing:-.018em}}
main {{max-width:1090px;margin:auto;padding:clamp(14px,4vw,48px)}}
footer {{display:flex;gap:16px;flex-wrap:wrap;justify-content:space-between;font-size:14px}}
footer a {{color:#4b43c4}}
@media print {{footer {{display:none}}}}
{css.strip()}
</style>
</head>
<body>
<main>
{dedent(article).strip()}
<footer><a href="index.html">프로젝트 소개</a>
<a href="guide-terms-rights.html">기존 약관 도구 안내서</a>
<a href="http://127.0.0.1:8765/" target="_blank" rel="noopener noreferrer">기본 워크스페이스 열기 ↗</a></footer>
</main>
</body>
</html>
"""
    (SERVER.parent / "guide.html").write_text(guide, encoding="utf-8")


if __name__ == "__main__":
    main()
