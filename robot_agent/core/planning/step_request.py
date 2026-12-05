"""Planner ``steps``: a person's sentence, in any language, becomes a plan of skill steps (docs/model_steps.md).

The model only reports what the words say: every object, part and place comes with the exact words that say it,
and one without such words in the sentence is dropped (a part, a place) or asked (an object). Turning a said
place into a place of the site, or asking which, is done here and never by the model. The plan then runs as a
structured run (``run_direct``): the same steps, events, stop on a failed model step and questions.

Switch off: do not choose the planner ``steps`` (request ``planner``, or ``ROBOT_AGENT_PLANNER``).
"""
from __future__ import annotations

import asyncio
import functools
import os
import re
import unicodedata

from ...env_names import AmbiguousLocation, resolve_env_name
from ..pack import actions as action_data
from . import langdata
from .understand import LLMBadOutput, ask_json

PLANNER = 'steps'
UNSUPPORTED = 'unsupported'
_FIELDS = ('action', 'object', 'object_said', 'part', 'part_said', 'place', 'place_said')
_NAME = re.compile(r"[\w\- ']+")           # what may go into a plan line: no ':', '&', '=', ',' or '@'

PROMPT = """You turn what a person asks a robot to do into the robot's steps.

Learned steps (written action::object.part):
{learned}
Other actions:
{others}

Rules:
- One step per thing asked, in the order asked. Never add a step to prepare for another (looking for an
  object, going somewhere): only what the words ask for.
- object: the English word for the thing in lower case (translated when the request is in another language),
  singular for one thing.
- part: only a listed part, only when the words say which one, else "".
- For a learned step write action, object and part exactly as listed.
- place: plain English name of a place the person said, else "".
- object_said, part_said, place_said: the words copied exactly from the request, in its own language, that say
  the object, the part and the place; "" when the words do not say it. Never add a part or a place of your own.
- Something none of the actions does: action "unsupported", object = what was asked.
- status "unclear" with a short question in the person's language when what to do is not clear, else "clear".

Request: {sentence}"""


# ── what the model is asked ──────────────────────────────────────────────────
def _actions(skills: dict, learned: list) -> tuple:
    """(learned action names, other skills): a skill whose abstract action a learned step has is left out."""
    names = list(dict.fromkeys(step.split('::')[0] for step in learned))
    others = {s: a for s, a in skills.items() if a.lower() not in names and s not in names}
    return names, others


def _described(others: dict) -> str:
    """One line per other action, with the pack's words for what it does."""
    ability = action_data.words(action_data.default_table(), 'ability')
    return '\n'.join(f'{skill}: {ability.get(action) or action}' for skill, action in others.items())


def _schema(actions: list) -> dict:
    fields = {name: {'type': 'string'} for name in _FIELDS}
    fields['action'] = {'type': 'string', 'enum': actions + [UNSUPPORTED]}
    step = {'type': 'object', 'properties': fields, 'required': list(_FIELDS)}
    return {'type': 'object', 'required': ['status', 'question', 'steps'],
            'properties': {'status': {'type': 'string', 'enum': ['clear', 'unclear']},
                           'question': {'type': 'string'}, 'steps': {'type': 'array', 'items': step}}}


# ── what of the answer is used ───────────────────────────────────────────────
class _Ask(Exception):
    """The plan cannot be written without the person: ``kind`` is 'question' or 'refused'."""

    def __init__(self, text: str, kind: str = 'question'):
        super().__init__(text)
        self.text, self.kind = text, kind


def _norm(text) -> str:
    return ' '.join(unicodedata.normalize('NFC', str(text or '')).lower().split())


def _said(words, sentence: str) -> bool:
    """Do the words quoted as evidence stand in the sentence? Whole words in a Latin script ('top' is not in
    'stop'); any place in the others, where particles attach to the word or no spaces are written."""
    words, sentence = _norm(words), _norm(sentence)
    if not words:
        return False
    if words.isascii() or langdata.latin_text(words):
        return re.search(rf'(?<!\w){re.escape(words)}(?!\w)', sentence) is not None
    return words in sentence


