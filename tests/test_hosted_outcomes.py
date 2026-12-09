"""Hosted outcome contract, including the persistence boundary on real SDK dispatch."""

import asyncio
import json
import logging
import os
import re
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from mcp.types import CallToolResult
from starlette.testclient import TestClient

from simba_mcp import outcomes, runtime, server
from simba_mcp.api_client import SimbaAPIClient
from simba_mcp.outcome_store import COOKIE, RETENTION_DAYS, OutcomeStore
from simba_mcp.user_profiles import _cache

KEY = "synthetic-private-bearer"
PRIVATE = "synthetic-customer-fields-and-prompt@example.invalid"
EVENT_KEYS = {
    "schema_version",
    "at",
    "tool",
    "simba_mcp_version",
    "client_family",
    "client_version",
    "profile",
    "session_id",
    "outcome",
    "error_code",
    "constraint",
    "response_bytes",
    "response_limited",
    "narrow_slice",
    "latency_ms",
}


def rpc(client, method, params, key=KEY):
    headers = {"Accept": "application/json, text/event-stream", "X-Request-ID": PRIVATE}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return client.post(
        "/",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params,
        },
    )


def initialize(client, name="Claude", version="1.2.345"):
    return rpc(
        client,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": name, "version": version},
        },
    )


def call(client, name, args=None, key=KEY):
    return rpc(client, "tools/call", {"name": name, "arguments": args or {}}, key).json()["result"]


def records(path):
    return [
        json.loads(line)
        for file in path.glob("outcomes-*.jsonl")
        for line in file.read_text().splitlines()
    ]


@pytest.fixture
def hosted(tmp_path, monkeypatch):
    path = tmp_path / "private"
    monkeypatch.setenv("SIMBA_MCP_OUTCOMES_DIR", str(path))
    monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
    monkeypatch.setattr("simba_mcp.api_client.MAX_RETRIES", 1)
    _cache.clear()
    reply = {"status": 200, "body": {"secret": PRIVATE}, "profile": "full"}

    def handle(request):
        if request.url.path == "/api/v1/mcp/preferences":
            return httpx.Response(200, json={"schema_version": 1, "profile": reply["profile"]})
        if reply["status"] == "timeout":
            raise httpx.ReadTimeout(PRIVATE, request=request)
        return httpx.Response(reply["status"], json=reply["body"])

    async def get_client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url="https://example.test", transport=httpx.MockTransport(handle)
            )
        return self._client

    monkeypatch.setattr(SimbaAPIClient, "_get_client", get_client)
    yield path, reply
    _cache.clear()


def app():
    return TestClient(runtime.create_app(server.create_server()), base_url="https://testserver")


def test_real_calls_across_workers_and_raw_storage_privacy(hosted):
    path, reply = hosted
    with app() as first:
        response = initialize(first)
        assert response.status_code == 200
        cookie = response.cookies[COOKIE]
        assert {"secure", "httponly", "samesite=strict"} <= {
            part.strip().lower() for part in response.headers["set-cookie"].split(";")
        }
        call(first, "list_models")
    # A different app / worker uses its own store object and the shared private volume.
    with app() as second:
        second.cookies.set(COOKIE, cookie, domain="testserver.local")
        reply.update(status=400, body={"code": PRIVATE, "error": PRIVATE, "metrics": 999123})
        call(second, "get_model_results", {"group": PRIVATE, "model_hash": PRIVATE})
        call(second, "get_model_results", {"group": [PRIVATE], "model_hash": PRIVATE})
        reply.update(status=200, body={"secret": PRIVATE})
        call(second, "get_model_results", {"max_response_bytes": 1, "model_hash": PRIVATE})
        call(second, "list_models", key="another-private-token")
        call(second, PRIVATE, key="")
        call(second, "list_models", key="")
    events = records(path)
    assert len(events) == 7
    assert all(set(e) == EVENT_KEYS for e in events)
    assert all(e["latency_ms"] >= 0 and e["response_bytes"] > 0 for e in events)
    session = events[0]["session_id"]
    assert re.fullmatch(r"[a-f0-9]{32}", session)
    assert all(
        (e["session_id"], e["client_family"], e["client_version"]) == (session, "claude", "1.2")
        for e in events[:4]
    )
    assert [e["outcome"] for e in events[:4]] == [
        "ok",
        "validation_400",
        "validation_400",
        "other_4xx",
    ]
    assert events[1]["error_code"] == "other" and events[1]["narrow_slice"]
    assert events[2]["constraint"] == "group"
    assert events[3]["response_limited"] and events[3]["constraint"] == "max_response_bytes"
    assert all(e["session_id"] is None for e in events[4:])
    assert events[5]["tool"] == "other"
    assert events[6]["outcome"] == "auth_401"
    raw = b"".join(p.read_bytes() for p in path.iterdir())
    for secret in (KEY, PRIVATE, "999123", cookie, "another-private-token"):
        assert secret.encode() not in raw


def test_custom_client_profile_gate_and_timeout(hosted):
    path, reply = hosted
    with app() as client:
        initialize(client, PRIVATE, PRIVATE)
        reply.update(profile="read_only")
        result = call(client, "create_project", {"name": PRIVATE})
        assert result["isError"]
        reply.update(status="timeout")
        call(client, "list_models")
    excluded, timed_out = records(path)
    assert (excluded["profile"], excluded["outcome"], excluded["error_code"]) == (
        "read_only",
        "forbidden_403",
        "profile_excluded",
    )
    assert excluded["client_family"] == "custom" and excluded["client_version"] is None
    assert timed_out["outcome"] == "timeout" and timed_out["error_code"] == "transport_timeout"


