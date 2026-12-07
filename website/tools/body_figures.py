#!/usr/bin/env python3
"""The shared "robot as a body" figures: every repo's website draws them from this one file.

Usage:  python3 body_figures.py body|modes|ladder [--here NODE[,NODE]] [--hub URL] [--code] > figure.html
        python3 body_figures.py part:brain|part:nerves|...    (the small figure of one part: `<figure class="part-fig">`)
        python3 body_figures.py --css                (stylesheet of the block-diagram skill)
--here  highlights the block(s) of the repo whose site shows the figure.
--hub   base URL of the page that explains the blocks; empty (the default) = anchors on the same page.
--code  adds a </> badge to each block that has code (full GitHub URLs pinned to a commit, see CODE); off by default.
Needs the block-diagram script: next to the repos, or its folder in $BLOCK_DIAGRAM_DIR.
"""
import argparse
import copy
import os
import sys
from pathlib import Path

_SKILL = os.environ.get("BLOCK_DIAGRAM_DIR") or (
    Path(__file__).resolve().parents[3] / "claude-kit/plugins/kit-dev/skills/block-diagram/scripts")
sys.path.insert(0, str(_SKILL))
from fixed_diagram import CSS, render  # noqa: E402  (the path is set just above)

HUB_URL = "https://mtbui2010.github.io/robot_agent/start/body/"  # what other sites pass to --hub

_GH = "https://github.com/mtbui2010/"
# repo -> commit of origin/main the code links were checked against
PINS = {"robot_agent": "c38f6b3", "robotapp": "fb9501f", "kcare_robot": "4d8c55c",
        "robot_body": "5e851f2", "robot_teleop": "dbbc448", "vlaserve": "8e235ba"}


def _code(repo, path, lines):
    """Permalink of `lines` ("L3-L9") of `path` in `repo`, at the pinned commit."""
    return f"{_GH}{repo}/blob/{PINS[repo]}/{path}#{lines}"


_LOOP = "robot_agent/core/planning/assist_loop.py"
_STEP = "robot_agent/core/planning/phases/execute.py"
# figure -> block id -> code behind the block; a block with no single piece of code (a person) has none
CODE = {
    "body": {
        "senses": _code("robotapp", "frontend/lib/api.ts", "L860-L862"),
        "brain": _code("robot_agent", _LOOP, "L386-L392"),
        "understanding": _code("robot_agent", "robot_agent/core/planning/backends/pyplanner_sage.py", "L222-L223"),
        "nerves": _code("robot_agent", "robot_agent/connect/ros/node.py", "L301-L320"),
        "skills": _code("kcare_robot", "kcare_robot/configs/skills_config.py", "L6-L40"),
        "vla": _code("kcare_robot", "kcare_robot/skills/pi05_act.py", "L19-L22"),
        "body": _code("robot_body", "robot_body/backend/hardware.py", "L105-L131"),
        "eyes": _code("kcare_robot", "kcare_robot/skills/_recognition_helpers.py", "L52-L71"),
    },
    "modes": {
        "p_ask": _code("robotapp", "frontend/components/AgentPanel.tsx", "L219"),
        "p_act": _code("robot_agent", "robot_agent/api/agent.py", "L484-L486"),
        "a_ask": _code("robot_agent", "robot_agent/core/unified_agent.py", "L389-L410"),
        "a_think": _code("robot_agent", _LOOP, "L386-L389"),
        "a_act": _code("robot_agent", _STEP, "L258-L265"),
        "a_see": _code("robot_agent", _STEP, "L273-L277"),
        "a_fix": _code("robot_agent", _STEP, "L278-L280"),
    },
    "ladder": {
        "teach": _code("robot_teleop", "robot_teleop/servo_teleop.py", "L1-L11"),
        "record": _code("robot_teleop", "robot_teleop/recorder.py", "L1-L9"),
        "train": _code("robot_agent", "Makefile", "L103-L109"),
        "serve": _code("vlaserve", "vlaserve/server.py", "L190-L197"),
        "skill": _code("kcare_robot", "kcare_robot/skills/vla_stack.py", "L254-L256"),
    },
}


def _node(col, row, title, sub, anchor):
    """One block that jumps to the section `anchor` of the hub page."""
    return [col, row, title, sub, "", {"href": f"#{anchor}"}]


