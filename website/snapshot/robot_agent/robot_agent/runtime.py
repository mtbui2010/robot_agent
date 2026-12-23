















































































    # Legacy single-dir layout.
    data_dir = Path(data_dir).resolve()
    resolved_log = Path(log_dir).resolve() if log_dir else data_dir / 'logs' / host_id()
    return data_dir, data_dir, '', resolved_log



























































































    """ROBOT_AGENT_ROS=off: a simulated robot package needs no ROS 2 (no rclpy import, no node).
    Default stays on, so real robots behave as before."""
    if os.environ.get('ROBOT_AGENT_ROS', 'on').strip().lower() not in ('0', 'off', 'false', 'no'):
        try:
            from .connect.ros.lifecycle import init_ros
            init_ros()
        except ImportError:
            print('ERROR: ROS2 not found. Source /opt/ros/*/setup.bash before running '
                  '(or set ROBOT_AGENT_ROS=off for a simulated robot).', file=sys.stderr)
            raise












def _load_skills(state, robot_pkg: str):
    sr = state.sr
    if sr.load_saved():
        return
    try:
        skills_mod = importlib.import_module(f'{robot_pkg}.configs.skills_config')
        sr.load_from_skill_configs(skills_mod.SKILL_CONFIGS)
        sr._save()
    except Exception as e:
        _record(state, 'skills_load', e)
