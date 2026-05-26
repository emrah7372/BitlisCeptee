from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    """
    Canonical error codes sent to clients.
    String enum so they serialize cleanly to JSON without extra conversion.
    """

    # 4xx client errors
    VALIDATION_ERROR        = "VALIDATION_ERROR"       # 422 — request schema failure
    BAD_REQUEST             = "BAD_REQUEST"            # 400 — generic bad input
    AUTHENTICATION_REQUIRED = "AUTHENTICATION_REQUIRED"  # 401 — missing / invalid token
    TOKEN_REVOKED           = "TOKEN_REVOKED"          # 401 — logged-out token
    PERMISSION_DENIED       = "PERMISSION_DENIED"      # 403 — authenticated but no access
    NOT_FOUND               = "NOT_FOUND"              # 404 — resource missing
    METHOD_NOT_ALLOWED      = "METHOD_NOT_ALLOWED"     # 405
    CONFLICT                = "CONFLICT"               # 409 — duplicate / state conflict
    UNPROCESSABLE           = "UNPROCESSABLE"          # 422 — semantic validation fail
    RATE_LIMITED            = "RATE_LIMITED"           # 429 — too many requests

    # 5xx server errors
    INTERNAL_ERROR          = "INTERNAL_ERROR"         # 500 — unhandled exception
    SERVICE_UNAVAILABLE     = "SERVICE_UNAVAILABLE"    # 503 — DB / Redis down


# Mapping from HTTP status code to a default ErrorCode
_STATUS_TO_CODE: dict[int, ErrorCode] = {
    400: ErrorCode.BAD_REQUEST,
    401: ErrorCode.AUTHENTICATION_REQUIRED,
    403: ErrorCode.PERMISSION_DENIED,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
    409: ErrorCode.CONFLICT,
    422: ErrorCode.VALIDATION_ERROR,
    429: ErrorCode.RATE_LIMITED,
    500: ErrorCode.INTERNAL_ERROR,
    503: ErrorCode.SERVICE_UNAVAILABLE,
}


def error_code_for_status(status: int) -> ErrorCode:
    return _STATUS_TO_CODE.get(status, ErrorCode.INTERNAL_ERROR)


# ---------------------------------------------------------------------------
# Base application exception
# ---------------------------------------------------------------------------

class AppError(Exception):
    """
    Base for all intentional application-layer exceptions.

    Raise from service / business logic. The global exception handler in
    api/exception_handlers.py catches any AppError that escapes a route
    handler and converts it to the standard error envelope — so even if a
    developer forgets try/except, the client gets a correct status code and
    message rather than a generic 500.

    Route handlers may still catch AppError subclasses and re-raise as
    HTTPException (the existing _raise() pattern). Both paths work.

    Usage in service layer:
        raise AppError("Line not found.", status_code=404)
        raise AppError("Duplicate code.", status_code=409, error_code=ErrorCode.CONFLICT)
    """

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: ErrorCode | None = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.error_code: ErrorCode = error_code or error_code_for_status(status_code)
        super().__init__(message)
