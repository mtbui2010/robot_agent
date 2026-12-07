"""Real run for docs/explain/13_connect_and_bus.md: the neutral bus, its fake, the ROS stub, the lint, codecs, HTTP.

Usage (no ROS, no server, no network, no robot):
    PYTHONPATH=<repo root> python docs/explain/tools/connect_bus_demo.py [scene ...]
Scenes: fakebus replay estop rosstub lint codecs http   (no argument = all, in this order)
"""
import json
import os
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]  # repo root (docs/explain/tools/ -> three levels up)
sys.path.insert(0, str(ROOT))                # import robot_agent from this checkout

from robot_agent.connect import stop_gate                                # noqa: E402  the estop gate
from robot_agent.connect.fake import FakeBus                             # noqa: E402  the fake bus
from robot_agent.contract.bus import (BusEstopped, CameraSpec, CommandChannelSpec,  # noqa: E402
                                      ControllerGroupSpec, JointState, JointStateSpec, SwitchRequest)

HEAD = CameraSpec('head', '/cam/image_raw', size_wh=(4, 2))   # one camera, tiny on purpose
ARM = CommandChannelSpec('arm', '/arm/cmd')                   # one command channel
GROUP = ControllerGroupSpec('arm')                            # one controller manager


def title(text):
    print(f'\n=== {text} ===')


def script_a_bus():
    """A FakeBus with scripted answers; the same skill code a robot would run."""
    frame = np.full((2, 4, 3), 7, np.uint8)                                      # one scripted RGB frame
    states = [JointState(('j1', 'j2'), (0.1, 0.2)), JointState(('j2', 'j3'), (0.5, 0.3))]   # two messages
    return FakeBus(cameras={'head': [frame]}, joint_states=states, services={'/svc': {'ok': True}})


def skill_step(bus):
    """What a skill does: read, command, switch, call. Only the port is used, never ROS."""
    bus.camera(HEAD).latest()                                                    # newest frame
    q = bus.joint_states().snapshot()                                            # nothing read yet: empty
    bus.joint_states().latest()                                                  # pull message 1
    bus.joint_states().latest()                                                  # pull message 2 (merges j2, adds j3)
    q2 = bus.joint_states().snapshot()                                           # merged positions
    bus.command(ARM).publish([0.0, 0.5])                                         # send a vector
    bus.controllers(GROUP).switch(SwitchRequest(activate=('fwd',), deactivate=('traj',)))
    answer = bus.call_service('/svc', {}, srv_type='std_srvs/srv/Trigger')       # generic call
    return q, q2, answer


def scene_fakebus():
    title('fakebus: one skill step on the FakeBus')
    bus = script_a_bus()
    q, q2, answer = skill_step(bus)
    print('snapshot before any message:', q)
    print('snapshot after two messages:', q2)
    print('service answer:', answer)
    print('log rows:', len(bus.log), '| roles:', [c.role + '.' + c.op for c in bus.log])
    print('first row:', json.dumps(bus.log[0].as_dict(), sort_keys=True))
    print('camera row result:', bus.calls('camera', 'latest')[0].result)
    # a missing service is an error, and it is logged too
    try:
        bus.call_service('/nope', {}, srv_type='std_srvs/srv/Trigger')
    except Exception as e:                                                       # noqa: BLE001  show the type
        print('missing service ->', type(e).__name__, '|', e, '| last row error:', bus.log[-1].error)
    return bus


