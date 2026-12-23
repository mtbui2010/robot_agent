"""Copy the embedded code lines of the pages into website/snapshot/, so the site builds from robot_agent alone.

A page embeds real source with `--8<-- "repo/path/file.py:START:END"`. This tool finds every such embed, and writes
snapshot/repo/path/file.py holding ONLY the embedded lines, each at its original line number (other lines are empty).
So line numbers stay true, and nothing outside the embedded ranges is published.

Usage (run from the website/ folder; the other repositories sit one level above robot_agent):
    python3 tools/snapshot.py            write the snapshot from the repositories on this computer
    python3 tools/snapshot.py --check    list the embedded ranges whose lines differ from the repositories (exit 1 if any)
Environment: REPOS_DIR = folder that holds the repositories (default ../..).
"""
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]  # .../robot_agent/website
SNAPSHOT = SITE / "snapshot"
REPOS = Path(os.environ.get("REPOS_DIR", SITE / "../..")).resolve()
SELF_REPO = SITE.parent  # the checkout this site belongs to (a worktree is read as itself)
EMBED = re.compile(r'--8<-- "(?P<path>[^":]+):(?P<a>\d+):(?P<b>\d+)"')


def embedded_ranges() -> dict[str, list[tuple[int, int]]]:
    """Every embedded path of the pages with its line ranges."""
    ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for page in sorted((SITE / "docs").rglob("*.md")):
        for m in EMBED.finditer(page.read_text(encoding="utf-8")):
            ranges[m["path"]].append((int(m["a"]), int(m["b"])))
    return ranges


def source_file(path: str) -> Path:
    """The real file of an embed path 'repo/rest'; robot_agent is read from this checkout."""
    repo, _, rest = path.partition("/")
    root = SELF_REPO if repo == "robot_agent" else REPOS / repo
    return root / rest


def kept_lines(path: str, spans: list[tuple[int, int]]) -> list[str] | None:
    """The snapshot text of one file: embedded lines at their line numbers, others empty; None if the source is missing."""
    source = source_file(path)
    if not source.is_file():
        return None
    lines = source.read_text(encoding="utf-8", errors="replace").splitlines()
    last = max(b for _, b in spans)
    out = [""] * min(last, len(lines))
    for a, b in spans:
        for n in range(a, min(b, len(lines)) + 1):
            out[n - 1] = lines[n - 1]
    return out


def repo_commit(repo: str) -> str:
    """Short commit of a repository, or 'unknown'."""
    root = SELF_REPO if repo == "robot_agent" else REPOS / repo
    try:
        return subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def write_snapshot(ranges: dict[str, list[tuple[int, int]]]) -> int:
    """Write the snapshot; returns the number of missing source files."""
    missing = 0
    wanted = set()
    for path, spans in sorted(ranges.items()):
        lines = kept_lines(path, spans)
        if lines is None:
            print(f"MISSING source: {path}")
            missing += 1
            continue
        target = SNAPSHOT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        wanted.add(target)
    for old in SNAPSHOT.rglob("*"):  # drop files no page embeds any more
        if old.is_file() and old not in wanted and old.name != "MANIFEST.json":
            old.unlink()
    repos = sorted({p.split("/")[0] for p in ranges})
    manifest = {"made": date.today().isoformat(), "commits": {r: repo_commit(r) for r in repos}, "files": len(wanted)}
    (SNAPSHOT / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(f"snapshot: {len(wanted)} files from {len(repos)} repositories, {missing} missing")
    return missing


def check_snapshot(ranges: dict[str, list[tuple[int, int]]]) -> int:
    """Print every file whose embedded lines differ from the repositories; returns how many."""
    stale = 0
    for path, spans in sorted(ranges.items()):
        wanted = kept_lines(path, spans)
        have = SNAPSHOT / path
        if wanted is None:
            print(f"GONE   {path} (source missing)")
            stale += 1
        elif not have.is_file() or have.read_text(encoding="utf-8").splitlines() != wanted:
            print(f"STALE  {path}")
            stale += 1
    stale += report_ignored()
    print(f"snapshot check: {stale} problems in {len(ranges)} files")
    return stale


def report_ignored() -> int:
    """Print snapshot files that .gitignore would keep out of a commit (CI would then lack them); returns how many."""
    files = [str(p.relative_to(SITE)) for p in SNAPSHOT.rglob("*") if p.is_file()]
    done = subprocess.run(["git", "-C", str(SITE), "check-ignore", "--no-index", *files], capture_output=True, text=True)
    ignored = done.stdout.split()
    for name in ignored:
        print(f"IGNORED by git (would be missing on GitHub): {name}")
    return len(ignored)


def main() -> int:
    ranges = embedded_ranges()
    if "--check" in sys.argv:
        return 1 if check_snapshot(ranges) else 0
    return 1 if write_snapshot(ranges) else 0


if __name__ == "__main__":
    sys.exit(main())
