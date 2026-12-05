"""A failed, unanswered or unreadable read of the hand sensor is "unknown", never "the hand is empty"."""

import types

import pytest

from fakes import FakeLLM, FakeRobot, ScriptedPlanner, done, run_task, steps
from robot_agent.contract import FailureCode, Manifest, NamemapAdapter, NoAnswer, SkillResult, sensor_reading
from robot_agent.core.planning.base import WorldState
from robot_agent.core.planning.phases.exec_helpers import ExecHelpers
from robot_agent.core.planning.robot import RobotView, run_skill
from robot_agent.core.planning.step_ladder import StepLadder
from robot_agent.core.planning.verify import StepVerifier

# what a sensor skill answers when it could not look: an exception caught by a decorator, a server error, no
# answer, no verdict, a device / software code
UNREADABLE = [
    {"isdone": False, "msg": "'Exception in grasp_succeed': bad frame"},
    {"isdone": False, "msg": "500 Server Error"},
    {"isdone": False, "code": "perception_unavailable"},
    {"isdone": False, "code": "unknown", "msg": "something else"},
    {"isdone": False, "code": "cancelled"},
    {"isdone": False, "code": "estop"},
    {"isdone": None},
    {"msg": "hello"},
    {},
    None,
]
EMPTY = [{"isdone": False}, {"ok": False}, {"isdone": False, "code": "grasp_failed", "msg": "the gripper is empty"},
         {"isdone": False, "msg": "nothing in the gripper"}, {"isdone": False, "frac_near": 0.0}]


@pytest.mark.parametrize("raw", UNREADABLE)
def test_a_failed_read_is_unknown(raw):
    assert sensor_reading(raw) is None


@pytest.mark.parametrize("raw", EMPTY)
def test_a_clear_no_is_still_empty(raw):
    assert sensor_reading(raw) is False


@pytest.mark.parametrize("raw", [{"isdone": True}, {"ok": True}, SkillResult(True)])
def test_a_clear_yes_is_holding(raw):
    assert sensor_reading(raw) is True


def _view():
    manifest = Manifest.from_dict({"robot": "r", "skills": [
        {"name": "pick", "action": "Pick", "verify": [{"kind": "sensor", "skill": "grip_check"}]},
        {"name": "place", "action": "Place",
         "verify": [{"kind": "sensor", "skill": "grip_check", "expect": False}]}]})
    return RobotView(NamemapAdapter(types.ModuleType("nm"), manifest))


def _registry(raw):
    return types.SimpleNamespace(execute=lambda *a, **k: raw)


def _sense(raw):
    return lambda skill: run_skill(_registry(raw), skill, {}, None, raise_errors=True)


@pytest.mark.parametrize("raw", UNREADABLE)
def test_reconcile_keeps_the_held_object_after_a_failed_read(raw):
    world = WorldState(holding="cup")
    _view().reconcile(world, sense=_sense(raw))
    assert world.holding == "cup"


@pytest.mark.parametrize("raw", UNREADABLE)
def test_a_decision_after_a_failed_read_keeps_the_default(raw):
    host = types.SimpleNamespace(robot=_view(), sr=_registry(raw))
    assert ExecHelpers._holding(host, None, True) is True
    assert ExecHelpers._holding(host, None, False) is False


def _verify(action, raw):
    verifier = StepVerifier(False, set(), robot=_view(), sensor=_sense(raw))
    layers = verifier.verify({"action": action, "object": "cup"}, SkillResult(True), WorldState(), None)
    return next(v for v in layers if v.layer == "sensor")


@pytest.mark.parametrize("raw", UNREADABLE)
def test_a_failed_read_never_confirms_a_release(raw):
    assert _verify("Place", raw).unknown


def test_a_clear_no_still_confirms_a_release():
    layer = _verify("Place", {"isdone": False})
    assert layer.ok and not layer.unknown


@pytest.mark.parametrize("raw", [{"isdone": False, "msg": "500 Server Error"}, {}, None])
def test_a_failed_read_still_does_not_confirm_a_pick(raw):
    assert not _verify("Pick", raw).ok          # as before: only stricter


class _Ladder(StepLadder, ExecHelpers):
    def __init__(self, answers):
        answers = list(answers)
        self.robot = _view()
        self.sr = types.SimpleNamespace(execute=lambda *a: answers.pop(0))
        self.cfg = {}
        self.finished = []

    def _finish(self, r, status, msg="", **kw):
        self.finished.append((status, msg))
        return {"type": "done"}


BROKEN = {"isdone": False, "msg": "'Exception in grip_check': no frame"}


@pytest.mark.parametrize("sensor_only, answers", [
    (False, [BROKEN]), (True, [BROKEN]), (True, [{"isdone": True}, BROKEN])])
def test_a_failed_pick_with_an_unreadable_hand_stops_and_keeps_something_held(sensor_only, answers):
    ladder = _Ladder(answers)
    run = types.SimpleNamespace(world=WorldState(), sensor_only=sensor_only, node=None)
    steps = ladder._recover_pick(run, {"action": "Pick", "object": "cup"}, "failed", None)
    with pytest.raises(StopIteration) as stop:
        while True:
            next(steps)
    assert stop.value.value[1] == ""
    assert ladder.finished[0][0] == "failed" and "cannot read my gripper" in ladder.finished[0][1]
    assert run.world.holding == "unknown object (picking cup)"


