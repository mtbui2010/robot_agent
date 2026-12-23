

















class TravelCfg(BaseModel):
    """Declared driving data of one robot (travel.py): used only to choose a preset robot, never to move one."""

    speed_mps: float = Field(gt=0, allow_inf_nan=False)   # travel speed of the base, not its limit
    drive_steps: list[str] = Field(min_length=1)          # the step names of this robot that drive to their first value
    source: Optional[str] = None
    assumed: bool = False
    # how old the robot's live pose may be to count; the default is an assumption, not a measurement
    max_pose_age_s: float = Field(5.0, gt=0, allow_inf_nan=False)
    # speed_mps caps the speed a robot reports with its live pose, unless this opts it in to a faster one
    trust_faster_speed: bool = False

    @model_validator(mode="after")
    def _labelled(self) -> "TravelCfg":
        if not self.source and not self.assumed:
            raise ValueError("needs a `source` label or `assumed: true`")
        return self


class RobotCfg(BaseModel):
    id: str
    url: str
    real: bool = True            # a robot that does not declare `real` is REAL
    start_hint: Optional[str] = None   # OPTIONAL data: how to start this robot; `preflight` prints it when the robot does not answer
    travel: Optional[TravelCfg] = None   # OPTIONAL: no data = travel time is not used

    @field_validator("id")
    @classmethod
    def _id_ok(cls, v: str) -> str:
        if not re.fullmatch(r"[a-z0-9_]+", v):
            raise ValueError("must match [a-z0-9_]+")
        if v == "all":                           # `robot: all` in a plan preset means every robot
            raise ValueError("'all' cannot be a robot id")
        return v























































    world_camera_url: Optional[str] = None

    @field_validator("world_camera_url")
    @classmethod
    def _camera_url_ok(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        v = v.strip().rstrip("/")
        if not re.match(r"https?://[^/\s]+", v):
            raise ValueError("must be an http(s) url")
        return v

    @model_validator(mode="after")
    def _check(self) -> "FleetConfig":
        ids = [r.id for r in self.robots]
        if len(set(ids)) != len(ids):
            raise ValueError("robots: ids must be unique")
        if self.policy.approval == "auto" and any(r.real for r in self.robots):
            raise ValueError("policy.approval: 'auto' is refused while any robot is real")
        uw = self.policy.understand_with
        if uw != "first_idle" and uw not in ids:
            raise ValueError(f"policy.understand_with: unknown robot '{uw}'")
        for name in self.exclusive:
            if name not in self.places:
                raise ValueError(f"exclusive: '{name}' is not in places")
        return self













def _loc(err: dict) -> str:
    return ".".join(str(p) for p in err.get("loc", ())) or "(file)"


def build(raw: dict) -> FleetConfig:
    """Validate a raw mapping into a FleetConfig; the error names the fields (no label check: see `load`)."""
    try:
        return FleetConfig(**raw)
    except ValidationError as e:
        raise ConfigError("; ".join(f"{_loc(x)}: {x['msg']}" for x in e.errors())) from e


def load(path) -> FleetConfig:
    p = Path(path)
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise ConfigError(f"{p}: cannot read: {e}") from e
    if raw is None:                  # an empty file (or only comments): a fleet with no robots; `assumed` = nothing was declared
        return build({"assumed": True})
    if not isinstance(raw, dict):
        raise ConfigError(f"{p}: the top level must be a mapping")
    if not raw.get("source") and raw.get("assumed") is not True:
        raise ConfigError("source: the file has no `source` label and `assumed` is not true")
    return build(raw)


def save(cfg: FleetConfig, path) -> None:
    """Write the config back atomically (temp file in the same folder, then rename). Keeps `source` / `assumed`.

    Comments of the old file are not kept (yaml dump). Refuses a config without a label: `load` would refuse the file.
    """
    if not cfg.source and not cfg.assumed:
        raise ConfigError("source: the config has no `source` label and `assumed` is not true; not written")
    raw = cfg.model_dump(mode="json")
    if raw.get("world_camera_url") is None:
        raw.pop("world_camera_url", None)        # off: the key is not written
    labels = {k: raw.pop(k) for k in ("source", "assumed")}
    head = {k: v for k, v in labels.items() if v not in (None, False)}
    text = yaml.safe_dump({**head, **raw}, sort_keys=False, allow_unicode=True)
    write_text_atomic(path, text)
