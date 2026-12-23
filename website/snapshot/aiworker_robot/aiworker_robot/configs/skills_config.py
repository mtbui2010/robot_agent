
















    'lift': ('aiworker_robot.skills.lift', 'lift'),
    'dlift': ('aiworker_robot.skills.lift', 'dlift'),
    'lift_state': ('aiworker_robot.skills.lift', 'lift_state'),  # read only: the lift height
    'moveh': ('aiworker_robot.skills.head', 'moveh'),
    'head_state': ('aiworker_robot.skills.head', 'head_state'),  # read only: the head pitch and yaw







# ONE skill table for every site (real robot, SG2 sim, BG2 sim): the skills of the real robot are the common part. A skill whose
# service route or hardware a link does not have (Nav2 on the robot, ROS 2 cameras in a bare process, the safety routes of the
# BG2 sim's scene server) is listed all the same and answers with its own plain error when it is called.
SKILL_CONFIGS.update(REAL_SKILL_CONFIGS)
SKILL_CONFIGS.update(OPERATOR_SKILL_CONFIGS)  # robot_arm: run by the Arm button, declared in no manifest
SKILL_CONFIGS.update(VLA_SKILL_CONFIGS)  # vla_bin: in no manifest; needs rclpy for the cameras
SKILL_CONFIGS.update(NAV_SKILL_CONFIGS)  # navigate_to (the Map tab's goal, through Nav2), in no manifest
