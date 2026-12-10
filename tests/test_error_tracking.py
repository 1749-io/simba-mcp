"""Unit and scrubber contract tests for optional hosted MCP Sentry telemetry."""

from __future__ import annotations

import asyncio
import sys
import types

import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError

from simba_mcp import error_tracking, server


def test_scrub_text_redacts_tokens_emails_and_query_strings():
    # Build synthetic secret-shaped strings dynamically so static secret scanners stay clean.
    simba_key = "simba_" + "sk_" + ("a" * 36)
    openai_key = "sk-" + ("b" * 24)
    gh_key = "ghp_" + ("c" * 24)
    raw = (
        f"Authorization: Bearer {simba_key} user=alice@example.com "
        f"other={openai_key} gh={gh_key} "
        "url=https://demo.simba-mmm.com/api/v1/models?api_key=secret123"
    )
    cleaned = error_tracking.scrub_text(raw)
    assert simba_key not in cleaned
    assert openai_key not in cleaned
    assert gh_key not in cleaned
    assert "alice@example.com" not in cleaned
    assert "secret123" not in cleaned
    assert "Bearer [redacted]" in cleaned
    assert "?[redacted]" in cleaned


def test_scrub_sentry_event_strips_request_headers_user_and_secret_keys():
    simba_key = "simba_" + "sk_" + ("z" * 36)
    event = {
        "server_name": "simba-mcp-server-1",
        "user": {"id": "42", "email": "alice@example.com"},
        "request": {
            "method": "POST",
            "url": "https://demo.simba-mmm.com/mcp?token=abc",
            "headers": {"Authorization": f"Bearer {simba_key}"},
            "cookies": {"session": "secret-cookie"},
            "data": {"rows": [1, 2, 3]},
        },
        "tags": {"request_id": "req-1"},
        "extra": {
            "authorization": f"Bearer {simba_key}",
            "safe_note": f"caller email bob@example.com failed with {simba_key}",
        },
        "exception": {
            "values": [
                {
                    "type": "RuntimeError",
                    "value": f"Unexpected crash for bob@example.com ({simba_key})",
                }
            ]
        },
    }
    cleaned = error_tracking.scrub_sentry_event(event)
    assert cleaned is not None
    assert "user" not in cleaned
    assert cleaned["server_name"] == "[redacted]"
    assert cleaned["request"] == {"method": "POST", "url": "https://demo.simba-mmm.com/mcp"}
    assert cleaned["tags"]["component"] == "simba-mcp"
    assert cleaned["extra"]["authorization"] == "[redacted]"
    assert simba_key not in cleaned["extra"]["safe_note"]
    assert "bob@example.com" not in cleaned["extra"]["safe_note"]
    assert simba_key not in cleaned["exception"]["values"][0]["value"]


def test_scrub_sentry_event_drops_expected_client_refusals_and_4xx():
    # ToolError (expected refusal) -> dropped.
    assert (
        error_tracking.scrub_sentry_event(
            {"exception": {"values": [{"type": "ToolError", "value": "bad input"}]}},
            {"exc_info": (ToolError, ToolError("bad input"), None)},
        )
        is None
    )

    # UnexpectedToolError -> KEPT (represents an unhandled server crash inside a tool).
    kept = error_tracking.scrub_sentry_event(
        {"exception": {"values": [{"type": "UnexpectedToolError", "value": "boom"}]}},
        {"exc_info": (UnexpectedToolError, UnexpectedToolError("boom"), None)},
    )
    assert kept is not None

    # 4xx HTTPStatusError -> dropped; 5xx -> kept.
    req = httpx.Request("GET", "https://demo.simba-mmm.com/api/v1/models")
    err_401 = httpx.HTTPStatusError("401", request=req, response=httpx.Response(401, request=req))
    assert (
        error_tracking.scrub_sentry_event(
            {"exception": {"values": [{"type": "HTTPStatusError", "value": "401"}]}},
            {"exc_info": (httpx.HTTPStatusError, err_401, None)},
        )
        is None
    )
    err_502 = httpx.HTTPStatusError("502", request=req, response=httpx.Response(502, request=req))
    assert (
        error_tracking.scrub_sentry_event(
            {"exception": {"values": [{"type": "HTTPStatusError", "value": "502"}]}},
            {"exc_info": (httpx.HTTPStatusError, err_502, None)},
        )
        is not None
    )


