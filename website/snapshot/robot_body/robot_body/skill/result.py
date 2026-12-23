



def answer(done, msg, code="", **extra) -> dict:
    """A result with the skill's own keys (`extra`) kept."""
    return normalised(dict(extra, isdone=done, msg=msg, code=code))  # one place for the shape


def fail(code, msg, **extra) -> dict:
    """A failed result."""
    return answer(False, msg, code, **extra)  # isdone and ok are False


def normalised(result) -> dict:
    """`result` (a dict with `isdone`) in the shared shape.

    A failure without a code is `software`: robot_agent then stops instead of retrying."""
    done = bool(result["isdone"])  # the verdict the skill gave
    code = "" if done else result.get("code") or "software"  # a success carries no code
    # other keys stay
    return dict(result, isdone=done, ok=done, code=code, msg=result.get("msg", ""))
