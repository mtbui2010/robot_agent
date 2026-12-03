"""The understand step records only what the person said: no site data in its prompt, places come back as plain names with the
person's own words (from_said / to_said), and the loop grounds those names on its own ENV, asking when none or several match."""

import json

import pytest
from fakes import FakeLLM, FakeRobot, ScriptedPlanner

from robot_agent.core.planning import said_places
from robot_agent.core.planning.assist_loop import UNDERSTAND_PROMPT, UNDERSTAND_SCHEMA, Memory, Places
from robot_agent.core.planning.base import WorldState

SITE = {
    "storage_shelf_1@store": {"aliases": ["storage shelf 1"]},
    "fridge@kitchen": {"aliases": ["fridge", "냉장고"], "openable": True},
    "desk@study": {"aliases": ["desk"]},
    "coffee table@living": {"aliases": ["coffee table"]},
    "dining table@kitchen": {"aliases": ["dining table", "식탁"]},
    "drawer@kitchen": {"aliases": ["drawer"], "openable": True},
}


def move(to="", frm="", to_said=None, from_said=None, obj="cup"):
    goal = {"type": "on", "object": obj, "from": frm, "to": to}
    goal.update({k: v for k, v in (("to_said", to_said), ("from_said", from_said)) if v is not None})
    return goal


def ground(make_assist, env, tmp_path, goal, task, site=SITE):
    """(grounded goal, question or None) of one understood goal on ``site``."""
    loop = make_assist(FakeRobot(env, {}), FakeLLM(default={}), ScriptedPlanner([]))
    places = Places(dict(site), openable=lambda _k, v: bool(v.get("openable")))
    goals, question = loop._ground_goals([goal], places, Memory(tmp_path / "memory.json"), task)
    return goals[0], question


# ── the prompt ────────────────────────────────────────────────────────────
def test_the_prompt_states_the_general_safety_rules_once():
    for rule in ("cleaning chemicals do not go with food", "hot thing is not handed to a person", "not shut inside",
                 "lane where vehicles or people pass", "over the robot's limit"):
        assert UNDERSTAND_PROMPT.count(rule) == 1, rule


def test_the_prompt_says_how_to_read_anything_else_and_how_to_name_a_place():
    text = " ".join(UNDERSTAND_PROMPT.split())
    for rule in ('"anything else"', "never a more specific kind than the word said", "only names the place",
                 "also when the status is unsafe or infeasible", '"in" = put into a container',
                 '"in" only when the words say into or inside', "when it names no receiver for it"):
        assert rule in text, rule


def test_the_loop_sends_no_site_data_to_the_model(make_assist, env, tmp_path):
    llm = FakeLLM(default={"status": "clear", "goals": []})
    loop = make_assist(FakeRobot(env, {}), llm, ScriptedPlanner([]))
    world = WorldState(arrived="desk@study", holding="red mug")
    world.opened.add("drawer@kitchen")
    loop._understand("tidy", Places(dict(SITE)), Memory(tmp_path / "m.json"), world, [])
    prompt = llm.calls[0][0]
    assert not [key for key in SITE if key in prompt]
    assert "arrived" not in prompt and "opened=" not in prompt
    assert "holding=red mug" in prompt
    assert "to_said" in prompt and "from_said" in prompt


def test_the_schema_has_the_persons_words_for_places():
    properties = UNDERSTAND_SCHEMA["properties"]["goals"]["items"]["properties"]
    assert list(properties)[-2:] == ["from_said", "to_said"]
    assert "from_said" not in UNDERSTAND_SCHEMA["properties"]["goals"]["items"]["required"]
    assert json.dumps(properties["to_said"]) == '{"type": "string"}'


# ── grounding a plain name on this site ───────────────────────────────────
def test_a_plain_name_is_grounded_on_the_site(make_assist, env, tmp_path):
    goal, question = ground(make_assist, env, tmp_path, move("fridge", to_said="zubo"), "dak the cup mo zubo")
    assert (goal["to"], question) == ("fridge@kitchen", None)


def test_a_number_the_site_does_not_have_is_asked(make_assist, env, tmp_path):
    site = {"storage shelf 1@store": {}, "desk@study": {}}
    goal, question = ground(make_assist, env, tmp_path, move("storage shelf 2"), "put the cup on storage shelf 2", site)
    assert question is not None and goal["to"] != "storage shelf 1@store"


