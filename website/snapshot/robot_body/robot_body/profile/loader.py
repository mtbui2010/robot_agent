













MERGE_BY_NAME = ("joints", "cameras")  # lists of dicts merged by their `name`, not replaced


def load_profile(source, base_dir=None, check: bool = True) -> RobotProfile:
    """Load a profile from a yaml path or a dict; `check=True` raises ProfileError (all reasons)."""
    # a dict or a file path; either way the parent profiles are merged first
    if isinstance(source, Mapping):
        folder = Path(base_dir) if base_dir is not None else Path.cwd()  # `extends` starts here
        raw = _resolve(dict(source), folder, [])
    else:  # a file: its folder is where `extends` is looked up
        raw = _resolve_file(Path(source), [])
    profile = _build(raw)  # structure errors raise here, rule errors in the checker below
    if check:  # the checker lists every broken rule in one error
        reasons = check_profile(profile)
        if reasons:
            raise ProfileError("; ".join(reasons))  # one message, all reasons
    return profile


def _read_yaml(path: Path) -> dict:
    """Read one yaml file; the root must be a mapping."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as err:  # a missing or broken file is a profile error
        raise ProfileError(f"cannot read {path}: {err}") from err
    if not isinstance(data, dict):  # a list or a bare value cannot hold a profile
        raise ProfileError(f"{path}: the root must be a mapping")
    return data


def _resolve_file(path: Path, chain: list[Path]) -> dict:
    """Read a file and resolve its parents; a path seen twice in the chain is a cycle."""
    path = path.resolve()  # one spelling per file, so the cycle check works
    if path in chain:  # a -> b -> a would never end
        names = " -> ".join(p.name for p in chain + [path])
        raise ProfileError(f"extends cycle: {names}")
    return _resolve(_read_yaml(path), path.parent, chain + [path])


def _resolve(raw: dict, folder: Path, chain: list[Path]) -> dict:
    """Merge the parent named by `extends` under this dict (the child wins per key)."""
    parent_ref = raw.get("extends")  # a path relative to this file
    if not parent_ref:  # no parent: nothing to merge
        return raw
    # the parent is resolved first (it may extend another), then this file wins over it
    parent = _resolve_file(folder / str(parent_ref), chain)
    return _merge(parent, raw)


def _is_fact(node: Any) -> bool:
    """A fact dict ({value, ...}) is replaced as a whole, never merged key by key."""
    return isinstance(node, dict) and "value" in node


def _merge(parent: dict, child: dict) -> dict:
    """Child overrides parent per key; dicts merge, facts and plain lists are replaced."""
    out = dict(parent)  # a copy: the parent dict is never changed
    for key, value in child.items():  # every key the child states overrides or extends the parent
        if key in MERGE_BY_NAME and isinstance(value, list) and isinstance(parent.get(key), list):
            out[key] = _merge_named(parent[key], value)  # joints and cameras merge by name
        elif isinstance(value, dict) and isinstance(parent.get(key), dict) and not _is_fact(value):
            out[key] = _merge(parent[key], value)  # nested sections merge key by key
        else:  # a fact or a plain value is replaced as a whole
            out[key] = value
    return out  # the merged dict, still plain data


def _merge_named(parent_list: list, child_list: list) -> list:
    """Merge two lists of dicts by `name`: parent order first, new names appended."""
    # a duplicate inside one list must not vanish in the merge
    _reject_duplicate_names(parent_list)
    _reject_duplicate_names(child_list)
    # parent entries first, keyed by name, so the parent order is kept
    merged = {item["name"]: item for item in parent_list
              if isinstance(item, dict) and "name" in item}
    for item in child_list:  # override an entry of the same name, or append a new one
        name = item.get("name") if isinstance(item, dict) else None
        merged[name] = _merge(merged[name], item) if name in merged else item
    return list(merged.values())


def _reject_duplicate_names(items: list) -> None:
    """Raise ProfileError when two entries of one list share a `name`."""
    seen: set = set()  # names met so far in this list
    for item in items:
        name = item.get("name") if isinstance(item, dict) else None
        if name in seen:  # the dict merge would keep only one of them
            raise ProfileError(f"duplicate name {name!r} inside one list")
        seen.add(name)


def _strict_bool(raw: dict, key: str) -> bool:
    """A flag that loosens safety must be a real bool: the string 'false' is not False."""
    value = raw.get(key, False)  # absent means the safe default: not loosened
    if not isinstance(value, bool):  # "false", "no" and 1 are all refused, not coerced
        raise ProfileError(f"{key} must be true or false (a yaml bool), got {value!r}")
    return value






































































def _build(raw: dict) -> RobotProfile:
    """Turn the merged dict into a RobotProfile (structure errors raise ProfileError)."""
    if not raw.get("name"):  # the name identifies the robot in logs and ports
        raise ProfileError("the profile needs a name")
    poses = raw.get("poses") or {}
    if not isinstance(poses, dict):  # named poses are {pose: {joint: value}}
        raise ProfileError("poses must be a mapping")
    return RobotProfile(  # joint order in the file is the contract order
        name=str(raw["name"]), extends=raw.get("extends"),
        joints=tuple(_joint(item) for item in raw.get("joints") or []),
        poses={str(key): {str(j): v for j, v in (pose or {}).items()}
               for key, pose in poses.items()},
        cameras=tuple(_camera(item) for item in raw.get("cameras") or []),
        contract=_fact_map(raw.get("contract"), "contract"),
        ports=_fact_map(raw.get("ports"), "ports"),
        capabilities=_capabilities(raw.get("capabilities")),
        allow_assumed_limits=_strict_bool(raw, "allow_assumed_limits"),
        tool=_fact_map(raw.get("tool"), "tool"),  # optional kinematics facts
        hardware_facts=_fact_tree(raw.get("hardware_facts"), "hardware_facts"))  # optional tree
