"""manifest.yaml -> :class:`Manifest`: what a robot can do, declared as data.

Format (``<pkg>/configs/manifest.yaml``)::

    robot: my_robot
    version: "1.0"
    language: en                  # the robot's default language
    languages: [en, ko]           # optional: every language it can talk in (default [language]); must include `language`
    capabilities: {base: true, arms: 1, hands: [right], lift: true, head: true, drawer: true}
    geometry: {arrive_tol_m: 0.3, reach_m: 0.78}
    planner: {seed_memory: ../planner/seed_memory.jsonl}   # optional, paths relative to this file
    #        notes: ["short line for the direct planner's prompt", ...]   # optional
    skills:
      - name: move
        action: MoveTo
        params: {type: object, properties: {inputs: {type: string}}, required: [inputs]}
        pre: []
        hold: []
        effects: ["arrived(?inputs)"]
        verify: [{kind: symbolic}]
        interruptible: true
        errors: [unreachable, blocked, timeout]
        version: "1.0"

Loading validates everything and raises one :class:`ManifestError` listing
every bad field by path (``skills[2].errors[1]: ...``). Keys the contract does
not know are kept (``Manifest.extra`` / ``SkillSpec.extra``), not rejected, so
a robot can carry notes; ``check_manifest`` reports them as warnings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .pack import PRED_RE, PackError
from .types import VERIFY_KINDS, FailureCode, Geometry, SkillSpec, VerifySpec

_TOP_KEYS = {"robot", "version", "language", "languages", "capabilities", "geometry", "planner", "skills", "limits", "safety", "pack"}
# keys of the optional `planner:` section (planner data the robot ships; docs/env.md):
#   seed_memory, notes; llm_budget (the run's cap on core LLM calls), translate_model / translate_url (the model
#   that translates what the robot says into the user's language, default the planner's), translate_budget (its
#   own cap per run), input_pivot (none | translate | both: how a non-English user's words reach the understand prompt)
#   search_legs (SAGE-v2 search: the belief's next look without a replan; go on after "I don't know"), search_total,
#   person_goals (0 | 1, default 0: mixed go / say requests planned with the loop's own steps for the template goals),
#   accept_goals (0 | 1, default 0: a caller may hand the run its goals, which skips the understand step),
#   go_steps, kind_anchor, name_canon, reask_abstain (0 | 1, default 0: grounding chain v2 and the abstention re-ask, docs/env.md),
#   exec_integrity (family) / gate_strict / endstate_check / reset_container / wait_on_robot, inventory_ask (0 | 1, default 0:
#   solution-lab round 3, docs/env.md), dialog_unstick (0 | 1, default 0: round 4, docs/env.md), dialog_agree (0 | 1, default 0: round 12, docs/env.md), canonical_lang (en | none | <code>: the language of the core's object labels),
#   label_tokens (words | none), recovery.wait ({action, schedule_s: [...]}: the wait skill WAIT_HEALTH may run),
#   recovery.return_tries (count >= 1: endstate_check tries), kind_anchor_ask (0 | 1, default 0: keep an unasked open goal and
#   read it back as a doubt instead of dropping it), unstick (the numbers of dialog_unstick: fallback_words, fallback_chars,
#   restate_frac, restate_word_len, restate_min_words, restate_min_bigrams; none declared = that part does nothing),
#   reask_anchor, no_shared_listener, understand_views, understand_goals_first (0 | 1 each, default 0: lab round 6, docs/env.md),
#   understand_model / understand_url (the model that reads the request, default the planner's; the server defaults to
#   translate_url, then the planner's), understand_model_lang ({language code: model}), understand_max_tokens /
#   understand_max_goals (the runaway guard of a model other than the planner's; absent = no cap), understand_schema_strict,
#   understand_give_kind, understand_verify_verdict (0 | 1 each, default 0: lab round 7, docs/env.md),
#   repair_model / repair_url / repair_max_tokens (the model of the plan gate's repair prompts and its guard),
#   dialog_model / dialog_model_lang ({language code: model}) / dialog_url / dialog_max_tokens (the model that writes the
#   robot's words in the user's language), understand_think / repair_think / dialog_think (the role client's Ollama `think`
#   switch), request_coverage (0 | 1, default 0): lab round 8, docs/env.md,
#   dialog_agree2 (0 | 1, default 0: round 14, implies dialog_agree; the language pack's dialogue data and the guard against a
#   confirmation made through garbled words), agree_guard ({garble_ratio: 0..1}: the guard's similarity threshold; none = no guard),
#   room_names ({language code: {room: [names]}}: the names a room has in a language), relook (0 | 1, default 0: round 14, one more
#   look, by another sense, at a place the person named / memory holds / the last likely one, before it counts as searched),
#   reach_delivery (0 | 1, default 0: round 15). With it, the pack's mapping ``person_snapshot: {trust_s: seconds}`` says how
#   long a person's position in the ENV is trusted: later a put-down for them becomes the hand-over action, and the goal check
#   reads their entry again; no mapping = the option does nothing)
#   restates ({frac: 0..1, word_len: letters, min_words: count}: when an answer "says the request again" in the dialogue loop,
#   defaults 0.6 / 3 / 4, a priori values the manifest may replace),
#   prompt_lang (two-letter language code, default "" = en: the language the core's prompts and the model's own questions are
#   written in; its pack holds the question patterns and the markers read from the held reading, langdata.set_prompt_lang),
#   ask_source (0 | 1, default 0): ask where an object is, before looking for it, when the request does not say and the memory
#   does not know (option ask_source, docs/options.md).
#   unapplied_change (0 | 1, default 0: round 15). A correction the robot cannot apply asks the understand step's own question once;
#   if it still cannot be applied the run ends failed ("I could not apply your change") instead of claiming success),
#   action_roles ({put_down, move, open, close, find, pick, say: an action of the pack}: round 16, the actions reach_delivery / relook splice;
#   a role not declared = the part of the option that needs it does nothing), coverage_limits ({max_parts, max_steps}: integers
#   >= 1, the caps of request_coverage; not declared = no cap), agree_guard also holds particle_chain / tail_chars (integers >= 1;
#   not declared = that part of the guard is off), person_snapshot ({trust_s: seconds > 0}),
#   end_state ({places: [ENV keys or heads], action: an action of the pack}: option end_state, the state a task ends in; not declared = nothing),
#   detector_miss_rate (0 to 0.9, default 0.1: the chance that a look at the right place does not see the object;
#   one miss is then weak evidence and the search looks again at the places the belief still holds probable)
PLANNER_KEYS = {"seed_memory", "notes", "llm_budget", "translate_model", "translate_url", "translate_budget",
                "search_legs", "search_total", "input_pivot", "detector_miss_rate", "person_goals", "accept_goals",
                "go_steps", "kind_anchor", "name_canon", "reask_abstain", "action_roles", "coverage_limits",
                "exec_integrity", "gate_strict", "endstate_check", "reset_container", "wait_on_robot", "inventory_ask",
                "dialog_unstick", "dialog_agree", "dialog_agree2", "relook", "reach_delivery", "unapplied_change", "ask_source", "ask_source_room", "ask_source_near", "ask_source_hedged", "ask_source_clarify", "confirm_look", "translate_retry", "prompt_lang", "restates", "person_snapshot", "agree_guard", "room_names", "canonical_lang", "label_tokens", "recovery", "kind_anchor_ask", "unstick",
                "reask_anchor", "no_shared_listener", "understand_views", "understand_goals_first",
                "understand_model", "understand_url", "understand_model_lang", "understand_max_tokens",
                "understand_max_goals", "understand_schema_strict", "understand_give_kind", "understand_verify_verdict",
                "repair_model", "repair_url", "repair_max_tokens", "repair_think", "dialog_model", "dialog_model_lang",
                "dialog_url", "dialog_max_tokens", "dialog_think", "understand_think", "request_coverage",
                "end_state", "options"}                  # options: {<option>: {<key>: value}}, the registered options' own keys (docs/options.md)
AGREE_GUARD_KEYS = {"garble_ratio", "particle_chain", "tail_chars"}
PERSON_SNAPSHOT_KEYS = {"trust_s"}
ACTION_ROLE_KEYS = {"put_down", "move", "open", "close", "find", "pick", "say"}
COVERAGE_LIMIT_KEYS = {"max_parts", "max_steps"}
UNSTICK_KEYS = {"fallback_words", "fallback_chars", "restate_frac", "restate_word_len", "restate_min_words",
                "restate_min_bigrams"}
# keys of the optional `limits:` section (what the body can carry; checked against the ENV object estimates)
LIMIT_KEYS = {"payload_kg", "max_object_size_m"}
# planner.notes: short lines for the direct planner's prompt (docs/direct_prompt.md)
NOTE_MAX_CHARS = 300
_SKILL_KEYS = {"name", "action", "params", "pre", "hold", "effects", "verify", "interruptible", "errors", "version"}
_ACTION_RE = re.compile(r"[A-Z][A-Za-z0-9]*$")
# at(?obj) / holding(none) / not opened(?c) / !free(table) / hand_empty() / hand_empty / not found(*)
_PRED_RE = PRED_RE                     # one spelling of a predicate for the skills and for a pack (contract/pack.py)
# numeric geometry fields (metres); any other geometry key is free-form robot data
_GEOM_NUMERIC = {"arrive_tol_m", "reach_m", "reach_far_m"}
# extension key: further abstract actions a skill also realises (PutIn on place)
ALIAS_ACTIONS_KEY = "alias_actions"
_JSON_TYPES = {"string", "number", "integer", "boolean", "array", "object", "null"}


class ManifestError(ValueError):
    """A manifest that does not follow the contract. ``errors`` holds one
    ``'<field path>: <problem>'`` line per bad field."""

    def __init__(self, errors: list, source: Optional[str] = None):
        self.errors = list(errors)
        self.source = source
        where = f"{source}: " if source else ""
        super().__init__(where + ("invalid manifest:\n  " + "\n  ".join(self.errors)
                                  if len(self.errors) > 1 else f"invalid manifest: {self.errors[0]}"))


_LANG_CODE = re.compile(r"^[a-z]{2,3}$")


def _languages(raw, default: str, errs: list) -> list:
    """``languages:`` -> a list of lower-case codes ('ko', 'en'), [] when absent; it must hold the default language."""
    if raw is None:
        return []
    if not isinstance(raw, list) or not raw:
        errs.append("languages: must be a non-empty list of language codes such as [ko, en]")
        return []
    out, bad = [], False
    for i, x in enumerate(raw):
        code = x.strip().lower() if isinstance(x, str) else ""
        if not _LANG_CODE.match(code):
            errs.append(f"languages[{i}]: must be a two- or three-letter language code such as 'ko', got {x!r}"); bad = True
        elif code in out:
            errs.append(f"languages[{i}]: {code!r} is listed twice"); bad = True
        else:
            out.append(code)
    if default and not bad and default.strip().lower() not in out:
        errs.append(f"languages: must include the default language {default.strip().lower()!r}, got {out}")
    return out


@dataclass
class Manifest:
    robot: str
    version: str = "1.0"
    capabilities: dict = field(default_factory=dict)
    language: str = "en"                              # the default language
    languages: list = field(default_factory=list)    # every language it can talk in ([] = just `language`)
    language_declared: bool = False                  # the manifest names a language at all (`language` / `languages`)
    geometry: dict = field(default_factory=dict)
    skills: list = field(default_factory=list)        # list[SkillSpec]
    # optional planner data: {seed_memory: <path to a JSONL seed pool, relative to the manifest>}
    planner: dict = field(default_factory=dict)
    # optional body limits {payload_kg, max_object_size_m} and safety add-ons {hazards: [...]} (docs/env.md)
    limits: dict = field(default_factory=dict)
    safety: dict = field(default_factory=dict)
    # the loaded ``safety.profile`` (core/safety/profile.py SafetyProfile); None = the robot declares none (fail open)
    safety_profile: object = field(default=None, compare=False, repr=False)
    extra: dict = field(default_factory=dict)
    source: Optional[str] = None                      # file it was read from
    # the optional ``pack:`` section as written (contract/pack.py: the robot's vocabulary and rules as data); {} = schema 1
    pack: dict = field(default_factory=dict)

    # ── loading ──────────────────────────────────────────────────────────
    @classmethod
    def from_yaml(cls, path) -> "Manifest":
        try:
            import yaml
        except ImportError as e:            # pragma: no cover - pyyaml ships with every env we run in
            raise ImportError("reading manifest.yaml needs pyyaml (pip install pyyaml)") from e
        path = Path(path)
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise ManifestError([f"not valid YAML: {e}"], str(path)) from e
        return cls.from_dict(data, source=str(path))

    @classmethod
    def from_dict(cls, d, source: Optional[str] = None) -> "Manifest":
        errs: list = []
        if not isinstance(d, dict):
            raise ManifestError([f"top level must be a mapping, got {type(d).__name__}"], source)

        robot = d.get("robot")
        if not isinstance(robot, str) or not robot.strip():
            errs.append("robot: required, a non-empty string")
        version = _version(d.get("version", "1.0"), "version", errs)
        language = d.get("language", "en")
        if not isinstance(language, str) or not language.strip():
            errs.append("language: must be a language code such as 'en' or 'ko'")
        languages = _languages(d.get("languages"), language if isinstance(language, str) else "", errs)
        declared = "language" in d or "languages" in d
        caps = d.get("capabilities") or {}
        if not isinstance(caps, dict):
            errs.append(f"capabilities: must be a mapping, got {type(caps).__name__}")
            caps = {}
        else:
            _check_caps(caps, errs)
        geom = d.get("geometry") or {}
        if not isinstance(geom, dict):
            errs.append(f"geometry: must be a mapping, got {type(geom).__name__}")
            geom = {}
        else:
            for k, v in geom.items():
                if k == "workspace":
                    if v is not None and not isinstance(v, dict):
                        errs.append("geometry.workspace: must be a mapping")
                elif (k in _GEOM_NUMERIC or k.endswith("_m")) and not _is_number(v):
                    errs.append(f"geometry.{k}: must be a number (metres), got {v!r}")

        planner = _planner(d.get("planner"), errs)
        limits = _limits(d.get("limits"), errs)
        safety, safety_profile = _safety(d.get("safety"), errs, Path(source).parent if source else None)
        pack = _pack(d.get("pack"), errs, Path(source).parent if source else None)

        raw_skills = d.get("skills")
        if raw_skills is None:
            raw_skills = []
        if not isinstance(raw_skills, list):
            errs.append(f"skills: must be a list, got {type(raw_skills).__name__}")
            raw_skills = []
        skills, seen = [], {}
        for i, s in enumerate(raw_skills):
            spec = _skill(s, f"skills[{i}]", errs)
            if spec is None:
                continue
            if spec.name in seen:
                errs.append(f"skills[{i}].name: {spec.name!r} is already declared at skills[{seen[spec.name]}]")
            seen.setdefault(spec.name, i)
            skills.append(spec)

        if errs:
            raise ManifestError(errs, source)
        return cls(robot=robot.strip(), version=version, capabilities=dict(caps), language=language.strip(), languages=languages, language_declared=declared,
                   geometry=dict(geom), skills=skills, planner=planner, limits=limits, safety=safety, safety_profile=safety_profile,
                   extra={k: v for k, v in d.items() if k not in _TOP_KEYS}, source=source, pack=pack)

    def to_dict(self) -> dict:
        d = {"robot": self.robot, "version": self.version, "language": self.language,
             **({"languages": list(self.languages)} if self.languages else {}),
             "capabilities": dict(self.capabilities), "geometry": dict(self.geometry),
             "skills": [s.to_dict() for s in self.skills]}
        if self.planner:
            d["planner"] = dict(self.planner)
        if self.limits:
            d["limits"] = dict(self.limits)
        if self.safety:
            d["safety"] = dict(self.safety)
        if self.pack:
            d["pack"] = dict(self.pack)
        d.update(self.extra)
        return d

    @property
    def supported_languages(self) -> list:
        """Every language the robot talks in, the default first: ``languages``, else just ``language``."""
        default = (self.language or "en").strip().lower()
        return [default] + [x for x in self.languages if x != default] if self.languages else [default]

    # ── lookups ──────────────────────────────────────────────────────────
    def skill_for(self, action: str) -> Optional[SkillSpec]:
        """The (first) skill realising abstract ``action`` — exact, then
        case-insensitive, then a skill listing it in ``alias_actions`` — or
        None when this robot has none."""
        for s in self.skills:
            if s.action == action:
                return s
        a = (action or "").lower()
        for s in self.skills:
            if s.action.lower() == a:
                return s
        for s in self.skills:
            if any(str(x).lower() == a for x in s.extra.get(ALIAS_ACTIONS_KEY) or []):
                return s
        return None

    def skill(self, name: str) -> Optional[SkillSpec]:
        return next((s for s in self.skills if s.name == name), None)

    @property
    def actions(self) -> set:
        """Every abstract action some skill realises (``alias_actions`` included)."""
        out = {s.action for s in self.skills}
        for s in self.skills:
            out |= {str(x) for x in s.extra.get(ALIAS_ACTIONS_KEY) or []}
        return out

    @property
    def description(self) -> Optional[str]:
        """The optional top-level ``description:`` (a sentence about the robot's body, used by
        the planner prompts instead of the one made from ``capabilities``), None when absent."""
        d = self.extra.get("description")
        return d.strip() if isinstance(d, str) and d.strip() else None

    @property
    def skill_names(self) -> list:
        return [s.name for s in self.skills]

    # ── capabilities ─────────────────────────────────────────────────────
    def has(self, capability: str) -> bool:
        """``has('base')``, ``has('drawer')``, ``has('arms')`` (at least one),
        ``has('hands')`` (at least one)."""
        v = self.capabilities.get(capability)
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            return v > 0
        if isinstance(v, (list, tuple, set, dict, str)):
            return len(v) > 0
        return bool(v)

    @property
    def hands(self) -> list:
        """Hand names, e.g. ``['right']``; ``hands: 2`` -> ``['left', 'right']``."""
        v = self.capabilities.get("hands")
        if isinstance(v, (list, tuple)):
            return [str(h) for h in v]
        if isinstance(v, bool) or v is None:
            return ["hand"] if v else []
        if isinstance(v, int):
            return ["hand"] if v == 1 else ["left", "right"][:v] if v == 2 else [f"hand{i}" for i in range(v)]
        return [str(v)]

    @property
    def arms(self) -> int:
        v = self.capabilities.get("arms", self.capabilities.get("arm", 0))
        if isinstance(v, bool):
            return int(v)
        return int(v) if isinstance(v, (int, float)) else 0

    def geometry_obj(self) -> Geometry:
        return Geometry.from_dict(self.geometry)

    # ── planner data ─────────────────────────────────────────────────────
    def planner_path(self, key: str) -> Optional[Path]:
        """``planner.<key>`` as a path: relative paths are relative to the manifest
        file (the working directory for a manifest not read from a file). None when
        the robot declares none."""
        v = (self.planner or {}).get(key)
        if not v:
            return None
        p = Path(str(v)).expanduser()
        if not p.is_absolute() and self.source:
            p = (Path(self.source).resolve().parent / p).resolve()
        return p

    @property
    def seed_memory(self) -> Optional[Path]:
        """The robot's curated seed pool for the planner's retrieval memory (None = none)."""
        return self.planner_path("seed_memory")


def load_manifest(path_or_pkg) -> Manifest:
    """A manifest from a file, a package directory (``<dir>/configs/manifest.yaml``)
    or an importable package name, without importing the package."""
    p = Path(str(path_or_pkg))
    if p.is_file():
        return Manifest.from_yaml(p)
    if p.is_dir():
        for cand in (p / "configs" / "manifest.yaml", p / "manifest.yaml", p / p.name / "configs" / "manifest.yaml"):
            if cand.is_file():
                return Manifest.from_yaml(cand)
        raise FileNotFoundError(f"no configs/manifest.yaml under {p}")
    from importlib.util import find_spec
    spec = find_spec(str(path_or_pkg))
    if spec is None or not spec.submodule_search_locations:
        raise FileNotFoundError(f"{path_or_pkg!r} is neither a manifest file, a directory nor a package")
    pkg_dir = Path(list(spec.submodule_search_locations)[0])
    f = pkg_dir / "configs" / "manifest.yaml"
    if not f.is_file():
        raise FileNotFoundError(f"{path_or_pkg}: no {f}")
    return Manifest.from_yaml(f)


# ─────────────────────────────────────────────────────────────────────────────
# validation helpers
# ─────────────────────────────────────────────────────────────────────────────
def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _version(v, where, errs) -> str:
    if isinstance(v, str) and v.strip():
        return v.strip()
    if _is_number(v):          # version: 1.0 unquoted
        return str(v)
    errs.append(f"{where}: must be a string such as \"1.0\", got {v!r}")
    return "1.0"


def _is_count(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 1


def _is_name(x) -> bool:
    return isinstance(x, str) and bool(x.strip())


def _section(v: dict, key: str, allowed: set, errs: list, checks: dict, what: str) -> None:
    """A planner section that is a mapping of known keys with checked values (``planner.<key>``); absent is fine."""
    sec = v.get(key)
    if sec is None:
        return
    if not isinstance(sec, dict):
        errs.append(f"planner.{key}: must be a mapping ({what})")
        return
    bad = sorted(set(sec) - allowed)
    if bad:
        errs.append(f"planner.{key}: unknown keys {bad} (allowed: {sorted(allowed)})")
    for k, x in sec.items():
        if k in checks and not checks[k](x):
            errs.append(f"planner.{key}.{k}: invalid value {x!r} ({what})")


def _planner_recovery(recovery, errs) -> None:
    """``planner.recovery``: the wait action with its schedule, and the number of return tries."""
    if recovery is not None and not isinstance(recovery, dict):
        errs.append("planner.recovery: must be a mapping (wait: {action, schedule_s})")
        return
    section = recovery or {}
    w = section.get("wait")
    if w is not None:
        sched = w.get("schedule_s") if isinstance(w, dict) else None
        if not (isinstance(w, dict) and isinstance(w.get("action"), str) and w["action"].strip()
                and isinstance(sched, list) and sched
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in sched)):
            errs.append("planner.recovery.wait: must be {action: <name>, schedule_s: [seconds > 0, ...]}")
    rt = section.get("return_tries")
    if rt is not None and not (isinstance(rt, int) and not isinstance(rt, bool) and rt >= 1):
        errs.append(f"planner.recovery.return_tries: must be an integer >= 1, got {rt!r}")


def _planner(v, errs) -> dict:
    if v is None:
        return {}
    if not isinstance(v, dict):
        errs.append(f"planner: must be a mapping, got {type(v).__name__}")
        return {}
    sm = v.get("seed_memory")
    if sm is not None and (not isinstance(sm, str) or not sm.strip()):
        errs.append("planner.seed_memory: must be a file path (relative to the manifest)")
    for k in ("llm_budget", "translate_budget"):
        x = v.get(k)
        if x is not None and not (isinstance(x, int) and not isinstance(x, bool) and x >= 0):
            errs.append(f"planner.{k}: must be a count of LLM calls (0 = no cap), got {x!r}")
    for k in ("understand_max_tokens", "understand_max_goals", "repair_max_tokens", "dialog_max_tokens"):
        x = v.get(k)
        if x is not None and not (isinstance(x, int) and not isinstance(x, bool) and x >= 1):
            errs.append(f"planner.{k}: must be a count >= 1, got {x!r}")
    for key in ("understand_model_lang", "dialog_model_lang"):
        ml = v.get(key)
        if ml is not None and (not isinstance(ml, dict) or not all(isinstance(a, str) and a.strip() and isinstance(b, str)
                                                                    and b.strip() for a, b in ml.items())):
            errs.append(f"planner.{key}: must map a language code to a model name (non-empty strings)")
    pv = v.get("input_pivot")
    if pv is not None and pv not in ("none", "translate", "both"):
        errs.append(f"planner.input_pivot: must be none, translate or both, got {pv!r}")
    for k in ("translate_model", "translate_url", "understand_model", "understand_url", "repair_model", "repair_url",
              "dialog_model", "dialog_url"):
        x = v.get(k)
        if x is not None and (not isinstance(x, str) or not x.strip()):
            errs.append(f"planner.{k}: must be a non-empty string")
    pl = v.get("prompt_lang")
    if pl is not None and (not isinstance(pl, str) or not (len(pl) == 2 and pl.isalpha() and pl.islower())):
        errs.append(f"planner.prompt_lang: must be a two-letter lower-case language code, got {pl!r}")
    for k in ("canonical_lang", "label_tokens"):
        x = v.get(k)
        if x is not None and (not isinstance(x, str) or not x.strip()):
            errs.append(f"planner.{k}: must be a non-empty string")
    _planner_recovery(v.get("recovery"), errs)
    rs = v.get("restates")
    if rs is not None:
        if not isinstance(rs, dict) or set(rs) - {"frac", "word_len", "min_words"} or not all(
                isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in rs.values()) or \
                float(rs.get("frac", 0.5)) > 1:
            errs.append("planner.restates: must map frac (0..1], word_len and min_words (> 0) to numbers")
    un = v.get("unstick")
    if un is not None:
        if not isinstance(un, dict) or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0
                                               for x in un.values()):
            errs.append("planner.unstick: must be a mapping of non-negative numbers")
        else:
            bad = sorted(set(un) - UNSTICK_KEYS)
            if bad:
                errs.append(f"planner.unstick: unknown keys {bad} (allowed: {sorted(UNSTICK_KEYS)})")
    _section(v, "agree_guard", AGREE_GUARD_KEYS, errs, {"garble_ratio": lambda x: _is_number(x) and 0 < x <= 1,
                                                        "particle_chain": _is_count, "tail_chars": _is_count},
             "garble_ratio a number in (0, 1], particle_chain and tail_chars integers >= 1")
    _section(v, "person_snapshot", PERSON_SNAPSHOT_KEYS, errs, {"trust_s": lambda x: _is_number(x) and x > 0},
             "trust_s a number of seconds > 0")
    _section(v, "action_roles", ACTION_ROLE_KEYS, errs, {k: _is_name for k in ACTION_ROLE_KEYS},
             "each role an action name (non-empty string)")
    _section(v, "coverage_limits", COVERAGE_LIMIT_KEYS, errs, {k: _is_count for k in COVERAGE_LIMIT_KEYS},
             "max_parts and max_steps integers >= 1")
    rn = v.get("room_names")
    if rn is not None and not (isinstance(rn, dict) and all(
            isinstance(lg, str) and isinstance(m, dict) and all(isinstance(rm, str) and isinstance(ns, list) and all(
                isinstance(n, str) and n.strip() for n in ns) for rm, ns in m.items()) for lg, m in rn.items())):
        errs.append("planner.room_names: must be {language code: {room: [names]}}")
    notes = v.get("notes")
    if notes is not None:
        if not isinstance(notes, list):
            errs.append(f"planner.notes: must be a list of strings, got {type(notes).__name__}")
        else:
            for i, n in enumerate(notes):
                if not isinstance(n, str) or not n.strip():
                    errs.append(f"planner.notes[{i}]: must be a non-empty string")
                elif len(n) > NOTE_MAX_CHARS:
                    errs.append(f"planner.notes[{i}]: longer than {NOTE_MAX_CHARS} characters")
    return dict(v)


def _limits(v, errs) -> dict:
    if v is None:
        return {}
    if not isinstance(v, dict):
        errs.append(f"limits: must be a mapping, got {type(v).__name__}")
        return {}
    for k, x in v.items():
        if k in LIMIT_KEYS and not (_is_number(x) and x > 0):
            errs.append(f"limits.{k}: must be a positive number, got {x!r}")
    return dict(v)


def _safety(v, errs, base=None) -> tuple:
    """(the ``safety`` section as written, its loaded SafetyProfile or None). ``safety.profile``: a path relative to the
    manifest or an inline mapping (schema: docs/safety.md); errors name the field path."""
    if v is None:
        return {}, None
    if not isinstance(v, dict):
        errs.append(f"safety: must be a mapping, got {type(v).__name__}")
        return {}, None
    hz = v.get("hazards")
    if hz is not None and not (isinstance(hz, list) and all(isinstance(h, dict) for h in hz)):
        errs.append("safety.hazards: must be a list of mappings {objects, places, say}")
    prof = None
    if v.get("profile") is not None:
        from ..core.safety.profile import load
        prof, perrs = load(v["profile"], base, "safety.profile")
        errs.extend(perrs)
    return dict(v), prof


def _pack(v, errs, base=None) -> dict:
    """The ``pack:`` section as written, after its schema was checked (``contract.pack``; the files it names are read relative
    to the manifest); errors name the field path. {} when the manifest has none: schema 1, the engine's standard pack."""
    if v is None:
        return {}
    from .pack_files import read
    try:
        read(v, base)
    except PackError as e:
        errs.extend(e.errors)
    return dict(v) if isinstance(v, dict) else {}


