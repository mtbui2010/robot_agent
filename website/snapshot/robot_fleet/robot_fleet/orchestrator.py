








































































    def __init__(self, cfg, registry, scheduler, locks, sink: Sink, *, clock=time.monotonic, wall=time.time) -> None:
        self.cfg = cfg
        self.wall = wall                                           # epoch seconds for the times of issues (injected in tests)
        self.registry = registry
        self.scheduler = scheduler
        self.locks = locks
        self.sink = sink
        self.clock = clock
        self.plans: dict[str, Plan] = {}
        self.preview: dict[str, dict[str, Optional[str]]] = {}    # plan_id -> goal_id -> robot (understanding-time guess)
        self.answers: dict[str, list[str]] = {}
        self._infos: dict[str, RobotInfo] = {}
        self._rstate: dict[str, str] = {r.id: "idle" for r in cfg.robots}
        self._active: dict[str, tuple[str, str]] = {}              # robot -> (plan_id, goal_id)
        self._last_ok: dict[str, float] = {}
        self._cooldown: dict[str, float] = {}
        self._asking: dict[str, str] = {}                          # plan_id -> robot that asked a question
        self._lock_waits: dict[tuple, str] = {}                    # (plan_id, goal_id, place) -> warning said while a lost robot's lock blocks it
        self._run_waiting: dict[str, list[str]] = {}               # plan_id -> robots whose question DURING a goal waits for the person (oldest first)
        self._run_qtext: dict[tuple[str, str], str] = {}           # (plan_id, robot) -> text of that unanswered question
        self._goal_tasks: dict[tuple[str, str], asyncio.Task] = {}
        self._holding: dict[str, str] = {}                         # robot -> what its last goal's last world says it still holds
        self._live: dict[tuple[str, str], WorldNote] = {}          # (plan_id, goal_id) -> facts read from the running goal's events
        self._stopping = False                                     # stop_all is waiting for the robots' cancel answers
        self._drivers: dict[str, asyncio.Task] = {}
        self._understand_tasks: dict[str, asyncio.Task] = {}
        self._changed: dict[str, asyncio.Event] = {}
        self._wake = asyncio.Event()
        self._liveness_task: Optional[asyncio.Task] = None
        self._pubstate: dict[str, PlanState] = {}
        self._n = 0
        # plan ids repeat (p1, p2 ...) in every manager process; a robot keeps its ledger of keys, so the key sent to it carries this
        # per-process token (without it a second run with the same ids was answered 'duplicate' or 'conflict' by the robot)
        self._token = secrets.token_hex(3)
        self.narrator = Narrator(cfg, self._voice_plan, self._voice_cands)
        self.assign = AssignFeed(cfg)                              # measured history, estimates, scheduler facts (assign_feed.py)
        self.positions = PositionMemory()                          # which recorded places can be trusted (travel.py)
        self.presets = None                                        # the preset runner (preset_runner.py), set with its routes
        self.issues = IssueLog(getattr(cfg.policy, "history_path", None))   # open issues until a person closes them (issues.py)
        self._last_run: dict[str, tuple[str, str]] = {}            # robot -> (plan_id, goal_id) of the goal it was given last
        self._drained: set[str] = set()                            # robots that get no NEW goal (memory only: a restart commissions all)
        self._drain_waits: dict[tuple, str] = {}                   # (plan_id, goal_id) -> warning said while only drained robots can run it
        self.record: Optional[Callable[[str, dict], None]] = None  # the event log's input recorder (eventlog.py); None: nothing recorded
        self.gate: Optional[Callable[[str], Any]] = None           # awaited before each scheduling pass; only the replay sets it





















































































































































































































































    async def submit(self, text: str, lang: str = "en") -> str:
        self._refuse_while_preset_runs()
        self._n += 1
        plan_id = f"p{self._n}"
        self._input("submit", plan_id=plan_id, lang=lang)          # the request's text is not recorded
        plan = Plan(plan_id=plan_id, text=text, lang=lang, state=PlanState.UNDERSTANDING)
        self.plans[plan_id] = plan
        self._changed[plan_id] = asyncio.Event()
        self._pubstate[plan_id] = plan.state
        self._pub("plan_state", plan_id=plan_id, state=plan.state.value)
        self._understand_tasks[plan_id] = asyncio.create_task(self._understand(plan))
        return plan_id





































    async def _ask_robot(self, plan: Plan, rid: str) -> tuple[Optional[list[dict]], str]:
        """One understanding attempt on robot `rid`: (goals or None, error text)."""
        goals: Optional[list[dict]] = None
        error, asked = "", False
        self._asking[plan.plan_id] = rid
        async for ev in self.registry.spokes[rid].understand(plan.text, plan.lang):
            kind = ev.get("event")
            self._robot_says(plan.plan_id, rid, ev)
            if kind == "understand":
                goals = ev.get("goals") or []
            elif kind in ("clarify", "ask", "question") and goals and _is_readback(ev):
                break       # goals in hand: this is the robot's read-back ("Is that right?"), not a question; closing the socket ends its run
                # (a clarify of another kind, e.g. `where_source` "I don't see the mug here. Where is it?", is a real question even after the goals;
                # so is the robot's own understanding check: no kind and a round of 1 or more, "You mentioned the green cup. What should I do there?".
                # Treating it as the read-back closed the socket before the robot could ask where the object is: 2026-11-23, sim run 4)
            elif kind in ("clarify", "ask", "question"):
                asked = True
                q = str(ev.get("question") or ev.get("text") or "")
                plan.questions.append(q)
                self._pub("question", plan_id=plan.plan_id, robot=rid, text=q)
            elif kind == "refused":
                error = f"refused: {ev.get('reason') or 'busy'}"      # busy or stopped: it understood nothing, the next robot may
                break
            elif kind == "done":
                if ev.get("status") not in ("understood", "success"):
                    error = error or f"{ev.get('code') or ev.get('status')}: {ev.get('msg', '')}".strip(": ")
                break
            elif kind == "error":
                error = str(ev.get("msg") or ev.get("message") or "error")
        self._input("understood", plan_id=plan.plan_id, robot=rid, goals=goals, error=error, asked=asked)
        return goals, error

    async def _understand(self, plan: Plan) -> None:
        try:
            await self.refresh_robots()
            ranked = self._understanders(plan.plan_id)
            if not ranked:
                return self._refuse(plan, self._why_no_understander(plan.plan_id))
            goals: Optional[list[dict]] = None
            error, rid = "", ranked[0]
            for rid in ranked:                       # understanding moves nothing: a failure on one robot may be retried on the next
                if rid not in self._understanders(plan.plan_id):
                    error = f"{rid} is busy"         # it got busy or took another request since the list was made
                    continue
                goals, error = await self._ask_robot(plan, rid)
                if goals and not error:
                    break
                if rid != ranked[-1]:                # the last robot's failure is the refusal below: said once
                    plan.warnings.append(f"understanding failed on {rid}: {error or 'no goals'}")
            if error:
                return self._refuse(plan, f"understanding failed on {rid}: {error}")
            if not goals:
                return self._refuse(plan, f"{rid} understood no goals in the request")
            plan.warnings = [w for w in plan.warnings if not w.startswith("understanding failed on")] + \
                ([f"understood on {rid} after {ranked.index(rid)} failed attempt(s)"] if ranked.index(rid) else [])
            parsed = [Goal.model_validate(g) for g in goals]
            built = build_plan(plan.plan_id, plan.text, parsed, self.cfg, None, plan.lang)   # order words: graph's job
            built.questions, built.warnings = plan.questions, plan.warnings
            self.plans[plan.plan_id] = plan = built
            prev: dict[str, Optional[str]] = {}
            for gid, node in plan.nodes.items():
                feas = self.scheduler.feasible_robots(node.goal, self._infos)
                prev[gid] = feas[0] if feas else None
                if not feas:
                    plan.warnings.append(f"{gid}: no robot can do this goal")
            self.preview[plan.plan_id] = prev
            for gid in plan.nodes:
                self._goal_event(plan, gid)
            if any(v is None for v in prev.values()):
                return self._refuse(plan, "no feasible robot for at least one goal")
            self._set_plan_state(plan, PlanState.AWAITING_APPROVAL)
            if self.cfg.policy.approval == "auto" and all(not r.real for r in self.cfg.robots):
                await self.approve(plan.plan_id, "auto")
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - any failure of understanding refuses the plan
            self._refuse(self.plans[plan.plan_id], f"understanding failed: {type(e).__name__}: {e}")
        finally:
            self._asking.pop(plan.plan_id, None)
































































    async def _drive(self, plan: Plan) -> None:
        sch = self.scheduler
        try:
            while plan.state == PlanState.RUNNING:
                if not self._infos:
                    await self.refresh_robots()
                if self.gate is not None:
                    await self.gate(plan.plan_id)                  # a replay lets this pass run only when the log says it ran
                self._input("pass", plan_id=plan.plan_id, _lazy=True)   # written only if the pass publishes an event
                before = {g: n.state for g, n in plan.nodes.items()}
                sch.refresh(plan)
                now = self.clock()
                kinds = {r: self.plans[p].nodes[g].goal.type for r, (p, g) in self._active.items()}
                for rel in sch.next_releases(plan, self._infos, self._idle(), _PlanLocks(self.locks, plan.plan_id),
                                             self._holding, self.assign.facts(now, kinds), frozenset(self._drained)):
                    self._start_goal(plan, rel)
                self._note_lock_waits(plan)
                self._note_drain_waits(plan)
                self._sync_goal_events(plan, before)
                if self._settle(plan):
                    break
                self._wake.clear()
                try:
                    await asyncio.wait_for(self._wake.wait(), POLL_S)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            raise

































    def _start_goal(self, plan: Plan, rel: Release) -> None:
        if rel.warning and rel.warning not in plan.warnings:
            plan.warnings.append(rel.warning)
        self._active[rel.robot] = (plan.plan_id, rel.goal_id)
        self._last_run[rel.robot] = (plan.plan_id, rel.goal_id)
        self._last_ok[rel.robot] = self.clock()
        self.assign.started(rel.robot, self.clock())
        self._set_robot(rel.robot, "busy")
        self._goal_event(plan, rel.goal_id)
        self._goal_tasks[(plan.plan_id, rel.goal_id)] = asyncio.create_task(self._run_goal(plan, rel))





    async def _run_goal(self, plan: Plan, rel: Release) -> None:
        node = plan.nodes[rel.goal_id]
        ref = {"plan_id": f"{self._token}-{plan.plan_id}", "goal_id": rel.goal_id, "attempt": rel.attempt, "hash": self.goal_hash(node.goal)}
        t0 = self.clock()
        outcome: Optional[Outcome] = None
        how: dict = {"how": "ended"}                               # for the event log: how the robot's answer came
        key = {"plan_id": plan.plan_id, "goal_id": rel.goal_id, "attempt": rel.attempt, "robot": rel.robot}
        note = self._live[(plan.plan_id, rel.goal_id)] = WorldNote()
        self.positions.drove(rel.robot)                            # a goal may drive it anywhere
        try:
            async for ev in self.registry.spokes[rel.robot].run_goal(node.goal, ref):
                kind = ev.get("event")
                if kind == "step_start" and not note.moved:
                    self._input("robot_step", **key)
                note.feed(ev)
                self._robot_says(plan.plan_id, rel.robot, ev)
                if getattr(self.cfg.policy, "relay_run_questions", False) and is_question(ev):
                    self._run_question(plan, rel, ev)
                if kind == "refused":
                    reason = str(ev.get("reason", ""))
                    code = STOP_REFUSALS.get(reason, "busy" if reason == "busy" else "refused")
                    msg = f"the robot is {reason}: send the request again" if reason in STOP_REFUSALS else reason
                    outcome = Outcome(started=False, status="failed", code=code, msg=msg)
                    how = {"how": "refused", "reason": reason}
                    break
                if node.state == GoalState.RELEASED:
                    self._input("robot_started", **key)
                    before = node.state
                    self.scheduler.mark_started(plan, rel.goal_id)
                    if node.state != before:
                        self._goal_event(plan, rel.goal_id)
                if kind == "done":
                    st = ev.get("status") or "failed"
                    if st == "success":
                        outcome = Outcome(status="success", run_id=str(ev.get("run_id", "")))
                    else:
                        outcome = Outcome(status=st, code=ev.get("code") or st, msg=str(ev.get("msg", "")),
                                          run_id=str(ev.get("run_id", "")))
                    how = {"how": "done", "status": st, "code": ev.get("code"), "msg": str(ev.get("msg", ""))}
                    break
            if outcome is None:
                outcome = Outcome(status="failed", code="lost", msg="the robot's event stream ended without done")
        except asyncio.CancelledError:
            raise                      # stop-all or liveness already settled this goal
        except Exception as e:  # noqa: BLE001
            outcome = Outcome(status="failed", code="lost", msg=f"{type(e).__name__}: {e}")
            how = {"how": "error", "exc": type(e).__name__, "msg": str(e)}
        finally:
            self._live.pop((plan.plan_id, rel.goal_id), None)
            self._run_question_over(plan.plan_id, rel.robot)
        outcome.duration_s = self.clock() - t0
        if outcome.started:
            remember_holding(self._holding, rel.robot, note)
        self._input("goal_reply", **key, **how, seen_world=note.seen_world, holding=note.holding)
        self._finish(plan, rel, note.stamp(outcome))

    def _finish(self, plan: Plan, rel: Release, outcome: Outcome, keep_locks: bool = False) -> None:
        node = plan.nodes[rel.goal_id]
        if node.state not in (GoalState.RELEASED, GoalState.RUNNING):
            return                     # already settled (stop-all)
        if outcome.code == "lost":
            keep_locks = True         # the stream dropped: the robot may still stand there, only a person frees the places
        if self._stopping and ended_by_stop(outcome):
            node.outcome = outcome         # the operator's stop ended it: stop_all marks it canceled (stopped), not failed
            return
        if outcome.code == "blocked":              # the robot's own FailureCode.BLOCKED: a person should look (no protective-stop code exists)
            self._issue("blocked", f"robot {rel.robot} reported blocked on {plan.plan_id}:{rel.goal_id}"
                        + (f": {outcome.msg}" if outcome.msg else ""), robot=rel.robot, plan_id=plan.plan_id, goal_id=rel.goal_id)
        self.assign.finished(rel.robot, node.goal.type, outcome)
        before = {g: n.state for g, n in plan.nodes.items()}
        pl = _PlanLocks(self.locks, plan.plan_id)
        held = pl.held_by(rel.goal_id)
        if outcome.started and node.state == GoalState.RELEASED:
            self.scheduler.mark_started(plan, rel.goal_id)
        self.scheduler.on_outcome(plan, rel.goal_id, outcome, pl)
        if keep_locks and held:
            pl.try_acquire(rel.goal_id, held)      # a lost robot's locks wait for the operator
            self._pub("lock_held", plan_id=plan.plan_id, goal_id=rel.goal_id, robot=rel.robot, resources=sorted(held))
        if (self._active.get(rel.robot) or ("", ""))[1] == rel.goal_id:
            self._active.pop(rel.robot, None)
        if not outcome.started:
            self._cooldown[rel.robot] = self.clock() + BUSY_COOLDOWN_S
        if outcome.code == "lost":
            self._set_robot(rel.robot, "lost")       # a robot that dropped its stream does not turn idle by itself
        elif self._rstate.get(rel.robot) != "lost":
            self._set_robot(rel.robot, "idle")
        self._goal_tasks.pop((plan.plan_id, rel.goal_id), None)
        self._sync_goal_events(plan, before)
        self._goal_event(plan, rel.goal_id)
        self._settle(plan)
        self._wake.set()









    async def _liveness(self) -> None:
        lim = self.cfg.policy.liveness_s
        while True:
            await asyncio.sleep(lim / 2)
            for robot in list(self._rstate):
                state = self._rstate[robot]
                if robot not in self._active and state != "lost":
                    continue
                ok = await self._probe(robot)
                now = self.clock()
                if ok:
                    self._last_ok[robot] = now
                    if state == "lost" and robot not in self._active:
                        self._set_robot(robot, "idle")
                elif state != "lost" and now - self._last_ok.get(robot, now) >= lim:
                    self._lose(robot)

    def _lose(self, robot: str) -> None:
        act = self._active.get(robot)
        self._set_robot(robot, "lost")
        if not act:
            return
        plan = self.plans[act[0]]
        task = self._goal_tasks.pop(act, None)
        if task:
            task.cancel()
        node = plan.nodes[act[1]]
        self._finish(plan, Release(plan_id=act[0], goal_id=act[1], robot=robot, attempt=node.attempt),
                     Outcome(status="failed", code="lost", msg="robot unreachable"), keep_locks=True)












    async def stop_all(self) -> list[CancelResult]:
        async def one(rid: str) -> CancelResult:
            try:
                res = await asyncio.wait_for(self.registry.spokes[rid].cancel(), CANCEL_TIMEOUT_S)
            except Exception as e:  # noqa: BLE001
                return CancelResult(robot=rid, ok=False, errors={"cancel": f"{type(e).__name__}: {e}"},
                                    warning=f"{rid}: cancel failed ({type(e).__name__}); the robot may still be moving")
            self._input("cancel_answer", robot=rid)        # the moment this answer was taken, among the goals' own answers
            if still_planning(res, planning):
                res.warning = ""                    # nothing to cancel yet: it is said in the stop line, not as a failed cancel
            elif not res.warning and (not res.ok or (not res.cancelled and (rid in self._active or rid in preset_robots))):
                res.warning = (f"{rid}: cancel reported not ok" if not res.ok
                               else f"{rid}: nothing was cancelled while a goal was running there")
            return res

        self._input("stop")
        running_on = dict(self._active)
        running = {(p, g) for (p, g) in running_on.values() if self.plans[p].nodes[g].state == GoalState.RUNNING}
        planning = planning_robots(running_on, self._live, running)     # RUNNING but no step yet: still planning
        preset_robots = self.presets.moving_robots() if self.presets is not None else set()
        if self.presets is not None:
            self.presets.begin_stop()                    # nothing new starts; their ending runs are stops, not failures
        results: list[CancelResult] = []
        preset_ends: dict[str, list[str]] = {}           # robots whose "cancelled nothing" the preset took over
        self._stopping = True
        try:
            results = list(await asyncio.gather(*(one(r.id) for r in self.cfg.robots if r.id in self.registry.spokes)))
        finally:
            self._stopping = False
            if self.presets is not None:
                preset_ends = self.presets.end_stop(results)
        warns = [r.warning for r in results if r.warning]
        told = [r.robot for r in results if r.cancelled]         # every robot whose cancel stopped something is listed
        listed = list(running_on) + sorted((preset_robots | set(told)) - set(running_on))
        self._pub("stop", robots=listed, planning=sorted(r.robot for r in results if still_planning(r, planning)),
                  warnings=warns, results=[r.model_dump() for r in results], **preset_ends)
        for r in results:
            if r.warning:                              # a cancel that failed or cancelled nothing: a person should check the robot
                self._issue("stop_warning", r.warning, robot=r.robot)
        self._mark_stopped_goals()
        for key, task in list(self._goal_tasks.items()):
            task.cancel()
        for pid, plan in self.plans.items():
            if plan.state in TERMINAL:
                continue
            t = self._understand_tasks.get(pid)
            if t and not t.done():
                t.cancel()
            before = {g: n.state for g, n in plan.nodes.items()}
            self.scheduler.stop_all(plan, _PlanLocks(self.locks, pid), self._lost_goals(plan))
            plan.warnings.extend(warns)
            self._sync_goal_events(plan, before)
            self._set_plan_state(plan, PlanState.STOPPED)
        self._goal_tasks.clear()
        self._active.clear()
        for rid in list(self._rstate):
            if self._rstate[rid] != "lost":
                self._set_robot(rid, "idle")
        self._wake.set()
        return results