@pytest.mark.anyio
async def test_cancelled_call_is_recorded_and_propagated(tmp_path):
    ctx = SimpleNamespace(
        lifespan_context=SimpleNamespace(serving_http=True),
        request=SimpleNamespace(cookies={}, headers={}),
        method="tools/call",
        params={"name": "list_models"},
        session=SimpleNamespace(client_params=None),
    )
    middleware = outcomes.OutcomeMiddleware({"list_models"}, "full", "1.0.0", str(tmp_path))

    async def cancel(_ctx):
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await middleware(ctx, cancel)
    (event,) = records(tmp_path)
    assert event["outcome"] == "cancelled" and event["response_bytes"] is None


def test_disabled_and_unavailable_sink_preserve_tool_response(hosted, monkeypatch):
    path, _ = hosted
    monkeypatch.delenv("SIMBA_MCP_OUTCOMES_DIR")
    with app() as client:
        assert COOKIE not in initialize(client).cookies
        assert not call(client, "list_models").get("isError")
    assert not path.exists()
    path.touch()
    monkeypatch.setenv("SIMBA_MCP_OUTCOMES_DIR", str(path))
    with app() as client:
        assert COOKIE not in initialize(client).cookies
        assert not call(client, "list_models").get("isError")


def test_maintenance_and_session_expiry(tmp_path, monkeypatch):
    directory = tmp_path / "private"
    store = OutcomeStore(str(directory))
    store.prune()
    now = datetime.now(UTC)
    cookie = store.start_session(KEY, "claude", "1.2")
    assert store.session(cookie, KEY)
    assert store.session(cookie, "other") is None
    assert store.session("untrusted", KEY) is None
    monkeypatch.setattr("simba_mcp.outcome_store.time.time", lambda: now.timestamp() + 3600)
    assert store.session(cookie, KEY) is None
    keep = (
        directory
        / f"outcomes-{(now.date() - timedelta(days=RETENTION_DAYS - 1)).isoformat()}.jsonl"
    )
    old = directory / f"outcomes-{(now.date() - timedelta(days=RETENTION_DAYS)).isoformat()}.jsonl"
    keep.touch()
    old.touch()
    store.prune()
    assert keep.exists() and not old.exists()
    if os.name == "posix":
        assert directory.stat().st_mode & 0o077 == 0
        assert (directory / "session-receipts.sqlite").stat().st_mode & 0o077 == 0


def test_semantic_validation_uses_only_allowlisted_constraint_labels(hosted):
    path, reply = hosted
    with app() as client:
        result = call(
            client,
            "create_model",
            {
                "uploaded_file_id": 1,
                "date_column": PRIVATE,
                "kpi_column": PRIVATE,
                "hierarchy_column": PRIVATE,
                "channels": [],
                "pooling": PRIVATE,
            },
        )
        assert result["structuredContent"]["_status_code"] == 400
        reply.update(status=404, body={"code": "group_not_found", "error": PRIVATE})
        call(client, "get_model_results", {"model_hash": PRIVATE, "group": PRIVATE})
        for constraint in ("link", PRIVATE):
            reply.update(status=400, body={"error": PRIVATE, "constraint": constraint})
            call(client, "list_models")
    events = records(path)
    assert [e["constraint"] for e in events] == ["pooling", "group", "link", None]
    assert events[1]["outcome"] == "not_found_404"
    assert PRIVATE not in json.dumps(events)


def test_existing_metrics_supply_canonical_byte_count_once(hosted, monkeypatch):
    path, _ = hosted
    monkeypatch.setenv("SIMBA_MCP_METRICS", "stderr")
    monkeypatch.setattr(
        outcomes,
        "_serialised_result_bytes",
        lambda *_: pytest.fail("The result was already measured"),
    )
    with app() as client:
        wire = call(client, "list_models")
    result = CallToolResult.model_validate(wire)
    expected_bytes = len(result.model_dump_json(by_alias=True, exclude_none=True).encode())
    assert records(path)[0]["response_bytes"] == expected_bytes


def test_do_not_track_skips_initialize_and_calls_even_with_valid_cookie(hosted):
    path, _ = hosted
    with app() as client:
        client.headers["DNT"] = "1"
        assert COOKIE not in initialize(client).cookies
        assert not call(client, "list_models").get("isError")
        assert not path.exists()
        del client.headers["DNT"]
        assert COOKIE in initialize(client).cookies
        client.headers["DNT"] = "1"
        assert not call(client, "list_models").get("isError")
    assert records(path) == []


def test_unknown_tool_diagnostic_does_not_log_the_requested_name(hosted, caplog):
    with app() as client, caplog.at_level(logging.INFO, logger="mcp.server.mcpserver.server"):
        result = call(client, PRIVATE, key="")
        assert result["isError"] and PRIVATE in result["content"][0]["text"]
        # The privacy filter must preserve unrelated diagnostics on the same logger.
        logging.getLogger("mcp.server.mcpserver.server").info(
            "Tool %r failed: %r", "list_models", "Existing safe diagnostic"
        )
    assert "Unknown tool requested." in caplog.messages
    assert PRIVATE not in caplog.text
    assert "Existing safe diagnostic" in caplog.text
