"""vlaserve command line.

    vlaserve list                                   aliases and robot profiles
    vlaserve inspect MODEL                          spec + licence, from config.json only
    vlaserve check MODEL --profile PROFILE          robot vs policy, before anything moves
    vlaserve serve [MODEL ...] [--port 11450]       start the server, optionally preloading
    vlaserve bench MODEL [-n 20]                    in-process latency with synthetic inputs

MODEL is a registry alias, a local checkpoint directory, or an HF repo id.
"""
















































def cmd_check(args) -> int:
    from .profiles import RobotProfile
    _, spec = _spec(args.model)
    profile = RobotProfile.load(args.profile)
    problems = profile.check(spec)
    if not problems:
        print(f"OK: profile '{profile.name}' is compatible with {args.model}")
        return 0
    print(f"{len(problems)} problem(s) between profile '{profile.name}' and {args.model}:")
    for p in problems:
        print(f"  - {p}")
    return 1


def cmd_serve(args) -> int:
    import uvicorn

    from .server import ModelManager, create_app
    manager = ModelManager(default_device=args.device)
    for m in args.models:
        manager.load(m)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        logging.warning("listening on %s: anyone who can reach this port can drive the robot", args.host)
    uvicorn.run(create_app(manager), host=args.host, port=args.port, log_level="info")
    return 0





































    sub.add_parser("list").set_defaults(fn=cmd_list)
    s = sub.add_parser("inspect"); s.add_argument("model"); s.set_defaults(fn=cmd_inspect)
    s = sub.add_parser("check"); s.add_argument("model"); s.add_argument("--profile", required=True)
    s.set_defaults(fn=cmd_check)
    s = sub.add_parser("serve"); s.add_argument("models", nargs="*")
    s.add_argument("--host", default="127.0.0.1"); s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.add_argument("--device", default="cuda"); s.set_defaults(fn=cmd_serve)
    s = sub.add_parser("bench"); s.add_argument("model"); s.add_argument("-n", type=int, default=20)
    s.add_argument("--warmup", type=int, default=3); s.add_argument("--device", default="cuda")
    s.set_defaults(fn=cmd_bench)
