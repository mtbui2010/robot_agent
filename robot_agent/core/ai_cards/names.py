"""The names and kinds of the role cards the core itself knows (docs/ai_cards.md "Names")."""
import re

KINDS = ('vlms', 'visions', 'voices', 'vlas')
MAIN_LLM = 'vlm'                                          # the mandatory card: every step without a card of its own uses it
LEGACY_MAIN = 'llm'                                       # its old name: an alias of the main card, never a card of its own
LOCKED_CARDS = (MAIN_LLM,)                                # cannot be deleted or renamed (an alias of it neither)
STEP_CARDS = ('understand', 'translate', 'plan', 'verify', 'dialog', 'repair')     # optional, fall back to the main card
SPEECH_CARD = 'stt'
# the kind a reserved name must have
RESERVED_KINDS = {MAIN_LLM: 'vlms', LEGACY_MAIN: 'vlms', **{step: 'vlms' for step in STEP_CARDS}, SPEECH_CARD: 'voices'}
NAME_PATTERN = re.compile(r'[a-z0-9_-]{1,40}')


def valid_name(name: str) -> bool:
    return bool(NAME_PATTERN.fullmatch(str(name)))
