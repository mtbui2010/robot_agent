"""Older connections and the former ``SERVER_CONFIGS`` group turned into cards (docs/ai_cards.md "Migration").

Pure and content driven: each function takes the items of connections.json and returns new ones; run again on its
own result it changes nothing."""
from __future__ import annotations

from typing import Optional

from ...connect import pool as _pool
from .names import KINDS, LEGACY_MAIN, LOCKED_CARDS, MAIN_LLM, SPEECH_CARD, STEP_CARDS, valid_name


def ident(item: dict) -> str:
    """The id a saved connection answers to."""
    config = item.get('config') or {}
    return str(config.get('agent_name') or config.get('conn_name') or item.get('name') or '')


def aliases_of(item: dict) -> list:
    return list((item.get('config') or {}).get('aliases') or [])


def find_item(items: list, name: str) -> Optional[dict]:
    """The connection called *name*, else the one that has it as an alias."""
    real = next((it for it in items if ident(it) == name), None)
    return real or next((it for it in items if name in aliases_of(it)), None)


def kind_of(item: dict) -> Optional[str]:
    """The card kind of a connection (older forms included), None for anything that is not an AI server."""
    t = item.get('type')
    return t if t in KINDS else _pool.LEGACY_KIND.get(t)


def _legacy_model(config: dict, provider: str) -> str:
    """The model an `llm` connection asked for; what its client class used when it named none."""
    named = config.get('model') or config.get('vision_model') or config.get('text_model')
    if named:
        return named
    from ...connect.llm import chatgpt, gemini, llama
    return {'ollama': llama.DEFAULT_TEXT_MODEL, 'openai': chatgpt.VISION_MODEL,
            'gemini': gemini.DEFAULT_VISION_MODEL}.get(provider, '')


def lines_of(item: dict) -> list:
    """The lines a connection stands for. ValueError when it cannot be written as card lines (an API key inside it
    would be lost: a line only names the environment variable)."""
    config, conn_type = item.get('config') or {}, item.get('type')
    if conn_type in KINDS:
        return [dict(s) for s in _pool.normalize_servers(conn_type, config.get('servers'))]
    if conn_type in _pool.LEGACY_KIND:
        if config.get('api_key'):
            raise ValueError('it holds an API key; set the key in the environment (api_key_env) instead')
        line = _pool.legacy_servers(conn_type, config)[0]
        if conn_type == 'llm':
            from ...connect.llm import llama
            line['model'] = _legacy_model(config, line['provider'])
            if line['provider'] == 'ollama' and not config.get('url'):
                line['url'] = llama.DEFAULT_URL
            line.update({k: config[k] for k in ('keep_alive', 'timeout', 'think') if config.get(k) is not None})
        return _pool.normalize_servers(_pool.LEGACY_KIND[conn_type], [line])
    url = str(config.get('url') or '').strip()                  # any connection with a url serves a VLA role
    if not url:
        raise ValueError('it has no url')
    return _pool.normalize_servers('vlas', [{'url': url}])


# ── SERVER_CONFIGS → one card per role ───────────────────────────────────────
def _role_lines(kind: str, source: dict, model: str) -> list:
    """The source's lines asking for the role's model; a vlm line of another provider cannot, so it is disabled."""
    lines = lines_of(source)
    if kind != 'vlas' and kind_of(source) != kind:
        raise ValueError(f'connection {ident(source)!r} is not a {kind} connection')
    main = next((s for s in lines if s.get('enabled', True)), lines[0])
    out = []
    for s in lines:
        if kind == 'vlms' and _pool.provider_of(s) != _pool.provider_of(main):
            out.append(dict(s, enabled=False))
        else:
            out.append(dict(s, model=model))
    return out


def _role_card(items: list, name: str, entry: dict) -> Optional[dict]:
    """The card of one saved role, None when a connection already answers to the name; ValueError when unusable."""
    if find_item(items, name) is not None:
        return None
    kind, model = entry.get('kind'), str(entry.get('model') or '').strip()
    source = find_item(items, str(entry.get('connection') or '').strip())
    if not valid_name(name) or name in (*LOCKED_CARDS, SPEECH_CARD):
        raise ValueError('the role name cannot be a new card name')
    if kind not in KINDS or not model or source is None:
        raise ValueError('it needs a kind, a model and an existing connection')
    config = {'agent_name': name, 'servers': _role_lines(kind, source, model)}
    return {'type': kind, 'name': name, 'config': config}


