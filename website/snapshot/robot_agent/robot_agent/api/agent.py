
































































































































































































@router.post('/agent/cancel', response_model=M.CancelResult, **OPEN)
def cancel_run():
    """Stop the robot: cancel every ROS command in flight and end the run.

    This is what the dashboard's Stop button reaches. Closing the WebSocket is
    not enough on its own — the plan runs in a backend thread that would
    otherwise finish the current skill and keep going through the remaining
    steps. Cancelling is process-wide (one robot per process), so it also stops
    a skill started from the CLI or a second client.
    """
    from ..core.run_control import request_cancel
    return request_cancel()































def _result_or_raise(res) -> dict:
    if not res.ok and res.action == 'refused':
        status = {'not_found': 404, 'not_active': 409}.get(res.code, 403)
        raise HTTPException(status_code=status, detail=res.reason)
    return res.to_dict()


@router.get('/runs', response_model=M.RunList, **OPEN)
def list_runs():
    from ..core import stopped_work
    mgr = _runs()
    act = mgr.active()
    held = stopped_work.stopped_names()       # absent while nothing holds: the answer is then as before
    return {'active': act.run_id if act is not None else None, **({'stopping': held} if held else {}),
            'runs': [r.to_dict() for r in mgr.list()]}


@router.get('/runs/{run_id}', response_model=M.RunInfo, **OPEN)
def get_run(run_id: str, events: bool = True):
    run = _runs().get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f'no run {run_id!r}')
    return run.to_dict(events=events)


@router.get('/runs/{run_id}/record', response_model=M.RunRecordOut, **OPEN)






















def _control(run_id: str, action: str, body: Optional[RunControlReq]) -> dict:
    body = body or RunControlReq()
    fn = getattr(_runs(), action)
    return _result_or_raise(fn(run_id, role=body.role, user_id=body.user_id))


@router.post('/runs/{run_id}/cancel', response_model=M.RunControlResult, **OPEN)
def cancel_one_run(run_id: str, body: Optional[RunControlReq] = None):
    """Cancel one run and stop the robot at once (ROS goals, listens). A lower
    role than the run's starter is refused (403); 409 once it has ended."""
    return _control(run_id, 'cancel', body)


@router.post('/runs/{run_id}/pause', response_model=M.RunControlResult, **OPEN)
def pause_run(run_id: str, body: Optional[RunControlReq] = None):
    """Pause one run; it holds at the next step boundary."""
    return _control(run_id, 'pause', body)


@router.post('/runs/{run_id}/resume', response_model=M.RunControlResult, **OPEN)
def resume_run(run_id: str, body: Optional[RunControlReq] = None):
    return _control(run_id, 'resume', body)


@router.post('/runs/{run_id}/inject', response_model=M.RunControlResult, **OPEN)
def inject_run(run_id: str, body: RunInjectReq):
    """Something said / typed during the run, routed by the intent router."""
    return _result_or_raise(_runs().inject(run_id, body.text, user_id=body.user_id,
                                           role=body.role))































async def _watch_client(websocket: WebSocket, run=None, user_id: str = '', role=None,
                        sender: '_Sender | None' = None) -> None:
    """Cancel the run when the dashboard goes away mid-plan.

    Runs alongside the event stream: a reload, a closed tab or a dropped
    network connection leaves nobody watching the robot, which must not keep
    executing. The client may also cancel over this socket by sending
    ``{"cancel": true}``. ``{"text": "..."}`` during the run is an event into
    it (stop / pause / answer / goal change, see the intent router); the
    result comes back as a ``run_injected`` event.
    """
    from ..core.run_control import request_cancel
    try:
        while True:
            msg = await websocket.receive()
            if msg.get('type') == 'websocket.disconnect':
                break
            text = msg.get('text')
            if text:
                kind, said = _client_text(text)
                if kind == 'cancel':
                    break
                if kind == 'say' and run is not None:
                    res = _runs().inject(run.run_id, said, user_id=user_id, role=role)
                    if sender is not None:
                        await sender.send({'event': 'run_injected', 'text': said, **res.to_dict()})
    except Exception:
        pass          # socket already torn down — treat as a disconnect
    try:
        request_cancel()
    except Exception:
        pass
































































