








































class MujocoSimBackend:
    """robot_body's SimBackend over a RosLink with a sim world (MujocoLink). `estop` is a function returning True while latched."""

    def __init__(self, link, estop=None):
        self.link = link
        self._estop = estop or (lambda: False)
        self.last_error = ''  # why the latest trajectory was not started ('' = it was)
        self.last_goal = None  # the goal of the latest trajectory (the bridge does not wait for it)
        self._shots = {}  # {camera: (monotonic time, RgbdShot)} the latest render of each camera
        self._shot_lock = threading.Lock()

    # ----- the joints -----
    def joint_positions(self):
        """{joint: position} of the link's newest sample, or None before the first one."""
        sample = self.link.sample()
        return None if sample is None else dict(sample.positions)

    def apply_joint_trajectory(self, controller, joint_names, points):
        """Start the trajectory on the link and return; a refusal is remembered in `last_error`, never raised to ROS."""
        names = list(joint_names)
        link_points = [LinkPoint(dict(zip(names, point.positions)), point.time_from_start) for point in points]
        try:
            self.last_goal = self.link.send_trajectory(controller, names, link_points)  # sim time; does not wait for the goal
        except LinkError as err:
            self.last_error = str(err)
            LOG.warning('ROS trajectory for %s not started: %s', controller, err)
            return
        outcome = self.last_goal.wait(0)  # a controller that does not own a joint ends the goal at once
        self.last_error = outcome.message if outcome is not None and outcome.status == REJECTED else ''
        if self.last_error:
            LOG.warning('ROS trajectory for %s rejected: %s', controller, self.last_error)

