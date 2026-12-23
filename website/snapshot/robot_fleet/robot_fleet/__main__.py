



























    import uvicorn

    from .api import create_app
    from .config import load
    from .eventlog import attach as attach_event_log
    from .events import EventHub
    from .locks import LockTable
    from .orchestrator import Orchestrator
    from .registry import Registry
    from .scheduler import Scheduler

    cfg = load(args.config)
    hub = EventHub()
    orch = Orchestrator(cfg, Registry(cfg), Scheduler(cfg), LockTable(), hub)
    attach_event_log(cfg, orch, hub, time.time)           # nothing is written unless policy.event_log is declared in the config
    # the caller's address decides who may command: never take it from X-Forwarded-For
    presets = args.presets or os.environ.get("FLEET_PRESETS_FILE") or str(Path(__file__).resolve().parents[1] / "presets.local.json")
    uvicorn.run(create_app(orch, args.config, presets), host=args.host, port=args.port, proxy_headers=False)
    return 0