def role_cards(items: list, roles, gone=()) -> list:
    """*items* plus one card per usable role of a saved ``SERVER_CONFIGS`` (not one of the dismissed names *gone*)."""
    out = list(items)
    for name, entry in (roles.items() if isinstance(roles, dict) else ()):
        if name in gone:
            continue
        try:
            card = _role_card(out, name, entry)
        except (AttributeError, TypeError, ValueError) as e:
            print(f'[ai_cards] SERVER_CONFIGS role {name!r} = {entry!r} is dropped: {e}')
            continue
        if card is not None:
            out.append(card)
    return out


# ── several connections of one job → the card of that job ────────────────────
def _line_key(line: dict) -> tuple:
    return line.get('provider'), line.get('url'), line.get('model')


def _convertible(item: dict) -> bool:
    try:
        lines_of(item)
        return True
    except (TypeError, ValueError) as e:
        print(f'[ai_cards] connection {ident(item)!r} is left as it is: {e}')
        return False


def _merged_card(card: str, kind: str, main: dict, others: list) -> dict:
    """The card: the lines of *main*, then the others' lines disabled. Only *main*'s ids become aliases: the others
    stay connections of their own."""
    lines = lines_of(main)
    seen = {_line_key(s) for s in lines}
    for it in others:
        for s in lines_of(it):
            if _line_key(s) not in seen:
                seen.add(_line_key(s))
                lines.append(dict(s, enabled=False))       # a reserve the user may switch on: never by itself
    named = [ident(main), *aliases_of(main), *([LEGACY_MAIN] if card == MAIN_LLM else [])]   # `llm` always still answers
    old = [a for a in dict.fromkeys(named) if a and a != card]
    config = {'agent_name': card, 'servers': lines, 'aliases': old}
    if (main.get('config') or {}).get('cooldown_sec'):
        config['cooldown_sec'] = main['config']['cooldown_sec']
    return {'type': kind, 'name': card, 'config': config}


def _is_active(item: dict) -> bool:
    return bool((item.get('config') or {}).get('is_active'))


# the connection types that do each locked or merged job
JOBS = {MAIN_LLM: ('llm', 'vlms'), SPEECH_CARD: ('stt', 'voices')}


def _candidates(items: list, card: str, keep: set) -> list:
    """The older connections that may become *card*. A connection that already is a card of its own (a step card, a
    declared or role card, one with aliases) is never taken."""
    named = (set(keep) | set(STEP_CARDS)) - {card}
    return [it for it in items if it.get('type') in JOBS[card] and ident(it) not in named
            and not (it.get('type') in KINDS and aliases_of(it))]


def own_connection(items: list, card: str, declared: set) -> str:
    """The id of a connection that already does *card*'s job (so a declared card must not take over), else ''."""
    if card not in JOBS:
        return ''
    found = _candidates(items, card, declared)
    active = [it for it in items if it.get('type') in JOBS[card] and _is_active(it)]
    return ident((active + found)[0]) if active or found else ''


def _merge_into(items: list, card: str, kind: str, keep: set) -> list:
    """No *card* yet: the connection in use (else the first) becomes it; the others' servers are added disabled."""
    if any(ident(it) == card and it.get('type') == kind for it in items):
        return list(items)
    sources = _candidates(items, card, keep)
    active = [it for it in items if it.get('type') in JOBS[card] and _is_active(it)]
    if not sources or (active and active[0] not in sources):
        return list(items)                                 # the one in use cannot move: leave everything
    main = active[0] if active else sources[0]
    if not _convertible(main):
        return list(items)
    if any(ident(it) == card and it is not main for it in items):
        print(f'[ai_cards] a connection {card!r} of another type exists: the {card} card is not made')
        return list(items)
    others = [it for it in sources if it is not main and _convertible(it)]
    merged = _merged_card(card, kind, main, others)
    return [merged if it is main else it for it in items]


def rename_old_main(items: list) -> list:
    """A location with a ``vlms`` card called ``llm`` and none called ``vlm``: that card is the main card now; ``llm``
    stays an alias. Two cards (``llm`` and ``vlm``) are left as they are: a real connection wins over an alias."""
    old = next((it for it in items if ident(it) == LEGACY_MAIN and it.get('type') == 'vlms'), None)
    if old is None or any(ident(it) == MAIN_LLM for it in items):
        return list(items)
    config = dict(old.get('config') or {}, agent_name=MAIN_LLM)
    config['aliases'] = list(dict.fromkeys([*aliases_of(old), LEGACY_MAIN]))
    return [dict(old, name=MAIN_LLM, config=config) if it is old else it for it in items]


def merge_llm(items: list, keep: set, main: str = MAIN_LLM) -> list:
    """*keep*: ids that are cards of their own (the robot's declared cards, former roles); *main*: the card to make."""
    return _merge_into(items, main, 'vlms', set(keep) - {main})


def merge_speech(items: list, keep: set) -> list:
    return _merge_into(items, SPEECH_CARD, 'voices', set(keep) - {SPEECH_CARD})
