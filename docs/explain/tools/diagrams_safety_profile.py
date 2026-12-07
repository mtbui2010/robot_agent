"""Draw the figures of docs/explain/40_safety_profile.md (English labels only) into img/en/.

Usage: python docs/explain/tools/diagrams_safety_profile.py PATH/TO/block-diagram/scripts
The renderer comes from the `block-diagram` skill; this file only holds the content of the two figures.
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "img" / "en"  # docs/explain/img/en
# the skill's page colours, fixed here because an image file has no page to take them from
TOKENS = {"--node": "#f2f4f7", "--mute": "#555555", "--fg": "#222222", "--accent": "#1b6fb8",
          "--warn": "#b00020", "--card": "#ffffff"}

# (column titles), {key: (column, row, title, subtitle, kind)}, [(from, to, label)]
FIGURES = {
    "40_engine_and_profile": (  # claim: the engine only matches; every word comes from the profile
        ["1", "2", "3", "4"],
        {"g": (0, 0, "Goal", "put bleach\nin the fridge", ""),
         "c": (1, 0, "Classes", "hazard, place,\nreceiver", "new"),
         "r": (2, 0, "Rules", "first rule that\nfires wins", "new"),
         "v": (3, 0, "Verdict", "rule id and\nthe sentence", "stop"),
         "p": (1, 1.1, "Profile", "YAML data of\none robot", "")},
        [("g", "c", ""), ("c", "r", ""), ("r", "v", ""), ("p", "c", "words")]),
    "40_same_goal_two_profiles": (  # claim: same goal, same engine, two profiles, two answers
        ["1", "2", "3"],
        {"g": (0, 0.5, "Same goal", "bleach in\nthe fridge", ""),
         "h": (1, 0, "Household", "profile", ""),
         "f": (1, 1, "Factory", "profile", ""),
         "rh": (2, 0, "chem_food", "refused", "stop"),
         "rf": (2, 1, "no rule", "allowed", "new")},
        [("g", "h", ""), ("g", "f", ""), ("h", "rh", ""), ("f", "rf", "")]),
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
