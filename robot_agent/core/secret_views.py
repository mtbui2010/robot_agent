"""What an answer may show of stored connection and skill data (docs/secrets.md). The stored data is never changed:
every function returns a copy."""
from __future__ import annotations

from ..connect.safe_url import hide_in_text, split_userinfo

# A name is read in lower case with '-' as '_', at any depth. These hold a secret whatever the value is:
SECRET_NAMES = ('token', 'api_key', 'apikey', 'password', 'authorization')
# these only for a text value (``max_token: 7`` is a number): a name that ends so ...
SECRET_ENDINGS = ('token', 'secret', 'password', 'passwd', 'apikey', 'secretkey', 'privatekey', 'accesskey')
# ... or whose last words are these (``x_api_key``, but not ``hotkey``)
SECRET_WORDS = ('api_key', 'authorization', 'secret_key', 'private_key', 'access_key', 'pwd')
# '<one of these>_token' is text a model reads or writes (``eos_token``, ``image_token``), not a credential
MODEL_TOKEN_WORDS = frozenset(('eos', 'bos', 'pad', 'unk', 'sep', 'cls', 'mask', 'eot', 'eom', 'eod', 'image', 'video',
                               'audio', 'vision', 'box', 'stop', 'start', 'end', 'first', 'last', 'turn', 'special',
                               'think', 'thinking', 'call', 'tool', 'channel', 'newline'))
HEADERS = 'headers'
URL_FIELDS = ('url', 'host')                                 # may be written without a scheme
_SHORTEST_SECRET = 4                                         # shorter values would blank ordinary words


def is_set(value) -> bool:
    return value not in (None, '')


def _is_model_token(low: str) -> bool:
    """Is the word before the final 'token' one of a model's text (``decoder_start_token``, ``eosToken``)?"""
    return low.endswith('token') and low[:-len('token')].rstrip('_').rsplit('_', 1)[-1] in MODEL_TOKEN_WORDS


def is_secret(name, value) -> bool:
    """Is *value* under *name* a secret? (``token_env``, ``max_tokens``, ``key_set`` are not.)"""
    low = str(name).lower().replace('-', '_')
    if low in SECRET_NAMES:
        return True
    if not isinstance(value, str) or _is_model_token(low):
        return False
    return low.endswith(SECRET_ENDINGS) or any(low == word or low.endswith(f'_{word}') for word in SECRET_WORDS)


def _hide_headers(value, name: str, names: list):
    """Header values become ''; a ``headers`` that is no mapping is hidden whole."""
    if not isinstance(value, dict):
        names.append(name)
        return None
    names.extend(f'{name}.{header}' for header, held in value.items() if is_set(held))
    return {header: '' for header in value}


def _hide_string(value: str, key: str, name: str, names: list) -> str:
    shown, user = split_userinfo(value, bare=key in URL_FIELDS)
    if user:
        names.append(f'{name}.userinfo')
    return shown


def _hide(value, key: str, name: str, names: list):
    prefix = f'{name}.' if name else ''
    if isinstance(value, dict):
        out = {}
        for child, held in value.items():
            low, path = str(child).lower(), f'{prefix}{child}'
            if is_secret(low, held) and is_set(held):
                names.append(path)
            elif low == HEADERS and is_set(held):
                shown = _hide_headers(held, path, names)
                if shown is not None:
                    out[child] = shown
            else:
                out[child] = _hide(held, low, path, names)
        return out
    if isinstance(value, (list, tuple)):
        return [_hide(item, key, f'{prefix}{i}', names) for i, item in enumerate(value)]
    return _hide_string(value, key, name, names) if isinstance(value, str) else value


def hide(value) -> tuple:
    """(*value* without its secrets, the names of the secrets that are set: ``token``, ``headers.X-Api-Key``,
    ``url.userinfo``, ``servers.0.url.userinfo``)."""
    names: list = []
    return _hide(value, '', '', names), names


def _strings(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)
    elif is_set(value):
        yield str(value)


def secret_values(value, key: str = '') -> set:
    """Every secret string held in *value*, so that an error text can be cleared of it."""
    found: set = set()
    if key == HEADERS or is_secret(key, value):
        for text in _strings(value):
            found.update([text, *text.split()[1:]])           # 'Bearer abc' may be echoed as 'abc'
    elif isinstance(value, dict):
        for child, held in value.items():
            found |= secret_values(held, str(child).lower())
    elif isinstance(value, (list, tuple)):
        for item in value:
            found |= secret_values(item, key)
    elif isinstance(value, str):
        user = split_userinfo(value, bare=key in URL_FIELDS)[1]
        found.update([user, user.partition(':')[2]])
    return {text for text in found if len(text) >= _SHORTEST_SECRET}


def scrub(value, secrets=()):
    """Every text inside *value* without url user parts and without the *secrets*."""
    if isinstance(value, dict):
        return {k: scrub(v, secrets) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrub(item, secrets) for item in value]
    return hide_in_text(value, secrets) if isinstance(value, str) else value


def connection_view(entry: dict) -> dict:
    """One connection of ``DeviceManager.get_all`` as it may be answered."""
    config, names = hide(entry.get('config') or {})
    secrets = secret_values(entry.get('config') or {})
    out = dict(entry, config=config, secrets_set=names, error=scrub(entry.get('error', ''), secrets))
    if 'servers' in entry:
        out['servers'] = scrub(entry['servers'], secrets)
    return out


def skill_view(skill: dict) -> dict:
    """One skill of ``SkillRegistry.all`` as it may be answered."""
    headers = skill.get('headers') if isinstance(skill.get('headers'), dict) else {}
    return dict(skill, url=split_userinfo(skill.get('url') or '', bare=True)[0],
                headers={name: '' for name in headers},
                headers_set=[name for name, value in headers.items() if is_set(value)])
