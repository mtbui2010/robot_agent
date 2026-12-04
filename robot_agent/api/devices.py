import contextlib
import functools

from fastapi import APIRouter
from pydantic import BaseModel

from ..state import current
from ..core.device_manager import ConnectType
from ..core.secret_views import connection_view
from .no_echo import NoEchoRoute

router = APIRouter(route_class=NoEchoRoute)


def _editing():
    """The device manager's card lock: a card edit and a connection edit do not interleave."""
    return getattr(current().dm, 'card_lock', None) or contextlib.nullcontext()


def _one_at_a_time(route):
    @functools.wraps(route)                        # FastAPI reads the wrapped signature
    def edit(*args, **kwargs):
        with _editing():
            return route(*args, **kwargs)
    return edit


def _locked(cid: str) -> str:
    return f"'{cid}' is locked: edit its servers, it cannot be deleted or renamed"


class AddConnectReq(BaseModel):
    type: ConnectType
    name: str
    config: dict


class UpdateConnectReq(BaseModel):
    name: str
    config: dict
    clear_secrets: list[str] = []      # names as in `secrets_set` of GET /connects


@router.get('/ros/scan')
def scan_ros():
    return current().dm.scan_ros()


@router.get('/connects')
def list_connects():
    """Every connection, without its secrets; ``secrets_set`` names those that are set (docs/secrets.md)."""
    return [connection_view(entry) for entry in current().dm.get_all()]


@router.get('/connects/status')
def connects_status(fresh: bool = False):
    """Reachability of every device. Cached for a few seconds so N dashboards
    polling this do not each ping every device; `?fresh=1` forces a re-probe."""
    return current().dm.get_status(max_age=0.0 if fresh else None)


@router.get('/connects/servers')
def connects_servers():
    """Per AI-server connection (vlms / visions / voices and the older llm /
    visionserve / stt): {level: ok | warn | error | unknown, using, servers:
    [{idx, label, status, error, last_sec, cooldown, enabled}]}. What is known
    from the last calls / probes — nothing is probed here."""
    return current().dm.servers_status()


@router.post('/connects')
@_one_at_a_time
def add_connect(req: AddConnectReq):
    target = req.config.get('agent_name') or req.config.get('conn_name') or ''
    if current().dm.is_locked(target) and req.type != 'vlms':
        return {'id': target, 'error': _locked(target), 'warning': ''}
    config = current().dm.with_stored_secrets(req.type, req.config)      # a save of what was read
    cid, error = current().dm.add_connect(conn_type=req.type, name=req.name, config=config)
    return {'id': cid, 'error': error, 'warning': current().dm.save_warning(cid, error)}


@router.delete('/connects/{cid:path}')
@_one_at_a_time
def remove_connect(cid: str):
    if current().dm.is_locked(cid):
        return {'ok': False, 'error': _locked(cid)}
    return {'ok': current().dm.remove_connect(cid)}


@router.put('/connects/{cid:path}')
@_one_at_a_time
def update_connect(cid: str, req: UpdateConnectReq):
    if current().dm.is_locked(cid) and (req.config.get('agent_name') or req.config.get('conn_name') or '') != cid:
        return {'id': cid, 'error': _locked(cid), 'warning': ''}
    new_id, error = current().dm.update_connect(cid=cid, name=req.name, config=req.config,
                                                clear_secrets=req.clear_secrets)
    return {'id': new_id, 'error': error, 'warning': current().dm.save_warning(new_id, error)}


@router.post('/connects/{cid:path}/set_active')
def set_active(cid: str):
    """Mark a type='llm' connect as active; peers get cleared. Used by the
    'Active' radio in the DevicePanel UI."""
    ok = current().dm.set_active(cid)
    return {'ok': ok}
