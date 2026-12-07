"""What is wrong with the cards a robot must have (docs/ai_cards.md "Mandatory card"): said at start and in ``/ai/cards``."""
from __future__ import annotations

from typing import Any, List


def _names_a_model(line: dict) -> bool:
    """A line asks a model: ``model``, or both the text and the vision model."""
    return bool(line.get('model') or (line.get('text_model') and line.get('vision_model')))


def main_card_problem(dm: Any) -> str:
    """'' when the mandatory card of the robot is there and usable, else one sentence that says what to do."""
    name = dm.main_card
    entry = dm.card_entry(name)
    if entry is None or entry.type != 'vlms':
        return f"AI card '{name}' is missing (every skill that asks a model needs it): add card {name} in the AI panel"
    lines = [s for s in (entry.config.get('servers') or []) if s.get('enabled', True)]     # a line is on unless it says off
    if not lines:
        return f"AI card '{name}' has no enabled line: switch on a server in the AI panel"
    if not any(_names_a_model(s) for s in lines):
        return f"AI card '{name}' has no line that names a model: set the model in the AI panel"
    return ''


def card_problems(dm: Any) -> List[str]:
    """Every problem of the cards of a robot that declares cards ([] for one that does not)."""
    if not getattr(dm, 'cards_on', False):
        return []
    from . import declared
    found = [main_card_problem(dm)] if main_card_problem(dm) else []
    if declared.uses_old_main_name(dm.robot_pkg):
        found.append("AI_CARDS declares the card 'llm', the old name of 'vlm' (still accepted as an alias): rename it 'vlm'")
    return found
