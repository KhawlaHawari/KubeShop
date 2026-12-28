"""Code shared by the four services: JSON logs, health check and HTTP calls."""

import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

log = logging.getLogger("shop")

# ID of the request being handled. The same ID follows a request from service
# to service, so all its log lines can be found together.
request_id: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    """Writes each log record as one line of JSON."""

    def __init__(self, service: str):
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "service": self.service,
            "request_id": request_id.get(),
            "message": record.getMessage(),
        }
        # Extra values are passed as: log.info("text", extra={"data": {...}})
        entry.update(getattr(record, "data", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def setup_logging(service: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)

    # Send the web server's own messages through the same JSON handler.
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    # We write our own line per request, so silence these duplicates.
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("httpx").setLevel(logging.WARNING)


def create_app(service: str) -> FastAPI:
    """Creates a web app with JSON logs and a /health endpoint."""
    setup_logging(service)
    app = FastAPI(title=f"KubeShop {service}")

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        request_id.set(request.headers.get("X-Request-ID", uuid.uuid4().hex)[:64])
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unexpected error")
            response = JSONResponse({"detail": "internal error"}, status_code=500)

        response.headers["X-Request-ID"] = request_id.get()
        # Health checks run every few seconds and would hide the useful logs.
        if request.url.path != "/health":
            log.log(
                logging.ERROR if response.status_code >= 500 else logging.INFO,
                "request handled",
                extra={"data": {
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                }},
            )
        return response

    # Only says "this process answers". It does not call other services:
    # otherwise one failure would make every service look broken.
    @app.get("/health")
    async def health():
        return {"status": "ok", "service": service}

    return app


async def call(client: httpx.AsyncClient, method: str, path: str, **kwargs):
    """Calls another service and returns its JSON answer.

    A failure becomes a clear HTTP error for our own caller:
    504 = no answer in time, 502 = unreachable or broken,
    4xx = the request itself was wrong, so it is passed on unchanged.
    """
    target = f"{method} {client.base_url.host}{path}"
    try:
        response = await client.request(
            method, path, headers={"X-Request-ID": request_id.get()}, **kwargs
        )
    except httpx.TimeoutException:
        log.error("call timed out", extra={"data": {"target": target}})
        raise HTTPException(504, "a service took too long to answer")
    except httpx.RequestError as error:
        log.error("call failed", extra={"data": {"target": target, "error": str(error)}})
        raise HTTPException(502, "a service is unreachable")

    if response.status_code >= 500:
        log.error("call failed", extra={"data": {"target": target, "status": response.status_code}})
        raise HTTPException(502, "a service returned an error")
    if response.status_code >= 400:
        raise HTTPException(response.status_code, response.json().get("detail"))
    return response.json()
