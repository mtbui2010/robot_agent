
































































































    def bind(self, step: dict, world: Any = None) -> Optional[tuple]:
        """``(skill, params)`` for a plan step, None for a no-op; raises Unbindable. A step that
        names its skill call (``skill`` + ``params``, the direct planner's) is that call, checked
        against the robot's skills (``concrete.bind``); any other step binds through the adapter."""
        if concrete.is_concrete(step):
            return concrete.bind(step, self.knows_skill, robot=self.manifest.robot)
        return self.adapter.bind(step, world)

    def knows_skill(self, name: str) -> bool:
        """Is ``name`` a skill of this robot: a manifest / skill-map skill, else one the skill
        registry (``self.registry``) resolves (plan skills, aliases)."""
        names = {s.name for s in self.manifest.skills} | set(self.skill_map.values())
        return concrete.knows(name, names, self.registry) or model_steps.is_action(name)





















































































    def observe(self, node: Any = None) -> tuple:
        try:
            o = self.adapter.observe(node)
            return (o.text or "", list(o.visible or []))
        except Exception:
            return "", []

    def health(self, node: Any = None) -> dict:
        try:
            return dict(self.adapter.health(node) or {})
        except Exception as e:
            return {"ok": None, "error": str(e)}

































































    # ── failures ────────────────────────────────────────────────────────
    @staticmethod
    def failure_code(result: SkillResult, reason: str) -> FailureCode:
        """The step's FailureCode: the skill's own when the skill failed, else (a verify layer
        failed) the code of that layer's reason."""
        if result is not None and not result.ok and result.code is not None:
            return result.code
        return classify_legacy_failure(reason)

    def stops_now(self, code) -> bool:
        """The recovery policy forbids any retry / replan (e-stop, cancelled, a skill bug)."""
        return not self.policy.rule_for(code).retry_allowed
































def run_skill(sr, skill: str, params: dict, node: Any = None, log_fn=None, strict: bool = True,
              raise_errors: bool = False) -> SkillResult:
    """Run one skill and normalise what it returns (the ONE place): an exception is a failure
    whose code is read off its text (``raise_errors``: it propagates, e.g. a sensor that could
    not be read), a legacy ``{'isdone', 'msg'}`` dict goes through ``SkillResult.from_legacy``
    (``strict``: no verdict = failure, the planner's rule)."""
    try:
        raw = (sr.execute(skill, params, node, log_fn=log_fn) if log_fn is not None
               else sr.execute(skill, params, node))
    except Exception as e:
        if raise_errors:
            raise
        return SkillResult.from_legacy({"isdone": False, "msg": str(e)})
    if raise_errors and isinstance(raw, NoAnswer):
        # a sensor call a stop cut: whatever code it kept, it read nothing (SkillResult cannot carry the type)
        raw = {**raw, "isdone": False, "code": FailureCode.CANCELLED.value}
    if raise_errors and isinstance(raw, dict) and raw.get("isdone", raw.get("ok")) is None:
        # a sensor read with no yes or no: say so, or it would look like a bare "no"
        raw = {**raw, "isdone": False, "msg": raw.get("msg") or "no yes or no in the answer"}
    return SkillResult.from_legacy(raw, strict=strict)
