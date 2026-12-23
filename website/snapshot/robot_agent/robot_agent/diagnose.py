"""Pre-flight diagnostic for robot_agent.

Run before starting a robot agent server:

    python -m robot_agent.diagnose <robot_pkg> [<data_dir>]

Example:
    python -m robot_agent.diagnose kcare_robot \
        ../robot_skills_and_configs/kcare_robot/kcare_robot/data

Checks performed:
    1. Python version >= 3.10
    2. rclpy importable (ROS2 sourced)
    2b. std_msgs / sensor_msgs / cv_bridge / rosinterfaces importable
    3. robot_agent.connect importable (+ optional extras as warnings)
    4. <robot_pkg>.configs.skills_config imports + has SKILL_CONFIGS
    5. Each entry in SKILL_CONFIGS can be imported
    6. <data_dir>/connections.json parses (if present)

Exit code 0 if all checks pass, 1 otherwise.
"""








_OK   = '[OK]   '
_FAIL = '[FAIL] '
_WARN = '[WARN] '
_INFO = '[INFO] '

_failures = 0


def _ok(msg):    print(_OK + msg)
def _info(msg):  print(_INFO + msg)
def _warn(msg):  print(_WARN + msg)
def _fail(msg):
    global _failures
    _failures += 1
    print(_FAIL + msg)
