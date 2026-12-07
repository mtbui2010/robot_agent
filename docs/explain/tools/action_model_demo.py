"""Real run for docs/explain/31_action_model.md: one source of action rules (no ROS, server, LLM or network).

Usage (from the repo root):
    PYTHONPATH=.:tests python docs/explain/tools/action_model_demo.py
Each case prints a PREDICTION written from reading the code BEFORE the run, the RESULT and "match" / "DIFFERENT".
Nothing in the repo is changed: the "scratch" things (a pack dict, a scratch source tree, a patched function) live in
memory or in a temporary folder.
"""
import ast
import importlib.metadata
import pathlib
import sys
import tempfile
from unittest import mock

from robot_agent.core.pack import action_rules
from robot_agent.core.planning import action_model, action_roles
from robot_agent.core.planning.base import WorldState
from robot_agent.core.planning.plan_check import CheckRobot, check_plan
from robot_agent.core.planning.robot import RobotView
from robot_agent.core.planning.verify import symbolic_check
from robot_agent.core.skill_registry import SkillRegistry

ROOT = pathlib.Path(__file__).resolve().parents[3]                      # the repo root
sys.path.insert(0, str(ROOT / "tools"))                                 # tools/lint_arch.py (the layer linter)
sys.path.insert(0, str(ROOT / "tests" / "golden"))                      # the made-up line pack of the S26 goldens
import lint_arch                                                        # noqa: E402
from scenario_sets.s26_action_rules import LINE_PACK                    # noqa: E402

SCORE = []                                                              # (case, matched?) for the final count


def show(case, predicted, result):
    """Print one case: what we predicted, what happened, and whether they agree."""
    ok = predicted == result
    SCORE.append(ok)
    print(f"[{case}]\n  predicted: {predicted}\n  result:    {result}\n  -> {'match' if ok else 'DIFFERENT'}")


