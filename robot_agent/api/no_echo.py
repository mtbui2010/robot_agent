"""A request body that cannot be read is answered without repeating it: it may hold a key (docs/secrets.md)."""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute


class NoEchoRoute(APIRoute):
    """A 422 says which field is wrong and why, without the ``input`` FastAPI would send back."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def no_echo(request: Request):
            try:
                return await handle(request)
            except RequestValidationError as e:
                errors = [{k: v for k, v in error.items() if k in ('type', 'loc', 'msg')} for error in e.errors()]
                return JSONResponse({'detail': errors}, status_code=422)
        return no_echo
