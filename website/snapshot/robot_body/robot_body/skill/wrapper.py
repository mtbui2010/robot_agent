










class SkillError(ValueError):
    """A request the skill will not carry out; the message says why."""

    def __init__(self, message, code="software"):
        super().__init__(message)  # the message is the reason
        self.code = code  # a robot_agent failure code


def skill(func=None, *, extra_keys=()):
    """Make `func(node, **params)` a skill that returns a result dict and never raises.

    A parameter the skill does not know is refused: a misspelt one must not be dropped silently.
    The exception is a plan step: the agent adds the earlier results (always `isdone`) to its
    parameters, so there the unknown ones are ignored. `extra_keys` = names a **kwargs skill reads.
    """
    if func is None:  # used as @skill(extra_keys=...)
        return functools.partial(skill, extra_keys=extra_keys)  # waits for the function
    signature = inspect.signature(func)  # tells a bad call from a bug inside the skill

    @functools.wraps(func)
    def wrapper(node=None, **params):  # the shape robot_agent calls
        if "isdone" in params:  # a plan step: drop what earlier steps added
            params = _own_params(signature, extra_keys, params)
        try:
            signature.bind(node, **params)  # checked before the skill runs
        except TypeError as exc:
            return fail("software", f"bad parameters for {func.__name__}: {exc}")
        try:
            result = func(node, **params)  # the skill itself
        except SkillError as exc:
            return fail(exc.code, f"{func.__name__}: {exc}")
        except ServiceError as exc:  # also a timeout: stop, do not retry
            return fail("hw_fault", f"{func.__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001  (a bug: still a failed step, not a crash)
            return fail("software", f"{func.__name__}: software error: {exc!r}")
        # `ok` and `code` are added here, so no skill can forget them
        if isinstance(result, dict) and "isdone" in result:
            return normalised(result)
        return result

    return wrapper
