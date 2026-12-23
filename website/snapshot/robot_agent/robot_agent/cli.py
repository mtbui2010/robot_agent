





































































    head = argv[0]
    name, sep, inline = head.partition('::')
    params: dict[str, Any] = {}
    if sep and inline != '':
        params['inputs'] = _coerce(inline)

    for arg in argv[1:]:
        if '=' not in arg:
            raise SystemExit(f"bad argument {arg!r}: expected key=value")
        k, _, v = arg.partition('=')
        params[k.strip()] = _coerce(v)
    return name, params












































    name, params = _parse_args(argv)
    state = bootstrap(robot_pkg=robot_pkg, node_name=node_name, load_devices=True)
    result = state.sr.execute(name, params, node=state.dm._ros_node)
