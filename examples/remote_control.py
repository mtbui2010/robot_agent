#!/usr/bin/env python3
"""Command a running robot_agent from Python, from the robot computer or any computer on its local network.

    python examples/remote_control.py --robot 192.168.6.2:8210                          # read only: the skills
    python examples/remote_control.py --robot ... --check 'movel::arm="left", dz=0.05'  # would this plan work? moves nothing
    python examples/remote_control.py --robot ... --skill arm_pose arm=left             # run ONE skill
    python examples/remote_control.py --robot ... --plan  'skill_a::x\\nskill_b::y'       # run a plan: THE ROBOT MOVES
    python examples/remote_control.py --robot ... --cancel                              # stop what is running

A plan is written as in the dashboard: one step per line, `&&` between steps that run at the same time (in a shell, use
$'...' for a new line). There is no login: anyone on the robot's network can send these. Keep a hand on the physical
emergency stop; a cancel over the network is not one. Only --plan needs a package: pip install websockets.
"""
import argparse
import json
import sys
import urllib.request


def call(robot, path, body=None, timeout=600):
    """GET `path`, or POST `body` as JSON; returns the decoded answer."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f'http://{robot}{path}', data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        return json.load(reply)


def list_skills(robot):
    """The names of the skills the robot has."""
    return sorted(skill['name'] for skill in call(robot, '/skills'))


def skill(robot, name, **params):
    """Run one skill and return its answer (`isdone` False with `msg` when it failed)."""
    return call(robot, f'/skill/{name}', params)


def check_plan(robot, plan):
    """Judge a plan without running it: {ok, checked, problems, missing_skills, ...}."""
    return call(robot, '/plan/check', {'plan': plan})


def cancel(robot):
    """Stop what is running now."""
    return call(robot, '/agent/cancel', {})


def run_plan(robot, plan, show=print):
    """Run a plan as written (no planner) and follow it; True when it succeeded.

    Closing this connection (Ctrl-C, a crash, a lost network) cancels the run: keep the script alive until it ends."""
    from websockets.sync.client import connect  # noqa: PLC0415  (only this function needs the package)

    with connect(f'ws://{robot}/ws/agent', max_size=None) as socket:
        # direct: run the plan as written; busy='refuse': never attach to a run somebody else started
        socket.send(json.dumps({'prompt': plan.strip(), 'direct': True, 'busy': 'refuse'}))
        for message in socket:  # one JSON event per message
            event = json.loads(message)
            kind = event.get('event')
            show(f"{kind}: {event.get('msg') or event.get('reason') or event.get('status') or ''}"[:200])
            if kind == 'done':
                return bool(event.get('success'))
            if kind in ('error', 'refused'):
                return False
    return False  # the server closed before the run was over


def parse_params(words):
    """['arm=left', 'dz=0.05'] -> {'arm': 'left', 'dz': 0.05}: numbers and true / false are read as such."""
    params = {}
    for word in words:
        key, separator, value = word.partition('=')
        if not separator:
            raise SystemExit(f'give parameters as key=value, not {word!r}')
        try:
            params[key] = json.loads(value)
        except ValueError:
            params[key] = value
    return params


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--robot', default='127.0.0.1:8210', help='host:port of the robot API (default %(default)s)')
    what = parser.add_mutually_exclusive_group()
    what.add_argument('--check', metavar='PLAN', help='judge a plan, move nothing')
    what.add_argument('--skill', nargs='+', metavar=('NAME', 'key=value'), help='run one skill')
    what.add_argument('--plan', help='run a plan (the robot moves)')
    what.add_argument('--cancel', action='store_true', help='stop what is running')
    args = parser.parse_args(argv)

    if args.plan:
        return 0 if run_plan(args.robot, args.plan) else 1
    if args.check:
        answer = check_plan(args.robot, args.check)
    elif args.skill:
        answer = skill(args.robot, args.skill[0], **parse_params(args.skill[1:]))
    elif args.cancel:
        answer = cancel(args.robot)
    else:
        answer = list_skills(args.robot)
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0 if not isinstance(answer, dict) or answer.get('isdone', answer.get('ok', True)) else 1


if __name__ == '__main__':
    sys.exit(main())
