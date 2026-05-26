from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.config import settings

# ---------------------------------------------------------------------------
# Standard LogRecord instance fields — must be defined before formatters.
# ---------------------------------------------------------------------------

_LOGRECORD_FIELDS: frozenset[str] = frozenset({
    "name", "msg", "args", "levelname", "levelno", "pathname", "filename",
    "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName",
    "created", "msecs", "relativeCreated", "thread", "threadName",
    "processName", "process", "message", "asctime", "taskName",
})

# ---------------------------------------------------------------------------
# JSON formatter  (production)
# ---------------------------------------------------------------------------


class _JsonFormatter(logging.Formatter):
    """Emits one JSON object per log record — machine-readable in production."""

    def format(self, record: logging.LogRecord) -> str:
        log: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Only include custom keys injected via extra={...}
        for key, val in record.__dict__.items():
            if key not in _LOGRECORD_FIELDS and not key.startswith("_"):
                log[key] = val

        if record.exc_info:
            log["exc"] = self.formatException(record.exc_info)

        return json.dumps(log, default=str, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Readable formatter  (development)
# ---------------------------------------------------------------------------


class _DevFormatter(logging.Formatter):
    _COLORS = {
        "DEBUG":    "\033[36m",   # cyan
        "INFO":     "\033[32m",   # green
        "WARNING":  "\033[33m",   # yellow
        "ERROR":    "\033[31m",   # red
        "CRITICAL": "\033[35m",   # magenta
    }
    _RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self._COLORS.get(record.levelname, "")
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        prefix = f"{color}[{record.levelname[0]}]{self._RESET} {ts}"
        base = f"{prefix}  {record.name}  {record.getMessage()}"

        # Only show custom keys injected via extra={...}
        extras = {
            k: v for k, v in record.__dict__.items()
            if k not in _LOGRECORD_FIELDS and not k.startswith("_")
        }
        if extras:
            base += "  " + "  ".join(f"{k}={v}" for k, v in extras.items())

        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)

        return base


# ---------------------------------------------------------------------------
# Public setup
# ---------------------------------------------------------------------------

def setup_logging() -> None:
    """
    Configure the root logger once at application startup.
    Called from main.py before any other setup.

    - development  → colored readable output to stdout
    - production   → JSON output to stdout (for log aggregators)
    """
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if settings.environment == "development" else logging.INFO)

    # Remove any existing handlers (uvicorn adds its own)
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    if settings.environment == "development":
        handler.setFormatter(_DevFormatter())
    else:
        handler.setFormatter(_JsonFormatter())

    root.addHandler(handler)

    # Silence noisy third-party loggers in production
    if settings.environment != "development":
        logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
        logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced logger.  Usage: logger = get_logger(__name__)"""
    return logging.getLogger(name)
