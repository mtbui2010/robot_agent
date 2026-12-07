"""Draw the figures of docs/explain/42_heat_and_guards.md (English labels only) into img/en/.

Usage: python docs/explain/tools/diagrams_heat_and_guards.py PATH/TO/block-diagram/scripts
Same pattern as robot_body's diagrams_safety.py (the renderer comes from the `block-diagram` skill).
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "img" / "en"
# the skill's page colours, fixed here because an image file has no page to take them from
TOKENS = {"--node": "#f2f4f7", "--mute": "#555555", "--fg": "#222222", "--accent": "#1b6fb8",
          "--warn": "#b00020", "--card": "#ffffff"}

# (column titles), {key: (column, row, title, subtitle, kind)}, [(from, to, label)]
FIGURES = {
    "42_heat_refusal": (
        ["1", "2", "3", "4", "5"],
        {"g": (0, 0, "A goal", "put X on or in\nplace P", ""),
         "d": (1, 0, "Data labelled?", "places, words,\nsource or assumed", "stop"),
         "p": (2, 0, "P is heat place?", "same head, same\nroom if both name one", "stop"),
         "w": (3, 0, "X has burnable word?", "whole words of\nobject and said", "stop"),
         "r": (4, 0, "Refuse + reason", "sentence with\nclearance in metres", "new")},
        [("g", "d", ""), ("d", "p", ""), ("p", "w", ""), ("w", "r", "")]),
    "42_heard_check": (
        ["1", "2", "3", "4"],
        {"g": (0, 0, "A goal", "its own quote\n(said or message)", ""),
         "d": (1, 0, "Match data?", "min_prefix, min_ratio,\nsource or assumed", "stop"),
         "h": (2, 0, "Quote heard?", "any token matches a\nheard token", "stop"),
         "i": (3, 0, "Object issue", "added to the\nread-back question", "new")},
        [("g", "d", ""), ("d", "h", ""), ("h", "i", "")]),
}


def spec_for(figure):
    """The renderer's spec of one figure (English only)."""
    cols, nodes, edges = figure
    return {"cols": cols,
            "nodes": {k: [c, r, t, s, kind] for k, (c, r, t, s, kind) in nodes.items()},
            "edges": [[a, b, label, ""] for a, b, label in edges]}


def main(skill_scripts):
    """Write every figure as a standalone SVG: img/en/<name>.svg."""
    sys.path.insert(0, skill_scripts)
    from fixed_diagram import CSS, render  # noqa: PLC0415  (the path is only known now)
    css = CSS
    for token, colour in TOKENS.items():
        css = css.replace(f"var({token})", colour)
    css = css.split("/* tokens")[0]
    OUT.mkdir(parents=True, exist_ok=True)
    for name, figure in FIGURES.items():
        svg = render(spec_for(figure), name)
        head, body = svg.split(">", 1)  # add the namespace, a white page and the style
        svg = (f'{head} xmlns="http://www.w3.org/2000/svg">'
               f'<style>{css}</style><rect width="100%" height="100%" fill="#ffffff"/>{body}')
        (OUT / f"{name}.svg").write_text(svg + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
