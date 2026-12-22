"""Who may command a robot over HTTP: which computers and which browser pages (docs/safety.md "Who may command").

Stdlib only, no package imports: robot_fleet holds an identical copy, and `make api-*` runs this file as a script.

1. The caller's address (the TCP peer, never ``X-Forwarded-*``) must be loopback, private or link-local.
2. A program sends no ``Origin`` and is then allowed. A browser page is allowed when its origin is in the trusted list, or
   when it is served from the very host the request is addressed to and no outside DNS can point that host here.

The machine's file holds ``host=127.0.0.1|0.0.0.0`` (who the API listens to at the next `make run`) and one trusted
dashboard per line: an origin ``http://host:port`` or ``*``; ``#`` starts a comment. A missing file means the defaults;
an unreadable or malformed one means the defaults plus a warning. The list is read on every use, so an edit needs no
restart; no HTTP route writes the file.
"""
import argparse
import ipaddress
import os
import re
import socket
import stat
import sys
import tempfile

DASHBOARD_PORT = 3007                       # where the dashboard's `make run` serves it
DEFAULT_ENTRIES = (f'http://localhost:{DASHBOARD_PORT}', f'http://127.0.0.1:{DASHBOARD_PORT}')
DEFAULT_HOST = '127.0.0.1'                  # this machine only
HOSTS = (DEFAULT_HOST, '0.0.0.0')           # what may be remembered
MAX_FILE_BYTES = 65536                      # the file is a few lines
SET_USAGE = 'usage: make api-set URL="http://host:3007 ..." and/or HOST=0.0.0.0|127.0.0.1'

