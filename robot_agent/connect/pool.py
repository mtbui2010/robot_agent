"""Server pools: one connection = one role (vlm, stt, …) served by an ordered list of servers.

The dev PC's 3090 runs Whisper, Ollama and visionserve together. When it is full a server fails (Whisper could
not load again on 2026-10-15, `ask` failed) or slips to the CPU (Ollama puts part of a model in RAM and an answer
takes 10× longer). A connection of kind ``vlms`` / ``visions`` / ``voices`` therefore lists several servers in
fallback order; a call goes to the first usable one and moves on to the next when it fails or is too slow::

    {"type": "vlms", "name": "vlm", "config": {"agent_name": "vlm", "cooldown_sec": 60, "servers": [
        {"provider": "ollama", "url": "http://192.168.0.6:11434", "model": "qwen3-vl:8b-instruct", "num_ctx": 8192},
        {"provider": "anthropic", "model": "claude-haiku-5-5"}]}}

- A failed server (no connection, timeout, HTTP error, "out of memory") is skipped for ``cooldown_sec`` (60 s);
  after that it is tried first again, so the pool returns to the main server once it works. A server found on
  the CPU (Ollama: ``/api/ps`` says part of the model is not in VRAM; Whisper / visionserve: two calls in a row
  slower than ``slow_sec``) is skipped the same way. When every server is in its cooldown they are still tried
  in order — a slow answer beats none.
- Only a whole request is sent again: these are inference calls, never robot motion.
- Every switch is logged (``vlm: #1 192.168.0.6 failed (…) → #2 …``).

Kinds and their servers:

| kind | server keys | client |
|---|---|---|
| ``vlms`` | ``provider`` (ollama / openai / gemini / anthropic), ``url``, ``model``, ``num_ctx``, ``api_key_env`` | :class:`VlmPool` ``chat(body)``; :class:`PoolLLM` for LLMobj callers |
| ``visions`` | ``url`` | visionserve ``Client`` methods through :class:`PoolProxy` |
| ``voices`` | ``url``, ``model``, ``api_key_env`` (a server that wants a key: ``WHISPER_API_KEY``) | :class:`~robot_agent.connect.stt.WhisperClient` through :class:`PoolProxy` |

Every server may also carry ``enabled`` (false = skipped), ``slow_sec`` and ``timeout``. Cloud API keys are read
from the environment (the site's ``.env``, set from the Connections panel): ``OPENAI_API_KEY``,
``GOOGLE_API_KEY`` (or ``GEMINI_API_KEY``), ``ANTHROPIC_API_KEY`` — ``api_key_env`` names another variable.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlparse, urlsplit

import requests

from . import key_names
from .keyed import without_redirect
from .echo import error_text
from .safe_url import hide_in_text, shown_url, url_secrets

KINDS =('vlms', 'visions', 'voices', 'vlas')
# Older single-server connection types and the kind they belong to.
LEGACY_KIND = {'llm': 'vlms', 'visionserve': 'visions', 'stt': 'voices'}

PROVIDERS = ('ollama', 'openai', 'gemini', 'anthropic')
CLOUD = ('openai', 'gemini', 'anthropic')
# Older provider names (the `llm` connection's `name`).
_PROVIDER_ALIAS = {'llama': 'ollama', 'chatgpt': 'openai', 'claude': 'anthropic', 'google': 'gemini'}
# line settings only a card's pool sends (docs/ai_cards.md); a pool without cards ignores them
CARD_ONLY = ('keep_alive', 'think', 'text_model', 'vision_model')
KEY_ENV = {'openai': ('OPENAI_API_KEY',), 'gemini': ('GOOGLE_API_KEY', 'GEMINI_API_KEY'),
           'anthropic': ('ANTHROPIC_API_KEY',)}
CLOUD_URL = {'openai': 'https://api.openai.com', 'gemini': 'https://generativelanguage.googleapis.com',
             'anthropic': 'https://api.anthropic.com'}
DEFAULT_SLOW = {'vlms': 20.0, 'visions': 8.0, 'voices': 5.0, 'vlas': 30.0}
DEFAULT_TIMEOUT = {'vlms': 60.0, 'visions': 30.0, 'voices': 30.0, 'vlas': 60.0}
LOAD_TIMEOUT = 300.0                       # s; the first load of a large VLA checkpoint takes minutes
CONNECT_TIMEOUT = 3.0
_OOM = re.compile(r'out of memory|cuda|cublas|memory', re.I)
# a line only NAMES the variable of its key: a field holding a secret itself is never stored or returned
SECRET_FIELDS = ('api_key', 'token', 'key', 'authorization')


class PoolError(RuntimeError):
    """Every server of a pool failed; the message lists why, per server."""


class _OnCpu(RuntimeError):
    """Ollama answered, but with part of the model in RAM."""


def provider_of(server: dict) -> str:
    p = str(server.get('provider') or server.get('name') or 'ollama').lower()
    return _PROVIDER_ALIAS.get(p, p)


def without_secrets(servers):
    """The server lines without the fields that would hold a secret itself."""
    if not isinstance(servers, list):
        return servers
    return [{k: v for k, v in s.items() if str(k).lower() not in SECRET_FIELDS} if isinstance(s, dict) else s
            for s in servers]


def _loopback(host: str) -> bool:
    try:
        return host == 'localhost' or ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _safe_for_key(url: str) -> bool:
    """https, or plain http to this machine. A backslash or '@' is refused: HTTP libraries disagree on the host."""
    if not re.fullmatch(r'[\x21-\x7e]+', url) or '\\' in url:
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    if '@' in parts.netloc or not parts.hostname:
        return False
    return parts.scheme == 'https' or (parts.scheme == 'http' and _loopback(parts.hostname))


def unsafe_key_use(kind: str, server: dict) -> str:
    """Why a card line may not send its key ('' when it may, or sends none): checked on a save and before a send."""
    name = server.get('api_key_env')
    if not ((kind == 'vlms' and provider_of(server) in CLOUD) or (kind == 'voices' and name)):
        return ''
    url = str(server.get('url') or '').strip()
    if url and not _safe_for_key(url):
        return 'a server that is sent a key needs an https url (plain http only on this machine)'
    return ''


def key_refusal(kind: str, server: dict) -> str:
    """Why the key of a line is not sent ('' when it may be, or the line sends none): its variable is not one that may
    be used, or it is a vendor's key and the address is another. Of every pool, with cards or without."""
    named, url = server.get('api_key_env'), str(server.get('url') or '').strip()
    if kind == 'vlms' and provider_of(server) in CLOUD:
        provider = provider_of(server)
        names = [str(named)] if named else KEY_ENV[provider]
        url = url or CLOUD_URL[provider]
    elif kind == 'voices' and named:
        names = [str(named)]
    else:
        return ''
    return next(filter(None, (key_names.refusal(name, url) for name in names)), '')


