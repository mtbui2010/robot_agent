"""Real run for docs/explain/41_estop.md: latch the emergency stop, see sends refused, clear it. Fake bus only.

Usage: PYTHONPATH=<worktree> python docs/explain/tools/estop_demo.py
No ROS, no server, no network, no robot. Prints one block per scene.
"""
import threading
import types

from robot_agent.connect import stop_gate
from robot_agent.connect.bus_factory import reset_bus, set_bus
from robot_agent.connect.fake import FakeBus
from robot_agent.contract.bus import BusEstopped, CommandChannelSpec, ControllerGroupSpec, SwitchRequest
from robot_agent.core import estop
from robot_agent.core.planning import robot as robot_mod

ARM = CommandChannelSpec('arm', '/arm/cmd')             # a command channel the fake robot has
SERVICE = '/gripper/set'                                 # an ordinary service
CANCEL = '/move/_action/cancel_goal'                     # a cancel service (only stops things)
DISABLE = SwitchRequest(deactivate=('forward',))         # a controller disable (only stops things)


def new_bus() -> FakeBus:
    """A fresh fake bus that answers the two services."""
    bus = FakeBus(services={SERVICE: {'ok': True}, CANCEL: {'return_code': 0}})
    set_bus(bus)
    return bus


def sends(bus) -> dict:
    """Try one send of each kind; say 'sent' or 'refused' for each."""
    tries = {'publish': lambda: bus.command(ARM).publish([1.0]),
             'service': lambda: bus.call_service(SERVICE, {}, srv_type='a/srv/B'),
             'cancel': lambda: bus.call_service(CANCEL, {}, srv_type='action_msgs/srv/CancelGoal'),
             'disable': lambda: bus.controllers(ControllerGroupSpec('arm')).switch(DISABLE)}
    out = {}
    for name, call in tries.items():
        try:
            call()
            out[name] = 'sent'
        except BusEstopped:                              # the gate's refusal
            out[name] = 'refused'
    return out


def use_pack(**hooks) -> None:
    """Pretend the running robot pack has these adapter hooks (None = no hooks)."""
    view = types.SimpleNamespace(adapter=types.SimpleNamespace(**hooks))
    robot_mod.current_robot = lambda: view


def show(title, value) -> None:
    print(f'{title}: {value}')


def main() -> None:
    estop.reset()
    use_pack()                                           # a pack without an estop hook
    bus = new_bus()
    print('--- scene 1: before any press')
    show('state', estop.state())
    show('sends', sends(bus))

    print('--- scene 2: press (pack has no hook)')
    show('press', {k: v for k, v in estop.press().items() if k in ('ok', 'estopped', 'hook', 'code')})
    show('state', estop.state())
    show('sends', sends(bus))

    print('--- scene 3: clear')
    show('clear', {k: v for k, v in estop.clear().items() if k in ('ok', 'estopped', 'hook', 'msg')})
    show('sends', sends(bus))

    print('--- scene 4: pack WITH hooks; the hook sends in the stop path')
    estop.reset()
    bus = new_bus()
    use_pack(estop=lambda node=None: bus.command(ARM).publish([0.0]) or {'isdone': True},
             estop_clear=lambda node=None: {'isdone': True})
    show('press', {k: v for k, v in estop.press().items() if k in ('ok', 'estopped', 'hook', 'code')})
    show('hook send reached bus', [(c.role, c.target) for c in bus.calls() if c.role == 'command'])
    show('sends', sends(bus))
    show('clear', {k: v for k, v in estop.clear().items() if k in ('ok', 'estopped', 'hook')})
    show('sends', sends(bus))

    print('--- scene 5: a thread does NOT inherit the stop pass; carry() hands it over')
    estop.reset()
    bus = new_bus()
    seen = {}

    def hook(node=None):
        plain = threading.Thread(target=lambda: seen.update(plain=sends(bus)['publish']))
        carried = threading.Thread(target=stop_gate.carry(lambda: seen.update(carried=sends(bus)['publish'])))
        for thread in (plain, carried):                  # one after the other, so the output is stable
            thread.start()
            thread.join()
        return {'isdone': True}
    use_pack(estop=hook)
    estop.press()
    show('thread without carry', seen['plain'])
    show('thread with carry', seen['carried'])

    print('--- scene 6: the pack refuses to confirm; the latch stays')
    estop.reset()
    use_pack(estop=lambda node=None: {'isdone': True},
             estop_clear=lambda node=None: {'isdone': False, 'msg': 'robot says no'})
    estop.press()
    show('clear', {k: v for k, v in estop.clear().items() if k in ('ok', 'estopped', 'msg')})
    show('latched', estop.latched())
    estop.reset()
    reset_bus()


if __name__ == '__main__':
    main()
