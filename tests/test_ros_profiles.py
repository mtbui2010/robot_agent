"""ROS release profiles are data: one yaml per release, same keys, provenance honest (docs/bus.md)."""
import logging
import re

import pytest

from robot_agent.connect.ros.profile import PROFILE_DIR, known_distros, load_profile
from robot_agent.contract.bus import BusConfigError


def _keys(d, prefix=""):
    out = set()
    for k, v in d.items():
        if k in ("provenance", "known_differences"):
            continue
        out |= _keys(v, f"{prefix}{k}.") if isinstance(v, dict) else {prefix + k}
    return out


def test_both_profiles_load_and_name_themselves():
    assert {"humble", "jazzy"} <= set(known_distros())
    for n in ("humble", "jazzy"):
        assert load_profile(n).distro == n


def test_same_key_set():
    assert _keys(load_profile("humble").data) == _keys(load_profile("jazzy").data)


def test_humble_has_no_assumed_row_and_jazzy_no_sourced_row():
    h, j = load_profile("humble").data, load_profile("jazzy").data
    assert h["assumed"] is False and all(r["status"] == "sourced" for r in h["provenance"].values())
    assert j["assumed"] is True and all(r["status"] == "assumed" for r in j["provenance"].values())
    assert j["verified_by"] is None


def test_unknown_distro_falls_back_to_humble_with_one_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="robot_agent.ros_profile"):
        p = load_profile("iron")
    assert p.distro == "humble"
    assert [r.getMessage() for r in caplog.records] == ["profile for 'iron' missing, using 'humble'"]


def test_env_ros_distro_selects_the_profile(monkeypatch):
    monkeypatch.setenv("ROS_DISTRO", "jazzy")
    assert load_profile().distro == "jazzy"


def test_message_type_names_are_well_formed():
    rx = re.compile(r"^\w+/(msg|srv|action)/\w+$")
    for n in ("humble", "jazzy"):
        for k, v in load_profile(n).get("message_types").items():
            assert rx.match(v), (n, k, v)


def test_get_and_is_assumed():
    p = load_profile("humble")
    assert p.get("controller_switch.service_template") == "/{group}/controller_manager/switch_controller"
    assert p.is_assumed("qos.camera") is False
    assert load_profile("jazzy").is_assumed("qos.camera") is True
    with pytest.raises(BusConfigError, match="no key 'qos.nope'"):
        p.get("qos.nope")


def test_profiles_are_packaged():
    assert "profiles/*.yaml" in (PROFILE_DIR.parents[3] / "pyproject.toml").read_text()


def test_strict_mode_makes_an_unknown_distro_an_error(monkeypatch):
    from robot_agent.contract.bus import BusConfigError
    monkeypatch.setenv("ROBOT_AGENT_ROS_PROFILE_STRICT", "1")
    with pytest.raises(BusConfigError, match="rolling"):
        load_profile("rolling")
    assert load_profile("humble").distro == "humble"
