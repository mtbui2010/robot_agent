

































































































    def _clean_target(self, joints, values):
        """{joint: clipped target}; GoalRefused for a wrong count, non-number or unknown joint."""
        known = set(self._profile.names())
        unknown = [name for name in joints if name not in known]
        if unknown:  # name them all so the action table can be fixed in one go
            raise GoalRefused(f"unknown joint(s): {', '.join(unknown)}")
        if len(values) != len(joints):  # a goal field is missing or extra
            raise GoalRefused(f"expected {len(joints)} values, got {len(values)}")
        try:
            numbers = [float(value) for value in values]
        except (TypeError, ValueError) as error:
            raise GoalRefused(f"goal values must be numbers: {error}") from error
        if not all(math.isfinite(number) for number in numbers):  # nan would poison the curve
            raise GoalRefused(f"goal values must be finite, got {list(values)!r}")
        return clip_to_limits(self._profile, dict(zip(joints, numbers)))
