



























def cmd_show(args):
    """Print the ports of one (slot, distro)."""
    if args.profile:  # the slot is the robot profile's own fact
        try:
            slot = _slot_from_file(args.profile)[1]
        except (KeyError, TypeError):  # no ports.slot in the file
            raise ValueError("%s has no ports.slot" % args.profile)
    elif args.api_port is not None:  # the slot of a running sim, found from its API port
        slot = slot_of_api_port(args.api_port)[0]
    elif args.slot is not None:
        slot = args.slot
    else:
        raise ValueError("give --slot, --profile or --api-port")
    ports = ports_for(slot, args.distro, args.mode)  # ValueError for a bad slot, distro or sim mode
    if args.field == "shadow_scene":  # not in Ports: a range of its own for the shadow sim
        print(shadow_scene_port(slot, args.distro))
    elif args.field:  # a single value, for make
        print(getattr(ports, args.field))
    elif args.json:  # sorted keys: the same input gives the same bytes
        print(json.dumps(ports._asdict(), sort_keys=True))
    else:  # one line of key=value pairs
        print(" ".join("%s=%s" % item for item in ports._asdict().items()))
    return 0


def cmd_check(args):
    """Check the formula and the given robot -> slot assignments; non-zero on any problem."""
    assignments = {}
    for item in args.assign:  # NAME=SLOT
        name, _, slot = item.partition("=")
        assignments[name] = int(slot)
    family_problems = []
    for path in args.robot_file:  # a robot's profile file
        family, slot = _slot_from_file(path)
        if assignments.get(family, slot) != slot:  # one family on two slots
            family_problems.append("family %s has slots %s and %s"
                                   % (family, assignments[family], slot))
        assignments[family] = slot
    # the formula itself and the given assignments are checked together
    problems = registry_problems() + check_clash(assignments) + family_problems
    for line in problems:
        print("CLASH", line)
    return 1 if problems else 0  # a clash is a non-zero exit for make
