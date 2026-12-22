# Model steps and the planner `steps`

## A step a learned policy performs

A plan step `verb::object.part` (`open::drawer.top`) runs the skill and the trained prompt that the robot
declares in its `VLA_CONFIGS` config group (`robot_agent/core/model_steps.py`):

| key of a group | meaning |
|---|---|
| `skill` | the registered skill that runs the model; it gets `inputs` = the row's prompt |
| `prepare` | optional skill that moves to a start pose (`model_group`, `model_start`; `check_only=True` answers `needed`) |
| `start_pose` | one pose dict or a list; each has a `name` a row can point at |
| `table` | rows `{action, object, part?, prompt, start?, done?}` |

* `start`: the pose is passed to the skill as `start_pose`; `done: stop`: the skill gets `require_done=True`
  (reaching the time limit is a failure).
* A registered skill with the same name as an action wins. The free form `<skill>::<prompt>` is unchanged.
* A combination without a row is refused with the supported list; nothing is guessed.
* A failed or refused model step (or its preparation) stops the plan: nothing after it runs, no clean-up
  motion, no replan, and a `!` flag does not skip it. A structured run ends with a `stopped` event with
  `ask: true` that names the step and the reason.
* The preparation step is added to the visible plan when the step is reached, in structured runs, plan
  skills and the planner `steps`. The other planners add none: the model skill then refuses by itself.

## Planner `steps`

`planner: "steps"` (or `ROBOT_AGENT_PLANNER=steps`): one model call turns the sentence, in any language, into
steps; `core/planning/step_request.py` checks them and runs the plan like a structured run.

* Every object, part and place comes with the words that say it. A part or place whose words are not in the
  sentence is dropped; then the table or the user decides. An unknown or ambiguous place is asked.
* It does not use the household safety judgement of the assistant loop's understand step.
* Its own questions are English; a model's question is in the user's language.
* The closing event of a question or refusal: `done`, `success: false`, `status: question | refused`.
