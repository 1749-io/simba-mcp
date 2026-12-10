"""Optional, scrubbed Sentry error tracking for hosted HTTP Simba MCP servers.

No-op unless `MCP_SENTRY_DSN` or `SENTRY_DSN` is set AND `sentry-sdk` is installed.
Local stdio runs never initialize Sentry unless a caller explicitly invokes
:func:`init_error_tracking`.

Only unhandled server errors and unexpected tool crashes are emitted. Expected client
refusals (`ToolError`, `ValidationError`, 4xx HTTP responses) and cancellations are dropped,
and bearer tokens, Simba API keys, emails, query strings, headers, cookies, request bodies,
and local variables are scrubbed before anything leaves the process.
"""

from __future__ import annotations

import logging
import os
import re
from importlib.metadata import version
from typing import Any

from .request_context import current_request_id, is_valid_request_id

logger = logging.getLogger(__name__)

REDACTED = "[redacted]"

IGNORED_EXCEPTION_TYPES = frozenset({"CancelledError", "ValidationError", "ToolError"})

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}")
_TOKEN = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{8,}|simba_[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{8,}"
    r"|AKIA[A-Z0-9]{16}|[A-Fa-f0-9]{32,}|[A-Za-z0-9+/_-]{40,}={0,2})\b"
)
_QUERY = re.compile(r"\?[^\s\"'<>]*")
_SECRET_KEY_PARTS = (
    "authorization",
    "password",
    "secret",
    "token",
    "totp",
    "credential",
    "key",
    "cookie",
    "auth",
)
# Exact key names that carry caller payloads or HTTP query strings.
_PAYLOAD_KEY_NAMES = frozenset(
    {
        "arguments",
        "tool_arguments",
        "result",
        "result_body",
        "tool_result",
        "payload",
        "request_body",
        "response_body",
        "http.query",
        "url.query",
    }
)

_initialized = False


def scrub_text(text: str) -> str:
    """Remove bearer tokens, API keys, emails, and query strings from free text."""
    text = _BEARER.sub("Bearer " + REDACTED, text)
    text = _EMAIL.sub(REDACTED, text)
    text = _TOKEN.sub(REDACTED, text)
    return _QUERY.sub("?" + REDACTED, text)


def _looks_secret(key: Any) -> bool:
    lowered = str(key).lower()
    return lowered in _PAYLOAD_KEY_NAMES or any(part in lowered for part in _SECRET_KEY_PARTS)


