"""Configuration, connection lifecycle and transport construction."""

import importlib.metadata
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.mcpserver import MCPServer

from . import error_tracking, logging_config
from .api_client import SimbaAPIClient
from .request_budget import policy_from_json

logger = logging.getLogger(__name__)
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_REQUEST_BODY_BYTES = 12 * 1024 * 1024
_serving_http = False


DESCRIPTION_MODES = ("legacy", "compact")


def description_mode(value: str) -> str:
    if value not in DESCRIPTION_MODES:
        raise ValueError("SIMBA_TOOL_DESCRIPTIONS must be legacy or compact")
    return value


def _response_byte_limit(name: str) -> int | None:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return None
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive integer number of bytes") from exc
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer number of bytes")
    return value


def set_http_mode(enabled: bool = True) -> None:
    """Mark the server as running over a network transport (HTTP/SSE)."""
    global _serving_http
    _serving_http = enabled


@dataclass
class AppContext:
    client: SimbaAPIClient
    # None preserves direct-handler contexts used by older integrations.
    serving_http: bool | None = None


@asynccontextmanager
async def app_lifespan(server: MCPServer) -> AsyncIterator[AppContext]:
    # Under SDK v2's streamable HTTP the lifespan enters ONCE per process and
    # this AppContext is shared by every session (v1 entered it per-session).
    # Safe here: the client holds a stateless httpx connection pool, and in
    # HTTP mode each request's credential rides a task-local ContextVar
    # (#51), never the shared client — no per-session state may ever be
    # added to AppContext without revisiting this.
    base_url = os.environ.get("SIMBA_API_URL", "http://localhost:5005")
    api_key = os.environ.get("SIMBA_API_KEY", "")
    serving_http = getattr(server, "_simba_http_mode", _serving_http)
    if serving_http:
        # BYOK (#51): callers bring their own key; the env key is unused.
        logger.info(
            "HTTP mode: per-caller Authorization bearer tokens authenticate "
            "every request (bring-your-own-key); SIMBA_API_KEY is not used."
        )
        # Fail closed at the boundary, not just at _client(): the shared
        # client gets NO default credential in HTTP mode, so any code path
        # that ever bypasses _client(ctx) hits the empty-key 401 instead of
        # silently authenticating as a shared env identity (#51 review).
        api_key = ""
    elif not api_key:
        logger.warning(
            "SIMBA_API_KEY is not set; all API calls will return an authentication error. "
            "This MCP server requires a Simba account. "
            "Request an account at https://demo.simba-mmm.com/users/signup "
            "(new accounts require team approval), then create a key under "
            "Profile > API Keys. Prefer a walkthrough? Book a demo: https://calendly.com/niall-oulton"
        )
    client = SimbaAPIClient(
        base_url,
        api_key,
        request_policy=policy_from_json(os.environ.get("SIMBA_API_REQUEST_POLICY_JSON")),
        max_encoded_bytes=_response_byte_limit("SIMBA_API_MAX_ENCODED_BYTES"),
        max_decoded_bytes=_response_byte_limit("SIMBA_API_MAX_DECODED_BYTES"),
    )
    try:
        yield AppContext(client=client, serving_http=serving_http)
    finally:
        try:
            await client.close()
        finally:
            token_verifier = getattr(server, "_token_verifier", None)
            aclose = getattr(token_verifier, "aclose", None)
            if callable(aclose):
                await aclose()


def _own_version() -> str:
    """simba-mcp's own package version for the initialize handshake (#41).

    v2 servers with no version report "" — not the SDK fallback — so losing
    this kwarg would silently regress #41 in a new way.
    """
    try:
        return importlib.metadata.version("simba-mcp")
    except importlib.metadata.PackageNotFoundError:  # running from source without install
        return "0.0.0"


def create_app(mcp: MCPServer):
    """Create the ASGI app for uvicorn/Streamable HTTP deployment."""
    mcp._simba_http_mode = True
    logging_config.configure_logging(serving_http=True)
    error_tracking.init_error_tracking(release=f"simba-mcp@{_own_version()}")
    # host="0.0.0.0" opts out of the SDK's auto-enabled DNS-rebinding
    # protection (it activates when host is localhost-ish): this app runs
    # behind a reverse proxy with a public Host header, which the localhost
    # allowlist would reject.
    return mcp.streamable_http_app(
        streamable_http_path="/",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
        # Front proxies must allow at least the same (nginx
        # client_max_body_size), or they reject the upload first.
        max_request_body_size=MAX_REQUEST_BODY_BYTES,
    )