def embodiplan_importers():
    """Files of robot_agent/ that really import embodiplan (read from the syntax tree, comments do not count)."""
    out = []
    for path in sorted((ROOT / "robot_agent").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
            if any(n.split(".")[0] == "embodiplan" for n in names):
                out.append(str(path.relative_to(ROOT)))
                break
    return out


def plan_checker():
    """The plan checker on the made-up 'fakeline' robot (skills are only looked up, never run)."""
    view = RobotView.load("fakeline")
    registry = SkillRegistry(pathlib.Path(tempfile.mkdtemp()))
    for skill in view.manifest.skills:
        registry.register_internal(skill.name, "no.such.module")
    return view, CheckRobot(view=view, find_skill=registry.get, env={}, devices=frozenset())


def three_doors(step, plan_line, view_robot):
    """The same step asked at the three doors that judge it: the model, the step guard, the plan checker."""
    _view, robot = view_robot
    model = [v.code for v in action_model.check(step, WorldState()) if v.is_error]
    guard_ok, _why = symbolic_check(step, WorldState())
    plan = check_plan(plan_line, robot)
    return {"model": model, "guard_ok": guard_ok, "plan_ok": plan["ok"]}


def main():
    # 1. rule 3: who imports embodiplan -------------------------------------------------------------------------------
    show("1 files that import embodiplan",
         ["robot_agent/core/planning/action_model.py", "robot_agent/core/planning/backends/examples.py",
          "robot_agent/core/planning/backends/pyplanner_sage.py"], embodiplan_importers())

    # 2. the linter catches a fourth importer, in a scratch copy of a tree ---------------------------------------------
    scratch = pathlib.Path(tempfile.mkdtemp())
    deep = scratch / "robot_agent" / "core" / "deep"
    deep.mkdir(parents=True)
    for init in (scratch / "robot_agent", scratch / "robot_agent" / "core", deep):
        (init / "__init__.py").write_text("", encoding="utf-8")
    (deep / "x.py").write_text("import embodiplan\n", encoding="utf-8")
    found = lint_arch.check_layers(str(scratch), lint_arch.load_rules())
    show("2 lint_arch on a scratch tree with `import embodiplan` in core/deep/x.py",
         ["only_in: robot_agent/core/deep/x.py -> embodiplan"], sorted(k for k in found if k.startswith("only_in")))

    # 3. one step, three doors ------------------------------------------------------------------------------------------
    doors = plan_checker()
    show("3 `Pick cup` with an empty world, at the model, the step guard and the plan checker",
         {"model": ["no_find_before_pick"], "guard_ok": False, "plan_ok": False},
         three_doors({"action": "Pick", "object": "cup"}, "pick::cup", doors))

    # 4. change the source once, all doors follow -----------------------------------------------------------------------
    find = {"action": "Find", "object": "cup"}
    show("4a `Find cup` unpatched: every door accepts",
         {"model": [], "guard_ok": True, "plan_ok": True}, three_doors(find, "find::cup", doors))
    embodiplan_model = action_model._model()                            # the one module the facade reads
    original = embodiplan_model.check

    def banning_check(step, world, **kw):
        """embodiplan's check plus one invented rule: Find is banned (scratch, in memory only)."""
        extra = [embodiplan_model.Violation("demo_find_banned", "demo: Find is banned")] if step.get("action") == "Find" else []
        return original(step, world, **kw) + extra

    with mock.patch.object(embodiplan_model, "check", banning_check):
        show("4b the same call with one rule added in embodiplan.action_model.check",
             {"model": ["demo_find_banned"], "guard_ok": False, "plan_ok": False}, three_doors(find, "find::cup", doors))
    show("4c patch removed: back to accepting",
         {"model": [], "guard_ok": True, "plan_ok": True}, three_doors(find, "find::cup", doors))

    # 5. a declared action: the pack adds rules, no code changes ----------------------------------------------------------
    view, robot = doors
    fasten = {"action": "Fasten", "object": "bracket"}
    before = check_plan("fasten::bracket", robot)
    show("5a Fasten before the pack declares rules: the checker cannot judge it",
         (True, False, "no action rules for this skill; what the robot holds afterwards is unknown"),
         (before["ok"], before["checked"], before["unchecked"][0]["message"]))
    view.use_pack(LINE_PACK)                                            # LINE_PACK: Inspect adds inspected(?part), Fasten needs it
    rules = action_rules.of_robot(view)
    after = check_plan("fasten::bracket", robot)
    show("5b the same plan after the pack declares Fasten (pre: inspected(?part))",
         (False, True, "the precondition inspected(bracket) does not hold"),
         (after["ok"], after["checked"], after["problems"][0]["message"]))
    both = check_plan("inspect::bracket\nfasten::bracket", robot)
    show("5c Inspect first: its declared effect makes the fact true, Fasten passes",
         (True, True, []), (both["ok"], both["checked"], both["problems"]))
    codes = [v.code for v in action_model.check(fasten, WorldState(), rules=rules, actions=["Fasten"])]
    show("5d action_model.check of Fasten on an empty world (rules passed in)", ["pre_inspected"], codes)
    world = WorldState()
    inspect = {"action": "Inspect", "object": "bracket"}
    new_world = action_model.apply(inspect, world, rules=rules)       # without inplace=True, apply returns a COPY
    show("5e the ORIGINAL world.facts after apply(Inspect bracket)", {"inspected": {("bracket",)}}, world.facts)
    show("5e2 the returned copy's facts", {"inspected": {("bracket",)}}, new_world.facts)
    show("5f the rule set when the pack declares nothing is EMPTY (the old behaviour)",
         True, action_rules.of_pack(None) is action_rules.EMPTY)

    # 6. action roles ---------------------------------------------------------------------------------------------------
    planner = {"action_roles": {"put_down": "Place", "move": "MoveTo", "say": "Chant", "colour": "Red", "open": 7}}
    show("6a declared(): known roles with a non-empty string only",
         {"put_down": "Place", "move": "MoveTo", "say": "Chant"}, action_roles.declared(planner))
    show("6b action_for: declared and the robot has it / robot has no such action / not declared",
         ("Place", None, None),
         (action_roles.action_for(planner, "put_down", view.plan_actions),
          action_roles.action_for(planner, "say", view.plan_actions), action_roles.action_for(planner, "close")))

    # 7. versions -------------------------------------------------------------------------------------------------------
    show("7 the model's own version and the installed embodiplan",
         ("1.0", "0.2.8"), (action_model.ACTION_MODEL_VERSION, importlib.metadata.version("embodiplan")))

    print(f"\n{sum(SCORE)} of {len(SCORE)} predictions matched")


if __name__ == "__main__":
    main()
