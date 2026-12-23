





























































    def _generate_and_certify(self, r):
        """The planner's plan, checked as written; critical findings go back to its sub-goal repair (if any)."""
        t_plan, r.plan_error = time.time(), None
        from ...run_control import call_cancellable, is_cancel
        r.compiled = goal_kinds.is_template(r.goals, goal_semantics.pack_of(self))
        if self.cfg.get("person_goals"):
            r.goals = goal_kinds.dedupe(r.goals)
        try:
            if r.compiled:
                # go / say / deliver goals: a fixed sequence of the robot's own actions, no LLM
                raw, meta = goal_kinds.compile_steps(
                    r.goals, r.world.arrived, r.robot.text("delivery", r.lang),
                    can_say="Say" in r.robot.plan_actions), {"method": "compiled"}
            else:
                raw, meta = self._plan_call(r, "generate_plan", r.restated, self._obs(r), [],
                                            what="plan", subgoals=self._subgoals(r))
        except Exception as e:
            if is_cancel(e):
                raise
            raw, meta, r.plan_error = [], {"error": str(e)}, e
        r.steps, tidied = self._tidy(r, self._ground_all(r, raw))     # provable no-op steps out (plan_tidy.py)
        probs = self._check(r.steps, r.world, r.places, r.goals)
        yield r.ev("gate", round=0, problems=[p_[1] for p_ in probs], plan=[f"{x['action']} {x['object']}" for x in r.steps],
                   **({"tidied": tidied} if tidied else {}))
        edits = []
        if self._blocking(r, r.steps) and not r.compiled and r.plan_error is None:
            edits += self._gate_repair(r)                         # symbolic repair first (plan_repair.py)
            probs = self._check(r.steps, r.world, r.places, r.goals)
            yield r.ev("gate", round="symbolic", edits=list(edits), problems=[p_[1] for p_ in probs],
                       plan=[f"{x['action']} {x['object']}" for x in r.steps])
