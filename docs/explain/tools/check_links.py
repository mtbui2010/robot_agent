"""Check the links of explanation pages: files, line ranges, #anchors and GitHub links.

Usage: python docs/explain/tools/check_links.py PAGE.md [PAGE.md ...]
A GitHub link (https://github.com/OWNER/REPO/blob/main/PATH#L..) is checked, without network,
against `origin/main` of the repo REPO that sits next to this one, as of the last fetch:
the file must exist there and the linked lines must be the same as in the local `main`.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # this repo; its siblings are in ROOT.parent
GITHUB = re.compile(r"https://github\.com/[^/]+/([^/]+)/blob/main/([^#]+)(?:#L(\d+)(?:-L(\d+))?)?$")


def anchor_of(heading):
    """The anchor GitHub gives a heading: lower case, punctuation dropped, spaces to dashes."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def git_show(repo, ref, path):
    """The lines of `path` at `ref`, or None when that file (or ref) does not exist."""
    done = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{path}"],
                          capture_output=True, text=True)
    return done.stdout.splitlines() if done.returncode == 0 else None


def check_github(link):
    """'' when the link would resolve and point at the same lines, else the reason."""
    repo_name, path, first, last = GITHUB.match(link).groups()
    repo = ROOT if repo_name == ROOT.name else ROOT.parent / repo_name
    remote = git_show(repo, "origin/main", path)
    if remote is None:
        return "not on origin/main"
    if first is None:
        return ""
    low, high = int(first), int(last or first)
    local = git_show(repo, "main", path) or []
    if remote[low - 1:high] != local[low - 1:high] or high > len(remote):
        return "on origin/main, but those lines differ from local main"
    return ""


def check_relative(page, link):
    """'' when the relative link (and its line range or anchor) exists, else the reason."""
    target, _, mark = link.partition("#")
    path = (page.parent / target).resolve() if target else page
    if not path.exists():
        return "file missing"
    if re.fullmatch(r"L\d+(-L\d+)?", mark):
        last = int(re.findall(r"\d+", mark)[-1])
        return "" if last <= len(path.read_text().splitlines()) else "lines past the end"
    if mark:
        headings = re.findall(r"^#+ (.*)$", path.read_text(), re.M)
        return "" if mark in {anchor_of(h) for h in headings} else "no such heading"
    return ""


def main(pages):
    """Print every bad link; exit 1 when there is one."""
    bad = total = 0
    for name in pages:
        page = Path(name).resolve()
        for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text()):
            total += 1
            if GITHUB.match(link):
                why = check_github(link)
            else:
                why = "" if link.startswith("http") else check_relative(page, link)
            if why:
                bad += 1
                print(f"{page.name}: {link}: {why}")
    print(f"{total} links checked, {bad} bad")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
