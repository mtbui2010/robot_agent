"""Option ``user_commands`` (always on): what the person calls off (``stop``) and what they say NOT to do (``prohibitions``).

The understand call gives both. A stop with no goals cancels the run (the Stop button's own path), with no question. A
prohibition is kept for the whole run: goals against it are dropped, a plan with a step against it does not pass the gate, such
a step is never run, and the planner is told. One this module cannot check (action ``other``, or a place the site does not
have) is still told to the planner and listed on ``done``: it is never silently lost.
Hooks: ``on_start``, ``on_understood``, ``on_goals``, ``on_plan_findings``, ``on_replan_findings``,
``on_finish``. Services: ``forbids_step``, ``obs_note``, ``goal_dropped``. Lab flag ``user_commands``.
Switch off: nothing to switch; with no ``stop`` and no prohibition in the reading every hook does nothing.
"""

from __future__ import annotations

from robot_agent.core.options import STOP, Option, OptionSpec, register
from robot_agent.core.planning import said_places
from robot_agent.core.planning.commands import FIELDS
from robot_agent.core.planning.places import words
from robot_agent.core.run_control import request_cancel

# a prohibition's action -> the goal kinds and the plan actions it forbids
_FORBIDDEN = {
    "move": ({"on", "in", "deliver", "give"}, {"Pick", "Place", "PutIn", "Handover"}),
    "open": ({"open"}, {"Open"}),
    "close": ({"close"}, {"Close"}),
    "go": ({"go"}, {"MoveTo"}),
    "say": ({"say"}, {"Say"}),
    "touch": ({"on", "in", "deliver", "give", "open", "close"}, {"Pick", "Place", "PutIn", "Handover", "Open", "Close"}),
}
SPEC = OptionSpec(
    name="user_commands",
    keys=(),
    hooks=("on_start", "on_understood", "on_goals", "on_plan_findings", "on_replan_findings", "on_finish"),
    services=("forbids_step", "obs_note", "goal_dropped"),
    order=9,
    doc="A person's stop cancels the run; what they say not to do is dropped from goals and plans and never run.",
)


def _stems(name) -> set:
    """The words of a name, a plural ``s`` cut ('red cups' -> {'red', 'cup'})."""
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words(name).split()}


def _forbidden(ban: dict) -> tuple:
    """(goal kinds, plan actions) ``ban`` forbids. "Touch nothing" (no object, no place) is about things: the same request may
    ask for a door to be opened, so only the handling of objects is forbidden then."""
    whole = ban["action"] == "touch" and not ban["object"] and not ban["place"]
    return _FORBIDDEN.get("move" if whole else ban["action"], (set(), set()))


def _same_thing(banned: str, *names) -> bool:
    """Is one of ``names`` the banned thing? "" forbids anything."""
    want = _stems(banned)
    return not want or any(want <= _stems(n) for n in names if n)


def _keys(places, name: str):
    """The ENV keys a prohibition's place may mean: None for no place named (anywhere), an empty set for one this site lacks."""
    if not name:
        return None
    found = said_places.candidates(places, name, "", name)
    return {k for f in found for k in (places.in_room(f[1:]) if f.startswith("@") else [f])}


def _target(ban: dict) -> str:
    """What an open / close / go prohibition is about (the model may write it as the place or as the object)."""
    return ban["place"] or ban["object"]


def checkable(ban: dict, places) -> bool:
    """Can goals and steps be compared with ``ban``? Not an ``other`` action, not a place the site does not have."""
    if ban["action"] not in _FORBIDDEN:
        return False
    name = _target(ban) if ban["action"] in ("open", "close", "go") else ban["place"]
    return _keys(places, name) != set()


def goal_breaks(goal: dict, ban: dict, places) -> bool:
    """Does ``goal`` ask for what ``ban`` forbids?"""
    kinds, _steps = _forbidden(ban)
    kind = goal.get("type")
    at = {goal.get("from"), goal.get("to")}
    if ban["action"] == "go" and kind != "go":                    # a put there needs the drive there
        return bool(_target(ban)) and bool(at & (_keys(places, _target(ban)) or set()))
    if kind not in kinds:
        return False
    if kind in ("open", "close", "go"):
        keys = _keys(places, _target(ban))
        return keys is None or bool(keys & {goal.get("object"), goal.get("to")})
    if kind == "say":
        return True
    keys = _keys(places, ban["place"])
    return _same_thing(ban["object"], goal.get("object"), goal.get("said")) and (keys is None or bool(keys & at))


def step_breaks(step: dict, ban: dict, places, at, held) -> bool:
    """Does the plan step, run with the robot at ``at`` holding ``held``, do what ``ban`` forbids?"""
    _kinds, actions = _forbidden(ban)
    action, target = step.get("action"), step.get("object")
    if action not in actions:
        return False
    if action == "Say":
        return True
    if action in ("Open", "Close", "MoveTo"):
        keys = _keys(places, _target(ban))
        return keys is None or target in keys
    keys = _keys(places, ban["place"])
    thing, where = (target, at) if action == "Pick" else (held or "", target)
    return _same_thing(ban["object"], thing) and (keys is None or where in keys)


