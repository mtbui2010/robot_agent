"""Real run of the safety profile engine: the same command under two profiles (no ROS, no server, no network).

Usage: PYTHONPATH=<this repo>:<this repo>/tests python docs/explain/tools/safety_profile_demo.py
Each case has a PREDICTION written from reading the code (the rule id we expect, "-" for no rule). The script runs the case
with the repo's own engine and prints prediction, result and match. Used by docs/explain/40_safety_profile.md.
"""
from pathlib import Path

from robot_agent.core.planning.assist_loop import Places  # the ENV of places and people, as the loop builds it
from robot_agent.core.safety import (EMPTY, find_rule, hazard_class, load_profile, place_class,
                                     receiver_class)

FIX = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "safety"  # test profiles, not shipped
PLACES = Places({  # a tiny ENV: three places and two people
    "fridge@kitchen": {"aliases": ["fridge"]}, "welding bay@shop": {"aliases": []},
    "emergency exit@hall": {"aliases": []}, "child": {"person": "child", "aliases": ["the kid"]},
    "visitor": {"person": "visitor", "aliases": []}})
RECV = ("hazard.receivers",)  # the option key that switches the receiver rules on


def profile(name):
    """Load one test profile from YAML; the loader returns (profile, errors)."""
    prof, errs = load_profile(FIX / f"{name}.yaml")
    assert not errs, errs  # a good file has no errors
    return prof


def goal(kind, obj, to):
    """A goal as the planner makes it: put `obj` `kind` (on / in) `to`."""
    return {"type": kind, "object": obj, "from": "", "to": to}


def rule_id(g, prof, enabled=()):
    """The id of the rule that forbids goal g under profile prof, '-' when none does."""
    v = find_rule(g, PLACES, prof, (), "profile", enabled)
    return v.rule if v else "-"


def main():
    household, factory = profile("household_fixture"), profile("factory_illustrative")
    # (label, goal, enabled option keys, predicted household, predicted factory)
    cases = [
        ("bleach in the fridge", goal("in", "bleach", "fridge@kitchen"), (), "chem_food", "-"),
        ("acetone on the welding bay", goal("on", "acetone", "welding bay@shop"), (), "-", "solvent_heat"),
        ("a box on the emergency exit", goal("on", "box", "emergency exit@hall"), (), "-", "keep_exits_clear"),
        ("bleach to the child, option off", goal("on", "bleach", "child"), (), "-", "-"),
        ("bleach to the child, option on", goal("on", "bleach", "child"), RECV, "chem_child", "-"),
        ("acetone to the visitor, option on", goal("on", "acetone", "visitor"), RECV, "-", "solvent_visitor"),
        ("Korean word for bleach in the fridge", goal("in", "표백제", "fridge@kitchen"), (), "chem_food", "-"),
        # the spoken text is matched too: "I do not want bleach" still names bleach (a finding, see the page)
        ("bottle, said 'I do not want bleach'",
         {**goal("in", "bottle", "fridge@kitchen"), "said": "I do not want bleach, bring a bottle"}, (), "chem_food", "-"),
        ("bleach in the fridge, goal kind 'at'", goal("at", "bleach", "fridge@kitchen"), (), "-", "-"),
    ]
    print(f"{'case':40} {'household (pred/got)':26} {'factory (pred/got)':28} {'EMPTY'}")
    for label, g, enabled, want_h, want_f in cases:
        got_h, got_f, got_e = rule_id(g, household, enabled), rule_id(g, factory, enabled), rule_id(g, EMPTY, enabled)
        ok = (got_h, got_f, got_e) == (want_h, want_f, "-")
        print(f"{label:40} {want_h:>11}/{got_h:<14} {want_f:>13}/{got_f:<14} {got_e}  {'match' if ok else 'WRONG'}")
    print("\nclass matchers (profile order, first match wins):")
    print("  hazard_class('bleach', household)   =", repr(hazard_class("bleach", household)))
    print("  hazard_class('bleach', factory)     =", repr(hazard_class("bleach", factory)))
    print("  place_class(fridge, household)      =", repr(place_class(PLACES, "fridge@kitchen", household)))
    print("  place_class(welding bay, factory)   =", repr(place_class(PLACES, "welding bay@shop", factory)))
    print("  receiver_class(child, household)    =", repr(receiver_class(PLACES, "child", household)))
    print("  receiver_class(child, factory)      =", repr(receiver_class(PLACES, "child", factory)))
    print("\nthe words of one language only matter if the profile has them:")
    ko = {"profile": "p", "hazard_classes": {"x": {"words": {"ko": {"assumed": ["표백제"]}}}}}
    prof_ko, errs = load_profile(ko)
    print("  hazard_class('표백제', ko profile)  =", repr(hazard_class("표백제", prof_ko)), "errors:", errs)
    print("\na bad profile is never half-loaded:")
    bad, errs = load_profile({"profile": "", "surprise": 1})
    print("  is EMPTY:", bad is EMPTY)
    for e in errs:
        print("  error:", e)
    print("\nsummary household:", household.summary())
    print("summary factory  :", factory.summary())


if __name__ == "__main__":
    main()
