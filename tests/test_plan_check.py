"""The plan check of a structured plan (docs/plan_check.md): read as a direct run reads it, judged by the action model."""

import json

import pytest

from robot_agent.core.planning.plan_check import CheckRobot, check_plan
from robot_agent.core.planning.robot import RobotView
from robot_agent.core.skill_registry import SkillRegistry

ENV = {'dining table': {}, 'shelf': {}, 'drawer': {'openable': True}}
GOOD = 'move::dining table\nfind::cup\npick::cup\nmove::shelf\nplace::shelf'
SKILLS = ('move', 'find', 'pick', 'place', 'open_drawer', 'close_drawer', 'llm', 'ask', 'lift')


@pytest.fixture
def view():
    return RobotView.load('fakebot')


@pytest.fixture
def registry(tmp_path):
    reg = SkillRegistry(tmp_path)
    for name in SKILLS:
        reg.register_internal(name, 'no.such.module')           # a check never runs it
    reg._skills['move'].aliases = ['go']
    reg.register_plan('tidy', 'pick::cup')
    return reg


@pytest.fixture
def check(view, registry):
    robot = CheckRobot(view=view, find_skill=registry.get, env=ENV, devices=frozenset({'gripper'}))
    return lambda plan: check_plan(plan, robot)


def codes(out):
    return [(p['line'], p['code']) for p in out['problems']]


def unchecked(out):
    return [u['line'] for u in out['unchecked']]


def test_a_complete_plan_passes(check):
    assert check(GOOD) == {'ok': True, 'checked': True, 'problems': [], 'unchecked': [],
                           'skills': ['move', 'find', 'pick', 'place'], 'missing_skills': [],
                           'places': ['dining table', 'shelf'], 'holding_at_end': []}


def test_a_precondition_that_does_not_hold_names_its_line_and_step(check):
    out = check('find::cup\npick::cup\nplace::shelf\n')
    assert out['ok'] is False and out['checked'] is True and codes(out) == [(3, 'precondition')]
    assert out['problems'][0]['step'] == 'place::shelf' and 'MoveTo' in out['problems'][0]['message']


def test_a_plan_starts_with_empty_hands(check):
    assert codes(check('move::shelf\nplace::shelf')) == [(2, 'precondition')]


def test_a_plan_that_ends_holding_is_not_ok(check):
    out = check('find::cup\npick::cup\nmove::shelf')
    assert out['holding_at_end'] == ['cup'] and codes(out) == [(2, 'holding_at_end')] and out['ok'] is False


def test_an_unknown_skill_is_missing(check):
    out = check('move::shelf\nfly::shelf')
    assert out['missing_skills'] == ['fly'] and codes(out) == [(2, 'unknown_skill')] and out['ok'] is False
    assert out['skills'] == ['move', 'fly']


def test_markers_spoken_names_aliases_and_comment_lines_are_read_as_a_run_reads_them(check):
    out = check('# fetch the cup\n\n%이동->go::식탁->dining table\n!find::컵->cup\n%pick::cup\nmove::shelf\nplace::cup>>shelf')
    assert out['ok'] and out['checked'], out
    assert out['skills'] == ['go', 'find', 'pick', 'move', 'place'] and out['places'] == ['dining table', 'shelf']


def test_a_literal_backslash_n_splits_steps_and_keeps_the_line_number(check):
    assert codes(check('find::cup\\npick::cup\nplace::shelf')) == [(2, 'precondition')]


@pytest.mark.parametrize('line', [
    'move::shelf  # to the shelf',      # a run passes the comment to the skill
    '# move::shelf',                    # a run tries the skill "# move"
    'move shelf',                       # a run skips the line without a word
    '---',
    'move::shelf && wait',              # a run drops the part without a word
    '::shelf',
    'move::식탁->',
    "move::inputs=식탁->shelf",
])
def test_what_a_run_would_not_do_as_written_is_a_syntax_problem(check, line):
    out = check('move::dining table\n' + line)
    assert (2, 'syntax') in codes(out) and out['ok'] is False, out


def test_a_hash_inside_a_value_is_not_a_comment(check):
    assert check("move::inputs='shelf #3'")['problems'] == []


@pytest.mark.parametrize('plan', ['', '  \n# only a comment\n'])
def test_a_plan_with_no_steps_is_a_syntax_problem(check, plan):
    assert codes(check(plan)) == [(1, 'syntax')]


def test_parallel_steps_must_hold_without_each_other(check):
    assert codes(check('find::cup && pick::cup\nmove::shelf\nplace::shelf')) == [(1, 'precondition')]
    assert codes(check('find::cup\npick::cup && pick::cup\nmove::shelf\nplace::shelf')) == [(2, 'precondition')]
    assert check('move::dining table && find::cup\npick::cup\nmove::shelf\nplace::shelf')['ok']


