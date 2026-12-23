"""Make an inline make-doc-diagram SVG usable as a standalone file shown with an image tag.

The inline form needs the page's CSS and color tokens. This adds the xmlns, the stylesheet from
fixed_diagram.py --css and fixed light-theme values for the tokens, so the file looks the same everywhere.
Usage: python3 standalone.py FIXED_DIAGRAM_SCRIPT < inline.svg > standalone.svg
"""
import subprocess
import sys

# light-theme values; written into the rules directly, because some renderers do not read var()
COLORS = {"node": "#eef2f7", "mute": "#5d6b82", "fg": "#14213d", "accent": "#0f7b8a",
          "warn": "#c8601a", "card": "#ffffff"}
TOKENS = "svg.fd{background:#ffffff}"


def main() -> None:
    css = subprocess.run([sys.executable, sys.argv[1], "--css"], check=True, capture_output=True, text=True).stdout
    for name, value in COLORS.items():  # var(--node) becomes #eef2f7 and so on
        css = css.replace(f"var(--{name})", value)
    svg = sys.stdin.read().strip()
    head, rest = svg.split(">", 1)  # the opening <svg ...> tag, then the body
    if "xmlns=" not in head:  # a standalone file needs the namespace
        head += ' xmlns="http://www.w3.org/2000/svg"'
    sys.stdout.write(f"{head}><style>{TOKENS}\n{css}</style>{rest}\n")


main()