FIGURES = {
    # The whole body: who talks, who decides, how orders travel, what is done, what carries it out.
    "body": {
        "title": "The robot as a body",
        "cols": ["SENSES", "BRAIN", "NERVES", "SKILLS", "BODY"],
        "nodes": {
            "senses": _node(0, 0, "Senses, voice", "robotapp\ntalks to people", "senses"),
            "brain": _node(1, 0, "Brain", "robot_agent\ncommands", "brain"),
            "understanding": _node(1, 1.4, "Understanding", "embodiplan\nvision, language,\nspeech servers",
                                   "understanding"),
            "nerves": _node(2, 0, "Nerves", "robot_agent\nbus, connections", "nerves"),
            "skills": _node(3, 0, "Skills", "kcare_robot\naiworker_robot", "skills"),
            "vla": _node(3, 1.4, "VLA skill", "vlaserve\npractised motion", "vla"),
            "body": _node(4, 0, "Body frame", "robot_body\nlimits, reflexes", "body"),
            "eyes": _node(4, 1.4, "Eyes", "cameras and\nsensors", "eyes"),
        },
        "edges": [["senses", "brain", "asks", ""], ["brain", "understanding", "consults", ""],
                  ["brain", "nerves", "send", ""], ["nerves", "skills", "run", ""],
                  ["skills", "vla", "uses", ""], ["skills", "body", "sim", "dash"], ["body", "eyes", "has", ""]],
    },
    # Two ways to command: a person picks each step, or the brain runs the loop.
    "modes": {
        "title": "Two ways to command the robot",
        "cols": ["ASK", "DECIDE", "ACT", "OBSERVE", "CORRECT"],
        "nodes": {
            "p_ask": _node(0, 0, "Step by step", "a person picks\none skill", "mode-step"),
            "p_act": _node(2, 0, "Run it", "that skill only", "mode-step"),
            "p_see": _node(3, 0, "Person looks", "and picks the\nnext step", "mode-step"),
            "a_ask": _node(0, 1.3, "Autonomous", "a person says\nthe goal", "mode-auto"),
            "a_think": _node(1, 1.3, "Reason", "understand, plan,\ncheck", "mode-auto"),
            "a_act": _node(2, 1.3, "Act", "one step\nat a time", "mode-auto"),
            "a_see": _node(3, 1.3, "Observe", "did the step\nreally happen?", "mode-auto"),
            "a_fix": _node(4, 1.3, "Correct", "retry, ask\nor replan", "mode-auto"),
        },
        "edges": [["p_ask", "p_act", "runs", ""], ["p_act", "p_see", "then", ""], ["a_ask", "a_think", "goal", ""],
                  ["a_think", "a_act", "plan", ""], ["a_act", "a_see", "then", ""], ["a_see", "a_fix", "miss", ""]],
    },
    # How a practised (VLA) skill is made, from a person's hands to a skill the brain can call.
    "ladder": {
        "title": "How a practised skill is learned",
        "cols": ["TEACH", "RECORD", "TRAIN", "SERVE", "USE"],
        "nodes": {
            "teach": _node(0, 0, "Teach by hand", "robot_teleop", "learning"),
            "record": _node(1, 0, "Recordings", "camera, joints,\ntask text", "learning"),
            "train": _node(2, 0, "Training", "pi0.5 and other\npolicies", "learning"),
            "serve": _node(3, 0, "vlaserve", "answers with\nactions", "vla"),
            "skill": _node(4, 0, "VLA skill", "called like any\nother skill", "vla"),
        },
        "edges": [["teach", "record", "makes", ""], ["record", "train", "feeds", ""],
                  ["train", "serve", "model", ""], ["serve", "skill", "acts", ""]],
    },
}


# Small "in -> part -> out" diagrams, one per part of the page (3 blocks each, so they fit the figure column).
# name -> (spec, repos the facts come from). Every block links to the part it explains.

def _trio(title, cols, blocks, labels, link, dash_first=False):
    """A 3-block spec: blocks = [(title, sub)] for in / part / out; labels = the two arrow labels."""
    ids = ["in", "part", "out"]
    nodes = {i: _node(c, 0, t, s, link) for c, (i, (t, s)) in enumerate(zip(ids, blocks))}
    edges = [["in", "part", labels[0], "dash" if dash_first else ""], ["part", "out", labels[1], ""]]
    return {"title": title, "cols": cols, "nodes": nodes, "edges": edges}


