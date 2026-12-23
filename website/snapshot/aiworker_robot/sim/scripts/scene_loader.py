










GRASPABLE_PREFIX = "pick_"                         # scene convention: bodies named pick_* can be lifted








TORSO_X_OF_URDF = -0.0199                          # m: the torso's x in base_link, as the URDF has it

# Cameras added to the robot bodies (the model has none). Poses are assumptions, not measured on a robot:
# name -> (parent body, position in the parent frame, xyaxes of the camera in the parent frame).
# A MuJoCo camera looks along its own -z axis.
ROBOT_CAMERAS = {
    "head_cam": ("head_link2", (0.06, 0.0, 0.03), (0, -1, 0, 0, 0, 1)),            # looks along the body +x
    "wrist_l_cam": ("arm_l_link7", (0.11, 0.0, -0.07), (1, 0, 0, 0, 1, 0)),        # looks along the gripper (body -z)
    "wrist_r_cam": ("arm_r_link7", (0.11, 0.0, -0.07), (1, 0, 0, 0, 1, 0)),
}

# Ready pose: arms folded forward above table height, head tilted down. Joint name -> radians (lift in metres).
# The lift keeps every gripper clear of every scene (tests/test_start_clearance.py): -0.30 put them in the bench.
READY_POSE = {
    "lift_joint": -0.10, "head_joint1": 0.45,
    "arm_l_joint1": 0.0, "arm_l_joint2": 0.15, "arm_l_joint4": -1.3,
    "arm_r_joint1": 0.0, "arm_r_joint2": -0.15, "arm_r_joint4": -1.3,
}



































def _weld_base(spec):
    """Weld a model whose base has a free joint (the SG2): the base stays where it rests on the floor.

    The welded base is a MOCAP body: it does not move by itself (no joint, same pose as before), but a link that drives the
    base writes its pose to data.mocap_pos / mocap_quat (aiworker_robot/real/mujoco_base.py), and the whole robot follows."""
    if spec.joint(BASE_FREE_JOINT) is None:
        return
    spec.delete(spec.joint(BASE_FREE_JOINT))
    spec.body(BASE_BODY).pos = [0.0, 0.0, BASE_WELD_Z]
    spec.body(BASE_BODY).mocap = True  # movable by the link, still where it was until it is moved










def compile_model(path, gravity_compensation=False):
    """The model of one scene file with what the robot model lacks: the cameras, a welded base, optionally no sag."""
    spec = mujoco.MjSpec.from_file(str(path))
    _align_torso_to_urdf(spec)  # before the weld: it looks for the free joint
    _weld_base(spec)
    _add_robot_cameras(spec)
    if gravity_compensation:
        _compensate_gravity(spec.body(ROBOT_ROOT_BODY))
    return spec.compile()
