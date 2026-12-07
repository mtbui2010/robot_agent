"""The real run behind docs/explain/33_assist_loop.md: one task through the real AssistLoop with the fake robot.

Usage: PYTHONPATH=<worktree> python docs/explain/tools/assist_loop_demo.py [scene ...]
Scenes: plain (SAGE plan), tree (behaviour tree), blocked (tree + a blocked move), ask (a question and its read-back),
stuck (the tree has no way left: the menu question), runner (the tree runner alone).
No ROS, no server, no LLM, no network: the LLM and the planner are scripts, the robot is the symbolic FakeRobot of tests/fakes.py.
"""
import json
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]       # the worktree
for p in (str(ROOT), str(ROOT / "tests")):       # robot_agent and the test doubles
    sys.path.insert(0, p)

from _pytest.monkeypatch import MonkeyPatch      # noqa: E402  (the same patcher the tests use, without pytest running)
from fakes import FakeLLM, FakeRobot, FakeSkillRegistry, FakeState, ScriptedPlanner, load_env, run_task, steps  # noqa: E402

DS, DT, CT = "desk@study room", "dining table@kitchen", "counter@kitchen"   # places of the fake house
HOUSE = {"apple": DS, "mug": DS, "banana": DT}                              # where each object really is
TASK = "Bring the apple from the desk to the dining table."
PLAN = steps(f"MoveTo {DS}", "Find apple", "Pick apple", f"MoveTo {DT}", f"Place {DT}")   # what the scripted planner says
# the tree of an "on" goal as data: already there? else (get it, go, put it down, check)
TREE_ON = ["fallback", ["cond", "placed", "{object}", "{to}"],
           ["sequence",
            ["fallback", ["cond", "holding", "{object}"],
             ["sequence", ["cond", "hand_free"], ["act", "MoveTo", "{from}"], ["act", "Find", "{object}"],
              ["act", "Pick", "{object}"], ["cond", "holding", "{object}"]]],
            ["act", "MoveTo", "{to}"], ["act", "Place", "{to}"], ["cond", "placed", "{object}", "{to}"], ["cond", "hand_free"]]]
UNDERSTOOD = {"status": "clear", "reason": "", "question": "",
              "goals": [{"type": "on", "object": "apple", "from": "desk", "to": "dining table"}]}


def make_loop(mp, robot, llm, planner, tmp, **overrides):
    """The same wiring as make_assist in tests/conftest.py: a loop on the fake robot with a scripted LLM and planner."""
    import robot_agent.skill_configs as sc
    import robot_agent.core.planning.assist_loop as AL
    import robot_agent.core.planning.loop as LP
    import robot_agent.state as state_mod
    from robot_agent.core.run_control import begin_run
    state = FakeState(tmp)                                           # the agent state the loop reads
    for mod in (AL, LP, state_mod):
        mp.setattr(mod, "current", lambda: state)
    for mod in (AL, LP):
        mp.setattr(mod, "host_id", lambda: "demo")
    mp.setattr(sc, "ENV", load_env())                                # the places of the house
    mp.setattr(AL, "reconcile_world", lambda node, world, threshold=0.8: world)
    begin_run()                                                      # no cancel left over
    agent = types.SimpleNamespace(skill_registry=FakeSkillRegistry(robot), device_manager=types.SimpleNamespace(_ros_node=None),
                                  _llm_cfg={"name": "fake", "url": None, "model": "scripted"})
    opts = dict(log_dir=str(tmp / "runs"), live_path=str(tmp / "live.jsonl"), memory_path=str(tmp / "mem.json"),
                mute_skill_tts=False, speak_backend=False, vlm_enabled=False, input_pivot="none",
                look_then_ask="0", bring_ask="0", fetch_guard="0", detector_miss_rate=0, search_legs=1, health_wait_s=0)
    opts.update(overrides)
    loop = AL.AssistLoop(agent, emit=None, **opts)
    loop._llm_client, loop._make_planner = llm, lambda: planner      # no real LLM, no embodiplan
    return loop


def squeeze(events):
    """Event kinds in order; a repeat is written once with a count (`step x5`)."""
    out = []
    for e in events:
        k = e["event"]
        if out and out[-1][0] == k:
            out[-1][1] += 1
        else:
            out.append([k, 1])
    return " > ".join(k if n == 1 else f"{k} x{n}" for k, n in out)


def report(name, loop, robot, planner, llm, events):
    """Print what a scene shows: the event order, the robot's skill calls, the calls to the LLM and the planner, the end."""
    done = [e for e in events if e["event"] in ("done", "error")][-1]
    print(f"\n=== {name} ===")
    print("events :", squeeze(events))
    print("skills :", [(s, o) for s, o, ok, _ in robot.trace])
    print("llm calls:", len(llm.calls), "| planner calls:", [c[0] for c in planner.calls], "| asked:", robot.asked)
    print("done   :", done["status"], "|", done.get("msg", ""), "| objects:", {k: v for k, v in robot.obj.items() if k in ("apple", "mug")}, "| hand:", robot.holding)
    return done


