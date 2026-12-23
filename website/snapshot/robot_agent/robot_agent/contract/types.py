













class FailureCode(str, Enum):
    """Why a skill failed, the same for every robot. An adapter maps its
    device errors onto these; the recovery policy (``recovery.py``) is keyed
    on them."""
    ABSENT = "absent"                                   # looked, the object is not there
    PERCEPTION_UNAVAILABLE = "perception_unavailable"   # could not look (camera / detector down)
    UNREACHABLE = "unreachable"                         # seen, but out of reach from here
    BLOCKED = "blocked"                                 # path / spot occupied
    GRASP_FAILED = "grasp_failed"                       # gripper closed (or opened) on the wrong thing
    DROPPED = "dropped"                                 # held object lost
    HW_FAULT = "hw_fault"                               # device / server fault
    ESTOP = "estop"                                     # emergency stop pressed
    TIMEOUT = "timeout"                                 # no answer in time
    CANCELLED = "cancelled"                             # the user stopped it
    SOFTWARE = "software"                               # a bug in the skill: retrying cannot help
    UNKNOWN = "unknown"                                 # legacy result with no usable reason
    BUDGET_EXCEEDED = "budget_exceeded"                 # the run used its LLM-call budget: not retried
    BUSY = "busy"                                      # a running command uses these parts: not run
    UNSUPPORTED = "unsupported"                        # this robot-backend pair cannot do it: not run

    @classmethod
    def parse(cls, value) -> "FailureCode":
        """``'grasp_failed'`` / ``'GRASP_FAILED'`` / ``FailureCode.GRASP_FAILED``
        -> the member. ValueError for anything else."""
        if isinstance(value, cls):
            return value
        if isinstance(value, str):
            s = value.strip()
            try:
                return cls(s.lower())
            except ValueError:
                pass
            if s.upper() in cls.__members__:
                return cls.__members__[s.upper()]
        raise ValueError(f"{value!r} is not a FailureCode (valid: {', '.join(c.value for c in cls)})")

    @classmethod
    def try_parse(cls, value) -> Optional["FailureCode"]:
        try:
            return cls.parse(value)
        except ValueError:
            return None


# the call was refused, nothing was run: a sensor that answers one of these read nothing
NOT_RUN_CODES = frozenset({FailureCode.ESTOP, FailureCode.BUSY, FailureCode.UNSUPPORTED})






@dataclass
class SkillResult:
    """What a skill returns. Replaces the ``{'isdone', 'msg'}`` dict; old
    results go through :meth:`from_legacy`, and :meth:`to_legacy` gives the
    dict the current loops read."""
    ok: bool
    code: Optional[FailureCode] = None
    msg: str = ""
    device: Optional[str] = None
    data: dict = field(default_factory=dict)          # pose, conf, image ref ... as evidence

    def __post_init__(self):
        self.ok = bool(self.ok)
        if self.code is not None and not isinstance(self.code, FailureCode):
            self.code = FailureCode.parse(self.code)
        if not self.ok and self.code is None:
            from .failures import classify_legacy_failure
            self.code = classify_legacy_failure(self.msg)
        if self.ok:
            self.code = None
        self.msg = "" if self.msg is None else str(self.msg)

    @classmethod
    def success(cls, msg: str = "", **data) -> "SkillResult":
        return cls(True, None, msg, data=data)

    @classmethod
    def failure(cls, code, msg: str = "", device: Optional[str] = None, **data) -> "SkillResult":
        return cls(False, FailureCode.parse(code), msg, device, data)

    @classmethod
    def from_legacy(cls, raw: Any, strict: bool = False) -> "SkillResult":
        """Any skill return value -> SkillResult.

        * ``SkillResult``                  -> itself
        * ``{'isdone': b, 'msg': s, ...}`` -> ok=b; on failure the code is the
          dict's own ``code`` when it is a FailureCode, else
          :func:`classify_legacy_failure` of the msg
        * ``{'ok': b, 'code': c, ...}``    -> ok=b (switchbot style); a non-
          FailureCode ``code`` (an int) is kept as ``data['legacy_code']`` and
          ``result`` doubles as the msg
        * ``bool``                         -> ok=bool
        * ``str``                          -> ok=True, the text in msg (a reply)
        * ``None`` / a dict with neither flag / anything else -> ok=True, as the
          direct path (``unified_agent``) reads it. ``strict=True`` makes these
          a failure (code UNKNOWN), as the planner's verdict does today.
        """
        if isinstance(raw, cls):
            return raw
        if raw is None:
            return cls(False, FailureCode.UNKNOWN, "skill returned nothing") if strict else cls(True)
        if isinstance(raw, bool):
            return cls(raw, None if raw else FailureCode.UNKNOWN)
        if isinstance(raw, str):
            return cls(True, None, raw)
        if not isinstance(raw, dict):
            return cls(True, data={"result": raw})

        data = {k: v for k, v in raw.items() if k not in _LEGACY_STATUS_KEYS}
        if "isdone" in raw:
            ok = bool(raw.get("isdone"))
        elif "ok" in raw:
            ok = bool(raw.get("ok"))
        else:
            ok = not strict
        msg = raw.get("msg")
        if msg is None and "ok" in raw and isinstance(raw.get("result"), str):
            msg = raw["result"]
        msg = "" if msg is None else str(msg)
        code = FailureCode.try_parse(raw.get("code")) if "code" in raw else None
        if "code" in raw and code is None:
            data["legacy_code"] = raw.get("code")
        device = raw.get("device")
        if not ok and code is None:
            from .failures import classify_legacy_failure
            code = classify_legacy_failure(msg)
        return cls(ok, code if not ok else None, msg, None if device is None else str(device), data)

    def to_legacy(self) -> dict:
        """The ``{'isdone', 'msg', ...}`` dict the current loops and skills
        read; ``code`` / ``device`` ride along for whoever knows them."""
        out = dict(self.data)
        out["isdone"] = self.ok
        out["msg"] = self.msg
        if self.code is not None:
            out["code"] = self.code.value
        if self.device is not None:
            out["device"] = self.device
        return out

    def __bool__(self) -> bool:
        return self.ok
