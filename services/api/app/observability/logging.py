"""Structured logging with sensitive-data redaction (B03).

One JSON object per line on stdout. The formatter redacts both the message and
every extra field, so a careless `logger.info("... %s", dsn)` cannot publish a
credential.

TDD §9: "Redact bodies, cookies, tokens, names and addresses." Bodies and
headers are never logged at all; this module is the second line of defence.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

from app.observability.trace import trace_id_var

REDACTED = "[REDACTED]"

#: Field names whose value must never be printed.
SENSITIVE_KEYS = (
    r"password|passwd|pwd|passphrase|secret|token|api[_-]?key|apikey|"
    r"authorization|auth[_-]?token|bearer|cookie|set[_-]?cookie|"
    r"session[_-]?id|session|csrf[_-]?token|csrf|private[_-]?key"
)

# Order matters: mask credentials inside URLs and after "Bearer" before the
# generic key/value rule would consume only the first word.
_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]+"), r"\1" + REDACTED),
    (re.compile(r"(?i)\b([a-z][a-z0-9+.\-]*://[^:/\s@]+:)([^@\s]+)@"), r"\1" + REDACTED + "@"),
    (
        re.compile(
            rf"(?i)(\b(?:{SENSITIVE_KEYS})\b[\"']?\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;&}}\]]+)",
        ),
        r"\1" + REDACTED,
    ),
)

_RESERVED_RECORD_FIELDS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


def redact_text(text: str) -> str:
    """Replace credential-looking fragments in a string."""
    redacted = text
    for pattern, replacement in _PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def redact_value(value: Any) -> Any:
    """Redact strings, and strings nested in lists/dicts."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: redact_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    return value


class JsonLogFormatter(logging.Formatter):
    """Render a record as a single JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "trace_id": trace_id_var.get(),
        }
        for key, value in record.__dict__.items():
            if key in _RESERVED_RECORD_FIELDS or key.startswith("_"):
                continue
            payload[key] = redact_value(value)

        if record.exc_info and record.exc_info[0] is not None:
            # The exception *type* is useful; the message may contain a DSN.
            payload["exception"] = getattr(record.exc_info[0], "__name__", "Exception")

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "info") -> None:
    """Install the JSON formatter on the root logger (idempotent)."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Server errors are worth keeping, and they flow through our formatter.
    for name in ("uvicorn", "uvicorn.error"):
        server_logger = logging.getLogger(name)
        server_logger.handlers = []
        server_logger.propagate = True

    # Access lines are dropped entirely: `TraceMiddleware` already writes one
    # structured line per request, and uvicorn's version embeds the client
    # address, which TDD section 9 keeps out of logs.
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.handlers = []
    access_logger.propagate = False
    access_logger.disabled = True
