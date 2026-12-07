"""Data tab core for two-arm episodes: joints, streams, cameras come from meta.json; one-arm output stays as it was."""
import json

import numpy as np
import pytest

from robot_agent.core import episodes as E
from test_episodes import T0, make_episode

DAY, EP = '2026-12-01', 'ep_0001'
ARM_NAMES = [f'{side}_joint{i}' for side in ('l', 'r') for i in range(1, 8)]
STATE_NAMES = [*ARM_NAMES[:7], 'gripper_l', *ARM_NAMES[7:], 'gripper_r']        # 16 columns, a gripper after each arm
STREAMS = {'lead_l': {'topic': '/l', 'joints': STATE_NAMES[:8]}, 'lead_r': {'topic': '/r', 'joints': STATE_NAMES[8:]}}
CAMS = {'head': '/h', 'wrist_l': '/wl', 'wrist_r': '/wr'}
SIZES = {'head': '1280x720', 'wrist_l': '848x480', 'wrist_r': '848x480'}


def make_two_arm(raw, ep=EP, dur=10.0, extra_meta=None, grip_moves=True):
    """16-D state at 50 Hz (arm 1 moves 2..8 s), two 8-D leader streams, three cameras, a meta.json like the recorder's."""
    d = raw / DAY / ep
    ts = np.arange(0, dur, 0.02)
    st = np.zeros((len(ts), 16))
    st[:, 0] = np.clip(ts - 2, 0, 6) * 0.2                                              # left arm joint 1 moves
    lead = np.zeros((len(ts), 8))
    lead[:, 7] = np.where((ts > 5) & grip_moves, 0.5, 0.0)                              # the gripper of the stream moves at 5 s
    arrays = {'state_t': T0 + ts, 'state': st, 'lead_l_t': T0 + ts, 'lead_l': lead, 'lead_r_t': T0 + ts, 'lead_r': np.zeros_like(lead)}
    for cam in CAMS:
        (d / cam).mkdir(parents=True)
        t = np.arange(0, dur, 1 / 15)
        arrays[f'{cam}_t'], arrays[f'{cam}_stamp'] = T0 + t, t
        for i in range(len(t)):
            (d / cam / f'{i:06d}.jpg').write_bytes(b'\xff\xd8\xff\xd9')
    np.savez(d / 'streams.npz', **arrays)
    meta = {'format': 'robot_teleop.raw/1', 'episode': ep, 'prompt': 'hand over', 'started_at': T0, 'duration_s': dur, 'label': 'success', 'robot': 'arms2',
            'robot_type': 'two_arm_type', 'fps': 15, 'joint_names': STATE_NAMES, 'cameras': CAMS, 'camera_size': SIZES, 'leader_offsets': {'gripper_l': '0.3'},
            'action_streams': STREAMS, 'counts': {'state': len(ts)}, 'events': [{'t': 0.1, 'kind': 'teleop', 'state': 'active'}], **(extra_meta or {})}
    (d / 'meta.json').write_text(json.dumps(meta))
    (d / 'DONE').write_text('1')
    return d


def test_two_arm_detail_has_14_arm_curves_and_two_gripper_curves(tmp_path):
    make_two_arm(tmp_path / 'raw')
    d = E.detail(tmp_path / 'raw', DAY, EP, points=50)
    assert len(d['series']['joints']) == 14 and d['series']['joint_names'] == ARM_NAMES
    assert d['series']['gripper_names'] == ['gripper_l', 'gripper_r'] and len(d['series']['grippers']) == 2
    assert d['series']['gripper'] == d['series']['grippers'][0]                           # old key = the first gripper
    assert d['series']['joints'][0][-1] > 1.0 and d['series']['joints'][7][-1] == 0.0     # joint 1 of the LEFT arm moved; joint 1 of the right did not


def test_two_arm_detail_lists_cameras_with_size_and_the_meta_facts(tmp_path):
    make_two_arm(tmp_path / 'raw')
    d = E.detail(tmp_path / 'raw', DAY, EP)
    assert list(d['cameras']) == ['head', 'wrist_l', 'wrist_r'] and d['cameras']['head']['size'] == [1280, 720]
    assert d['meta']['robot_type'] == 'two_arm_type' and d['meta']['fps'] == 15 and d['meta']['action_streams'] == STREAMS
    assert d['meta']['leader_offsets'] == {'gripper_l': '0.3'} and d['meta']['camera_size'] == SIZES


def test_two_arm_summary_sees_movement_stream_rates_and_the_gripper_of_the_leader(tmp_path):
    make_two_arm(tmp_path / 'raw')
    s = E.row(tmp_path / 'raw', DAY, EP)['summary']
    assert s['moving_fraction'] > 0.3 and s['idle_head_s'] > 1.0                          # movement found on the arm columns, not the grippers
    assert s['rates_hz']['lead_l'] == 50.0 and abs(s['rates_hz']['wrist_r'] - 15) < 1     # a declared stream is measured like the others
    assert s['gripper_changes'] == 1 and not any('gripper command' in w for w in s['warnings'])


