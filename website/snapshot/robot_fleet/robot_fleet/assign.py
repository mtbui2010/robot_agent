


























































































def choose(kind: str, cands: list[str], busy: list[str], held: Mapping[str, str], count: Callable[[str], int],
           rules: Rules, facts: Optional[Facts], waiting_since: Optional[float], k: int = 2,
           travel: Optional[Mapping[str, Travel]] = None) -> Pick:
    """cands: feasible FREE robots (not empty); busy: feasible robots that are running a goal now; held: robot -> object in hand;
    count: goals already given to a robot (tie-break); waiting_since: when this goal first waited (None: not yet); k: for the text;
    travel: robot -> driving time to the goal's first target, only for the robots it is known of."""
    fail = facts.failing if facts is not None else frozenset()

    def tier(r: str) -> tuple[bool, bool]:
        return (r in held, (r, kind) in fail)

    best = min(tier(r) for r in cands)
    pool = [r for r in cands if tier(r) == best]
    t = Tiers(sorted(r for r in cands if tier(r) > best and tier(r)[1]), k, kind, best[1])
    if facts is None or not rules.earliest_finish:
        return _first_idle(pool, count, t)
    busy = [b for b in busy if tier(b) <= best]
    drive = _complete(travel, pool, busy)
    if drive and all(facts.est.get((r, kind)) is None for r in pool):
        return _nearest(pool, count, drive, t)
    return _earliest(kind, pool, busy, count, rules, facts, waiting_since, t, drive)
