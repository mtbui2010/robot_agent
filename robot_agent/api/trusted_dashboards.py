"""Who may command a robot over HTTP: which computers and which browser pages (docs/safety.md "Who may command").

Stdlib only, no package imports: robot_fleet holds an identical copy, and `make dashboard-*` runs this file as a script.

1. The caller's address (the TCP peer, never ``X-Forwarded-*``) must be loopback, private or link-local.
2. A program sends no ``Origin`` and is then allowed. A browser page is allowed when its origin is in the list file, or when
   it is served from the very host the request is addressed to and no outside DNS can point that host here.

The list file has one entry per line: an origin ``http://host:port`` or ``*``; ``#`` starts a comment.
A missing file means the default list; an unreadable or malformed one means the default list plus a warning.
It is read on every use, so an edit needs no restart; no HTTP route writes it.
"""
import argparse
import ipaddress
import os
import re
import socket
import sys
import tempfile

DASHBOARD_PORT = 3007                       # where the dashboard's `make run` serves it
DEFAULT_ENTRIES = (f'http://localhost:{DASHBOARD_PORT}', f'http://127.0.0.1:{DASHBOARD_PORT}')

_LAN = tuple(ipaddress.ip_network(n) for n in (
    '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '169.254.0.0/16', 'fc00::/7', 'fe80::/10'))
_LOOPBACK = tuple(ipaddress.ip_network(n) for n in ('127.0.0.0/8', '::1/128'))

# host[:port] and nothing else; an IPv6 address only inside brackets
_AUTHORITY = re.compile(r'(?:\[(?P<v6>[0-9A-Fa-f:.]+)\]|(?P<name>[A-Za-z0-9._-]+))(?::(?P<port>[0-9]{1,5}))?')
_ORIGIN = re.compile(r'(?P<scheme>https?)://(?P<authority>[^/?#]*)', re.IGNORECASE)
_DEFAULT_PORTS = {'http': 80, 'https': 443}  # a browser leaves these out of Origin

HEADER = """# Dashboards that may control the robot and clear its emergency stop (make dashboard-add / -remove / -list).
# One entry per line: http://host:port (or https://) | * (any web page).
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


def _in(address, networks) -> bool:
    return any(address.version == net.version and address in net for net in networks)


def is_local_address(client: str) -> bool:
    """Is this caller on the robot computer or its local network? Anything that is not an IP address is not."""
    try:
        address = ipaddress.ip_address(client.split('%')[0])    # a link-local peer may carry its interface
    except ValueError:
        return False
    address = getattr(address, 'ipv4_mapped', None) or address  # ::ffff:192.168.1.5 on a dual-stack socket
    return _in(address, _LOOPBACK + _LAN)


def _cannot_be_rebound(host) -> bool:
    """An IP address, ``localhost`` or this machine's own name: no outside DNS decides where it leads."""
    if not isinstance(host, str):
        return True
    own = socket.gethostname().lower()
    return host == 'localhost' or (bool(own) and host in (own, f'{own}.local'))


# ----- the list -------------------------------------------------------------------------------------------

def entry_of(text: str) -> str:
    """One list entry in its standard form; a long URL is cut to its origin. ValueError says what is wrong."""
    text = text.strip()
    if text == '*':
        return text
    cut = re.fullmatch(r'(https?://[^/?#\s]+)(?:[/?#]\S*)?', text, re.IGNORECASE)
    origin = parse_origin(cut[1]) if cut else None
    bad_number = origin and isinstance(origin[1], str) and re.fullmatch(r'[0-9.]+', origin[1])   # e.g. 300.1.1.1
    if origin is None or bad_number or not origin[2]:
        raise ValueError(f'{text!r} is not a dashboard address: write http://host:port (or https://), or *')
    return origin_text(origin)


def parse_list(text: str):
    """The entries of a list file; ValueError names the first bad line."""
    entries = []
    for number, line in enumerate(text.splitlines(), 1):
        word = re.split(r'(?:^|\s)#', line, maxsplit=1)[0].strip()
        if not word:
            continue
        try:
            entry = entry_of(word)
            if entry != '*' and parse_origin(word.rstrip('/')) is None:      # a path in the file is a mistake
                raise ValueError(f'{word!r} is more than an address')
        except ValueError as err:
            raise ValueError(f'line {number}: {err}') from err
        if entry not in entries:
            entries.append(entry)
    return tuple(entries)


def read_list(path):
    """``(entries, warnings)`` of the list file. Never raises, and a broken file never opens the list to ``*``."""
    try:
        with open(path, encoding='utf-8') as handle:
            entries = parse_list(handle.read())
    except FileNotFoundError:
        return DEFAULT_ENTRIES, []
    except (OSError, ValueError) as err:   # UnicodeDecodeError is a ValueError
        return DEFAULT_ENTRIES, [f'dashboard list {path} is not usable ({err}): the default list applies']
    warnings = []
    if '*' in entries:
        warnings.append(f'dashboard list {path} has "*": ANY web page may control the robot and clear the emergency stop')
    return entries, warnings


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
    return 'make dashboard-add URL=' + (f"'{url}'" if '[' in url else url)    # brackets are shell patterns


def refusal(origins: list, hosts: list, client: str, entries):
    """None when this caller may command the robot, else ``(reason, add_command)``. Stopping is never asked here."""
    if not is_local_address(client):
        return (f'commands are accepted only from the robot computer and its local network, not from {client or "?"!s} '
                '(stopping stays allowed)', '')
    if page_allowed(origins, hosts, entries):
        return None
    command = add_command(origins)
    if not command:
        return 'this page has no usable web address (Origin), so it may not control the robot (stopping stays allowed)', ''
    return (f'this dashboard ({origin_text(parse_origin(origins[0]))}) is not allowed to control the robot or clear the '
            f'emergency stop. On the robot computer run: {command}', command)


# ----- words for people -----------------------------------------------------------------------------------

def describe(entries) -> list:
    """The list in plain words, one line each."""
    lines = ["*  = ANY web page may control the robot (WARNING: remove with make dashboard-remove URL='*')"
             if entry == '*' else entry for entry in entries]
    lines = lines or ['(no dashboard is listed)']
    return lines + ["plus: a dashboard opened under this robot's own IP address or machine name (any port)"]


def summary(path, listen: str = '', host_var: str = '', run: str = 'make run') -> list:
    """What `make run` prints after its RUNNING line: three lines, a fourth for a warning (details: docs)."""
    entries, warnings = read_list(path)
    opened = bool(listen) and not (listen == 'localhost' or listen == '::1' or listen.startswith('127.'))
    who = 'LAN, no login' if opened else 'this machine only'
    trusted = ', '.join('ANY web page (*)' if e == '*' else e for e in entries) or 'none'
    lines = [f'control: {who}; trusted dashboards: {trusted}',
             f'trust a dashboard: make dashboard-add URL=http://<host>:{DASHBOARD_PORT}']
    if listen and host_var:
        change, address = ('close to this machine', '127.0.0.1') if opened else ('open to the network', '0.0.0.0')
        lines.append(f'{change}: {run} {host_var}={address}')
    if warnings and '*' not in entries:     # a "*" already shows in the first line
        lines.append(f'WARNING: {path} is broken, the default list applies (make dashboard-list)')
    return lines


def listing(path) -> list:
    """What `make dashboard-list` prints."""
    entries, warnings = read_list(path)
    return [f'WARNING: {w}' for w in warnings] + [f'trusted dashboards ({path}):'] + [f'  {line}' for line in describe(entries)]


# ----- editing (make dashboard-add / -remove; never over HTTP) --------------------------------------------

def _file_text(path) -> str:
    """The file to edit (the default list when it is missing); ValueError when it must be fixed by hand first."""
    try:
        with open(path, encoding='utf-8') as handle:
            text = handle.read()
    except FileNotFoundError:
        return HEADER + ''.join(f'{e}\n' for e in DEFAULT_ENTRIES)
    parse_list(text)
    return text


def _write(path, text: str) -> None:
    """Replace the file in one step; readable by the agent in a container, whatever its user."""
    folder = os.path.dirname(os.path.abspath(path))
    handle, temporary = tempfile.mkstemp(prefix='.dashboards-', dir=folder)
    with os.fdopen(handle, 'w', encoding='utf-8') as out:
        out.write(text if text.endswith('\n') else text + '\n')
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)


def add_entry(path, url: str) -> str:
    entry, text = entry_of(url), _file_text(path)
    if entry in parse_list(text):
        _write(path, text)
        return f'{entry} is already in the list'
    _write(path, text.rstrip('\n') + f'\n{entry}\n')
    warning = ': WARNING, ANY web page may now control the robot' if entry == '*' else ''
    return f'added {entry}{warning}'


def remove_entry(path, url: str) -> str:
    entry, text = entry_of(url), _file_text(path)
    if entry not in parse_list(text):
        raise ValueError(f'{entry} is not in the list ({", ".join(parse_list(text)) or "empty"})')
    kept = [line for line in text.splitlines() if parse_list(line) != (entry,)]
    _write(path, '\n'.join(kept))
    return f'removed {entry}'


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog='dashboards')
    parser.add_argument('--file', required=True, help='the list file')
    parser.add_argument('action', choices=('list', 'add', 'remove', 'summary'))
    parser.add_argument('url', nargs='?', default=os.environ.get('DASHBOARD_URL', ''))
    parser.add_argument('--listen', default='', help='the address the API listens on (summary)')
    parser.add_argument('--host-var', default='', help='the make variable that sets that address (summary)')
    parser.add_argument('--run', default='make run', help='how that API is started (summary)')
    args = parser.parse_args(argv)
    try:
        if args.action in ('add', 'remove'):
            if not args.url.strip():
                raise ValueError(f'give the dashboard address: make dashboard-{args.action} URL=http://host:{DASHBOARD_PORT}')
            edit = add_entry if args.action == 'add' else remove_entry
            print(f'{edit(args.file, args.url)} ({args.file}); it applies at once, no restart')
        if args.action == 'summary':
            print('\n'.join(summary(args.file, args.listen, args.host_var, args.run)))
        elif args.action in ('list', 'remove'):
            print('\n'.join(listing(args.file)))
    except (OSError, ValueError) as err:
        print(f'dashboard {args.action}: {err}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
