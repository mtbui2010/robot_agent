


























    def _sage_replan(self, r, failed, reason) -> Optional[dict]:
        """The planner's suffix repair from step r.i. Returns the event to yield, or None when out of budget or
        the new suffix fails the gate (``r.uncertified``: why)."""
        if self.options.query("no_replan", r, failed):    # e.g. bt_goal: a tree's own step; no planner call, the step stays failed
            r.i += 1; return r.ev("status", msg=f"{failed.get('action')} {failed.get('object')} failed, not replanned: {reason}")
        r.uncertified = []
        if r.replans >= self.cfg["max_replans"] or getattr(r, "compiled", False):
            # a compiled plan has no planner to repair it: the failure ends the run
            return None
        r.replans += 1
        world = r.world
        ers = f"E: {failed.get('action')} {failed.get('object')} failed. R: {reason}. S: robot at {world.arrived}, holding {world.holding or 'nothing'}; goals: {r.goal_txt}"
        r.replan_error = None
        suffix, ers, bad = self._replan_suffix(r, failed, ers)
        if bad and r.replans < self.cfg["max_replans"]:
            r.replans += 1                            # one refinement with the gate's findings
            suffix, ers, bad = self._replan_suffix(r, failed, ers + "; the new plan was rejected: " + "; ".join(bad))
        if r.replan_error is not None:
            # the planner is down: the old rest of the plan is not run either (the caller ends the run with it)
            r.run.replans.append({"at_index": r.i, "failed": failed, "reason": ers, "suffix_len": 0, "problems": []})
            r.steps = r.steps[:r.i]
            return None
        if bad:
            # an uncertified suffix never runs: the future of the plan is dropped
            r.uncertified = bad
            r.run.replans.append({"at_index": r.i, "failed": failed, "reason": ers, "suffix_len": len(suffix),
                                  "problems": bad, "certified": False})
            r.steps = r.steps[:r.i]
            return None
        probs = [p_[1] for p_ in self._check(r.completed + suffix, r.world_at_start, r.places, r.goals) if p_[2]]
        r.run.replans.append({"at_index": r.i, "failed": failed, "reason": ers, "suffix_len": len(suffix),
                              "problems": probs})
        r.steps = r.steps[:r.i] + suffix
        return r.ev("replan", at_index=r.i, reason=ers, problems=probs, search=getattr(r, "steered", None) or None,
                    plan=[f"{x['action']} {x['object']}" for x in suffix],
                    say=r.announcer.announce("replan"), world=world.to_dict())
