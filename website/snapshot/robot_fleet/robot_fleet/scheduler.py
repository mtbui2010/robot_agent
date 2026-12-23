






































































    def next_releases(self, plan: Plan, robots: dict[str, RobotInfo], idle: set[str], locks: LockTable,
                      holding: "dict[str, str] | None" = None, facts: "Facts | None" = None,
                      drained: frozenset = frozenset()) -> list[Release]:
        """holding: robot -> the object it still holds after an earlier goal; such a robot is chosen last (None: nobody holds).
        facts: measured estimates, failing (robot, kind) pairs and running goals at `facts.now` (assign.py); None: the first-idle rule.
        drained: robots that get no NEW goal (neither as a free robot nor as a busy robot a goal could wait for); a goal already
        started on one is not touched here."""
        if plan.state in (PlanState.STOPPED, PlanState.REFUSED, PlanState.UNDERSTANDING):
            return []
        self.refresh(plan)
        free = (set(idle) & set(robots)) - set(drained)
        held = holding or {}
        exclusive = set(self.cfg.exclusive)
        out: list[Release] = []
        for gid in plan.order:
            node = plan.nodes[gid]
            if node.state != GoalState.READY or not free:
                continue
            pick = self._pick(plan, node, robots, free, held, facts, drained)
            if pick is None:
                continue
            if pick.robot is None:                              # waits for a better, busy robot (earliest_finish)
                node.waiting_since = facts.now if node.waiting_since is None else node.waiting_since
                facts = replace(facts, queued={**facts.queued, pick.wait_for: facts.queue_of(pick.wait_for) + pick.wait_s})
                continue                                        # the next goal sees that robot busier by this goal's time
            need = [p for p in node.footprint_places if p in exclusive]
            if not locks.try_acquire(gid, need):
                continue
            rid = pick.robot
            node.state = GoalState.RELEASED
            node.robot, node.choice, node.waiting_since = rid, pick.choice, None
            node.attempt += 1
            free.discard(rid)
            if facts is not None:
                facts = replace(facts, running={**facts.running, rid: (node.goal.type, facts.now)})
            out.append(Release(plan_id=plan.plan_id, goal_id=gid, robot=rid, attempt=node.attempt, why=pick.choice.why,
                               choice=pick.choice, warning=self._warning(gid, rid, node.goal.type, held, pick.choice)))
        return out






































    def _pick(self, plan: Plan, node, robots, free: set, held: dict, facts: "Facts | None",
              drained: frozenset = frozenset()) -> "Pick | None":
        """The robot for a READY goal, or a Pick that waits; None when no feasible free robot (a sticky goal waits for its robot).
        A drained robot is neither chosen nor waited for."""
        feas = [r for r in self._candidates(plan, node, robots) if r not in drained]
        cands = [r for r in feas if r in free]
        if not cands:
            return None
        running = facts.running if facts is not None else {}
        busy = [r for r in feas if r not in free and r in running]
        pol = self.cfg.policy
        return choose(node.goal.type, cands, busy, held, lambda r: self._count(plan, r), rules_of(pol), facts,
                      node.waiting_since, getattr(pol, "health_k", 2))






































    def on_outcome(self, plan: Plan, goal_id: str, outcome: Outcome, locks: LockTable) -> list[str]:
        node = plan.nodes[goal_id]
        if node.state in _TERMINAL:
            return []
        locks.release(goal_id)
        node.outcome = outcome
        canceled: list[str] = []
        if not outcome.started and outcome.code not in STOP_CODES:   # a stopped robot: never start it by ourselves
            node.state = GoalState.READY
            node.robot = None
        elif outcome.status == "success":
            node.state = GoalState.DONE
        else:
            node.state = GoalState.FAILED
            victims = self._cancel_dependents(plan, goal_id)
            if self.cfg.policy.on_fail == "stop_all":
                victims = [g for g in plan.order if plan.nodes[g].state in (GoalState.PENDING, GoalState.READY)]
            for g in victims:
                plan.nodes[g].state = GoalState.CANCELED
                canceled.append(g)
        self.refresh(plan)
        plan.state = self.plan_state(plan)
        return canceled

    def stop_all(self, plan: Plan, locks: LockTable, keep: frozenset = frozenset()) -> list[str]:
        """Cancel every unfinished goal and free the locks, except those of the goals in `keep` (a lost robot's goals)."""
        out = []
        for gid in plan.order:
            n = plan.nodes[gid]
            if n.state not in _TERMINAL:
                n.state = GoalState.CANCELED
                out.append(gid)
            if gid not in keep:
                locks.release(gid)
        plan.state = PlanState.STOPPED
        return out
