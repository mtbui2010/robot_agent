"""The runtime check of a skill's failure code against its manifest ``errors`` (docs/contract.md): warns by default, changes the
result only with ``$ROBOT_AGENT_SKILL_ERRORS=strict``. A made-up robot (zorbot) and skill; no ROS, no network."""

import logging
import types

import pytest

from robot_agent.contract import FailureCode, SkillResult
from robot_agent.core import skill_errors
from robot_agent.core.planning import robot as robot_mod
from robot_agent.core.skill_registry import SkillRegistry

OUT: dict = {}


def grab(node=None, **kw):
    """The skill under test: returns whatever the test put in OUT."""
    return OUT["value"]


@pytest.fixture
def registry(tmp_path, monkeypatch):
    specs = [types.SimpleNamespace(name="grab", errors=[FailureCode.GRASP_FAILED]),
             types.SimpleNamespace(name="free", errors=[])]
    view = types.SimpleNamespace(manifest=types.SimpleNamespace(skills=specs))
    monkeypatch.setattr(robot_mod, "current_robot", lambda: view)
    monkeypatch.delenv(skill_errors.MODE_ENV, raising=False)
    made = SkillRegistry(tmp_path)
    for name in ("grab", "free", "other"):
        made.register_internal(name, __name__, "grab")
    made._save()
    return made


def run(registry, value, name="grab"):
    OUT["value"] = value
    return registry.execute(name, {})


def warnings_of(caplog):
    return [r.getMessage() for r in caplog.records if r.name == skill_errors.log.name and r.levelno == logging.WARNING]


def test_an_unlisted_code_warns_and_the_result_is_untouched(registry, caplog):
    given = {"isdone": False, "msg": "arm in use", "code": "hw_fault"}
    assert run(registry, dict(given)) == given
    (line,) = warnings_of(caplog)
    assert "grab" in line and "hw_fault" in line and "grasp_failed" in line


def test_a_skill_result_object_is_checked_too(registry, caplog):
    given = SkillResult.failure("blocked", "stuck")
    assert run(registry, given) is given and len(warnings_of(caplog)) == 1


@pytest.mark.parametrize("value", [
    {"isdone": False, "msg": "empty", "code": "grasp_failed"},        # listed
    {"isdone": True, "code": "hw_fault"},                              # a success carries no failure
    {"isdone": False, "msg": "not found"},                             # no code returned: nothing is guessed
    {"isdone": False, "code": 7},                                      # a legacy number, not a FailureCode
    {"isdone": False, "code": "estop"},                                # the platform's codes: any skill may get them
    {"isdone": False, "code": "cancelled"},
    {"isdone": False, "code": "busy"},
    {"isdone": False, "code": "unsupported"},
])
def test_what_is_not_a_finding(registry, caplog, value):
    assert run(registry, dict(value)) == value and warnings_of(caplog) == []


@pytest.mark.parametrize("name", ["free", "other"])
def test_a_skill_that_declares_no_errors_is_not_checked(registry, caplog, name):
    run(registry, {"isdone": False, "code": "hw_fault"}, name)
    assert warnings_of(caplog) == []


def test_strict_turns_an_unlisted_code_into_a_software_failure(registry, monkeypatch):
    monkeypatch.setenv(skill_errors.MODE_ENV, "strict")
    out = run(registry, {"isdone": False, "msg": "stuck", "code": "blocked", "device": "arm"})
    assert out["isdone"] is False and out["code"] == "software" and out["undeclared_code"] == "blocked"
    assert out["device"] == "arm" and "blocked" in out["msg"] and "stuck" in out["msg"]
    made = run(registry, SkillResult.failure("blocked", "stuck"))
    assert isinstance(made, SkillResult) and made.code is FailureCode.SOFTWARE


def test_off_says_nothing(registry, caplog, monkeypatch):
    monkeypatch.setenv(skill_errors.MODE_ENV, "off")
    run(registry, {"isdone": False, "code": "hw_fault"})
    assert warnings_of(caplog) == []


def test_no_robot_pack_means_no_check(registry, caplog, monkeypatch):
    monkeypatch.setattr(robot_mod, "current_robot", lambda: None)
    given = {"isdone": False, "code": "hw_fault"}
    assert run(registry, dict(given)) == given and warnings_of(caplog) == []
