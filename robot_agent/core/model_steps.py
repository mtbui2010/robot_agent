"""Model steps: a plan step ``verb::object.part`` that a learned policy of the robot performs.

The robot declares the table as data, per model, in its ``VLA_CONFIGS`` group (docs/model_steps.md)::

    'act': {'skill': 'pi0.5_act', 'prepare': 'vla_to_start', 'start_pose': [{'name': 'drawer', ...}],
            'table': [{'action': 'open', 'object': 'drawer', 'part': 'top',
                       'prompt': 'open the top drawer', 'start': 'drawer', 'done': 'stop'}]}

Rules: a registered skill of the same name wins; a combination the table does not hold is refused with the
supported list; a model step that fails (or is refused) stops the plan, which says which step and why and asks.
A robot without a table is not touched. Switch off: remove the ``table`` keys.
"""
from __future__ import annotations

import re

from ..safe_parse import parse_kwargs
from ..skill_configs import config_value
from ..spoken import SpokenError, split_params
from .config_readers import declare_reader

CONFIG_GROUP = 'VLA_CONFIGS'
declare_reader(CONFIG_GROUP, 'core/model_steps.py: the declared model steps')   # read by name in declared()
_OPTIONS = re.compile(r',\s*[A-Za-z_]\w*\s*=')       # where `target, key=value` splits
_FLAGS = '!~%'                                        # the step flags of a structured plan
_TABLE_PARAMS = ('inputs', 'start_pose', 'require_done')   # set by the table, never by an earlier step


# ── the declared table ───────────────────────────────────────────────────────
def declared() -> dict:
    """{group: settings} as the robot declares them; {} when it declares none."""
    groups = config_value(CONFIG_GROUP)
    return groups if isinstance(groups, dict) else {}


def _norm(text) -> str:
    return ' '.join(str(text or '').strip().lower().split())


def _bare(action) -> str:
    """The skill name of a step: no flags, no spoken side (``said->real``)."""
    return _norm(str(action).translate({ord(c): None for c in _FLAGS}).rpartition('->')[2])


def rows() -> list:
    """[(group name, group, row)] of every declared table row."""
    return [(name, group, row) for name, group in declared().items() if isinstance(group, dict)
            for row in group.get('table') or []]


def target_of(row: dict) -> str:
    part = _norm(row.get('part'))
    return _norm(row.get('object')) + (f'.{part}' if part else '')


def supported() -> list:
    """Every step the table holds, as it is written in a plan."""
    return [f"{_norm(row['action'])}::{target_of(row)}" for _, _, row in rows()]


def is_action(name) -> bool:
    return _bare(name) in {_norm(row['action']) for _, _, row in rows()}


def _declared_skills(key: str) -> set:
    """The ``key`` skills of the groups that declare a table (a group without one is not touched)."""
    return {group[key] for group in declared().values()
            if isinstance(group, dict) and group.get(key) and group.get('table')}


# ── resolving one step ───────────────────────────────────────────────────────
def _split_target(inputs) -> tuple:
    """(target text, options) of ``box.top, execute=False``."""
    text = str(inputs or '')
    match = _OPTIONS.search(text)
    if not match:
        return text.strip(), {}
    return text[:match.start()].strip(), parse_kwargs(text[match.start() + 1:])


def _start_pose(group: dict, name):
    poses = group.get('start_pose')
    poses = poses if isinstance(poses, list) else [poses]
    return next((pose for pose in poses if isinstance(pose, dict) and pose.get('name') == name), None)


def _find_row(action: str, target: str):
    return next((hit for hit in rows()
                 if _norm(hit[2]['action']) == action and target_of(hit[2]) == target), None)


def _refusal(step: str, why: str) -> dict:
    return {'isdone': False, 'code': 'unsupported', 'model_step': step,
            'msg': f'{step}: {why}; supported: {", ".join(supported())}'}


