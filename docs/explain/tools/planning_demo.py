"""One sentence through the planning pipeline (words -> intent -> plan -> steps) with fakes only.

Run: PYTHONPATH=. python docs/explain/tools/planning_demo.py
No ROS, no FastAPI, no LLM server, no network: the LLM and the planner are scripted (tests/fakes.py),
the robot is the symbolic FakeRobot. The real AssistLoop.run_blocking is what runs.
"""
import json
import sys
import tempfile
import types
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]          # the repo root
for p in (str(ROOT), str(ROOT / "tests")):          # tests/ holds the fakes
    sys.path.insert(0, p)

import robot_agent.core.planning.assist_loop as AL      # noqa: E402
import robot_agent.core.planning.loop as LP             # noqa: E402
import robot_agent.skill_configs as sc                  # noqa: E402
import robot_agent.state as state_mod                   # noqa: E402
from robot_agent.core.run_control import begin_run      # noqa: E402
from fakes import FakeLLM, FakeRobot, FakeSkillRegistry, FakeState, ScriptedPlanner, load_env, steps  # noqa: E402

SENTENCE = "Bring the apple from the desk to the dining table."
DS, DT = "desk@study room", "dining table@kitchen"
# what the fake "LLM" answers to the understand prompt: one goal, already in the JSON the schema asks for
UNDERSTOOD = {"status": "clear", "reason": "", "question": "",
              "goals": [{"type": "on", "object": "apple", "from": "desk", "to": "dining table"}]}
# what the fake "planner" returns: the steps (action + object)
PLAN = steps(f"MoveTo {DS}", "Find apple", "Pick apple", f"MoveTo {DT}", f"Place {DT}")


def build_loop(tmp: Path, robot, llm, planner):
    """An AssistLoop wired like tests/conftest.py make_assist: fake state, fake skills, no network."""
    state = FakeState(tmp)
    stack = [mock.patch.object(m, "current", lambda: state) for m in (AL, LP, state_mod)]
    stack += [mock.patch.object(m, "host_id", lambda: "demo") for m in (AL, LP)]
    stack += [mock.patch.object(sc, "ENV", load_env()),
              mock.patch.object(AL, "reconcile_world", lambda node, world, threshold=0.8: world)]
    for m in stack:
        m.start()
    begin_run()
    agent = types.SimpleNamespace(skill_registry=FakeSkillRegistry(robot),
                                  device_manager=types.SimpleNamespace(_ros_node=None),
                                  _llm_cfg={"name": "fake", "url": None, "model": "scripted"})
    loop = AL.AssistLoop(agent, emit=None, log_dir=str(tmp / "runs"), live_path=str(tmp / "live.jsonl"),
                         memory_path=str(tmp / "memory.json"), mute_skill_tts=False, speak_backend=False,
                         vlm_enabled=False, input_pivot="none", look_then_ask="0", bring_ask="0",
                         bt_goal="0", fetch_guard="0")
    loop._llm_client = llm                       # the scripted LLM answers the understand call
    loop._make_planner = lambda: planner         # the scripted planner answers the plan call
    return loop


def main():
    tmp = Path(tempfile.mkdtemp(prefix="planning_demo_"))
    robot = FakeRobot(load_env(), {"apple": DS, "mug": DS, "banana": DT})
    llm, planner = FakeLLM(UNDERSTOOD), ScriptedPlanner(PLAN)
    loop = build_loop(tmp, robot, llm, planner)
    events = [{k: v for k, v in e.items() if k not in ("world", "say_audio")}
              for e in loop.run_blocking(SENTENCE, lang="en")]

    print("1. WORDS:", SENTENCE)
    prompt, fmt = llm.calls[0]
    print("2. understand prompt: %d chars, mentions the task: %s, asks JSON keys: %s"
          % (len(prompt), SENTENCE in prompt, fmt["required"]))
    print("   events in order:", [e["event"] for e in events])
    und = next(e for e in events if e["event"] == "understand")
    print("3. INTENT  (understand event):", json.dumps({"status": und["status"], "goals": und["goals"]}))
    plan = next(e for e in events if e["event"] == "plan")
    print("4. PLAN    (plan event):", [f"{s['action']} {s['object']}" for s in plan["steps"]])
    print("   planner calls:", [c[0] for c in planner.calls])
    gate = next(e for e in events if e["event"] == "gate")
    print("   gate problems:", gate["problems"])
    print("   step -> skill:", [(e["action"], e["skill"]) for e in events if e["event"] == "step_start"])
    print("5. STEPS   (what the robot really did):", [(s, o) for s, o, ok, _ in robot.trace])
    print("   goal_check:", [(e["goal"], e["ok"]) for e in events if e["event"] == "goal_check"])
    done = events[-1]
    print("6. DONE:", done["event"], done.get("status"), "| apple is now at:", robot.obj["apple"])

    # second sentence: the fake LLM says "unsafe"; the planner and the robot must stay untouched
    robot2 = FakeRobot(load_env(), {"apple": DS})
    llm2 = FakeLLM({"status": "unsafe", "reason": "Throwing things can hurt someone.", "question": "", "goals": []})
    planner2 = ScriptedPlanner([])
    evs2 = list(build_loop(tmp, robot2, llm2, planner2).run_blocking("Throw the apple at the window.", lang="en"))
    print("7. UNSAFE:", [e["event"] for e in evs2], "| final:", evs2[-1].get("status"),
          "| planner calls:", planner2.calls, "| robot trace:", robot2.trace)


if __name__ == "__main__":
    main()