def normalize_servers(kind: str, servers) -> list[dict]:
    """The `servers` list as saved, cleaned: dicts with a url (Ollama, visionserve, Whisper) or a model (cloud)."""
    out = []
    for s in without_secrets(servers) or []:
        if not isinstance(s, dict):
            continue
        s = {k: v for k, v in s.items() if v not in (None, '')}
        if kind == 'vlms':
            s['provider'] = provider_of(s)
            if s['provider'] not in PROVIDERS:
                raise ValueError(f"unknown provider: use one of {', '.join(PROVIDERS)}")
            if s['provider'] == 'ollama' and not s.get('url'):
                raise ValueError('an Ollama server needs a url, e.g. http://192.168.0.6:11434')
            if s['provider'] in CLOUD and not s.get('model'):
                raise ValueError(f"a {s['provider']} server needs a model")
        elif not s.get('url'):
            raise ValueError(f'every {kind} server needs a url')
        if 'url' in s:
            s['url'] = str(s['url']).strip().rstrip('/')
        s.setdefault('enabled', True)
        out.append(s)
    if not out:
        raise ValueError('add at least one server')
    return out


def legacy_servers(conn_type: str, config: dict) -> list[dict]:
    """The one server an older `llm` / `visionserve` / `stt` connection stands for."""
    if conn_type == 'llm':
        s = {'provider': provider_of(config)}
        for k in ('url', 'model', 'num_ctx', 'api_key_env'):
            if config.get(k):
                s[k] = config[k]
        if s['provider'] == 'ollama':
            s.setdefault('url', 'http://localhost:11434')
        return [s]
    s = {'url': str(config.get('url') or '').rstrip('/')}
    if conn_type == 'stt' and config.get('model'):
        s['model'] = config['model']
    if config.get('timeout'):
        s['timeout'] = config['timeout']
    return [s]


def server_label(kind: str, s: dict) -> str:
    """'qwen3-vl:8b-instruct @ 192.168.0.6' / 'anthropic claude-haiku-5-5' / '192.168.0.6:11435'."""
    url = shown_url(str(s.get('url', '')), bare=True)                     # a label is shown and logged
    host = urlparse(url).netloc or url
    if kind == 'vlms':
        p = provider_of(s)
        return f"{s.get('model', '?')} @ {host}" if p == 'ollama' else f"{p} {s.get('model', '?')}"
    if kind == 'voices':
        return f"{host} {s['model'].split('/')[-1]}" if s.get('model') else host
    return host


def api_key(server: dict) -> str:
    """The key of a cloud line; PermissionError when there is none or it may not be sent to the line's address."""
    why = key_refusal('vlms', server)
    if why:
        raise PermissionError(why)
    names = [server['api_key_env']] if server.get('api_key_env') else list(KEY_ENV.get(provider_of(server), ()))
    for n in names:
        if os.environ.get(n):
            return os.environ[n]
    wanted = 'the variable api_key_env names' if server.get('api_key_env') else ' or '.join(names)
    raise PermissionError(f"no API key: set {wanted} (Connections panel → the server's key)")


