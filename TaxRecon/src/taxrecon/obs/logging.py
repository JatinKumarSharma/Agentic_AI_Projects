"""JSON logging with a secret-redaction filter (plan 05 §5)."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_SECRET_RE = re.compile(r"(token|secret|password|authorization|api_?key)", re.IGNORECASE)
_REDACTED = "***"


def redact(value: object) -> object:
    if isinstance(value, Mapping):
        out: dict[str, object] = {}
        for k, v in value.items():
            key = str(k)
            out[key] = _REDACTED if _SECRET_RE.search(key) else redact(v)
        return out
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        if record.exc_info and record.exc_info[0] is not None:
            payload["exc"] = self.formatException(record.exc_info)
        extra = getattr(record, "ctx", None)
        if isinstance(extra, dict):
            payload.update(extra)  # type: ignore[typeddict-item]
        return json.dumps(redact(payload), ensure_ascii=False, default=str)


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    for noisy in ("uvicorn.access", "uvicorn.error", "uvicorn"):
        noisy_logger = logging.getLogger(noisy)
        noisy_logger.handlers = [handler]
