"""The two codes of the uniform robot behaviour, ``busy`` and ``unsupported``: contract, recovery, sensors that were not run,
and every copy of the code list (docs/contract.md; ``robot_body.unified.result.CODES`` when it is importable)."""

import re
from pathlib import Path

import pytest

from robot_agent.contract import NOT_RUN_CODES, FailureCode, Recovery, RecoveryPolicy, SkillResult
from robot_agent.core.planning import verify
from robot_agent.options import drop_search

ROOT = Path(__file__).resolve().parent.parent


def test_busy_and_unsupported_are_failure_codes_and_survive_a_legacy_result():
    for code in ("busy", "unsupported"):
        result = SkillResult.from_legacy({"isdone": False, "msg": "no", "code": code})
        assert result.code is FailureCode(code) and result.to_legacy()["code"] == code


def test_busy_waits_and_tries_again_then_stops():
    policy = RecoveryPolicy()
    assert policy.decide("busy", 1) is Recovery.WAIT_HEALTH and policy.decide("busy", 2) is Recovery.WAIT_HEALTH
    assert policy.decide("busy", 3) is Recovery.STOP
    assert policy.rule_for("busy").mark_searched is False             # a busy camera is no evidence of absence


def test_unsupported_is_never_retried_and_is_reported():
    rule = RecoveryPolicy().rule_for("unsupported")
    assert rule.next_after(1) is Recovery.STOP and rule.retry_allowed is False and rule.report


def test_every_failure_code_has_a_recovery_rule():
    from robot_agent.contract.recovery import DEFAULT_RECOVERY
    assert set(DEFAULT_RECOVERY) == set(FailureCode)


def test_a_call_that_was_not_run_is_no_sensor_reading():
    assert NOT_RUN_CODES == {FailureCode.ESTOP, FailureCode.BUSY, FailureCode.UNSUPPORTED}
    assert NOT_RUN_CODES <= verify._SENSOR_BROKEN and NOT_RUN_CODES <= drop_search.NO_READING
    for code in NOT_RUN_CODES:
        assert drop_search.reading({"isdone": False, "code": code.value}) is None


def test_reconcile_keeps_the_held_object_when_the_hand_sensor_was_not_run():
    from robot_agent.core.planning.base import WorldState
    from robot_agent.core.planning.robot import RobotView
    view = RobotView.load("fakebot")
    assert view.holding_sensor()
    for code in sorted(NOT_RUN_CODES):
        world = WorldState()
        world.holding = "cup"
        view.reconcile(world, sense=lambda skill, c=code: SkillResult.failure(c, "not run"))
        assert world.holding == "cup", code


def test_the_contract_doc_lists_every_code_in_its_type_table_and_its_recovery_table():
    text = (ROOT / "docs" / "contract.md").read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| `FailureCode`"))
    assert re.findall(r"`([a-z_]+)`", row.split("|")[2]) == [c.value for c in FailureCode]
    table = text[text.index("| Code | First |"):].split("\n\n")[0]
    listed = {w.strip() for line in table.splitlines()[2:] for w in line.split("|")[1].split(",")}
    assert listed == {c.value for c in FailureCode}


def test_the_code_list_equals_the_one_of_robot_body():
    result = pytest.importorskip("robot_body.unified.result")
    assert list(result.CODES) == [c.value for c in FailureCode]