MENU = {"phrases": {"Find": "q_ask_next_find", "Pick": "q_ask_next_pick", "MoveTo": "q_ask_next_move"},   # the question per failed action
        "retry": ["ask_next.retry", "ask_next.elsewhere", "dialogue.yes"], "stop": ["ask_next.stop", "dialogue.stop"], "assumed": True}


def scene(name, understood, plan, trees, robot_kw=None, house=None, **opts):
    """Run one task; with `trees` the option bt_goal is on and the robot manifest declares them."""
    mp, tmp = MonkeyPatch(), Path(tempfile.mkdtemp(prefix="assist_demo_"))
    try:
        robot = FakeRobot(load_env(), house or HOUSE, **(robot_kw or {}))
        llm = FakeLLM(*understood) if isinstance(understood, list) else FakeLLM(default=understood)
        planner = ScriptedPlanner(plan)
        loop = make_loop(mp, robot, llm, planner, tmp, **({"bt_goal": "1"} if trees else {"bt_goal": "0"}), **opts)
        if trees:                                                    # trees are pack data of the robot
            loop.robot.manifest.planner = {**(loop.robot.manifest.planner or {}), "options": {"bt_goal": {"trees": trees, "menu": MENU}}}
        events = run_task(loop, TASK if name != "ask" else "Put the mug on the table.", max_events=3000)
        done = report(name, loop, robot, planner, llm, events)
        return loop, events, done
    finally:
        mp.undo()


def scene_runner():
    """The runner alone: a tiny tree on a host that fails Pick once; no robot, no loop."""
    from robot_agent.core.planning import behavior_tree as bt

    class Host:
        def __init__(self):
            self.calls, self.fail = [], ["Pick"]                      # Pick fails the first time it is called

        def cond(self, name, *args):
            return False                                              # nothing is true yet

        def act(self, action, *args):
            self.calls.append(action)
            ok = not (action in self.fail and self.calls.count(action) == 1)
            return ok
            yield                                                     # a generator that yields nothing

        def note(self, path, node, status):
            print(f"  {path:<8} {node[0]:<9} {status}")

    tree = ["sequence", ["act", "Go"], ["retry", 2, ["act", "Pick"]], ["act", "Place"]]
    print("\n=== runner ===")
    host = Host()
    gen = bt.tick(tree, host)                                         # tick is a generator: drive it to its end
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        print("status:", stop.value, "| acts:", host.calls)


if __name__ == "__main__":
    want = sys.argv[1:] or ["plain", "tree", "blocked", "ask", "stuck", "yesno", "runner"]
    if "plain" in want:
        scene("plain", UNDERSTOOD, PLAN, None)
    if "tree" in want:
        loop, events, _ = scene("tree", UNDERSTOOD, PLAN, {"on": {"tree": TREE_ON, "skip_if": ["hand"], "assumed": True}})
        print("tree nodes (loop.lab_log):")
        for row in loop.lab_log:
            if row.get("flag") == "bt_goal" and "node" in row:
                print("  ", row["node"], "->", row["status"])
    if "blocked" in want:
        fault = [{"skill": "move", "obj": DT, "kind": "fail", "msg": "path blocked by a chair"}]
        _, events, _ = scene("blocked", UNDERSTOOD, PLAN, {"on": {"tree": TREE_ON, "skip_if": ["hand"], "assumed": True}},
                             robot_kw={"faults": fault})
        print("recover events:", [(e.get("kind"), e.get("code")) for e in events if e["event"] == "recover"])
    if "ask" in want:
        vague = {"status": "clear", "reason": "", "question": "", "goals": [{"type": "on", "object": "mug", "from": "", "to": "table"}]}
        fixed = {"status": "clear", "reason": "", "question": "", "goals": [{"type": "on", "object": "mug", "from": "", "to": "dining table"}]}
        plan = steps(f"MoveTo {DS}", "Find mug", "Pick mug", f"MoveTo {DT}", f"Place {DT}")
        scene("ask", [vague, fixed], plan, None, robot_kw={"answers": ["the dining table"]})
    if "stuck" in want:
        # the apple is on the counter, not on the desk: the Find fails, the tree has no way left
        loop, events, _ = scene("stuck", UNDERSTOOD, PLAN, {"on": {"tree": TREE_ON, "skip_if": ["hand"], "assumed": True}},
                                robot_kw={"answers": ["the counter"]}, house={**HOUSE, "apple": CT})
        print("exhausted rows:", [{k: v for k, v in r.items() if k != "flag"} for r in loop.lab_log
                                 if r.get("flag") == "bt_goal" and r.get("status") == "exhausted"])
    if "yesno" in want:
        from robot_agent.interact.dialog import read_yes_no          # pure: reads one spoken answer to a yes / no question
        print("\n=== yesno ===")
        for said in ["yes", "no, the sofa", "yet", "the restroom one", ""]:
            print(f"  {said!r:<20} -> {read_yes_no(said)}")
    if "runner" in want:
        scene_runner()