def _check_caps(caps: dict, errs: list) -> None:
    for k in ("base", "lift", "head", "drawer"):
        if k in caps and not isinstance(caps[k], bool):
            errs.append(f"capabilities.{k}: must be true / false, got {caps[k]!r}")
    for k in ("arms", "arm"):
        if k in caps and not (isinstance(caps[k], int) and caps[k] >= 0):
            errs.append(f"capabilities.{k}: must be a count (0, 1, 2 ...), got {caps[k]!r}")
    if "hands" in caps:
        h = caps["hands"]
        ok = (isinstance(h, list) and all(isinstance(x, str) and x for x in h)) or \
             (isinstance(h, int) and h >= 0)
        if not ok:
            errs.append(f"capabilities.hands: must be a list of hand names such as [right], got {h!r}")


def _str_list(v, where, errs, pred=False) -> list:
    if v is None:
        return []
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list):
        errs.append(f"{where}: must be a list of strings, got {type(v).__name__}")
        return []
    out = []
    for j, x in enumerate(v):
        if not isinstance(x, str) or not x.strip():
            errs.append(f"{where}[{j}]: must be a non-empty string, got {x!r}")
        elif pred and not _PRED_RE.match(x.strip()):
            errs.append(f"{where}[{j}]: {x!r} is not a predicate like 'at(?obj)' or 'not opened(?c)'")
        else:
            out.append(x.strip())
    return out


