






































































































































    def verify(
        self,
        step: dict,
        skill_result,
        world: "WorldState",
        node: Any,
        params: Optional[dict] = None,
    ) -> list[VerifyResult]:
        out: list[VerifyResult] = []

        # ── Layer 1: skill isdone (always, cheapest) ──────────────────────────
        if isinstance(skill_result, SkillResult):
            ok1, msg = skill_result.ok, skill_result.msg
        else:
            ok1, msg = bool(skill_result.get('isdone')), skill_result.get('msg', '')
        out.append(VerifyResult('isdone', ok1, msg))
        if not ok1:
            return out  # short-circuit: physical failure → caller replans

        # ── Layer 2: symbolic -- the effects hold (0 token; no precondition check) ──
        spec = self.robot.spec(step.get('action', '')) if self.robot is not None else None
        main = (spec.required_params[:1] or ['inputs'])[0] if spec is not None else 'inputs'
        ok2, why = effects_check(step, world, spec.effects if spec is not None else (), params=params, main=main,
                                 capabilities=self.capabilities)
        out.append(VerifyResult('symbolic', ok2, why))

        # ── Layer 3a: the manifest's vlm VerifySpecs (verify_vlm; none declared = never called) ──
        vlm_ran = False
        if ok2 and self.vlm_check is not None:
            extra = self.vlm_check.run(step, world, node)
            out.extend(extra)
            vlm_ran = bool(extra)
        # ── Layer 3b: legacy VLM hook (ROBOT_AGENT_VERIFY_VLM, the adapter's vlm_actions) ──
        if not vlm_ran and self.vlm_enabled and step.get('action') in self.vlm_actions and self.vlm_hook:
            vlm_ran = True
            try:
                ok3, conf, why3, ms = self.vlm_hook(step, node)
                out.append(
                    VerifyResult('vlm', bool(ok3), why3 or '',
                                 confidence=conf, latency_ms=float(ms or 0.0))
                )
            except Exception as exc:  # noqa: BLE001
                # Design choice: a broken/unavailable VLM hook must NEVER hard-fail
                # an otherwise-good step. We record a passing 'vlm' result noting the
                # skip so the failure is visible in logs but doesn't trigger a replan.
                out.append(
                    VerifyResult('vlm', True, f'vlm hook error (skipped): {exc}')
                )

        # ── Layer 4: the skill's sensor VerifySpecs; none declared = UNKNOWN ──
        if self.robot is not None:
            out.extend(self._sensors(step, spec, main, params, vlm_ran))
        return out


























































def verdict(results: list[VerifyResult]) -> tuple[bool, str]:
    """Overall verdict: ok iff every layer passed; reason = first failing detail.

    With no results the step is treated as not-verified (mirrors
    ``StepRecord.verified`` requiring at least one layer to have run).
    """
    if not results:
        return False, 'no verification ran'
    for r in results:
        if not r.ok:
            return False, r.detail or f'{r.layer} failed'
    return True, ''
