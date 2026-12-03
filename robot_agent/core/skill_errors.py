"""Runtime check of a skill's failure code against the ``errors`` its manifest declares (docs/contract.md).

Warns by default and changes nothing. ``$ROBOT_AGENT_SKILL_ERRORS``: ``warn`` (default), ``strict`` (an unlisted code becomes a
``software`` failure that keeps the original in ``undeclared_code``) or ``off``. Only a code the skill RETURNED is checked,
never one guessed from its message. A skill that declares no ``errors`` (or is not in the manifest) is not checked.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Optional

from ..contract import NOT_RUN_CODES, FailureCode, SkillResult

log = logging.getLogger('robot_agent.skill_errors')

MODE_ENV = 'ROBOT_AGENT_SKILL_ERRORS'
# the platform may answer any command with these, so no skill has to list them
PLATFORM_CODES = frozenset(c.value for c in NOT_RUN_CODES | {FailureCode.CANCELLED})


def mode() -> str:
    value = os.environ.get(MODE_ENV, '').strip().lower()
    return value if value in ('strict', 'off') else 'warn'


def returned_code(out: Any) -> Optional[str]:
    """The failure code a skill itself returned, else None (a success, no code, a legacy number)."""
    if isinstance(out, SkillResult):
        return None if out.ok or out.code is None else out.code.value
    if not isinstance(out, dict) or not isinstance(out.get('code'), str):
        return None
    if out.get('isdone', out.get('ok')):               # a success carries no failure
        return None
    known = FailureCode.try_parse(out['code'])
    return known.value if known is not None else out['code']


def declared_codes(skill: str) -> list:
    """The codes the running robot's manifest lists for ``skill``; [] when there is nothing to check against."""
    from .planning.robot import current_robot
    robot = current_robot()
    specs = robot.manifest.skills if robot is not None else []
    return next(([c.value for c in s.errors] for s in specs if s.name == skill), [])


def checked(skill: str, out: Any) -> Any:
    """``out`` of ``skill``, warned about (or, in strict mode, replaced) when its code is not listed."""
    how = mode()
    code = returned_code(out) if how != 'off' else None
    if code is None or code in PLATFORM_CODES:
        return out
    declared = declared_codes(skill)
    if not declared or code in declared:
        return out
    why = f'{skill}: returned the code {code!r}, which its manifest does not list ({", ".join(declared)})'
    log.warning(why)
    return _as_software(out, code, why) if how == 'strict' else out


def _as_software(out: Any, code: str, why: str) -> Any:
    """The same failure as a ``software`` one (strict mode), keeping the evidence."""
    if isinstance(out, SkillResult):
        return SkillResult.failure(FailureCode.SOFTWARE, f'{why}: {out.msg}', out.device, **out.data, undeclared_code=code)
    return {**out, 'isdone': False, 'code': FailureCode.SOFTWARE.value, 'msg': f'{why}: {out.get("msg", "")}',
            'undeclared_code': code}
