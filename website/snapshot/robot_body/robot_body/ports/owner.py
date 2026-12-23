

















def may_terminate(cmdline, marker, token=None):
    """Pure decision: True only if `marker` is exactly one element of `cmdline`.
    `cmdline` is argv followed by env entries (KEY=value); a marker may be either form.
    With a `token`, the entry `ROBOT_BODY_LAUNCH=<token>` must be there too: a foreign process that
    merely inherited the marker (or got it as an argument) does not know the per-launch secret.
    Anything empty, unknown or not a list of str gives False."""
    if not isinstance(marker, str) or not marker:  # no marker: nothing is ours
        return False
    if not isinstance(cmdline, (list, tuple)) or not cmdline:  # a bare string would match by char
        return False
    if not all(isinstance(item, str) for item in cmdline):
        return False
    if token is not None:  # a token was asked for: it must be a real secret and present
        if not isinstance(token, str) or not token or (LAUNCH_KEY + "=" + token) not in cmdline:
            return False
    return marker in cmdline  # exact element, never a substring



























































































































def terminate_by_port(port, marker, dry_run=False, lookup=lookup_listener, token=None,
                      kill=os.kill):
    """Stop the listener on `port` if it is ours; returns a one-line report."""
    found = lookup(port)  # injected in tests; /proc in real use
    if found is None:  # a free port: nothing to stop, and not an error
        return "nothing listening"
    pid, cmdline = found
    if pid is None:  # taken, but we cannot see who holds it: never "free", never "ours"
        return "unknown owner: port %d is taken by a process this user cannot read" % port
    if not may_terminate(cmdline, marker, token):  # foreign process: leave it alone
        what = marker if token is None else marker + " and the launch token"
        return "refused: pid %d on port %d does not carry %s" % (pid, port, what)
    if dry_run:  # report only: used by tests and by a cautious first look
        return "would stop pid %d on port %d" % (pid, port)
    try:
        kill(pid, signal.SIGTERM)  # polite stop; the caller waits and checks
    except OSError as err:  # not permitted, or it exited meanwhile
        return "refused: cannot stop pid %d on port %d (%s)" % (pid, port, err)
    return "stopped pid %d on port %d" % (pid, port)



































































































def guard_by_port(port, grace=5.0, yes=False):
    """The run guard: describe whoever holds `port`, then stop it only after an explicit yes.
    0 = free or stopped, 1 = no tty and no yes (nothing killed), 4 = the person cancelled."""
    pids, taken = listener_pids(port)
    if not taken:  # nothing there: the run just continues, silently
        return 0
    for pid in pids:
        print(describe_listener(port, pid))
    if not pids:  # held by a process we cannot read: say so, never kill
        print("port %d is held by a process this user cannot read" % port)
        print(_hidden_hint(port))
        return 3
    if not _wants_yes(yes):
        if not (sys.stdin.isatty() and sys.stderr.isatty()):  # nobody to ask: never kill
            print("to stop it: make terminate %d  (or YES=1 to stop without asking)" % port)
            return 1
        sys.stderr.write("stop it and continue? [s/y = stop, Enter = cancel] ")
        sys.stderr.flush()
        if sys.stdin.readline().strip().lower() not in ("s", "y"):
            print("cancelled by the user")
            return 4
    return kill_by_port(port, grace)


def kill_by_port(port, grace=5.0, dry_run=False):
    """Stop whatever listens on TCP `port` (no marker check: the owner's explicit rule).
    SIGTERM, wait up to `grace` seconds, then SIGKILL the survivors. Prints what it does;
    returns 0 = nothing left listening, 1 = a listener survived or could not be signalled,
    3 = a listener whose owner cannot be read."""
    pids, taken = listener_pids(port)  # the readable holders, and whether anything listens
    if not taken:  # a free port is not an error
        print("nothing listening on port %d" % port)
        return 0
    if not pids:  # taken, but nobody readable holds it: cannot signal what we cannot see
        print("unknown owner: port %d is taken by a process this user cannot read" % port)
        print(_hidden_hint(port))
        return 3
    for pid in pids:
        print("listener on port %d: %s" % (port, _describe(pid)))
    if dry_run:  # report only: nothing is sent
        print("would send SIGTERM, then SIGKILL after %gs, to pids %s" % (grace, pids))
        return 0
    problems = _signal_all(pids, signal.SIGTERM, port)  # polite stop first
    if not _wait_until_free(port, grace):  # some listener ignored SIGTERM
        survivors = listener_pids(port)[0]
        print("still listening after %gs: SIGKILL to pids %s" % (grace, survivors))
        problems += _signal_all(survivors, signal.SIGKILL, port)
        _wait_until_free(port, 2.0)  # SIGKILL is not instant: give the kernel a moment
    for problem in problems:
        print(problem)
    if _listening_inodes(port):  # something is still there
        print("port %d is still in use" % port)
        return 1
    print("port %d is free" % port)
    return 0
