"""``GET /robot/manifest``: what this robot can do and where, for a fleet manager (docs/fleet_seams.md). Read-only: it starts nothing.

``{robot, version, plan_actions, capabilities, places, site}`` (and, when the robot's pack can be read, ``pack``, ``goal_kinds`` and
``question_kinds``: ``core/pack/report.py``, Step S27a, additive): the manifest's ``robot``, ``version`` and ``capabilities``, the abstract
actions a plan may use on it (``RobotView.plan_actions``, sorted), the ENV keys of the ACTIVE site (the robot's own place names, which may
differ from another robot's) and that site's name. Nothing is bundled: every value is what the running robot already loaded. 503 when the
robot package's manifest cannot be loaded.
"""

import logging

from fastapi import APIRouter, HTTPException

from ..core.pack import report
from ..state import current
from . import models as M

router = APIRouter()
log = logging.getLogger('robot_agent.robot_info')


def manifest_of(view, env, site) -> dict:
    """The manifest answer from a RobotView, the active site's ENV (a mapping) and the site's name. Pure."""
    m = view.manifest
    return {'robot': str(m.robot), 'version': str(m.version), 'plan_actions': sorted(view.plan_actions),
            'capabilities': dict(m.capabilities or {}), 'places': [str(k) for k in env.keys()], 'site': str(site or ''),
            **pack_keys(view)}


def pack_keys(view) -> dict:
    """``{pack, goal_kinds, question_kinds}`` of the view's pack (``core/pack/report.py``); ``{}`` when the view has no readable
    pack (a stub, a pack that fails to resolve): the answer is then what it was before the pack existed."""
    try:
        from ..core.planning import goals
        pack, acts = view.pack, view.plan_actions
        return report.of(pack, goals.table(pack), lambda g: goals.missing_actions(g, acts, pack))
    except Exception:                                   # noqa: BLE001 - an additive part must never fail the old answer
        return {}


def body_keys(view, node) -> dict:
    """``{backend, provides, unsupported}`` as far as the pack's optional ``body_capabilities(node=...)`` hook says them;
    ``{}`` when it has none or cannot answer now (e.g. its robot service is down)."""
    ask = getattr(getattr(view, 'adapter', None), 'body_capabilities', None)
    if not callable(ask):
        return {}
    try:
        said = ask(node=node)
    except Exception as e:                              # noqa: BLE001 - an additive part must never fail the old answer
        log.warning(f'body_capabilities: {type(e).__name__}: {e}')
        return {}
    if not isinstance(said, dict):
        return {}
    out = {'backend': said['backend']} if isinstance(said.get('backend'), str) else {}
    for key in ('provides', 'unsupported'):
        if isinstance(said.get(key), list):
            out[key] = [str(x) for x in said[key]]
    return out


@router.get('/robot/manifest', response_model=M.RobotManifest, **M.OPEN)
def get_robot_manifest():
    from ..core.planning.robot import robot_for
    from ..skill_configs import ENV
    st = current()
    view = robot_for(st.robot_pkg)
    if view is None:
        raise HTTPException(status_code=503, detail=f'the manifest of {st.robot_pkg!r} could not be loaded')
    node = getattr(getattr(st, 'dm', None), '_ros_node', None)
    return {**manifest_of(view, dict(ENV), getattr(st, 'location', '')), **body_keys(view, node)}
