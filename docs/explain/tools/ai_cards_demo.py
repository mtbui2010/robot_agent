"""Real run for docs/explain/22_ai_cards.md: AI cards with fake servers (no network, no LLM server, no robot).

Usage: python docs/explain/tools/ai_cards_demo.py   (from the repo root; needs pytest only for its MonkeyPatch)
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for p in (str(ROOT), str(ROOT / 'tests')):                 # the checkout's robot_agent, then the test fakes
    sys.path.insert(0, p)

from _pytest.monkeypatch import MonkeyPatch                # noqa: E402  (a patch we can undo by hand)
from ai_cards_support import (LLM, LLM2, VISION, VISION2, card_item, declare, install_servers,  # noqa: E402
                              location, start)
from robot_agent.core.ai_cards import CardError, CardNotConfigured, ai, problems  # noqa: E402

ONE_LINE = [{'provider': 'ollama', 'url': LLM, 'model': 'chat-a'}]


def say(title):
    print(f'\n== {title}')


def boot(mp, declared, items=None):
    """One start of a fake robot whose package declares `declared` cards; returns the device manager."""
    declare(mp, declared)
    servers = install_servers(mp)                          # fake servers: plain Python objects
    return start(mp, location(Path(tempfile.mkdtemp()), items if items is not None else [])), servers


def part_mandatory():
    say('A. the mandatory card and its alias')
    mp = MonkeyPatch()
    dm, _ = boot(mp, {'vlm': {'kind': 'vlms', 'aliases': ['llm'], 'servers': ONE_LINE}})
    print('main card:', dm.main_card)
    print("ai('vlm').name  =", ai('vlm').name)
    print("ai('llm').name  =", ai('llm').name, '(alias)')
    print("ai('plan').name =", ai('plan').name, '(a step card that does not exist -> main card)')
    try:
        ai('detector')
    except CardNotConfigured as e:                         # a card nobody declared
        print('ai(detector) ->', type(e).__name__, ':', e, '| is a CardError:', isinstance(e, CardError))
    mp.undo()


def part_missing_main():
    say('B. a robot that declares cards but no vlm')
    mp = MonkeyPatch()
    dm, _ = boot(mp, {'detector': {'kind': 'visions', 'servers': [{'url': VISION, 'model': 'm'}]}})
    print('problem said at start:', problems.main_card_problem(dm))
    try:
        ai('vlm')
    except CardNotConfigured as e:
        print('ai(vlm) ->', type(e).__name__, ':', e)
    mp.undo()


def part_two_lines():
    say('C. one card, two lines: line 1 fails, line 2 answers, then the cooldown')
    mp = MonkeyPatch()
    items = [card_item('detector', 'visions', {'url': VISION, 'model': 'det-a'}, {'url': VISION2, 'model': 'det-b'})]
    dm, servers = boot(mp, {}, items)
    card = ai('detector')
    out = card.predict(image='img')
    print('1 both up   : answered by', out['url'], '| used =', card.used)
    servers.broken.add(VISION)                             # the first server goes down
    out = card.predict(image='img')
    print('2 line 1 down: answered by', out['url'], '| used =', card.used)
    print('  pool state :', [(s.status, s.error) for s in card.pool.state])
    servers.broken.clear()                                 # line 1 is up again ...
    servers.calls.clear()
    card.predict(image='img')                              # ... but still in its cooldown
    print('3 line 1 back: servers asked =', [c[1] for c in servers.calls], '(line 1 is in its cooldown)')
    card.pool.state[0].until = 0.0                         # pretend the 60 s have passed
    servers.calls.clear()
    card.predict(image='img')
    print('4 cooldown over: servers asked =', [c[1] for c in servers.calls], '| used =', card.used)
    servers.broken.update({VISION, VISION2})               # both down
    try:
        card.predict(image='img')
    except Exception as e:                                 # the pool's error names every line
        print('5 both down :', type(e).__name__, ':', str(e)[:110])
    mp.undo()


def part_vlm_chat():
    say('D. the vlm card with two lines (chat), a switched-off first line')
    mp = MonkeyPatch()
    items = [card_item('vlm', 'vlms', {'url': LLM, 'model': 'chat-a', 'enabled': False},
                       {'url': LLM2, 'model': 'chat-b'})]
    dm, servers = boot(mp, {}, items)
    card = ai('vlm')
    print('reply:', card.chat(prompt='hello'), '| used =', card.used)
    print('enabled lines:', card.pool.enabled())
    mp.undo()


def part_no_enabled():
    say('E. a card whose every line is off')
    mp = MonkeyPatch()
    items = [card_item('off', 'visions', {'url': VISION, 'enabled': False})]
    boot(mp, {}, items)
    try:
        ai('off')
    except CardError as e:
        print('ai(off) ->', type(e).__name__, ':', e)
    mp.undo()


if __name__ == '__main__':
    for part in (part_mandatory, part_missing_main, part_two_lines, part_vlm_chat, part_no_enabled):
        part()
