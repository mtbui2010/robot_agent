
















def _limit_value(fact, joint_name, label, allow_assumed):
    """Return a usable limit number; refuse a missing, non-finite or (unless allowed) assumed."""
    if fact is None or fact.value is None:  # never guess a limit
        raise refusal(f"joint {joint_name!r}: no {label} limit in the profile")
    if not _is_number(fact.value):  # nan or inf would switch the clip off silently
        raise refusal(f"joint {joint_name!r}: {label} limit {fact.value!r} is not finite")
    if fact.source != SOURCED and not allow_assumed:  # an unknown origin counts as assumed
        raise refusal(f"joint {joint_name!r}: {label} limit is assumed, not sourced")
    return float(fact.value)


def check_joint_limits(joint):
    """Raise BackendError for a joint whose limits are present but unusable (checked at build)."""
    values = [getattr(getattr(joint, key, None), "value", None) for key in ("lower", "upper")]
    if None not in values:  # a missing limit is refused later, at command time
        if not all(_is_number(v) for v in values) or values[0] >= values[1]:
            raise BackendError(f"joint {joint.name!r}: limits {values} need finite lower < upper")
    for key in ("max_velocity", "max_step"):  # optional or required later; if present it is usable
        value = getattr(getattr(joint, key, None), "value", None)
        if value is not None and not (_is_number(value) and value > 0):
            raise BackendError(f"joint {joint.name!r}: {key} (velocity/step) {value!r} must be > 0")


def check_watchdog_s(watchdog_s):
    """Raise BackendError unless the watchdog time is a finite positive number."""
    if not (_is_number(watchdog_s) and watchdog_s > 0):  # nan would make it never expire
        raise BackendError(f"watchdog_s must be a finite number > 0, got {watchdog_s!r}")


def max_step_for(joint, dt, allow_assumed):
    """Largest allowed move for one command: min(max_step, max_velocity * dt)."""
    velocity = _limit_value(joint.max_velocity, joint.name, "velocity", allow_assumed)
    step = velocity * max(dt, 0.0)  # no time passed means no motion allowed
    if joint.max_step is not None and joint.max_step.value is not None:  # an optional second cap
        step = min(step, _limit_value(joint.max_step, joint.name, "step", allow_assumed))
    return step


def clip_target(joint, target, last, dt, allow_assumed):
    """Clip target to `last` +- the step limit, then to the position limits (they win)."""
    if not math.isfinite(target):
        raise refusal(f"joint {joint.name!r}: non-finite target {target!r}")
    if not _is_number(last):  # a NaN here would silently switch the step clip off
        raise refusal(f"joint {joint.name!r}: last position {last!r} is not a finite number")
    lower = _limit_value(joint.lower, joint.name, "lower", allow_assumed)
    upper = _limit_value(joint.upper, joint.name, "upper", allow_assumed)
    step = max_step_for(joint, dt, allow_assumed)
    if last < lower - step or last > upper + step:  # too far outside to be pulled back in a step
        raise refusal(f"joint {joint.name!r}: position {last} is outside [{lower}, {upper}]")
    stepped = min(max(target, last - step), last + step)  # per-command step limit
    return min(max(stepped, lower), upper)  # the position limit has the last word


class Watchdog:
    """Expires when nothing was fed for `timeout_s` according to the injected clock `now`."""

    def __init__(self, timeout_s, now):
        self.timeout_s = timeout_s  # seconds of silence allowed
        self._now = now  # injected monotonic clock
        self._fed_at = now()  # starts fed

    def feed(self):
        """Record a sign of life (a command sent or a fresh state read)."""
        self._fed_at = self._now()

    def expired(self):
        """True when the silence is longer than the timeout."""
        return self._now() - self._fed_at > self.timeout_s
