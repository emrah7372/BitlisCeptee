from __future__ import annotations

from typing import Any, Generic, TypeVar

from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.errors import ErrorCode

T = TypeVar("T")

# ---------------------------------------------------------------------------
# Standard response envelope
# ---------------------------------------------------------------------------


class ApiResponse(BaseModel, Generic[T]):
    """
    Canonical success envelope.

    Use for NEW endpoints that want to participate in the standard structure.
    Existing endpoints continue to return their own models — error responses
    are standardized via exception handlers regardless.

    Example:
        @router.get("/foo", response_model=ApiResponse[FooSchema])
        async def get_foo() -> ApiResponse[FooSchema]:
            return ok(FooSchema(...))
    """

    success: bool = True
    data: T | None = None
    message: str = "OK"


class ApiErrorResponse(BaseModel):
    """Shape of all error responses after exception handlers run."""

    success: bool = False
    message: str
    error_code: str
    details: Any = None       # list[dict] for validation errors, else None


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------


def ok(data: T, message: str = "OK") -> ApiResponse[T]:
    """Wrap a value in a successful ApiResponse."""
    return ApiResponse(success=True, data=data, message=message)


def created(data: T, message: str = "Created") -> ApiResponse[T]:
    return ApiResponse(success=True, data=data, message=message)


def error_json(
    status_code: int,
    message: str,
    error_code: str | ErrorCode,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """
    Build a JSONResponse with the canonical error envelope.
    Used by exception handlers — not normally called from route handlers.
    """
    # ErrorCode is a str-enum; use .value to get the bare string in all Python versions.
    code_str = error_code.value if hasattr(error_code, "value") else str(error_code)
    body = ApiErrorResponse(
        success=False,
        message=message,
        error_code=code_str,
        details=details,
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(),
        headers=headers,
    )
