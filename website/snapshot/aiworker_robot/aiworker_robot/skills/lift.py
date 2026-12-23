



























@skill
def lift_state(node=None):
    """The present height of the lift in metres (0 = top). Read only: nothing moves."""
    height = joint_positions(motion(node), [LIFT_JOINT])[LIFT_JOINT]
    return {'isdone': True, 'msg': 'lift at %.3f m (0 = top)' % height, 'height': round(height, 4)}
