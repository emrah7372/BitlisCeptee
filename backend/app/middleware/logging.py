from __future__ import annotations

import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import get_logger
from app.core.rate_limit import get_client_ip

logger = get_logger("bitliscepte.access")

# Paths that are too noisy to log at INFO level (logged at DEBUG instead)
_SILENT_PATHS = {"/", "/health", "/ready", "/status", "/docs", "/openapi.json", "/redoc"}


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Logs every HTTP request/response with:
      - request_id   (UUID injected into request.state and response header)
      - method, path, status_code
      - duration_ms
      - client IP
      - user_agent

    Adds two response headers:
      X-Request-ID       — trace identifier, echo it back to Flutter clients
      X-Response-Time    — round-trip duration in milliseconds
    """

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        start = time.perf_counter()

        # ----------------------------------------------------------------
        # Delegate to the actual handler
        # ----------------------------------------------------------------
        try:
            response: Response = await call_next(request)
        except Exception:
            # Unhandled exceptions are caught here only to log them;
            # the exception re-propagates so the exception_handlers in
            # main.py can still format the response.
            duration_ms = (time.perf_counter() - start) * 1000
            logger.error(
                "request_unhandled_exception",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": round(duration_ms, 2),
                },
                exc_info=True,
            )
            raise

        # ----------------------------------------------------------------
        # Attach trace headers
        # ----------------------------------------------------------------
        duration_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = f"{duration_ms:.1f}ms"

        # ----------------------------------------------------------------
        # Log the completed request
        # ----------------------------------------------------------------
        log_level = "debug" if request.url.path in _SILENT_PATHS else "info"
        getattr(logger, log_level)(
            f"{request.method} {request.url.path} → {response.status_code}",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query": str(request.url.query) or None,
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
                "client_ip": get_client_ip(request),
                "user_agent": request.headers.get("user-agent"),
            },
        )

        return response