def _scrub_value(value: Any) -> Any:
    if isinstance(value, str):
        return scrub_text(value)
    if isinstance(value, dict):
        return {k: (REDACTED if _looks_secret(k) else _scrub_value(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub_value(v) for v in value]
    return value


def _is_ignored_exception(event: dict[str, Any], hint: dict[str, Any] | None) -> bool:
    exc_info = hint.get("exc_info") if isinstance(hint, dict) else None
    if isinstance(exc_info, tuple) and len(exc_info) >= 2 and exc_info[1] is not None:
        exc = exc_info[1]
        exc_name = type(exc).__name__
        if exc_name in IGNORED_EXCEPTION_TYPES:
            return True
        response = getattr(exc, "response", None)
        status_code = getattr(response, "status_code", None)
        if isinstance(status_code, int) and 400 <= status_code < 500:
            return True

    for item in (event.get("exception") or {}).get("values") or ():
        if not isinstance(item, dict):
            continue
        short_name = str(item.get("type") or "").rsplit(".", 1)[-1]
        if short_name in IGNORED_EXCEPTION_TYPES:
            return True
    return False


def scrub_sentry_event(
    event: dict[str, Any], hint: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    """Sentry `before_send` hook: drop expected client errors and scrub all sensitive fields."""
    if _is_ignored_exception(event, hint):
        return None

    request = event.get("request")
    if isinstance(request, dict):
        url = request.get("url")
        event["request"] = {
            "method": request.get("method"),
            "url": _QUERY.sub("", url) if isinstance(url, str) else None,
        }

    # Never send raw caller identity or container hostnames.
    event.pop("user", None)
    if "server_name" in event:
        event["server_name"] = REDACTED

    tags = dict(event.get("tags") or {})
    raw_rid = tags.get("request_id")
    if raw_rid is None:
        raw_rid = current_request_id()
    tags["service"] = "mcp"
    tags["component"] = "simba-mcp"
    cleaned_tags = _scrub_value(tags)
    # Preserve a valid request_id (such as nginx's 32-hex $request_id) so Sentry
    # events join cleanly to nginx, MCP, backend, and Celery logs.
    if is_valid_request_id(raw_rid):
        cleaned_tags["request_id"] = raw_rid
    event["tags"] = cleaned_tags

    for key in ("message", "logentry", "extra", "breadcrumbs", "exception", "threads"):
        if key in event:
            event[key] = _scrub_value(event[key])

    contexts = event.get("contexts")
    if isinstance(contexts, dict):
        event["contexts"] = {
            k: (v if k == "trace" else _scrub_value(v)) for k, v in contexts.items()
        }

    return event


def configured_dsn() -> str | None:
    """Return `MCP_SENTRY_DSN` (preferred) or `SENTRY_DSN` if set, else None."""
    mcp_dsn = os.environ.get("MCP_SENTRY_DSN", "").strip()
    if mcp_dsn:
        return mcp_dsn
    fallback_dsn = os.environ.get("SENTRY_DSN", "").strip()
    return fallback_dsn or None


def _drop_telemetry(_payload: Any, _hint: Any = None) -> None:
    """Drop SDK signals that bypass the error-event scrubber."""


def _sdk_privacy_options() -> dict[str, Any]:
    if version("sentry-sdk").split(".", 1)[0] == "2":
        return {"send_default_pii": False, "include_local_variables": False}

    # SDK 3 collects several categories by default and sends non-error signals
    # through separate hooks. Keep collection limited to scrubbed error events.
    return {
        "data_collection": {
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "graphql": {"document": False, "variables": False},
            "gen_ai": {"inputs": False, "outputs": False},
            "mcp": {"inputs": False, "outputs": False},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": False,
            "frame_context_lines": 0,
        },
        "default_integrations": False,
        "auto_enabling_integrations": False,
        "attach_stacktrace": False,
        "trace_propagation_targets": [],
        "before_send_log": _drop_telemetry,
        "before_send_metric": _drop_telemetry,
        "before_send_span": _drop_telemetry,
        "before_send_check_in": _drop_telemetry,
    }


def init_error_tracking(*, release: str | None = None, dsn: str | None = None) -> bool:
    """Initialize Sentry SDK once for hosted HTTP mode. Returns True if activated."""
    global _initialized
    if _initialized:
        return True
    target_dsn = (dsn if dsn is not None else configured_dsn()) or ""
    target_dsn = target_dsn.strip()
    if not target_dsn:
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.logging import LoggingIntegration
    except ImportError:
        logger.debug("sentry-sdk is not installed; skipping MCP error tracking.")
        return False

    integrations: list[Any] = [LoggingIntegration(level=logging.INFO, event_level=None)]
    try:
        from sentry_sdk.integrations.starlette import StarletteIntegration

        integrations.append(StarletteIntegration())
    except ImportError:
        pass

    environment = os.environ.get("ENVIRONMENT", "").strip() or "unknown"
    sentry_sdk.init(
        dsn=target_dsn,
        environment=environment,
        release=release or None,
        max_request_body_size="never",
        traces_sample_rate=0,
        auto_session_tracking=False,
        before_send=scrub_sentry_event,
        integrations=integrations,
        **_sdk_privacy_options(),
    )
    _initialized = True
    logger.info("MCP error tracking enabled (environment=%s)", environment)
    return True


def capture_unexpected_tool_error(exc: BaseException, *, tool_name: str) -> str | None:
    """Report an unexpected server-side tool crash if Sentry is initialized."""
    if not _initialized:
        return None
    try:
        import sentry_sdk
    except ImportError:
        return None

    with sentry_sdk.new_scope() as scope:
        scope.set_tag("service", "mcp")
        scope.set_tag("component", "simba-mcp")
        scope.set_tag("tool", tool_name)
        rid = current_request_id()
        if is_valid_request_id(rid):
            scope.set_tag("request_id", rid)
        return sentry_sdk.capture_exception(exc)


def capture_backend_error(
    *, tool_name: str, status_code: int, error_code: str | None = None
) -> str | None:
    """Log and report a backend 5xx refusal to Sentry without attaching caller payloads."""
    if status_code < 500:
        return None
    logger.error(
        "MCP tool %s received backend HTTP %s (error_code=%s)",
        tool_name,
        status_code,
        error_code or "unknown",
    )
    if not _initialized:
        return None
    try:
        import sentry_sdk
    except ImportError:
        return None

    with sentry_sdk.new_scope() as scope:
        scope.set_tag("service", "mcp")
        scope.set_tag("component", "simba-mcp")
        scope.set_tag("tool", tool_name)
        scope.set_tag("status_code", str(status_code))
        if error_code:
            scope.set_tag("error_code", error_code)
        rid = current_request_id()
        if is_valid_request_id(rid):
            scope.set_tag("request_id", rid)
        return sentry_sdk.capture_message(
            f"MCP tool {tool_name} received backend HTTP {status_code}",
            level="error",
        )