def _params(v, where, errs) -> dict:
    if v is None:
        return {}
    if not isinstance(v, dict):
        errs.append(f"{where}: must be a JSON schema mapping, got {type(v).__name__}")
        return {}
    if "type" in v and v["type"] != "object":
        errs.append(f"{where}.type: must be 'object' (skill kwargs), got {v['type']!r}")
    props = v.get("properties", {})
    if props is None:
        props = {}
    if not isinstance(props, dict):
        errs.append(f"{where}.properties: must be a mapping of param name -> schema")
        props = {}
    for k, sch in props.items():
        if sch is None:
            continue
        if not isinstance(sch, dict):
            errs.append(f"{where}.properties.{k}: must be a schema mapping such as {{type: string}}")
            continue
        t = sch.get("type")
        types = t if isinstance(t, list) else [t] if t is not None else []
        bad = [x for x in types if x not in _JSON_TYPES]
        if bad:
            errs.append(f"{where}.properties.{k}.type: {bad[0]!r} is not a JSON schema type "
                        f"({', '.join(sorted(_JSON_TYPES))})")
    req = v.get("required", [])
    if req is None:
        req = []
    if not isinstance(req, list) or not all(isinstance(x, str) for x in req):
        errs.append(f"{where}.required: must be a list of param names")
    else:
        for x in req:
            if x not in props:
                errs.append(f"{where}.required: {x!r} is not in {where}.properties")
    return dict(v)


