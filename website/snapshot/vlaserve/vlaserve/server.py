"""HTTP server. JSON for control endpoints, msgpack for /v1/act.

    GET  /health
    GET  /v1/models                    loaded models: spec, licence, warning
    POST /v1/models/load    {"model": name, "device"?: "cuda:0"}
    POST /v1/models/unload  {"model": name}
    POST /v1/models/reset   {"model": name}          start of a new episode
    GET  /v1/spec?model=name                         spec from config.json, no weights loaded
    POST /v1/act            msgpack {"model", "observation": {"images", "state", "task"}, "seed"?}
                         -> msgpack {"actions": (H, D) float32, "action_names", "n_action_steps",
                                     "timings_ms", "model"}



























STATUS = {ObservationError: 400, ProfileMismatch: 400, UnsupportedCheckpoint: 422,
          ModelNotFound: 404, ModelNotLoaded: 409}





















































































































































    @app.post("/v1/act")
    async def act(request: Request):
        body = codec.unpackb(await request.body())
        name = body.get("model") if isinstance(body, dict) else None
        if not isinstance(name, str):
            raise ObservationError("msgpack body needs a string 'model'")
        m = manager.get(name)
        obs, seed = _parse_observation(body, m.backend.spec)
        if await request.is_disconnected():
            return Response(status_code=499)   # never start GPU work for a client that left

        def _do():
            with m.lock:
                m.calls += 1
                return m.backend.predict(obs, seed=seed)
        chunk = await run_in_threadpool(_do)
        spec = m.backend.spec
        return Response(codec.packb({
            "model": name, "actions": chunk.actions.astype(np.float32),
            "action_names": spec.action_names, "n_action_steps": spec.n_action_steps,
            "timings_ms": chunk.timings_ms}), media_type=MSGPACK)
