"""Run a batch of zero-arg callables concurrently and collect their results.

Used by skills that fire several device commands at once (arm + lift + gripper)
and by the plan executor for ``a::x && b::y`` parallel task groups.
"""

import logging
import threading

from ..contract import NoAnswer, skill_verdict
from . import stop_gate


def run_parallel(funcs):
    """Run every callable in *funcs* in its own thread; return results in order.

    Each thread gets the caller's skill context (log emitter, spoken names, dataset targets: they are kept per thread),
    so ``log_data`` / ``spoken`` inside a skill run here still reach the run.
    Only the state of ``robot_agent.skills`` is passed: the run binding (RunManager), the run record and the plan depth stay per thread."""
    from ..skills import apply_context, capture_context, release_context
    ctx = capture_context()                # taken here, in the calling thread
    results = [None] * len(funcs)

    def wrapper(i, func):
        apply_context(ctx)
        try:
            results[i] = func()
        finally:
            release_context(ctx)

    # inside a stop path (a pack's estop hook) the threads may send as the caller may
    threads = [threading.Thread(target=stop_gate.carry(wrapper), args=(i, func), daemon=True)
               for i, func in enumerate(funcs)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    return results


def run_parallel_check(funcs):
    """:func:`run_parallel` plus an aggregate ``isdone`` over all returns, read by ``contract.skill_verdict``.

    A call that raises fails the group. None counts as success here only: skills group raw device commands, and a
    publisher's ``send`` returns nothing (the plan executors turn a skill's None into a failure before this).
    """
    rets = run_parallel(funcs=[_answering(func) for func in funcs])
    return {'isdone': all(ret is None or skill_verdict(ret).ok for ret in rets), 'rets': rets}


def _answering(func):
    """``func``, but an exception becomes a failed answer instead of the None its thread would leave."""
    def call():
        try:
            return func()
        except Exception as e:      # noqa: BLE001 - reported as the step's failure
            logging.getLogger(__name__).exception('a parallel call raised')
            return NoAnswer(isdone=False, msg=f'{type(e).__name__}: {e}')
    return call
