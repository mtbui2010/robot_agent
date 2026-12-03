#!/usr/bin/env python3
"""Build the block diagrams of docs/start/map.md and check their links.

Usage:  python3 tools/build_map_figures.py [--check-only]
  - renders every figure with the block-diagram skill (fixed_diagram.py; set FIXED_DIAGRAM_DIR to its scripts folder),
  - writes each SVG between the markers <!-- fig:NAME --> ... <!-- /fig:NAME --> of docs/start/map.md,
  - checks that every href "#id" has a heading with that id on the page, and that every code link points at a file
    and lines that exist (read with `git show <ref>:<path>` in the sibling checkout of each repo).
"""
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent                      # website/
WORKDIR = Path(os.environ.get("WORKDIR", HERE.parents[1]))         # folder that holds the sibling repos
FD_DIR = os.environ.get("FIXED_DIAGRAM_DIR",
                        str(WORKDIR / "claude-kit_wt_block-diagram-links/plugins/kit-dev/skills/block-diagram/scripts"))
sys.path.insert(0, FD_DIR)
import fixed_diagram as fd  # noqa: E402

PAGE = HERE / "docs/start/map.md"
GH = "https://github.com/mtbui2010/"
# repo -> commit of origin/main on 2026-12-03 (what is really on GitHub); robot_body and aiworker_robot links point at main
REF = {"robot_agent": "047f9737cc21", "kcare_robot": "6706828465f2", "robotapp": "cfa0b3e610842",
       "robot_fleet": "4c8807f60faceadabda49ce884debe3e90aa20c5", "robot_teleop": "dbbc448ef97429240109a0d19382fe390246de8c",
       "vlaserve": "8e235ba33cbbb503d2deacc9f350f679d2a8f708", "visionserve": "ab61b5337e5d3836f9528e2223b2f5d3a7857339",
       "robot_body": "main", "aiworker_robot": "main"}


def code(repo, path, a, b=None):
    """Permalink of path lines a-b in repo, at the commit pinned above."""
    return f"{GH}{repo}/blob/{REF[repo]}/{path}#L{a}" + (f"-L{b}" if b else "")


def node(col, row, title, sub="", kind="", href=None, link=None):
    """One block: column, row, title, sub lines, kind, and its two links."""
    links = {k: v for k, v in (("href", href), ("code", link)) if v}
    return [col, row, title, sub, kind, links]


FIGS = {}

FIGS["overview"] = dict(  # level 0: the whole system in five blocks
    cols=["PEOPLE", "BRAIN", "ROBOT REPOS", "BODY", "WORLD"],
    nodes={
        "p": node(0, 0, "3 repos", "robotapp\nrobot_fleet\nrobot_teleop", href="#people",
                  link=code("robotapp", "frontend/lib/api.ts", 160, 164)),
        "b": node(1, 0, "robot_agent", "embodiplan\nAI servers", "new", href="#brain",
                  link=code("robot_agent", "robot_agent/app_factory.py", 50, 66)),
        "r": node(2, 0, "3 robot repos", "kcare_robot\naiworker_robot\nsymbolic_robot", href="#robot-repos",
                  link=code("kcare_robot", "kcare_robot/main.py", 18, 29)),
        "y": node(3, 0, "robot_body", "profile, backends\nsafety clip", href="#body",
                  link=code("robot_body", "robot_body/service/core.py", 20, 33)),
        "w": node(4, 0, "the world", "real robot (ROS 2)\nor a sim engine", href="#world"),
    },
    edges=[["p", "b", "HTTP"], ["b", "r", "skills"], ["r", "y", "uses"], ["y", "w", "motion"]],
)

FIGS["who"] = dict(  # who talks to the brain
    cols=["PEOPLE", "BRAIN", "AI SERVERS"],
    nodes={
        "app": node(0, 0, "robotapp", "dashboard", href="#robotapp", link=code("robotapp", "frontend/lib/api.ts", 160, 164)),
        "fleet": node(0, 1, "robot_fleet", "many robots", href="#robot-fleet",
                      link=code("robot_fleet", "robot_fleet/orchestrator.py", 1, 5)),
        "tele": node(0, 2, "robot_teleop", "SpaceMouse", href="#robot-teleop",
                     link=code("robot_agent", "robot_agent/core/teleop.py", 1, 8)),
        "hub": node(1, 1, "robot_agent", "one HTTP API\nper robot", "new", href="#brain",
                    link=code("robot_agent", "robot_agent/connect/pool.py", 161, 170)),
        "vis": node(2, 0, "visionserve", "port 11435", href="#ai-servers"),
        "vla": node(2, 1, "vlaserve", "port 11450", href="#ai-servers", link=code("vlaserve", "vlaserve/cli.py", 23)),
        "llm": node(2, 2, "Ollama, Whisper", "language, speech", href="#ai-servers"),
    },
    edges=[["app", "hub", "HTTP"], ["fleet", "hub", "goals"], ["tele", "hub", "ROS", "dash"],
           ["hub", "vis", "HTTP"], ["hub", "vla", "VLA", "dash"], ["hub", "llm", "HTTP"]],
)

