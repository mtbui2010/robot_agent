import uuid, time, threading, json, importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional

from ..connect import codecs as _codecs
from ..connect import legacy as _legacy
from . import connect_secrets as _secrets
from .typed_echo import without_typed
from .ai_cards.names import LOCKED_CARDS
from .shared_json import SharedJson, keyed, merge_list

# Persisted connections.json files may embed `from pyconnect...` snippets and
# dotted paths from before the connect layer was absorbed — keep them loading.
_legacy.install()


def _device_name(config: dict, default: str = '?') -> str:
    """The connection's name for messages (agent_name, else conn_name)."""
    return str(config.get('agent_name') or config.get('conn_name') or default)


def _resolve_dotted(path: str):
    """Resolve a dotted (or slashed) path to a Python object.

    Examples:
        'robot_agent.connect.ros.codecs.encode_imgmsg'  -> function
        'sensor_msgs/msg/Image'               -> class
        'rosinterfaces.srv.SendStringData'    -> class
    """
    parts = path.replace('/', '.').split('.')
    for i in range(len(parts) - 1, 0, -1):
        try:
            mod = importlib.import_module('.'.join(parts[:i]))
        except ImportError:
            continue
        obj = mod
        try:
            for p in parts[i:]:
                obj = getattr(obj, p)
            return obj
        except AttributeError:
            continue
    raise ImportError(f'Cannot resolve: {path}')


ConnectType = Literal['ros_service', 'ros_topic', 'ros_action', 'webrtc', 'llm',
                      'tcp', 'zmq', 'websocket', 'http', 'visionserve', 'switchbot', 'stt',
                      'vlms', 'visions', 'voices', 'vlas']
# AI servers (connect/pool.py): one connection = one role served by an ordered list
# of servers with fallback. `llm` / `visionserve` / `stt` are the older one-server
# forms of the same three kinds and keep working.
POOL_KINDS = ('vlms', 'visions', 'voices', 'vlas')       # the connections that are AI role cards


@dataclass
class ConnectEntry:
    id: str
    name: str
    type: ConnectType
    config: dict
    client: Any = field(default=None, repr=False)
    connected: bool = False
    error: str = ''
    last_checked: float = field(default_factory=time.time)
    is_camera: bool = False
    pool: Any = field(default=None, repr=False)     # ServerPool (vlms / visions / voices, and the legacy forms)


def _guard_name(config: dict) -> dict:
    """The connection's ``guard`` key (a registered guard's name) as an agent option; passed as it is, never compiled."""
    return {'guard': config['guard']} if config.get('guard') else {}


def _conn_key(item: dict) -> str:
    """A saved connection's identity: its agent id, else type + name."""
    c = item.get('config') or {}
    return c.get('agent_name') or c.get('conn_name') or f"{item.get('type')}:{item.get('name')}"


