"""Task-local request context shared across hosted HTTP, middleware, client, and logging.

Owns the ContextVars for per-caller credentials, request correlation IDs, and the
active tool name so auth, middleware, HTTP calls, structured logs, and error tracking
share one source of truth without duplicate header parsing.
"""

from __future__ import annotations

import contextvars
import logging
import re
import uuid
from collections.abc import Mapping
from typing import Any

REQUEST_ID_HEADER = "X-Request-ID"
# Matches nginx's 32-hex $request_id and reasonable client-supplied correlation IDs.
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

# Per-caller credential override (bring-your-own-key, issue #51). The server
# layer sets this from the incoming request's Authorization header before
# using the shared client. None = no override (stdio: the env key applies);
# "" = an HTTP caller sent no usable token (every call must fail with
# guidance, never fall back to a shared key). A ContextVar is task-local, so
# concurrent callers can never observe each other's keys by construction.
CALLER_API_KEY: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "simba_caller_api_key", default=None
)

# Per-request correlation ID forwarded to the Simba backend as X-Request-ID
# and stamped onto structured log lines and Sentry events (#108).
REQUEST_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "simba_request_id", default=None
)

# Bounded active tool name (from registered TOOLS or "other") for log and error tags.
CURRENT_TOOL: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "simba_current_tool", default=None
)


def new_request_id() -> str:
    """Return a fresh 32-character lowercase hexadecimal request ID."""
    return uuid.uuid4().hex


def is_valid_request_id(value: str | None) -> bool:
    """Return True when value is a safe, bounded request ID token."""
    return isinstance(value, str) and REQUEST_ID_PATTERN.match(value) is not None


def extract_headers(ctx: Any) -> Mapping[str, str]:
    """Read request headers from either a high-level tool Context or middleware context."""
    if ctx is None:
        return {}
    headers = getattr(ctx, "headers", None)
    if headers is None:
        headers = getattr(getattr(ctx, "request", None), "headers", None)
    if isinstance(headers, Mapping):
        return headers
    return {}


def header_value(headers: Mapping[str, str] | None, name: str) -> str:
    """Case-insensitive header lookup (HTTP/2 lowercases header names)."""
    if not headers:
        return ""
    target = name.lower()
    for key, value in headers.items():
        if isinstance(key, str) and key.lower() == target and isinstance(value, str):
            return value
    return ""


def bearer_token(ctx: Any) -> str:
    """The caller's bearer token from this request's Authorization header.

    Returns "" when the header is absent or malformed, never a fallback
    credential. Header lookup is case-insensitive (HTTP/2 lowercases).
    """
    value = header_value(extract_headers(ctx), "authorization")
    if value:
        scheme, _, token = value.partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            return token.strip()
    return ""


def resolve_request_id(headers: Mapping[str, str] | None) -> str:
    """Keep a valid inbound X-Request-ID header, otherwise mint a fresh 32-hex ID."""
    inbound = header_value(headers, REQUEST_ID_HEADER).strip()
    if is_valid_request_id(inbound):
        return inbound
    return new_request_id()


def current_request_id() -> str | None:
    """Return the active task's request ID, or None if none is bound."""
    return REQUEST_ID.get()


def ensure_request_id() -> str:
    """Return the active task's request ID, minting and binding one if absent."""
    rid = REQUEST_ID.get()
    if is_valid_request_id(rid):
        return rid
    rid = new_request_id()
    REQUEST_ID.set(rid)
    return rid


def current_tool() -> str | None:
    """Return the active task's bounded tool name, or None outside a tool call."""
    return CURRENT_TOOL.get()


class ContextFilter(logging.Filter):
    """Stamp request_id and tool onto every log record for end-to-end correlation."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = current_request_id()
        record.tool = current_tool()
        return True
