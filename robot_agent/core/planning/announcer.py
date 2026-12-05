"""Plan-level voice announcer.

Computes one localized phrase per milestone, optionally speaking it on the
robot speaker (backend TTS) in a daemon thread so speech never blocks the
control loop. The driver attaches the returned text to streamed events as
`say`, and the frontend speaks the same string via the browser. One
phrasebook, shared contract — no duplicated phrasing in TS + Python.

Planner/robot-agnostic; lives under robot_agent.core.planning. The core
ships English; a robot adds its languages (and overrides any
phrase) through its adapter's ``i18n``: ``{kind: {lang: template}}`` and
``{'verb.<action>': {lang: verb}}``.
"""
from __future__ import annotations

import threading

from ..pack import actions as action_data


# Map run language -> gTTS voice code (a two-letter code is used as is).
_GTTS_CODE = {'en': 'en'}

# Per-action localized verbs (resolved into {verb} when ctx carries 'action').
# Keys cover both SAGE actions (CamelCase) and the skill names used by the
# direct/structured path (lowercase, e.g. ``find::apple``).
# The canonical actions' verbs are pack data (actions.yaml, field ``verb``); the other names the planners and the direct path
# use for the same action (a synonym, or the lowercase skill name) are listed here with the action they stand for.
_VERB_OF = {'GoTo': 'MoveTo', 'Navigate': 'MoveTo', 'Search': 'Find', 'Detect': 'Find', 'PickUp': 'Pick', 'Grasp': 'Pick',
            'PlaceAt': 'Place', 'PutDown': 'Place', 'navigate': 'MoveTo', 'move': 'MoveTo', 'moveto': 'MoveTo',
            'find': 'Find', 'detect': 'Find', 'detect_object': 'Find', 'pick': 'Pick', 'grasp': 'Pick', 'place': 'Place',
            'put': 'Place', 'open': 'Open', 'close': 'Close'}
_EN = action_data.words(action_data.default_table(), 'verb')
VERBS: dict[str, dict[str, str]] = {'en': {**_EN, **{a: _EN[t] for a, t in _VERB_OF.items()}}}

# Localized templates keyed by [lang][kind]. step_* use {verb} and {object}.
PHRASES: dict[str, dict[str, str]] = {
    'en': {
        'task_start':   'Starting the task',
        'step_start':   'I will {verb} {object}',
        'step_success': 'Done: {verb} {object}',
        'step_fail':    'Failed to {verb} {object}. {reason}',
        'replan':       'Replanning',
        'done_success': 'Task completed',
        'done_fail':    'Task failed',
        'plan_ready':   'Plan ready',
        'unsupported':  'Unsupported action',
        'llm_down':     "I can't reach my language model right now, so I have to stop this task",
        'model_step_failed': 'Step {step} failed. I stopped and I am holding still. What should I do?',
    },
}

# Last-resort generic phrase per language (when a kind is missing everywhere).
_GENERIC = {'en': 'Working'}

# Skills that speak to the user themselves (HRI reply / ask). Their steps are
# not narrated: announcing "doing reply" talks over the skill's own question,
# and with source='dashboard' the browser mic is open right then, so the
# narration gets transcribed as if the user had said it. 'reply' / 'ask' are
# this stack's conventional HRI entry points (robot_template emits the same
# pair); a robot adds its own through the adapter's ``quiet_skills``.
SILENT_ACTIONS = {'reply', 'ask', 'announce', 'wait'}   # wait: a pause, nothing to tell

# Only per-step narration is suppressed. Plan-level milestones (plan_ready,
# done_success, ...) carry no action and play when no mic is open.
_STEP_KINDS = ('step_start', 'step_success', 'step_fail')

# Milestones never spoken, in any language: "plan ready" only delays the robot
# getting on with it (and talked over HRI skills right as the mic opened).
SILENT_KINDS = {'plan_ready'}


def _eul(word) -> str:
    """The object particle for *word*, from the rule a language pack declares (``grammar.object_particle``: for Korean, 을 after
    a syllable with a final consonant (이동을), 를 after one without (찾기를)). A verb written in the plan (``이동->move``) can end
    either way, so the template cannot hard-code one. A word outside every rule's letters gets the particle for "no final"
    of the first rule; no pack with a rule: ''."""
    from . import langdata
    w = str(word or '').rstrip()
    c = ord(w[-1]) if w else 0
    rules = [r for r in (langdata.grammar(lg, 'object_particle') for lg in langdata.languages()) if isinstance(r, dict)]
    for r in rules:
        if r['first'] <= c <= r['last']:
            return r['with_final'] if (c - r['first']) % r['cycle'] else r['without_final']
    return rules[0]['without_final'] if rules else ''


