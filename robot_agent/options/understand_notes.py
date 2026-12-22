"""Option ``understand_notes`` (default off): extra reading rules, given as data, go into the understand prompt before ``Task:``.

Use it to read requests with a model that was fine-tuned with such rules in its prompt, or to compare models under the same
rules. The text is data (run option, environment or the robot's manifest); no text = the prompt is unchanged.
Hook: ``on_understand_prompt``. Keys: ``enabled`` (legacy ``understand_notes``), ``text`` (legacy ``understand_notes_text``).
"""

from __future__ import annotations

from robot_agent.core.options import Key, Option, OptionSpec, register

SPEC = OptionSpec(
    name="understand_notes",
    keys=(Key("enabled", "bool", False, aliases=("understand_notes",)),
          Key("text", "str", "", aliases=("understand_notes_text",))),
    hooks=("on_understand_prompt",),
    order=90,                                   # after options that add their own lines, so the rules stay next to the task
    enabled="enabled",
    doc="Extra reading rules (data) added to the understand prompt before the task line.",
)

_MARK = "\nTask: {task}"


class UnderstandNotes(Option):
    def on_understand_prompt(self, text):
        """The prompt template with the rules before ``Task:`` (braces escaped: the template is formatted next)."""
        rules = str(self.cfg["text"] or "").strip()
        if not rules or _MARK not in text:
            return None
        return text.replace(_MARK, "\n" + rules.replace("{", "{{").replace("}", "}}") + "\n" + _MARK, 1)


register(SPEC, UnderstandNotes)
