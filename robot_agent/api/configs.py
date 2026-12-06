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

READONLY_DETAIL = "common config is read-only here: edit it in the repository or on the real robot's dashboard"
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


def _layers_call(call, status: int):
    """Run a ConfigManager layer call; its ValueError (switch off, required group) becomes *status*."""
    try:
        return call()
    except KeyError as e:                                  # an unknown group
        raise HTTPException(status_code=404, detail=e.args[0])
    except ValueError as e:
        raise HTTPException(status_code=status, detail=str(e))


@router.get('/skill-configs/layers')
def get_layers():
    """The common and the site layer, raw (docs/common_config.md); secrets hidden."""
    view = _layers_call(current().cm.layers_view, 404)
    return {**view, 'common': hide(view['common'])[0], 'site': hide(view['site'])[0]}


@router.get('/skill-configs/common/{name}/impact')
def common_impact(name: str):
    cm = current().cm
    _layers_call(cm.layers_view, 404)                      # switch off: 404
    return _layers_call(lambda: cm.common_impact(name), 400)     # required group: 400, unknown: 404


@router.put('/skill-configs/common/{name}', **OPEN)
async def put_common(name: str, body: dict):
    """Body ``{value}``: write the group into the common file (a '' or absent secret keeps the stored one)."""
    if 'value' not in body:
        raise HTTPException(status_code=400, detail='body must be {"value": ...}')
    cm, value = current().cm, body['value']
    if not isinstance(value, dict):
        raise HTTPException(status_code=400, detail='"value" must be a JSON object')
    view = _layers_call(cm.layers_view, 400)               # refuses when the switch is off
    if view['common_readonly']:                            # before any write or secret handling
        raise HTTPException(status_code=403, detail=READONLY_DETAIL)
    stored = view['common'].get(name)
    if isinstance(stored, dict) and isinstance(value, dict):
        value = keep(value, stored)
    answer = _layers_call(lambda: cm.put_common(name, value), 400)
    return _with_warning({'ok': True, **answer}, stored, value)


@router.delete('/skill-configs/site/{name}', **OPEN)
async def delete_site_group(name: str):
    """Drop group *name* from the active site (it falls back to common / tasks); answers the effective group."""
    value = _layers_call(lambda: current().cm.delete_site(name), 400)
    return {'ok': True, 'value': hide(value)[0] if value is not None else None}


@router.get('/skill-configs/{name}')
def get_config(name: str):
    val = _resolve(name)
    if val is None:
        raise HTTPException(status_code=404, detail=f'Config "{name}" not found')
    return hide(val)[0]


@router.put('/skill-configs/{name}', response_model=M.Ok, **OPEN)
async def update_config(name: str, body: dict):
    stored = current().cm.site_value(name) if current().cm.layers() else _resolve(name)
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
    stored = current().cm.site_value(name)
    error, saved = current().cm.merge_update(name, base, value)
    if error:
        raise HTTPException(status_code=400, detail=error)
    return _with_warning({'ok': True, 'value': hide(saved)[0]}, stored, saved)
