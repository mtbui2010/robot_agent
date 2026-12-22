"""Option ``understand_notes`` (default OFF): extra reading rules, given as data, are put into the understand prompt before ``Task:``.
Made-up rules; nothing here is a real robot's text."""
from fakes import FakeLLM, FakeRobot, ScriptedPlanner, run_task
from robot_agent.core.options import REGISTRY
from robot_agent.core.planning.assist_loop import ASSIST_OPTIONS

NOTES = "More rules:\n- write {braces} as they are.\n"
UND = {"status": "clear", "reason": "", "question": "",
       "goals": [{"type": "on", "object": "mug", "from": "counter", "to": "dining table"}]}


def prompts(make_assist, env, **options):
    """Every prompt the reader saw in one run of the same request."""
    llm = FakeLLM(default=UND)
    loop = make_assist(FakeRobot(env, {"mug": "counter@kitchen"}), llm, ScriptedPlanner([]), detector_miss_rate=0, **options)
    run_task(loop, "Put the mug on the dining table.", max_events=3000)
    return [p for p, _ in llm.calls]


def test_the_option_is_registered_off_and_off_changes_no_prompt(make_assist, env):
    assert "understand_notes" in ASSIST_OPTIONS
    assert REGISTRY.get("understand_notes").key("enabled").default is False
    base = prompts(make_assist, env)
    assert prompts(make_assist, env, understand_notes_text=NOTES) == base            # a text alone does nothing
    assert prompts(make_assist, env, understand_notes="1") == base                   # no text: nothing to add


def test_on_the_rules_stand_right_before_the_first_task_line(make_assist, env):
    base = prompts(make_assist, env)[0]
    got = prompts(make_assist, env, understand_notes="1", understand_notes_text=NOTES)[0]
    # the same insertion the fine-tune data was built with
    assert got == base.replace("\nTask: ", "\n" + NOTES.strip() + "\n\nTask: ", 1)
    assert got != base
