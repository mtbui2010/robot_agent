"""FastAPI app factory.

Robot packages call `create_app(robot_pkg, ...)` from their own entry script
(e.g. `kcare_robot/main.py`). The factory builds a FastAPI app that wraps the
same `bootstrap()` used by CLI and Python-API modes — so all three modes share
one init path.

Pass either ``config_dir`` (new split layout: ``configs/common`` +
``configs/locations/<site>``) or the legacy ``data_dir`` (single folder). See
``runtime.bootstrap`` for the layout details.

`robot_agent` itself contains no entry point; running ``uvicorn`` directly on
this module is unsupported -- the factory must be called by the robot package.
"""

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse


def _json_default(o: Any):
    if hasattr(o, 'item') and callable(o.item):
        try:
            return o.item()
        except Exception:
            pass
    if hasattr(o, 'tolist') and callable(o.tolist):
        return o.tolist()
    if isinstance(o, (bytes, bytearray)):
        return o.decode('utf-8', errors='replace')
    return str(o)


class NumpyJSONResponse(JSONResponse):
    def render(self, content: Any) -> bytes:
        return json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=False,
            default=_json_default,
            separators=(',', ':'),
        ).encode('utf-8')


def _lifespan(agent_state, robot_pkg: str):
    """The app's startup / shutdown: log boot errors, run the presence heartbeat, stop the ROS node."""
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        import logging
        logger = logging.getLogger('robot_agent')
        logger.info(f'lifespan: startup (robot_pkg={robot_pkg})')
        if agent_state.boot_errors:
            logger.warning(
                f'{len(agent_state.boot_errors)} boot error(s) -- see GET /diagnostics/boot'
            )
        # Heartbeat in configs/common/hosts/<host>.json: lets the other machines
        # sharing this configs folder see which site this one is on.
        try:
            from .presence import Presence
            agent_state.presence = Presence(agent_state)
            agent_state.presence.start()
        except Exception as e:
            logger.warning(f'presence: {e}')
        yield
        logger.info('lifespan: shutdown')
        if agent_state.presence is not None:
            agent_state.presence.stop()
        if agent_state.dm._ros_node:
            agent_state.dm._ros_node.stop()

    return lifespan


def create_app(robot_pkg: str,
               data_dir: Optional[Path] = None,
               config_dir: Optional[Path] = None,
               location: Optional[str] = None) -> FastAPI:
    """Build a FastAPI app bound to `robot_pkg`.

    Pass ``config_dir`` for the split layout (recommended) or ``data_dir`` for
    the legacy single-folder layout. ``location`` forces a starting site;
    otherwise the persisted ``active_location`` is used.
    """
    from .runtime import bootstrap

    # UI mode wants snappy uvicorn startup -> load devices in a background
    # thread (load_devices=False), then bootstrap() returns immediately.
    agent_state = bootstrap(
        robot_pkg=robot_pkg,
        data_dir=data_dir,
        config_dir=config_dir,
        location=location,
        load_devices=False,
        verbose=False,
    )

    from .api.devices import router as devices_router
    from .api.skills import router as skills_router
    from .api.agent import router as agent_router
    from .api.camera import router as camera_router
    from .api.configs import router as configs_router
    from .api.buttons import router as buttons_router
    from .api.diagnostics import router as diagnostics_router
    from .api.locations import router as locations_router
    from .api.planner import router as planner_router
    from .api.robot import router as robot_router
    from .api.tts import router as tts_router
    from .api.map import router as map_router
    from .api.teleop import router as teleop_router
    from .api.recorder import router as recorder_router
    from .api.poses import router as poses_router
    from .api.recordings import router as recordings_router
    from .api.events import router as events_router
    from .api import ai, robot_info, event_stream, estop, plan_check      # the fleet seams (docs/fleet_seams.md): GET /robot/manifest, WS /ws/events
    from .api import dashboards                               # who may command (docs/safety.md)
    from .api import live_pose                                # GET /robot/live-pose, read-only (docs/live_pose.md)

    app = FastAPI(
        title=f'Robot Agent ({robot_pkg})',
        lifespan=_lifespan(agent_state, robot_pkg),
        default_response_class=NumpyJSONResponse,
    )
    app.state.agent_state = agent_state

    # CORS stays open for reading; who may change something is decided by the guard, in front of it
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['*'],
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )
    dashboards.install(app)

    for router in (devices_router, skills_router, configs_router, buttons_router, agent_router, camera_router,
                   diagnostics_router, locations_router, planner_router, robot_router, tts_router, map_router, teleop_router, recorder_router, recordings_router, poses_router, events_router, robot_info.router, event_stream.router, estop.router, dashboards.router, ai.router, plan_check.router, live_pose.router):
        app.include_router(router, prefix='')

    @app.get('/')
    def root():
        return {'status': 'ok', 'app': 'robot_agent', 'robot_pkg': robot_pkg}

    return app
