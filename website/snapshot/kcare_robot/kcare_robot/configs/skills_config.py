# Maps skill_name → (module_path, func_name)
# Module paths point to kcare_robot/skills/

_PKG = 'kcare_robot.skills'

SKILL_CONFIGS: dict[str, tuple[str, str]] = {
    'detect':           (f'{_PKG}.recognition', 'detect'),
    'find':             (f'{_PKG}.recognition', 'find'),
    'find_grasp':         (f'{_PKG}.recognition', 'find_grasp'),
    'grasp_succeed':    (f'{_PKG}.recognition', 'grasp_succeed'),
