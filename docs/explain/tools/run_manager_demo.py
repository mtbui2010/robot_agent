"""Real run of the run manager (run_id, pause, cancel, RunRecord) with no ROS, server, LLM or network.

Usage: PYTHONPATH=<this repo> python docs/explain/tools/run_manager_demo.py
Each case prints a PREDICTION written from reading the code, then the RESULT and a match flag.
Used by docs/explain/11_run_manager.md. The "executive" below is a plain thread with fake steps.
"""
import json
import re
import tempfile
import threading
import time
from pathlib import Path

import numpy  # noqa: F401  warm-up: see "Where reality does not match the idea" (numpy first import race in a thread)

from robot_agent.core import run_control
from robot_agent.interact.run_manager import RunCancelled, RunManager, reset_manager
from robot_agent.observe import record

ID_FORMAT = re.compile(r'^\d{8}-\d{6}-[0-9a-f]{6}$')   # YYYYmmdd-HHMMSS-xxxxxx
OUT = Path(tempfile.mkdtemp(prefix='run_manager_demo_'))   # the records of this demo only


def check(name, prediction, result):
    """Print prediction, result and whether they match."""
    print(f'[{name}]\n  prediction: {prediction}\n  result:     {result}\n  match:      {prediction == result}')


def attach_record(mgr):
    """Open a RunRecord in OUT for every run (the same hooks observe.record uses, with a temp folder)."""
    def start(run):
        rec = record.open_record(run.run_id, run.robot_id, run.user_id, run.role.value, run.goal,
                                 run.created, directory=OUT)
        if rec is not None:
            rec._unsub = run.subscribe(rec.on_event)       # every event of the run becomes a row
    mgr.on_start.append(start)
    mgr.on_finish.append(lambda run: record.close_record(run.run_id, run.outcome, run.state.value))


def executive(steps, log, pause_hook=None):
    """A fake executive: one step per 20 ms, with the cooperative points between steps."""
    for i in range(steps):
        if not run_control.pause_point(pause_hook):        # blocks while paused; False after a cancel
            log.append('woken by cancel')
        run_control.check_cancel()                         # raises RunCancelled after a cancel
        log.append(f'step {i}')
        time.sleep(0.02)


def run_in_thread(mgr, run, steps, log, pause_hook=None):
    """The executive thread binds itself to the run with begin_run(), like the real loops do."""
    def body():
        run_control.begin_run()
        try:
            executive(steps, log, pause_hook)
            mgr.finish(run.run_id, ok=True)
        except RunCancelled:
            log.append('RunCancelled')
            mgr.finish(run.run_id, ok=False)               # a cancelled run ends 'done' with outcome 'aborted'
    t = threading.Thread(target=body)
    t.start()
    return t


def main():
    mgr = reset_manager(RunManager())
    attach_record(mgr)
    run_control.manager()                                  # hooks the robot stop into mgr.on_cancel

    # 1. start: id, state; a second start is busy
    d1 = mgr.start('bring the cup', user_id='ann', role='member')
    d2 = mgr.start('something else', user_id='bob')
    check('1 run_id and busy', (True, 'running', 'busy', True),
          (bool(ID_FORMAT.match(d1.run.run_id)), d1.run.state.value, d2.decision, d2.run is d1.run))
    run = d1.run

    # 2. pause stops the steps; resume carries on; the resume hook fires once
    log, resumed = [], []
    t = run_in_thread(mgr, run, 200, log, pause_hook=lambda s: resumed.append(round(s, 1)))
    time.sleep(0.1)
    mgr.pause(run.run_id)
    time.sleep(0.1)
    n_at_pause = len(log)
    time.sleep(0.2)
    check('2a pause holds the steps', (run.state.value, True), (run.state.value, len(log) == n_at_pause))
    mgr.resume(run.run_id)
    time.sleep(0.1)
    check('2b resume: steps go on, hook once', (True, 1), (len(log) > n_at_pause, len(resumed)))

    # 3. a guest cannot cancel a member's run; the refusal is recorded on the run
    res = mgr.cancel(run.run_id, role='guest', user_id='eve')
    refused_events = [e for e in run.events if e.get('event') == 'run_refused']
    check('3 guest is refused', ('refused', True, 1), (res.action, run.state.value == 'running', len(refused_events)))

    # 4. cancel while the executive runs: RunCancelled, state done, outcome aborted
    res = mgr.cancel(run.run_id, role='member')
    t.join(20)
    check('4 cancel', ('cancelled', 'RunCancelled', 'done', 'aborted'),
          (res.action, log[-1], run.state.value, run.outcome))

    # 5. cancel while paused wakes the executive (new run)
    run2 = mgr.start('second goal').run
    log2 = []
    t2 = run_in_thread(mgr, run2, 50, log2)
    time.sleep(0.1)
    mgr.pause(run2.run_id)
    time.sleep(0.1)
    mgr.cancel(run2.run_id)
    t2.join(20)
    check('5 cancel wakes a pause', (False, 'aborted'), (t2.is_alive(), run2.outcome))

    # 6. a finished run cannot be cancelled again; it stays readable
    again = mgr.cancel(run2.run_id)
    check('6 cancel a finished run', ('refused', 'not_active'), (again.action, again.code))

    # 7. the RunRecord of run 1 as one JSONL file named by run_id
    path = OUT / run.run_id / record.RECORD_FILE
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    kinds = [r['kind'] for r in rows]
    check('7 record rows', ('header', 'end then snapshot', True, True),
          (kinds[0], 'end then snapshot' if kinds[-2:] == ['end', 'snapshot'] else kinds[-2:],
           'event' in kinds, 'user' in kinds))
    print('  kinds in order:', kinds)
    print('  states seen:', [(r['event'].get('state'), r['event'].get('action')) for r in rows
                            if r['kind'] == 'event' and r['event'].get('event') == 'run_state'])
    print('  record file:', f'<tmp>/{run.run_id}/{record.RECORD_FILE}')

    # 8. request_cancel (the Stop button) with a run and no robot node
    run3 = mgr.start('third').run
    out = run_control.request_cancel()
    check('8 Stop button', (True, run3.run_id, 'cancelling'), (out['ok'], out.get('run_id'), run3.state.value))
    mgr.finish(run3.run_id, ok=False)
    check('8b begin_run after a stop with no work in flight', True, run_control.begin_run())


if __name__ == '__main__':
    main()