def _checked(step: dict, sentence: str) -> dict:
    """The step with only what the sentence says: an unsupported part or place is emptied."""
    out = {name: str(step.get(name) or '').strip() for name in _FIELDS}
    for name in ('object', 'part', 'place'):
        out[name] = _norm(out[name]).replace('_', ' ')
        if out[name] and not _said(out[f'{name}_said'], sentence):
            out[name] = ''
            out[f'{name}_unsaid'] = True
    if _norm(out['part_said']) == _norm(out['object_said']):     # the object's own words say no part
        out['part'] = ''
    return out


def _plain_name(text: str) -> str:
    if not _NAME.fullmatch(text):
        raise _Ask(f'I did not understand "{text}". Please say it again.')
    return text


def _place_key(step: dict, name: str, said: str, env: dict) -> str:
    """The one place of the site the person's words (else the model's English name) point at."""
    for wanted in (said, name):
        try:
            key = resolve_env_name(wanted, env, strict=True) if wanted else None
        except AmbiguousLocation as err:
            raise _Ask(f'Which {name} do you mean: {", ".join(err.candidates)}?') from err
        if key:
            return key
    raise _Ask(f'I do not know a place called "{said or name}". Which place do you mean?')


def _learned_line(step: dict, learned: list) -> str:
    action, obj, part = step['action'], step['object'], step['part']
    wanted = f'{action}::{obj}' + (f'.{part}' if part else '')
    if wanted in learned:
        return wanted
    parts = [s for s in learned if s.startswith(f'{action}::{obj}.')]
    if parts and not part:
        raise _Ask(f'Which one do you mean: {", ".join(parts)}?')
    raise _Ask(f'I was not trained to do {wanted}. Supported: {", ".join(learned)}', 'refused')


def _skill_line(step: dict, skills: dict, env: dict) -> str:
    action, obj, place = step['action'], step['object'], step['place']
    if skills[action] in action_data.names(action_data.default_table(), cls=('move', 'release')):
        name, said = (place, step['place_said']) if place else (obj, step['object_said'])
        if not name:
            raise _Ask(f'Where should I {action}?')
        return f'{action}::{_place_key(step, name, said, env)}'
    if not obj:
        raise _Ask(f'What should I {action}?')
    at = f'@{_place_key(step, place, step["place_said"], env)}' if place else ''
    return f'{action}::{_plain_name(obj)}{at}'


def _lines(step: dict, learned: list, skills: dict, env: dict) -> list:
    """The plan lines of one checked step."""
    action = step['action']
    names, others = _actions(skills, learned)
    if action == UNSUPPORTED or action not in names and action not in others:
        raise _Ask(f'I cannot do that: {step["object_said"] or step["object"] or action}', 'refused')
    if step.get('object_unsaid'):
        raise _Ask(f'What should I {action}?')
    if action in others:
        return [_skill_line(step, others, env)]
    line = _learned_line(step, learned)
    if not step['place']:
        return [line]
    move = next((s for s, a in skills.items() if a == 'MoveTo'), None)    # said where: go there first
    if move is None:
        raise _Ask(f'I cannot drive to {step["place_said"]}.', 'refused')
    return [f'{move}::{_place_key(step, step["place"], step["place_said"], env)}', line]


