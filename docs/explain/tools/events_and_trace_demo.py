"""Demo of docs/explain/15_events_and_trace.md: record a run of the fake robot, read its rows, replay it.

Usage: python docs/explain/tools/events_and_trace_demo.py   (PYTHONPATH not needed: the script adds the worktree)
No ROS, no server, no network: tests/fakes.py supplies the robot, the scripted LLM and the scripted planner.
"""
import collections
import json
import os
import sys
import tempfile
import types
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]            # the worktree's package and the fakes

from fakes import FakeLLM, FakeRobot, FakeSkillRegistry, FakeState, ScriptedPlanner, load_env, steps  # noqa: E402

DS, DT = "desk@study room", "dining table@kitchen"
TASK = "Bring the mug from the desk to the dining table."
READ = {"status": "clear", "reason": "", "question": "",
        "goals": [{"type": "on", "object": "mug", "from": "desk", "to": "dining table"}]}


class FlakyRobot(FakeRobot):
    """The first pick fails with a made-up grip check, so the trace has a recovery record."""

    def _exec(self, skill, o, params):
        if skill == "pick" and not self.counts.get("flaky"):
            self.counts["flaky"] = 1                           # only the first pick fails
            return {"isdone": False, "msg": "grasp failed: grip check low", "grip_ratio": 0.42}
        return super()._exec(skill, o, params)


def build_loop(tmp, env, robot_cls=FakeRobot, **extra):
    """An AssistLoop on the fake robot (the same wiring as tests/conftest.py make_assist)."""
    import robot_agent.core.planning.assist_loop as AL
    robot = robot_cls(env, {"mug": DS})
    agent = types.SimpleNamespace(skill_registry=FakeSkillRegistry(robot),
                                  device_manager=types.SimpleNamespace(_ros_node=None),
                                  _llm_cfg={"name": "fake", "url": None, "model": "scripted"})
    loop = AL.AssistLoop(agent, emit=None, log_dir=str(tmp / "runs"), live_path=str(tmp / "live.jsonl"),
                         memory_path=str(tmp / "mem.json"), mute_skill_tts=False, speak_backend=False,
                         vlm_enabled=False, input_pivot="none", look_then_ask="0", bring_ask="0",
                         bt_goal="0", fetch_guard="0", **extra)
    from robot_agent.observe.llm import RecordingLLM
    # one scripted answer for every LLM call; RecordingLLM = the path a real LLMobj already takes
    loop._llm_client = RecordingLLM(FakeLLM(default=READ))
    plan = steps(f"MoveTo {DS}", "Find mug", "Pick mug", f"MoveTo {DT}", f"Place {DT}")
    loop._make_planner = lambda: ScriptedPlanner(plan)     # the plan is fixed, no embodiplan
    return loop


def main():
    tmp = Path(tempfile.mkdtemp(prefix="events_demo_"))
    os.environ["ROBOT_AGENT_DATA_DIR"] = str(tmp / "data")  # where the record is written
    os.environ["ROBOT_AGENT_HOST"] = "demo"
    env = load_env()
    st = FakeState(tmp)
    import robot_agent.core.planning.assist_loop as AL
    import robot_agent.core.planning.loop as LP
    import robot_agent.skill_configs as sc
    import robot_agent.state as state_mod
    from robot_agent.core import run_control
    from robot_agent.core.unified_agent import _serialize_result
    from robot_agent.interact.run_manager import reset_manager
    from robot_agent.observe import record as R
    from robot_agent.observe import replay as RP
    with mock.patch.object(state_mod, "current", lambda: st), mock.patch.object(AL, "current", lambda: st), \
         mock.patch.object(LP, "current", lambda: st), mock.patch.object(AL, "host_id", lambda: "demo"), \
         mock.patch.object(LP, "host_id", lambda: "demo"), mock.patch.object(sc, "ENV", env), \
         mock.patch.object(AL, "reconcile_world", lambda node, world, threshold=0.8: world):
        reset_manager()
        loop = build_loop(tmp, env)
        mgr = run_control.manager()
        from robot_agent.api.event_stream import follow
        followed = []
        stop_follow = follow(mgr, followed.append)                      # what /ws/events does: sees every later run
        run = mgr.start(goal=TASK, user_id="alice", role="owner").run   # one run_id for everything
        seen = []
        run.subscribe(seen.append)                                      # a late subscriber: misses run_state "running"
        run_control.begin_run()
        R.note_loop(R.instrument(loop), TASK, "en", kwargs={})          # the context row, for replay
        status = None
        for ev in loop.run_blocking(TASK, "en"):
            ev = run.publish(_serialize_result(ev))                     # publish = every subscriber sees it
            status = ev.get("status", status) if ev["event"] == "done" else status
        mgr.finish(run.run_id, ok=status == "success", outcome=status)
        print("run_id", run.run_id, "outcome", status)
        stop_follow()
        print("events: late subscriber", len(seen), "| follow() from before the start", len(followed))
        print("first followed:", followed[0]["event"], followed[0].get("state"), "| run_ids equal:",
              {e["run_id"] for e in followed} == {run.run_id})
        print("event names:", [e["event"] for e in seen])
        path = tmp / "data" / "run_records" / "demo" / run.run_id / "record.jsonl"
        rows = R.read_rows(path)
        print("record rows:", len(rows), dict(collections.Counter(r["kind"] for r in rows)))
        print("first row keys:", sorted(rows[0]))
        llm = next(r for r in rows if r["kind"] == "llm")
        print("first llm row keys:", sorted(llm))
        sk = [r for r in rows if r["kind"] == "skill"]
        print("skills:", [(r["skill"], r["result"]["ok"]) for r in sk if not r.get("depth")])
        for mode in ("plan", "exec"):
            res = RP.replay(run.run_id, mode, data_dir=tmp / "data")
            print(res.summary().splitlines()[0], "| unused llm", res.unused_llm, "unused skills", res.unused_skills)
        # a record without its llm rows: replay cannot answer the model any more
        bad = tmp / "bad.jsonl"
        bad.write_text("\n".join(json.dumps(r) for r in rows if r["kind"] != "llm"), encoding="utf-8")
        res = RP.replay(bad, "exec")
        print("without llm rows:", res.summary().splitlines()[0], "|", (res.error or "")[:110].replace("\n", " "))
        # the same task with option trace on and a first pick that fails
        tloop = build_loop(tmp, env, FlakyRobot, trace="1", trace_dir=str(tmp / "tr"))
        list(tloop.run_blocking(TASK, "en"))
        trows = [json.loads(x) for x in next((tmp / "tr").rglob("trace.jsonl")).read_text().splitlines()]
        print("trace rows:", len(trows), dict(collections.Counter(r["k"] for r in trows)))
        rec = next(r for r in trows if r["k"] == "recovery")
        print("recovery row:", {k: rec[k] for k in ("step", "action", "object", "code", "chose")})
        lrow = next(r for r in trows if r["k"] == "llm")
        print("llm trace row:", {k: lrow[k] for k in ("purpose", "prompt_chars", "reply_chars")})
        reset_manager()


if __name__ == "__main__":
    main()
