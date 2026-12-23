"""Check every embedded code range of the pages: the file exists, the range is inside it, and the title says the same range.

An embed looks like:
    ```python linenums="15" title="robot_agent/contract/types.py, lines 15-33"
    --8<-- "robot_agent/robot_agent/contract/types.py:15:33"
    ```
Usage: python3 check_refs.py DOCS_DIR   (run from the site folder; the repositories are one level up)
Exit 1 when any embed is broken, so `make ci` fails when a source file shrank or moved.
"""
import os
import re
import sys
from pathlib import Path

REPOS = Path(os.environ.get("REPOS_DIR", "../.."))  # the folder that holds every repository (same as base_path in mkdocs.yml)
EMBED = re.compile(r'(?P<fence>^[ \t]*```[^\n]*\n)?[ \t]*--8<-- "(?P<path>[^":]+):(?P<a>\d+):(?P<b>\d+)"', re.M)
TITLE_RANGE = re.compile(r"lines (\d+)-(\d+)")


def check_page(page: Path) -> list[str]:
    """Problems of one page, as readable strings."""
    problems = []
    text = page.read_text(encoding="utf-8")
    for match in EMBED.finditer(text):
        path, start, end = match["path"], int(match["a"]), int(match["b"])
        source = REPOS / path
        if not source.is_file():
            problems.append(f"{page}: {path} does not exist")
            continue
        total = len(source.read_text(encoding="utf-8", errors="replace").splitlines())
        if not 1 <= start <= end <= total:
            problems.append(f"{page}: {path}:{start}:{end} is outside the file ({total} lines)")
        title = TITLE_RANGE.search(match["fence"] or "")
        if title and (int(title[1]), int(title[2])) != (start, end):
            problems.append(f"{page}: title says lines {title[1]}-{title[2]} but the embed is {start}-{end}")
    return problems


IDEA_REF = re.compile(r"`([^`\s]+)`:(\d+)|\bline (\d+)")
EMBED_RANGE = re.compile(r'--8<-- "[^":]+:(\d+):(\d+)"')


def check_idea_covered(page: Path) -> list[str]:
    """Every `name`:LINE (or 'line N') in an Idea tab must lie inside an embed of the Real code tab of the same section."""
    problems = []
    text = page.read_text(encoding="utf-8")
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        heading = section.splitlines()[0]
        idea = re.search(r'=== "Idea"\n(.*?)(?=^=== "Real code")', section, re.S | re.M)
        code = re.search(r'=== "Real code"\n(.*)', section, re.S)
        if not idea or not code:
            continue
        ranges = [(int(a), int(b)) for a, b in EMBED_RANGE.findall(code.group(1))]
        for match in IDEA_REF.finditer(idea.group(1)):
            line = int(match.group(2) or match.group(3))
            if not any(a <= line <= b for a, b in ranges):
                what = match.group(0)
                problems.append(f"{page}: section '{heading}': the Idea tab names {what} but no Real code embed covers line {line}")
    return problems


SVG_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\.svg\)")


def check_idea_has_picture(page: Path) -> list[str]:
    """Every Idea tab shows a diagram (svg) or says why not: <!-- no-diagram: reason -->."""
    problems = []
    text = page.read_text(encoding="utf-8")
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        heading = section.splitlines()[0]
        idea = re.search(r'=== "Idea"\n(.*?)(?=^=== "Real code")', section, re.S | re.M)
        if not idea:
            continue
        has_svg = SVG_IMAGE.search(idea.group(1))
        has_reason = re.search(r"<!-- no-diagram: \S", idea.group(1))
        if not has_svg and not has_reason:
            problems.append(f"{page}: section '{heading}': the Idea tab has no diagram and no '<!-- no-diagram: reason -->'")
    return problems


CODE_PAGE_DIRS = ("60-demos", "70-how-to")  # pages whose every section must show real code
NO_CODE_SECTIONS = ("Sources and status", "Check yourself")  # sections that never need code


def check_has_real_code(page: Path) -> list[str]:
    """In demo and how-to pages every section has a Real code tab, or says why not: <!-- no-code: reason -->."""
    if page.parent.name not in CODE_PAGE_DIRS:
        return []
    problems = []
    text = page.read_text(encoding="utf-8")
    for section in re.split(r"^## ", text, flags=re.M)[1:]:
        heading = section.splitlines()[0]
        if heading.startswith(NO_CODE_SECTIONS):
            continue
        has_tab = re.search(r'^=== "Real code"', section, re.M)
        has_reason = re.search(r"<!-- no-code: \S", section)
        if not has_tab and not has_reason:
            problems.append(f"{page}: section '{heading}': no 'Real code' tab and no '<!-- no-code: reason -->'")
    return problems


CONFIG_SUFFIXES = (".yaml", ".yml", ".json", ".toml", ".env.example")  # files that belong in a Config tab


def check_config_tab(page: Path) -> list[str]:
    """Every embed in a `=== "Config"` tab is a config file (yaml, json, toml, .env.example), not source code."""
    problems = []
    text = page.read_text(encoding="utf-8")
    for tab in re.finditer(r'^=== "Config"\n(.*?)(?=^=== |^## |\Z)', text, re.S | re.M):
        for match in EMBED.finditer(tab.group(1)):
            if not match["path"].endswith(CONFIG_SUFFIXES):
                problems.append(f"{page}: Config tab embeds {match['path']}, which is not a config file ({', '.join(CONFIG_SUFFIXES)})")
    return problems


def main() -> int:
    docs = Path(sys.argv[1])
    pages = sorted(docs.rglob("*.md"))
    checks = (check_page, check_idea_covered, check_idea_has_picture, check_has_real_code, check_config_tab)
    problems = [problem for page in pages for check in checks for problem in check(page)]
    embeds = sum(len(EMBED.findall(page.read_text(encoding="utf-8"))) for page in pages)
    for problem in problems:
        print("BROKEN", problem)
    print(f"check_refs: {embeds} embedded ranges in {len(pages)} pages, {len(problems)} problems")
    return 1 if problems else 0


sys.exit(main())