def _hide_keys(text: str, url: str = '') -> str:
    """A server may echo what it was sent: no key or token of this process, no url password or query secret, nor the
    ones of the line's *url* quoted alone, goes into a message."""
    listed = key_names.listed()
    keys = [value for name, value in list(os.environ.items())
            if len(value) >= 8 and (name.endswith(('_KEY', '_TOKEN')) or name in listed)]
    return hide_in_text(text, keys + [value for value in url_secrets(url, bare=True) if len(value) >= 4])


def _host(url) -> str:
    """A url without its scheme, so that 'localhost:1' and 'http://localhost:1/' are the same server."""
    return str(url or '').split('://', 1)[-1].rstrip('/')


def _short(e: Exception, url: str = '') -> str:
    if isinstance(e, requests.ConnectTimeout):
        return f'unreachable (no answer in {CONNECT_TIMEOUT:.0f} s)'
    if isinstance(e, requests.ReadTimeout):
        return 'timed out'
    if isinstance(e, requests.ConnectionError):
        return 'unreachable'
    if isinstance(e, requests.HTTPError) and e.response is not None:
        txt = _hide_keys(e.response.text.strip().replace('\n', ' '), url)
        return f'HTTP {e.response.status_code}: {txt[:120]}'
    return _hide_keys(error_text(e), url)[:160] or type(e).__name__


@dataclass
class ServerState:
    status: str = 'unknown'      # unknown | ok | slow (on the CPU / too slow) | down
    error: str = ''
    last_sec: float | None = None
    until: float = 0.0           # skipped until then (slow / down)
    checked: float = 0.0
    slow_hits: int = 0           # consecutive slow calls (Whisper / visionserve)