_LAN = tuple(ipaddress.ip_network(n) for n in (
    '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '169.254.0.0/16', 'fc00::/7', 'fe80::/10'))
_LOOPBACK = tuple(ipaddress.ip_network(n) for n in ('127.0.0.0/8', '::1/128'))

# host[:port] and nothing else; an IPv6 address only inside brackets
_AUTHORITY = re.compile(r'(?:\[(?P<v6>[0-9A-Fa-f:.]+)\]|(?P<name>[A-Za-z0-9._-]+))(?::(?P<port>[0-9]{1,5}))?')
_ORIGIN = re.compile(r'(?P<scheme>https?)://(?P<authority>[^/?#]*)', re.IGNORECASE)
_DEFAULT_PORTS = {'http': 80, 'https': 443}  # a browser leaves these out of Origin
_HOST_LINE = re.compile(r'host\s*=\s*(.*)', re.IGNORECASE)
_ADMIN_LINE = re.compile(r'admin\s*=\s*(.*)', re.IGNORECASE)  # a computer that may edit every setting

HEADER = """# Who the API listens to and which dashboards may control it (make api-list / api-add / api-delete / api-set).
# host=127.0.0.1 (this machine) or host=0.0.0.0 (the local network; there is no login), used by the next `make run`.
# Then one dashboard per line: http://host:port (or https://) | * (any web page).
# admin=<IP of one computer on the local network>: it may also edit every setting (configs, connections, skills, AI cards).
"""


# ----- addresses and origins ------------------------------------------------------------------------------

def _host_of(authority: str):
    """``(host, port)`` of ``host[:port]``: the host as an address object or lower-case name; None when malformed."""
    found = _AUTHORITY.fullmatch(authority)
    if not found or int(found['port'] or 0) > 65535:
        return None
    port = int(found['port']) if found['port'] else None
    try:
        if found['v6']:
            return ipaddress.IPv6Address(found['v6']), port
        return ipaddress.IPv4Address(found['name']), port
    except ValueError:
        return None if found['v6'] else (found['name'].lower(), port)   # brackets must hold an address


def parse_origin(text: str):
    """``(scheme, host, port)`` of a web origin, the default port filled in; None for anything else."""
    page = _ORIGIN.fullmatch(text)
    found = _host_of(page['authority']) if page else None
    if found is None:
        return None
    scheme = page['scheme'].lower()
    return scheme, found[0], _DEFAULT_PORTS[scheme] if found[1] is None else found[1]


def origin_text(origin) -> str:
    """The origin as a browser writes it."""
    scheme, host, port = origin
    name = f'[{host}]' if isinstance(host, ipaddress.IPv6Address) else str(host)
    return f'{scheme}://{name}' + ('' if port == _DEFAULT_PORTS[scheme] else f':{port}')


def is_local_address(client: str) -> bool:
    """Is this caller on the robot computer or its local network? Anything that is not an IP address is not."""
    try:
        address = ipaddress.ip_address(client.split('%')[0])    # a link-local peer may carry its interface
    except ValueError:
        return False
    address = getattr(address, 'ipv4_mapped', None) or address  # ::ffff:192.168.1.5 on a dual-stack socket
    return any(address.version == net.version and address in net for net in _LOOPBACK + _LAN)


def is_loopback_address(client: str) -> bool:
    """Is the caller (the TCP peer) this very machine, over its loopback interface?"""
    try:
        address = ipaddress.ip_address(client.split('%')[0])
    except ValueError:
        return False
    address = getattr(address, 'ipv4_mapped', None) or address
    return any(address.version == net.version and address in net for net in _LOOPBACK)


def local_refusal(client: str, machine: str = 'the robot computer'):
    """For what changes code, keys or settings: None on the machine itself, else ``(reason, '')``. No list helps."""
    if is_loopback_address(client):
        return None
    return (f'this can be done only on {machine} itself (it changes code, keys or settings). '
            'Open the dashboard on that computer with a localhost address.', '')


def _cannot_be_rebound(host) -> bool:
    """An IP address, ``localhost`` or this machine's own name: no outside DNS decides where it leads."""
    if not isinstance(host, str):
        return True
    own = socket.gethostname().lower()
    return host == 'localhost' or (bool(own) and host in (own, f'{own}.local'))


# ----- the file -------------------------------------------------------------------------------------------

def entry_of(text: str) -> str:
    """One trusted entry in its standard form; a long URL is cut to its origin. ValueError says what is wrong."""
    text = text.strip()
    if text == '*':
        return text
    cut = re.fullmatch(r'(https?://[^/?#\s]+)(?:[/?#]\S*)?', text, re.IGNORECASE)
    origin = parse_origin(cut[1]) if cut else None
    bad_number = origin and isinstance(origin[1], str) and re.fullmatch(r'[0-9.]+', origin[1])   # e.g. 300.1.1.1
    if origin is None or bad_number or not origin[2]:
        raise ValueError(f'{text!r} is not a dashboard address: write http://host:port (or https://), or *')
    return origin_text(origin)


def host_of_setting(text: str) -> str:
    if text.strip() not in HOSTS:
        raise ValueError(f'HOST is {HOSTS[0]} (this machine) or {HOSTS[1]} (the local network), not {text!r}')
    return text.strip()


def admin_address(text: str) -> str:
    """One IP address of the local network; ValueError for a name, a network, a wildcard or an outside address."""
    word = text.strip()
    if not is_local_address(word) or '%' in word:
        raise ValueError(f'admin={word!r} is not the IP address of one computer on the local network')
    return str(ipaddress.ip_address(word))


def admin_addresses(path) -> frozenset:
    """The computers that may edit the AI cards; none when the file is missing or broken."""
    try:
        text = _read_text(path)
        parse_file(text)                                          # a broken file grants nothing
    except (OSError, ValueError):
        return frozenset()
    found = (_ADMIN_LINE.fullmatch(_words(line)) for line in text.splitlines())
    return frozenset(admin_address(line[1]) for line in found if line)


def _words(line: str) -> str:
    return re.split(r'(?:^|\s)#', line, maxsplit=1)[0].strip()    # without the comment


def parse_file(text: str):
    """``(host or None, entries)`` of the file; ValueError names the first bad line."""
    host, entries = None, []
    for number, line in enumerate(text.splitlines(), 1):
        word = _words(line)
        if not word:
            continue
        try:
            setting = _HOST_LINE.fullmatch(word)
            if setting:
                if host is not None:
                    raise ValueError('a second host= line')
                host = host_of_setting(setting[1])
                continue
            admin = _ADMIN_LINE.fullmatch(word)
            if admin:
                admin_address(admin[1])                                   # a bad address is a bad file
                continue
            entry = entry_of(word)
            if entry != '*' and parse_origin(word.rstrip('/')) is None:      # a path in the file is a mistake
                raise ValueError(f'{word!r} is more than an address')
        except ValueError as err:
            raise ValueError(f'line {number}: {err}') from err
        if entry not in entries:
            entries.append(entry)
    return host, tuple(entries)


def _read_text(path) -> str:
    """The text of a small plain file. A pipe or device is never waited for (OSError), a huge file never read."""
    handle = os.open(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0))
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise OSError('not a plain file')
        data = os.read(handle, MAX_FILE_BYTES + 1)
    finally:
        os.close(handle)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError('larger than 64 KiB')
    return data.decode('utf-8')


def read_config(path):
    """``(host, entries, warnings)``. Never raises; a broken file means this machine only and never ``*``."""
    try:
        host, entries = parse_file(_read_text(path))
    except FileNotFoundError:
        return DEFAULT_HOST, DEFAULT_ENTRIES, []
    except (OSError, ValueError) as err:   # UnicodeDecodeError is a ValueError
        return DEFAULT_HOST, DEFAULT_ENTRIES, [f'{path} is not usable ({err}): the defaults apply']
    warnings = []
    if '*' in entries:
        warnings.append(f'{path} has "*": ANY web page may control the robot and clear the emergency stop')
    return host or DEFAULT_HOST, entries, warnings


def read_list(path):
    """``(entries, warnings)``: the part of the file the request check reads."""
    return read_config(path)[1:]


# ----- the rule -------------------------------------------------------------------------------------------

def page_allowed(origins: list, hosts: list, entries) -> bool:
    """``origins`` / ``hosts``: every ``Origin`` / ``Host`` header of the request. A repeated or malformed one refuses."""
    if not origins:
        return True
    if len(origins) != 1:
        return False
    if '*' in entries:
        return True
    page = parse_origin(origins[0])
    if page is None:
        return False
    if any(parse_origin(entry) == page for entry in entries):
        return True
    asked = _host_of(hosts[0]) if len(hosts) == 1 else None
    return asked is not None and page[1] == asked[0] and _cannot_be_rebound(page[1])   # ports may differ


def add_command(origins: list) -> str:
    """The exact make line that would trust this page; empty when the request names no usable origin."""
    page = parse_origin(origins[0]) if len(origins) == 1 else None
    if page is None:
        return ''
    url = origin_text(page)
    return 'make api-add URL=' + (f"'{url}'" if '[' in url else url)    # brackets are shell patterns


def refusal(origins: list, hosts: list, client: str, entries, where: str = 'On the robot computer'):
    """None when this caller may command, else ``(reason, add_command)``; ``where`` says where to run the command.
    Stopping is never asked here."""
    if not is_local_address(client):
        return (f'commands are accepted only from this computer and its local network, not from {client or "?"!s} '
                '(stopping stays allowed)', '')
    if page_allowed(origins, hosts, entries):
        return None
    command = add_command(origins)
    if not command:
        return 'this page has no usable web address (Origin), so it may not control the robot (stopping stays allowed)', ''
    return (f'this dashboard ({origin_text(parse_origin(origins[0]))}) is not allowed to control the robot or clear the '
            f'emergency stop. {where} run: {command}', command)


# ----- words for people -----------------------------------------------------------------------------------

def describe(entries) -> list:
    """The trusted list in plain words, one line each."""
    lines = ["*  = ANY web page may control the robot (WARNING: remove with make api-delete URL='*')"
             if entry == '*' else entry for entry in entries]
    lines = lines or ['(no dashboard is listed)']
    return lines + ["plus: a dashboard opened under this machine's own IP address or name (any port)"]


def _is_loopback_host(host: str) -> bool:
    return host in ('localhost', '::1') or host.startswith('127.')


def summary(path, listen: str = '') -> list:
    """What `make run` prints after its RUNNING line: three lines, a fourth for a broken file (details: docs).
    ``listen``: the address the API was started on (empty: not known, then no third line)."""
    entries, warnings = read_list(path)
    opened = bool(listen) and not _is_loopback_host(listen)
    who = 'LAN, no login' if opened else 'this machine only'
    trusted = ', '.join('ANY web page (*)' if e == '*' else e for e in entries) or 'none'
    lines = [f'control: {who}; trusted dashboards: {trusted}',
             f'trust a dashboard: make api-add URL=http://<host>:{DASHBOARD_PORT}']
    if listen:
        change, host = ('close to this machine', HOSTS[0]) if opened else ('open to the network', HOSTS[1])
        lines.append(f'{change}: make api-set HOST={host}')
    if warnings and '*' not in entries:     # a "*" already shows in the first line
        lines.append(f'WARNING: {path} is broken, the defaults apply (make api-list)')
    return lines


def listing(path, saves_host: bool = True) -> list:
    """What `make api-list` prints. ``saves_host`` False: this repo's `make run` chooses its address itself."""
    host, entries, warnings = read_config(path)
    if not saves_host:
        where = "host: chosen by this repo's make run (not kept here)"
    elif _is_loopback_host(host):
        where = f'host: {host} (this machine only)'
    else:
        where = f'host: {host} (the local network can send commands; there is no login)'
    return ([f'WARNING: {w}' for w in warnings] + [where, f'trusted dashboards ({path}):']
            + [f'  {line}' for line in describe(entries)])


# ----- editing (make api-add / api-delete / api-set; never over HTTP) -------------------------------------

def _file_text(path) -> str:
    """The file to edit (the defaults when it is missing); ValueError when it must be fixed by hand first."""
    try:
        text = _read_text(path)
    except FileNotFoundError:
        return HEADER + ''.join(f'{e}\n' for e in DEFAULT_ENTRIES)
    parse_file(text)
    return text


def _write(path, text: str) -> None:
    """Replace the file in one step; readable by the agent in a container, whatever its user."""
    folder = os.path.dirname(os.path.abspath(path))
    handle, temporary = tempfile.mkstemp(prefix='.api-', dir=folder)
    with os.fdopen(handle, 'w', encoding='utf-8') as out:
        out.write(text if text.endswith('\n') else text + '\n')
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)