FIGS["down"] = dict(  # a sentence goes down to the robot
    cols=["YOU", "BRAIN", "ROBOT REPO", "BODY", "WORLD"],
    nodes={
        "you": node(0, 0, "robotapp", "one sentence", href="#robotapp",
                    link=code("robotapp", "frontend/lib/api.ts", 861)),
        "gate": node(1, 0, "plan, then gate", "embodiplan plans\nplan checked", "new", href="#brain-gate",
                     link=code("robot_agent", "robot_agent/core/planning/phases/gate.py", 20, 30)),
        "skill": node(2, 0, "adapter, skill", "step becomes a\nskill call", href="#robot-repos",
                      link=code("kcare_robot", "kcare_robot/configs/adapter.py", 224, 225)),
        "clip": node(3, 0, "clip", "profile limits\nwatchdog, estop", href="#body",
                     link=code("robot_body", "robot_body/backend/hardware.py", 105, 131)),
        "world": node(4, 0, "the world", "robot or sim", href="#world"),
    },
    edges=[["you", "gate", "text"], ["gate", "skill", "steps"], ["skill", "clip", "targets"], ["clip", "world", "clipped"]],
)

FIGS["makerun"] = dict(  # what make run does
    cols=["COMMAND", "DISPATCH", "PORTS", "STOP OLD", "START"],
    nodes={
        "cmd": node(0, 0, "make run", "SIM=mujoco\nROS_DISTRO=humble", href="#make-run"),
        "robot": node(1, 0, "robot.mk", "checks SIM and\nROS_DISTRO", "new", href="#mk-dispatch",
                      link=code("robot_body", "mk/robot.mk", 23, 49)),
        "refuse": node(1, 1, "no SIM", "refused, nothing\nruns", "stop", href="#mk-dispatch",
                       link=code("robot_body", "mk/robot.mk", 41, 44)),
        "ports": node(2, 0, "ports show", "slot gives API\nport, ROS domain", href="#mk-ports",
                      link=code("robot_body", "robot_body/ports/slots.py", 22, 36)),
        "stop": node(3, 0, "terminate", "only our own\nprocess", href="#mk-terminate",
                     link=code("robot_body", "robot_body/ports/owner.py", 11, 28)),
        "start": node(4, 0, "ensure, start", "container up, then\nSIM_CMD in it", href="#mk-start",
                      link=code("robot_body", "mk/sim_ctl.mk", 30, 42)),
    },
    edges=[["cmd", "robot", "goal"], ["robot", "refuse", "no SIM"], ["robot", "ports", "valid"],
           ["ports", "stop", "port"], ["stop", "start", "free"]],
)

CAPTION = {
    "overview": "The whole system in five blocks. Click a block to read about it; the </> badge opens its code.",
    "who": "Who talks to the brain. Dashed arrows are links that are not plain HTTP.",
    "down": "One sentence on its way down to the robot. The body block is not in the real robot's path yet.",
    "makerun": "What <code>make run SIM=mujoco</code> does, in order. Without <code>SIM</code> it stops at the second block.",
}


def figure_html(name):
    """The <figure> block of one diagram (one line of svg, then the caption: no blank line inside)."""
    svg = fd.render(FIGS[name], title=CAPTION[name])
    return (f'<figure class="fd-fig" id="fig-{name}">{svg}'
            f'<figcaption>{CAPTION[name]}</figcaption></figure>')


def check_code(url):
    """Problem text for one code link, or '' when the file and lines exist at that ref."""
    m = re.match(re.escape(GH) + r"([^/]+)/blob/([^/]+)/(.+?)#L(\d+)(?:-L(\d+))?$", url)
    if not m:
        return f"bad link {url}"
    repo, ref, path, a, b = m.groups()
    r = subprocess.run(["git", "-C", str(WORKDIR / repo), "show", f"{ref}:{path}"], capture_output=True, text=True)
    if r.returncode:
        return f"{repo}@{ref}:{path} not found"
    n = len(r.stdout.splitlines())
    if int(b or a) > n:
        return f"{repo}:{path} lines {a}-{b} are past the end ({n} lines)"
    return ""


def main():
    text = PAGE.read_text()
    if "--check-only" not in sys.argv:
        for name in FIGS:
            pat = re.compile(rf"(<!-- fig:{name} -->)\n.*?(<!-- /fig:{name} -->)", re.S)
            if not pat.search(text):
                sys.exit(f"markers for {name} missing in {PAGE}")
            text = pat.sub(lambda m: m.group(1) + "\n" + figure_html(name) + "\n" + m.group(2), text)
        PAGE.write_text(text)
    page = text + "".join(f' id="{i}"' for i in re.findall(r"\{#([^}]+)\}", text))  # headings written as {#id}
    problems = [f"missing anchor #{a}" for a in fd.missing_anchors(page)]
    urls = {n[5]["code"] for f in FIGS.values() for n in f["nodes"].values() if n[5].get("code")}
    problems += [p for p in (check_code(u) for u in sorted(urls)) if p]
    print(f"{len(FIGS)} figures, {sum(len(f['nodes']) for f in FIGS.values())} blocks, {len(urls)} distinct code links")
    print("problems:", problems or "none")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