def test_two_arm_summary_warns_when_the_leader_gripper_never_changes(tmp_path):
    make_two_arm(tmp_path / 'raw', grip_moves=False)
    s = E.row(tmp_path / 'raw', DAY, EP)['summary']
    assert s['gripper_changes'] == 0 and any('gripper command never changed' in w for w in s['warnings'])
    assert not any('servo' in w for w in s['warnings'])                                    # no servo stream here: nothing to complain about


def test_export_manifest_for_two_arms_carries_names_cameras_robot_type_and_leader(tmp_path):
    make_two_arm(tmp_path / 'raw')
    E.export_manifest(tmp_path / 'raw', 'pi', fps=15, action='leader')
    m = json.loads((tmp_path / 'exports' / 'pi.json').read_text())
    assert m['names'] == STATE_NAMES and m['robot_type'] == 'two_arm_type'
    assert m['cameras'] == {'head': {'size': [1280, 720]}, 'wrist_l': {'size': [848, 480]}, 'wrist_r': {'size': [848, 480]}}
    assert m['action'] == {'source': 'leader', 'horizon_s': 0.3, 'leader': 'filtered'} and m['fps'] == 15


def test_export_manifest_leader_can_be_raw_and_a_bad_name_is_refused(tmp_path):
    make_two_arm(tmp_path / 'raw')
    E.export_manifest(tmp_path / 'raw', 'r', action='leader', leader='raw')
    assert json.loads((tmp_path / 'exports' / 'r.json').read_text())['action']['leader'] == 'raw'
    with pytest.raises(E.EpisodeError, match='leader'):
        E.export_manifest(tmp_path / 'raw', 'x', action='leader', leader='mixed')


def test_leader_action_needs_episodes_that_recorded_the_leader(tmp_path):
    make_episode(tmp_path / 'raw')                                                         # one-arm episode: no action_streams
    with pytest.raises(E.EpisodeError, match='leader'):
        E.export_manifest(tmp_path / 'raw', 'x', action='leader')


def test_episodes_with_different_joints_or_cameras_cannot_share_one_manifest(tmp_path):
    raw = tmp_path / 'raw'
    make_two_arm(raw)
    make_two_arm(raw, ep='ep_0002', extra_meta={'camera_size': {'head': '640x480', 'wrist_l': '848x480', 'wrist_r': '848x480'}})
    with pytest.raises(E.EpisodeError, match='differ'):
        E.export_manifest(raw, 'mix', action='leader')


# ---- one-arm output is pinned: a recording without the new keys reads and exports as before ----
def test_one_arm_detail_and_manifest_keep_exactly_their_old_keys(tmp_path):
    raw = tmp_path / 'raw'
    make_episode(raw)
    d = E.detail(raw, '2026-11-16', 'ep_0001', points=20)
    assert sorted(d['series']) == ['gripper', 'gripper_cmd', 'joints', 't']
    assert len(d['series']['joints']) == 7 and set(d['cameras']['head']) == {'frames', 'first_t'}
    assert sorted(d['meta']) == sorted(('prompt', 'label', 'fields', 'robot', 'joint_names', 'cameras', 'events', 'started_at', 'ended_at'))
    E.export_manifest(raw, 'old')
    m = json.loads((tmp_path / 'exports' / 'old.json').read_text())
    assert sorted(m) == ['action', 'created_at', 'episodes', 'fps', 'labels', 'name', 'version']
    assert sorted(m['episodes'][0]) == ['id', 'label', 'prompt', 'robot_mode', 'trim_end_s', 'trim_start_s']


def test_endpoints_serve_a_two_arm_episode_and_export_leader(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from robot_agent.api import recordings as api
    from robot_agent.core import recorder as R
    make_two_arm(tmp_path / 'raw')
    monkeypatch.setattr(api, 'bridge', lambda: R.RecorderBridge(lambda: {'dir': str(tmp_path / 'raw')}, lambda: None))
    app = FastAPI(); app.include_router(api.router)
    c = TestClient(app)
    d = c.get(f'/recordings/{DAY}/{EP}').json()
    assert len(d['series']['joints']) == 14 and d['cameras']['wrist_r']['size'] == [848, 480]      # the response model keeps the new keys
    e = c.post('/recordings/export', json={'name': 'pi', 'fps': 15, 'action': 'leader', 'leader': 'raw'})
    assert e.status_code == 200
    m = json.loads((tmp_path / 'exports' / 'pi.json').read_text())
    assert m['action']['leader'] == 'raw' and len(m['names']) == 16