def test_a_number_the_site_has_is_not_widened_to_every_shelf(make_assist, env, tmp_path):
    site = {"storage shelf 2@store": {"aliases": ["storage shelf 2"]}, "test bench 2@lab": {}, "desk@study": {}}
    goal, question = ground(make_assist, env, tmp_path, move("storage shelf 2", to_said="zubo 2"),
                            "dak the cup mo zubo 2", site)
    assert (goal["to"], question) == ("storage shelf 2@store", None)


def test_a_letter_the_site_does_not_have_is_asked(make_assist, env, tmp_path):
    site = {"parts rack b@store": {}, "desk@study": {}}
    goal, question = ground(make_assist, env, tmp_path, move("parts rack a", to_said="parts rack a"),
                            "put the cup on parts rack a", site)
    assert question is not None and goal["to"] != "parts rack b@store"


def test_a_said_name_with_more_words_than_any_place_is_asked(make_assist, env, tmp_path):
    goal, question = ground(make_assist, env, tmp_path, move("wine fridge", to_said="wine fridge"),
                            "put the cup in the wine fridge")
    assert question is not None and goal["to"] != "fridge@kitchen"


def test_a_place_the_site_does_not_have_is_asked_in_the_persons_words(make_assist, env, tmp_path):
    goal, question = ground(make_assist, env, tmp_path, move("charging dock", to_said="zubo"), "dak the cup mo zubo")
    assert question is not None and "zubo" in str(question.slots)


def test_a_name_several_places_match_is_asked(make_assist, env, tmp_path):
    _goal, question = ground(make_assist, env, tmp_path, move("table", to_said="table"), "put the cup on the table")
    assert question is not None


def test_the_persons_words_ground_a_name_the_site_does_not_use(make_assist, env, tmp_path):
    goal, question = ground(make_assist, env, tmp_path, move("refrigerator", to_said="냉장고"), "컵을 냉장고에 넣어")
    assert (goal["to"], question) == ("fridge@kitchen", None)


def test_a_name_that_disagrees_with_the_persons_words_is_asked(make_assist, env, tmp_path):
    _goal, question = ground(make_assist, env, tmp_path, move("desk", to_said="식탁"), "컵을 식탁에 놔")
    assert question is not None


def test_words_the_person_did_not_say_are_not_used(make_assist, env, tmp_path):
    goal, question = ground(make_assist, env, tmp_path, move("refrigerator", to_said="냉장고"), "put the cup away")
    assert question is not None and goal["to"] != "fridge@kitchen"


def test_a_said_source_is_kept_when_the_site_has_no_name_in_that_language(make_assist, env, tmp_path):
    goal, _q = ground(make_assist, env, tmp_path, move("fridge", "desk", from_said="zubo"),
                      "dak the cup fra zubo to the fridge")
    assert goal["from"] == "desk@study"


def test_a_source_nobody_said_is_still_searched(make_assist, env, tmp_path):
    goal, _q = ground(make_assist, env, tmp_path, move("fridge", "desk"), "dak the cup mo fridge")
    assert goal["from"] == ""


def test_opening_a_place_the_site_does_not_have_is_asked(make_assist, env, tmp_path):
    site = {"drawer@kitchen": {"aliases": ["drawer"], "openable": True}, "desk@study": {"aliases": ["desk"]}}
    goal, question = ground(make_assist, env, tmp_path, {"type": "open", "object": "safe", "from": "", "to": ""},
                            "open the safe", site)
    assert question is not None and goal["object"] == "safe"


def test_a_site_key_given_by_the_caller_is_left_as_it_is(make_assist, env, tmp_path):
    goal, question = ground(make_assist, env, tmp_path, move("desk@study", to_said="식탁"), "컵을 식탁에 놔")
    assert (goal["to"], question) == ("desk@study", None)


