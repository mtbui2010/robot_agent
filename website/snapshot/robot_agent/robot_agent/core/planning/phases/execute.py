









































































































































































































































    def _run_step(self, r, st):
        """Guard, bind, run and check one step: _NEXT, _DONE (goals reached) or _STOP."""
        a, o, started = st["action"], st["object"], time.time()
        if why := self.options.query("forbids_step", r, st):      # the person said not to: never run (user_commands)
            yield self._finish(r, "refused", refusal="prohibition", msg=f"{a} {o}: {why}", say=f"I will not do that: {why}.")
            return _STOP
        new = yield from self.options.decide_flow("on_step", r, st)      # e.g. reach_delivery: a stale put-down becomes a hand-over
        if new is not None:
            st = new
            a, o = st["action"], st["object"]
        out = yield from self._guard(r, st)
        if out is not None:
            return out
        try:
            mapped = self._bind(st, r.world)
        except Unbindable as e:
            return (yield from self._replan_or_fail(r, st, f"no skill for this step: {e}", f"{a} {o}: {e}"))
        if mapped is None:                                   # no-op action
            r.run.steps.append(StepRecord(index=r.i, action=a, object=o, skill=None, status="success",
                                          started_at=started, ended_at=time.time(),
                                          verifies=[VerifyResult("isdone", True, "no-op")]))
            r.completed.append(st); r.i += 1
            yield r.ev("step_done", index=r.i - 1, status="success", skill=None, world=r.world.to_dict())
            return _NEXT
        skill, params = mapped
        rec = StepRecord(index=r.i, action=a, object=o, skill=skill, params=params,
                         status="running", started_at=started)
        yield r.ev("step_start", index=r.i, action=a, object=o, skill=skill,
                   say=self._announce(r, "step_start", st, a, o))
        # a stale camera before a Find: perception_unavailable without running it (sensor_health)
        res = find_precheck(r.robot, r.node, st, self.cfg["sensor_health"])
        if res is None:
            res = run_skill(self.sr, skill, params, r.node, log_fn=self._log_fn(r.i))
        rec.result = res.to_legacy()
        stop = self._cancelled(r)
        if stop:
            rec.status = "aborted"; r.run.steps.append(rec)
            if res.ok:
                self._effect(st, r.world, r.memory, r.placed)   # it finished: the belief keeps what it did
            yield stop; return _STOP
        vres = self._post_check(r, st, skill, res, params, rec)
        rec.verifies = vres
        ok, reason = verdict(vres)
        rec.ended_at = time.time()
        yield r.ev("step_verify", index=r.i, verifies=_vr_list(vres))
        if ok:
            return (yield from self._step_succeeded(r, st, rec))
        return (yield from self._step_failed(r, st, skill, rec, res, reason))
