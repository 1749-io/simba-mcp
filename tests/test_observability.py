"""End-to-end observability tests for simba-mcp#108.

Covers:
1. Request ID propagation: inbound X-Request-ID survives through hosted HTTP middleware
   and tool calls to backend HTTP requests; absent or malformed headers mint a 32-hex ID.
2. Structured JSON logging with ts, level, logger, msg, request_id, and tool fields,
   plus SIMBA_MCP_LOG_FORMAT=text fallback and stdio plain-text default.
3. Scrubbed Sentry error tracking for both unexpected exceptions and backend 5xx
   refusals, preserving tags.request_id (32-hex), tags.tool, tags.service, and
   contexts.trace while stripping API keys, OAuth bearers, tool arguments, and results.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import sys
import types

import httpx
from starlette.testclient import TestClient

from simba_mcp import error_tracking, logging_config, request_context, runtime, server
from simba_mcp.api_client import SimbaAPIClient
from simba_mcp.configuration import effective_configuration
from tests.hosted_backend import hosted_transport

HEX_32_RE = re.compile(r"^[0-9a-f]{32}$")


def _rpc_call(
    client: TestClient, tool: str, arguments: dict, *, headers: dict[str, str] | None = None
):
    req_headers = {
        "Accept": "application/json, text/event-stream",
        "Authorization": "Bearer synthetic-test-key",
        **(headers or {}),
    }
    return client.post(
        "/",
        headers=req_headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        },
    ).json()["result"]


def test_inbound_x_request_id_is_forwarded_to_backend_calls(monkeypatch):
    seen_headers: list[tuple[str, str | None]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen_headers.append((request.url.path, request.headers.get("x-request-id")))
        return httpx.Response(200, json={"models": [], "total": 0})

    async def get_client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url="https://example.test", transport=hosted_transport(handle)
            )
        return self._client

    monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
    monkeypatch.setattr(SimbaAPIClient, "_get_client", get_client)

    inbound_id = "abc123def4567890" * 2
    with TestClient(runtime.create_app(server.create_server())) as client:
        result = _rpc_call(
            client,
            "list_models",
            {},
            headers={"x-request-id": inbound_id},
        )

    assert not result.get("isError", False)
    assert seen_headers, "expected at least one backend request"
    assert all(rid == inbound_id for _, rid in seen_headers)
    assert request_context.current_request_id() is None
    assert request_context.current_tool() is None


def test_missing_or_malformed_x_request_id_mints_32_hex_id(monkeypatch):
    seen_ids: list[str | None] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen_ids.append(request.headers.get("x-request-id"))
        return httpx.Response(200, json={"models": [], "total": 0})

    async def get_client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url="https://example.test", transport=hosted_transport(handle)
            )
        return self._client

    monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
    monkeypatch.setattr(SimbaAPIClient, "_get_client", get_client)

    with TestClient(runtime.create_app(server.create_server())) as client:
        _rpc_call(client, "list_models", {})
        _rpc_call(client, "list_models", {}, headers={"x-request-id": "bad header value\r\n"})

    assert len(seen_ids) >= 2
    for rid in seen_ids:
        assert isinstance(rid, str)
        assert HEX_32_RE.match(rid), f"expected 32-hex request id, got {rid!r}"


def test_stdio_direct_client_mints_32_hex_x_request_id():
    seen_ids: list[str | None] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen_ids.append(request.headers.get("x-request-id"))
        return httpx.Response(200, json={"projects": []})

    async def run():
        token = request_context.REQUEST_ID.set(None)
        client = SimbaAPIClient("https://example.test", "synthetic-stdio-key")
        client._client = httpx.AsyncClient(
            base_url="https://example.test", transport=httpx.MockTransport(handle)
        )
        try:
            await client.list_projects()
        finally:
            await client.close()
            request_context.REQUEST_ID.reset(token)

    asyncio.run(run())
    assert len(seen_ids) == 1
    assert isinstance(seen_ids[0], str)
    assert HEX_32_RE.match(seen_ids[0])


def test_concurrent_tasks_isolate_request_id_and_tool():
    observed: list[tuple[str, str | None, str | None]] = []

    async def worker(label: str, rid: str, tool: str):
        rid_tok = request_context.REQUEST_ID.set(rid)
        tool_tok = request_context.CURRENT_TOOL.set(tool)
        try:
            await asyncio.sleep(0.01)
            observed.append(
                (label, request_context.current_request_id(), request_context.current_tool())
            )
        finally:
            request_context.CURRENT_TOOL.reset(tool_tok)
            request_context.REQUEST_ID.reset(rid_tok)

    async def run():
        await asyncio.gather(
            worker("a", "1" * 32, "list_models"),
            worker("b", "2" * 32, "run_optimizer"),
        )

    asyncio.run(run())
    assert {label: (rid, tool) for label, rid, tool in observed} == {
        "a": ("1" * 32, "list_models"),
        "b": ("2" * 32, "run_optimizer"),
    }


def test_json_formatter_and_context_filter_emit_backend_schema():
    formatter = logging_config.JsonFormatter()
    filt = request_context.ContextFilter()
    rid_tok = request_context.REQUEST_ID.set("deadbeef" * 4)
    tool_tok = request_context.CURRENT_TOOL.set("get_model_results")
    try:
        record = logging.LogRecord(
            name="simba_mcp.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="handled call %s",
            args=("ok",),
            exc_info=None,
        )
        assert filt.filter(record) is True
        parsed = json.loads(formatter.format(record))
    finally:
        request_context.CURRENT_TOOL.reset(tool_tok)
        request_context.REQUEST_ID.reset(rid_tok)

    assert tuple(parsed.keys()) == logging_config.JSON_FIELDS
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "simba_mcp.test"
    assert parsed["msg"] == "handled call ok"
    assert parsed["request_id"] == "deadbeef" * 4
    assert parsed["tool"] == "get_model_results"
    assert "exc" not in parsed


def test_log_format_defaults_and_env_override(monkeypatch):
    monkeypatch.delenv("SIMBA_MCP_LOG_FORMAT", raising=False)
    assert logging_config.log_format_effective(None, serving_http=True) == ("json", "http-default")
    assert logging_config.log_format_effective(None, serving_http=False) == (
        "text",
        "stdio-default",
    )

    monkeypatch.setenv("SIMBA_MCP_LOG_FORMAT", "text")
    assert logging_config.json_lines_enabled(serving_http=True) is False
    cfg = logging_config.build_logging_config(json_lines=False)
    assert cfg["handlers"]["stderr"]["formatter"] == "plain"
    assert cfg["handlers"]["stderr"]["stream"] == "ext://sys.stderr"

    monkeypatch.setenv("SIMBA_MCP_LOG_FORMAT", "json")
    assert logging_config.json_lines_enabled(serving_http=False) is True
    cfg_json = logging_config.build_logging_config(json_lines=True)
    assert cfg_json["handlers"]["stderr"]["formatter"] == "json"

    # Configuration report reflects runtime resolution and warns on unrecognized values.
    monkeypatch.setenv("SIMBA_MCP_LOG_FORMAT", "xml")
    args = types.SimpleNamespace(
        transport="streamable-http", host="0.0.0.0", port=8100, profile=None, deployment="cli"
    )
    report = effective_configuration(args)
    assert report["log_format"] == {"value": "json", "source": "http-default"}
    assert any("SIMBA_MCP_LOG_FORMAT" in w for w in report["warnings"])


def test_sentry_redaction_strips_secrets_and_payloads_but_keeps_ids_and_trace():
    # Build synthetic secret-shaped strings dynamically so static secret scanners stay clean.
    simba_key = "simba_" + "sk_" + ("k" * 36)
    oauth_bearer = ".".join(["e" + "yJsyntheticHeader", "p" * 44, "sig"])
    rid_hex = "0123456789abcdef" * 2
    trace_ctx = {"trace_id": "fedcba9876543210" * 2, "span_id": "0123456789abcdef"}

    event = {
        "tags": {
            "request_id": rid_hex,
            "tool": "create_model",
            "leaked": f"Bearer {oauth_bearer}",
        },
        "contexts": {
            "trace": trace_ctx,
            "runtime": {"note": f"key={simba_key}"},
        },
        "extra": {
            "authorization": f"Bearer {oauth_bearer}",
            "api_key": simba_key,
            "arguments": {"csv_content": "date,sales\n2025-01-01,99999", "budget": 500000},
            "result": {"revenue": 777777, "channel": "TV"},
            "result_body": {"secret_metric": 42},
        },
        "message": f"failed with Bearer {oauth_bearer} and {simba_key}",
    }

    cleaned = error_tracking.scrub_sentry_event(event)
    assert cleaned is not None
    serialized = json.dumps(cleaned)

    # Secrets, tool arguments, and result bodies must not survive.
    assert simba_key not in serialized
    assert oauth_bearer not in serialized
    assert "99999" not in serialized
    assert "777777" not in serialized
    assert "secret_metric" not in serialized
    assert cleaned["extra"]["arguments"] == "[redacted]"
    assert cleaned["extra"]["result"] == "[redacted]"
    assert cleaned["extra"]["result_body"] == "[redacted]"

    # Correlation tags and Sentry trace context must survive untouched.
    assert cleaned["tags"]["request_id"] == rid_hex
    assert cleaned["tags"]["tool"] == "create_model"
    assert cleaned["tags"]["service"] == "mcp"
    assert cleaned["tags"]["component"] == "simba-mcp"
    assert cleaned["contexts"]["trace"] == trace_ctx


def test_wire_errors_reports_5xx_backend_refusals_but_not_4xx(monkeypatch):
    captured: list[dict] = []
    monkeypatch.setattr(
        error_tracking,
        "capture_backend_error",
        lambda **kwargs: captured.append(
            {**kwargs, "request_id": request_context.current_request_id()}
        ),
    )

    status_to_return = {"code": 502}

    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_to_return["code"],
            json={"error": "Upstream backend failed", "code": "upstream_error"},
        )

    async def get_client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url="https://example.test", transport=hosted_transport(handle)
            )
        return self._client

    monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
    monkeypatch.setattr(SimbaAPIClient, "_get_client", get_client)
    # Keep retry loop fast on 502 (single attempt).
    monkeypatch.setattr("simba_mcp.api_client.MAX_RETRIES", 1)

    rid = "a" * 32
    with TestClient(runtime.create_app(server.create_server())) as client:
        res_502 = _rpc_call(client, "list_models", {}, headers={"x-request-id": rid})
        assert res_502["isError"] is True
        assert res_502["structuredContent"]["_status_code"] == 502

        status_to_return["code"] = 404
        res_404 = _rpc_call(client, "list_models", {}, headers={"x-request-id": rid})
        assert res_404["isError"] is True
        assert res_404["structuredContent"]["_status_code"] == 404

    assert len(captured) == 1
    assert captured[0] == {
        "tool_name": "list_models",
        "status_code": 502,
        "error_code": "upstream_error",
        "request_id": rid,
    }


def test_capture_backend_error_sends_message_with_tags_when_initialized(monkeypatch):
    events: list[tuple[str, str, dict[str, str]]] = []

    class FakeScope:
        def __init__(self):
            self.tags: dict[str, str] = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def set_tag(self, k: str, v: str):
            self.tags[k] = v

    active_scope: list[FakeScope] = []
    fake_sentry = types.ModuleType("sentry_sdk")

    def new_scope():
        s = FakeScope()
        active_scope.append(s)
        return s

    def capture_message(msg: str, *, level: str = "info"):
        events.append((msg, level, dict(active_scope[-1].tags)))
        return "evt-1"

    fake_sentry.new_scope = new_scope  # type: ignore[attr-defined]
    fake_sentry.capture_message = capture_message  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sentry)
    monkeypatch.setattr(error_tracking, "_initialized", True)
    rid_tok = request_context.REQUEST_ID.set("b" * 32)
    try:
        event_id = error_tracking.capture_backend_error(
            tool_name="run_optimizer", status_code=500, error_code="server_error"
        )
    finally:
        request_context.REQUEST_ID.reset(rid_tok)

    assert event_id == "evt-1"
    assert len(events) == 1
    msg, level, tags = events[0]
    assert "run_optimizer" in msg and "500" in msg
    assert level == "error"
    assert tags == {
        "service": "mcp",
        "component": "simba-mcp",
        "tool": "run_optimizer",
        "status_code": "500",
        "error_code": "server_error",
        "request_id": "b" * 32,
    }


def test_without_dsn_create_app_never_initializes_sentry(monkeypatch):
    init_called = False

    fake_sentry = types.ModuleType("sentry_sdk")

    def init(**_kwargs):
        nonlocal init_called
        init_called = True

    fake_sentry.init = init  # type: ignore[attr-defined]
    fake_sentry.is_initialized = lambda: init_called  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sentry)
    monkeypatch.setattr(error_tracking, "_initialized", False)
    monkeypatch.delenv("MCP_SENTRY_DSN", raising=False)
    monkeypatch.delenv("SENTRY_DSN", raising=False)

    runtime.create_app(server.create_server())
    assert fake_sentry.is_initialized() is False