def test_init_error_tracking_is_noop_without_dsn_and_uses_mcp_dsn_priority(monkeypatch):
    monkeypatch.setattr(error_tracking, "_initialized", False)
    monkeypatch.delenv("MCP_SENTRY_DSN", raising=False)
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    assert error_tracking.init_error_tracking(release="simba-mcp@0.18.5") is False

    # Verify MCP_SENTRY_DSN overrides SENTRY_DSN and wires strict privacy defaults.
    init_calls: list[dict] = []
    fake_sentry = types.ModuleType("sentry_sdk")
    fake_sentry.init = lambda **kwargs: init_calls.append(kwargs)  # type: ignore[attr-defined]
    fake_integrations = types.ModuleType("sentry_sdk.integrations")
    fake_logging = types.ModuleType("sentry_sdk.integrations.logging")
    fake_logging.LoggingIntegration = lambda **kwargs: ("logging", kwargs)  # type: ignore[attr-defined]
    fake_starlette = types.ModuleType("sentry_sdk.integrations.starlette")
    fake_starlette.StarletteIntegration = lambda: ("starlette", {})  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sentry)
    monkeypatch.setitem(sys.modules, "sentry_sdk.integrations", fake_integrations)
    monkeypatch.setitem(sys.modules, "sentry_sdk.integrations.logging", fake_logging)
    monkeypatch.setitem(sys.modules, "sentry_sdk.integrations.starlette", fake_starlette)
    monkeypatch.setattr(error_tracking, "version", lambda _package: "2.78.0")
    monkeypatch.setenv("SENTRY_DSN", "https://fallback@o1.ingest.de.sentry.io/1")
    monkeypatch.setenv("MCP_SENTRY_DSN", "https://mcp@o1.ingest.de.sentry.io/2")
    monkeypatch.setenv("ENVIRONMENT", "staging")

    assert error_tracking.init_error_tracking(release="simba-mcp@0.18.5") is True
    assert len(init_calls) == 1
    cfg = init_calls[0]
    assert cfg["dsn"] == "https://mcp@o1.ingest.de.sentry.io/2"
    assert cfg["environment"] == "staging"
    assert cfg["release"] == "simba-mcp@0.18.5"
    assert cfg["send_default_pii"] is False
    assert cfg["include_local_variables"] is False
    assert cfg["max_request_body_size"] == "never"
    assert cfg["traces_sample_rate"] == 0
    assert cfg["before_send"] is error_tracking.scrub_sentry_event


def test_server_captures_unexpected_tool_error_but_not_expected_tool_error(monkeypatch):
    captured: list[tuple[BaseException, str]] = []
    monkeypatch.setattr(
        error_tracking,
        "capture_unexpected_tool_error",
        lambda exc, *, tool_name: captured.append((exc, tool_name)),
    )

    instance = server.create_server()

    async def boom_unexpected(*_args, **_kwargs):
        root = RuntimeError("internal crash")
        raise UnexpectedToolError("tool failed") from root

    async def expected_refusal(*_args, **_kwargs):
        raise ToolError("expected refusal")

    monkeypatch.setattr(server.MCPServer, "call_tool", boom_unexpected)
    with pytest.raises(UnexpectedToolError):
        asyncio.run(instance._call_tool("list_models", {}))
    assert len(captured) == 1
    assert isinstance(captured[0][0], RuntimeError)
    assert captured[0][1] == "list_models"

    # Unknown tool name collapses to "other" tag.
    captured.clear()
    with pytest.raises(UnexpectedToolError):
        asyncio.run(instance._call_tool("unknown_injected_name", {}))
    assert captured[0][1] == "other"

    # Normal ToolError is NOT captured.
    captured.clear()
    monkeypatch.setattr(server.MCPServer, "call_tool", expected_refusal)
    with pytest.raises(ToolError):
        asyncio.run(instance._call_tool("list_models", {}))
    assert captured == []
