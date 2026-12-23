








def check_profile(profile: RobotProfile) -> list[str]:
    """All broken rules as strings like 'joint X: reason' (empty list = ok)."""
    reasons: list[str] = []
    if not profile.joints:  # a robot without joints cannot be clipped or ordered
        reasons.append("profile: no joints")
    reasons += _duplicate_names(profile)
    # a capability the backends do not know could never be satisfied
    allowed = ", ".join(sorted(KNOWN_CAPABILITIES))
    reasons += [f"capabilities: unknown name {name!r} (allowed: {allowed})"
                for name in sorted(profile.capabilities - KNOWN_CAPABILITIES)]
    for spec in profile.joints:  # every joint is checked on its own
        reasons += _check_joint(spec)
    reasons += _check_poses(profile)
    for cam in profile.cameras:  # a camera is two facts: its topic and its size
        reasons += _check_facts(f"camera {cam.name}", {"topic": cam.topic, "size_wh": cam.size_wh})
    reasons += _check_facts("contract", dict(profile.contract))
    reasons += _check_sim_ros(profile)
    reasons += _check_facts("ports", dict(profile.ports))
    reasons += _check_facts("tool", dict(profile.tool)) + _check_tool(profile)
    reasons += _check_facts_tree("hardware_facts", profile.hardware_facts)
    return reasons


















def _duplicate_names(profile: RobotProfile) -> list[str]:
    """Duplicate names among joints, cameras, poses and the joints inside each pose."""
    out = _repeats("joint", profile.names())
    out += _repeats("camera", [cam.name for cam in profile.cameras])
    out += _repeats("pose", list(profile.poses))
    for pose_name, pose in profile.poses.items():  # the same joint twice in one pose
        out += _repeats(f"pose {pose_name}: joint", list(pose))
    return out


def _check_facts(owner: str, facts: dict[str, Fact]) -> list[str]:
    """Every fact needs a known source; sourced needs a ref, assumed needs a note (also in ref)."""
    out: list[str] = []
    for key, fact in facts.items():
        if not fact.source:  # a bare value has no origin: it could be invented
            out.append(f"{owner}: {key}: missing source (sourced or assumed)")
        elif fact.source not in SOURCES:
            out.append(f"{owner}: {key}: unknown source {fact.source!r}")
        elif not str(fact.ref or "").strip():  # the origin must be traceable
            what = "a ref" if fact.source == "sourced" else "a note in ref"
            out.append(f"{owner}: {key}: {fact.source} fact needs {what}")
    return out



















































def _check_joint(spec: JointSpec) -> list[str]:
    """Rules of one joint: unit, kind, facts, limits order, home inside limits."""
    owner = f"joint {spec.name}"
    out = _check_units(owner, spec) + _check_facts(owner, spec.facts())
    low, high, home = spec.lower.value, spec.upper.value, spec.home.value
    for key in ("lower", "upper", "home"):  # these three must be real numbers
        if not _is_number(spec.facts()[key].value):
            out.append(f"{owner}: {key} must be a finite number")
    # order and home are only comparable when the numbers are valid
    if _is_number(low) and _is_number(high) and low >= high:
        out.append(f"{owner}: lower {low} must be below upper {high}")
    elif all(_is_number(v) for v in (low, high, home)) and not low <= home <= high:
        out.append(f"{owner}: home {home} outside limits [{low}, {high}]")
    # optional, but when stated they must be positive
    for key in ("max_velocity", "max_step", "damping", "effort_limit"):
        fact = spec.facts().get(key)
        stated = fact is not None and fact.value is not None
        if stated and not (_is_number(fact.value) and fact.value > 0):
            out.append(f"{owner}: {key} must be a positive number or unknown")
    return out


def _check_units(owner: str, spec: JointSpec) -> list[str]:
    """Unit and kind must be known and agree (revolute = rad, prismatic = m)."""
    out: list[str] = []
    if spec.unit not in UNITS:  # only SI units are allowed
        out.append(f"{owner}: unknown unit {spec.unit!r} (allowed: {', '.join(UNITS)})")
    if spec.kind not in KIND_UNIT:
        out.append(f"{owner}: unknown kind {spec.kind!r} (allowed: {', '.join(KIND_UNIT)})")
    elif spec.unit in UNITS and KIND_UNIT[spec.kind] != spec.unit:  # e.g. a prismatic joint in rad
        out.append(f"{owner}: kind {spec.kind} needs unit {KIND_UNIT[spec.kind]}, got {spec.unit}")
    return out


def _check_poses(profile: RobotProfile) -> list[str]:
    """Named poses may only name known joints and stay inside their limits."""
    out: list[str] = []
    known = {spec.name: spec for spec in profile.joints}  # lookup of limits by joint name
    for pose_name, pose in profile.poses.items():
        for joint_name, value in pose.items():
            spec = known.get(joint_name)
            if spec is None:  # a pose cannot move a joint the robot does not have
                out.append(f"pose {pose_name}: unknown joint {joint_name}")
            elif _is_number(value) and _is_number(spec.lower.value) \
                    and _is_number(spec.upper.value):
                if not spec.lower.value <= value <= spec.upper.value:  # a pose may not pass a limit
                    out.append(f"pose {pose_name}: {joint_name} {value} outside limits")
            elif not _is_number(value):
                out.append(f"pose {pose_name}: {joint_name} must be a finite number")
    return out
