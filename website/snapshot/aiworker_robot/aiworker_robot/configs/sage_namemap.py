


SKILL_MAP = {  # abstract action -> skill name; the manifest wins when it names the action too
    'Observe': 'scene_info',
    'Look': 'look',
    'Find': 'find',
    'Pick': 'pick',
    'Place': 'place',
    'Verify': 'grasp_succeed',
    # The planner puts a MoveTo before every Place at a named place and the run guard wants the robot AT it (the action
    # model). This robot has no base (robot.yaml: welded to the world), so the skill names the place and moves nothing.
    # A declared no-op was tried and refused by the guard ("the robot is at None": a no-op sets no `arrived`).
    'MoveTo': 'move_to',
}
NOOP_ACTIONS = set()  # no action is skipped silently
SUPPORTED_ACTIONS = set(SKILL_MAP)
