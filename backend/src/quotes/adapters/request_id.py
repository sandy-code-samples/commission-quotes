"""Gives each request an ID that appears on every line logged while handling it."""

import logging
from contextvars import ContextVar
from uuid import uuid4

from starlette.types import ASGIApp, Receive, Scope, Send

# Each request is handled in its own task, and each task has its own value.
_request_id: ContextVar[str] = ContextVar("request_id", default="-")


def current_request_id() -> str:
    return _request_id.get()


class RequestIdMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            # Not reset afterwards, because unexpected errors are logged outside this middleware.
            _request_id.set(uuid4().hex)
        await self._app(scope, receive, send)


class RequestIdFilter(logging.Filter):
    """Adds request_id to each record, including those from libraries, for the log format."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = current_request_id()
        return True
