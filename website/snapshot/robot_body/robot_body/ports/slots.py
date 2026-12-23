



Ports = namedtuple("Ports", "real api proof scene ros_domain proof_domain")
DISTRO_OFFSET = {"humble": 0, "jazzy": 1}  # distro -> offset d (proof, scene, ROS domains)
# sim mode -> offset m of the sim API port: the robot's first sim is its real port + 1, then +2, ...
# `isaac` is the engine's own spelling (robot_body backend), `issac` the one robot repos use in SIM=
MODE_OFFSET = {"mujoco": 0, "issac": 1, "isaac": 1, "symbolic": 2}
DEFAULT_MODE = "mujoco"  # when a caller does not say which sim: the API port is the mujoco one
# the read-only camera port of a world (docs/multi_world.md): 8193..8199 lie between the proof
# ports (up to 8192) and the real robot ports (from 8200); `world.cameras_port` may move it
WORLD_CAMERA_PORT = 8199
# the shadow sim of a robot (docs/shadow.md) needs a scene port of its own (not the stand-in's)
SHADOW_SCENE_BASE = 9101  # 9101..9192: the scene range (9001..9092) shifted by 100
MAX_SLOT = 9 # slot 10 would push the ROS domains past 232 (and the real port to 8300)


def valid_slot(slot):
    """True for an int slot in 0..MAX_SLOT (bool is not accepted)."""
    return isinstance(slot, int) and not isinstance(slot, bool) and 0 <= slot <= MAX_SLOT


def ports_for(slot, distro, mode=DEFAULT_MODE):
    """Ports of robot `slot`.

    real robot API 8200+10s; sim API 8201+10s+m (m from the sim mode, NOT from the distro);
    proof 8101+10s+d, scene 9001+10s+d, ROS domain 31+20s+d, proof domain 41+20s+d (d = distro).
    """
    if distro not in DISTRO_OFFSET:  # unknown distro: refuse, never guess
        raise ValueError("unknown distro %r (known: %s)" % (distro, sorted(DISTRO_OFFSET)))
    if mode not in MODE_OFFSET:  # unknown sim mode: refuse, never guess
        raise ValueError("unknown sim mode %r (known: %s)" % (mode, sorted(MODE_OFFSET)))
    if not valid_slot(slot):  # keeps every range apart
        raise ValueError("slot must be an int in 0..%d, got %r" % (MAX_SLOT, slot))
    step = 10 * slot  # port step per slot
    d, m = DISTRO_OFFSET[distro], MODE_OFFSET[mode]  # distro and mode offsets
    return Ports(8200 + step, 8201 + step + m, 8101 + step + d, 9001 + step + d,
                 31 + 2 * step + d, 41 + 2 * step + d)


def shadow_scene_port(slot, distro):
    """The scene port of the shadow sim of robot `slot`: 9101+10s+d (no robot scene port)."""
    ports_for(slot, distro)  # refuse a bad slot or distro the same way
    return SHADOW_SCENE_BASE + 10 * slot + DISTRO_OFFSET[distro]


def slot_of_api_port(port):
    """(slot, mode) whose sim API port is `port`; ValueError when no slot has that sim port."""
    for slot in range(MAX_SLOT + 1):
        for mode in sorted(set(MODE_OFFSET) - {"isaac"}):  # isaac is only another spelling
            if ports_for(slot, "humble", mode).api == port:
                return slot, mode
    raise ValueError("%r is not a sim API port of any slot" % (port,))


def check_clash(assignments):
    """Problems in {robot: slot}: a bad slot, or one slot used by two robots ([] = ok)."""
    problems = []
    owners = {}  # slot -> robots that claim it
    for robot in sorted(assignments):  # sorted: same input, same output
        slot = assignments[robot]
        if not valid_slot(slot):
            problems.append("%s: slot %r is not an int in 0..%d" % (robot, slot, MAX_SLOT))
            continue
        owners.setdefault(slot, []).append(robot)
    for slot in sorted(owners):
        if len(owners[slot]) > 1:  # two robots on one slot share every port
            problems.append("slot %d is used by %s" % (slot, ", ".join(owners[slot])))
    return problems


def registry_problems():
    """Checks the formula itself over all slots, distros and modes: every value must be unique."""
    seen = {}  # (kind, value) -> where it came from
    problems = []

    def claim(kind, value, where):
        if (kind, value) in seen and seen[(kind, value)] != where:
            problems.append("%s %d used by %s and %s" % (kind, value, seen[(kind, value)], where))
        seen[(kind, value)] = where

    claim("tcp", WORLD_CAMERA_PORT, "the world camera port")
    modes = sorted(set(MODE_OFFSET) - {"isaac"})  # isaac is only another spelling of issac
    for slot in range(MAX_SLOT + 1):
        # the real port is the same on every distro
        claim("tcp", ports_for(slot, "humble").real, "real of slot %d" % slot)
        for mode in modes:  # the sim port has no distro offset
            claim("tcp", ports_for(slot, "humble", mode).api, "sim %s of slot %d" % (mode, slot))
        for distro in sorted(DISTRO_OFFSET):
            ports = ports_for(slot, distro)
            claim("tcp", ports.proof, "proof of (%d, %s)" % (slot, distro))
            claim("tcp", ports.scene, "scene of (%d, %s)" % (slot, distro))
            claim("tcp", shadow_scene_port(slot, distro), "shadow scene of %d,%s" % (slot, distro))
            for field in ("ros_domain", "proof_domain"):  # ROS domains share one space (<= 232)
                value = getattr(ports, field)
                if value > 232:
                    problems.append("ROS domain %d is above 232" % value)
                claim("dom", value, "%s of (%d, %s)" % (field, slot, distro))
    return problems