class UserCommands(Option):
    reading: dict = {}
    bans: list = []

    # ── what the reader said ──────────────────────────────────────────────
    def on_start(self, run) -> None:
        self.reading, self.bans, self._told = {}, [], 0

    def on_understood(self, reading):
        """Keep every prohibition any reading of this run gave (a later reading never removes one); a stop cancels."""
        self.reading = reading
        for raw in reading.get("prohibitions") or []:
            if not isinstance(raw, dict):
                continue
            ban = {f: str(raw.get(f) or "").strip() for f in FIELDS}
            ban["english"] = ban["english"] or ban["said"]
            if ban["english"] and ban not in self.bans:
                self.bans = [*self.bans, ban]
        if self._stopped():
            request_cancel()
        return None

    def _stopped(self) -> bool:
        """A stop with nothing else asked ("stop, bring the cup instead" is a task)."""
        return self.reading.get("stop") is True and not self.reading.get("goals")

    # ── the goals ─────────────────────────────────────────────────────────
    def on_goals(self, run):
        """Flow: end a stopped run; drop the goals against a prohibition; end a run with nothing left to do."""
        if self._stopped():
            yield self.svc.cancelled(run) or self.svc.finish(run, "aborted", msg="Cancelled by user")
            return STOP
        if not self.bans:
            return None
        unchecked = [b["english"] for b in self.bans if not checkable(b, run.places)]
        broken = [g for g in run.goals if self._broken(g, run.places)]
        if len(self.bans) > self._told or broken:
            self._told = len(self.bans)
            self.svc.lab(SPEC.name, kept=len(self.bans), dropped=len(broken), unchecked=unchecked)
            yield run.ev("understand_check", prohibitions=self.bans,
                         issues=[f"not to be done: {b['english']}" for b in self.bans]
                         + [f"cannot check, told to the planner only: {t}" for t in unchecked])
        run.goals = [g for g in run.goals if g not in broken]
        if run.goals:
            return None
        if broken:
            yield self._end(run, "refused", f"I will not do that: you said {self._words()}.", refusal="prohibition",
                            msg=f"every goal is against what the person said not to do: {self._words()}")
            return STOP
        if not self.reading.get("goals") and self.reading.get("status") == "clear" and not self.reading.get("question"):
            yield self._end(run, "success", f"All right: {self._words()}.", msg="nothing to do; told what not to do")
            return STOP
        return None

    def _words(self) -> str:
        return "; ".join(f'"{b["said"] or b["english"]}"' for b in self.bans)

    def _end(self, run, status: str, say: str, **fields) -> dict:
        said = self.svc.in_lang(self.svc.humanize(say), run.lang)
        return self.svc.finish(run, status, say=said, localized=True, **fields)

    def _broken(self, goal, places) -> bool:
        return any(goal_breaks(goal, ban, places) for ban in self.bans)

    def goal_dropped(self, run, goal):
        """True for a goal against a prohibition (a re-sampled reading does not bring it back); None otherwise."""
        return True if self._broken(goal, run.places) else None

    # ── the plan and its steps ────────────────────────────────────────────
    def _against(self, step, places, at, held):
        return next((b for b in self.bans if step_breaks(step, b, places, at, held)), None)

    def _findings(self, bad, run, steps) -> list:
        """``bad`` plus one finding per step of ``steps`` that does what the person said not to (belief walked forward)."""
        at, held, found = run.world.arrived, run.world.holding, []
        for i, step in enumerate(steps):
            action, target = step.get("action"), step.get("object")
            ban = self._against(step, run.places, at, held)
            if ban:
                found.append(f"step {i + 1} '{action} {target}': the person said not to: {ban['english']}")
            at = target if action == "MoveTo" else at
            held = target if action == "Pick" else None if action in ("Place", "PutIn") else held
        return [*bad, *found] if found else None

    def on_plan_findings(self, bad, run, steps):
        return self._findings(bad, run, steps) if self.bans else None

    def on_replan_findings(self, bad, run, suffix):
        return self._findings(bad, run, suffix) if self.bans else None

    def forbids_step(self, run, step):
        """Why this step must not run now (None: it may)."""
        ban = self._against(step, run.places, run.world.arrived, run.world.holding) if self.bans else None
        return f"the person said not to: {ban['english']}" if ban else None

    def obs_note(self, run):
        """What the planner reads about the prohibitions (None: there are none)."""
        if not self.bans:
            return None
        return "\nThe person said NOT to do this (never plan a step that does it): " + "; ".join(b["english"] for b in self.bans)

    def on_finish(self, run, fields) -> None:
        if self.bans:
            fields.setdefault("prohibitions", self.bans)


register(SPEC, UserCommands)
