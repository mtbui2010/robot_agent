"""AI role cards over HTTP (docs/ai_cards.md "HTTP API").

    GET    /ai/cards                  the cards and the declared ones that are missing
    PUT    /ai/cards/{name}           create or replace (body {kind, servers, new_name?})
    DELETE /ai/cards/{name}
    POST   /ai/cards/{name}/restore   create a missing declared card again
    GET    /ai/models?kind=&url=&provider=

All answer 404 for a robot that declares no ``AI_CARDS``. Writing is for the robot computer only (api/dashboards.py LOCAL_ONLY), like every change of a connection. Asking a
server for its models has the same rule (robot computer and an allowed page): the request chooses the address the
robot calls.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel

from ..core.ai_cards import manage, models
from ..state import current
from . import dashboards
from .trusted_dashboards import local_refusal


def _opted_in() -> None:
    """A robot without ``AI_CARDS`` has no such routes: the dashboard then shows its older panel."""
    if not getattr(current().dm, 'cards_on', False):
        raise HTTPException(status_code=404, detail='this robot declares no AI_CARDS')


class _NoEchoRoute(APIRoute):
    """A body that cannot be read is answered without repeating it: it may hold a key."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def no_echo(request: Request):
            try:
                return await handle(request)
            except RequestValidationError as e:
                errors = [{k: v for k, v in error.items() if k in ('type', 'loc', 'msg')} for error in e.errors()]
                return JSONResponse({'detail': errors}, status_code=422)
        return no_echo


router = APIRouter(route_class=_NoEchoRoute, dependencies=[Depends(_opted_in)])


class CardReq(BaseModel):
    kind: str
    servers: list
    new_name: Optional[str] = None


@router.get('/ai/cards')
def list_cards():
    state = current()
    return manage.list_cards(state.dm, llm_set=bool(getattr(state.ua, '_llm_cfg', None)))


@router.put('/ai/cards/{name}')
def put_card(name: str, req: CardReq):
    return manage.put_card(current().dm, name, req.kind, req.servers, req.new_name)


@router.delete('/ai/cards/{name}')
def delete_card(name: str):
    return manage.delete_card(current().dm, name)


@router.post('/ai/cards/{name}/restore')
def restore_card(name: str):
    return manage.restore_card(current().dm, name)


@router.get('/ai/models')
def list_models(request: Request, kind: str, url: str = '', provider: str = ''):
    client = request.client.host if request.client else ''
    # the guard in front of the app leaves a GET open, so both rules of a connection change are asked here
    refused = local_refusal(client, 'the robot computer') or dashboards.check(request)
    if refused:
        raise HTTPException(status_code=403, detail=refused[0])
    return models.server_models(kind if kind in ('vlms', 'visions', 'voices', 'vlas') else 'voices', url, provider)
