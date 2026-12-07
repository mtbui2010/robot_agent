"""Real run for docs/explain/02_one_command_end_to_end.md: ONE command goes api -> interact -> core -> fake robot.

No ROS, no FastAPI server, no LLM server, no network (CLAUDE.md rule 6). It does what `/ws/agent` does, minus the socket:
the first message is judged by `api.run_start.decide`, the RunManager starts the run, the real AssistLoop plans and executes
against the symbolic FakeRobot (tests/fakes.py, robot package tests/fakebot), every event is published on the run.

Usage (from the repo root): python docs/explain/tools/one_command_demo.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]                   # the repo root
for p in (str(ROOT / "tests"), str(ROOT)):                    # tests/fakes.py and tests/fakebot, then the package itself
    sys.path.insert(0, p)

from _pytest.monkeypatch import MonkeyPatch                   # patch module globals like the test fixtures do  # noqa: E402

import fakes                                                  # noqa: E402  (test doubles: FakeRobot, FakeLLM, ScriptedPlanner)
from robot_agent.api import run_start                         # noqa: E402  (layer: api)
from robot_agent.core import run_control                      # noqa: E402  (layer: core, the run bound to a thread)
from robot_agent.core.unified_agent import _serialize_result  # noqa: E402  (what agent_ws does with every event)
from robot_agent.interact.run_manager import reset_manager    # noqa: E402  (layer: interact)

DR, DT, DS = "drawer@kitchen", "dining table@kitchen", "desk@study room"
HOUSE = {"apple": DS, "mug": DS, "banana": DT}                # a made-up house: the apple is on the desk
PROMPT = "Bring the apple from the desk to the dining table."


def say(layer: str, text: str) -> None:
    """One printed line, tagged with the layer it happens in."""
    print(f"[{layer:<8}] {text}")


def build_loop(tmp: Path, mp: MonkeyPatch):
    """The real AssistLoop on the fake robot (the same wiring as the make_assist fixture in tests/conftest.py)."""
    import robot_agent.core.planning.assist_loop as AL
    import robot_agent.core.planning.loop as LP
    import robot_agent.skill_configs as sc
    import robot_agent.state as state_mod
    env = fakes.load_env()
    state = fakes.FakeState(tmp)                              # robot package "fakebot"
    for mod in (AL, LP, state_mod):
        mp.setattr(mod, "current", lambda: state)
    for mod in (AL, LP):
        mp.setattr(mod, "host_id", lambda: "demo")
    mp.setattr(sc, "ENV", env)
    mp.setattr(AL, "reconcile_world", lambda node, world, threshold=0.8: world)
    robot = fakes.FakeRobot(env, HOUSE)
    llm = fakes.FakeLLM({"status": "clear", "reason": "", "question": "",
                         "goals": [{"type": "on", "object": "apple", "from": "desk", "to": "dining table"}]})
    planner = fakes.ScriptedPlanner(fakes.steps(f"MoveTo {DS}", "Find apple", "Pick apple", f"MoveTo {DT}", f"Place {DT}"))
    agent = types.SimpleNamespace(skill_registry=fakes.FakeSkillRegistry(robot),
                                  device_manager=types.SimpleNamespace(_ros_node=None),
                                  _llm_cfg={"name": "fake", "url": None, "model": "scripted"})
    loop = AL.AssistLoop(agent, emit=None, log_dir=str(tmp / "runs"), live_path=str(tmp / "live.jsonl"),
                         memory_path=str(tmp / "mem.json"), mute_skill_tts=False, speak_backend=False, vlm_enabled=False,
                         input_pivot="none", look_then_ask="0", bring_ask="0", bt_goal="0", fetch_guard="0")
    loop._llm_client = llm
    loop._make_planner = lambda: planner
    return loop, robot


def short(ev: dict) -> str:
    """An event as one short line: its name and the few fields that tell the story."""
    keep = ("origin", "state", "outcome", "status", "skill", "action", "object", "ok", "problems", "msg", "intent")
    return ev["event"] + " " + json.dumps({k: ev[k] for k in keep if k in ev}, default=str)


def main() -> None:
    mp = MonkeyPatch()
    tmp = Path(tempfile.mkdtemp(prefix="one_command_"))
    mp.setenv("ROBOT_AGENT_DATA_DIR", str(tmp / "data"))
    mp.setenv("ROBOT_AGENT_HOST", "demo")
    mgr = reset_manager()                                     # a fresh RunManager: no run is active
    loop, robot = build_loop(tmp, mp)

    # ---- 1. api: the first message of /ws/agent -------------------------------------------------------------------
    data = {"prompt": PROMPT}                                  # the ONE command the user sends
    say("api", f"first message: {data}")
    prompt, options = run_start.with_goals(data, data["prompt"], None)   # no typed goals: prompt and options unchanged
    say("api", f"with_goals -> prompt kept, options={options}")
    kind, msg, start = run_start.decide(mgr, data, prompt, False, "alice", "owner")
    say("api", f"decide -> kind={kind!r}, message={msg}, started={start.started}")

    # ---- 2. interact: the run now exists -------------------------------------------------------------------------
    run = start.run
    say("interact", f"RunManager.start -> run_id={run.run_id.split('-')[0]}-..., state={run.state.value}, goal={run.goal!r}")
    say("interact", f"active run of the robot: {mgr.active() is run}; a second start would answer busy")
    second = mgr.start(goal="another goal", user_id="bob")
    say("interact", f"second start -> started={second.started}, decision={second.decision!r}")

    again = run_start.decide(mgr, {"prompt": "Bring the mug."}, "Bring the mug.", False, "bob", "member")
    say("api", f"a second client sends a prompt while the run is active -> kind={again[0]!r} (it watches, its text goes in as an event)")
    refused = run_start.decide(mgr, {"prompt": "Bring the mug.", "busy": "refuse"}, "Bring the mug.", False, "bob", "member")
    say("api", f"same with busy='refuse' -> kind={refused[0]!r}, message={refused[1]}")

    # ---- 3. core: the real loop, event by event --------------------------------------------------------------------
    say("core", f"robot package the loop loaded: {loop.robot!r}, manifest robot={loop.robot.manifest.robot!r}")
    run_control.begin_run()                                    # this thread becomes the run's executive
    shown = 0
    for ev in loop.run_blocking(PROMPT, "en"):
        if ev["event"] == "task_start":              # the loop names its run too: is it the RunManager's id?
            say("core", f"task_start carries run_id={ev['run_id'].split('-')[0]}-..., same as the RunManager's: {ev['run_id'] == run.run_id}")
        ev = run.publish(_serialize_result({k: v for k, v in ev.items() if k not in ("world", "say_audio")}))
        say("core", short(ev))
        if ev["event"] == "plan":
            # someone says something while the run is active: the interact layer classifies and routes it
            res = mgr.inject(run.run_id, "how is it going?", user_id="bob", role="member")
            say("interact", f"inject 'how is it going?' -> action={res.action!r}, intent={res.decision.intent.value!r}")
        if ev["event"] == "step_done" and shown < 5:
            shown += 1
            say("robot", f"{len(robot.trace)} skill call(s) so far, last: {robot.trace[-1][:2]}")

    # ---- 4. fake robot: what it really did --------------------------------------------------------------------------
    say("robot", "trace (skill, argument): " + str([(s, o) for s, o, ok, _ in robot.trace]))
    say("robot", f"apple is now at: {robot.obj['apple']!r}; holding: {robot.holding!r}")

    # ---- 5. interact: finish ------------------------------------------------------------------------------------------
    mgr.finish(run.run_id, ok=True, outcome="success")
    say("interact", f"finish -> state={run.state.value}, outcome={run.outcome!r}, active now: {mgr.active()}")
    kinds = [e["event"] for e in run.events] if hasattr(run, "events") else []
    say("interact", f"the run kept {len(kinds)} events; every one carries run_id: {all(e.get('run_id') for e in run.events)}")
    mp.undo()


if __name__ == "__main__":
    main()
