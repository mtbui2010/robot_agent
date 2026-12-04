"""What a card says about its lines: a probe is not a call, and the SAGE planner's own calls are recorded."""

import types

import pytest

from ai_cards_support import LLM, LLM2, card_item, declare, install_servers, location, start

from robot_agent.core.planning.backends import pyplanner_sage


@pytest.fixture
def robot(monkeypatch, tmp_path):
    declare(monkeypatch, {})
    servers = install_servers(monkeypatch)

    def make(*items):
        return start(monkeypatch, location(tmp_path, list(items))), servers
    return make


def llm_card(name='llm', *urls):
    return card_item(name, 'vlms', *[{'provider': 'ollama', 'url': u, 'model': 'chat-a'} for u in urls or (LLM, LLM2)])


def states(dm, name='llm'):
    return [(s.status, s.last_sec is not None) for s in dm.card_entry(name).pool.state]


# ── probes ───────────────────────────────────────────────────────────────────
def test_a_probe_gives_no_time_to_a_line_that_was_never_loaded(robot):
    dm, _ = robot(llm_card())
    pool = dm.card_entry('llm').pool
    pool.warm(0)
    pool.check(0), pool.check(1)
    assert states(dm) == [('ok', True), ('ok', False)]


def test_a_probe_after_a_failure_does_not_keep_the_failed_time(robot):
    dm, servers = robot(llm_card())
    pool = dm.card_entry('llm').pool
    servers.broken = {LLM}
    with pytest.raises(Exception):
        pool.warm(0)
    servers.broken = set()
    pool.check(0)
    assert states(dm)[0] == ('ok', False)


# ── the planner talks to Ollama itself ───────────────────────────────────────
def planner_backend(monkeypatch, fail=False):
    """embodiplan's ``LLMBackend`` as the SAGE backend hooks it: ``chat`` of a host and a model."""
    class LLMBackend:
        def __init__(self, host, model='chat-a'):
            self.host, self.model, self.provider, self.temperature = host, model, 'ollama', 0.0

        def chat(self, messages, temperature=None):
            if fail:
                raise ConnectionError('refused')
            return 'plan', 1, 1
    pyplanner_sage._observe_llm(types.SimpleNamespace(LLMBackend=LLMBackend))
    return LLMBackend


def test_a_planner_call_marks_the_line_it_used(robot, monkeypatch):
    dm, _ = robot(llm_card())
    planner_backend(monkeypatch)(LLM2).chat([])
    pool = dm.card_entry('llm').pool
    assert states(dm) == [('unknown', False), ('ok', True)] and pool.last_used == 1


def test_a_failed_planner_call_marks_the_line_down(robot, monkeypatch):
    dm, _ = robot(llm_card())
    with pytest.raises(ConnectionError):
        planner_backend(monkeypatch, fail=True)(LLM).chat([])
    assert states(dm)[0][0] == 'down' and dm.card_entry('llm').pool.last_used is None


def test_the_plan_card_is_marked_and_not_llm(robot, monkeypatch):
    dm, _ = robot(llm_card(), llm_card('plan', LLM))
    planner_backend(monkeypatch)(LLM).chat([])
    assert states(dm, 'plan') == [('ok', True)] and states(dm)[0] == ('unknown', False)


def test_a_model_that_is_not_the_cards_marks_nothing(robot, monkeypatch):
    dm, _ = robot(llm_card())
    planner_backend(monkeypatch)(LLM, model='other').chat([])
    assert states(dm)[0] == ('unknown', False)


def test_without_a_state_the_planner_call_is_only_made(monkeypatch):
    monkeypatch.setattr('robot_agent.state._CURRENT', None)
    assert planner_backend(monkeypatch)(LLM).chat([])[0] == 'plan'
