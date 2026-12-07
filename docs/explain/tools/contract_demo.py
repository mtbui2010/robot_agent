"""A real run for docs/explain/10_contract.md: a fake skill, its SkillResult, a FailureCode, the manifest and the fake bus.

Usage (from the repo root, no ROS / server / network):
    python docs/explain/tools/contract_demo.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))  # this checkout's robot_agent comes first

from robot_agent.connect.fake import FakeBus  # noqa: E402  (the fake bus: no ROS)
from robot_agent.contract import (FailureCode, SkillResult, classify_legacy_failure, load_manifest,  # noqa: E402
                                  policy_for)
from robot_agent.contract.bus import BusError, BusUnavailable, CommandChannelSpec  # noqa: E402

MANIFEST = ROOT / "tests" / "fakebot" / "configs" / "manifest.yaml"


def fake_pick(inputs: str, hand_has_it: bool) -> SkillResult:
    """A fake `pick` skill: it either holds the object or reports why not (a typed result, not a dict)."""
    if hand_has_it:
        return SkillResult.success(f"holding {inputs}", conf=0.93)  # evidence rides in data
    return SkillResult.failure(FailureCode.GRASP_FAILED, "gripper is empty after closing", device="right_hand")


def old_style_pick(inputs: str) -> dict:
    """The same failure written the OLD way: a dict with English text only."""
    return {"isdone": False, "msg": "gripper is empty after closing"}


def show(title: str) -> None:
    print(f"\n== {title}")


def main() -> None:
    show("1. manifest: what the robot says about skill 'pick'")
    man = load_manifest(MANIFEST)
    spec = man.skill("pick")
    print("action:", spec.action, "| interruptible:", spec.interruptible)
    print("pre:", spec.pre, "| effects:", spec.effects)
    print("errors it may return:", [e.value for e in spec.errors])

    show("2. a skill that works")
    ok = fake_pick("cup", True)
    print(ok, "| bool:", bool(ok), "| legacy dict:", ok.to_legacy())

    show("3. a skill that fails, typed")
    bad = fake_pick("cup", False)
    print(bad)
    print("legacy dict:", bad.to_legacy())
    print("code allowed by the manifest?", bad.code in spec.errors)

    show("4. the same failure in the old dict style -> code read from the text")
    old = SkillResult.from_legacy(old_style_pick("cup"))
    print(old.code, "| same as typed:", old.code == bad.code)
    print("text 'the arm is blue' ->", classify_legacy_failure("the arm is blue"))
    print("text 'TypeError: x' ->", classify_legacy_failure("TypeError: x"))
    print("code from a string:", FailureCode.parse("GRASP_FAILED"), "| bad string:", FailureCode.try_parse("oops"))

    show("5. what the core does with the code (recovery table)")
    policy = policy_for(None)
    for attempt in (1, 2):
        print(f"grasp_failed, failure #{attempt} ->", policy.decide(bad.code, attempt).value)
    print("estop, failure #1 ->", policy.decide(FailureCode.ESTOP, 1).value,
          "| retry allowed:", policy.rule_for(FailureCode.ESTOP).retry_allowed)

    show("6. the neutral bus: a fake bus, no ROS")
    bus = FakeBus(services={"/gripper/state": {"closed": True}})
    print("bus:", bus.name, "api", bus.api_version)
    print("service answer:", dict(bus.call_service("/gripper/state", {}, srv_type="pkg/srv/State")))
    try:
        bus.call_service("/camera/restart", {}, srv_type="pkg/srv/Trigger")
    except BusUnavailable as e:
        print("missing service ->", type(e).__name__, "|", e, "| is BusError:", isinstance(e, BusError))
    bus.command(CommandChannelSpec("neck", "/neck/cmd")).publish([0.1, 0.2])
    for c in bus.log:
        print(f"  log {c.seq}: {c.role}.{c.op} {c.target} error={c.error}")


if __name__ == "__main__":
    main()
