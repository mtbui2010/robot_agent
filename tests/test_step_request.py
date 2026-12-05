"""Planner ``steps``: a sentence (any language) becomes a plan of skill steps; only what was said is used.

The model's replies are recorded stubs; the checks on them are the code under test."""

import asyncio
import types

import pytest
from fakes import FakeLLM

from robot_agent.core import model_steps
from robot_agent.core.planning import step_request
from robot_agent.core.skill_registry import SkillRegistry
from robot_agent.core.unified_agent import UnifiedAgent

TABLE = {'multi': {'skill': 'policy', 'table': [
    {'action': 'open', 'object': 'drawer', 'part': p, 'prompt': f'open the {p} drawer'} for p in ('top', 'middle')]
    + [{'action': 'close', 'object': 'drawer', 'prompt': 'close the drawer'}]}}
SKILLS = {'move': 'MoveTo', 'pick': 'Pick', 'place': 'Place', 'open_drawer': 'Open'}
ENV = {'table@kitchen': {'aliases': ['kitchen table', '식탁']}, 'desk@study': {'aliases': ['desk']},
       'desk@office': {'aliases': ['desk']}}
CALLS = []


def policy(node=None, **params):
    CALLS.append(('policy', params['inputs']))
    return {'isdone': True}


def pick(node=None, **params):
    CALLS.append(('pick', params['inputs']))
    return {'isdone': True}


def step(action, obj='', obj_said='', part='', part_said='', place='', place_said=''):
    return {'action': action, 'object': obj, 'object_said': obj_said, 'part': part, 'part_said': part_said,
            'place': place, 'place_said': place_said}


@pytest.fixture(autouse=True)
def table(monkeypatch):
    CALLS.clear()
    monkeypatch.setattr(model_steps, 'declared', lambda: TABLE)


def understand(sentence, *steps, **reply):
    llm = FakeLLM({'status': 'clear', 'question': '', 'steps': list(steps), **reply})
    out = step_request.understand(llm, sentence, SKILLS, ENV)
    return out, llm


KO = '위 서랍 열고 컵 집어'
KO_STEPS = (step('open', 'drawer', '서랍', 'top', '위'), step('pick', 'cup', '컵'))


@pytest.mark.parametrize('sentence, steps', [
    (KO, KO_STEPS),
    ('Open the top drawer, then pick up the cup.',
     (step('open', 'drawer', 'drawer', 'top', 'top'), step('pick', 'cup', 'the cup'))),
])
def test_a_sentence_becomes_the_plan(sentence, steps):
    out, llm = understand(sentence, *steps)
    assert out == {'plan': 'open::drawer.top\npick::cup'}
    prompt, schema = llm.calls[0]
    assert sentence in prompt and 'open::drawer.top' in prompt and 'close::drawer' in prompt
    actions = schema['properties']['steps']['items']['properties']['action']['enum']
    assert {'open', 'close', 'move', 'pick', 'unsupported'} <= set(actions) and 'open_drawer' not in actions


@pytest.mark.parametrize('part_said', ['', '위쪽', '서랍'])
def test_a_part_the_words_do_not_say_is_not_invented(part_said):
    out, _ = understand('서랍 열어', step('open', 'drawer', '서랍', 'top', part_said))
    assert 'plan' not in out
    assert 'open::drawer.top' in out['question'] and 'open::drawer.middle' in out['question']


def test_a_place_that_was_not_said_is_dropped():
    out, _ = understand('pick up the cup', step('pick', 'cup', 'cup', place='kitchen table', place_said='kitchen'))
    assert out == {'plan': 'pick::cup'}


def test_a_said_place_is_grounded_to_the_environment():
    out, _ = understand('식탁 위 컵 집어', step('pick', 'cup', '컵', place='kitchen table', place_said='식탁'))
    assert out == {'plan': 'pick::cup@table@kitchen'}
    out, _ = understand('go to the kitchen table, put it on the kitchen table',
                        step('move', place='kitchen table', place_said='kitchen table'),
                        step('place', place='kitchen table', place_said='kitchen table'))
    assert out == {'plan': 'move::table@kitchen\nplace::table@kitchen'}


@pytest.mark.parametrize('place', ['desk', 'garage'])
def test_an_ambiguous_or_unknown_place_is_asked(place):
    out, _ = understand(f'go to the {place}', step('move', place=place, place_said=place))
    assert 'plan' not in out and place in out['question']


def test_a_said_place_with_a_learned_step_becomes_a_move_first():
    out, _ = understand('close the drawer at the kitchen table',
                        step('close', 'drawer', 'drawer', place='kitchen table', place_said='kitchen table'))
    assert out == {'plan': 'move::table@kitchen\nclose::drawer'}


