"""The two things the understand step reads besides goals: a stop, and what the person says NOT to do.

What: the fields of the understand output (``UNDERSTAND_SCHEMA`` in assist_loop takes them from here) and the actions a
prohibition may name. What the loop does with them is option ``user_commands``.
Why: the schema is the engine's, so a fine-tuned reader and every robot answer the same shape.
Off: not switchable; a reading with ``stop`` false and no prohibition changes nothing.
"""

from __future__ import annotations

# move = pick up / carry / put; touch = handle anything at all; other = cannot be compared with goals or steps
ACTIONS = ("move", "open", "close", "go", "say", "touch", "other")
FIELDS = ("said", "english", "action", "object", "place")

_ENTRY = {f: {"type": "string"} for f in FIELDS}
_ENTRY["action"] = {"type": "string", "enum": list(ACTIONS)}
PROPERTIES = {
    "stop": {"type": "boolean"},
    "prohibitions": {"type": "array", "items": {"type": "object", "properties": _ENTRY, "required": list(FIELDS)}},
}
