
















def build(profile):
    """The ArmKinematics of a RealProfile (the factory `--kinematics` names)."""
    tool = facts.load_body(profile.name).tool  # robot_body's `tool` field of the profile
    urdf_path = facts.PROFILE_DIR.parent / _fact(tool, 'urdf')  # the path is relative to the repo
    tools = _fact(tool, 'tool_link')
    missing = sorted(set(profile.arms) - set(tools))
    if missing:
        raise KinematicsError('profile %s names no tool link for: %s' % (profile.name, ', '.join(missing)))
    return UrdfArmKinematics(UrdfModel.from_file(urdf_path), tools, {arm: list(spec['joints']) for arm, spec in profile.arms.items()})
