

























































        min_conf = (find_props.get("min_conf") or {}).get("default", 0)
        self.cfg.update({
            "clarify_rounds": int(overrides.get("clarify_rounds", env("ROBOT_AGENT_CLARIFY_ROUNDS", "3"))),
            # Find failures before asking the person where the object is (each one goes to the planner first): the ABSENT rule's retries
            "search_max": int(overrides.get("search_max", env("ROBOT_AGENT_SEARCH_MAX", self.robot.policy.rule_for(FailureCode.ABSENT).retries))),
            # searches now go through the planner's replan, so the budget is larger than the plain loop's 3
            "max_replans": int(overrides.get("max_replans", env("ROBOT_AGENT_MAX_REPLANS", "6"))),
            "pick_retries": int(overrides.get("pick_retries", self.robot.policy.rule_for(STEP_LADDER["Pick"][0]).retries)),
            # planner repairs (SubgoalRepair) of the first plan driven by the checker's findings
            "edit_rounds": int(overrides.get("edit_rounds", env("ROBOT_AGENT_EDIT_ROUNDS", "3"))),
























































    def _resolve_options_cfg(self, overrides) -> None:
        """The SAGE-v2, understand-model and role-model keys, then the registered options (``core/options``): their keys are
        resolved by the options' own specs and mirrored into ``self.cfg`` by their legacy names."""
        self.cfg.update(self._v2_cfg(overrides), **self._um_cfg(overrides), **self._rm_cfg(overrides))
        self.options = Dispatcher(LoopServices(self), overrides, os.environ, getattr(self.robot.manifest, "planner", None))
        self.cfg.update(self.options.mirror())

    def _v2_cfg(self, overrides) -> dict:
        """The SAGE-v2 options (docs/env.md): run option > environment > the robot's manifest > default. Round 14:
        ``dialog_agree2`` is the extension of ``dialog_agree`` and includes it."""
        cfg = self._v2_cfg_base(overrides)
        if cfg.get("dialog_agree2"):
            cfg["dialog_agree"] = True
        return cfg
