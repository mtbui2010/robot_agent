"""The places a person named, matched on this site's ENV.

What: the understand step gives a place as a plain name of what was said ("fridge", "storage shelf 2") plus the person's own words
for it (``from_said`` / ``to_said``); the site's keys are never in its prompt. ``candidates`` turns the two into the ENV keys they
may mean: [] none, one key, or several (the caller asks).
Why: ``Places.candidates`` also matches on a single shared word; a name the model took from the words must not become another
place that way ("wine fridge" is not the fridge, "storage shelf 2" is not shelf 1).
Off: a goal without said words keeps today's matching, except for the number rule.
"""

from __future__ import annotations

import re

from . import langdata
from .places import strip_article, words

# words of a said place that name nothing by themselves
_FILLERS = {"the", "a", "an", "my", "your", "of", "in", "on", "at", "from", "to", "inside", "room"}


def spoken(goal: dict, key: str, text: str) -> str:
    """``goal[key]`` (the person's words) when ``text`` really holds it, else "" (a model's own words are not used)."""
    said = str(goal.get(key) or "").strip()
    return said if said and said.casefold() in str(text or "").casefold() else ""


def numbers(name: str) -> set:
    """The numbers in a place name ('storage_shelf_2@store' -> {'2'})."""
    return set(re.findall(r"\d+", str(name or "")))


def numbered(name: str, text: str) -> bool:
    """Does ``name`` carry a number that the person's words hold too (so it is one particular place)?"""
    return bool(numbers(name)) and numbers(name) <= numbers(text)


def _names_of(places, key: str, name: str = "") -> str:
    """Every word that names ENV key ``key``: head and aliases; its room only when ``name`` holds the whole room name (one word
    of it, "assembly" of room assembly_b, must not turn an assembly table into the fixture table of that room)."""
    aliases = places.env.get(key, {}).get("aliases") or []
    room = words(places.room(key))
    # a word of the room may qualify the place only when the place itself is named in full ("paint drying rack")
    whole = [f" {w} " for w in (room, words(places.head(key))) if w]
    said_room = room if not name or any(w in f" {words(name)} " for w in whole) else ""
    # an alias "... in the <room>" says the room too: that tail follows the room's rule, not the place's
    tail = langdata.rx("room_tail", room=room) if room else None        # no pack data: the alias is kept whole
    own = [tail.sub("", words(a)) if tail else words(a) for a in aliases]
    return " ".join([words(places.head(key)), said_room, *own])


def _covers(places, key: str, name: str) -> bool:
    """Is every word of the plain English ``name`` one of the words of ``key``? Other scripts are left to the aliases."""
    plain = strip_article(words(name))
    if not plain.isascii():
        return True
    known = set(re.findall(r"\w+", _names_of(places, key, plain)))
    said_words = re.findall(r"\w+", plain)
    # a last single letter names one particular place ("rack a"): it is never a filler
    return all(w in known or (w in _FILLERS and not (i == len(said_words) - 1 and len(w) == 1))
               for i, w in enumerate(said_words))


def _said_names(places, key: str, said: str) -> bool:
    """Do the person's words name ``key``? English: every word of them; another script: a whole name or alias of the key."""
    if strip_article(words(said)).isascii():
        return _covers(places, key, said)
    own = [words(n) for n in [places.head(key), *(places.env.get(key, {}).get("aliases") or [])]]
    return any(len(n) > 1 and not n.isdigit() and (n in words(said) or words(said) in n) for n in own)


def _fits(places, key: str, name: str, said: str) -> bool:
    """May ``key`` be what ``name`` names? A room marker is left alone."""
    if key.startswith("@"):
        return True
    # a number said must be one of the place's numbers
    if not numbers(name) <= numbers(_names_of(places, key)):
        return False
    return not said or _covers(places, key, name)


def generic(places, key: str, name: str, said: str, heard: str) -> bool:
    """Is ``name`` only one bare word of the longer name of ``key`` ("table" of an entry table), which the person did not say in
    full? Such a word may mean another kind of place the site calls differently, so it is asked, never picked."""
    plain = strip_article(words(name))
    head = words(places.head(key)).split()
    if not said or len(plain.split()) != 1 or len(head) < 2 or plain not in head:
        return False
    full = [" ".join(head), *(words(a) for a in places.env.get(key, {}).get("aliases") or [])]
    # their own word may be the site's name for it (an alias in their language), or the full name was said
    return plain not in full and words(said) not in full and not any(n and n in words(heard) for n in full)


def candidates(places, name: str, said: str, hint: str) -> list:
    """ENV keys that ``name`` (plain English) or ``said`` (the person's words) may mean; several = the person is asked."""
    # a key itself was given (accept_goals, a pinned destination): nothing to match
    if name in places.env:
        return [name]
    found = [k for k in places.candidates(name, hint) if _fits(places, k, name, said)]
    # words the site uses only inside longer names ("assembly bench" of "assembly_bench_1"): every place holding all of them
    if not found and name.isascii() and set(re.findall(r"\w+", name.lower())) - _FILLERS:
        found = [k for k in places.env if _covers(places, k, name) and _fits(places, k, name, said)]
    if not said:
        return found
    by_said = [k for k in places.candidates(said, hint) if not k.startswith("@") and _said_names(places, k, said)]
    if not by_said:
        return found
    if not found:
        return by_said
    shared = [k for k in found if k in by_said]
    # one reading of both: take it; the name and the words point at different places: ask about all of them
    # (a room marker is no place to offer next to the places the words name)
    both = [k for k in found if not k.startswith("@")] + by_said
    return shared if shared and len(by_said) == 1 else list(dict.fromkeys(both))
