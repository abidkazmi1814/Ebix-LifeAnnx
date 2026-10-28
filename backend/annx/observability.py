"""Correlation IDs and request logs (PRD gap assessment, Phase 1: DD-03, NFR-07, BR-10).

Every request gets a correlation ID: the caller's `X-Correlation-ID` when it is a safe token, otherwise a new one.
It is returned in the response header, written on one structured (JSON) log line per request, recorded on
submission attempts, and quoted in the body of an unexpected error so support can find the request. Log lines hold
no request bodies, query strings or personal data.
"""

import json
import logging
import re
import time
import uuid
from contextvars import ContextVar

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

HEADER = "X-Correlation-ID"
_SAFE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_current: ContextVar[str | None] = ContextVar("annx_correlation_id", default=None)
log = logging.getLogger("annx.request")


def current() -> str | None:
    """The correlation ID of the request being handled (None outside a request)."""
    return _current.get()


def _choose(incoming: str | None) -> str:
    return incoming if incoming and _SAFE.match(incoming) else uuid.uuid4().hex


def _configure_log() -> None:
    """One JSON line per request on the server's standard error; nothing configures the annx loggers otherwise."""
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False


def install(app: FastAPI) -> None:
    _configure_log()

    @app.middleware("http")
    async def correlate(request: Request, call_next):  # noqa: ANN001, ANN202
        cid = _choose(request.headers.get(HEADER))
        token = _current.set(cid)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        except Exception:  # noqa: BLE001  (logged below; never shown to the user)
            log.exception("unhandled error", extra={"correlation_id": cid})
            response = JSONResponse(status_code=500, content={"error": {
                "code": "internal_error",
                "message": f"Something went wrong on our side. If it keeps happening, quote reference {cid}.",
                "details": {"correlation_id": cid}}})
        finally:
            log.info(json.dumps({"event": "request", "correlation_id": cid, "method": request.method,
                                 "path": request.url.path, "status": status,
                                 "duration_ms": round((time.perf_counter() - started) * 1000, 1)}))
            _current.reset(token)
        response.headers[HEADER] = cid
        return response