def scene_replay():
    title('replay: the log is a golden trace')
    bus = script_a_bus()
    skill_step(bus)
    rows = [c.as_dict() for c in bus.log]                                        # the recorded trace
    tmp = Path(tempfile.mkdtemp(prefix='ra13_'))                                 # camera arrays live here
    for row in rows:                                                             # store frames by sha1, like a trace folder
        if row['op'] == 'latest' and row['role'] == 'camera':
            np.savez(tmp / f"{row['result']['rgb']['sha1']}.npz", a=np.full((2, 4, 3), 7, np.uint8))
    twin = FakeBus.from_log(rows, arrays=tmp)                                    # a bus that only answers as recorded
    q, q2, answer = skill_step(twin)
    print('replayed snapshot:', q2, '| answer:', answer, '| rows:', len(twin.log))
    print('same log text as the original:', twin.dump_log() == bus.dump_log())
    # a skill that behaves differently is caught at the first different call
    other = FakeBus.from_log(rows, arrays=tmp)
    other.camera(HEAD).latest()                                                  # same first call
    try:
        other.command(ARM).publish([9.0])                                        # recorded call was a joints call
    except AssertionError as e:
        print('diverged ->', str(e)[:150])


def scene_estop():
    title('estop: the one gate in front of every send')
    bus = FakeBus()
    stop_gate.watch(lambda: True)                                                # latch the emergency stop
    try:
        bus.command(ARM).publish([0.0])
    except BusEstopped as e:
        print('publish while latched ->', type(e).__name__, '|', e)
    print('rows for the refused publish:', len(bus.calls('command', 'publish')))
    with stop_gate.stop_path():                                                  # the core's own stop path
        bus.command(ARM).publish([0.0])
    print('same publish inside stop_path: rows =', len(bus.calls('command', 'publish')))
    bus.controllers(GROUP).switch(SwitchRequest(deactivate=('fwd',)))            # a disable only stops: passes
    print('a disable-only switch passes: rows =', len(bus.calls('switch', 'switch')))
    stop_gate.watch(lambda: False)                                               # unlatch for the next scene


def scene_rosstub():
    title('rosstub: Ros2Bus on the stub rclpy')
    from robot_agent.connect.fake_ros import FakeRos
    from robot_agent.connect.ros.bus import Ros2Bus
    from robot_agent.connect.ros.profile import load_profile
    print('rclpy before the stub:', 'rclpy' in sys.modules)
    with FakeRos() as ros:
        bus = Ros2Bus.standalone(profile=load_profile('humble'))
        print('calls after construction:', len(ros.calls))                       # nothing: lazy
        joints = bus.joint_states()                                              # first use creates node + executor
        print('first use ->', [c[0] for c in ros.calls])
        ros.feed_joint_state('/joint_states', FakeRos.msg(name=['j1'], position=[0.25]))   # a message arrives
        print('snapshot:', dict(joints.snapshot()), '| bus.name:', bus.name)
        bus.command(ARM).publish([1, 2])
        print('published:', [(t, m.data) for t, m in ros.published])
        bus.close()
    print('rclpy after the stub is removed:', 'rclpy' in sys.modules)
    code = "import sys; sys.modules['rclpy'] = None; import robot_agent.connect.ros.bus as b; print(b.Ros2Bus.api_version)"
    run = subprocess.run([sys.executable, '-I', '-c', code], cwd=ROOT, capture_output=True, text=True,
                         env={'PYTHONPATH': str(ROOT), 'PATH': '/usr/bin:/bin'})
    print('import Ros2Bus with rclpy blocked: exit', run.returncode, run.stdout.strip() or run.stderr[-120:])


def scene_lint():
    title('lint: rclpy outside connect/ is refused')
    sys.path.insert(0, str(ROOT / 'tools'))
    import lint_arch                                                             # noqa: PLC0415  the repo's own lint
    tmp = Path(tempfile.mkdtemp(prefix='ra13_lint_'))                            # a tiny fake repo
    for rel, text in {'robot_agent/__init__.py': '', 'robot_agent/connect/__init__.py': '',
                      'robot_agent/connect/ok.py': 'import rclpy\n',             # allowed home of ROS
                      'robot_agent/core/__init__.py': '',
                      'robot_agent/core/bad.py': 'import rclpy\nfrom sensor_msgs.msg import Image\n'}.items():
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp / rel).write_text(text, encoding='utf-8')
    rules = lint_arch.load_rules()                                               # the real rules file
    found = lint_arch.check_layers(str(tmp), rules)
    for key in sorted(k for k in found if k.startswith('ros:')):
        print(key)
    print('allowed in:', rules['ros_allowed_in'], '| allowlist max:', rules['ros_allowlist_max'])
    real = lint_arch.check_layers(str(ROOT), rules)
    print('ros findings in the real repo:', len([k for k in real if k.startswith('ros:')]))


