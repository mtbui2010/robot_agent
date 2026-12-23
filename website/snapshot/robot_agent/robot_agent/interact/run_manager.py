










































MAX_EVENTS = 1000          # events kept per run (oldest dropped)
MAX_FINISHED = 50          # finished runs kept for GET /runs


class RunState(str, enum.Enum):
    RUNNING = 'running'
    PAUSED = 'paused'
    CANCELLING = 'cancelling'
    DONE = 'done'
    FAILED = 'failed'


ACTIVE_STATES = (RunState.RUNNING, RunState.PAUSED, RunState.CANCELLING)

































































































































































































































































































    def publish(self, event: dict) -> dict:
        """Stamp ``run_id``, keep the event, and fan it out to subscribers."""
        ev = dict(event)
        ev.setdefault('run_id', self.run_id)
        with self._lock:
            self.events.append(ev)
            self.updated = time.time()
            subs = list(self._subs.values())
        for cb in subs:
            try:
                cb(ev)
            except Exception:
                pass
        return ev















































    def start(self, goal: str = '', robot_id: str = DEFAULT_ROBOT, user_id: str = '',
              role: Role | str = Role.OWNER, client_ref: dict | None = None) -> StartDecision:
        """Start a run, or return the robot's active one with ``started=False``. ``client_ref``: kept on the new run (audit, idempotent starts)."""
        role = Role.parse(role)
        with self._lock:
            cur = self._active.get(robot_id)
            if cur is not None and cur.active:
                return StartDecision(cur, False, 'busy',
                                     f'run {cur.run_id} is {cur.state.value} on {robot_id}')
            run = Run(robot_id, goal=goal, user_id=user_id, role=role, client_ref=client_ref)
            self._active[robot_id] = run
            self._runs[run.run_id] = run
            self._trim()
        self._call_hooks(self.on_start, run)
        run.publish({'event': 'run_state', 'state': run.state.value, 'origin': 'run_manager'})
        return StartDecision(run, True, 'started')









    def finish(self, run_id: str, ok: bool = True, outcome: str = '') -> Optional[Run]:
        """End a run: ``done`` (also after a cancel; outcome 'aborted') or
        ``failed``. Idempotent."""
        run = self.get(run_id)
        if run is None:
            return None
        with run._lock:
            if not run.active:
                return run
            cancelled = run.cancel_requested
            run.outcome = outcome or ('aborted' if cancelled else ('success' if ok else 'failed'))
            run._set_state(RunState.DONE if (ok or cancelled) else RunState.FAILED)
            run._resume.set()
            run._answered.set()
        with self._lock:
            if self._active.get(run.robot_id) is run:
                del self._active[run.robot_id]
        self.task_stack.drop_run(run.robot_id, run.run_id)
        run.publish({'event': 'run_state', 'state': run.state.value, 'outcome': run.outcome,
                     'origin': 'run_manager'})
        self._call_hooks(self.on_finish, run)
        return run















































































































    def inject(self, run_id: str, text: str = '', user_id: str = '',
               role: Role | str = Role.OWNER,
               decision: IntentDecision | None = None) -> InjectResult:
        """Route one utterance / command into a run (the router classifies,
        this executes). ``decision`` skips classification."""
        role = Role.parse(role)
        run = self._resolve(run_id)
        if isinstance(run, Refusal):
            return InjectResult(run_id, 'refused', decision, ok=False, reason=run.reason,
                                code=run.code)
        if decision is None:
            decision = self.router.classify(text, awaiting=run.awaiting, goal=run.goal)
        run.publish({'event': 'run_input', 'text': text, 'user_id': user_id, 'role': role.value,
                     'intent': decision.intent.value, 'intent_source': decision.source,
                     'origin': 'run_manager'})
        it = decision.intent
        if it == Intent.STATUS:
            return InjectResult(run_id, 'status', decision, status=run.to_dict())
        if it in (Intent.STOP, Intent.PAUSE, Intent.RESUME):
            fn = {Intent.STOP: self.cancel, Intent.PAUSE: self.pause, Intent.RESUME: self.resume}[it]
            res = fn(run_id, role, user_id)
            res.decision = decision
            return res
        why = _outranks(role, run)
        if why:
            run.publish({'event': 'run_refused', 'action': it.value, 'user_id': user_id,
                         'role': role.value, 'reason': why, 'origin': 'run_manager'})
            return InjectResult(run_id, 'refused', decision, ok=False, reason=why, code='refused')
        if it == Intent.ANSWER:
            if run._deliver_answer(text):
                return InjectResult(run_id, 'answered', decision)
            # The question was answered or withdrawn meanwhile: keep it as a change.
            decision = IntentDecision(Intent.NEW, text, 'fallback', 0.3, 'answer without a question')
        with run._lock:
            run.pending.append({'intent': decision.intent.value, 'text': text, 'user_id': user_id,
                                'role': role.value, 'at': time.time()})
        return InjectResult(run_id, 'queued', decision)
