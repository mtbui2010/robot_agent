"""Draw the figures of docs/explain/11_run_manager.md (English labels only) into img/en/.

Usage: python docs/explain/tools/diagrams_run_manager.py PATH/TO/block-diagram/scripts
Same pattern as diagrams_safety.py (robot_body): the renderer comes from the `block-diagram` skill;
this file only holds the content of the figures.
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "img" / "en"
# the skill's page colours, fixed here because an image file has no page to take them from
TOKENS = {"--node": "#f2f4f7", "--mute": "#555555", "--fg": "#222222", "--accent": "#1b6fb8",
          "--warn": "#b00020", "--card": "#ffffff"}

# (column titles), {key: (column, row, title, subtitle, kind)}, [(from, to, label)]
FIGURES = {
    # figure 1: one run is one id and one state that only moves forward (or pauses and returns)
    "11_run_states": (
        ["1", "2", "3", "4", "5"],
        {"s": (0, 0, "start()", "new run_id,\nstate running", "new"),
         "r": (1, 0, "running", "steps are\nexecuted", ""),
         "p": (2, 0, "paused", "waits at the\nnext step", ""),
         "c": (3, 0, "cancelling", "robot stopped,\nloop must end", "stop"),
         "d": (4, 0, "done / failed", "outcome and\nRunRecord end", "new")},
        [("s", "r", ""), ("r", "p", ""), ("p", "c", ""), ("c", "d", "")]),
    # figure 2: what the executive does between two steps
    "11_step_boundary": (
        ["1", "2", "3", "4", "5"],
        {"a": (0, 0, "Step ends", "a skill returned", ""),
         "w": (1, 0, "pause_point", "blocks while\npaused", "new"),
         "k": (2, 0, "check_cancel", "raises\nRunCancelled", "stop"),
         "q": (3, 0, "take_pending", "MODIFY / ADD /\nDROP / NEW", ""),
         "n": (4, 0, "Next step", "or finish()", "")},
        [("a", "w", ""), ("w", "k", ""), ("k", "q", ""), ("q", "n", "")]),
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
