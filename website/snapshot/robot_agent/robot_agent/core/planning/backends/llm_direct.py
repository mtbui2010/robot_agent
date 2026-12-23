



















































































    def generate_plan(
        self,
        task: str,
        obs: str,
        visible_objects: list[str],
    ) -> tuple[list[dict], dict]:
        # obs / visible_objects are unused: the direct planner plans from the command and the
        # robot's prompt (manifest, places, examples). They are accepted to satisfy the interface.
        plan = self._plan_string(task)
        return self._steps(plan), {"raw": plan}