def test_a_skill_with_no_rules_and_no_effects_is_unchecked_and_changes_nothing(check):
    out = check('find::cup\npick::cup\nllm::hello\nmove::shelf\nplace::shelf')
    assert out['ok'] and not out['checked'] and unchecked(out) == [3]
    held = check('find::cup\npick::cup\nllm::hello')
    assert held['holding_at_end'] == ['cup'] and held['ok'] is False


@pytest.mark.parametrize('opaque', ['lift::0.5', 'tidy::', 'gripper::open', 'move::{answer}'])
def test_after_a_step_with_unknown_effects_nothing_is_guessed(check, opaque):
    out = check(f'find::cup\npick::cup\n{opaque}')
    assert out['holding_at_end'] == [] and out['problems'] == [] and not out['checked'] and unchecked(out) == [3], out
    later = check(f'{opaque}\nplace::shelf')
    assert later['problems'] == [] and unchecked(later) == [1, 2], later


def test_a_later_pick_and_place_settles_the_hand_again(check):
    out = check('lift::1\nfind::cup\npick::cup\nllm::x')
    assert out['holding_at_end'] == ['cup'] and codes(out) == [(3, 'holding_at_end')]


def test_a_forced_failure_ends_the_run_there(check):
    out = check('find::cup\n~pick::cup\nplace::nowhere\nfly::x')
    assert unchecked(out) == [2, 3] and out['holding_at_end'] == [] and codes(out) == [(4, 'unknown_skill')]


def test_a_step_whose_failure_is_ignored_is_not_a_problem(check):
    out = check('!place::shelf\nmove::shelf')
    assert out['problems'] == [] and unchecked(out) == [1]


@pytest.mark.parametrize('step', ['find::cup,can', 'find::cup@table', 'move::x=1, y=2', 'move::table, mode=left'])
def test_arguments_the_model_cannot_compare_are_unchecked(check, step):
    out = check(f'{step}\npick::cup\nmove::shelf\nplace::shelf')
    assert out['problems'] == [] and 1 in unchecked(out), out


def test_putting_into_an_openable_place_needs_it_open(check):
    closed = check('move::dining table\nfind::cup\npick::cup\nmove::drawer\nplace::drawer')
    assert codes(closed) == [(5, 'precondition')] and 'Open' in closed['problems'][0]['message'], closed
    opened = check('move::drawer\nopen_drawer::drawer\nmove::dining table\nfind::cup\npick::cup\n'
                   'move::drawer\nplace::drawer')
    assert opened['ok'] and opened['checked'], opened


def test_a_robot_with_no_move_is_not_asked_to_move(view, registry, monkeypatch):
    without = view.plan_actions - {'MoveTo'}
    monkeypatch.setattr(RobotView, 'plan_actions', property(lambda self: without))
    robot = CheckRobot(view=view, find_skill=registry.get, env={}, devices=frozenset())
    out = check_plan('find::cube\npick::cube\nplace::cylinder', robot)
    assert out['ok'] and not out['checked'] and unchecked(out) == [3] and out['holding_at_end'] == []
    assert out['places'] == []


def test_without_a_manifest_nothing_is_judged(registry):
    robot = CheckRobot(view=None, find_skill=registry.get, env={}, devices=frozenset())
    out = check_plan('pick::cup\nfly::x', robot)
    assert unchecked(out) == [1] and out['missing_skills'] == ['fly'] and out['holding_at_end'] == []


@pytest.mark.parametrize('plan', [
    "llm::inputs='hi', api_key='sk-typed-secret-123'",
    'llm::api_key=sk-typed-secret-123',
    "llm::url='http://me:sk-typed-secret-123@host/'",
    'sk-typed-secret-123',
    'move::shelf # sk-typed-secret-123',
    "move::x=1, token='sk-typed-secret-123'",
    "llm::api_key='sk-typed-secret-123', inputs={answer}",
])
def test_a_typed_secret_is_not_repeated(check, plan):
    assert 'sk-typed-secret' not in json.dumps(check(plan))


def test_arguments_are_never_evaluated(check, tmp_path):
    mark = tmp_path / 'ran'
    check(f"move::x=open('{mark}','w')\nmove::inputs=__import__('os').system('touch {mark}')")
    assert not mark.exists()


def test_a_declared_pack_rule_is_judged_without_touching_the_active_rules(view, registry):
    from robot_agent.core.pack import action_rules
    from robot_agent.core.planning import action_model
    from robot_agent.core.planning.base import WorldState
    rules = action_rules.Rules(declared={'Seat': {'rules': 'declared', 'pre': ['holding(*)']}},
                               predicates={'holding': {'kind': 'fact'}})
    world = WorldState()
    world.facts = {'holding': set()}
    found = action_model.check({'action': 'Seat'}, world, rules=rules, actions=['Seat'])
    assert [v.code for v in found] == ['pre_holding'] and action_rules.active() is action_rules.EMPTY
