"""ROS release profiles: declared data (profiles/<distro>.yaml), the only place the adapter learns a release's facts.

`load_profile()` reads env ROS_DISTRO; an unknown release falls back to the humble profile with one logged warning, so a
robot on an unlisted release behaves as it does today. ROBOT_AGENT_ROS_PROFILE_STRICT=1 makes it an error instead
(BusConfigError). No ROS import here.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional

import yaml

from robot_agent.contract.bus import BusConfigError

log = logging.getLogger("robot_agent.ros_profile")
PROFILE_DIR = Path(__file__).parent / "profiles"
FALLBACK = "humble"


@dataclass(frozen=True)
class Profile:
    data: Mapping[str, Any]
    source: str = ""

    @property
    def distro(self) -> str:
        return str(self.data.get("ros_distro", ""))

    def get(self, dotted: str) -> Any:
        """A value by dotted path (`controller_switch.service_template`); BusConfigError names the key and the file."""
        cur: Any = self.data
        for part in dotted.split("."):
            if not isinstance(cur, Mapping) or part not in cur:
                raise BusConfigError(f"profile {self.source or self.distro}: no key {dotted!r}", where=dotted)
            cur = cur[part]
        return cur

    def is_assumed(self, dotted: str) -> bool:
        """True unless the value, or the nearest ancestor with a provenance row, is sourced / verified."""
        prov = self.data.get("provenance") or {}
        parts = dotted.split(".")
        for n in range(len(parts), 0, -1):
            row = prov.get(".".join(parts[:n]))
            if row is not None:
                return row.get("status") == "assumed"
        return bool(self.data.get("assumed"))


def known_distros() -> list:
    return sorted(p.stem for p in PROFILE_DIR.glob("*.yaml"))


def load_profile(distro: Optional[str] = None) -> Profile:
    name = (distro or os.environ.get("ROS_DISTRO") or FALLBACK).strip()
    path = PROFILE_DIR / f"{name}.yaml"
    if not path.is_file():
        if os.environ.get("ROBOT_AGENT_ROS_PROFILE_STRICT", "") not in ("", "0"):
            raise BusConfigError(f"no ROS profile for '{name}' (known: {', '.join(known_distros())}); "
                                 f"add connect/ros/profiles/{name}.yaml (docs/bus.md, 'Adding a release')", where=name)
        log.warning("profile for '%s' missing, using '%s'", name, FALLBACK)
        path = PROFILE_DIR / f"{FALLBACK}.yaml"
    return Profile(yaml.safe_load(path.read_text(encoding="utf-8")), str(path))
