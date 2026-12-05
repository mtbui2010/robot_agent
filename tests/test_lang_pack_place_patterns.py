"""The room tail, the leading determiner and the speaker's place moved from code into the language pack: the compiled
regexes are the old ones byte for byte, and without pack data each check does nothing."""
import re

import pytest

from robot_agent.core.planning import langdata, persons, said_places
from robot_agent.core.planning.phases.ground import GroundPhase
from robot_agent.core.planning.places import Places

ENV = {"worktop@galley": {"aliases": ["worktop in the galley"]}, "bunk@kids room": {"aliases": ["bunk"]}}


@pytest.mark.parametrize("room", ["galley", "kids room", "a+b (2)"])
def test_room_tail_is_the_old_regex(room):
    assert langdata.rx("room_tail", room=room).pattern == rf"\s+(?:in|at|of)\s+(?:the\s+)?{re.escape(room)}$"


def test_determiner_and_speaker_place_are_the_old_regexes():
    assert langdata.rx("leading_determiner").pattern == r"^(?:the|a|an|my|your)\s+"
    assert langdata.rx("speaker_place").pattern == r"\b(?:at|on|by|near) (?:the )?([a-z ]+?)(?:[.,!?]|$)"


def test_the_checks_read_the_pack(monkeypatch):
    places, goal = Places(ENV), {}
    assert persons.is_speaker_word("the user")
    assert said_places._names_of(places, "worktop@galley", "worktop") == "worktop galley worktop"
    monkeypatch.setattr(persons, "speaker_key", lambda _places: None)
    assert GroundPhase()._ground_speaker(goal, "to", places, "bring it to me at the bunk.", None) is None
    assert goal == {"to": "bunk@kids room"}


def test_without_pack_data_each_check_does_nothing(monkeypatch):
    monkeypatch.setattr(langdata, "rx", lambda *a, **k: None)
    monkeypatch.setattr(persons, "speaker_key", lambda _places: None)
    places, goal = Places(ENV), {}
    assert not persons.is_speaker_word("the me") and persons.is_speaker_word("me")
    assert said_places._names_of(places, "worktop@galley", "worktop") == "worktop galley worktop in the galley"
    assert GroundPhase()._ground_speaker(goal, "to", places, "bring it to me at the bunk.", None) and goal == {}
