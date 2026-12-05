"""A run cancel or the Stop button cancels the robot's goals while the skill is still in flight (was D18: deferred).
The same through the planning loops: test_stop_at_once.py."""

import pytest

from robot_agent.core import run_control
from robot_agent.interact.run_manager import reset_manager


@pytest.fixture
def mgr():
    reset_manager()
    run_control._CANCEL.clear()
    yield run_control.manager()
    reset_manager()
    run_control._CANCEL.clear()


class Node:
    """The CustomNode surface run_control touches."""

    def __init__(self):
        self.cancels = 0

    def cancel_all(self):
        self.cancels += 1
        return {"cancelled": ["arm"]}

    def clear_cancel(self):
        pass


@pytest.fixture
def node(monkeypatch):
    n = Node()
    monkeypatch.setattr(run_control, "_node", lambda node=None: n)
    return n


@pytest.mark.parametrize("stop", [lambda mgr, run: mgr.cancel(run.run_id), lambda mgr, run: run_control.request_cancel()],
                         ids=["run cancel", "stop button"])
def test_a_stop_cancels_the_goals_inside_the_skill(mgr, node, stop):
    from robot_agent.core.planning.robot import run_skill
    run = mgr.start("bring the cup").run
    run_control.begin_run()                 # this thread is the run's executive
    seen = []

    class SR:
        def execute(self, skill, params, node_=None, log_fn=None):
            stop(mgr, run)
            seen.append(node.cancels)
            return {"isdone": True}
    run_skill(SR(), "pick", {}, None)
    assert seen == [1] and run.cancel_requested