PART_FIGURES = {
    "brain": (_trio("Brain: task in, skill calls out", ["IN", "BRAIN", "OUT"],
                    [("Task", "words from the\ndashboard"), ("Brain loop", "understand, plan,\nexecute, check"),
                     ("Skill calls", "events and a\nrun record")], ["asks", "calls"], "brain"), ["robot_agent"]),
    "nerves": (_trio("Nerves: skill request to hardware link", ["IN", "NERVES", "OUT"],
                     [("Skill", "asks for a\ndevice agent"), ("Nerves", "device agents,\nrobot bus"),
                      ("Hardware link", "ROS 2, HTTP,\nWebSocket")], ["sends", "goes"], "nerves"),
               ["robot_agent", "kcare_robot"]),
    "understanding": (_trio("Understanding: words and pictures to advice", ["ASKS", "HELPERS", "ANSWERS"],
                            [("Brain, skills", "words, pictures,\nsound"), ("Helpers", "embodiplan, LLM,\nvisionserve, STT"),
                             ("Advice", "goals, steps,\nboxes, text")], ["ask", "advise"], "understanding"),
                      ["robot_agent", "kcare_robot"]),
    "vla": (_trio("VLA skill: as designed, not connected on main", ["IN", "MODEL", "OUT"],
                  [("Skill call", "sentence, camera,\njoint states"), ("vlaserve", "trained model\nanswers"),
                   ("Actions", "a chunk, then a\nskill result")], ["asks", "sends"], "vla", dash_first=True),
            ["kcare_robot", "vlaserve"]),
    "fleet": (_trio("Many bodies: who and when, not how", ["GOALS", "FLEET", "ROBOTS"],
                    [("Group goals", "one list for\nthe group"), ("robot_fleet", "who does which\ngoal, and when"),
                     ("Each robot", "its own brain\ndecides how")], ["goals", "one"], "fleet"),
              ["robot_fleet"]),
    "mode-step": (_trio("Step by step: a person picks each skill", ["PERSON", "RUN", "RESULT"],
                        [("Person", "types\nskill::params"), ("Run it", "no planner, no\nplan check"),
                         ("Result", "the person looks,\npicks the next")], ["direct", "result"], "mode-step"),
                  ["robotapp", "robot_agent"]),
    "mode-auto": (_trio("Autonomous: a person says the goal", ["GOAL", "LOOP", "RESULT"],
                        [("Goal", "a person says\nwhat to reach"), ("Brain loop", "understand, plan,\ncheck, run, verify"),
                         ("Result", "goals seen to\nhold, or a stop")], ["goal", "done?"], "mode-auto"),
                  ["robot_agent"]),
}
# Date of the pinned commit of each repo (the "as of" date of its caption).
DATES = {"robot_agent": "2026-12-03", "robotapp": "2026-12-03", "kcare_robot": "2026-12-03", "vlaserve": "2026-12-02",
         "robot_fleet": "2026-12-03"}
PINS["robot_fleet"] = "bbb9b80"


def part_figure_html(name):
    """One <figure class="part-fig"> for part `name`: the diagram and an honest caption (no blank lines inside)."""
    spec, repos = PART_FIGURES[name]
    spec = build_spec(spec, "")
    sources = ", ".join(f"{r} {DATES[r]}" for r in repos)
    caption = f"Diagram: how the parts connect, not a run. Source: {sources}."
    return (f'<figure class="part-fig"><div class="part-fig-box">{render(spec, spec["title"])}</div>'
            f"<figcaption>{caption}</figcaption></figure>")


def build_spec(spec, hub):
    """A copy of `spec` whose links point at `hub` (empty = same page)."""
    spec = copy.deepcopy(spec)
    for node in spec["nodes"].values():
        node[4] = ""
        node[5]["href"] = hub + node[5]["href"]
    return spec


def build(name, here=(), hub="", code=None):
    """The spec of figure `name`: `here` blocks highlighted, links pointing at `hub`, `code` {block: full URL} as badges."""
    spec = copy.deepcopy(FIGURES[name])
    code = code or {}
    unknown = [n for n in (*here, *code) if n not in spec["nodes"]]
    if unknown:
        raise ValueError(f"{name} has no block {unknown}; blocks: {sorted(spec['nodes'])}")
    for nid, node in spec["nodes"].items():
        node[4] = "new" if nid in here else ""                     # accent border = "you are here"
        node[5]["href"] = hub + node[5]["href"]
        if nid in code:
            node[5]["code"] = code[nid]                            # full URL, so the spec has no code_base
    return spec


def figure_html(name, here=(), hub="", code=None):
    """One <figure> block, ready to paste into a Markdown page (no blank lines inside)."""
    spec = build(name, here, hub, code)
    return f'<figure style="overflow-x:auto">{render(spec, spec["title"])}</figure>'


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("figure", nargs="?", choices=sorted(FIGURES) + [f"part:{p}" for p in sorted(PART_FIGURES)])
    parser.add_argument("--here", default="", help="comma-separated block ids to highlight")
    parser.add_argument("--hub", default="", help=f"base URL of the explaining page, e.g. {HUB_URL}")
    parser.add_argument("--code", action="store_true", help="add the pinned </> code badges")
    parser.add_argument("--css", action="store_true")
    args = parser.parse_args()
    if args.css:
        print(CSS)
    elif args.figure and args.figure.startswith("part:"):
        print(part_figure_html(args.figure[5:]))
    elif args.figure:
        here = tuple(filter(None, args.here.split(",")))
        print(figure_html(args.figure, here, args.hub, CODE[args.figure] if args.code else None))
    else:
        parser.error("name a figure or pass --css")


if __name__ == "__main__":
    main()
