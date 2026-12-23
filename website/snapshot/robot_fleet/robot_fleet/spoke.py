






































def _ws_url(base: str) -> str:
    b = base.rstrip("/")
    if b.startswith("https://"):
        b = "wss://" + b[len("https://"):]
    elif b.startswith("http://"):
        b = "ws://" + b[len("http://"):]
    return b + "/ws/agent"
















































































    async def cancel(self) -> CancelResult:
        was_running = self._running > 0
        try:
            async with httpx.AsyncClient(timeout=self.http_timeout) as c:
                r = await c.post(self.url + "/agent/cancel")
                r.raise_for_status()
                d = r.json()
        except Exception as e:
            return CancelResult(robot=self.robot_id, ok=False, errors={"cancel": str(e)},
                                warning=f"cancel failed on {self.robot_id}: {e}")
        ok = bool(d.get("ok", False))
        cancelled = [str(x) for x in (d.get("cancelled") or [])]
        errors = {str(k): str(v) for k, v in (d.get("errors") or {}).items()} if isinstance(d.get("errors"), dict) else {}
        warning = ""
        if not ok:
            warning = f"cancel reported not ok on {self.robot_id}: {errors or d}"
        elif not cancelled and was_running:
            warning = f"cancel on {self.robot_id} cancelled nothing while a goal was running there"
        return CancelResult(robot=self.robot_id, ok=ok, cancelled=cancelled, errors=errors, warning=warning)


































































    async def run_goal(self, goal: Goal, ref: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        g = goal.as_dict()
        first = {"prompt": " ".join(str(g.get(k)) for k in ("type", "object", "from", "to") if g.get(k)),
                 "goals": [g], "planner": PLANNER, "options": {"accept_goals": "1"}, "client_ref": ref, "busy": "refuse"}
        self._running += 1
        talk = Talk() if self.relay_run_questions else None
        self._run_talk = talk
        try:
            async for ev in self._stream(first, talk):
                if ev.get("event") == "duplicate" and ev.get("run_id"):
                    # same key and hash already seen: never a second run. A run still going keeps streaming on this socket
                    # (the robot sends run_attached and then the run's events); a run already over is read from GET /runs/{id}
                    if ev.get("state") in ("done", "failed"):
                        async for e2 in self._attach(str(ev["run_id"])):
                            yield e2
                        return
                yield ev
        finally:
            self._running -= 1
            if self._run_talk is talk:
                self._run_talk = None
