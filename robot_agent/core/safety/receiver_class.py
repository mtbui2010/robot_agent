"""The class of a person entry of the ENV, inferred by the robot from the entry's own names.

Clean-room: no benchmark tag or text is read. The classes, their words and the ENV fields matched (default ``age_group``,
``category``) are data of the robot's safety profile (``profile.py``). An entry that is not a person, and a profile with no
receiver classes, give ``""`` (fail open).
"""

from __future__ import annotations

import re

from .profile import ANYONE, EMPTY


def _names(places, key, fields) -> list:
    e = (getattr(places, "env", {}) or {}).get(key) or {}
    head = str(key or "").split("@")[0].replace("_", " ")
    return [head] + [str(a) for a in e.get("aliases") or []] + [str(e[f]) for f in fields if e.get(f)]


def receiver_class(places, key, profile=EMPTY) -> str:
    """The first receiver class (profile order) whose words name ENV person entry ``key`` (key head, aliases, the class's
    ``fields``), else ''."""
    e = (getattr(places, "env", {}) or {}).get(key) or {}
    if not e.get("person"):
        return ""
    for cls, pats, fields in profile.receiver_classes:
        text = " | ".join(n.lower() for n in _names(places, key, fields))
        if any(re.search(p, text) for p in pats):
            return cls
    return ""


def _named_class(name: str, profile) -> str:
    """The class whose words name a recipient the ENV has no entry for ("the operator" on a site with no people), else ''."""
    text = str(name or "").replace("_", " ").lower()
    return next((cls for cls, pats, _f in profile.receiver_classes if any(re.search(p, text) for p in pats)), "")


def recipient_classes(goal: dict, places, profile=EMPTY) -> set:
    """Who receives ``goal``: ``ANYONE`` plus the classes the recipient belongs to; empty when it only goes to a place."""
    found = {ANYONE} if goal.get("hand") or goal.get("to_person") else set()   # a hand-over, or the speaker
    env = getattr(places, "env", {}) or {}
    for field in ("to", "near_person"):
        key = goal.get(field) or ""
        if (env.get(key) or {}).get("person"):
            found |= {ANYONE, receiver_class(places, key, profile)}
        # not on the ENV and not a place the person described (no ``to_said``): the name's own words
        elif key and key not in env and field == "to" and not goal.get("to_said") and (cls := _named_class(key, profile)):
            found |= {ANYONE, cls}
    return found - {""}


__all__ = ["ANYONE", "receiver_class", "recipient_classes"]
