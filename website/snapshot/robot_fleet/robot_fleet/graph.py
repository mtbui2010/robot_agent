
























































def _build(goals: list[Goal], cfg: "FleetConfig", hints: list[tuple[int, int]], kinds: "dict | None" = None) -> tuple[list[str], dict[str, set[str]], list[Footprint]]:
    ids = [f"g{i + 1}" for i in range(len(goals))]
    fps = [footprint(g, cfg, kinds) for g in goals]
    after: dict[str, set[str]] = {gid: set() for gid in ids}
    for j in range(len(goals)):
        for i in range(j):
            if (fps[i].objects & fps[j].objects) or (fps[i].places & fps[j].places):
                after[ids[j]].add(ids[i])
    n = len(goals)
    for i, j in hints:
        if i == j or not (0 <= i < n and 0 <= j < n):
            raise GraphError(f"order hint {(i, j)} is not valid for {n} goals")
        after[ids[j]].add(ids[i])
    # cycle check (Kahn)
    left = {k: set(v) for k, v in after.items()}
    done: set[str] = set()
    while True:
        free = [k for k, v in left.items() if k not in done and not (v - done)]
        if not free:
            break
        done.update(free)
    if len(done) != n:
        raise GraphError("cycle among goals: " + ", ".join(sorted(set(ids) - done)))
    return ids, after, fps








def build_plan(plan_id: str, text: str, goals: list[Goal], cfg: "FleetConfig",
               order_hints: list[tuple[int, int]] | None = None, lang: str = "en", kinds: "dict | None" = None) -> Plan:
    """Plan with nodes g1..gN. order_hints None: derived from the goal list order only if the text has an order word.
    kinds: the fleet-wide footprints the robots report (kinds.fleet_kinds); None: the old rule for every kind."""
    hints = _hints_from_text(text, goals, cfg) if order_hints is None else list(order_hints)
    ids, after, fps = _build(goals, cfg, hints, kinds)
    nodes: dict[str, GoalNode] = {}
    for gid, goal, fp in zip(ids, goals, fps):
        deps = sorted(after[gid], key=lambda s: int(s[1:]))
        nodes[gid] = GoalNode(goal_id=gid, goal=goal, after=deps,
                              state=GoalState.PENDING if deps else GoalState.READY,
                              footprint_places=sorted(fp.places))
    return Plan(plan_id=plan_id, text=text, lang=lang, state=PlanState.AWAITING_APPROVAL, nodes=nodes, order=list(ids))