class ServerPool:
    """Ordered servers of one connection, with their state. Thread-safe."""

    cards = False          # True for the pool of an AI role card (set by the DeviceManager)

    def __init__(self, cid: str, kind: str, servers: list[dict], cooldown_sec: float = 60.0):
        self.cid, self.kind = cid, kind
        self.servers = servers
        self.cooldown = float(cooldown_sec or 60.0)
        self.state = [ServerState() for _ in servers]
        self.last_used: int | None = None
        self._clients: dict[int, object] = {}
        self._lock = threading.Lock()

    # ── order / state ────────────────────────────────────────────────────
    def enabled(self) -> list[int]:
        return [i for i, s in enumerate(self.servers) if s.get('enabled', True)]

    def primary(self) -> int | None:
        en = self.enabled()
        return en[0] if en else None

    def order(self) -> list[int]:
        """Enabled servers, the ones not in a cooldown first (each group in the configured order)."""
        now = time.time()
        en = self.enabled()
        return [i for i in en if self.state[i].until <= now] + [i for i in en if self.state[i].until > now]

    def label(self, i: int) -> str:
        return f'#{i + 1} {server_label(self.kind, self.servers[i])}'

    def mark(self, i: int, status: str, error: str = '', sec: float | None = None):
        with self._lock:
            st = self.state[i]
            st.status, st.error, st.checked = status, error, time.time()
            if sec is not None and not (self.cards and status == 'down'):    # of a card: a failure is no load
                st.last_sec = round(sec, 2)
            st.until = time.time() + self.cooldown if status in ('slow', 'down') else 0.0
            if status != 'slow':
                st.slow_hits = 0

    def forget(self, indexes: list):
        """These lines changed outside the pool (a new key): drop their clients and what is known about them."""
        with self._lock:
            for i in indexes:
                self._clients.pop(i, None)
                self.state[i] = ServerState()

    def note_direct(self, url: str, model: str, sec: float, error: Exception | None = None):
        """A call made to a line's server without the pool (the SAGE planner): record it like the pool's own."""
        for i in self.enabled():
            if _host(self.servers[i].get('url')) != _host(url) or self.servers[i].get('model') != model:
                continue
            if error is not None:
                self.mark(i, 'down', _short(error, str(self.servers[i].get('url') or '')), sec)
            else:
                self._after_call(i, sec)
                self.last_used = i
            return

    def level(self) -> str:
        """ok: the main server works · warn: it does not, another does · error: none does · unknown: not tried."""
        en = self.enabled()
        if not en:
            return 'error'
        sts = [self.state[i].status for i in en]
        if sts[0] == 'ok':
            return 'ok'
        if 'ok' in sts or 'slow' in sts:
            return 'warn'
        if all(s == 'down' for s in sts):
            return 'error'
        return 'unknown'

    def status(self) -> dict:
        now = time.time()
        return {
            'level': self.level(),
            'using': self.last_used,
            'servers': [{'idx': i, 'label': server_label(self.kind, s), 'enabled': bool(s.get('enabled', True)),
                         'provider': provider_of(s) if self.kind == 'vlms' else None,
                         'status': self.state[i].status if s.get('enabled', True) else 'off',
                         'error': self.state[i].error, 'last_sec': self.state[i].last_sec,
                         'cooldown': max(0, round(self.state[i].until - now))}
                        for i, s in enumerate(self.servers)],
        }

    # ── calling ──────────────────────────────────────────────────────────
    def client(self, i: int):
        """The per-server client (visionserve Client / WhisperClient / a requests.Session)."""
        with self._lock:
            if i not in self._clients:
                self._clients[i] = self._make_client(self.servers[i])
            return self._clients[i]

    def _guard_key(self, s: dict):
        """Raise before a card line sends a key it may not (a pool without cards is as before)."""
        why = unsafe_key_use(self.kind, s) if self.cards else ''
        if why:
            raise PermissionError(why)

    def _make_client(self, s: dict):
        if self.kind == 'visions':
            from visionserve import Client
            # one timeout for connect + answer (urllib): the TCP check in call() catches a dead host sooner
            return Client(s['url'], timeout=float(s.get('timeout') or DEFAULT_TIMEOUT['visions']))
        if self.kind == 'voices':
            from .stt import WhisperClient
            key = ''
            if s.get('api_key_env'):                 # a server behind a public tunnel (speaches API_KEY)
                self._guard_key(s)
                why = key_refusal(self.kind, s)
                if why:
                    raise PermissionError(why)
                key = os.environ.get(s['api_key_env'], '')
                if not key:
                    raise PermissionError("no API key: set the variable api_key_env names (Connections panel → the "
                                          "server's key)")
            return WhisperClient(url=s['url'], model=s.get('model', ''), api_key=key,
                                 timeout=float(s.get('timeout') or DEFAULT_TIMEOUT['voices']))
        return requests.Session()

    def _slow_sec(self, s: dict) -> float:
        return float(s.get('slow_sec') or DEFAULT_SLOW[self.kind])

    def call(self, fn, what: str = ''):
        """fn(i, client) on the first server that answers; PoolError when none does."""
        errors, first = [], None
        for i in self.order():
            first = i if first is None else first
            t0 = time.time()
            try:
                if self.kind == 'visions':
                    _tcp_check(self.servers[i]['url'])
                out = fn(i, self.client(i))
            except Exception as e:
                why = _short(e, str(self.servers[i].get('url') or ''))
                self.mark(i, 'down', why, time.time() - t0)
                errors.append(f'{self.label(i)}: {why}')
                continue
            dt = time.time() - t0
            self._after_call(i, dt)
            self.last_used = i
            if errors:
                _log(f"{self.cid}: {'; '.join(errors)} → {self.label(i)} ({dt:.1f} s){' ' + what if what else ''}")
            return out
        if first is None:
            raise PoolError(f"{self.cid}: no server enabled")
        raise PoolError(f"{self.cid}: every server failed — {'; '.join(errors)}")

    def _after_call(self, i: int, dt: float):
        s = self.servers[i]
        if dt <= self._slow_sec(s):
            self.mark(i, 'ok', '', dt)
            return
        if self.kind == 'vlms' and provider_of(s) == 'ollama':
            cpu = self._ollama_cpu(i)                # a long answer is fine; part of the model in RAM is not
            if cpu:
                self.mark(i, 'slow', cpu, dt)
                _log(f'{self.cid}: {self.label(i)} {cpu} — the next calls go to the next server for '
                     f'{self.cooldown:.0f} s')
            else:
                self.mark(i, 'ok', '', dt)
            return
        # Whisper / visionserve: the first call of a model loads it, so only a second slow call in a row counts
        with self._lock:
            hits = self.state[i].slow_hits + 1
            self.state[i].slow_hits = hits
        if hits >= 2:
            self.mark(i, 'slow', f'slow: {dt:.1f} s (> {self._slow_sec(s):.0f} s), on the CPU?', dt)
            _log(f'{self.cid}: {self.label(i)} slow twice ({dt:.1f} s) — next server for {self.cooldown:.0f} s')
        else:
            with self._lock:
                self.state[i].status, self.state[i].last_sec, self.state[i].checked = 'ok', round(dt, 2), time.time()

    def _ollama_cpu(self, i: int, model: str | None = None) -> str:
        """'' or 'on the CPU: 40 % of qwen3-vl:8b in RAM' from Ollama's /api/ps."""
        s = self.servers[i]
        try:
            r = requests.get(f"{s['url']}/api/ps", timeout=(CONNECT_TIMEOUT, 5))
            r.raise_for_status()
            for m in r.json().get('models', []):
                asked = model or s.get('model')
                if m.get('name') == asked or m.get('model') == asked:
                    size, vram = float(m.get('size') or 0), float(m.get('size_vram') or 0)
                    if size and vram < 0.95 * size:
                        return f'on the CPU: {100 * (1 - vram / size):.0f} % of {asked} in RAM'
        except Exception:
            pass
        return ''

    # ── health / warm-up (one server) ────────────────────────────────────
    def check(self, i: int) -> bool:
        """Probe server i (cheap, no model load); updates its state. Cloud servers are not probed (it costs a
        request and says little): they keep the state of their last call."""
        s = self.servers[i]
        if self.kind == 'vlms' and provider_of(s) in CLOUD:
            return self.state[i].status in ('ok', 'unknown')
        t0 = time.time()
        try:
            if self.kind == 'vlms':
                requests.get(f"{s['url']}/api/version", timeout=(CONNECT_TIMEOUT, 3)).raise_for_status()
                cpu = self._ollama_cpu(i)
                if cpu:
                    self.mark(i, 'slow', cpu, None)
                    return True
            elif self.kind == 'visions':
                h = self.client(i).health()
                if (h or {}).get('status') != 'ok':
                    raise RuntimeError(f'health: {h}')
            elif self.kind == 'vlas':
                requests.get(f"{s['url']}/v1/models", timeout=(CONNECT_TIMEOUT, 3)).raise_for_status()
            else:
                if not self.client(i).ping():
                    raise RuntimeError(f"no answer from {s['url']}/health")
        except Exception as e:
            self.mark(i, 'down', _short(e, str(s.get('url') or '')))
            return False
        st = self.state[i]
        if st.status in ('unknown', 'down') or (st.status == 'slow' and st.until <= time.time()):
            took = time.time() - t0 if st.last_sec is None and not self.cards else None
            self.mark(i, 'ok', '', took)    # of a card, a probe is no call and no load: it gives no time
        return True

    def _warm_models(self, s: dict) -> list:
        """The Ollama models a warm-up of line *s* loads: its ``model``; of a card's line without one, its text and
        vision models."""
        if s.get('model') or not self.cards:
            return [s.get('model')]
        return list(dict.fromkeys(m for m in (s.get('text_model'), s.get('vision_model')) if m)) or [None]

    def warm(self, i: int, vision_models=()) -> float:
        """Load the model on server i (or, for a cloud API, check the key and model). Seconds taken; raises."""
        s, t0 = self.servers[i], time.time()
        try:
            if self.kind == 'vlms':
                p = provider_of(s)
                if p == 'ollama':
                    # with the server's num_ctx, as every chat sends it: without, Ollama loaded the model with its
                    # full context (qwen3-vl:8b: 262144, 48 GB — 14-90 % in RAM on the A6000, flagged "on the CPU"),
                    # and the next chat (num_ctx 8192) had to load it again (2026-10-21)
                    # warm_keep_alive: how long a LOADED model stays, for a line whose calls send none
                    stay = s.get('warm_keep_alive') or s.get('keep_alive', '30m')
                    for model in self._warm_models(s):
                        req = {'model': model, 'prompt': '', 'keep_alive': stay}
                        if s.get('num_ctx'):
                            req['options'] = {'num_ctx': int(s['num_ctx'])}
                        r = requests.post(f"{s['url']}/api/generate", json=req, timeout=(CONNECT_TIMEOUT, 180))
                        r.raise_for_status()
                        cpu = self._ollama_cpu(i, model)
                        if cpu:
                            raise _OnCpu(cpu)
                else:
                    self._guard_key(s)
                    _cloud_model_check(s)
            elif self.kind == 'voices':
                import numpy as np
                # 0.5 s of silence with the server's VAD off: with it on the silence is cut before Whisper and the
                # model never runs — a GPU out of memory answered 200 to the warm-up and 500 to every real phrase
                # (dev PC 3090, 2026-10-21)
                self.client(i).transcribe(np.zeros(8000, dtype=np.float32), lang='ko', vad=False)
            elif self.kind == 'vlas':
                requests.post(f"{s['url']}/v1/models/load", json={'model': s.get('model')},
                              timeout=(CONNECT_TIMEOUT, LOAD_TIMEOUT)).raise_for_status()
            else:
                import numpy as np
                img = np.full((240, 320, 3), 128, dtype=np.uint8)
                c = self.client(i)
                for m in vision_models:
                    if m.startswith('siglip'):
                        c.predict(model=m, image=img)
                    else:
                        c.predict(model=m, image=img, prompt='object.')
        except Exception as e:
            why = _short(e, str(s.get('url') or ''))
            self.mark(i, 'slow' if isinstance(e, _OnCpu) else 'down', why, time.time() - t0)
            raise
        dt = time.time() - t0
        self.mark(i, 'ok', '', dt)
        return dt

    def close(self):
        for c in self._clients.values():
            try:
                c.close()
            except Exception:
                pass