def test_a_sensor_exception_without_a_message_is_not_an_empty_hand(tmp_path):
    from robot_agent.core.skill_registry import SkillDef, SkillRegistry
    skill = SkillDef(name="grip_check", type="internal", module_path=__name__, func_name="_raises_silently")
    answer = SkillRegistry._run_code(None, skill, "grip_check", {}, None, None)
    assert sensor_reading(answer) is None


def _raises_silently(node=None):
    assert False


def test_the_code_of_a_failed_read_is_never_the_empty_hand():
    for code in FailureCode:
        want = False if code in (FailureCode.GRASP_FAILED, FailureCode.DROPPED, FailureCode.UNKNOWN) else None
        assert sensor_reading({"isdone": False, "code": code.value}) is want, code


# ── review of 2026-12-05: real pack answers, a stopped call, no Pick retry with a full or unread hand ──
# what symbolic_robot's grasp_check really answers with an empty hand (domains factory, home)
SYMBOLIC_EMPTY = [{"isdone": False, "msg": "empty", "holding": False}, {"holding": False, "isdone": False, "msg": "ok"}]


@pytest.mark.parametrize("raw", SYMBOLIC_EMPTY)
def test_a_no_that_says_holding_false_is_empty(raw):
    assert sensor_reading(raw) is False
    assert sensor_reading(run_skill(_registry(raw), "grip_check", {}, None, raise_errors=True)) is False


def test_holding_false_beside_a_device_code_is_still_unknown():
    assert sensor_reading({"isdone": False, "code": "hw_fault", "msg": "no arm", "holding": False}) is None


@pytest.mark.parametrize("domain", ["factory", "home"])
def test_the_real_symbolic_empty_hand_reads_empty(domain):
    skills = pytest.importorskip(f"symbolic_robot.domains.{domain}.configs.ra_skills")
    assert sensor_reading(skills.grasp_check()) is False


# a call that a Stop cut (stopped_work.unanswered): a NoAnswer that keeps the code the skill had
CUT = NoAnswer(isdone=False, code="grasp_failed", msg="stopped; the gripper is empty")


@pytest.mark.parametrize("raw", [CUT, NoAnswer(isdone=False), {"isdone": False, "code": "cancelled", "msg": "stopped"}])
def test_an_answer_cut_by_a_stop_is_unknown(raw):
    assert sensor_reading(raw) is None
    assert sensor_reading(run_skill(_registry(raw), "grip_check", {}, None, raise_errors=True)) is None


class _FullHand(FakeRobot):
    """A Pick that fails with `code` while the hand sensor answers `hand`."""

    def __init__(self, env, objects, code, hand):
        super().__init__(env, objects)
        self.code, self.hand = code, hand

    def execute(self, skill, params, node=None, log_fn=None):
        if skill == "grasp_succeed" and any(t[0] == "pick" for t in self.trace):
            return dict(self.hand)
        if skill == "pick":
            self.trace.append(("pick", params.get("inputs"), False, ""))
            return {"isdone": False, "code": self.code, "msg": "the pick failed"}
        return super().execute(skill, params, node, log_fn)


DESK, TABLE = "desk@study room", "dining table@kitchen"
APPLE = {"status": "clear", "reason": "", "question": "",
         "goals": [{"type": "on", "object": "apple", "from": "desk", "to": "dining table"}]}
BRING = steps(f"MoveTo {DESK}", "Find apple", "Pick apple", f"MoveTo {TABLE}", f"Place {TABLE}")
TASK = "Bring the apple from the desk to the dining table."


def _picks(robot):
    return [t[0] for t in robot.trace].count("pick")


# NOT FIXED (needs the owner's permission): the health wait retries inside RecoverPhase._apply_policy, before any
# ladder, and that body is pinned to tests/legacy_ref/s14_recover.py
WAITS = pytest.mark.xfail(strict=True, reason="OPEN: the health wait still retries a Pick without reading the hand")


@pytest.mark.parametrize("hand", [{"isdone": True}, BROKEN], ids=["full", "unread"])
@pytest.mark.parametrize("code", [pytest.param("perception_unavailable", marks=WAITS), pytest.param("busy", marks=WAITS),
                                  "grasp_failed", "absent", "unknown", "timeout"])
def test_a_failed_pick_is_never_retried_while_the_hand_is_full_or_unread(make_assist, env, agent_state, code, hand):
    robot = _FullHand(env, {"apple": DESK}, code, hand)
    events = run_task(make_assist(robot, FakeLLM(APPLE), ScriptedPlanner(BRING, replans=[BRING[1:]])), TASK)
    assert _picks(robot) == 1
    assert done(events)["status"] == "failed" and agent_state.world.holding == "unknown object (picking apple)"


def test_a_failed_pick_with_an_empty_hand_is_still_retried(make_assist, env):
    robot = _FullHand(env, {"apple": DESK}, "perception_unavailable", {"isdone": False})
    run_task(make_assist(robot, FakeLLM(APPLE), ScriptedPlanner(BRING)), TASK)
    assert _picks(robot) > 1
