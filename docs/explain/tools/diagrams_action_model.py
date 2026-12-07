"""Draw the figures of docs/explain/31_action_model.md (English labels only) into img/en/.

Usage: python docs/explain/tools/diagrams_action_model.py PATH/TO/block-diagram/scripts
Same pattern as the other diagrams_*.py of the explanation pages (the renderer comes from the `block-diagram` skill);
this file only holds the content of the two figures here, so it never touches a shared generator.
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "img" / "en"
# the skill's page colours, fixed here because an image file has no page to take them from
TOKENS = {"--node": "#f2f4f7", "--mute": "#555555", "--fg": "#222222", "--accent": "#1b6fb8",
          "--warn": "#b00020", "--card": "#ffffff"}

# (column titles), {key: (column, row, title, subtitle, kind)}, [(from, to, label)]
FIGURES = {
    "31_action_one_source": (
        ["1", "2", "3"],
        {"c": (0, 0, "16 callers", "plan checker, guard,\nmapper, repair ...", ""),
         "f": (1, 0, "action_model.py", "the one door in\nrobot_agent", "new"),
         "e": (2, 0, "embodiplan", "the rules\n(check, apply)", "")},
        [("c", "f", "ask"), ("f", "e", "loads")]),
    "31_action_declared": (
        ["1", "2", "3", "4"],
        {"p": (0, 0, "Pack data", "Fasten: pre\ninspected(?part)", ""),
         "r": (1, 0, "action_rules.py", "reads what the\npack declares", ""),
         "f": (2, 0, "action_model.py", "model findings\n+ pre_ findings", "new"),
         "k": (3, 0, "Plan checker", "refuses Fasten\nwithout Inspect", "stop")},
        [("p", "r", "declares"), ("r", "f", "rules"), ("f", "k", "findings")]),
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
