"""The contract between the robot-agnostic core and a robot package.

Pure stdlib (+ pyyaml for manifest files): importing it boots nothing.

    from robot_agent.contract import FailureCode, SkillResult, Manifest, load_adapter

See docs/contract.md.
"""

from .adapter import RobotAdapter, Unbindable
from .bus import (BUS_API_VERSION, BusConfigError, BusError, BusRejected, BusTimeout, BusUnavailable, CameraSpec,
                  CameraStream, ControllerSwitch, JointCommand, JointStateStream, RobotBus)
from .failures import SOFTWARE_ERR, classify_legacy_failure, is_software_error
from .legacy_adapter import NamemapAdapter, load_adapter
from .manifest import Manifest, ManifestError, load_manifest
from .recovery import DEFAULT_RECOVERY, STEP_LADDER, Recovery, RecoveryPolicy, RecoveryRule, policy_for, step_rung
from .types import (NOT_RUN_CODES, FailureCode, Geometry, Messages, Observation, SkillResult, SkillSpec, VerifySpec,
                    VERIFY_KINDS)
from .verdict import NoAnswer, confirmed, group_answer, sensor_reading, skill_verdict, step_answer, stop_confirmed

__all__ = [
    "NoAnswer", "confirmed", "sensor_reading", "group_answer", "stop_confirmed", "skill_verdict", "step_answer", "NOT_RUN_CODES", "FailureCode", "SkillResult", "VerifySpec", "SkillSpec", "Manifest", "ManifestError", "load_manifest",
    "RobotAdapter", "Unbindable", "Observation", "Geometry", "Messages", "VERIFY_KINDS",
    "classify_legacy_failure", "is_software_error", "SOFTWARE_ERR",
    "Recovery", "RecoveryRule", "RecoveryPolicy", "DEFAULT_RECOVERY", "policy_for", "STEP_LADDER", "step_rung",
    "NamemapAdapter", "load_adapter",
    "RobotBus", "CameraStream", "JointStateStream", "JointCommand", "ControllerSwitch", "CameraSpec", "BusError",
    "BusUnavailable", "BusTimeout", "BusRejected", "BusConfigError", "BUS_API_VERSION",
]
