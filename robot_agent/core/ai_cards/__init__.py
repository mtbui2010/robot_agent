"""AI role cards (docs/ai_cards.md): every use of an AI server goes through a named, ordered list of endpoints.

Skills use ``ai(name, kind=None)``; a card is a connection of the location whose id is the card's name.
"""
from .call import Card, CardError, CardNotConfigured, ai, step_llm
from .names import KINDS, LOCKED_CARDS, STEP_CARDS

__all__ = ['Card', 'CardError', 'CardNotConfigured', 'ai', 'step_llm', 'KINDS', 'LOCKED_CARDS', 'STEP_CARDS']
