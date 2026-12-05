"""A skill a Stop cut or ended is like one that never answered: a take is applied (the hand errs toward holding), a release
is not, and the operator is told to check the hand. Every path that runs skills; packs with and without the effect hook."""

import asyncio
import types

import pytest

from fakes import FakeLLM, FakeRobot, ScriptedPlanner, run_task, steps
from robot_agent.api import skills as skills_api
from robot_agent.contract import skill_verdict
from robot_agent.core import run_control
from robot_agent.core.planning import loop as planner_loop
from robot_agent.core.skill_registry import SkillDef, SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent
from robot_agent.interact.run_manager import reset_manager

STOP_IN: dict = {}          # skill name -> the answer it gives after Stop was pressed while it ran


def _skill(name):
    def run(node=None, **params):
        if name not in STOP_IN:
            return {'isdone': True}
        run_control.request_cancel()
        return STOP_IN[name]
    return run


find, pick, place, say = map(_skill, ('find', 'pick', 'place', 'say'))


def pack_hook(world, skill, params, result, node):
    """Like a robot pack's hook: no answer reads as success, a failed one changes nothing."""
    if result is not None and not result.get('isdone'):
        return
    if skill == 'pick':
        world.holding = params.get('inputs')
    elif skill == 'place':
        world.holding = None


@pytest.fixture(params=['model', 'hook'])
def robot(request, agent_state, tmp_path, monkeypatch):
    reset_manager()
    run_control._CANCEL.clear()
    STOP_IN.clear()
    if request.param == 'hook':
        monkeypatch.setattr(planner_loop, '_robot_namemap', lambda: types.SimpleNamespace(apply_skill_effect=pack_hook))
    reg = SkillRegistry(tmp_path)
    for name in ('find', 'pick', 'place', 'say'):
        reg.register_internal(name, __name__)
    reg.register_plan('fetch', 'find::mug\npick::mug')
    reg.register_plan('put', 'place::shelf')
    agent_state.sr = reg
    agent_state.dm = types.SimpleNamespace(_ros_node=None, _connects={})
    agent_state.agent = UnifiedAgent(reg, agent_state.dm)
    monkeypatch.setattr(skills_api, 'current', lambda: agent_state)
    yield agent_state
    reset_manager()
    run_control._CANCEL.clear()


def direct(state, plan):
    async def collect():
        return [event async for event in state.agent.run_direct(plan)]
    return asyncio.run(collect())


def post(state, plan):
    """``POST /skill/<name>`` for a one-skill plan line."""
    name, value = plan.split('::')
    return skills_api.execute_skill(name, {'inputs': value})


def open_loop(state, plan):
    """The step runner of the open-loop path."""
    name, value = plan.split('::')
    return state.agent._exec_task((name, value), None, {})


PATHS = {
    'POST /skill': lambda s, take: post(s, 'pick::mug' if take else 'place::shelf'),
    'structured': lambda s, take: direct(s, 'pick::mug' if take else 'place::shelf'),
    'open loop': lambda s, take: open_loop(s, 'pick::mug' if take else 'place::shelf'),
    'plan skill': lambda s, take: post(s, 'fetch::' if take else 'put::'),
    'plan skill in a run': lambda s, take: direct(s, 'fetch::' if take else 'put::'),
    '&& group': lambda s, take: direct(s, 'say::hi && pick::mug' if take else 'say::hi && place::shelf'),
}


@pytest.mark.parametrize('answer', [{'isdone': False, 'msg': 'cancelled'}, {'isdone': True}, None], ids=['failed', 'ok', 'none'])
@pytest.mark.parametrize('path', PATHS)
def test_a_pick_cut_by_stop_errs_toward_holding(robot, path, answer):
    STOP_IN['pick'] = answer
    PATHS[path](robot, True)
    assert robot.world.holding == 'mug'