def scene_codecs():
    title('codecs: a config names a function, it does not carry code')
    from robot_agent.connect import codecs
    from robot_agent.connect.codecs import InlineCodeDisabled, register_codec, resolve, scan

    @register_codec('double')                                                    # make "codec:double" resolve
    def double(data, req=None):
        return data * 2
    print('codec:double ->', resolve('codec:double')(21))
    print('os.path:join ->', resolve('os.path:join')('a', 'b'), '| dotted json.dumps ->', resolve('json.dumps')([1]))
    try:
        resolve('codec:nope')
    except KeyError as e:
        print('unknown codec ->', e)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter('always')
        legacy = resolve('def f(d, req=None):\n    return d + 1', 'encode_func', 'demo')   # the one exec
    print('inline code works:', legacy(1), '| warnings:', [w.category.__name__ for w in seen])
    os.environ['ROBOT_AGENT_NO_INLINE_CODE'] = '1'                               # the switch that turns exec off
    try:
        resolve('def g(d):\n    return d', 'encode_func', 'demo2')
    except InlineCodeDisabled as e:
        print('with NO_INLINE ->', type(e).__name__)
    os.environ.pop('ROBOT_AGENT_NO_INLINE_CODE')
    conns = [{'name': 'cam', 'config': {'encode_func': 'codec:double', 'run_func': 'def r(**k): return k'}},
             {'name': 'arm', 'config': {'decode_func': 'lambda d: d'}}]
    print('scan ->', scan(conns))


def scene_http():
    title('http: HttpClient on an in-process fake adapter (no socket)')
    import requests
    from robot_agent.connect.http.client import HttpClient

    class Fake(requests.adapters.BaseAdapter):                                   # answers without any network
        def __init__(self, status=200, body=b'{"ok": true}', location=None):
            super().__init__()
            self.status, self.body, self.location, self.seen = status, body, location, []

        def send(self, request, **kw):
            self.seen.append((request.method, request.url, request.headers.get('Authorization')))
            resp = requests.Response()
            resp.status_code, resp._content, resp.url, resp.request = self.status, self.body, request.url, request
            resp.headers['Content-Type'] = 'application/json'
            if self.location:
                resp.headers['Location'] = self.location
            return resp

        def close(self):
            pass

    plain = HttpClient(url='')                                                   # empty url: ping does nothing
    fake = Fake()
    plain.session.mount('http://', fake)
    print('plain send ->', plain.send({'a': 1}, url='http://host.test/run'), '| session type:', type(plain.session).__name__)
    secret = HttpClient(url='', token='TOKEN-1234')                              # a token switches the session type
    print('token session type:', type(secret.session).__name__)
    hop = Fake(status=302, location='http://other.test/steal')                   # a redirect to another server
    secret.session.mount('http://', hop)
    print('redirect to another host ->', secret.send({}, url='http://host.test/run'), '| requests seen:', len(hop.seen))
    echo = Fake(status=200, body=b'{"error": "bad TOKEN-1234"}')                 # a server that echoes the secret
    secret.session.mount('http://', echo)
    print('error answer ->', secret.send({}, url='http://host.test/run'))
    bad = Fake(status=500, body=b'x')                                            # an HTTP error status
    secret.session.mount('http://', bad)
    print('status 500 ->', secret.send({}, url='http://host.test/run'))


SCENES = {'fakebus': scene_fakebus, 'replay': scene_replay, 'estop': scene_estop, 'rosstub': scene_rosstub,
          'lint': scene_lint, 'codecs': scene_codecs, 'http': scene_http}

if __name__ == '__main__':
    for name in (sys.argv[1:] or list(SCENES)):                                  # chosen scenes, or all in order
        SCENES[name]()
