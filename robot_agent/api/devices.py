from fastapi import APIRouter
from pydantic import BaseModel

from ..state import current
from ..core.device_manager import ConnectType

router = APIRouter()


class AddConnectReq(BaseModel):
    type: ConnectType
    name: str
    config: dict


class UpdateConnectReq(BaseModel):
    name: str
    config: dict


@router.get('/ros/scan')
def scan_ros():
    return current().dm.scan_ros()


@router.get('/connects')
def list_connects():
    return current().dm.get_all()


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
def add_connect(req: AddConnectReq):
    cid, error = current().dm.add_connect(conn_type=req.type, name=req.name, config=req.config)
    return {'id': cid, 'error': error, 'warning': current().dm.save_warning(cid, error)}


@router.delete('/connects/{cid:path}')
def remove_connect(cid: str):
    return {'ok': current().dm.remove_connect(cid)}


@router.put('/connects/{cid:path}')
def update_connect(cid: str, req: UpdateConnectReq):
    new_id, error = current().dm.update_connect(cid=cid, name=req.name, config=req.config)
    return {'id': new_id, 'error': error, 'warning': current().dm.save_warning(new_id, error)}


@router.post('/connects/{cid:path}/set_active')
def set_active(cid: str):
    """Mark a type='llm' connect as active; peers get cleared. Used by the
    'Active' radio in the DevicePanel UI."""
    ok = current().dm.set_active(cid)
    return {'ok': ok}
