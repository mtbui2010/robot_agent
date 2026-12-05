"""``ai(name)``: the card a skill or a core step calls (docs/ai_cards.md "Calling a card").

Every call goes through the card's pool: the first usable line answers, a failing one is skipped for its cooldown."""
from __future__ import annotations

from typing import Any, Optional

from ...connect.safe_url import shown_url
from .names import MAIN_LLM, STEP_CARDS


class CardError(ValueError):
    """A card cannot be used; the message names it and says why."""


class CardNotConfigured(CardError):
    """There is no card of that name (a skill may then do without the model)."""


class Card:
    """One usable card. ``used``: the line that answered the last call, ``{line, label, model, fallback}``."""

    def __init__(self, name: str, kind: str, pool: Any, client: Any):
        self.name, self.kind, self.pool = name, kind, pool
        self._client = client                       # the connection's client (the pool's LLMobj for vlms)
        self.used: Optional[dict] = None

    def _note(self, i: Optional[int]) -> None:
        if i is None:
            return
        from ...connect.pool import server_label           # the HTTP stack: only once a card is called
        line = self.pool.servers[i]
        self.used = {'line': i, 'label': server_label(self.kind, line), 'model': line.get('model'), 'fallback': i > 0}

    def _need(self, kind: str, method: str) -> None:
        if self.kind != kind:
            raise CardError(f"card '{self.name}' is a {self.kind} card: it has no {method}()")

    def _need_models(self, given: Optional[str]) -> None:
        """Every enabled line names a model (or the caller does): said before any server is asked, so that a line
        left incomplete does not count as a server that is down."""
        if given:
            return
        for i in self.pool.enabled():
            line = self.pool.servers[i]
            both = self.kind == 'vlms' and line.get('text_model') and line.get('vision_model')
            if not (line.get('model') or both):
                url = shown_url(str(self.pool.servers[i].get('url') or ''), bare=True)              # no secret
                raise CardError(f"card '{self.name}': line {i + 1} ({url}) names no model")

    def _call(self, fn, what: str):
        """``fn(line, client)`` on the first line that answers."""
        answered = []

        def one(i, client):
            out = fn(self.pool.servers[i], client)
            answered.append(i)
            return out
        out = self.pool.call(one, what=what)
        self._note(answered[-1])
        return out

    def chat(self, **kwargs):
        self._need('vlms', 'chat')
        self._need_models(kwargs.get('model'))
        out = self._client.chat(**kwargs)
        self._note(self.pool.last_used)
        return out

    def transcribe(self, audio, **kwargs):
        self._need('voices', 'transcribe')
        return self._call(lambda line, client: client.transcribe(audio, **kwargs), 'transcribe')

    def predict(self, keep_model: bool = False, **kwargs):
        """visionserve ``predict``; the model is the line's (a line without one takes the caller's).
        ``keep_model``: the caller's model wins, for a skill that asks one server for several models."""
        self._need('visions', 'predict')
        self._need_models(kwargs.get('model'))

        def one(line, client):
            own = line.get('model') and not (keep_model and kwargs.get('model'))
            return client.predict(**(dict(kwargs, model=line['model']) if own else kwargs))
        return self._call(one, 'predict')

    def post(self, path: str, json: Optional[dict] = None, timeout: Optional[float] = None):
        """POST ``<line url><path>``; the line's model is sent as ``model``. The decoded JSON answer."""
        self._need('vlas', 'post')
        self._need_models((json or {}).get('model'))
        from ...connect.pool import vla_post
        return self._call(lambda line, session: vla_post(line, session, path, json, timeout), path)


def _entry(dm: Any, name: str):
    """The connection that is the card *name* (an alias counts); a missing step card is ``llm``."""
    found = dm.card_entry(name)
    if found is None and name in STEP_CARDS:
        found = dm.card_entry(MAIN_LLM)
    return found


def ai(name: str, kind: Optional[str] = None) -> Card:
    """The card *name*. CardError: not configured, not of *kind*, or no enabled line."""
    from ...state import current
    entry = _entry(current().dm, name)
    if entry is None:
        raise CardNotConfigured(f"AI card '{name}' is not configured (add it in the Connections panel)")
    if kind is not None and entry.type != kind:
        raise CardError(f"AI card '{name}' is a {entry.type} card, not {kind}")
    if entry.pool is None:
        raise CardError(f"AI card '{name}' cannot be used: {entry.error}")
    if not entry.pool.enabled():
        raise CardError(f"AI card '{name}' has no enabled line")
    return Card(entry.id, entry.type, entry.pool, entry.client)


def step_llm(dm: Any, step: str):
    """The LLM client of the step's OWN card, None when the step has none (or every line of it is switched off):
    the caller then uses the ``llm`` card as before. ``dm`` without cards (replay, test doubles): None."""
    look_up = getattr(dm, 'card_entry', None)
    entry = look_up(step) if callable(look_up) else None
    if entry is None or entry.type != 'vlms' or entry.pool is None or not entry.pool.enabled():
        return None
    return entry.client
