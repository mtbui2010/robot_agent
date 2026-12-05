"""Stop always stops the robot at once, also inside a skill the manifest declares ``interruptible: false`` (owner decision,
docs/run_manager.md "Stop latency"). Fake robot and planner, no ROS, no LLM."""
import types

import pytest

from fakes import FakeLLM, FakeRobot, FakeSkillRegistry, ScriptedPlanner, done, run_task, steps
from robot_agent.api import agent as agent_api
from robot_agent.core import run_control
from robot_agent.interact.run_manager import reset_manager

DS, DT = "desk@study room", "dining table@kitchen"
PLAN = steps(f"MoveTo {DS}", "Find mug", "Pick mug", f"MoveTo {DT}", f"Place {DT}")
UNDERSTOOD = {"status": "clear", "reason": "", "question": "",
              "goals": [{"type": "on", "object": "mug", "from": "", "to": "dining table"}]}

# every way a run is cancelled through the run manager
STOPS = {
    "spoken stop": lambda run: run_control.manager().inject(run.run_id, "stop"),
    "POST /runs/{id}/cancel": lambda run: agent_api.cancel_one_run(run.run_id, None),
    "observer socket": lambda run: run_control.manager().cancel(run.run_id, role=None, user_id=""),
    "stop button": lambda run: run_control.request_cancel(),
}


class Node:
    """The CustomNode surface run_control touches."""

    def __init__(self):
        self.cancels = 0

    def cancel_all(self):
        self.cancels += 1
        return {"cancelled": ["arm"]}

    def clear_cancel(self):
        pass


@pytest.fixture
def node(monkeypatch):
    reset_manager()
    run_control._CANCEL.clear()
    made = Node()
    monkeypatch.setattr(run_control, "_node", lambda node=None: made)
    yield made
    reset_manager()
    run_control._CANCEL.clear()


class StoppedInPick(FakeRobot):
    """Presses ``stop`` while its Pick runs and notes whether the robot's goals were cancelled before the Pick returned."""

    def __init__(self, env, node, stop, mug=DS, start="entrance"):
        super().__init__(env, {"mug": mug}, start=start)
        self.node, self.stop, self.cancelled_inside = node, stop, None

    def _exec(self, skill, o, params):
        if skill == "pick":
            self.stop(run_control.current_run())
            self.cancelled_inside = self.node.cancels
        return super()._exec(skill, o, params)


def _check(node, loop, robot):
    run = run_control.manager().start("Put the mug on the dining table.").run
    events = []
    run.subscribe(events.append)
    run_control.begin_run()
    result = done(run_task(loop, "Put the mug on the dining table.", max_events=3000))
    assert robot.cancelled_inside == 1                                  # at once, not when the Pick has ended
    assert result["status"] in ("aborted", "cancelled")
    assert [t for t in robot.trace if t[0] == "place"] == []
    assert not any(e["event"] == "run_stop_deferred" for e in events)


@pytest.mark.parametrize("path", STOPS)
def test_the_assist_loop_pick_is_cut_at_once(node, make_assist, env, path):
    robot = StoppedInPick(env, node, STOPS[path])
    _check(node, make_assist(robot, FakeLLM(default=UNDERSTOOD), ScriptedPlanner(PLAN)), robot)


@pytest.mark.parametrize("path", STOPS)
def test_the_closed_loop_pick_is_cut_at_once(node, agent_state, tmp_path, monkeypatch, env, path):
    import robot_agent.core.planning.loop as LP
    import robot_agent.skill_configs as sc
    monkeypatch.setattr(sc, "ENV", env)
    monkeypatch.setattr(LP, "reconcile_world", lambda node, world, threshold=0.8: world)
    robot = StoppedInPick(env, node, STOPS[path], mug=DT, start=DT)      # no drive: this loop plans no search
    agent = types.SimpleNamespace(skill_registry=FakeSkillRegistry(robot), device_manager=types.SimpleNamespace(_ros_node=None),
                                  _llm_cfg={"name": "fake", "url": None, "model": "scripted"})
    loop = LP.ClosedLoop(agent, log_dir=str(tmp_path / "runs"), live_path=str(tmp_path / "l.jsonl"),
                         mute_skill_tts=False, speak_backend=False, vlm_enabled=False)
    loop._make_planner = lambda: ScriptedPlanner(steps("Find mug", "Pick mug", "Wait"))
    _check(node, loop, robot)


def test_the_manifest_flag_is_still_accepted():
    from robot_agent.contract import Manifest
    from pathlib import Path
    manifest = Manifest.from_yaml(Path(__file__).parent / "fixtures" / "contract" / "manifest_kaair.yaml")
    assert manifest.skill("pick").interruptible is False