def _tcp_check(url: str):
    """Raise unless something listens at url's host:port within CONNECT_TIMEOUT (~1 ms on the LAN)."""
    import socket
    u = urlparse(url)
    port = u.port or (443 if u.scheme == 'https' else 80)
    try:
        socket.create_connection((u.hostname, port), timeout=CONNECT_TIMEOUT).close()
    except OSError as e:
        raise ConnectionError(f'unreachable ({e.strerror or e})') from None


def _log(msg: str):
    print(f'[pool] {msg}')
    try:
        from robot_agent.skills import log_data
        log_data({'msg': msg})
    except Exception:
        pass


# ── vlms: one chat call, four APIs ──────────────────────────────────────────

def _cloud_model_check(s: dict):
    p, key = provider_of(s), api_key(s)
    base = (s.get('url') or CLOUD_URL[p]).rstrip('/')
    path = f"/v1beta/models/{s['model']}" if p == 'gemini' else f"/v1/models/{s['model']}"
    if p == 'openai':
        headers = {'Authorization': f'Bearer {key}'}
    elif p == 'gemini':
        headers = {'x-goog-api-key': key}
    else:
        headers = {'x-api-key': key, 'anthropic-version': '2023-06-01'}
    without_redirect(requests.get, base + path, headers=headers, timeout=(CONNECT_TIMEOUT, 10)).raise_for_status()


