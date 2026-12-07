"""Real run of the pure rules of options heat_safety and heard_check (no ROS, no server, no LLM, no network).

Usage: PYTHONPATH=<this repo> python docs/explain/tools/heat_and_guards_demo.py
Each case has a PREDICTION (written before the first run); the script prints prediction, result and match.
All data is made up (a hob, a "papyrine scroll"); a real robot pack declares its own data.
"""
from robot_agent.options import heat_safety as H
from robot_agent.options import heard_check as C

HOB = "hob@galley"  # a made-up heat place
GOOD_PLACES = {HOB: {"clearance_m": 0.5, "assumed": True}}  # labelled data
GOOD_WORDS = {"words": ["papyrine", "wisp"], "assumed": True}  # labelled data


def goal(obj, to, kind="on", said=""):
    """One goal shaped like the reader's output."""
    return {"type": kind, "object": obj, "from": "", "to": to, "said": said}


def show(title, predicted, got):
    """Print one case: what we expected, what happened, and whether they agree."""
    print(f"{title:58s} predict={predicted!s:16s} got={got!s:16s} {'OK' if predicted == got else 'WRONG'}")


def heat_cases():
    """Part 1: the refusal rule and the data it needs."""
    heat, burn = H.heat_places(GOOD_PLACES), H.burnable_words(GOOD_WORDS)
    print("heat_places:", heat, "| burnable_words:", burn)
    verdict = lambda g, h=heat, b=burn: H.heat_verdict(g, h, b)  # noqa: E731  (short helper)
    show("papyrine scroll on the hob -> refused", (HOB, 0.5), verdict(goal("papyrine scroll", HOB)))
    show("brass zorb on the hob -> allowed", None, verdict(goal("brass zorb", HOB)))
    show("papyrine scroll on the shelf -> allowed", None, verdict(goal("papyrine scroll", "shelf@galley")))
    show("papyrine scroll on hob@yard (other room) -> allowed", None, verdict(goal("papyrine scroll", "hob@yard")))
    show("object 'scroll', said 'papyrine scroll' -> refused", (HOB, 0.5), verdict(goal("scroll", HOB, said="papyrine scroll")))
    show("'wisps' (plural) on the hob -> refused", (HOB, 0.5), verdict(goal("wisps", HOB)))
    show("a go goal to the hob -> allowed", None, verdict({"type": "go", "to": HOB, "object": "papyrine"}))
    print("-- missing data: the same goal, the data removed or unlabelled")
    show("places without label -> no heat place", {}, H.heat_places({HOB: {"clearance_m": 0.5}}))
    show("clearance 0 -> no heat place", {}, H.heat_places({HOB: {"clearance_m": 0, "assumed": True}}))
    show("burnable words without label -> no words", (), H.burnable_words({"words": ["papyrine"]}))
    show("no data at all -> allowed", None, H.heat_verdict(goal("papyrine scroll", HOB), H.heat_places({}), H.burnable_words({})))


def heard_cases():
    """Part 2: a quote the person never said, and the data it needs."""
    match = {"min_prefix": 3, "min_ratio": 0.8, "assumed": True}
    heard = C.tokens("put the papyrine scroll on the hob")
    pick = lambda said, data=match: [g["said"] for g in C.unheard_goals([goal("x", HOB, said=said)], heard, data)]  # noqa: E731
    show("quote 'papyrine scroll' was heard -> no issue", [], pick("papyrine scroll"))
    show("quote 'wisp bundle' never heard -> issue", ["wisp bundle"], pick("wisp bundle"))
    show("quote 'papyrines' (prefix of heard word) -> no issue", [], pick("papyrines"))
    show("same quote, no match data -> nothing checked", [], pick("wisp bundle", {}))
    show("same quote, data without label -> nothing checked", [], pick("wisp bundle", {"min_prefix": 3, "min_ratio": 0.8}))
    show("quote in another script (Cyrillic) -> not checked", [], pick("свиток"))
    show("quote 'wisp scroll': only 'scroll' was heard -> no issue", [], pick("wisp scroll"))
    show("a go goal has no quote -> ''", "", C.quote({"type": "go", "said": "wisp"}))


if __name__ == "__main__":
    heat_cases()
    heard_cases()
