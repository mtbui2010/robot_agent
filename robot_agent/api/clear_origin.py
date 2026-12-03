"""Which browser page may release the emergency stop (docs/safety.md). robot_fleet holds the same rule.

A program sends no ``Origin`` and may clear. A page may clear when it was loaded from this machine itself (loopback), or from
the very host the request is addressed to (``Host``), provided that host is one an outside DNS cannot point here: an IP address,
``localhost``, or this machine's name (also ``<name>.local``). Any other domain is refused even when ``Origin`` and ``Host``
agree (DNS rebinding). Forwarded headers are never read: any caller can write them.
"""
import ipaddress
import re
import socket

REFUSED = ('an emergency stop is not cleared by a page of another web site '
           '(open the dashboard and this server under the same IP address or machine name)')

# host[:port] and nothing else; an IPv6 address only inside brackets
_AUTHORITY = re.compile(r'(?:\[(?P<v6>[0-9A-Fa-f:.]+)\]|(?P<name>[A-Za-z0-9._-]+))(?::(?P<port>[0-9]{1,5}))?')
_ORIGIN = re.compile(r'https?://(?P<authority>.*)', re.IGNORECASE)


def _host_of(authority: str):
    """The host of ``host[:port]`` in comparable form (address object or lower-case name); None when malformed."""
    found = _AUTHORITY.fullmatch(authority)
    if not found or int(found['port'] or 0) > 65535:
        return None
    try:
        return ipaddress.IPv6Address(found['v6']) if found['v6'] else ipaddress.IPv4Address(found['name'])
    except ValueError:
        return None if found['v6'] else found['name'].lower()    # brackets must hold an address


def _is_loopback(host) -> bool:
    return host == 'localhost' if isinstance(host, str) else host.is_loopback


def _cannot_be_rebound(host) -> bool:
    """An IP address, or this machine's own name: no outside DNS decides where it leads."""
    if not isinstance(host, str):
        return True
    own = socket.gethostname().lower()
    return bool(own) and host in (own, f'{own}.local')


def may_clear(origins: list[str], hosts: list[str]) -> bool:
    """``origins`` / ``hosts``: every ``Origin`` / ``Host`` header of the request. A repeated or malformed one refuses."""
    if not origins:
        return True
    page = _ORIGIN.fullmatch(origins[0]) if len(origins) == 1 else None
    origin = _host_of(page['authority']) if page else None
    if origin is None:
        return False
    if _is_loopback(origin):
        return True
    asked = _host_of(hosts[0]) if len(hosts) == 1 else None
    return origin == asked and _cannot_be_rebound(origin)    # ports may differ: dashboard and server are two ports
