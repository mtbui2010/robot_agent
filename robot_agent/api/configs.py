import copy
from fastapi import APIRouter, HTTPException
from ..core.secret_keep import keep, lost_secrets
from ..core.secret_views import hide
from ..state import current
from ..skill_configs import PROXY_REGISTRY
from typing import Any
from . import models as M
from .models import OPEN
from .no_echo import NoEchoRoute

router = APIRouter(route_class=NoEchoRoute)


def _with_warning(answer: dict, before, after) -> dict:
    """*answer*, plus ``warning`` when the save did not keep a stored secret (its server or item changed)."""
    lost = lost_secrets(before, after)
    if lost:
        answer['warning'] = (f"stored secrets were not kept, type them again: {', '.join(lost)} "
                             '(the server address or the item changed)')
    return answer


def _resolve(name: str):
    """Return the same value the proxy would expose to running skills:
    ConfigManager value if present, else the proxy's hardcoded `_default`."""
    val = current().cm.get(name)
    if val is not None:
        return val
    proxy = PROXY_REGISTRY.get(name)
    if proxy is not None:
        return copy.deepcopy(proxy._default)
    return None


@router.get('/skill-configs', response_model=dict[str, Any])
def list_configs():
    result = current().cm.get_all()
    for name, proxy in PROXY_REGISTRY.items():
        if name not in result:
            result[name] = copy.deepcopy(proxy._default)
    return hide(result)[0]          # no secret leaves; a save keeps them (docs/secrets.md)


@router.get('/skill-configs/{name}')
def get_config(name: str):
    val = _resolve(name)
    if val is None:
        raise HTTPException(status_code=404, detail=f'Config "{name}" not found')
    return hide(val)[0]


@router.put('/skill-configs/{name}', response_model=M.Ok, **OPEN)
async def update_config(name: str, body: dict):
    stored = _resolve(name)
    if isinstance(stored, dict):                # '' or absent keeps the stored secret
        body = keep(body, stored)
    error = current().cm.update(name, body)
    if error:
        raise HTTPException(status_code=400, detail=error)
    return _with_warning({'ok': True}, stored, body)


@router.patch('/skill-configs/{name}', response_model=M.OkValue, **OPEN)
async def merge_config(name: str, body: dict):
    """Body ``{base, value}``: the group as the client loaded it and as it is now.
    Only the entries the client changed are written (3-way, per top-level key —
    per location for ENV); returns the saved group, other machines' edits included."""
    base, value = body.get('base'), body.get('value')
    if not isinstance(base, dict) or not isinstance(value, dict):
        raise HTTPException(status_code=400, detail='body must be {"base": {...}, "value": {...}}')
    stored = current().cm.get(name)
    error, saved = current().cm.merge_update(name, base, value)
    if error:
        raise HTTPException(status_code=400, detail=error)
    return _with_warning({'ok': True, 'value': hide(saved)[0]}, stored, saved)
