

















































def _repos(roots):
    """Every robot repo folder directly under the roots, each once."""
    # the roots often overlap
    seen = set()
    for root in roots:
        for folder in sorted(Path(root).resolve().iterdir()):
            # robot_body itself (its mk holds defaults, not a robot's slot) is not a robot
            if folder in seen or not folder.is_dir() or folder.name.startswith(".") \
                    or (folder / "mk" / "robot.mk").is_file():
                continue
            seen.add(folder)
            yield folder


def taken_slots(roots) -> dict:
    """{slot: [repo names]} of the robots found under the roots."""
    # one entry per slot, each repo named once
    taken = {}
    for folder in _repos(roots):
        name = folder.name.split(WORKTREE_MARK)[0]
        for slot in _makefile_slots(folder) | _profile_slots(folder):
            if name not in taken.setdefault(slot, []):
                taken[slot].append(name)
    return dict(sorted(taken.items()))


def robot_with_name(roots, name: str):
    """The repo folder that already is the robot `name` (by folder or robot.yaml), or None."""
    # by folder name first, then by what robot.yaml says
    for folder in _repos(roots):
        if folder.name.split(WORKTREE_MARK)[0] == f"{name}_robot":
            return folder
        if (folder / "robot.yaml").is_file() and _yaml(folder / "robot.yaml").get("robot") == name:
            return folder
    return None