def _mime(b64: str) -> str:
    return 'image/png' if b64.startswith('iVBOR') else 'image/jpeg'


def _json_hint(fmt) -> str:
    if not fmt:
        return ''
    if isinstance(fmt, dict):
        return ('\n\nAnswer with JSON only (no code fences), matching this JSON schema:\n'
                + json.dumps(fmt, ensure_ascii=False))
    return '\n\nAnswer with JSON only (no code fences).'


def _strip_fences(text: str) -> str:
    m = re.match(r'^\s*```(?:json)?\s*(.*?)\s*```\s*$', text or '', re.S)
    return m.group(1) if m else (text or '')


def _split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    system = '\n\n'.join(str(m.get('content', '')) for m in messages if m.get('role') == 'system')
    return system, [m for m in messages if m.get('role') != 'system']


def line_model(server: dict, messages) -> str | None:
    """The model a line asks for these messages: its ``vision_model`` when they hold an image, its ``text_model``
    when they do not, else its ``model``."""
    own = 'vision_model' if any(m.get('images') for m in messages or []) else 'text_model'
    return server.get(own) or server.get('model')


def _chat_ollama(sess, s: dict, body: dict, timeout: float) -> str:
    b = dict(body)
    b['model'] = line_model(s, b.get('messages')) or b.get('model')
    b['stream'] = False
    opts = dict(b.get('options') or {})
    if s.get('num_ctx'):
        opts['num_ctx'] = int(s['num_ctx'])
    b['options'] = opts
    if s.get('keep_alive') is not None:
        b['keep_alive'] = s['keep_alive']              # how long the model stays loaded
    if s.get('think') is not None:
        b['think'] = bool(s['think'])                  # a thinking model's reasoning switch
    r = sess.post(f"{s['url']}/api/chat", json=b, timeout=(CONNECT_TIMEOUT, timeout))
    r.raise_for_status()
    out = r.json()
    if out.get('error'):
        raise RuntimeError(out['error'])
    return out.get('message', {}).get('content', '')


def _chat_openai(sess, s: dict, body: dict, timeout: float) -> str:
    system, msgs = _split_system(body.get('messages', []))
    system += _json_hint(body.get('format'))
    out = [{'role': 'system', 'content': system}] if system else []
    for m in msgs:
        imgs = m.get('images') or []
        if imgs:
            content = [{'type': 'text', 'text': str(m.get('content', ''))}] + [
                {'type': 'image_url', 'image_url': {'url': f'data:{_mime(b)};base64,{b}'}} for b in imgs]
        else:
            content = str(m.get('content', ''))
        out.append({'role': m.get('role', 'user'), 'content': content})
    opts = body.get('options') or {}
    req = {'model': s['model'], 'messages': out}
    if 'temperature' in opts:
        req['temperature'] = float(opts['temperature'])
    if 'seed' in opts:
        req['seed'] = int(opts['seed'])
    if opts.get('num_predict'):
        req['max_completion_tokens'] = int(opts['num_predict'])
    if body.get('format'):
        req['response_format'] = {'type': 'json_object'}
    base = (s.get('url') or CLOUD_URL['openai']).rstrip('/')
    headers = {'Authorization': f'Bearer {api_key(s)}'}
    url, limit = f'{base}/v1/chat/completions', (CONNECT_TIMEOUT, timeout)
    r = without_redirect(sess.post, url, json=req, headers=headers, timeout=limit)
    if r.status_code == 400 and 'temperature' in r.text and 'temperature' in req:
        req.pop('temperature')                       # some models only take the default
        r = without_redirect(sess.post, url, json=req, headers=headers, timeout=limit)
    r.raise_for_status()
    return _strip_fences(r.json()['choices'][0]['message'].get('content') or '')


