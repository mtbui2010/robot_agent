




























    def _step_succeeded(self, r, st, rec):
        a, o = st["action"], st["object"]
        rec.status = "success"; r.run.steps.append(rec)
        self._search_effect(r, st)                       # before the effect: where the robot did it
        held_ = r.world.holding
        self._effect(st, r.world, r.memory, r.placed)
        self.options.observe("on_step_done", r, st, held_)
        if a == "Find":
            yield from self._which_one(r, st, rec)      # two objects fit the words: which one?
        if a == "MoveTo":
            sensed.confirm_arrival(r.world, rec.verifies)    # measured at its target: sensor provenance
        if st.get("verify_goal"):
            r.placed[o] = st["verify_goal"]             # seen at its destination: the goal holds
        r.completed.append(st)
        yield r.ev("step_done", index=r.i, status="success", result=rec.result,
                   say=self._announce(r, "step_success", st, a, o), world=r.world.to_dict())
        r.i += 1
        for f in r.failures:
            if f["sig"] == (a, o):
                f["recovered"] = True                    # the step that failed before has now succeeded
        if (r.i < len(r.steps) and self._goals_hold(r.goals, r.world, r.placed, r.completed, r.world_at_start.arrived)
                and not plan_tidy.closes_only(r.completed, r.steps[r.i:], r.world_at_start)):
            # the user's goals are met: end the task here rather than run what is left of the plan (the
            # goals are then looked at, _plan_ended)
            yield r.ev("status", msg=f"goals reached; {len(r.steps) - r.i} remaining plan steps not run")
            del r.steps[r.i:]
        return _NEXT


























    def _apply_policy(self, r, st, skill, code, rule, reason, device):
        """The recovery policy's own actions (contract.recovery, by FailureCode) before the per-action
        recovery: STOP once the rule's retries are used up, WAIT_HEALTH (wait for the robot's health, then
        the same step again in place), HEALTH_CHECK (an unhealthy robot stops the run). None: go on."""
        key = (code, st.get("action"), st.get("object"))
        r.code_tries[key] = n = r.code_tries.get(key, 0) + 1
        todo = self.options.query("recovery_rule", r, code, rule, default=rule).next_after(n)   # option hw_wait: tries per kind
        ev_ = r.failures[-1]["evidence"]
        if todo is Recovery.STOP:
            if r.health is not None:
                ev_["health"] = r.health                  # what the robot said the last time it was asked
            yield self._finish(r, "failed", code=code, device=device, evidence=ev_,
                               msg=f"{st['action']} {st['object']} failed {n} times ({code.value}): {reason}")
            return _STOP
        if todo not in (Recovery.WAIT_HEALTH, Recovery.HEALTH_CHECK):
            return None
        wait_s = self.cfg["health_wait_s"] if todo is Recovery.WAIT_HEALTH else 0.0
        r.health = health = yield from self._wait_health(r, wait_s)
        ev_["health"] = health
        if health.get("ok") is False and not (todo is Recovery.WAIT_HEALTH and self.options.query("more_tries", r, code, n, default=False)):
            # (option hw_wait: no stop while declared tries are left) the person hears why in words (no failure code, no skill name: a Dock runs the move skill)
            yield self._finish(r, "failed", code=code, device=device, evidence=ev_,
                               msg=f"the robot is not healthy after {st.get('action')} {st.get('object')} failed "
                                   f"({skill}: {code.value}): {health.get('error') or health}",
                               say="I have to stop: something is wrong with my hardware.")
            return _STOP
        if todo is Recovery.HEALTH_CHECK:
            return None
        if st.get("action") == "Find":
            r.world.found = None
        elif full := self._full_hand_stop(r, st, reason):  # never grasp again over a held or unread hand
            yield full
            return _STOP
        yield r.ev("recover", at_index=r.i, kind="wait_health", code=code.value,
                   msg=f"{skill} could not run ({code.value}); waited for the robot, trying again")
        return _NEXT                                      # the same step again, in place (r.i unchanged)
