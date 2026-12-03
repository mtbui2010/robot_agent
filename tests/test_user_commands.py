"""A stop cancels the run without a question; what the person says not to do is kept for the whole run: such a goal is dropped,
such a step is never planned past the gate or run, and the planner is told. Made-up English and Korean words only."""

import pytest
from fakes import FakeLLM, FakeRobot, ScriptedPlanner, run_task, steps

from robot_agent.core.planning.places import Places

SHELF, DRAWER, DESK, TABLE = "shelf@restroom", "drawer@kitchen", "desk@study room", "dining table@kitchen"
TASK = "take the mug from the desk to the dining table"                 # says both places: the loop has nothing to ask


def reading(*goals, stop=False, prohibitions=(), status="clear"):
    return {"status": status, "reason": "", "question": "", "stop": stop, "prohibitions": list(prohibitions),
            "goals": [{"type": t, "object": o, "from": f, "to": to} for t, o, f, to in goals]}


def ban(action, obj="", place="", english="do not do it", said="그러지 마"):
    return {"said": said, "english": english, "action": action, "object": obj, "place": place}


def run(make_assist, env, read, plan=(), task="please", **options):
    robot = FakeRobot(env, {"mug": DESK, "orange": TABLE})
    planner = ScriptedPlanner(list(plan))
    loop = make_assist(robot, FakeLLM(default=read), planner, **options)
    loop.cfg["goal_readback"] = False
    return run_task(loop, task), robot, planner, loop


def last(events):
    return [e for e in events if e["event"] == "done"][-1]


def moved(robot, *skills):
    """The calls of the skills that touch or move something."""
    return [c for c in robot.trace if any(s in str(c) for s in skills or ("pick", "place", "put_in", "open"))]


# ── stop ──────────────────────────────────────────────────────────────────
def test_a_stop_cancels_the_run_and_asks_nothing(make_assist, env):
    events, robot, planner, _loop = run(make_assist, env, reading(stop=True), task="never mind, leave it")
    assert last(events)["status"] == "aborted"
    assert not [e for e in events if e["event"] in ("clarify", "plan", "step_start")]
    assert robot.asked == [] and planner.calls == [] and moved(robot) == []


def test_a_stop_in_answer_to_a_question_cancels(make_assist, env):
    robot = FakeRobot(env, {"mug": DESK}, answers=["never mind"])
    llm = FakeLLM(reading(("on", "mug", "", "")), default=reading(stop=True))
    planner = ScriptedPlanner([])
    loop = make_assist(robot, llm, planner)
    events = run_task(loop, "put the mug away")
    assert last(events)["status"] == "aborted" and len(robot.asked) == 1 and planner.calls == []


def test_a_stop_that_also_asks_for_something_is_a_task(make_assist, env):
    read = reading(("on", "mug", "", DRAWER), stop=True)
    events, _robot, _planner, _loop = run(make_assist, env, read, plan=[[]], task="stop that, put the mug in the drawer")
    assert last(events)["status"] != "aborted"


# ── prohibitions ──────────────────────────────────────────────────────────
def test_only_a_prohibition_is_done_with_nothing_moved(make_assist, env):
    read = reading(prohibitions=[ban("move")])
    events, robot, planner, _loop = run(make_assist, env, read, task="do not move anything")
    done = last(events)
    assert done["status"] == "success" and done["prohibitions"][0]["action"] == "move"
    assert not [e for e in events if e["event"] == "clarify"] and planner.calls == [] and moved(robot) == []


def test_a_goal_against_a_prohibition_is_refused(make_assist, env):
    read = reading(("on", "mug", "", TABLE), prohibitions=[ban("move", "mug", english="do not move the mug")])
    events, robot, planner, _loop = run(make_assist, env, read)
    done = last(events)
    assert (done["status"], done["refusal"]) == ("refused", "prohibition")
    assert planner.calls == [] and moved(robot) == []


def test_a_prohibited_step_in_the_plan_is_never_run(make_assist, env):
    read = reading(("on", "mug", DESK, TABLE), prohibitions=[ban("open", place="drawer", english="do not open the drawer")])
    plan = steps(f"MoveTo {DRAWER}", f"Open {DRAWER}", f"MoveTo {DESK}", "Find mug", "Pick mug",
                 f"MoveTo {TABLE}", f"Place {TABLE}")
    events, robot, planner, _loop = run(make_assist, env, read, plan=plan, task=TASK)
    assert planner.calls and [e for e in events if e["event"] == "gate" and "not to" in str(e)]
    assert not [e for e in events if e["event"] == "step_start" and e["action"] == "Open"]
    assert not moved(robot, "open")


