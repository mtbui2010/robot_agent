






























































def decide(mgr, data: dict, prompt, direct, user_id: str, role) -> tuple:
    """(kind, message, start) for a first message. kind: ``start`` (start is the new run), ``observe`` (today's observer),
    ``attach`` (a duplicate of the active run: observe it without injecting), ``answer`` (send message, close)."""
    ref, busy = data.get('client_ref'), data.get('busy') == 'refuse'
    if ref is not None and ref_key(ref) is None:
        return 'answer', _refused('bad_ref'), None
    with _LOCK if ref is not None else contextlib.nullcontext():
        if ref is not None:
            kind, run = verdict(ref, [(r.client_ref, r) for r in mgr.list() if r.client_ref])
            if kind == 'duplicate':
                return ('attach' if run.active else 'answer'), {'event': 'duplicate', 'run_id': run.run_id, 'state': run.state.value}, run
            if kind != 'start':
                return 'answer', _refused(kind, run), None
        act = mgr.active()
        if busy and act is not None:
            return 'answer', _refused('busy', act), None
        if not direct and not str(prompt or '').strip() and act is None:
            # an empty prompt with no run to watch is no request: opening the socket to read must not start a run
            return 'empty', None, None
        if estop.latched():             # no run starts until the emergency stop is cleared
            if busy or ref is not None:            # a machine client reads `refused`, a dashboard shows `error`
                return 'answer', _refused('estopped'), None
            return 'answer', {'event': 'error', 'code': 'estop',
                              'msg': 'the emergency stop is latched: clear it first'}, None
        if act is None and stopped_work.pending():     # no run starts while the work of a Stop is still in flight
            if busy or ref is not None:
                return 'answer', _refused('stopping'), None
            return 'answer', {'event': 'error', 'code': 'cancelled', 'msg': stopped_work.refused_words()}, None
        start = mgr.start(goal=prompt, user_id=user_id, role=role, **({'client_ref': ref} if ref is not None else {}))
    if start.started:
        return 'start', None, start
    return ('answer', _refused('busy', start.run), None) if busy else ('observe', None, start)

