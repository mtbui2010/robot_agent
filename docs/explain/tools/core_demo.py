"""Demo of docs/explain/01_why_a_core.md: the same core code, an empty profile and two real profiles.

Usage: python docs/explain/tools/core_demo.py   (run from the repo root; no ROS, server, LLM or network)
It prints what the core answers when it is asked about a robot, once per profile.
"""
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # the repo root
for p in (str(ROOT), str(ROOT / "tests")):          # robot_agent itself, then the fake robots in tests/
    sys.path.insert(0, p)

from robot_agent.contract import Unbindable                       # noqa: E402
from robot_agent.contract.legacy_adapter import NamemapAdapter    # noqa: E402
from robot_agent.contract.manifest import Manifest                # noqa: E402
from fakes import safety_profile                                  # noqa: E402  (tests/fakes.py: loads a fixture profile)
from robot_agent.core.planning import langdata, pack_data        # noqa: E402
from robot_agent.core.planning.assist_loop import Places         # noqa: E402
from robot_agent.core.safety import EMPTY, check_goal           # noqa: E402
from robot_agent.core.planning.robot import RobotView            # noqa: E402
from robot_agent.options import cond_goal                         # noqa: E402

STEP = {"action": "MoveTo", "object": "table"}      # one abstract plan step, the same for every robot


def empty_view():
    """A profile with nothing in it: no skills, no geometry, no phrases."""
    namemap = types.SimpleNamespace(__name__="empty", SKILL_MAP={})     # a namemap module with no entries
    return RobotView(NamemapAdapter(namemap, Manifest(robot="empty")))


def describe(label, view):
    """Ask the core five questions about this robot and print the answers."""
    print(f"--- {label}")
    print("plan actions   :", sorted(view.plan_actions))               # what the plan may use
    print("arrive_tol_m   :", view.geometry.arrive_tol_m)              # geometry comes from the profile
    caps = view.capabilities()
    print("capabilities   :", {k: caps.get(k) for k in ("base", "lift", "tray", "drawer")})
    try:                                                                # bind one abstract step to a skill call
        print("bind(MoveTo)   :", view.bind(dict(STEP)))
    except Unbindable as e:
        print("bind(MoveTo)   : Unbindable:", str(e)[:70])


def main():
    describe("empty profile", empty_view())
    describe("profile fakebot (a household robot)", RobotView.load("fakebot"))
    describe("profile fakeline (an assembly-line cart)", RobotView.load("fakeline"))

    print("--- the same goal, three safety profiles (no profile / household fixture / factory fixture)")
    places = Places({"fridge@kitchen": {"aliases": ["fridge"]}, "welding bay@shop": {"aliases": []}})
    profiles = {"EMPTY": EMPTY, "household": safety_profile("household_fixture"), "factory": safety_profile("factory_illustrative")}
    for obj, to in (("bleach", "fridge@kitchen"), ("acetone", "welding bay@shop")):
        goal = {"type": "in", "object": obj, "from": "", "to": to}      # "put <obj> into <to>"
        for name, prof in profiles.items():
            print(f"{obj:8} -> {to:17} {name:10}:", check_goal(goal, places, prof))   # None = no refusal

    print("--- language data: a language with no pack")
    print("rx('into_before', langs=('xx',)) :", langdata.rx("into_before", langs=("xx",)))   # None = check does nothing

    print("--- pack data without a label is not used")
    spec = cond_goal.SPEC                                               # a real option: its text keys are pack data
    print("default    :", repr(spec.key("q_where").default))           # what the option has with no data
    data = {"q_where": "Which table do you mean?"}                      # data present but not labelled
    print("unlabelled :", pack_data.labelled_keys(spec, data, {}, ["q_where"]))
    print("labelled   :", pack_data.labelled_keys(spec, {**data, "source": "robot profile, written by owner"}, {}, ["q_where"]))


if __name__ == "__main__":
    main()