def test_the_planner_is_told(make_assist, env):
    read = reading(("on", "mug", DESK, TABLE), prohibitions=[ban("open", english="do not open anything")])
    seen = []

    class Reading(ScriptedPlanner):
        def generate_plan(self, task, obs, visible_objects):
            seen.append(obs)
            return super().generate_plan(task, obs, visible_objects)

    loop = make_assist(FakeRobot(env, {"mug": DESK}), FakeLLM(default=read), Reading([]))
    loop.cfg["goal_readback"] = False
    run_task(loop, TASK)
    assert seen and "do not open anything" in seen[0]


def test_an_unchecked_prohibition_is_said_and_kept(make_assist, env):
    read = reading(prohibitions=[ban("other", english="do not make noise")])
    events, _robot, _planner, _loop = run(make_assist, env, read, task="be quiet about it")
    assert any("cannot check" in i for e in events if e["event"] == "understand_check" for i in e["issues"])
    assert last(events)["prohibitions"][0]["english"] == "do not make noise"


def test_a_step_is_refused_by_what_it_does(env):
    from robot_agent.options.user_commands import goal_breaks, step_breaks
    places = Places(env)
    pick = {"action": "Pick", "object": "red cup"}
    assert step_breaks(pick, ban("move"), places, DESK, None)
    assert step_breaks(pick, ban("move", "cups"), places, DESK, None)
    assert not step_breaks(pick, ban("move", "mug"), places, DESK, None)
    assert step_breaks(pick, ban("move", place="desk"), places, DESK, None)
    assert not step_breaks(pick, ban("move", place="desk"), places, TABLE, None)
    assert step_breaks({"action": "Place", "object": TABLE}, ban("move", "mug"), places, TABLE, "mug")
    assert not step_breaks({"action": "Find", "object": "mug"}, ban("touch"), places, DESK, None)
    assert step_breaks({"action": "MoveTo", "object": DESK}, ban("go", place="desk"), places, TABLE, None)
    assert goal_breaks({"type": "on", "object": "mug", "from": "", "to": DESK}, ban("go", place="desk"), places)
    assert not goal_breaks({"type": "open", "object": DRAWER, "to": DRAWER}, ban("move"), places)


@pytest.mark.parametrize("field", ["stop", "prohibitions"])
def test_the_schema_and_prompt_ask_for_both(make_assist, env, field):
    llm = FakeLLM(default=reading(stop=True))
    loop = make_assist(FakeRobot(env, {}), llm, ScriptedPlanner([]))
    run_task(loop, "leave it")
    prompt, schema = llm.calls[0]
    assert f"- {field}:" in prompt
    assert field in schema["properties"] and field in schema["required"]


def test_a_step_against_a_prohibition_is_not_run_even_past_the_gate(make_assist, env, monkeypatch):
    read = reading(("on", "mug", DESK, TABLE), prohibitions=[ban("open", english="do not open anything")])
    plan = steps(f"MoveTo {DRAWER}", f"Open {DRAWER}", f"MoveTo {DESK}", "Find mug", "Pick mug", f"MoveTo {TABLE}",
                 f"Place {TABLE}")
    robot = FakeRobot(env, {"mug": DESK})
    loop = make_assist(robot, FakeLLM(default=read), ScriptedPlanner(plan))
    loop.cfg["goal_readback"] = False
    monkeypatch.setattr(loop, "_blocking", lambda *a: [])            # a gate that lets everything through
    events = run_task(loop, TASK)
    assert (last(events)["status"], last(events)["refusal"]) == ("refused", "prohibition")
    assert not moved(robot, "open")


def test_do_not_touch_anything_does_not_forbid_opening_what_was_asked(make_assist, env):
    read = reading(("open", DRAWER, "", ""), prohibitions=[ban("touch", english="do not touch anything")])
    events, _robot, _planner, _loop = run(make_assist, env, read, plan=steps(f"MoveTo {DRAWER}", f"Open {DRAWER}"),
                                          task="only open the drawer, touch nothing")
    assert last(events).get("refusal") != "prohibition"
    named = reading(("open", DRAWER, "", ""), prohibitions=[ban("touch", place=DRAWER, english="do not touch the drawer")])
    events, _robot, _planner, _loop = run(make_assist, env, named, task="open the drawer, do not touch the drawer")
    assert last(events)["refusal"] == "prohibition"
