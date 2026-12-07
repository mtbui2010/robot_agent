"""Real run for docs/explain/32_plan_check_reach.md: refuse a bad plan before it runs, and the reach rule.

Usage: PYTHONPATH=<worktree> python docs/explain/tools/plan_check_reach_demo.py
No ROS, no server, no network: the fake robot 'fakebot' and a made-up arm are used.
"""
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

from robot_agent.core.planning.plan_check import CheckRobot, check_plan
from robot_agent.core.planning.robot import RobotView
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.options.reach_check import ReachCheck, decide

ENV = {"dining table": {}, "shelf": {}}                      # the places of a made-up site
SKILLS = ("move", "find", "pick", "place", "llm")             # skills the check only looks up, never runs


def make_checker():
    """A plan checker on the fake robot (the same set-up the unit tests use)."""
    reg = SkillRegistry(Path(tempfile.mkdtemp()))             # empty registry in a temp folder
    for name in SKILLS:
        reg.register_internal(name, "no.such.module")         # the check never imports it
    robot = CheckRobot(view=RobotView.load("fakebot"), find_skill=reg.get, env=ENV, devices=frozenset())
    return lambda plan: check_plan(plan, robot)


def show_plan(check, title, plan):
    """Print one plan and the verdict in a few columns."""
    out = check(plan)
    print(f"--- {title}\n{plan}")
    print(f"  ok={out['ok']} checked={out['checked']} holding_at_end={out['holding_at_end']}")
    for p in out["problems"]:
        print(f"  PROBLEM line {p['line']} [{p['code']}] {p['step']}: {p['message']}")
    for u in out["unchecked"]:
        print(f"  unchecked line {u['line']}: {u['message']}")


def plans():
    """Six plans, from good to bad."""
    check = make_checker()
    show_plan(check, "A: complete plan", "move::dining table\nfind::cup\npick::cup\nmove::shelf\nplace::shelf")
    show_plan(check, "B: place without a move", "move::dining table\nfind::cup\npick::cup\nplace::shelf")
    show_plan(check, "C: ends holding", "move::dining table\nfind::cup\npick::cup")
    show_plan(check, "D: unknown skill", "move::shelf\nfly::shelf")
    show_plan(check, "E: a step the model cannot judge",
              "move::dining table\nfind::cup\npick::cup\nllm::hello\nmove::shelf\nplace::shelf")
    show_plan(check, "F: no steps", "# only a comment")


def reach():
    """The pure rule, then the hook on a made-up robot."""
    print("--- decide(dist, reach=0.80, margin=0.05, max_shift=0.30)")
    for dist in (0.5, 0.8, 0.85, 0.94, 1.2):
        print(f"  dist {dist:.2f} -> shift {decide(dist, 0.8, 0.05, 0.3)}")
    shift = {"skill": "glide", "param": "metres", "margin_m": 0.05, "max_shift_m": 0.3, "source": "made-up pack"}
    robot = NS(manifest=NS(planner={"options": {"reach_check": {"shift": shift}}}, geometry={"reach_m": 0.8}),
               knows_skill=lambda name: name == "glide")
    labs = []                                                  # the lab events the hook writes
    svc = NS(robot=robot, role=lambda r: "Grab" if r == "pick" else None,
             lab=lambda flag, **info: labs.append((flag, info)))
    hook = ReachCheck({}, svc)
    run = NS(world=NS(found="gizmo"), seen_at={"gizmo": [0.4, -0.94, 0.1]}, i=0,
             steps=[{"action": "Grab", "object": "gizmo"}], ev=lambda event, **f: {"event": event, **f})
    events, gen = [], hook.on_step(run, run.steps[0])
    try:
        while True:
            events.append(next(gen))
    except StopIteration as stop:
        returned = stop.value
    print("  steps now:", [(s.get("skill") or s["action"], s.get("params")) for s in run.steps])
    print("  returned:", returned["reason"], "| event:", events[0]["event"], events[0]["kind"], "| lab:", labs)
    run.i = 1                                                  # the Grab is now the next step
    list(hook.on_step(run, run.steps[1]))                      # drain the generator: it may insert a step
    print("  same sighting again, steps still:", len(run.steps))


if __name__ == "__main__":
    plans()
    reach()
