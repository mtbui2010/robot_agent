


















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
