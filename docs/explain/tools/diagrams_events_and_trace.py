"""Draw the figures of docs/explain/15_events_and_trace.md (English labels only) into img/en/.

Usage: python docs/explain/tools/diagrams_events_and_trace.py PATH/TO/block-diagram/scripts
Same pattern as robot_body's diagrams_safety.py: the renderer comes from the `block-diagram` skill.
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "img" / "en"
# the skill's page colours, fixed here because an image file has no page to take them from
TOKENS = {"--node": "#f2f4f7", "--mute": "#555555", "--fg": "#222222", "--accent": "#1b6fb8",
          "--warn": "#b00020", "--card": "#ffffff"}

# (column titles), {key: (column, row, title, subtitle, kind)}, [(from, to, label)]
FIGURES = {
    "15_record_replay": (
        ["1", "2", "3", "4", "5"],
        {"r": (0, 0, "Run", "loop on a robot\nand an LLM", "stop"),
         "e": (1, 0, "Events", "Run.publish\nstamps run_id", "stop"),
         "f": (2, 0, "record.jsonl", "one row per event,\nLLM call, skill", "new"),
         "p": (3, 0, "Replay", "fake robot and\nLLM from the rows", "stop"),
         "d": (4, 0, "Diff", "same events,\nsame skills?", "stop")},
        [("r", "e", ""), ("e", "f", ""), ("f", "p", ""), ("p", "d", "")]),
    "15_event_readers": (
        ["1", "2", "3"],
        {"p": (0, 0, "Run.publish", "one event,\none run_id", "stop"),
         "w": (1, 0, "Readers", "record, /ws/events,\ntrace option", "new"),
         "o": (2, 0, "Nothing changes", "a reader never\nstarts or stops a run", "stop")},
        [("p", "w", ""), ("w", "o", "")]),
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
