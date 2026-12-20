"""Terminal diagnostics without request values, provider payloads or raw URLs."""
from contextvars import ContextVar
import logging
from time import monotonic
from uuid import uuid4


logger = logging.getLogger("uvicorn.error.studio")
request_id = ContextVar("studio_request_id", default=None)
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}


def event(message, *args):
    logger.info("[%s] " + message, request_id.get() or "worker", *args)


def other_access(record):
    # Uvicorn normally includes the raw query string in its response-start log.
    return request_id.get() is None


class RequestLog:
    def __init__(self, app):
        self.app = app
        logging.getLogger("uvicorn.access").addFilter(other_access)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        token = request_id.set(uuid4().hex[:8])
        start = monotonic()
        started = False

        def report(status):
            method = scope["method"] if scope["method"] in METHODS else "OTHER"
            route = getattr(scope.get("route"), "path", "<unmatched>")
            event("%s %s %d %dms", method, route, status, (monotonic() - start) * 1000)

        async def respond(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                report(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, respond)
        except Exception:
            if not started:
                report(500)
            raise
        finally:
            request_id.reset(token)
