"""``POST /plan/check``: would this structured plan work on this robot? (docs/plan_check.md)

Read only: no motion, no LLM, no run, no world change. It is a POST (the plan is its body), so the origin guard judges it
like any command (``dashboards.install``): a listed dashboard or a program on this computer or its local network.
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..core.planning.plan_check import CheckRobot, check_plan
from ..core.planning.robot import robot_for
from . import models as M
from .no_echo import NoEchoRoute

MAX_PLAN = 20000                          # characters: far beyond a hand-written plan

router = APIRouter(route_class=NoEchoRoute)


class PlanCheckReq(BaseModel):
    plan: str = Field(max_length=MAX_PLAN)


def _running_robot() -> CheckRobot:
    from ..skill_configs import ENV
    from ..state import current
    st = current()
    node = getattr(getattr(st, 'dm', None), '_ros_node', None)
    return CheckRobot(view=robot_for(st.robot_pkg), find_skill=st.sr.get, env=dict(ENV),
                      devices=frozenset(getattr(node, 'agents', None) or ()))


@router.post('/plan/check', response_model=M.PlanCheck, **M.OPEN)
def post_plan_check(req: PlanCheckReq):
    return check_plan(req.plan, _running_robot())
