"""The request name of the AssistLoop is ``assist``; its old name ``sage`` keeps working (bridge B6).

``sage`` stays the registry key of the SAGE backend: only the request level (``/ws/agent`` ``planner``,
``ROBOT_AGENT_PLANNER``) is renamed."""

import logging
import warnings

import pytest

from robot_agent.core.planning import direct_prompt as dp
from robot_agent.core.planning import planner_names as PN
from robot_agent.core.planning import registry
from robot_agent.core.unified_agent import _goals_replace_translation, _loop_translates


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(PN, "_warned", set())
    monkeypatch.delenv("ROBOT_AGENT_PLANNER", raising=False)
    monkeypatch.delenv("ROBOT_AGENT_SAGE_GENERATOR", raising=False)


def _quiet(call):
    with warnings.catch_warnings(record=True) as got:
        warnings.simplefilter("always")
        out = call()
    return out, [str(w.message) for w in got if issubclass(w.category, DeprecationWarning)]


def test_assist_runs_the_loop_without_a_warning():
    assert PN.ASSIST == "assist"
    assert _quiet(lambda: PN.loop_choice("assist")) == (("sage", True), [])
    assert _quiet(lambda: PN.loop_choice(None, "assist")) == ((None, True), [])
    assert PN.is_assist("assist") and PN.is_assist(None, "assist") and not PN.is_assist("sage_plain", "assist")


@pytest.mark.parametrize("call,result", [
    (lambda: PN.loop_choice("sage"), ("sage", True)),                  # the request
    (lambda: PN.loop_choice(None, "sage"), (None, True)),              # ROBOT_AGENT_PLANNER=sage
    (lambda: PN.is_assist("sage"), True),
    (lambda: PN.is_assist(None, "sage"), True),
])
def test_the_old_name_still_runs_the_loop_and_warns_once(call, result, caplog):
    with caplog.at_level(logging.WARNING, logger=PN.log.name):
        out, messages = _quiet(lambda: (call(), call()))
    assert out == (result, result) and len(messages) == 1
    assert "'sage' is deprecated, use 'assist'" in messages[0] and "renamed SAGE" not in messages[0]
    assert caplog.messages == messages


def test_only_the_exact_old_spelling_is_the_loop():
    """As before: any other case is a registry name, so the plain loop around the backend."""
    assert PN.loop_choice("SAGE") == ("SAGE", False) and PN.loop_choice(None, "SAGE") == (None, False)


def test_the_backend_sage_is_untouched():
    (backend, loop_backend, known), messages = _quiet(
        lambda: (PN.backend_name("sage"), PN.loop_backend("sage"), registry.is_planner_name("sage")))
    assert (backend, loop_backend, known, messages) == ("sage", "sage", True, [])
    assert not registry.is_planner_name("assist")                      # a request name, not a registry name
    assert PN.loop_backend("assist") == "sage" and PN.record_name("sage") == "sage_plain"


@pytest.mark.parametrize("name", ["assist", "sage"])
def test_both_names_behave_the_same_around_the_loop(name, monkeypatch):
    assert _loop_translates(name, {"input_pivot": "both"}) is True
    assert _goals_replace_translation(name, {"goals": [{}], "accept_goals": "1"}) is True
    assert dp.uses_direct_prompt(name) is False
    monkeypatch.setenv("ROBOT_AGENT_SAGE_GENERATOR", "llm_direct")
    assert dp.uses_direct_prompt(name) is True