def _verify(v, where, errs) -> list:
    if v is None:
        return []
    if not isinstance(v, list):
        v = [v]
    out = []
    for j, x in enumerate(v):
        w = f"{where}[{j}]"
        if isinstance(x, str):            # shorthand: verify: [symbolic]
            x = {"kind": x}
        if not isinstance(x, dict):
            errs.append(f"{w}: must be a mapping such as {{kind: sensor, skill: <a skill that checks>}}")
            continue
        kind = x.get("kind")
        if kind not in VERIFY_KINDS:
            errs.append(f"{w}.kind: {kind!r} is not one of {', '.join(VERIFY_KINDS)}")
            continue
        unknown = set(x) - {"kind", "skill", "prompt", "expect"}
        if unknown:
            errs.append(f"{w}: unknown key(s) {', '.join(sorted(unknown))} (allowed: kind, skill, prompt, expect)")
        skill, prompt, expect = x.get("skill"), x.get("prompt"), x.get("expect")
        if expect is not None and not isinstance(expect, bool):
            errs.append(f"{w}.expect: must be true / false (what the sensor's isdone must be)")
            continue
        if kind == "sensor" and (not isinstance(skill, str) or not skill.strip()):
            errs.append(f"{w}.skill: a sensor verify names the robot skill that checks the outcome")
            continue
        if skill is not None and not isinstance(skill, str):
            errs.append(f"{w}.skill: must be a skill name")
            continue
        if prompt is not None and not isinstance(prompt, str):
            errs.append(f"{w}.prompt: must be a string")
            continue
        out.append(VerifySpec(kind=kind, skill=skill.strip() if skill else None, prompt=prompt, expect=expect))
    return out


