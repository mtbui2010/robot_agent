"""Draw the figures of docs/explain/13_connect_and_bus.md (English labels only) into img/en/.

Usage: python docs/explain/tools/diagrams_connect_bus.py PATH/TO/block-diagram/scripts
The renderer comes from the `block-diagram` skill; this file only holds the content of the two figures.
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "img" / "en"
# the skill's page colours, fixed here because an image file has no page to take them from
TOKENS = {"--node": "#f2f4f7", "--mute": "#555555", "--fg": "#222222", "--accent": "#1b6fb8",
          "--warn": "#b00020", "--card": "#ffffff"}

# (column titles), {key: (column, row, title, subtitle, kind)}, [(from, to, label)]
FIGURES = {
    "13_bus_layers": (
        ["SKILL", "PORT", "ADAPTER", "WIRE"],
        {"skill": (0, 0, "Skill", "no ROS import", ""),
         "port": (1, 0, "RobotBus", "contract/bus.py\npure Python", "new"),
         "ros": (2, 0, "Ros2Bus", "connect/ros/bus.py", "stop"),
         "rclpy": (3, 0, "rclpy", "real, or the\nFakeRos stub", "stop"),
         "fake": (2, 1, "FakeBus", "connect/fake.py", ""),
         "log": (3, 1, "Call log", "JSON rows", "")},
        [("skill", "port", ""), ("port", "ros", ""), ("ros", "rclpy", ""), ("port", "fake", ""), ("fake", "log", "")]),
    "13_estop_gate": (
        ["1", "2", "3", "4"],
        {"send": (0, 0, "publish()", "any send of\nthe bus", ""),
         "gate": (1, 0, "stop_gate", "passing(where)", "new"),
         "latched": (2, 0, "Latched?", "and not in a\nstop path", "stop"),
         "refused": (3, 0, "BusEstopped", "nothing left\nthe process", "stop"),
         "sent": (3, 1, "Sent", "adapter sends", "")},
        [("send", "gate", ""), ("gate", "latched", ""), ("latched", "refused", "yes"), ("latched", "sent", "no")]),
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
