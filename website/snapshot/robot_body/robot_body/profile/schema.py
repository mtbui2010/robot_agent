














@dataclass(frozen=True)
class Fact:
    """One value with its origin; value None means unknown (the feature stays off)."""

    value: Any
    source: str  # "sourced" or "assumed"; anything else is rejected by the checker
    ref: str  # file:line or URL when sourced; the note when assumed

    @property
    def assumed(self) -> bool:
        """True when the value is our guess, not read from a source."""
        return self.source == "assumed"  # anything else is judged by the checker

    def to_dict(self) -> dict:
        """The yaml/json form {value, source, ref}."""
        return {"value": self.value, "source": self.source, "ref": self.ref}  # same keys as yaml


@dataclass(frozen=True)
class JointSpec:
    """One joint: kind, unit, limits, home and optional per-joint limits."""

    name: str
    kind: str  # "revolute" or "prismatic"
    unit: str  # "rad" or "m"
    lower: Fact
    upper: Fact
    home: Fact
    max_velocity: Fact | None = None  # rad/s or m/s; None = not stated
    max_step: Fact | None = None  # largest target change per command
    gain: Fact | None = None  # position gain kp
    damping: Fact | None = None  # PD damping kd (N*m*s/rad or N*s/m)
    effort_limit: Fact | None = None  # largest actuator effort (N*m or N)

    def facts(self) -> dict[str, Fact]:
        """Every fact of the joint by field name (optional ones only when present)."""
        # optional facts are listed only when they exist
        pairs = {"lower": self.lower, "upper": self.upper, "home": self.home,
                 "max_velocity": self.max_velocity, "max_step": self.max_step, "gain": self.gain,
                 "damping": self.damping, "effort_limit": self.effort_limit}
        return {key: fact for key, fact in pairs.items() if fact is not None}


@dataclass(frozen=True)
class CameraSpec:
    """One camera the robot offers."""

    name: str
    topic: Fact
    size_wh: Fact


@dataclass(frozen=True)
class RobotProfile:
    """The robot as data. Joint ORDER is the /joint_states order (the index is a contract)."""

    name: str
    extends: str | None
    joints: tuple[JointSpec, ...]
    poses: Mapping[str, Mapping[str, float]] = field(default_factory=dict)  # beyond home
    cameras: tuple[CameraSpec, ...] = ()
    # topic names and rates; ROS types stay elsewhere
    contract: Mapping[str, Fact] = field(default_factory=dict)
    ports: Mapping[str, Fact] = field(default_factory=dict)  # {slot: Fact}
    capabilities: frozenset[str] = frozenset()
    allow_assumed_limits: bool = False
    # optional kinematics facts {base_frame, tool_link, ...}; tool_link: a name or {side: name}
    tool: Mapping[str, Fact] = field(default_factory=dict)
    # optional tree of facts about the hardware (nested groups, a Fact at every leaf); keys are free
    hardware_facts: Mapping[str, Any] = field(default_factory=dict)

















    def to_dict(self) -> dict:
        """A plain, deterministic dict (the json form of `check --json`)."""
        out = {  # sorted keys and lists: the same profile gives the same bytes
            "name": self.name,
            "extends": self.extends,
            "joints": [_joint_dict(spec) for spec in self.joints],
            "poses": {key: dict(sorted(pose.items())) for key, pose in sorted(self.poses.items())},
            "cameras": [{"name": cam.name, "topic": cam.topic.to_dict(),
                         "size_wh": cam.size_wh.to_dict()} for cam in self.cameras],
            "contract": {key: fact.to_dict() for key, fact in sorted(self.contract.items())},
            "ports": {key: fact.to_dict() for key, fact in sorted(self.ports.items())},
            "capabilities": sorted(self.capabilities),
            "allow_assumed_limits": self.allow_assumed_limits,
        }
        # the optional fields appear only when filled, so an older profile prints the same bytes
        if self.tool:
            out["tool"] = {key: fact.to_dict() for key, fact in sorted(self.tool.items())}
        if self.hardware_facts:
            out["hardware_facts"] = fact_tree_dict(self.hardware_facts)
        return out
