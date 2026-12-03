"""What a request may not choose (docs/safety.md "What a request may choose").

A request names a planner that is built in or installed (entry point), never a module to import; ``module:Class`` comes
from this machine's environment. Where model calls go and where files are written is set only on the robot computer.
Each function answers the words of the refusal, or ``''``.
"""
import os

from .trusted_dashboards import is_loopback_address

# run options that name a server the run sends model calls to, or a folder it writes
ELSEWHERE_OPTIONS = frozenset({'understand_url', 'translate_url', 'dialog_url', 'repair_url', 'trace_dir', 'trace.dir'})
# the settings of this machine that declare a planner; a request may repeat their value
DECLARING_VARIABLES = ('ROBOT_AGENT_PLANNER', 'ROBOT_AGENT_SAGE_GENERATOR')


def planner_refusal(*names) -> str:
    """``names``: the planner names a request gave (None or not a string: nothing to import)."""
    declared = {os.environ.get(variable, '').strip() for variable in DECLARING_VARIABLES}
    for name in names:
        # only a name with ':' makes the registry import what the name says (core/planning/registry.py)
        if isinstance(name, str) and ':' in name and name.strip() not in declared:
            return (f'planner {name!r}: a request cannot name a module to import (module:Class). Use a built-in or installed '
                    f'planner, or set {" or ".join(DECLARING_VARIABLES)} on the robot computer.')
    return ''


def run_refusal(planner, options, client: str) -> str:
    """Why a run asked by ``client`` (the TCP peer) with these choices must not start."""
    options = options or {}
    refused = planner_refusal(planner, options.get('generator'))
    if refused:
        return refused
    named = sorted(ELSEWHERE_OPTIONS & set(options))
    if named and not is_loopback_address(client):
        return f'options {", ".join(named)} can be set only from the robot computer itself (they choose servers or folders)'
    return ''