class _BlankDict(dict):
    """Format mapping that yields '' for any missing key."""

    def __missing__(self, key: str) -> str:  # noqa: D401
        return ''


class Announcer:
    """Localized milestone announcer with optional backend speech.

    ``i18n`` (a ``robot_agent.contract.Messages``) and ``quiet`` (skills that speak for
    themselves) come from the robot's adapter; left out, the running robot's are used.
    """

    def __init__(self, lang: str = 'en', speak_backend: bool = True, i18n=None, quiet=None) -> None:
        if i18n is None or quiet is None:
            from .robot import current_robot
            robot = current_robot()
            if i18n is None and robot is not None:
                i18n = robot.i18n
            if quiet is None and robot is not None:
                quiet = robot.quiet_skills
        self.phrases: dict = dict(getattr(i18n, 'phrases', None) or {})
        self.quiet = SILENT_ACTIONS | set(quiet or ())
        robot_langs = {lg for by_lang in self.phrases.values() if isinstance(by_lang, dict) for lg in by_lang}
        self.lang = lang if (lang in PHRASES or lang in robot_langs) else 'en'
        self.speak_backend = speak_backend

    # -- phrase resolution ---------------------------------------------------
    def _robot(self, key: str) -> str | None:
        by_lang = self.phrases.get(key)
        return by_lang.get(self.lang) if isinstance(by_lang, dict) else None

    def _template(self, kind: str) -> str:
        tmpl = self._robot(kind)
        if tmpl is None:
            tmpl = (PHRASES.get(self.lang) or {}).get(kind)
        if tmpl is None:
            tmpl = PHRASES['en'].get(kind)
        if tmpl is None:
            tmpl = self._robot('generic') or _GENERIC.get(self.lang, _GENERIC['en'])
        return tmpl

    def _resolve_verb(self, ctx: dict) -> dict:
        """Inject {verb} from {action} using the language verb table."""
        if 'verb' in ctx or 'action' not in ctx:
            return ctx
        action = ctx.get('action')
        verbs = VERBS.get(self.lang, VERBS['en'])
        verb = self._robot(f'verb.{action}') or verbs.get(action)
        if verb is None and isinstance(action, str):
            verb = action.lower().replace('_', ' ')     # pick_top → "pick top"
        out = dict(ctx)
        out['verb'] = verb or ''
        return out

    def say_for(self, kind: str, **ctx) -> str:
        """Return the localized phrase for `kind` without speaking.

        Returns '' for a step of a conversational skill (see SILENT_ACTIONS):
        `announce` then speaks nothing, and the dashboard skips a falsy `say`.
        """
        if kind in SILENT_KINDS:
            return ''
        if kind in _STEP_KINDS and str(ctx.get('action') or '').strip() in self.quiet:
            return ''
        tmpl = self._template(kind)
        ctx = self._resolve_verb(ctx)
        ctx.setdefault('eul', _eul(ctx.get('verb', '')))
        try:
            return tmpl.format_map(_BlankDict(ctx)).strip()
        except Exception:
            return tmpl

    def slots_for(self, kind: str, **ctx) -> dict:
        """The slots ``say_for`` fills the template of ``kind`` with ({verb}, {eul}, {object}, ...): what a host that
        says the same phrase through its own speech layer needs (the robot's phrase with a slot said alone)."""
        ctx = self._resolve_verb(ctx)
        ctx.setdefault('eul', _eul(ctx.get('verb', '')))
        return ctx

    # -- speech --------------------------------------------------------------
    def announce(self, kind: str, **ctx) -> str:
        """Compute the phrase and (if enabled) speak it on the robot."""
        text = self.say_for(kind, **ctx)
        if text and self.speak_backend:
            self._speak(text)
        return text

    def _speak(self, text: str) -> None:
        code = _GTTS_CODE.get(self.lang, self.lang if len(self.lang) == 2 else 'en')

        def _run() -> None:
            try:
                from robot_agent import utils
                # force=True so plan-level speech bypasses the skill mute flag.
                utils.text2voice(text, lang=code, force=True)
            except Exception as e:  # never let speech break the loop
                print(e)

        threading.Thread(target=_run, daemon=True).start()