@pytest.mark.parametrize('answer', [{'isdone': False, 'msg': 'cancelled'}, {'isdone': True}, None], ids=['failed', 'ok', 'none'])
@pytest.mark.parametrize('path', PATHS)
def test_a_release_cut_by_stop_never_empties_the_hand(robot, path, answer):
    robot.world.holding = 'mug'
    STOP_IN['place'] = answer
    PATHS[path](robot, False)
    assert robot.world.holding == 'mug'


def test_the_answer_and_a_run_event_tell_the_operator_to_check_the_hand(robot):
    STOP_IN['pick'] = {'isdone': True}
    run = run_control.manager().start('fetch').run
    seen = []
    run.subscribe(seen.append)
    out = post(robot, 'pick::mug')
    assert not skill_verdict(out).ok and out['code'] == 'cancelled' and 'check the hand' in out['msg']
    told = [e for e in seen if e['event'] == 'check_hand']
    assert told and told[0]['skill'] == 'pick' and 'check the hand' in told[0]['msg']
    assert told[0]['origin'] == 'run_manager'                       # the origin the run's socket forwards


def test_a_skill_that_no_stop_touched_answers_as_before(robot):
    assert post(robot, 'pick::mug') == {'isdone': True}


# ── the planning loops ─────────────────────────────────────────────────────
DS, DT = "desk@study room", "dining table@kitchen"
UNDERSTOOD = {"status": "clear", "reason": "", "question": "",
              "goals": [{"type": "on", "object": "mug", "from": "", "to": "dining table"}]}


class CutPick(FakeRobot):
    """The mug is grasped, then Stop is pressed and the skill reports it was cancelled."""

    def _exec(self, skill, o, params):
        out = super()._exec(skill, o, params)
        if skill == "pick":
            run_control.request_cancel()
            return {"isdone": False, "msg": "cancelled"}
        return out


class Registry(SkillRegistry):
    """The real registry (it keeps the belief of a cut skill) whose skills are the fake robot's."""

    def __init__(self, bot, data_dir):
        super().__init__(data_dir)
        self.bot = bot

    def get(self, name):
        return SkillDef(name=name, type='internal')

    def _run_code(self, skill, name, params, node, log_fn):
        return self.bot.execute(name, params, node, log_fn)


@pytest.fixture
def run_started():
    reset_manager()
    run_control._CANCEL.clear()
    yield lambda: (run_control.manager().start("Put the mug on the dining table."), run_control.begin_run())
    reset_manager()
    run_control._CANCEL.clear()


def test_the_assist_loop_keeps_a_cut_grasp(run_started, make_assist, env, agent_state, tmp_path):
    robot = CutPick(env, {"mug": DS})
    loop = make_assist(robot, FakeLLM(default=UNDERSTOOD),
                       ScriptedPlanner(steps(f"MoveTo {DS}", "Find mug", "Pick mug", f"MoveTo {DT}", f"Place {DT}")))
    loop.sr = Registry(robot, tmp_path)
    run_started()
    run_task(loop, "Put the mug on the dining table.", max_events=3000)
    assert agent_state.world.holding


def test_the_closed_loop_keeps_a_cut_grasp(run_started, agent_state, tmp_path, monkeypatch, env):
    import robot_agent.core.planning.loop as LP
    import robot_agent.skill_configs as sc
    monkeypatch.setattr(sc, "ENV", env)
    monkeypatch.setattr(LP, "reconcile_world", lambda node, world, threshold=0.8: world)
    agent = types.SimpleNamespace(skill_registry=Registry(CutPick(env, {"mug": DT}, start=DT), tmp_path),
                                  device_manager=types.SimpleNamespace(_ros_node=None),
                                  _llm_cfg={"name": "fake", "url": None, "model": "scripted"})
    loop = LP.ClosedLoop(agent, log_dir=str(tmp_path / "runs"), live_path=str(tmp_path / "l.jsonl"),
                         mute_skill_tts=False, speak_backend=False, vlm_enabled=False)
    loop._make_planner = lambda: ScriptedPlanner(steps("Find mug", "Pick mug", "Wait"))
    run_started()
    run_task(loop, "pick up the mug", max_events=3000)
    assert agent_state.world.holding
