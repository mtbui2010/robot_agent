"""A marked teleop function fails CLOSED when the robot's safety status stays unreadable (job RV1, item 4).

Before: an unreadable answer (``{}``, an error, a timeout) was "not known" and never cut, so a service that was down or a reader that
broke left a ``needs_armed`` function (it publishes past the service's own refusal) on for ever. Now ``SAFETY_UNREADABLE_POLLS``
consecutive unreadable polls (50 = 5 s at 10 Hz) switch the marked functions off, with the reason ``safety status unreadable``;
one unreadable poll never cuts, a readable one resets the count, and a function that is off is never touched.
"""
import json
import time

from robot_agent.core import teleop as T
from test_teleop_safety_watch import OFF, FakeService, disables, make

N = T.SAFETY_UNREADABLE_POLLS


def poll(bridge, times):
    """``check_safety`` ``times`` times; the number of polls that cut."""
    return sum(bool(bridge.check_safety()) for _ in range(times))


def test_the_limit_is_fifty_polls_which_is_five_seconds_at_the_poll_rate():
    assert N == 50 and N * T.SAFETY_POLL_S == 5.0


def test_one_short_of_the_limit_does_not_cut_and_the_limit_does():
    svc = FakeService()
    b, tr = make(svc)
    svc.fail = True
    assert poll(b, N - 1) == 0 and tr.sent == []                             # 49 unreadable polls: nothing
    assert b.check_safety() is True                                          # the 50th
    assert disables(tr) == ['/teleop/leader_follow/command']
    assert b.last_cut_reason == 'safety status unreadable'


def test_an_unmarked_function_that_is_on_is_not_cut_for_an_unreadable_status():
    svc = FakeService()
    b, tr = make(svc)
    tr.subs['/teleop/arm/state'](json.dumps({'state': 'active'}))
    svc.fail = True
    poll(b, N)
    assert disables(tr) == ['/teleop/leader_follow/command']                 # only the marked one


def test_one_readable_poll_resets_the_count():
    svc = FakeService()
    b, tr = make(svc)
    svc.fail = True
    assert poll(b, N - 1) == 0
    svc.fail = False
    assert b.check_safety() is False                                         # readable, armed: no cut, count back to 0
    svc.fail = True
    assert poll(b, N - 1) == 0 and tr.sent == []                             # 49 again: still nothing


def test_an_empty_answer_counts_like_an_error():
    b, tr = make(lambda: {})                                                 # a service with no /safety, or a reader that breaks
    assert poll(b, N - 1) == 0
    assert b.check_safety() is True and len(disables(tr)) == 1


def test_an_answer_with_no_usable_key_is_unreadable_too():
    b, tr = make(lambda: {'armed': None, 'stops': 'x'})
    assert poll(b, N - 1) == 0
    assert b.check_safety() is True


def test_the_switch_off_is_repeated_every_half_second_not_at_every_poll():
    svc = FakeService()
    b, tr = make(svc)
    svc.fail = True
    poll(b, N)
    sent = len(tr.sent)
    assert b.check_safety() is False and len(tr.sent) == sent                # inside the repeat time
    b._last_cut -= T.SAFETY_RESEND_S + 0.1
    assert b.check_safety() is True and len(tr.sent) == 2 * sent


def test_a_function_that_is_off_is_never_cut_nor_is_the_service_asked():
    svc = FakeService()
    b, tr = make(svc, OFF)
    svc.fail = True
    assert poll(b, 3 * N) == 0
    assert svc.reads == 0 and tr.sent == []


def test_the_count_starts_again_after_every_function_was_off():
    svc = FakeService()
    b, tr = make(svc)
    svc.fail = True
    poll(b, N - 1)
    tr.subs['/teleop/leader_follow/state'](json.dumps(OFF))
    b.check_safety()                                                         # nothing on: the count is dropped
    tr.subs['/teleop/leader_follow/state'](json.dumps({'state': 'engaged'}))
    assert poll(b, N - 1) == 0 and tr.sent == []


def test_a_robot_with_no_hook_is_never_cut():
    b, tr = make(None)
    assert poll(b, 3 * N) == 0 and tr.sent == []                             # no reader = this robot offers no status: nothing to fail closed on


def test_the_watch_thread_cuts_when_the_status_stays_unreadable(monkeypatch):
    monkeypatch.setattr(T, 'SAFETY_POLL_S', 0.002)
    monkeypatch.setattr(T, 'SAFETY_UNREADABLE_POLLS', 10)
    svc = FakeService()
    b, tr = make(svc)
    svc.fail = True
    b.start_watch()
    try:
        t0 = time.monotonic()
        while not disables(tr) and time.monotonic() - t0 < 2:
            time.sleep(0.005)
    finally:
        b.stop_watch()
    assert disables(tr), 'the watch never cut an unreadable status'
