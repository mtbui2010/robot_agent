"""A choice question must offer choices. A site with no places cannot ground a destination: the word the person said is
kept and nothing is asked (no answer could ground either)."""
import types

import pytest

from robot_agent.core.planning import assist_loop
from robot_agent.core.planning.places import Places

TASK = "put the red block on the green tray"


def _ground(goal):
    host = object.__new__(assist_loop.AssistLoop)
    host.cfg, host._where_asked = {}, None
    host.options = types.SimpleNamespace(query=lambda name, *a, default=None: default,
                                         transform=lambda name, value, *a: value)
    host._remembered = lambda memory, name: None
    memory = types.SimpleNamespace(where=lambda name: None)
    return host._ground_goals([goal], Places({}), memory, TASK)


@pytest.mark.parametrize("goal", [
    {"type": "on", "object": "red block", "from": "", "to": "green tray"},
    {"type": "in", "object": "red block", "from": "blue tray", "to": "green tray"},
    {"type": "go", "object": "", "to": "green tray"},
])
def test_a_site_without_places_keeps_the_said_destination_and_asks_nothing(goal):
    goals, question = _ground(dict(goal))
    assert question is None
    assert goals[0]["to"] == "green tray"