@router.websocket('/ws/agent')
async def agent_ws(websocket: WebSocket):
    await websocket.accept()
    watcher = None
    run, unsub, notices, outcome = None, None, None, {'ok': True, 'outcome': ''}
    try:
        data = await websocket.receive_json()
        prompt  = data.get('prompt', '')
        lang    = start_run_language(data.get('lang'))      # none: the manifest's default; 'auto': that, and detect the user's
        direct    = data.get('direct', False)
        planner   = data.get('planner')         # 'assist' | 'sage_plain' | 'direct' | 'package.module:Class' | None (legacy); planning/planner_names.py
        plan_only = data.get('plan_only', False) # generate plan, don't execute










        # who is asking (optional; a client without them acts as the owner, as before)
        user_id   = str(data.get('user_id') or '')
        role      = data.get('role')

        import asyncio
        from . import run_start
        sender = _Sender(websocket)
        prompt, options = run_start.with_goals(data, prompt, options)       # typed `goals`: into the run's options (fleet seams)
        # One active run per robot: while one runs, this client observes it and its prompt becomes an event into that run
        # (unless it sent busy: "refuse"); an empty prompt with no run starts nothing; a `client_ref` seen before starts nothing.
        start = await run_start.begin(websocket, sender, data, prompt, direct, user_id, role, _runs(), _observe)
        if start is None:
            return
        run = start.run

        # only a run that would use these choices is refused: an observer of the active run (its "stop" too) is not
        from .request_limits import run_refusal
        refused = run_refusal(planner, options, websocket.client.host if websocket.client else '')
        if refused:
            outcome.update(ok=False, outcome='error')
            await sender.send({'event': 'error', 'msg': refused, 'run_id': run.run_id})
            return

        unsub, notices = _forward_notices(run, sender)

        # Watch for the client going away (or asking to cancel) while the plan
        # runs; the run itself clears the cancel flag as it starts.
        watcher = asyncio.create_task(_watch_client(websocket, run, user_id, role, sender))

        ua = current().ua
        gen = (ua.run_direct(plan=prompt, log_data=log_data, lang=lang,
                             log_mode=log_mode, log_all=log_all) if direct
               else ua.run(prompt=prompt, lang=lang, planner=planner,
                           plan_only=plan_only, log_data=log_data,
                           log_mode=log_mode, log_all=log_all, options=options))
        async for event in gen:
            # Walk the whole event through _serialize_result so numpy scalars
            # and NaN/Inf are sanitized at a single point. `allow_nan=False`
            # crashes-fast on anything that still slipped through.
            safe_event = run.publish(_serialize_result(event))   # + run_id, kept on the run
            if safe_event.get('event') == 'error':
                outcome.update(ok=False, outcome='error')
            elif safe_event.get('event') == 'done':
                outcome.update(ok=_done_ok(safe_event), outcome=str(safe_event.get('status') or ''))
            await sender.send(safe_event)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        outcome.update(ok=False, outcome='error')
        try:
            await websocket.send_text(json.dumps({'event': 'error', 'msg': hide_in_text(e),     # no url password
                                                  **({'run_id': run.run_id} if run else {})}))
        except Exception:
            pass
    finally:
        set_run_language_auto(False)         # The run is over: stop watching (finishing normally never looks like a cancel)
        if watcher is not None:
            watcher.cancel()
        if notices is not None:
            notices.cancel()
        if unsub is not None:
            unsub()
        if run is not None:
            _runs().finish(run.run_id, ok=outcome['ok'], outcome=outcome['outcome'])