def _chat_gemini(sess, s: dict, body: dict, timeout: float) -> str:
    system, msgs = _split_system(body.get('messages', []))
    system += _json_hint(body.get('format'))
    contents = []
    for m in msgs:
        parts = [{'text': str(m.get('content', ''))}] + [
            {'inline_data': {'mime_type': _mime(b), 'data': b}} for b in (m.get('images') or [])]
        contents.append({'role': 'model' if m.get('role') == 'assistant' else 'user', 'parts': parts})
    opts = body.get('options') or {}
    gen = {}
    if 'temperature' in opts:
        gen['temperature'] = float(opts['temperature'])
    if opts.get('num_predict'):
        gen['maxOutputTokens'] = int(opts['num_predict'])
    if body.get('format'):
        gen['responseMimeType'] = 'application/json'
    if 'flash' in s['model'] and not body.get('think'):
        gen['thinkingConfig'] = {'thinkingBudget': 0}   # thinking would eat a short answer's token budget
    req = {'contents': contents, 'generationConfig': gen}
    if system:
        req['systemInstruction'] = {'parts': [{'text': system}]}
    base = (s.get('url') or CLOUD_URL['gemini']).rstrip('/')
    r = without_redirect(sess.post, f"{base}/v1beta/models/{s['model']}:generateContent", json=req,
                         headers={'x-goog-api-key': api_key(s)}, timeout=(CONNECT_TIMEOUT, timeout))
    r.raise_for_status()
    cands = r.json().get('candidates') or []
    parts = (cands[0].get('content') or {}).get('parts', []) if cands else []
    return _strip_fences(''.join(p.get('text', '') for p in parts if not p.get('thought')))


def _chat_anthropic(sess, s: dict, body: dict, timeout: float) -> str:
    system, msgs = _split_system(body.get('messages', []))
    system += _json_hint(body.get('format'))
    out = []
    for m in msgs:
        blocks = [{'type': 'image', 'source': {'type': 'base64', 'media_type': _mime(b), 'data': b}}
                  for b in (m.get('images') or [])]
        blocks.append({'type': 'text', 'text': str(m.get('content', '')) or '.'})
        out.append({'role': 'assistant' if m.get('role') == 'assistant' else 'user', 'content': blocks})
    opts = body.get('options') or {}
    req = {'model': s['model'], 'messages': out, 'max_tokens': int(opts.get('num_predict') or 1024)}
    if system:
        req['system'] = system
    if 'temperature' in opts:
        req['temperature'] = float(opts['temperature'])
    base = (s.get('url') or CLOUD_URL['anthropic']).rstrip('/')
    r = without_redirect(sess.post, f'{base}/v1/messages', json=req, timeout=(CONNECT_TIMEOUT, timeout),
                         headers={'x-api-key': api_key(s), 'anthropic-version': '2023-06-01'})
    r.raise_for_status()
    return _strip_fences(''.join(b.get('text', '') for b in r.json().get('content', []) if b.get('type') == 'text'))


_CHAT = {'ollama': _chat_ollama, 'openai': _chat_openai, 'gemini': _chat_gemini, 'anthropic': _chat_anthropic}


class VlmPool(ServerPool):
    """kind 'vlms'. ``chat(body)`` takes an Ollama /api/chat body (messages with base64 ``images``, ``format``,
    ``options.temperature / num_predict``) and returns the answer text, from whichever server answered."""

    def chat(self, body: dict, timeout: float | None = None) -> str:
        def one(i, sess):
            s = self.servers[i]
            t = float(timeout or s.get('timeout') or DEFAULT_TIMEOUT['vlms'])
            if not self.cards:                          # a card's line settings only
                s = {k: v for k, v in s.items() if k not in CARD_ONLY}
            self._guard_key(s)
            return _CHAT[provider_of(s)](sess, s, body, t)
        return self.call(one)

    def planner_server(self) -> dict | None:
        """The first usable Ollama server (the SAGE planner talks to Ollama itself). Of a card, so that something falls
        back for the planner: the first one that answers, asked in order until one does."""
        usable = [i for i in self.order() if provider_of(self.servers[i]) == 'ollama']
        if not usable:
            return None
        if self.cards and len(usable) > 1:
            return self.servers[next((i for i in usable if self._answers(i)), usable[0])]
        return self.servers[usable[0]]

    def _answers(self, i: int) -> bool:
        """Is Ollama there? Only its version is asked."""
        try:
            requests.get(f"{self.servers[i]['url']}/api/version", timeout=(CONNECT_TIMEOUT, 3)).raise_for_status()
            return True
        except Exception as e:
            self.mark(i, 'down', _short(e, str(self.servers[i].get('url') or '')))
            return False


def make_pool(cid: str, kind: str, servers: list[dict], cooldown_sec: float = 60.0) -> ServerPool:
    return (VlmPool if kind == 'vlms' else ServerPool)(cid, kind, servers, cooldown_sec)


# ── facades the callers use ─────────────────────────────────────────────────

class PoolProxy:
    """visionserve Client / WhisperClient look-alike: each method call goes through the pool; plain attributes
    (``model``, ``url``, ``last_dropped``) come from the server that served the last call."""

    def __init__(self, pool: ServerPool):
        self._pool = pool

    @property
    def pool(self):
        return self._pool

    def _current(self):
        i = self._pool.last_used if self._pool.last_used is not None else (self._pool.primary() or 0)
        return self._pool.client(i)

    def ping(self) -> bool:
        return any(self._pool.check(i) for i in self._pool.enabled())

    @property
    def server_connected(self) -> bool:
        return self.ping()

    def close(self):
        self._pool.close()

    def __getattr__(self, name):
        if name.startswith('_'):
            raise AttributeError(name)
        attr = getattr(self._current(), name)
        if not callable(attr):
            return attr

        def call(*a, **kw):
            return self._pool.call(lambda i, c: getattr(c, name)(*a, **kw), what=name)
        return call