def resolve(name: str, params: dict):
    """None when *name* is no model action; else ``(skill, params, None)`` or ``(None, None, refusal)``."""
    action = _bare(name)
    if not is_action(action):
        return None
    try:
        real, _said = split_params(params or {})
        target, options = _split_target(real.get('inputs'))
    except (SpokenError, ValueError) as err:
        return None, None, _refusal(action, f'cannot read the step ({err})')
    step = f'{action}::{target}'
    if '@' in target:
        return None, None, _refusal(step, 'a learned policy acts where the robot stands: move there in a step before')
    hit = _find_row(action, _norm(target))
    if hit is None:
        return None, None, _refusal(step, 'no model was trained on this')
    _group_name, group, row = hit
    call = {k: v for k, v in real.items() if k not in _TABLE_PARAMS}
    call.update(options, inputs=row['prompt'])
    if row.get('start'):
        call['start_pose'] = _start_pose(group, row['start'])
        if call['start_pose'] is None:
            return None, None, _refusal(step, f"the start pose {row['start']!r} is not declared")
    if row.get('done') == 'stop':
        call['require_done'] = True             # a run that only reaches its time limit is a failure
    return group['skill'], call, None


def run_step(name: str, params: dict, execute):
    """Run the model step through ``execute(skill, params)``; None when *name* is no model action."""
    hit = resolve(name, params)
    if hit is None:
        return None
    skill, call, refusal = hit
    if refusal:
        return refusal
    return mark(skill, {'inputs': (params or {}).get('inputs')}, execute(skill, call), written=_bare(name))


def mark(skill: str, params: dict, out, written: str = ''):
    """A failed result of a model skill (or of its move to the start pose) says which step it was."""
    if not isinstance(out, dict) or out.get('isdone', True) or (params or {}).get('check_only'):
        return out
    if not written and skill not in _declared_skills('skill') | _declared_skills('prepare'):
        return out
    from ..contract import NoAnswer
    inputs = (params or {}).get('inputs')
    marked = {**out, 'model_step': f"{written or skill}::{'' if inputs is None else inputs}"}
    return NoAnswer(marked) if isinstance(out, NoAnswer) else marked     # a cut step stays never answered


# ── the move to a model's start pose ─────────────────────────────────────────
def _preparation(group_of_actions, registry, node) -> list:
    """The ``[skill, args]`` steps to run before this plan step: the robot's own prepare skill says if needed."""
    from .plan_skill import parse_inputs
    steps = []
    for action, args in group_of_actions:
        try:
            target, _options = _split_target(parse_inputs(args).get('inputs'))
        except ValueError:
            continue                              # the step itself reports it
        hit = _find_row(_bare(action), _norm(target))
        if hit is None or not hit[1].get('prepare') or not hit[2].get('start') or registry.get(_bare(action)):
            continue
        group_name, group, row = hit
        wanted = {'model_group': group_name, 'model_start': row['start']}    # not names a result carries
        answer = registry.execute(group['prepare'], {**wanted, 'check_only': True}, node=node)
        if isinstance(answer, dict) and answer.get('needed'):
            steps.append([group['prepare'], ', '.join(f'{k}={v!r}' for k, v in wanted.items())])
    return steps


def with_preparation(items: list, registry, node, actions_of=lambda item: item, wrap=lambda item, steps: steps):
    """Yield the steps of ``items``, inserting (visibly: into the list) a preparation step before a model
    step that needs one. Decided when the step is reached, so it sees where the earlier steps left the robot."""
    index = 0
    while index < len(items):
        steps = _preparation(actions_of(items[index]), registry, node)
        if steps:
            items.insert(index, wrap(items[index], steps))
            yield items[index]
            index += 1
        yield items[index]
        index += 1


# ── a failed model step ──────────────────────────────────────────────────────
def _failed(result):
    """The marked failed result inside a step's result (parallel steps keep theirs in ``rets``), or None."""
    if not isinstance(result, dict) or result.get('isdone', True):
        return None
    if result.get('model_step'):
        return result
    return next((hit for hit in map(_failed, result.get('rets') or []) if hit), None)


def stop_and_ask(result, number: int, emit, announcer, lang: str) -> bool:
    """True when step ``number`` was a failed model step: the run must end here, holding, and ask."""
    from . import estop
    from .run_control import cancel_requested
    failed = _failed(result)
    if failed is None or cancel_requested() or estop.latched():     # a person stopped it: nothing to ask
        return False
    step, why = failed['model_step'], failed.get('msg', '')
    emit({'event': 'stopped', 'ask': True,
          'msg': f'step {number} ({step}) failed: {why}. The plan is stopped and the robot holds where it is. '
                 'What should I do?',
          'say': announcer.announce('model_step_failed', step=number), 'say_lang': lang})
    return True
