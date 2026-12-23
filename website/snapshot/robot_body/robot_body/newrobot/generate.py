


























# short, lower case, single underscores: it becomes a package, a container and an image name
NAME = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*")
NAME_MAX = 24
RESERVED = ("robot", "test", "tests")
# make and docker split paths on these
BAD_IN_PATH = re.compile(r"[\s:#$\"']")
PLACEHOLDER = re.compile(r"@@([A-Z_]+)@@")















def check_name(name: str) -> None:
    # shape first, then words that would be confusing
    if not NAME.fullmatch(name) or not 2 <= len(name) <= NAME_MAX or keyword.iskeyword(name):
        raise Refused(f"invalid name {name!r}: 2..{NAME_MAX} of a-z, 0-9 and single _, "
                      "starting with a letter")
    if name in RESERVED or name.endswith("_robot"):
        raise Refused(f"invalid name {name!r}: give the short name (the repo is <name>_robot)")


def _check_target(name: str, parent: Path) -> Path:
    # the parent is never made for the person
    if not parent.is_dir():
        raise Refused(f"no folder {parent} (DIR=<parent>)")
    folder = parent / f"{name}_robot"
    # a path make cannot carry, or something already there
    if BAD_IN_PATH.search(str(folder)):
        raise Refused(f"the path {folder} holds a space or one of : # $ quotes")
    if folder.exists() or folder.is_symlink():
        raise Refused(f"{folder} exists: nothing is written into an existing folder")
    return folder


def _pick_slot(taken: dict, wanted) -> int:
    # a slot the person asks for must be free too
    if wanted is not None:
        if not valid_slot(wanted):
            raise Refused(f"slot must be 0..{MAX_SLOT}, got {wanted!r}")
        if wanted in taken:
            raise Refused(f"slot {wanted} is taken by {', '.join(taken[wanted])}")
        return wanted
    # else the lowest free one
    free = [slot for slot in range(MAX_SLOT + 1) if slot not in taken]
    if not free:
        raise Refused(f"no free slot in 0..{MAX_SLOT}: {taken}")
    return free[0]


























def render(text: str, words: dict) -> str:
    # an unknown word is a mistake of the template: KeyError, never left in the file
    return PLACEHOLDER.sub(lambda found: words[found.group(1)], text)


def _files(words: dict):
    """(relative path, content) of every file of the new repo; all rendered before any write."""
    # path and text are filled alike
    for template in sorted(TEMPLATES.rglob(f"*{SUFFIX}")):
        parts = template.relative_to(TEMPLATES).as_posix()[: -len(SUFFIX)].split("/")
        path = "/".join(words["PKG"] if part == "PKG" else part for part in parts)
        # a word in the file name (profile/@@NAME@@.yaml) is filled like one in the text
        yield render(path, words), render(template.read_text(encoding="utf-8"), words)


def new_robot(name: str, parent, scan, slot=None, kind=DEFAULT_KIND) -> Made:
    """Write <parent>/<name>_robot as a git repo on main. `scan`: folders that hold robots."""
    # every refusal comes before the first write
    check_name(name)
    check_kind(kind)
    parent = Path(parent).resolve()
    folder = _check_target(name, parent)
    roots = [parent, *(Path(root) for root in scan)]
    # two robots of one name would share containers
    other = robot_with_name(roots, name)
    if other is not None:
        raise Refused(f"the robot {name!r} already exists: {other}")
    taken = taken_slots(roots)
    slot = _pick_slot(taken, slot)
    # a broken template fails before the folder exists
    files = list(_files(values(name, slot)))
    folder.mkdir()
    for path, content in files:
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    # a repo on main, nothing committed
    subprocess.run(["git", "-C", str(folder), "init", "-q", "-b", "main"], check=True)
    return Made(folder, slot, taken)