def vla_post(server: dict, session, path: str, payload=None, timeout=None):
    """POST ``<url><path>`` of one VLA server (its model sent as ``model``); the decoded JSON answer."""
    body = dict(payload or {})
    if server.get('model'):
        body['model'] = server['model']
    limit = float(timeout or server.get('timeout') or DEFAULT_TIMEOUT['vlas'])
    reply = session.post(f"{server['url']}{path}", json=body, timeout=(CONNECT_TIMEOUT, limit))
    reply.raise_for_status()
    return reply.json()


class VlaProxy(PoolProxy):
    """The client of a vlas connection: ``post(path, json)`` on the first server that answers."""

    def post(self, path: str, json=None, timeout=None):
        return self._pool.call(lambda i, session: vla_post(self._pool.servers[i], session, path, json, timeout), what=path)


def pool_llm(pool: VlmPool):
    """An LLMobj (``chat`` / ``chat_guide`` / history) whose requests go through the pool."""
    import cv2
    from .helpers import crop_image
    from .llm.llm_object import LLMobj, sampling_options

    class PoolLLM(LLMobj):
        def init(self, **_):
            self.pool = pool
            s = pool.servers[pool.primary() or 0]
            self.url = s.get('url', '')
            self.text_model = s.get('text_model') or s.get('model', '')
            self.vision_model = s.get('vision_model') or s.get('model', '')

        def make_msg(self, prompt, rgb=None, rgb_path=None, crop_roi=None, **kwargs):
            msg = kwargs['guide'].replace('COMMAND_HERE', prompt) if 'guide' in kwargs else prompt
            msg = {'role': 'user', 'content': msg}
            if rgb is not None or rgb_path is not None:
                rgb = cv2.imread(rgb_path)[..., ::-1] if rgb is None else rgb
                rgb = crop_image(im=rgb, crop_roi=crop_roi, keep_size=False)
                msg['images'] = [self.encode_b64(rgb=rgb)]
            return msg

        def send_msgs(self, msgs, **kwargs):
            body = {'messages': msgs, 'stream': False}
            if kwargs.get('format') is not None:
                body['format'] = kwargs['format']
            opts = sampling_options(None, kwargs)
            if opts:
                body['options'] = opts
            out = self.pool.chat(body)
            used = self.pool.last_used
            self.current_model = line_model(self.pool.servers[used], msgs) if used is not None else None
            return out

    return PoolLLM()


# ── tidying a site's connections.json ───────────────────────────────────────

TIDY_ID = {'vlms': 'vlm', 'visions': 'visionserve', 'voices': 'whisper'}


def _server_key(kind: str, s: dict) -> tuple:
    if kind == 'vlms':
        return provider_of(s), s.get('url', ''), s.get('model', '')
    return (s.get('url', ''), s.get('model', '') if kind == 'voices' else '')


def tidy_connections(items: list[dict]) -> tuple[list[dict], list[dict]]:
    """(new items, report) — every AI-server connection of a kind (vlms / visions / voices, and the older
    llm / visionserve / stt) merged into ONE connection of that kind (ids: vlm / visionserve / whisper), its
    servers in this order: the connection that already has the id first, then the others as they appear in the
    file, duplicates (same server and model) once. The new connection takes the place of the first one it
    replaces; every other item is kept as it is. The one vlms connection is the active one (the planner's).
    Pure: nothing is read or written."""
    groups: dict[str, list[dict]] = {}
    for it in items:
        t = it.get('type')
        kind = t if t in TIDY_ID else LEGACY_KIND.get(t)
        if kind:
            groups.setdefault(kind, []).append(it)
    out, report, placed = [], [], set()
    for it in items:
        t = it.get('type')
        kind = t if t in TIDY_ID else LEGACY_KIND.get(t)
        if not kind:
            out.append(it)
            continue
        if kind in placed:
            continue
        placed.add(kind)
        members = groups[kind]
        cid = TIDY_ID[kind]
        ident = lambda m: (m.get('config') or {}).get('agent_name') or m.get('name')
        members = sorted(members, key=lambda m: ident(m) != cid)          # stable: the one named cid first
        servers, seen = [], set()
        for m in members:
            conf = m.get('config') or {}
            ss = conf.get('servers') if m.get('type') in KINDS else legacy_servers(m['type'], conf)
            for s in ss or []:
                key = _server_key(kind, s)
                if key in seen:
                    continue
                seen.add(key)
                servers.append(dict(s, enabled=s.get('enabled', True)))
        conf = {'agent_name': cid, 'servers': servers}
        if kind == 'vlms':
            conf['is_active'] = True          # the only vlms connection: the planner's too
        out.append({'type': kind, 'name': cid, 'config': conf})
        report.append({'kind': kind, 'id': cid, 'replaces': [f"{ident(m)} ({m.get('type')})" for m in members],
                       'servers': [server_label(kind, s) for s in servers]})
    return out, report
