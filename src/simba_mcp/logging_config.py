"""Structured logging configuration for Simba MCP (#108).

In hosted HTTP mode each log line defaults to one JSON object on stderr carrying
``ts``, ``level``, ``logger``, ``msg``, ``request_id``, and ``tool`` (matching
Simba backend field names) so operators can correlate a single request across
nginx, mcp-server, the Flask API, Celery workers, and Sentry.

In stdio mode and when ``SIMBA_MCP_LOG_FORMAT=text`` is set, logging stays plain
text on stderr (never stdout, which carries the stdio JSON-RPC wire).
"""

from __future__ import annotations

import json
import logging
import logging.config
import os
from datetime import UTC, datetime

LOG_FORMATS = ("json", "text")
JSON_FIELDS = ("ts", "level", "logger", "msg", "request_id", "tool")
PLAIN_FORMAT = (
    "%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s tool=%(tool)s %(message)s"
)

_configured = False


class JsonFormatter(logging.Formatter):
    """Format one JSON object per line; add ``exc`` only when an exception is attached."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
            "tool": getattr(record, "tool", None),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        elif record.exc_text:
            payload["exc"] = record.exc_text
        return json.dumps(payload, ensure_ascii=False, default=str)


def log_format_effective(raw: str | None, *, serving_http: bool) -> tuple[str, str]:
    """Return (effective_format, source) for SIMBA_MCP_LOG_FORMAT.

    Hosted HTTP defaults to ``json``; stdio defaults to ``text``. Unrecognized
    values fall back to the transport default rather than breaking startup.
    """
    value = ("" if raw is None else raw).strip().lower()
    if value in LOG_FORMATS:
        return value, "environment"
    if serving_http:
        return "json", "http-default"
    return "text", "stdio-default"


def json_lines_enabled(*, serving_http: bool = True) -> bool:
    """Return True when structured JSON lines should be emitted."""
    fmt, _ = log_format_effective(os.environ.get("SIMBA_MCP_LOG_FORMAT"), serving_http=serving_http)
    return fmt == "json"


class UnknownToolLogFilter(logging.Filter):
    """Keep arbitrary search terms in unknown tool names out of the SDK diagnostic."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if (
            record.msg == "Tool %r failed: %r"
            and isinstance(args, tuple)
            and len(args) == 2
            and args[1] == f"Unknown tool: {args[0]}"
        ):
            record.msg = "Unknown tool requested."
            record.args = ()
        return True


def build_logging_config(json_lines: bool) -> dict:
    """Return the single ``logging.config.dictConfig`` dictionary for MCP processes."""
    formatter = "json" if json_lines else "plain"
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "context": {"()": "simba_mcp.request_context.ContextFilter"},
            "unknown_tool": {"()": "simba_mcp.logging_config.UnknownToolLogFilter"},
        },
        "formatters": {
            "json": {"()": "simba_mcp.logging_config.JsonFormatter"},
            "plain": {"format": PLAIN_FORMAT},
        },
        "handlers": {
            "stderr": {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stderr",
                "formatter": formatter,
                "filters": ["context"],
            }
        },
        "root": {"level": "INFO", "handlers": ["stderr"]},
        "loggers": {
            # Never log raw outbound backend URLs, paths, or query strings at INFO.
            "httpx": {"level": "WARNING"},
            "httpcore": {"level": "WARNING"},
            "mcp.server.mcpserver.server": {"filters": ["unknown_tool"]},
        },
    }


def configure_logging(
    json_lines: bool | None = None, *, serving_http: bool = True, force: bool = False
) -> dict | None:
    """Apply the MCP logging configuration once per process.

    Preserves any active test log-capture handlers (such as pytest's caplog)
    attached to the root logger before ``dictConfig`` runs.
    """
    global _configured
    if _configured and not force:
        return None
    if json_lines is None:
        json_lines = json_lines_enabled(serving_http=serving_http)
    root = logging.getLogger()
    preserved = [h for h in root.handlers if type(h).__name__ == "LogCaptureHandler"]
    config = build_logging_config(json_lines)
    logging.config.dictConfig(config)
    for handler in preserved:
        if handler not in root.handlers:
            root.addHandler(handler)
    _configured = True
    return config
