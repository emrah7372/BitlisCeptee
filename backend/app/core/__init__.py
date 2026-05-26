"""
Public re-exports for the core package.

Import from here for cleaner service/route code:

    from app.core import AppError, ErrorCode, get_logger, ok, created
"""
from app.core.errors import AppError, ErrorCode, error_code_for_status
from app.core.logging import get_logger, setup_logging
from app.core.responses import ApiErrorResponse, ApiResponse, created, error_json, ok

__all__ = [
    # errors
    "AppError",
    "ErrorCode",
    "error_code_for_status",
    # logging
    "get_logger",
    "setup_logging",
    # responses
    "ApiResponse",
    "ApiErrorResponse",
    "ok",
    "created",
    "error_json",
]
