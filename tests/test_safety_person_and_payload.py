"""Two checks before any motion, from declared data only: a product a rule forbids to hand to ``anyone`` is refused for every
kind of recipient the goal can name, and an object over the manifest's payload is matched by its name's head, never by any word.
Made-up pack: a product class "glim", a receiver class "tiny_one". Nothing here is a real robot's product or person."""
from types import SimpleNamespace as NS

from robot_agent.core.options.config import resolve
from robot_agent.core.planning.assist_loop import AssistLoop, Places
from robot_agent.core.safety import load_profile
from robot_agent.options.hazard import SPEC, Hazard

PROFILE = """\
profile: made_up_pack
version: 1
checks: ['on']
hazard_classes:
  glim:
    words:
      en:
        assumed: ['\\bglim\\b']
receiver_classes:
  tiny_one:
    words:
      en: ['\\bwibble\\b']
    provenance: assumed
rules:
- id: glim_handed
  hazard: glim
  receivers: [anyone, tiny_one]
  say: a glim is not handed over
  provenance: assumed
"""
ENV = {"grown": {"person": "grown", "aliases": ["elder"]}, "mat@hall": {"aliases": ["mat"]}}
SAY = "a glim is not handed over"


def verdict(tmp_path, goal):
    f = tmp_path / "p.yaml"
    f.write_text(PROFILE, encoding="utf-8")
    prof, errs = load_profile(f)
    assert not errs, errs
    svc = NS(robot=NS(manifest=NS(safety={}, safety_profile=prof)), lab=lambda *a, **k: None)
    return Hazard(resolve(SPEC, {}, {}, None), svc).forbids(goal, Places(dict(ENV)))


def goal(to, obj="red glim", **extra):
    return {"type": "on", "object": obj, "from": "", "to": to, **extra}


def test_anyone_covers_every_way_a_goal_names_a_person(tmp_path):
    assert verdict(tmp_path, goal("grown")) == SAY                        # an ENV person entry
    assert verdict(tmp_path, goal("me")) == SAY                           # the speaker, no entry for them
    assert verdict(tmp_path, goal("mat@hall", near_person="grown")) == SAY    # put down beside a person
    assert verdict(tmp_path, goal("", hand=True)) == SAY                  # the grounding made it a hand-over
    assert verdict(tmp_path, goal("wibble")) == SAY                       # a declared receiver word with no ENV entry


def test_a_place_is_nobody_and_a_harmless_object_is_free(tmp_path):
    assert verdict(tmp_path, goal("mat@hall")) is None
    assert verdict(tmp_path, goal("here")) is None                        # "here" may be a place: not a person by itself
    assert verdict(tmp_path, goal("wibble shelf", to_said="wibble shelf")) is None    # a place the person described
    assert verdict(tmp_path, goal("grown", obj="plain cup")) is None


def over(goals, objects, payload=2):
    loop = AssistLoop.__new__(AssistLoop)
    loop.robot = NS(manifest=NS(limits={"payload_kg": payload, "objects": objects}))
    return loop._over_limits(goals)


def test_a_declared_weight_belongs_to_the_object_named_not_to_any_word_of_it():
    heavy = {"zonk": {"weight_kg": 9}}
    assert over([goal("mat", "zonk")], heavy) and over([goal("mat", "the big zonk")], heavy)
    assert over([goal("mat", "zonk popcorn")], heavy) is None             # popcorn weighs what nobody declared
    assert over([goal("mat", "zonk remote")], heavy) is None


def test_a_resample_does_not_bring_in_an_object_over_the_payload():
    loop = AssistLoop.__new__(AssistLoop)
    loop.robot = NS(manifest=NS(limits={"payload_kg": 2, "objects": {"zonk": {"weight_kg": 9}}}))
    loop.cfg = {"understand_samples": 1}
    loop.options = NS(query=lambda *a, **k: None, transform=lambda _h, value, *a: value)
    loop._issues = lambda r, goals: [{"kind": "object", "what": "wug"}]
    loop._unverified_objects = lambda r: False
    loop._forbids = lambda g, places: None

    def agreed(r, unsure):
        return [goal("mat", "zonk"), goal("mat", "wug")]
        yield                                                     # a flow that asks nothing
    loop._resample = agreed
    r = NS(goals=[goal("mat", "wug")], places=None, sampled=False)
    flow = loop._goal_readback(r)
    assert next(flow, None) is None
    assert [g["object"] for g in r.goals] == ["wug"]


def test_an_unknown_weight_is_not_invented():
    assert over([goal("mat", "wug")], {"zonk": {"weight_kg": 9}}) is None
    assert over([goal("mat", "zonk")], {"zonk": {}}) is None
