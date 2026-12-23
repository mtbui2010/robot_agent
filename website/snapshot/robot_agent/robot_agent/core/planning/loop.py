


























































































































































































































        self.logger = RunLogger(self.run, loop.cfg["log_dir"] / f"{self.run_id}.jsonl")


























    def ev(self, event: str, say: Optional[str] = None, **fields) -> dict:
        """An event to stream, logged to the run's JSONL."""
        d = {"event": event, **fields}
        if say is not None:
            d["say"] = self.speak(say) if self.speak is not None and isinstance(say, str) else say
        try:
            self.logger.event(event, t=time.time(), **{k: v for k, v in d.items() if k != "event"})
        except Exception:
            pass
        return pack_questions.tag(d, self.robot)   # the streamed event only: a pack may give a kind-less clarify a kind (S31)








































































            "planner": loop_backend(o.get("planner") or env("ROBOT_AGENT_PLANNER", _SAGE)),




















            "log_dir": Path(o.get("log_dir") or data_dir("task_runs", common, host_id())),









    def _make_planner(self):
        name = self.cfg["planner"]
        if loop_backend(name) == _SAGE:
            opts = getattr(self, "options", None)         # options may add constructor keys (hook on_planner_kwargs)
            return get_planner(
                _SAGE,
                host=self.cfg.get("host"),
                model=self.cfg.get("model"),
                live_path=self.cfg.get("live_path"),
                safe_refine=True,
                # the robot's body (manifest): SAGE's gate plans e.g. the MoveTo before an Open
                capabilities=self.robot.capabilities(),
                # the robot's curated seed pool (manifest planner.seed_memory), None = none
                seed_memory=self.robot.seed_memory(),
                # its plan actions + description in SAGE's prompts (ROBOT_AGENT_SAGE_ROBOT_PROMPT=0: off)
                **robot_prompt.sage_prompt_kwargs(self.robot),
                **(opts.transform("on_planner_kwargs", {}) if opts is not None else {}),
            )
        if name == "llm_direct":
            return get_planner(
                "llm_direct", llm_cfg=self._planner_llm_cfg(), robot_pkg=self.robot_pkg
            )
        # a plug-in ("package.module:Class" / entry point): the config keys its constructor accepts
        return get_planner(name, **self._planner_cfg())


















































































































































































































    def run_blocking(self, task: str, lang: str = "en",
                     plan_only: bool = False) -> Iterator[dict]:
        r = self._open_run(task, lang, plan_only, record_name(self.cfg["planner"]))
        r.mapper = ActionMapper(r.robot)
        r.verifier = self._verifier(r.node)
        fixed = self._reconcile(r, "start")
        self._mute(r)
        try:
            yield r.ev("task_start", say=r.announcer.announce("task_start"),
                       task=task, run_id=r.run_id, world=r.world.to_dict())
            if fixed is not None:
                yield fixed
            if (yield from self._cl_plan(r)):
                return
            if (yield from self._cl_execute(r)):
                return
            yield from self._cl_finish(r)
        except Exception as e:
            yield self._crashed(r, e)
        finally:
            self._close_run(r)

    def _cl_plan(self, r: "RunContext"):
        """Ground (observe + belief), plan, screen. True when the run ended (plan only)."""
        obs, visible = r.robot.observe(r.node)
        # Feed the persisted world summary to the planner so the LLM knows
        # current holding/location.
        try:
            obs = (obs + "\n" if obs else "") + "Robot state: " + r.world.as_text()
        except Exception:
            pass
        r.obs, r.visible = obs, list(visible)
        r.run.obs, r.run.visible = obs, list(visible)

        yield r.ev("status", msg="Generating task plan...")
        r.planner = self._make_planner()
        self._hook_progress(r.planner)
        try:
            steps, meta = r.planner.generate_plan(r.task, obs, visible)
        except Exception as e:
            from ..run_control import is_cancel
            if is_cancel(e):
                raise
            yield self._planner_failed(r, e)
            return True
        r.steps = list(steps)
        r.run.plan_meta = meta or {}
        warnings = r.mapper.screen(r.steps)
        r.run.warnings = warnings
        r.run.status = "running"
        plan_text = self._plan_text(r.steps, r.run.plan_meta, r.mapper, r.world)
        yield r.ev("plan", steps=r.steps, plan_meta=r.run.plan_meta, warnings=warnings,
                   plan_text=plan_text, world=r.world.to_dict())
        for w in warnings:
            yield r.ev("warning", msg=w)

        # Plan-only mode: stop after generating the plan (no execution).
        if r.plan_only:
            r.run.status = "planned"
            r.run.ended_at = time.time()
            yield r.ev("done", status="planned", run_id=r.run_id,
                       say=r.announcer.announce("plan_ready"), world=r.world.to_dict())
            return True
        return (yield from self._cl_certify(r))

    def _unbindable(self, r: "RunContext", steps: list) -> list:
        """[(index, why)] of the steps this robot cannot run (no skill / cannot be bound), the
        plan simulated as written so a Pick binds to the Find before it."""
        out, w = [], r.world.copy()
        for i, st in enumerate(steps):
            try:
                r.mapper.to_skill(st, w)
            except Unmappable as e:
                out.append((i, f"step {i + 1} '{st.get('action', '')} {st.get('object', '')}': {e}"))
            except Exception:
                pass                            # an adapter error is the step's own, at run time
            try:
                r.mapper.apply_effect(st, w)
            except Exception:
                pass
        return out

    def _cl_certify(self, r: "RunContext"):
        """No motion for a plan with steps the robot cannot run: the planner is asked once for a
        plan without them, else the run fails before the first step. True when the run ended."""
        bad = self._unbindable(r, r.steps)
        if not bad:
            return False
        reason = ("the plan has steps this robot cannot do: " + "; ".join(t for _i, t in bad)
                  + ". It can: " + ", ".join(sorted(r.robot.plan_actions)))
        yield r.ev("gate", round=0, problems=[t for _i, t in bad])
        if r.replans < self.cfg["max_replans"]:
            r.replans += 1
            try:
                new, _m = r.planner.replan(r.task, [], r.steps[bad[0][0]], reason, r.obs, r.visible)
                new = list(new or [])
            except Exception as e:
                new = []
                reason += f"; replan failed: {e}"
            r.run.replans.append({"at_index": 0, "failed": r.steps[bad[0][0]], "reason": reason,
                                  "suffix_len": len(new)})
            if new and not self._unbindable(r, new):
                r.steps = new
                yield r.ev("replan", at_index=0, reason=reason, plan=[f"{x.get('action')} {x.get('object')}" for x in new],
                           say=r.announcer.announce("replan"), world=r.world.to_dict())
                return False
        r.run.status, r.run.ended_at = "failed", time.time()
        msg = "I can't do this task: " + "; ".join(t for _i, t in bad)
        say = r.robot.text("cannot_do", r.lang) if r.robot.has_text("cannot_do") else r.announcer.announce("done_fail")
        yield r.ev("done", status="failed", run_id=r.run_id, msg=msg, say=say, world=r.world.to_dict())
        return True




















































    def _cl_step(self, r: "RunContext", step: dict):
        """Map, execute and check one step. Returns _NEXT, _FAIL or _STOP."""
        from ..run_control import cancel_requested
        action, obj, started = step.get("action", ""), step.get("object", ""), time.time()
        try:
            mapped = r.mapper.to_skill(step, r.world)
        except Unmappable as e:
            return (yield from self._cl_unmappable(r, step, started, str(e)))
        if mapped is None:                                   # no-op
            r.run.steps.append(StepRecord(index=r.i, action=action, object=obj, skill=None,
                                          status="success", started_at=started, ended_at=time.time(),
                                          verifies=[VerifyResult("isdone", True, "no-op")]))
            r.completed.append(step)
            yield r.ev("step_done", index=r.i, status="success", skill=None, world=r.world.to_dict())
            r.i += 1
            return _NEXT

        skill_name, mapped_params = mapped
        params = dict(mapped_params or {})        # bind() = the robot's names + build_params
        rec = StepRecord(index=r.i, action=action, object=obj, skill=skill_name,
                         params=params, status="running", started_at=started)
        yield r.ev("step_start", index=r.i, action=action, object=obj, skill=skill_name,
                   say=self._announce(r, "step_start", step, action, obj))
        res = run_skill(self.sr, skill_name, params, r.node, log_fn=self._log_fn(r.i))
        rec.result = res.to_legacy()
        # A cancelled skill fails like any other, but replanning around
        # it would start the robot moving again — stop instead.
        if cancel_requested():
            yield self._aborted(r, rec)
            return _STOP

        # ── Check (layered) ──
        vres = r.verifier.verify(step, res, r.world, r.node, params=params)
        rec.verifies = vres
        ok, reason = verdict(vres)





















    def _cl_succeeded(self, r: "RunContext", step: dict, rec: StepRecord):
        action, obj = step.get("action", ""), step.get("object", "")
        rec.status = "success"
        r.mapper.apply_effect(step, r.world)
        # stamp/clear the grasp clock (no gripper sensor → belief + timestamp)
        if action == "Pick":
            r.world.holding_since = time.time()
        elif action in ("Place", "PutIn"):
            r.world.holding_since = None
        try:
            current().save_world()   # persist belief after each effect
        except Exception:
            pass
        r.completed.append(step)
        r.run.steps.append(rec)
        yield r.ev("step_done", index=r.i, status="success", result=rec.result,
                   say=self._announce(r, "step_success", step, action, obj),
                   world=r.world.to_dict())
        r.i += 1

    def _cl_failed(self, r: "RunContext", step: dict, rec: StepRecord, res, reason: str):
        """A failed step: stop when the recovery policy forbids a retry, else replan. _NEXT / _FAIL."""
        action, obj = step.get("action", ""), step.get("object", "")
        rec.status = "failed"
        r.run.steps.append(rec)
        yield r.ev("step_done", index=r.i, status="failed", result=rec.result, reason=reason,
                   say=self._announce(r, "step_fail", step, action, obj, reason=reason),
                   world=r.world.to_dict())
        code = r.robot.failure_code(res, reason)
        r.failed_with(code, res.device or rec.skill, reason, {"action": action, "object": obj})
        if r.robot.stops_now(code) or (res.data or {}).get("model_step"):     # model step: stop and ask
            # e-stop / cancelled / a skill bug: a replan cannot help (recovery policy)
            yield r.ev("recover", at_index=r.i, kind="stop", code=code.value,
                       msg=f"{rec.skill} failed ({code.value}), not retried: {reason}")
            r.fail_msg = f"{action} {obj}: {rec.skill} failed ({code.value}), not retried: {reason}"
            return _FAIL
        # fresh observation before replanning
        r.obs, r.visible = r.robot.observe(r.node)
        if not self._cl_replan(r, step, reason):
            return _FAIL
        yield r.ev("replan", at_index=r.i, reason=reason,
                   say=r.announcer.announce("replan"), world=r.world.to_dict())
        return _NEXT

    def _cl_finish(self, r: "RunContext"):
        # success only when every planned step ran: a plan cut short (an empty replan after a
        # failure) or no plan at all is a failure with its reason, never a success
        if r.run.status != "failed" and (not r.completed or r.i < len(r.steps)):
            r.run.status = "failed"
            r.fail_msg = r.fail_msg or ("the planner produced no plan" if not r.steps
                                        else "the plan stopped before its last step")
        if r.run.status != "failed":
            r.run.status = "success"
        r.run.ended_at = time.time()
        # Memory loop: this loop never looks at its goals, so a success is a belief; recorded only
        # under ROBOT_AGENT_MEMORY_RECORD=belief (planning/episode_memory.py)
        if r.run.status == "success" and episode_memory.record_mode(self.cfg.get("memory_record")) == "belief":
            episode_memory.record_if_verified(r.planner, r.task, r.completed, (), (), mode="belief", run_id=r.run_id)
        kind = "done_success" if r.run.status == "success" else "done_fail"
        extra = r.failure_fields() if r.run.status == "failed" else {}
        if r.run.status == "failed" and r.fail_msg:
            extra["msg"] = r.fail_msg                  # why the plan stopped (no plan, cut short, ...)
        yield r.ev("done", status=r.run.status, run_id=r.run_id, say=r.announcer.announce(kind),
                   world=r.world.to_dict(), **extra)

























    def _maybe_replan(self, planner, task, completed, failed_step, reason,
                      obs, visible, run, replans, announcer):
        """Run a bounded replan; splice the suffix after the completed prefix.

        Returns ``(ok, steps, i, replans)`` — ``ok=False`` means the replan
        budget is exhausted and the caller should abort.
        """
        if replans >= self.cfg["max_replans"]:
            return False, [], 0, replans
        replans += 1
        try:
            suffix, _meta = planner.replan(task, completed, failed_step, reason, obs, visible)
            suffix = list(suffix)
        except Exception as e:
            suffix = []
            reason = f"{reason}; replan failed: {e}"
        run.replans.append({
            "at_index": len(completed), "failed": failed_step,
            "reason": reason, "suffix_len": len(suffix),
        })
        steps = list(completed) + suffix
        return True, steps, len(completed), replans
