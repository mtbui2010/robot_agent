



































































































































    def _final_check(self, r) -> dict:
        own = self.options.decide("on_final", r)          # e.g. unapplied_change: the goals checked are not what the person now wants
        if own is not None:
            return own
        if self._goals_hold(r.goals, r.world, r.placed, r.completed, r.world_at_start.arrived):
            if not getattr(r, "compiled", False):            # the planner's memory learns its own plans only
                # ... and only when the goals were seen to hold (planning/episode_memory.py)
                episode_memory.record_if_verified(r.planner, r.restated, r.completed, r.goals,
                                                  getattr(r, "goal_checks", []),
                                                  mode=self.cfg.get("memory_record"), run_id=r.run_id)
            own = self.options.decide("on_goals_met", r)         # e.g. hazard: "I did the rest, but I won't ..."
            if own is not None:
                return own
            return self._finish(r, "success")
        return self._finish(r, "failed", msg="plan finished but the goals do not hold: "
                            + json.dumps(r.goals, ensure_ascii=False))
