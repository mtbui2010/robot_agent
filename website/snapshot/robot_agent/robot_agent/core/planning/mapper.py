















































































































    def to_skill(
        self, step: dict, world: WorldState
    ) -> Optional[tuple[str, dict]]:
        """Map one SAGE ``step`` to ``(skill_name, params)`` or ``None``.

        Returns
        -------
        None
            If ``action`` is a no-op (``NOOP_ACTIONS``) -- the driver marks it
            done without touching the robot.
        (skill_name, params)
            For a mappable action. ``params`` is a dict of the shape the robot's
            skills expect, e.g. ``{'inputs': '<robot-name>'}``.

        Raises
        ------
        Unmappable
            If ``action`` is not in ``SUPPORTED_ACTIONS`` or has no
            ``SKILL_MAP`` entry (``ACTION_MAPPER_SPEC.md`` sections 2 & 6).
        """
        if concrete.is_concrete(step):
            return self._concrete(step)
        action = self._action(step)
        if not action:
            raise Unmappable("step has no action")
        if self._adapter is not None:
            from robot_agent.contract import Unbindable
            try:
                return self._adapter.bind(step, world)
            except Unbindable as e:
                raise Unmappable(str(e)) from e

        # No-op actions: succeed without a skill call.
        if action in self._noop():
            return None








        skill_map = self._skill_map()
        if action not in skill_map:
            raise Unmappable(
                f"no skill for action {action!r} on object "
                f"{self._object(step)!r} (no SKILL_MAP entry)"
            )
        skill_name = skill_map[action]

        # Resolve the argument name.
        obj = self._object(step)

        # SAGE ``Pick`` carries no object -> take it from world.found
        # (ACTION_MAPPER_SPEC.md section 2 / table note).
        if action == "Pick" and not obj:
            if not world.found:
                raise Unmappable("Pick requested but nothing has been found")
            obj = world.found

        if not obj:
            raise Unmappable(f"action {action!r} requires an object")

        # Build params: location-like actions name a place (to_loc), object-like
        # actions name a graspable object (to_obj).
        if action in _LOCATION_ACTIONS:
            value = self.namemap.to_loc(obj)
        else:
            value = self.namemap.to_obj(obj)

        params = {"inputs": value}
        return skill_name, params
