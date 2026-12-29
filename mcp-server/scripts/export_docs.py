"""README.md, POLICY.md, TERMS.md를 브라우저에서 읽기 좋은 HTML로 내보내기."""
import re
from pathlib import Path
from urllib.parse import quote

import markdown

SERVER = Path(__file__).resolve().parents[1]
ROOT = SERVER.parent
SOURCES = (ROOT / "README.md", SERVER / "POLICY.md", SERVER / "TERMS.md")
STYLE = """
body {margin:0;background:#f6f6fb;color:#1b1d36;font:16px/1.75 "Segoe UI","Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
main {max-width:880px;margin:auto;padding:24px 18px 56px}
nav {font-size:14px}
img {display:block;max-width:100%;height:auto;border:1px solid #e4e5f0;border-radius:12px}
a {color:#4b43c4;text-underline-offset:3px}
h1 {font-size:clamp(25px,5vw,34px);line-height:1.35}
h2 {font-size:22px;margin-top:36px;padding-top:18px;border-top:1px solid #e4e5f0}
table {width:100%;border-collapse:collapse;font-size:14px;background:white}
th,td {border:1px solid #e4e5f0;padding:7px 9px;text-align:left;vertical-align:top}
code {font:.92em Consolas,monospace;background:#eeedfd;border-radius:4px;padding:1px 4px}
pre {background:#211f4d;color:#f1f1ff;border-radius:12px;padding:8px 14px}
pre code {display:block;background:none;padding:0}
pre code span {display:block;white-space:pre-wrap;padding:6px 0 6px 2ch;text-indent:-2ch}
pre code span+span {border-top:1px solid #ffffff24}
code i {font-style:normal;white-space:nowrap;text-indent:0}
blockquote {margin:12px 0;padding:8px 16px;background:#eeedfd;border-radius:10px}
@media (max-width:600px) {
  table,tbody,tr,td {display:block}
  table {border:0;background:none}
  thead {display:none}
  tr {margin:10px 0;padding:8px 12px;background:white;border:1px solid #e4e5f0;border-radius:12px}
  td {border:0;padding:3px 0}
  td::before {content:attr(data-label);display:block;font-size:12px;color:#565b78}
}
"""


def keep_words(line: str) -> str:
    """'-e' 같은 짧은 낱말이 중간에서 꺾이지 않게 합니다."""
    return " ".join(f"<i>{w}</i>" if 0 < len(w) <= 28 else w for w in line.split(" "))


def commands(match: re.Match) -> str:
    """명령마다 줄을 나눕니다."""
    lines = match[1].rstrip("\n").split("\n")
    return "<pre><code>" + "".join(f"<span>{keep_words(line)}\n</span>" for line in lines) + "</code></pre>"


def labelled(match: re.Match) -> str:
    """좁은 화면에서 카드로 보일 때 쓸 열 이름을 칸에 붙입니다."""
    heads = [re.sub(r"<[^>]+>", "", h) for h in re.findall(r"<th[^>]*>(.*?)</th>", match[0], re.S)]

    def row(found: re.Match) -> str:
        names = iter(heads)
        return re.sub(r"<td", lambda _: f'<td data-label="{next(names)}"', found[0])

    return re.sub(r"<tr>.*?</tr>", row, match[0], flags=re.S)


def render(source: Path, icon: str) -> str:
    text = source.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    # HTML판이 있는 문서끼리는 HTML로 잇는다
    body = re.sub(r'href="([^":]*?(?:README|POLICY|TERMS))\.md"', r'href="\1.html"', body)
    body = re.sub(r"(?<!<pre>)<code>([^<]*)</code>", lambda m: f"<code>{keep_words(m[1])}</code>", body)
    body = re.sub(r"<pre><code[^>]*>(.*?)</code></pre>", commands, body, flags=re.S)
    body = re.sub(r"<table>.*?</table>", labelled, body, flags=re.S)
    # 좁은 화면에서는 사진 속 글자가 작으므로 눌러서 원본을 볼 수 있게 한다
    body = re.sub(r'(<img [^>]*src="([^"]+)"[^>]*>)', r'<a href="\2">\1</a>', body)
    title = text.split("\n", 1)[0].lstrip("# ").strip()
    home = "index.html" if source.parent == ROOT else "../index.html"
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{title} 문서입니다.">
<link rel="icon" href="{icon}">
<style>{STYLE}</style>
</head>
<body>
<main>
<nav><a href="{home}">프로젝트 소개</a></nav>
{body}
</main>
</body>
</html>
"""


def main() -> None:
    mark = SERVER / "terms_rights_mcp" / "static" / "mark.svg"
    icon = "data:image/svg+xml," + quote(mark.read_text(encoding="utf-8").strip())
    for source in SOURCES:
        source.with_suffix(".html").write_text(render(source, icon), encoding="utf-8")


if __name__ == "__main__":
    main()
