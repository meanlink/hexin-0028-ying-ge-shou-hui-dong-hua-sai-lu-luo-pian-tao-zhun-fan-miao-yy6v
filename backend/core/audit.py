import logging

from fastapi import APIRouter, Depends, Query
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from core.access import allow
from core.db import transaction
from core.request_context import new_request_id

router = APIRouter(tags=["Audit"])
logger = logging.getLogger(__name__)
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def record(request_id, actor, method, path, status):
    try:
        with transaction() as conn:
            conn.execute(
                "INSERT INTO audit_events(request_id, actor, method, path, status) VALUES (%s,%s,%s,%s,%s)",
                (request_id, actor, method, path, status),
            )
    except Exception:
        logger.exception("Unable to write audit event %s", request_id)


class AuditMiddleware:
    """Pure ASGI middleware: the trail lands after the response is sent."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        status = 500

        async def send_wrapper(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        await self.app(scope, receive, send_wrapper)
        if scope["method"] in WRITE_METHODS:
            state = scope.get("state") or {}
            route = scope.get("route")
            await BackgroundTask(
                run_in_threadpool,
                record, state.get("request_id", new_request_id()), state.get("actor"),
                scope["method"], getattr(route, "path", "<unmatched>"), status,
            )()


@router.get("/audit")
def recent_events(limit: int = Query(25, ge=1, le=100), _user=Depends(allow("admin"))):
    with transaction() as conn:
        return conn.execute(
            "SELECT request_id, actor, method, path, status, happened_at "
            "FROM audit_events ORDER BY id DESC LIMIT %s",
            (limit,),
        ).fetchall()