def set_admin(path, text: str) -> str:
    """Keep exactly one `admin=` computer (``text`` its IP), none for 'none'; empty ``text`` only says who it is."""
    word = text.strip()
    if not word:
        found = sorted(admin_addresses(path))
        return f'admin: {", ".join(found) or "none"} (and this computer)'
    address = None if word.lower() == 'none' else admin_address(word)         # valid before anything is changed
    kept = [line for line in _file_text(path).splitlines() if not _ADMIN_LINE.fullmatch(_words(line))]
    _write(path, '\n'.join(kept + ([f'admin={address}'] if address else [])))
    if address is None:
        return 'admin: none, only this computer edits the settings'
    return f'admin: {address} (and this computer) may edit every setting, so it can run code on the robot'


def add_entry(path, url: str) -> str:
    entry, text = entry_of(url), _file_text(path)
    if entry in parse_file(text)[1]:
        _write(path, text)
        return f'{entry} is already trusted'
    _write(path, text.rstrip('\n') + f'\n{entry}\n')
    warning = ': WARNING, ANY web page may now control the robot' if entry == '*' else ''
    return f'added {entry}{warning}'


def delete_entry(path, url: str) -> str:
    entry, text = entry_of(url), _file_text(path)
    entries = parse_file(text)[1]
    if entry not in entries:
        raise ValueError(f'{entry} is not in the list ({", ".join(entries) or "empty"})')
    kept = [line for line in text.splitlines()
            if _HOST_LINE.fullmatch(_words(line)) or _ADMIN_LINE.fullmatch(_words(line)) or not _words(line)
            or entry_of(_words(line)) != entry]
    _write(path, '\n'.join(kept))
    return f'removed {entry}'