def _errors(v, where, errs) -> list:
    if v is None:
        return []
    if not isinstance(v, list):
        v = [v]
    out = []
    for j, x in enumerate(v):
        c = FailureCode.try_parse(x)
        if c is None:
            errs.append(f"{where}[{j}]: {x!r} is not a FailureCode "
                        f"(valid: {', '.join(c.value for c in FailureCode)})")
        elif c not in out:
            out.append(c)
    return out


def _skill(s, where, errs) -> Optional[SkillSpec]:
    if not isinstance(s, dict):
        errs.append(f"{where}: must be a mapping with at least name and action, got {type(s).__name__}")
        return None
    n0 = len(errs)
    name = s.get("name")
    if not isinstance(name, str) or not name.strip():
        errs.append(f"{where}.name: required, the robot's skill name (as in skills_config.py)")
        name = ""
    where_n = f"{where}" + (f" ({name})" if name else "")
    action = s.get("action")
    if not isinstance(action, str) or not _ACTION_RE.match(action.strip()):
        errs.append(f"{where_n}.action: required, a CamelCase abstract action such as MoveTo / Pick, got {action!r}")
        action = ""
    params = _params(s.get("params"), f"{where_n}.params", errs)
    pre = _str_list(s.get("pre"), f"{where_n}.pre", errs, pred=True)
    hold = _str_list(s.get("hold"), f"{where_n}.hold", errs, pred=True)
    effects = _str_list(s.get("effects"), f"{where_n}.effects", errs, pred=True)
    verify = _verify(s.get("verify"), f"{where_n}.verify", errs)
    interruptible = s.get("interruptible", True)
    if not isinstance(interruptible, bool):
        errs.append(f"{where_n}.interruptible: must be true / false, got {interruptible!r}")
        interruptible = True
    errors = _errors(s.get("errors"), f"{where_n}.errors", errs)
    version = _version(s.get("version", "1.0"), f"{where_n}.version", errs)
    aliases = s.get(ALIAS_ACTIONS_KEY)
    if aliases is not None and (not isinstance(aliases, list)
                                or not all(isinstance(x, str) and _ACTION_RE.match(x) for x in aliases)):
        errs.append(f"{where_n}.{ALIAS_ACTIONS_KEY}: must be a list of CamelCase actions such as [PutIn]")
    if len(errs) > n0:
        return None
    return SkillSpec(name=name.strip(), action=action.strip(), params=params, pre=pre, hold=hold,
                     effects=effects, verify=verify, interruptible=interruptible, errors=errors,
                     version=version, extra={k: v for k, v in s.items() if k not in _SKILL_KEYS})