class DeviceManager:
    def __init__(self, data_dir: Path, node_name: str = 'robot_agent', robot_pkg: str = ''):
        self._node_name = node_name
        self.robot_pkg = robot_pkg          # whose AI_CARDS opt it in ('' = none: no cards at all)
        self.card_lock = threading.RLock()  # one card edit (check, then write) at a time
        self._keep_file = False             # connections.json could not be read: a start does not write it
        self.set_data_dir(data_dir)
        self._connects: dict[str, ConnectEntry] = {}
        self._ros_node = None
        self._lock = threading.Lock()
        self._loading = False  # suppresses _save() during load_saved()
        # Cached reachability: every open dashboard polls /connects/status every
        # 10 s and a probe actively pings each device, so the cost used to scale
        # with the number of browsers. See get_status().
        self._status_cache: dict[str, bool] | None = None
        self._status_ts   = 0.0
        self._status_ttl  = 5.0
        self._status_gen  = 0            # bumped whenever the device set changes
        self._status_lock = threading.Lock()

    # ------------------------------------------------------------------
    # ROS2 node (lazy, shared across all ROS clients)
    # ------------------------------------------------------------------
    def _get_ros_node(self):
        if self._ros_node is None:
            from ..connect.ros.node import CustomNode
            self._ros_node = CustomNode(name=self._node_name, num_callbackgroup=4)
            self._ros_node.spin(run_thread=True)
            from . import estop
            estop.announce_on(self._ros_node)       # early: a controller must be matched before the first press
        return self._ros_node

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------
    def scan_ros(self) -> dict:
        from ..connect.ros.node import get_ros2_node_names_and_types
        self._get_ros_node()  # ensure node is spinning — required to see other nodes
        return get_ros2_node_names_and_types()

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @staticmethod
    def _compile_run_func(config: dict):
        """Compile a server-side ``run_func`` from a source string in config.

        Shared by the tcp / zmq / websocket / http server branches. Returns
        ``None`` when no (valid) source is provided, so the server falls back
        to echoing the request.
        """
        code = config.get('run_func')
        if not (isinstance(code, str) and code.strip()):
            return None
        # 'codec:<name>' / 'pkg.module:func', else legacy inline source
        return _codecs.resolve(code, 'run_func', _device_name(config), inline='always')

    def add_connect(self, conn_type: ConnectType, name: str, config: dict) -> tuple[str, str]:
        agent_name = config.get('agent_name') or config.get('conn_name') or str(uuid.uuid4())[:8]
        entry = ConnectEntry(id=agent_name, name=name, type=conn_type, config=config)
        typed = dict(config, name=name)      # as typed: the branches below change `config`
        error = ''
        try:
            _secrets.check_urls(config)      # before anything is sent
            if 'ros' in conn_type:
                is_client = config.get('is_client', True)
                if is_client:
                    if 'topic' in conn_type:
                        from ..connect.ros.configs import get_sub_configs
                        get_configs_func = get_sub_configs
                    elif 'action' in conn_type:
                        from ..connect.ros.configs import get_action_client_configs
                        get_configs_func = get_action_client_configs
                    else:
                        from ..connect.ros.configs import get_service_client_configs
                        get_configs_func = get_service_client_configs
                else:
                    if 'topic' in conn_type:
                        from ..connect.ros.configs import get_pub_configs
                        get_configs_func = get_pub_configs
                    elif 'action' in conn_type:
                        from ..connect.ros.configs import get_action_server_configs
                        get_configs_func = get_action_server_configs
                    else:
                        from ..connect.ros.configs import get_service_server_configs
                        get_configs_func = get_service_server_configs

                overrides = {}
                for key in ('data_interface', 'encode_func', 'decode_func',
                            'cancel_func', 'timeout', 'fail_on_abort'):
                    val = config.get(key)
                    if not val:
                        continue
                    if isinstance(val, str):
                        # 'codec:<name>' / 'pkg.module:func' / dotted path, else
                        # legacy inline source (def / lambda) for the *_func keys
                        inline = ('always' if key in ('encode_func', 'decode_func', 'cancel_func')
                                  and ('def ' in val or 'lambda ' in val) else 'never')
                        overrides[key] = _codecs.resolve(val, key, _device_name(config, agent_name),
                                                         inline=inline)
                    else:
                        overrides[key] = val

                # Builder defaults fill only what the connection left out; the
                # rosinterfaces string type is imported only when data_interface is.
                ros_cfg = get_configs_func(agent_name=agent_name, conn_name=config['conn_name'],
                                           **overrides, **_guard_name(config))

                node = self._get_ros_node()
                node.add_agent(**ros_cfg)
                entry.client = node.agents[agent_name]
                entry.connected = True
                entry.is_camera = bool(config.get('is_camera', False))

            elif conn_type == 'webrtc':
                import asyncio
                from ..connect.webrtc.client import WebRTCClient
                try:
                    asyncio.get_event_loop()
                except RuntimeError:
                    asyncio.set_event_loop(asyncio.new_event_loop())
                client = WebRTCClient(host=config['host'], port=config.get('port', 8443))
                entry.is_camera = bool(config.get('is_camera', False))
                entry.client = client
                entry.connected = (
                    self._tcp_reachable(config['host'], config.get('port', 8443))
                    if entry.is_camera else client.connected
                )

            elif conn_type in POOL_KINDS and (conn_type != 'vlas' or self.cards_on):
                self._connect_pool(entry, config)

            elif conn_type == 'llm':
                self._connect_llm(entry, config)

            elif conn_type == 'tcp':
                host = config.get('host', 'localhost')
                port = int(config.get('port', 8888))
                if config.get('is_client', True):
                    from ..connect.tcp_ip.client import TcpIpClient
                    client = TcpIpClient(host=host, port=port)
                    entry.client = client
                    entry.connected = client.server_connected
                else:
                    from ..connect.tcp_ip.server import TcpIpServer
                    run_func = self._compile_run_func(config)
                    server = TcpIpServer(host=host, port=port, run_func=run_func)
                    server.spin(run_thread=True)
                    entry.client = server
                    entry.connected = True

            elif conn_type == 'zmq':
                host = config.get('host', 'localhost')
                port = int(config.get('port', 8888))
                if config.get('is_client', True):
                    from ..connect.zmq.client import ZmqClient
                    client = ZmqClient(host=host, port=port,
                                       timeout=config.get('timeout', 10000))
                    entry.client = client
                    entry.connected = client.server_connected
                else:
                    from ..connect.zmq.server import ZmqServer
                    server = ZmqServer(host=host, port=port,
                                       run_func=self._compile_run_func(config))
                    server.spin(run_thread=True)
                    entry.client = server
                    entry.connected = True

            elif conn_type == 'websocket':
                host = config.get('host', 'localhost')
                port = int(config.get('port', 8888))
                if config.get('is_client', True):
                    from ..connect.websocket.client import WebSocketClient
                    client = WebSocketClient(
                        host=host, port=port,
                        path=config.get('path', '/'),
                        secure=bool(config.get('secure', False)),
                        timeout=config.get('timeout', 10.0),
                    )
                    entry.client = client
                    entry.connected = client.server_connected
                else:
                    from ..connect.websocket.server import WebSocketServer
                    server = WebSocketServer(host=host, port=port,
                                             run_func=self._compile_run_func(config))
                    server.spin(run_thread=True)
                    entry.client = server
                    entry.connected = True

            elif conn_type == 'http':
                if config.get('is_client', True):
                    from ..connect.http.client import HttpClient
                    token = _secrets.http_token(config)
                    client = HttpClient(
                        url=config.get('url', ''),
                        method=config.get('method', 'POST'),
                        headers=config.get('headers'),
                        token=token,
                        timeout=config.get('timeout', 30.0),
                    )
                    entry.client, entry.is_camera = client, bool(config.get('is_camera'))  # camera: reads `rgb`
                    entry.connected = client.server_connected
                else:
                    from ..connect.http.server import HttpServer
                    server = HttpServer(
                        host=config.get('host', '0.0.0.0'),
                        port=int(config.get('port', 8888)),
                        run_func=self._compile_run_func(config),
                        path=config.get('path', '/run'),
                    )
                    server.spin(run_thread=True)
                    entry.client = server
                    entry.connected = True

            elif conn_type == 'visionserve':
                self._connect_visionserve(entry, config)

            elif conn_type == 'stt':
                # Speech-to-text server (Whisper, OpenAI-compatible API) used by
                # the HRI skills for both the robot's and the dashboard's mic.
                from ..connect.stt import WhisperClient
                if not str(config.get('url', '')).strip():
                    raise ValueError('url is required, e.g. http://192.168.0.6:8000')
                client = WhisperClient(url=config['url'], model=config.get('model', ''),
                                       timeout=config.get('timeout', 30.0))
                entry.client = client
                entry.connected = client.ping()
                if not entry.connected:
                    entry.error = "url: no answer from the server's /health"

            elif conn_type == 'switchbot':
                # A SwitchBot Bot (BLE button pusher). Config only — the robot's
                # skill does the BLE (the robot's skills/switchbot.py): {mac, loc,
                # default}. Status polling must not scan BLE every 10 s per
                # browser, so "connected" means "configured".
                import re as _re
                import types as _types
                mac = str(config.get('mac', '')).strip().upper()
                if not _re.fullmatch(r'([0-9A-F]{2}:){5}[0-9A-F]{2}', mac):
                    raise ValueError('mac must look like AA:BB:CC:DD:EE:FF')
                config['mac'] = mac
                config['loc'] = str(config.get('loc') or name).strip()
                config['default'] = bool(config.get('default', False))
                # Other names for the place (세탁실 …): turn_light::loc and qa's
                # "세탁실 불 켜줘" match them too.
                al = config.get('aliases') or []
                if isinstance(al, str):
                    al = al.split(',')
                config['aliases'] = [str(a).strip() for a in al if str(a).strip()]
                entry.client = _types.SimpleNamespace(mac=mac, loc=config['loc'])
                entry.connected = True
                if config['default']:
                    # One default device: the skill's `loc` when none is given.
                    with self._lock:
                        for other in self._connects.values():
                            if other.type == 'switchbot' and other.id != agent_name:
                                other.config['default'] = False

        except Exception as e:
            entry.connected = False
            entry.error = str(e)
            error = str(e)

        # a message names the field, never what was typed into it
        error, entry.error = without_typed(error, typed), without_typed(entry.error, typed)
        self._register(entry)
        return agent_name, error

    def _register(self, entry: 'ConnectEntry') -> None:
        """List and save *entry*. A refused one is not saved; one read from the file stays listed with its error."""
        if not self._loading and _secrets.url_refusal(entry.config):
            return
        with self._lock:
            self._connects[entry.id] = entry
        if entry.type in POOL_KINDS and self.cards_on and not self._loading:
            self._keep_card(entry.id)                               # the user has the card (again)
        self._invalidate_status()
        self._save()

    def _keep_card(self, name: str) -> None:
        """A card that exists is no longer dismissed."""
        from .ai_cards import declared as _declared
        _declared.undismiss(self._data_dir, name)

    def _connect_pool(self, entry: 'ConnectEntry', config: dict) -> None:
        """An AI role card. No network here: servers are tried when called, probed by the status poll and loaded by
        warmup_servers."""
        from ..connect import pool as _pool
        config['servers'] = _pool.without_secrets(config.get('servers'))     # also of lines refused below
        config['servers'] = _pool.normalize_servers(entry.type, config['servers'])
        entry.pool = _pool.make_pool(entry.id, entry.type, config['servers'], config.get('cooldown_sec') or 60)
        entry.pool.cards = self.cards_on                            # the line settings and the planner's probe
        if entry.type == 'vlms':
            entry.client = _pool.pool_llm(entry.pool)
        else:
            entry.client = (_pool.VlaProxy if entry.type == 'vlas' else _pool.PoolProxy)(entry.pool)
        entry.connected = True

    @staticmethod
    def _connect_llm(entry: 'ConnectEntry', config: dict) -> None:
        """Build the LLM client. A wrong configuration (ValueError) is refused; a server that is down or lacks its
        model (Ollama 404) is saved anyway with `entry.error` set, and reported as a warning (save_warning)."""
        from ..connect.llm import init_llm_client
        internal = {'agent_name', 'conn_name', 'conn_type'}       # bookkeeping keys, not client settings
        llm_cfg = {k: v for k, v in config.items() if k not in internal}
        try:
            entry.client = init_llm_client(cfg=llm_cfg)
            entry.connected = True
        except ValueError:
            raise
        except Exception as e:
            entry.connected = False
            entry.error = str(e)

    @staticmethod
    def _connect_visionserve(entry: 'ConnectEntry', config: dict) -> None:
        """Inference client only (the server is the visionserve binary). A server that does not answer is saved
        anyway with `entry.error` set, and reported as a warning (save_warning)."""
        from visionserve import Client, VisionServeError
        url = config.get('url', 'http://localhost:11435')
        try:
            entry.client = Client(url)
            entry.connected = entry.client.health()['status'] == 'ok'
        except VisionServeError as e:
            entry.error = str(e)          # add_connect takes the typed values out of it
            print(f'[DeviceManager] visionserve does not answer ({type(e).__name__})')
        else:
            if not entry.connected:
                entry.error = 'url: the visionserve server is not healthy'

    def save_warning(self, cid: str, error: str) -> str:
        """What to tell the operator after a save that WAS made but whose server does not answer (down, model
        not pulled): the entry's own error; also why a line's key is not sent. '' when the save itself failed
        (`error` is then reported as an error) or when the connection works."""
        entry = self._connects.get(cid)
        if error or entry is None:
            return ''
        return _secrets.key_warning(entry) or ('' if entry.connected else entry.error)

    def remove_connect(self, cid: str) -> bool:
        with self._lock:
            if cid not in self._connects:
                return False
            entry = self._connects.pop(cid)
        if entry.type in POOL_KINDS and self.cards_on:
            from .ai_cards import declared as _declared
            _declared.dismiss(self._data_dir, self.robot_pkg, cid)      # deleted or renamed: do not create it again
        if self._ros_node is not None and entry.type in ('ros_service', 'ros_topic', 'ros_action'):
            self._ros_node.agents.pop(cid, None)
        if entry.pool is not None:
            entry.pool.close()
        if entry.type in ('tcp', 'zmq', 'websocket', 'http', 'visionserve') and entry.client is not None:
            try:
                if entry.config.get('is_client', True):
                    entry.client.close()
                else:
                    entry.client.stop()
            except Exception as e:
                print(f'[DeviceManager] Error closing a {entry.type} connection: {type(e).__name__}')
        self._invalidate_status()
        self._save()
        return True

    def with_stored_secrets(self, conn_type: str, config: dict) -> dict:
        """*config* of a save that names an existing connection, with the secrets it does not replace."""
        cid = config.get('agent_name') or config.get('conn_name')
        return _secrets.with_stored(self._connects.get(cid), conn_type, config)

    def update_connect(self, cid: str, name: str, config: dict, clear_secrets=()) -> tuple[str, str]:
        with self._lock:
            entry = self._connects.get(cid)
        if entry is None:
            return cid, 'Client not found'
        conn_type_ = entry.type
        if self.cards_on and conn_type_ in POOL_KINDS and entry.config.get('aliases') and 'aliases' not in config:
            config = dict(config, aliases=entry.config['aliases'])      # an editor that does not know them
        config = _secrets.with_stored(entry, conn_type_, config, clear_secrets)
        refused = _secrets.url_refusal(config)
        if refused:
            return cid, refused                  # the stored connection stays as it is
        new_id, error = self.add_connect(conn_type=conn_type_, name=name, config=config)
        if new_id != cid:
            self.remove_connect(cid)
        return new_id, error

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------
    def get_all(self) -> list[dict]:
        with self._lock:
            return [self._to_dict(e) for e in self._connects.values()]

    def get_connect(self, cid: str) -> Optional[ConnectEntry]:
        return self._connects.get(self.resolve_id(cid))

    # ------------------------------------------------------------------
    # AI role cards (docs/ai_cards.md)
    # ------------------------------------------------------------------
    @property
    def cards_on(self) -> bool:
        """Does the robot opt in to the AI role cards (declare ``AI_CARDS``)? If not, everything here is as without."""
        if not self.robot_pkg:
            return False
        from .ai_cards import declared as _declared
        return _declared.opted_in(self.robot_pkg)

    @property
    def main_card(self) -> str:
        """The mandatory card every step without a card of its own uses: ``vlm`` (``llm`` is its alias)."""
        from .ai_cards.names import MAIN_LLM
        return MAIN_LLM

    def resolve_id(self, name: str) -> str:
        """*name*, or the card that lists it as an alias (an older connection id). A real connection wins."""
        if name in self._connects or not self.cards_on:
            return name
        with self._lock:
            return next((e.id for e in self._connects.values()
                         if e.type in POOL_KINDS and name in (e.config.get('aliases') or [])), name)

    def card_entry(self, name: str) -> Optional[ConnectEntry]:
        """The card *name* (aliases count), None when there is none."""
        if not self.cards_on:
            return None
        entry = self.get_connect(name)
        return entry if entry is not None and entry.type in POOL_KINDS else None

    def card_entries(self) -> list:
        """Every card of the location, ``llm`` first."""
        if not self.cards_on:
            return []
        with self._lock:
            cards = [e for e in self._connects.values() if e.type in POOL_KINDS]
        return sorted(cards, key=lambda e: e.id != self.main_card)

    def is_locked(self, cid: str) -> bool:
        entry = self._connects.get(cid)
        return self.cards_on and cid in LOCKED_CARDS and entry is not None and entry.type == 'vlms'

    def get_all_ids(self) -> dict:
        """``{connection id: type}``."""
        with self._lock:
            return {cid: e.type for cid, e in self._connects.items()}

    def declared_cards(self) -> dict:
        from .ai_cards import declared as _declared
        return _declared.declared_cards(self.robot_pkg)

    @property
    def location_dir(self) -> Path:
        return self._data_dir

    def saved_connect(self, cid: str) -> Optional[dict]:
        """`{type, name, config}` of connection `cid` as saved in
        connections.json, connected or not. At startup `load_saved` connects
        them one by one and an unreachable host holds the rest up (~20 s on
        the first robot): a skill run meanwhile found no 'vlm' and fell back to another
        model."""
        saved = keyed(self._store.base or [], _conn_key)
        item = saved.get(cid)
        if item is None and self.cards_on:
            item = next((it for it in saved.values() if cid in ((it.get('config') or {}).get('aliases') or [])), None)
        return dict(item) if isinstance(item, dict) else None

    def stt_client(self, name: str | None = None):
        """The speech-to-text client: connection `name`, else the `stt` card; None when there is none. A robot without
        cards takes the first speech connection; one with cards never does (no fallback)."""
        if not self.cards_on:
            return self._stt_without_cards(name)
        for wanted in (name, 'stt'):
            entry = self.get_connect(wanted) if wanted else None
            if entry is not None and entry.type in ('stt', 'voices') and entry.client is not None:
                return entry.client
        return None

    def switchbots(self) -> list[dict]:
        """[{id, mac, loc, aliases, default}] of the configured SwitchBot connections."""
        with self._lock:
            return [{'id': e.id, 'mac': e.config.get('mac', ''), 'loc': e.config.get('loc', e.name),
                     'aliases': list(e.config.get('aliases') or []),
                     'default': bool(e.config.get('default', False))}
                    for e in self._connects.values() if e.type == 'switchbot' and e.client is not None]

    def _stt_without_cards(self, name: str | None):
        """Connection *name*, else the first speech connection."""
        with self._lock:
            if name and name in self._connects and self._connects[name].type in ('stt', 'voices'):
                return self._connects[name].client
            return next((e.client for e in self._connects.values()
                         if e.type in ('voices', 'stt') and e.client is not None), None)

    def get_client(self, name: str) -> Any:
        # Special alias: 'llm' resolves to whichever type='llm' entry is
        # marked active in its config. Falls back to the first connected llm
        # entry so legacy callers still get something usable.
        if name == 'llm' and name not in self._connects and not self.cards_on:      # with cards: only the card or its alias
            llm_entries = [e for e in self._connects.values() if e.type in ('llm', 'vlms')]
            active = next((e for e in llm_entries if e.config.get('is_active')), None)
            if active is None:
                active = next((e for e in llm_entries if e.connected), None)
            return active.client if active is not None else None
        entry = self.get_connect(name)
        return entry.client if entry is not None else None

    def _llm_entry(self, card: Optional[str]) -> Optional[ConnectEntry]:
        """The vlms card *card*, else the main card. A robot with cards has no other LLM (None); one without cards
        uses its active LLM connection."""
        main = self.main_card
        for name in (card or main, main):
            entry = self.card_entry(name)
            if entry is not None and entry.type == 'vlms' and entry.pool is not None and (
                    name == main or entry.pool.enabled()):
                return entry
        if self.cards_on:                                   # no fallback to an older connection
            return None
        llm_entries = [e for e in self._connects.values() if e.type in ('llm', 'vlms')]
        active = next((e for e in llm_entries if e.config.get('is_active')), None)
        return active or next((e for e in llm_entries if e.connected), None)

    def active_llm_config(self, card: Optional[str] = None) -> dict:
        """The LLM config of the card *card* (the main card when the location has no such card), or ``{}``: what the planner
        runs on when no explicit ``_llm_cfg`` was set. It lives in ``connections.json``, so it survives a restart."""
        active = self._llm_entry(card)
        if active is None:
            return {}
        if active.type == 'vlms':
            # init_llm_client('pool') → the pool's LLMobj (fallback on every call);
            # url / model: the first Ollama server that answers, for the SAGE planner,
            # which talks to Ollama itself and keeps it for its run.
            s = active.pool.planner_server() or {}
            out = {'name': 'pool', 'connection': active.id}
            if self.cards_on:
                out['card'] = True              # a model named elsewhere must not use it
            out.update({k: s[k] for k in ('url', 'model', 'num_ctx') if s.get(k)})
            if self.cards_on:                       # a client built from this config needs the same settings
                out.update({k: s[k] for k in ('text_model', 'vision_model') if s.get(k)})
                if s.get('full_llm_config'):
                    out.update({k: s[k] for k in ('think', 'timeout') if s.get(k) is not None})
            return out
        # Keep `name` — `init_llm_client` reads it as the backend id
        # (llama/chatgpt/…); only drop the connection-plumbing keys. Mirrors the
        # filtering used when the connection itself is initialised.
        _INTERNAL = {'agent_name', 'conn_name', 'conn_type', 'is_active'}
        return {k: v for k, v in active.config.items() if k not in _INTERNAL}

    def note_planner_call(self, url: str, model: str, sec: float, error: Optional[Exception] = None) -> None:
        """The SAGE planner talked to Ollama itself: record it on the card line it used (``plan``, else the main card)."""
        entry = self._llm_entry('plan') if self.cards_on else None
        if entry is not None and entry.type == 'vlms' and entry.pool is not None:
            entry.pool.note_direct(url, model, sec, error)

    def set_active(self, cid: str) -> bool:
        """Mark a single type='llm' entry as active and clear the flag on its
        peers. Persists immediately. Returns False if `cid` is not an llm entry."""
        with self._lock:
            target = self._connects.get(cid)
            if target is None or target.type not in ('llm', 'vlms'):
                return False
            for e in self._connects.values():
                if e.type in ('llm', 'vlms'):
                    e.config['is_active'] = (e.id == cid)
        self._save()
        return True

    # ------------------------------------------------------------------
    # AI server pools (connect/pool.py)
    # ------------------------------------------------------------------
    def pools(self) -> list[tuple[str, str, Any]]:
        """[(kind, connection id, ServerPool)] of every AI-server connection — the
        vlms / visions / voices / vlas pools, and a one-server pool for each older
        llm / visionserve / stt connection (made on first use)."""
        from ..connect import pool as _pool
        out = []
        with self._lock:
            entries = list(self._connects.values())
        for e in entries:
            if e.type in POOL_KINDS:
                if e.pool is not None:           # None: the servers did not validate (see entry.error)
                    out.append((e.type, e.id, e.pool))
            elif e.type in _pool.LEGACY_KIND:
                if e.pool is None:
                    try:
                        e.pool = _pool.make_pool(e.id, _pool.LEGACY_KIND[e.type],
                                                 _pool.legacy_servers(e.type, e.config))
                    except Exception:
                        continue
                out.append((_pool.LEGACY_KIND[e.type], e.id, e.pool))
        return out

    def servers_status(self) -> dict[str, dict]:
        """{connection id: {level, using, servers: [...]}} from what is known (no probing)."""
        return {cid: p.status() for _, cid, p in self.pools()}

    @staticmethod
    def _probe_pool(pool) -> str:
        """Probe every enabled server at once (one slow host must not hold up the
        others); the pool's level after."""
        from concurrent.futures import ThreadPoolExecutor
        idx = pool.enabled()
        if idx:
            with ThreadPoolExecutor(max_workers=len(idx)) as ex:
                list(ex.map(pool.check, idx))
        return pool.level()

    def _invalidate_status(self) -> None:
        """Drop the cached reachability — a device was added, removed, or the
        whole set was swapped by a location switch."""
        self._status_gen += 1
        self._status_cache = None

    def get_status(self, max_age: float | None = None) -> dict[str, bool]:
        """Reachability of every device, cached for `_status_ttl` seconds.

        A probe pings every device (a 1 s TCP connect for an unreachable webrtc
        camera, a real request for http/visionserve), and each open dashboard
        asks for this every 10 s — so uncached, the probing cost grew with the
        number of browsers watching the robot. Pass `max_age=0` to force a
        fresh probe.
        """
        ttl = self._status_ttl if max_age is None else max_age
        cache = self._status_cache
        if cache is not None and (time.time() - self._status_ts) < ttl:
            return dict(cache)

        if not self._status_lock.acquire(blocking=False):
            # Someone else is probing right now: serve what we have rather than
            # queueing browsers behind a probe that can take seconds.
            cache = self._status_cache
            if cache is not None:
                return dict(cache)
            with self._status_lock:      # nothing cached yet — wait for theirs
                return dict(self._status_cache or {})
        try:
            gen = self._status_gen
            out = self._probe_status()
            if gen == self._status_gen:  # devices unchanged while probing
                self._status_cache, self._status_ts = out, time.time()
            return dict(out)
        finally:
            self._status_lock.release()

    def _probe_status(self) -> dict[str, bool]:
        with self._lock:
            entries = list(self._connects.values())
        out = {}
        for e in entries:
            e.connected = self._ping(e)
            e.last_checked = time.time()
            out[e.id] = e.connected
        return out

    @staticmethod
    def _tcp_reachable(host: str, port: int, timeout: float = 1.0) -> bool:
        import socket
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            return False

    def _ping(self, entry: ConnectEntry) -> bool:
        try:
            if entry.type == 'webrtc':
                if entry.is_camera:
                    host = entry.config.get('host', '')
                    port = entry.config.get('port', 8443)
                    return self._tcp_reachable(host, port)
                return entry.client.connected
            elif entry.type in ('ros_service', 'ros_action'):
                return getattr(entry.client, 'connected', False)
            elif entry.type == 'ros_topic':
                return entry.client.rev_data is not None
            elif entry.type in POOL_KINDS:
                return self._probe_pool(entry.pool) != 'error'
            elif entry.type == 'llm':
                return True
            elif entry.type == 'switchbot':
                return entry.client is not None      # configured; BLE is not polled from here
            elif entry.type == 'stt':
                return bool(entry.client.ping())
            elif entry.type in ('tcp', 'zmq', 'websocket', 'http', 'visionserve'):
                if not entry.config.get('is_client', True):
                    return bool(getattr(entry.client, 'active', False))
                # HTTP / visionserve are stateless — actively re-check reachability.
                if entry.type in ('http', 'visionserve') and hasattr(entry.client, 'ping'):
                    return bool(entry.client.ping())
                if entry.type == 'visionserve':          # visionserve's Client has health(), no ping()
                    return (entry.client.health() or {}).get('status') == 'ok'
                return bool(getattr(entry.client, 'server_connected', False))
        except Exception:
            return False
        return False

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def _save(self):
        """Merge this process's connections into the site's connections.json.

        A site may be used by more than one machine (see presence.py). The file
        used to be rewritten from memory, dropping a connection another machine
        added meanwhile. Now it is merged (shared_json.py): connections this
        process added / edited / removed win, the rest is kept. A connection
        another machine added is NOT connected here (that takes a restart or a
        site switch) but is carried along untouched."""
        if self._loading:
            return
        with self._lock:
            held = keyed([{'type': e.type, 'name': e.name, 'config': e.config}
                          for e in self._connects.values()], _conn_key)
        with self._save_lock:
            self._known |= set(held)
            # Start from the file's order; a connection this process never held
            # (another machine's) is passed through as it was.
            mine = {}
            for k, it in keyed(self._store.base, _conn_key).items():
                if k in held:
                    mine[k] = held[k]
                elif k not in self._known:
                    mine[k] = it
            for k, it in held.items():
                mine.setdefault(k, it)
            try:
                self._store.save(list(mine.values()))
            except Exception as e:
                print(f'[DeviceManager] Could not save devices: {e}')

    def set_data_dir(self, new_data_dir: Path):
        """Repoint persistence at a new directory without touching the live
        connections (used by rename, where the files move with the dir)."""
        self._data_dir = Path(new_data_dir)
        self._persist_file = self._data_dir / 'connections.json'
        base = getattr(getattr(self, '_store', None), 'base', None)
        self._store = SharedJson(self._persist_file, merge=merge_list(_conn_key))
        self._store.base = base
        if not hasattr(self, '_known'):
            self._known: set = set()         # connection keys this process has held
            self._save_lock = threading.RLock()

    def _teardown_all(self):
        """Disconnect and forget every device, keeping the shared ROS node
        alive. Does NOT persist — callers repoint + reload right after."""
        with self._lock:
            entries = list(self._connects.values())
            self._connects = {}
        self._invalidate_status()
        for e in entries:
            try:
                if self._ros_node is not None and e.type in ('ros_service', 'ros_topic', 'ros_action'):
                    self._ros_node.agents.pop(e.id, None)
                elif e.type == 'tcp' and e.client is not None:
                    if e.config.get('is_client', True):
                        e.client.close()
                    else:
                        e.client.stop()
                elif e.type == 'webrtc' and e.client is not None:
                    close = getattr(e.client, 'close', None)
                    if callable(close):
                        close()
            except Exception as ex:
                print(f'[DeviceManager] Error tearing down {e.id}: {ex}')

    def reload_from(self, new_data_dir: Path):
        """Hot-switch to a new connections.json: tear down current devices,
        repoint, then reconnect everything from the new file. Reuses the
        existing ROS node (rclpy can't be re-initialised per switch)."""
        self._teardown_all()
        self.set_data_dir(new_data_dir)
        self.load_saved()

    def _prepare_cards(self, data):
        """*data* (the saved list, None without a file) with older connections turned into cards and the robot's
        missing cards added (core/ai_cards/boot.py); saved when that changed something. Nothing for a robot without
        ``AI_CARDS``; nothing is written when the file cannot be read."""
        self._keep_file = False
        if not self.cards_on:
            return data
        try:
            from .ai_cards import boot as _boot    # lazy: it loads the HTTP client
            why = _boot.unreadable(self._persist_file, self._data_dir)
            if why:
                self._keep_file = True
                print(f'[DeviceManager] {self._persist_file.name}: {why}; no AI card is made or changed')
                return data
            wanted = _boot.prepare(data or [], self.robot_pkg, self._data_dir)
            if wanted is None:
                return data
            if wanted != (data or []):
                data = self._store.save(wanted)
            _boot.finish(self._data_dir)
        except Exception as e:                  # noqa: BLE001 - the connections as saved still load
            print(f'[DeviceManager] Could not prepare the AI cards: {e}')
        return data

    def load_saved(self):
        data = self._store.read()            # falls back to connections.json.bak
        self._known = set(keyed(data, _conn_key)) if isinstance(data, list) else set()
        data = self._prepare_cards(data)
        if not isinstance(data, list):
            if data is not None:
                print('[DeviceManager] Could not load saved devices: not a list')
            return
        self._known |= set(keyed(data, _conn_key))
        self._loading = True
        ids = {}                             # position in the file -> connection id
        try:
            # cards first: they open nothing, and a skill must not wait for an unreachable camera to find one
            first = self.cards_on
            for n, item in sorted(enumerate(data), key=lambda pair: first and pair[1]['type'] not in POOL_KINDS):
                ids[n], error = self.add_connect(conn_type=item['type'], name=item['name'], config=item['config'])
                status = 'ok' if not error else f'error: {error}'
                print(f"[DeviceManager] Restored '{item['name']}' ({item['type']}) — {status}")
            with self._lock:                 # listed in the order of the file
                order = [ids[n] for n in sorted(ids)]
                self._connects = {k: self._connects[k] for k in [*order, *self._connects] if k in self._connects}
        finally:
            self._loading = False
            if not self._keep_file:
                self._save()
        if self.cards_on:
            from .ai_cards import keys as _keys
            _keys.load_keys(self)                    # keys pasted in a card survive a restart
            from .ai_cards import problems as _problems
            for problem in _problems.card_problems(self):           # the mandatory card is checked like every start
                print(f'[ai_cards] WARNING: {problem}')

    def _to_dict(self, e: ConnectEntry) -> dict:
        return {
            'id': e.id,
            'name': e.name,
            'type': e.type,
            'config': e.config,
            'connected': e.connected,
            'is_camera': e.is_camera,
            'is_active': bool(e.config.get('is_active', False)) if e.type in ('llm', 'vlms') else False,
            'error': e.error,
            'last_checked': e.last_checked,
            **({'servers': e.pool.status()} if e.pool is not None else {}),
        }