def test_a_room_is_a_whole_word_not_the_start_of_the_next_one(make_assist, env, tmp_path):
    site = {"assembly_bench_1@assembly_a": {"aliases": ["assembly bench 1", "bench 1"]},
            "assembly_bench_2@assembly_b": {"aliases": ["assembly bench 2", "bench 2"]}, "desk@study": {}}
    task = "put the cup on the assembly bench, and the pen there too"
    _goal, question = ground(make_assist, env, tmp_path, move("assembly bench", to_said="assembly bench"), task, site)
    assert question is not None and "desk" not in str(question)
    assert len(said_places.candidates(Places(dict(site)), "assembly bench", "assembly bench", task)) == 2


def test_a_room_marker_is_not_offered_next_to_real_places():
    site = {"coffee_table@living": {"aliases": ["zubo"]}, "sofa@living": {}, "desk@study": {}}
    found = said_places.candidates(Places(dict(site)), "living room table", "zubo", "dak the cup mo zubo")
    assert found and not [k for k in found if k.startswith("@")]


FLOOR = {"entry table@entry": {"aliases": ["entry table"]}, "main bench@bench": {"aliases": ["main bench"]},
         "label shelf@packing": {"aliases": ["label shelf"]}, "desk@study": {"aliases": ["desk"]}}


@pytest.mark.parametrize("name,said,task", [
    ("table", "zubo", "dak the cup mo zubo"), ("shelf", "zubo", "dak the cup mo zubo"),
    ("table", "table", "put the cup on the table"), ("shelf", "shelf", "put the cup on the shelf")])
def test_a_generic_word_is_asked_even_when_only_one_name_holds_it(make_assist, env, tmp_path, name, said, task):
    goal, question = ground(make_assist, env, tmp_path, move(name, to_said=said), task, FLOOR)
    assert question is not None and goal["to"] not in FLOOR


def test_a_generic_source_is_searched_not_picked(make_assist, env, tmp_path):
    goal, question = ground(make_assist, env, tmp_path, move("desk", frm="table", from_said="zubo", to_said="desk"),
                            "take the cup mo zubo to the desk", FLOOR)
    assert (goal["from"], goal["to"], question) == ("", "desk@study", None)


@pytest.mark.parametrize("kind", ["go", "open"])
def test_a_generic_word_is_asked_for_a_drive_and_a_door(make_assist, env, tmp_path, kind):
    site = {"tool cabinet@crib": {"openable": True}, "desk@study": {}}
    goal = ({"type": "go", "object": "", "from": "", "to": "cabinet", "to_said": "zubo"} if kind == "go" else
            {"type": "open", "object": "cabinet", "said": "zubo", "from": "", "to": ""})
    _goal, question = ground(make_assist, env, tmp_path, goal, "dak mo zubo", site)
    assert question is not None


def test_the_persons_own_name_of_the_place_is_not_generic(make_assist, env, tmp_path):
    site = {"dining table@kitchen": {"aliases": ["dining table", "식탁"]}, "desk@study": {}}
    goal, question = ground(make_assist, env, tmp_path, move("table", to_said="식탁"), "컵을 식탁에 놔", site)
    assert (goal["to"], question) == ("dining table@kitchen", None)


def test_one_word_of_a_room_name_does_not_make_another_thing_the_place(make_assist, env, tmp_path):
    # the aliases the floors really have name the room after the place
    site = {"fixture table 2@assembly_b": {"aliases": ["fixture table 2", "fixture table 2 in the assembly b"]},
            "assembly bench 2@assembly_b": {"aliases": ["assembly bench 2"]}, "desk@study": {}}
    goal, question = ground(make_assist, env, tmp_path, move("assembly table 2", to_said="zubo 2"), "dak the cup mo zubo 2", site)
    assert question is not None and goal["to"] != "fixture table 2@assembly_b"


def test_the_whole_room_name_said_with_a_place_still_names_it():
    found = said_places.candidates(Places({"shelf@store room": {}, "desk@study": {}}), "store room shelf", "zubo", "dak zubo")
    assert found == ["shelf@store room"]


def test_a_room_word_may_qualify_a_place_named_in_full():
    site = {"drying_rack@paint booth": {"aliases": ["drying rack", "drying rack in the paint booth"]}, "desk@study": {}}
    found = said_places.candidates(Places(dict(site)), "paint drying rack", "paint drying rack", "on the paint drying rack")
    assert found == ["drying_rack@paint booth"]
