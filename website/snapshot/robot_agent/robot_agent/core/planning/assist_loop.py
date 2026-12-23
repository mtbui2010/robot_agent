




































































































































































































































































































































































    def _run_blocking(self, task: str, lang: str, plan_only: bool, goals) -> Iterator[dict]:
        r = self._ctx = self._open_run(task, lang, plan_only, "sage+assist")
        self.um_fallbacks, self._um_pending, self.um_last = [], [], None     # lab round 7: this run's understand-model log
        r.given_goals = [dict(g) for g in goals if isinstance(g, dict)] if self.cfg.get("accept_goals") and goals else None
        fixed = self._reconcile(r, "start")              # adapter.reconcile + the declared sensors
        from robot_agent.skill_configs import ENV
        r.places = Places(dict(ENV), openable=r.robot.openable)
        self.lab_log = []                             # what the opt-in lab options did this run (see _lab), on_start's included
        self.options.observe("on_start", r)           # the options' per-run state
        if self.cfg.get("dialog_agree2"):
            r.places.ext = dialog_ext.build(lang, r.places, getattr(self.robot.manifest, "planner", None))
        self._env_places = r.places
        r.verifier = self._verifier(r.node, r.places.env)
        r.memory = Memory(self.cfg["memory_path"], clock=self._now)
        r.llm_budget, self._llm_unreachable = LLMBudget(self.cfg["llm_budget"]), False
        self._person_at = {}                          # {person: place they said they are at} (this run)
        self._where_asked = None                      # the person "Where are you?" was asked about (this run)
        self._handed = self.options.query("belief_set", default=set())      # objects this run handed over (release actions)
        self._tr_budget = LLMBudget(self.cfg["translate_budget"])   # translation calls: their own cap (F5.3)
        self._say_not_in_lang, self._run_lang, self._said_as = 0, lang, {}
        self.language.reset()
        r.speak = lambda text: self.language.speak(text, lang)        # every `say` of the run's events (RunContext.ev)
        self._mute(r)
        try:
            yield r.ev("task_start", say=r.announcer.announce("task_start"), task=task, run_id=r.run_id,
                       world=r.world.to_dict())
            if fixed is not None:
                yield fixed
            if (yield from self._understand_phase(r)):            # 1. understand + clarify
                return
            if (yield from self._plan_phase(r)):                  # 2. the planner plans, the checker certifies
                return
            if (yield from self._execute_phase(r)):               # 3. guard each step, recover, replan
                return
            yield self._final_check(r)                            # 4. done only when the goals are seen to hold
        except Exception as e:
            from ..run_control import is_cancel
            # a stop during an LLM / planner call (run_control.call_cancellable) ends the run at once
            yield self._finish(r, "aborted", msg="Cancelled by user") if is_cancel(e) else self._crashed(r, e)
        finally:
            self._last_budget_used = getattr(getattr(r, "llm_budget", None), "used", None)
            self._close_run(r)


















































    def _obs(self, r) -> str:
        txt = ("Places the robot can go to (use exactly these):\n" + "\n".join(f"- {k}" for k in r.places.keys)
               + "\nGoals: " + r.goal_txt + "\nRobot state: " + r.world.as_text())
        if r.world.arrived is None and r.world.provenance_of("arrived").get("source") == sensed.UNKNOWN:
            txt += "\nRobot position: unknown (no fresh base pose): go to a place before acting there"
        if r.searched:
            txt += "\nAlready looked (object not there): " + ", ".join(r.searched)
        return txt + self._search_obs(r) + self.options.query("obs_note", r, default="")

    def _ground_all(self, r, seq) -> list:
        return [self._ground_step(x, r.places, r.goals, r.task) for x in seq]





















    def _reconcile(self, r, when):
        """The adapter's reconcile, then the sensors with provenance (cfg reconcile; reconcile.py): the
        ``reconcile`` event when the belief changed."""
        if not self.cfg["reconcile"]:
            return super()._reconcile(r, when)
        from robot_agent.skill_configs import ENV
        r.reconciled = {}
        changed = r.robot.reconcile(r.world, r.node, sense=self._sense(r), places=dict(ENV),
                                    arrive_tol=self.cfg["arrive_tol"], report=r.reconciled)
        if not changed:
            return None
        self._save_world()
        return r.ev("reconcile", when=when, changed=changed, sensors=r.reconciled,
                    provenance=r.world.provenance_view(), world=r.world.to_dict())

    @staticmethod
    def _save_world():
        try:
            current().save_world()
        except Exception:
            pass

    def _post_check(self, r, st, skill, res, params, rec) -> list:
        """After a reported success, the effects + the skill's VerifySpecs (manifest: Pick looked at again
        once the arm is folded, MoveTo measured against the ENV loc) and a stale pose; then the robot pack's
        step verifiers (phases/verify_goals.py: the standard pack looks at a release twice and fails a Find
        seen out of reach)."""
        vres = r.verifier.verify(st, res, r.world, r.node, params=params)
        vres += arrival_check(r.robot, r.node, st, vres, self.cfg["sensor_health"])   # a stale pose: not arrived
        return self._step_checks(r, st, skill, res, rec, vres)

    def _step_failed(self, r, st, skill, rec, res, reason):
        """A failed step: stop (policy / same failure again), recover in place, or replan."""
        a, o = st["action"], st["object"]
        rec.status = "failed"; r.run.steps.append(rec)
        yield r.ev("step_done", index=r.i, status="failed", result=rec.result, reason=reason,
                   say=self._announce(r, "step_fail", st, a, o, reason=reason),
                   world=r.world.to_dict())
        if st.get("verify_goal"):
            r.world.found = None; r.i += 1              # not there: the goal does not hold yet (replan at the end)
            return _NEXT
        if self.cfg.get("reset_container") and a == "PutIn":
            out = yield from self._reset_container(r, st, res, reason)
            if out is not None:
                return out
        # ── stop at once: the recovery policy does not retry it (a skill bug, an e-stop), or the same
        # failure twice ──
        code = self.options.query("failure_code", r, a, base := r.robot.failure_code(res, reason), default=base)     # e.g. fetch_guard: a silent Find miss is ABSENT
        rule = r.robot.policy.rule_for(code)
        device = res.device or skill
        self._note_failure(r, st, code, device, reason)
        out = yield from self.options.decide_flow("on_step_failed", r, st, code, reason, a, o)   # e.g. reach_delivery: the person left
        if out is not None:
            return out
        if not rule.retry_allowed:
            what = "internal error in" if code is FailureCode.SOFTWARE else f"{code.value} in"
            yield self._finish(r, "failed", msg=f"{what} the {skill} skill (not retried): {reason}", code=code,
                               device=device, evidence=r.failures[-1]["evidence"]); return _STOP
        out = yield from self._apply_policy(r, st, skill, code, rule, reason, device)
        if out is not None:
            return out
        sig = (a, o, r.world.arrived, re.sub(r"[-\d.]+", "#", str(reason))[:160])
        r.seen_fail[sig] = r.seen_fail.get(sig, 0) + 1
        # Find has its own budget (search_max misses -> ask where -> stop); this stop kept it from the question (sim 2026-10-23)
        if r.seen_fail[sig] > 2 and a != "Find" and not self._search_open(r, a):
            yield self._finish(r, "failed", msg=f"{a} {o} failed again the same way: {reason}"); return _STOP
        # ── skill-level retry in place / ask the person (not planning) ──
        # only a sensor check disagrees with the skill's own success (the layers before it passed)
        r.failed_layers = {v.layer for v in rec.verifies if not v.ok}
        r.sensor_only = bool(rec.verifies) and all(v.ok for v in rec.verifies if v.layer != "sensor") \
            and any(v.layer == "sensor" and not v.ok for v in rec.verifies)
        no = refuted(rec.verifies)                     # the VLM / its Find said it did not happen: replan
        # the pack's recovery policy of the step (phases/recover.py) runs one of the engine's ladders, which it gets by name; no ladder: _no_ladder
        ladders = {"find": self._recover_find, "pick": self._recover_pick, "move": self._recover_move,
                   "search_open": self._recover_open, "release": self._recover_place}
        out, extra = yield from (self._run_policy(r, st, reason, rule, ladders) if no is None else self._no_ladder(r, st, reason, self._refuted(r, st, no)))
        if out is not None:
            return out
        # ── a new plan: the planner's suffix repair ──
        return (yield from self._replan_or_fail(r, st, f"{reason}{extra}", f"{a} {o} failed: {reason} (replan budget used)"))
