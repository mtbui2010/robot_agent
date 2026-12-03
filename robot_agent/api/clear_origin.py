"""Releasing the emergency stop asks the same question as every command (``dashboards.py``, ``trusted_dashboards.py``).

The route asks it itself too, so an app that mounts the e-stop router without ``create_app`` is not left open.
"""
from fastapi import HTTPException, Request

from .dashboards import check


def require_may_clear(request: Request) -> None:
    """HTTPException 403, with the ``make dashboard-add`` line, for a caller that may not clear the latch."""
    refused = check(request)
    if refused:
        raise HTTPException(403, refused[0])
