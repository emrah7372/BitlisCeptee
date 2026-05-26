from __future__ import annotations

"""
Centralized exception handlers registered on the FastAPI app in main.py.

Every error — validation, auth, 404, business logic, unhandled crash — goes
through one of these handlers and exits as a uniform JSON envelope:

    {
        "success":    false,
        "message":    "Human-readable description",
        "error_code": "SNAKE_CASE_CODE",
        "details":    null          # or list[dict] for validation errors
    }

Existing SUCCESS responses are NOT touched; they keep their current shape.
"""

import traceback

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError, ErrorCode, error_code_for_status
from app.core.logging import get_logger
from app.core.responses import error_json

logger = get_logger("bitliscepte.error")


# ---------------------------------------------------------------------------
# Helper: pull request_id injected by the logging middleware (best-effort)
# ---------------------------------------------------------------------------

def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


# ---------------------------------------------------------------------------
# 1. Application domain errors  (AppError and subclasses)
# ---------------------------------------------------------------------------

async def app_error_handler(
    request: Request,
    exc: AppError,
) -> JSONResponse:
    """
    Catches any AppError (or subclass) that escapes a route handler.

    These are intentional, expected failures — wrong input, resource not
    found, business rule violation — so we log at WARNING, never ERROR.
    The status_code and error_code carried on the exception drive the response
    exactly as if the route handler had raised an HTTPException itself.
    """
    logger.warning(
        f"app_error: {exc.message}",
        extra={
            "request_id": _request_id(request),
            "method": request.method,
            "path": request.url.path,
            "status_code": exc.status_code,
            "error_code": exc.error_code.value,
        },
    )
    return error_json(
        status_code=exc.status_code,
        message=exc.message,
        error_code=exc.error_code,
    )


# ---------------------------------------------------------------------------
# 2. HTTP exceptions  (FastAPI + Starlette)
# ---------------------------------------------------------------------------

async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """
    Catches any HTTPException raised in route handlers or dependencies.

    Recognises special sub-cases:
      - 401 "Token has been revoked." → error_code TOKEN_REVOKED
      - 403 "Admin privileges required." → error_code PERMISSION_DENIED
    """
    error_code = error_code_for_status(exc.status_code)

    # Refine codes for well-known messages that carry more semantics
    detail: str = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    detail_lower = detail.lower()

    if "revoked" in detail_lower:
        error_code = ErrorCode.TOKEN_REVOKED
    elif exc.status_code == 401:
        error_code = ErrorCode.AUTHENTICATION_REQUIRED
    elif exc.status_code == 403 and "not authenticated" in detail_lower:
        # HTTPBearer raises 403 "Not authenticated" when no token is supplied.
        # This is semantically a 401; we keep 403 status but use the right code.
        error_code = ErrorCode.AUTHENTICATION_REQUIRED
    elif exc.status_code == 403:
        error_code = ErrorCode.PERMISSION_DENIED

    log_level = "warning" if exc.status_code < 500 else "error"
    getattr(logger, log_level)(
        f"HTTP {exc.status_code}: {detail}",
        extra={
            "request_id": _request_id(request),
            "method": request.method,
            "path": request.url.path,
            "status_code": exc.status_code,
            "error_code": error_code.value,
        },
    )

    headers = getattr(exc, "headers", None) or {}
    return error_json(
        status_code=exc.status_code,
        message=detail,
        error_code=error_code,
        headers=headers,
    )


# ---------------------------------------------------------------------------
# 3. Request validation errors  (Pydantic / FastAPI 422)
# ---------------------------------------------------------------------------

async def request_validation_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """
    Formats Pydantic v2 validation errors into a flat, Flutter-friendly list.

    Each item in `details`:
        { "field": "body.email", "message": "value is not a valid email" }
    """
    details = [
        {
            "field": ".".join(str(loc) for loc in err["loc"]),
            "message": err["msg"],
            "type": err["type"],
        }
        for err in exc.errors()
    ]

    logger.warning(
        "request_validation_error",
        extra={
            "request_id": _request_id(request),
            "method": request.method,
            "path": request.url.path,
            "error_count": len(details),
        },
    )

    return error_json(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Request validation failed. Check the 'details' field.",
        error_code=ErrorCode.VALIDATION_ERROR,
        details=details,
    )


# ---------------------------------------------------------------------------
# 4. Response validation errors  (shouldn't reach prod, but guard anyway)
# ---------------------------------------------------------------------------

async def response_validation_handler(
    request: Request,
    exc: ResponseValidationError,
) -> JSONResponse:
    logger.error(
        "response_validation_error",
        extra={
            "request_id": _request_id(request),
            "method": request.method,
            "path": request.url.path,
        },
        exc_info=True,
    )
    return error_json(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Internal response serialization error.",
        error_code=ErrorCode.INTERNAL_ERROR,
    )


# ---------------------------------------------------------------------------
# 5. Catch-all — unhandled Python exceptions  (500)
# ---------------------------------------------------------------------------

async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """
    Last-resort handler for anything not caught by the handlers above.
    Logs the full stack trace; never leaks it to the client.
    """
    logger.critical(
        "unhandled_exception",
        extra={
            "request_id": _request_id(request),
            "method": request.method,
            "path": request.url.path,
            "exc_type": type(exc).__name__,
            "traceback": traceback.format_exc(),
        },
    )
    return error_json(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="An unexpected error occurred. Please try again later.",
        error_code=ErrorCode.INTERNAL_ERROR,
    )
