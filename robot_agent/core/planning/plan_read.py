"""A structured plan read as a direct run reads it (``UnifiedAgent.run_direct``), keeping what a run would drop.

A run skips a line without ``::`` and an ``&&`` part without exactly one ``::`` without a word, and has no comments: a
``#`` after a step goes to the skill as part of its argument. :func:`read_plan` reports each of these, so that a check
(``plan_check.py``) never judges something other than what would run. Nothing typed is evaluated (``safe_parse``), and a
step is only shown with its secrets masked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ...connect.safe_url import hide_in_text
from ...safe_parse import parse_kwargs
from ...spoken import SpokenError, split_params, split_skill
from ..plan_skill import parse_step_args
from ..secret_views import secret_values
from ..typed_echo import without_typed

FLAGS = "!~%"                                       # failure ignored / forced failure / not narrated
_REF = re.compile(r"\{[A-Za-z_]\w*\}")              # a value of an earlier step's result
_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"")
_COMMENT = re.compile(r"(?:^|\s)#")


@dataclass
class Step:
    """One ``skill::args`` part. ``params`` hold the real side of every ``said->real`` value."""
    line: int
    skill: str
    flags: str = ""
    params: dict = field(default_factory=dict)
    shown: str = ""                                 # the step as it may be repeated
    refs: bool = False                              # takes a value from an earlier step
    unread: bool = False                            # ``k=v`` arguments that cannot be read as such


@dataclass
class Line:
    no: int
    steps: list = field(default_factory=list)       # run together (``&&``)
    problems: list = field(default_factory=list)    # syntax messages; none holds the typed text


def direct_group(line: str) -> list:
    """The ``[action, args]`` parts a run takes from a line (``&&`` parts without exactly one ``::`` are dropped)."""
    return [part.split('::') for part in line.split('&&') if len(part.split('::')) == 2]


def read_plan(plan: str) -> list:
    """The lines that hold a step or a problem, numbered from 1 in the given text (a literal ``\\n`` splits too)."""
    lines = []
    for no, physical in enumerate(plan.split('\n'), 1):
        for text in physical.split('\\n'):
            line = _read_line(no, text.strip())
            if line.steps or line.problems:
                lines.append(line)
    return lines


def _read_line(no: int, text: str) -> Line:
    line = Line(no)
    if text.startswith('#'):
        if '::' in text:
            line.problems.append('a run does not skip this commented line: remove the "::" or the line')
        return line
    if not text:
        return line
    if _COMMENT.search(_QUOTED.sub('', text)):
        line.problems.append('"#" after a step is not a comment in a run: put the comment on its own line')
        return line
    group = direct_group(text) if '::' in text else []
    if len(group) != len(text.split('&&')):
        line.problems.append('not a step: write one "skill::arguments" per part (a run would skip this)')
    for name, args in group:
        _read_step(line, name.strip(), args.strip())
    return line


def _read_step(line: Line, name: str, args: str) -> None:
    flags = ''.join(c for c in name if c in FLAGS)
    bare = name.translate({ord(c): None for c in FLAGS}).strip()
    try:
        skill = split_skill(bare)[1].strip()
        params, refs, unread = _read_args(args)
    except ValueError:                              # SpokenError too; its text would repeat what was typed
        line.problems.append('the skill name or the arguments cannot be read (check the "->" and the quotes)')
        return
    if not skill:
        line.problems.append('the step names no skill')
        return
    hide_args = unread or (refs and '=' in args)    # named arguments that were not read cannot be masked
    line.steps.append(Step(line.no, skill, flags, params, _shown(name, args, params, hide_args), refs, unread))


def _read_args(args: str) -> tuple:
    """(params, takes an earlier result, not readable as written)."""
    if _REF.search(args):
        return {}, True, False
    params = parse_step_args(args, {})
    # ``k=v`` text that fell back to one ``inputs`` string
    unread = '=' in args and params == {'inputs': args}
    if unread:
        try:
            parse_kwargs(args)
            unread = False
        except ValueError:
            pass
    try:
        return split_params(params)[0], False, unread
    except SpokenError:
        raise
    except Exception as e:                          # a value no skill could be given either
        raise ValueError('unreadable arguments') from e


def _shown(name: str, args: str, params: dict, hide_args: bool) -> str:
    """``name::args`` without its secrets; arguments that were not read are not repeated at all (``hide_args``)."""
    if hide_args:
        return f'{name}::…'
    secrets = {key: value for key, value in params.items() if secret_values({key: value})}
    return hide_in_text(without_typed(f'{name}::{args}', secrets))


__all__ = ['FLAGS', 'Step', 'Line', 'direct_group', 'read_plan']
