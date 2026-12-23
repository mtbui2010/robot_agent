









def urdf_limits(urdf_path):
    """{joint: (lower, upper)} of every URDF joint with both bounds (fixed joints have none)."""
    limits = {}
    for joint in ET.parse(urdf_path).getroot().iter("joint"):
        limit = joint.find("limit")  # the <limit> child holds the bounds
        # a joint with only one bound is not usable as a pair
        if limit is not None and limit.get("lower") is not None and limit.get("upper") is not None:
            limits[joint.get("name")] = (float(limit.get("lower")), float(limit.get("upper")))
    return limits