def set_config(path, urls=None, host=None) -> str:
    """Replace the whole list (``urls``: space separated, empty = nobody) and / or remember the host; None keeps."""
    if urls is None and host is None:
        raise ValueError(SET_USAGE)
    entries = None if urls is None else list(dict.fromkeys(entry_of(u) for u in urls.split()))   # all valid first
    host = None if host is None else host_of_setting(host)
    kept = []
    for line in _file_text(path).splitlines():
        word = _words(line)
        setting = _HOST_LINE.fullmatch(word)
        if (setting and host is not None) or (word and not setting and not _ADMIN_LINE.fullmatch(word) and entries is not None):
            continue                                      # replaced below
        kept.append(line)
    new = ([f'host={host}'] if host else []) + (entries or [])
    _write(path, '\n'.join(kept + new))
    said = []
    if entries is not None:
        said.append(f'trusted dashboards: {", ".join(entries) or "none"}')
        if '*' in entries:
            said.append('WARNING, ANY web page may now control the robot')
    if host:
        said.append(f'host {host}: used from the next make run')
    return '; '.join(said)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='api')
    parser.add_argument('--file', required=True, help="the machine's file")
    parser.add_argument('action', choices=('list', 'add', 'delete', 'set', 'host', 'summary', 'admin'))
    parser.add_argument('--listen', default='', help='the address the API was started on (summary)')
    parser.add_argument('--no-saved-host', action='store_true', help="this repo's make run does not use the saved host")
    args = parser.parse_args(argv)
    # values come through the environment: make and the shell leave them alone
    url, urls, host = (os.environ.get(name) for name in ('API_URL', 'API_SET_URL', 'API_SET_HOST'))
    try:
        if args.action == 'host':
            saved, _, warnings = read_config(args.file)
            for warning in warnings:
                print(f'WARNING: {warning}', file=sys.stderr)
            print(saved)
        elif args.action == 'admin':
            print(f'{set_admin(args.file, os.environ.get("API_ADMIN", ""))} ({args.file})')
        elif args.action == 'summary':
            print('\n'.join(summary(args.file, args.listen)))
        elif args.action == 'list':
            print('\n'.join(listing(args.file, not args.no_saved_host)))
        elif args.action == 'set':
            if host is not None and args.no_saved_host:
                raise ValueError("this repo's make run does not use a saved host; only URL= can be set here")
            print(f'{set_config(args.file, urls, host)} ({args.file})')
        else:
            if not (url or '').strip():
                raise ValueError(f'give the dashboard address: make api-{args.action} URL=http://host:{DASHBOARD_PORT}')
            edit = add_entry if args.action == 'add' else delete_entry
            print(f'{edit(args.file, url)} ({args.file}); it applies at once, no restart')
    except (OSError, ValueError) as err:
        print(f'api-{args.action}: {err}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