def understand(llm, sentence: str, skills: dict, env: dict) -> dict:
    """``{'plan': text}``, ``{'question': text}`` or ``{'refused': text}`` for *sentence*.

    ``skills``: ``{skill: abstract action}`` of the robot; ``env``: its places."""
    from ..model_steps import supported
    learned = supported()
    names, others = _actions(skills, learned)
    prompt = PROMPT.format(learned='\n'.join(learned) or '(none)', others=_described(others), sentence=sentence)
    try:
        answer = ask_json(llm, prompt, _schema(names + list(others)), where='steps')
    except LLMBadOutput:
        answer = {}
    steps = [s for s in answer.get('steps') or [] if isinstance(s, dict)]
    if answer.get('status') != 'clear' or not steps:
        return {'question': str(answer.get('question') or '') or 'What should I do? Please say it again.'}
    plan: list = []
    try:
        for step in steps:
            for line in _lines(_checked(step, sentence), learned, skills, env):
                if not plan or plan[-1] != line:
                    plan.append(line)
    except _Ask as ask:
        return {ask.kind: ask.text}
    return {'plan': '\n'.join(plan)}


# ── the run ──────────────────────────────────────────────────────────────────
def _robot_words() -> tuple:
    """({skill: abstract action}, the places) of the running robot."""
    from ...skill_configs import ENV
    from ...state import current
    from . import concrete
    from .robot import RobotView
    view = RobotView.load(current().robot_pkg)
    return concrete.skill_actions(view), dict(ENV.items())


def _llm(agent):
    from ...connect.llm import init_llm_client
    return init_llm_client(cfg=agent.effective_llm_cfg('plan'))


def _stopped_early(result: dict, lang: str) -> dict:
    """The closing event of a request that moves nothing: a question or a refusal, said to the person."""
    kind, text = next(iter(result.items()))
    return {'event': 'done', 'success': False, 'status': kind, 'ask': kind == 'question', 'msg': text,
            'say': text, 'say_lang': lang}


def _not_begun():
    """None when the request may start (a past cancel dropped); else its closing event. Asks the pack's hook: not on
    the event loop."""
    from .. import run_control, stopped_work
    try:
        if run_control.begin_run():
            return None
        return {**stopped_work.refusal(), 'event': 'done', 'status': 'aborted', 'success': False}
    except Exception as err:                      # the request still ends with a done event
        return {'event': 'done', 'status': 'error', 'success': False, 'msg': str(err)}


async def _run_steps(agent, sentence: str, lang: str, plan_only: bool, options: dict):
    from ..run_control import cancel_requested
    refused = await asyncio.get_running_loop().run_in_executor(None, _not_begun)
    if refused:                                   # stopped work still runs, or the start failed
        yield refused
        return
    yield {'event': 'start', 'prompt': sentence}
    yield {'event': 'status', 'msg': 'Understanding...'}
    try:
        skills, env = _robot_words()
        result = await asyncio.get_running_loop().run_in_executor(
            None, understand, _llm(agent), sentence, skills, env)
    except Exception as err:                      # the run ends with the reason, never with a motion
        yield {'event': 'error', 'msg': str(err)}
        return
    if 'plan' not in result:
        yield _stopped_early(result, lang)
    elif cancel_requested():                      # run_direct would drop a cancel pressed meanwhile
        yield {'event': 'done', 'status': 'aborted', 'success': False, 'msg': 'Cancelled by user'}
    elif plan_only:
        yield {'event': 'plan', 'plan': result['plan']}
        yield {'event': 'done', 'success': True}
    else:
        keep = {k: v for k, v in options.items() if k in ('log_data', 'log_mode', 'log_all')}
        async for event in agent.run_direct(result['plan'], lang=lang, **keep):
            if event.get('event') != 'start':
                yield event


def steps_planner(run):
    """``UnifiedAgent.run`` with the planner ``steps``; any other planner goes to ``run`` unchanged."""
    @functools.wraps(run)
    async def routed(agent, prompt, lang='en', planner=None, plan_only=False, **options):
        if (planner or os.environ.get('ROBOT_AGENT_PLANNER')) == PLANNER:
            events = _run_steps(agent, prompt, lang, plan_only, options)
        else:
            events = run(agent, prompt, lang=lang, planner=planner, plan_only=plan_only, **options)
        async for event in events:
            yield event
    return routed