def test_an_object_the_words_do_not_name_is_asked():
    out, _ = understand('그거 집어', step('pick', 'cup', '컵'))
    assert 'plan' not in out and out['question']


def test_an_unknown_combination_is_refused_with_the_list():
    out, _ = understand('open the fridge', step('open', 'fridge', 'fridge'))
    assert 'plan' not in out and 'open::drawer.top' in out['refused'] and 'close::drawer' in out['refused']


def test_what_the_robot_cannot_do_is_refused():
    out, _ = understand('make coffee', step('unsupported', 'coffee', 'coffee'))
    assert 'plan' not in out and 'coffee' in out['refused']


def test_an_unclear_sentence_is_asked():
    out, _ = understand('do the thing', status='unclear', question='What should I do?')
    assert out == {'question': 'What should I do?'}
    assert understand('hmm')[0]['question']


@pytest.fixture
def agent(agent_state, tmp_path, monkeypatch):
    reg = SkillRegistry(tmp_path)
    for name in ('policy', 'pick'):
        reg.register_internal(name, __name__)
    agent_state.sr = reg
    agent_state.agent = UnifiedAgent(reg, types.SimpleNamespace(_ros_node=None, _connects={}))
    monkeypatch.setattr(step_request, '_robot_words', lambda: (SKILLS, ENV))
    return agent_state.agent


def run(agent, monkeypatch, reply, **kw):
    llm = FakeLLM(reply)
    monkeypatch.setattr(step_request, '_llm', lambda agent: llm)

    async def collect():
        return [e async for e in agent.run(KO, lang='ko', planner='steps', **kw)]
    return asyncio.run(collect())


def test_the_planner_runs_the_plan_in_the_users_own_words(agent, monkeypatch):
    events = run(agent, monkeypatch, {'status': 'clear', 'steps': list(KO_STEPS)})
    assert CALLS == [('policy', 'open the top drawer'), ('pick', 'cup')]
    assert [e['plan'] for e in events if e['event'] == 'plan'] == ['open::drawer.top\npick::cup']
    assert not any(e['event'] == 'translated' for e in events)       # the evidence needs the words as said
    assert events[-1]['event'] == 'done' and events[-1]['success'] is True


def test_plan_only_moves_nothing(agent, monkeypatch):
    events = run(agent, monkeypatch, {'status': 'clear', 'steps': list(KO_STEPS)}, plan_only=True)
    assert not CALLS and events[-1]['event'] == 'done'


def test_a_question_moves_nothing(agent, monkeypatch):
    events = run(agent, monkeypatch, {'status': 'unclear', 'question': '어느 서랍이요?', 'steps': []})
    assert not CALLS
    assert events[-1] == {'event': 'done', 'success': False, 'status': 'question', 'ask': True,
                          'msg': '어느 서랍이요?', 'say': '어느 서랍이요?', 'say_lang': 'ko'}


def test_nothing_is_planned_while_work_a_stop_hit_still_runs(agent, monkeypatch):
    from robot_agent.core import run_control, stopped_work
    asked = []
    monkeypatch.setattr(step_request, '_llm', lambda agent: asked.append(1))
    with stopped_work.running('a made-up skill'):                # still in flight when Stop is pressed
        run_control.request_cancel()
        events = asyncio.run(_collect(agent.run(KO, lang='ko', planner='steps')))
    run_control._CANCEL.clear()
    assert not CALLS and not asked
    assert events[-1]['event'] == 'done' and events[-1]['success'] is False
    assert events[-1]['code'] == 'cancelled' and 'a made-up skill' in events[-1]['msg']


async def _collect(events):
    return [e async for e in events]


def test_a_failing_start_still_ends_with_a_done_event(agent, monkeypatch):
    from robot_agent.core import run_control

    def broken(*a, **k):
        raise RuntimeError('a made-up failure')
    monkeypatch.setattr(run_control, 'begin_run', broken)
    events = asyncio.run(_collect(agent.run(KO, lang='ko', planner='steps')))
    assert not CALLS and events[-1]['event'] == 'done' and events[-1]['success'] is False
    assert 'a made-up failure' in events[-1]['msg']


def test_the_start_runs_off_the_event_loop(agent, monkeypatch):
    import threading
    from robot_agent.core import run_control
    threads, real = [], run_control.begin_run
    monkeypatch.setattr(run_control, 'begin_run', lambda *a, **k: threads.append(threading.current_thread()) or real(*a, **k))
    run(agent, monkeypatch, {'status': 'clear', 'steps': list(KO_STEPS)}, plan_only=True)
    assert threads and threads[0] is not threading.main_thread()      # the loop runs in the main thread here
