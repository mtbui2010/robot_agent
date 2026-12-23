





































NEAR_THRESHOLD = 0.92
















def same_task(a: str, b: str, threshold: float = NEAR_THRESHOLD) -> bool:
    """True when `a` and `b` ask for the same thing (equal keys, or keys at least
    `threshold` similar: a typo, a trailing word). A different object or place is
    a different task ("... to the table" vs "... to the dining table")."""

































































def verify_episode(rec: Mapping, capabilities=None, *, require_verified: bool = False) -> tuple[bool, str]:
    """(ok, why not): the episode is goal-verified and its plan passes the action
    model from its start belief."""
    if rec.get("verified") is False:
        return False, "unverified: recorded without goal verification (verified=false)"
    if require_verified and rec.get("verified") is not True:
        return False, "unverified: no goal verification recorded"
    steps = plan_steps(rec)
    if not steps:
        return False, "unparseable: no plan"
    rep = simulate(steps, start_state(rec), capabilities=Capabilities.from_any(capabilities))
    if not rep.ok:
        v = rep.violations[0]
        return False, f"unverified: plan fails the action model at step {v.index} ({v.code}: {v.reason})"
    return True, ""














































































def clean(records: Iterable, *, exclude_tasks: Iterable[str] = (), capabilities=None,
          near_threshold: float = NEAR_THRESHOLD, require_verified: bool = False,
          max_per_task: int = 0) -> CleanReport:
    """Filter episode records (dicts; a non-dict is unparseable). Order is kept."""
    rep, excl = CleanReport(), [t for t in exclude_tasks if t]
    kept: list[tuple[int, dict, str, tuple]] = []           # (line, rec, task, signature)
    for line, rec in enumerate(records, 1):
        rep.n_in += 1
        task = str(rec.get("task") or "").strip() if isinstance(rec, dict) else ""
        why = _drop_reason(rec, task, kept, excl, capabilities, near_threshold, require_verified)
        if why:
            rep.dropped.append(Dropped(line, task, why))
        else:
            kept.append((line, rec, task, plan_signature(plan_steps(rec))))
    if max_per_task > 0:
        kept = _cap_per_task(kept, max_per_task, near_threshold, rep)
    rep.kept = [rec for _l, rec, _t, _s in kept]
    return rep


def _drop_reason(rec, task, kept, excl, caps, near, require_verified) -> str:
    if not isinstance(rec, dict) or not task:
        return "unparseable: no task"
    if not plan_steps(rec):
        return "unparseable: no plan"
    hit = next((t for t in excl if same_task(task, t, near)), None)
    if hit is not None:
        return f"excluded: test task {hit!r}"
    ok, why = verify_episode(rec, caps, require_verified=require_verified)
    if not ok:
        return why
    sig, steps = plan_signature(plan_steps(rec)), normalize_plan(plan_steps(rec))
    for line, prev, ptask, psig in kept:
        if task_key(ptask) == task_key(task) and normalize_plan(plan_steps(prev)) == steps:
            return f"duplicate: of line {line}"
        if psig == sig and same_task(ptask, task, near):



































































def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m embodiplan.memory_tools",
                                 description="Tools for SAGE's retrieval memory (JSONL episodes).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clean", help="write the verified, de-duplicated, leak-free episodes of IN to OUT")
