"""Hosted account profiles through real SDK dispatch and isolated caller state."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from mcp.types import ListToolsResult, Tool
from starlette.testclient import TestClient

from simba_mcp import runtime, user_profiles
from simba_mcp.api_client import CALLER_API_KEY, SimbaAPIClient
from simba_mcp.profiles import EVIDENCE, PROFILES
from simba_mcp.server import create_server
from simba_mcp.user_profiles import UserProfileMiddleware, preferences_fail_closed_enabled


@pytest.fixture(autouse=True)
def empty_cache(monkeypatch):
    monkeypatch.delenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", raising=False)
    user_profiles._cache.clear()
    user_profiles._next_warning = 0.0
    yield
    user_profiles._cache.clear()


@pytest.fixture
def anyio_backend():
    return "asyncio"


def context(client, *, method="tools/list", params=None, bearer="synthetic-reviewer", http=True):
    return SimpleNamespace(
        method=method,
        params=params,
        request=SimpleNamespace(headers={"aUtHoRiZaTiOn": f"bEaReR {bearer}"} if bearer else {}),
        lifespan_context=runtime.AppContext(client=client, serving_http=http),
    )


def api_client():
    return SimpleNamespace(
        base_url="https://example.invalid",
        _request=AsyncMock(return_value={"schema_version": 1, "profile": "reviewer"}),
    )


@pytest.mark.anyio
@pytest.mark.parametrize("as_dict", [False, True])
async def test_filter_keeps_shape_and_does_not_mutate_original(as_dict):
    client = api_client()
    tools = [Tool(name=n, input_schema={"type": "object"}) for n in ("list_models", "create_model")]
    original = ListToolsResult(tools=tools, next_cursor="next")
    if as_dict:
        original = original.model_dump(by_alias=True)
    next_call = AsyncMock(return_value=original)
    result = await UserProfileMiddleware()(context(client), next_call)
    assert CALLER_API_KEY.get() is None
    if as_dict:
        assert [t["name"] for t in result["tools"]] == ["list_models"]
        assert result["nextCursor"] == "next"
        assert len(original["tools"]) == 2
    else:
        assert [t.name for t in result.tools] == ["list_models"]
        assert result.next_cursor == "next"
        assert len(original.tools) == 2


@pytest.mark.anyio
@pytest.mark.parametrize(
    "method,bearer,http",
    [("initialize", "x", True), ("tools/list", "", True), ("tools/list", "x", False)],
)
async def test_non_hosted_or_uncredentialed_messages_make_no_lookup(method, bearer, http):
    client = api_client()
    next_call = AsyncMock(return_value={"untouched": True})
    assert await UserProfileMiddleware()(
        context(client, method=method, bearer=bearer, http=http), next_call
    ) == {"untouched": True}
    client._request.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "response",
    [
        {"_status_code": 503},
        {"_status_code": 404},
        {"_status_code": 401},
        {"profile": "reviewer"},
        {"schema_version": 2, "profile": "reviewer"},
        {"schema_version": 1, "profile": []},
        {"schema_version": True, "profile": "reviewer"},
        {"schema_version": 1, "profile": "unknown"},
    ],
)
async def test_failures_and_invalid_contracts_pass_through_without_caching(monkeypatch, response):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "false")
    client = api_client()
    client._request.return_value = response
    original = {"tools": [{"name": "create_model"}]}
    for _ in range(2):
        assert (
            await UserProfileMiddleware()(context(client), AsyncMock(return_value=original))
            is original
        )
    assert client._request.await_count == 2
    assert not user_profiles._cache
    assert CALLER_API_KEY.get() is None


@pytest.mark.anyio
async def test_unexpected_lookup_error_falls_back_without_logging_credentials(monkeypatch, caplog):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "false")
    client = api_client()
    client._request.side_effect = RuntimeError("synthetic-reviewer private payload")
    original = {"tools": [{"name": "create_model"}]}
    for _ in range(2):
        assert (
            await UserProfileMiddleware()(context(client), AsyncMock(return_value=original))
            is original
        )
    assert client._request.await_count == 2
    assert not user_profiles._cache
    assert CALLER_API_KEY.get() is None
    assert "synthetic-reviewer" not in caplog.text and "private payload" not in caplog.text


@pytest.mark.anyio
async def test_outer_timeout_and_cancellation_restore_prior_credentials(monkeypatch):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "false")
    client = api_client()

    async def slow(*args, **kwargs):
        assert CALLER_API_KEY.get() == "synthetic-reviewer"
        await asyncio.sleep(100)

    client._request.side_effect = slow
    monkeypatch.setattr(user_profiles, "LOOKUP_SECONDS", 0.01)
    old = CALLER_API_KEY.set("outer-synthetic")
    try:
        original = {"tools": [{"name": "create_model"}]}
        assert (
            await UserProfileMiddleware()(context(client), AsyncMock(return_value=original))
            is original
        )
        assert CALLER_API_KEY.get() == "outer-synthetic"
        client._request.side_effect = asyncio.CancelledError
        with pytest.raises(asyncio.CancelledError):
            await UserProfileMiddleware()(context(client), AsyncMock())
        assert CALLER_API_KEY.get() == "outer-synthetic"
    finally:
        CALLER_API_KEY.reset(old)


@pytest.mark.anyio
async def test_cache_expiry_caller_and_backend_isolation(monkeypatch):
    now = 100.0
    monkeypatch.setattr(user_profiles.time, "monotonic", lambda: now)
    client = api_client()
    original = {"tools": [{"name": "list_models"}, {"name": "create_model"}]}
    middleware = UserProfileMiddleware()
    for _ in range(2):
        await middleware(context(client), AsyncMock(return_value=original))
    assert client._request.await_count == 1
    await middleware(context(client, bearer="other-caller"), AsyncMock(return_value=original))
    assert client._request.await_count == 2
    client.base_url = "https://other.invalid"
    await middleware(context(client), AsyncMock(return_value=original))
    assert client._request.await_count == 3
    now += 30
    await middleware(context(client), AsyncMock(return_value=original))
    assert client._request.await_count == 4
    assert all("synthetic-reviewer" not in key for key in user_profiles._cache)


def test_cache_is_bounded_and_warnings_are_redacted_and_limited(monkeypatch, caplog):
    monkeypatch.setattr(user_profiles, "MAX_CACHE_ENTRIES", 2)
    for key in range(3):
        user_profiles._remember(("backend", str(key)), "full")
    assert len(user_profiles._cache) == 2
    assert ("backend", "0") not in user_profiles._cache
    user_profiles._warn_fallback()
    user_profiles._warn_fallback()
    assert len(caplog.records) == 1
    assert "operator's tool catalogue" in caplog.text


def wire(client, method, bearer=None, params=None):
    headers = {"Accept": "application/json, text/event-stream"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    response = client.post(
        "/",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
    )
    assert response.status_code == 200, response.text
    return response.json()["result"]


def test_real_hosted_concurrent_callers_refusal_and_cache(monkeypatch):
    exchanges = []

    async def backend(request):
        bearer = request.headers["authorization"]
        exchanges.append((request.url.path, bearer))
        await asyncio.sleep(0)
        if request.url.path == "/api/v1/mcp/preferences":
            return httpx.Response(
                200,
                json={
                    "schema_version": 1,
                    "profile": "reviewer" if bearer.endswith("reviewer") else "full",
                },
            )
        return httpx.Response(200, json={"caller": bearer})

    original = SimbaAPIClient._get_client

    async def mocked(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url, transport=httpx.MockTransport(backend)
            )
        return await original(self)

    monkeypatch.setattr(SimbaAPIClient, "_get_client", mocked)
    with TestClient(runtime.create_app(create_server())) as client:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(wire, client, "tools/list", bearer)
                for bearer in ("synthetic-reviewer", "synthetic-full")
            ]
            reviewer, full = [future.result() for future in futures]
        assert {t["name"] for t in reviewer["tools"]} == PROFILES["reviewer"]
        assert len(reviewer["tools"]) == 52 and len(full["tools"]) == 96
        excluded = wire(
            client, "tools/call", "synthetic-reviewer", {"name": "create_model", "arguments": {}}
        )
        assert excluded["isError"] is True
        assert excluded["structuredContent"]["code"] == "profile_excluded"
        assert excluded["structuredContent"]["_error_code"] == "profile_excluded"
        assert excluded["structuredContent"]["_status_code"] == 403
        assert "Profile > Connected apps" in excluded["structuredContent"]["_next_action"]
        assert len(exchanges) == 2  # lookup only, no tool dispatch
        for bearer in ("synthetic-reviewer", "synthetic-full"):
            result = wire(client, "tools/call", bearer, {"name": "list_models", "arguments": {}})
            assert result["structuredContent"]["caller"] == f"Bearer {bearer}"
        assert CALLER_API_KEY.get() is None
        assert len([p for p, _ in exchanges if p == "/api/v1/mcp/preferences"]) == 2


@pytest.mark.parametrize(
    "status,profile", [(404, "full"), (503, "full"), (401, "full"), (200, "marketer")]
)
def test_real_hosted_fallback_or_operator_upper_bound(monkeypatch, status, profile):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "false")

    async def backend(request):
        if request.url.path == "/api/v1/mcp/preferences":
            return httpx.Response(status, json={"schema_version": 1, "profile": "full"})
        return httpx.Response(401, json={"error": "Synthetic credential refused"})

    async def mocked(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url, transport=httpx.MockTransport(backend)
            )
        return self._client

    monkeypatch.setattr(SimbaAPIClient, "_get_client", mocked)
    with TestClient(runtime.create_app(create_server(profile=profile))) as client:
        result = wire(client, "tools/list", "synthetic")
        names = {t["name"] for t in result["tools"]}
        assert len(names) == (56 if profile == "marketer" else 96)
        no_bearer = wire(client, "tools/list")
        assert len(no_bearer["tools"]) == len(names)
        refusal = wire(client, "tools/call", "synthetic", {"name": "list_models", "arguments": {}})
        assert refusal["isError"] and refusal["structuredContent"]["_status_code"] == 401


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, True),
        ("", True),
        ("   ", True),
        ("0", False),
        ("false", False),
        ("FALSE", False),
        ("no", False),
        ("off", False),
        ("maybe", True),
        ("1", True),
        ("true", True),
        ("TRUE", True),
        (" True ", True),
        ("yes", True),
        ("YES", True),
        ("on", True),
        ("ON", True),
    ],
)
def test_preferences_fail_closed_env_parsing(monkeypatch, raw, expected):
    if raw is None:
        monkeypatch.delenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", raising=False)
    else:
        monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", raw)
    assert preferences_fail_closed_enabled() is expected


@pytest.mark.anyio
@pytest.mark.parametrize(
    "response",
    [
        {"_status_code": 500},
        {"_status_code": 503},
        {"_status_code": 404},
        {"profile": "full"},
        {"schema_version": 2, "profile": "full"},
        {"schema_version": True, "profile": "full"},
        {"schema_version": 1, "profile": "unknown"},
        {"schema_version": 1, "profile": "full", "enforced_profile": "unknown_lock"},
        {"schema_version": 1, "profile": "full", "mcp_disabled": "yes"},
    ],
)
async def test_fail_closed_restricts_errors_and_invalid_contracts_to_read_only(
    monkeypatch, caplog, response
):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "true")
    client = api_client()
    client._request.return_value = response
    tools = [
        Tool(name=n, input_schema={"type": "object"})
        for n in ("list_models", "get_model_results", "create_model", "run_optimizer")
    ]
    original = ListToolsResult(tools=tools, next_cursor="next")
    middleware = UserProfileMiddleware()

    listed = await middleware(context(client), AsyncMock(return_value=original))
    assert [t.name for t in listed.tools] == ["list_models", "get_model_results"]
    assert listed.next_cursor == "next"
    assert len(original.tools) == 4  # shared catalog is never mutated
    assert not user_profiles._cache
    assert CALLER_API_KEY.get() is None

    next_call = AsyncMock(return_value={"ok": True})
    refused = await middleware(
        context(client, method="tools/call", params={"name": "create_model", "arguments": {}}),
        next_call,
    )
    next_call.assert_not_awaited()
    assert refused.is_error is True
    assert refused.structured_content["_status_code"] == 403
    assert refused.structured_content["code"] == "profile_excluded"
    assert refused.structured_content["_error_code"] == "profile_excluded"
    assert refused.structured_content["profile"] == "read_only"
    assert refused.structured_content["_next_action"]

    allowed_next = AsyncMock(return_value={"models": []})
    allowed = await middleware(
        context(client, method="tools/call", params={"name": "list_models", "arguments": {}}),
        allowed_next,
    )
    assert allowed == {"models": []}
    allowed_next.assert_awaited_once()
    assert not user_profiles._cache
    assert len(caplog.records) == 1
    assert "read-only tools" in caplog.text
    assert "synthetic-reviewer" not in caplog.text


@pytest.mark.anyio
@pytest.mark.parametrize("failure_mode", ["timeout", "exception"])
async def test_fail_closed_on_timeout_and_exception_without_caching_or_leaking(
    monkeypatch, caplog, failure_mode
):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "1")
    client = api_client()
    if failure_mode == "timeout":

        async def slow(*args, **kwargs):
            await asyncio.sleep(100)

        client._request.side_effect = slow
        monkeypatch.setattr(user_profiles, "LOOKUP_SECONDS", 0.01)
    else:
        client._request.side_effect = RuntimeError("synthetic-reviewer secret-payload")

    original = {"tools": [{"name": "list_models"}, {"name": "delete_model"}]}
    middleware = UserProfileMiddleware()

    listed = await middleware(context(client), AsyncMock(return_value=original))
    assert [t["name"] for t in listed["tools"]] == ["list_models"]
    assert len(original["tools"]) == 2
    assert not user_profiles._cache
    assert CALLER_API_KEY.get() is None

    next_call = AsyncMock()
    refused = await middleware(
        context(client, method="tools/call", params={"name": "delete_model", "arguments": {}}),
        next_call,
    )
    next_call.assert_not_awaited()
    assert refused.is_error is True
    assert refused.structured_content["code"] == "profile_excluded"
    assert refused.structured_content["profile"] == "read_only"
    assert "synthetic-reviewer" not in caplog.text
    assert "secret-payload" not in caplog.text
    assert len(caplog.records) == 1

    # Once backend recovers, failure was not cached so real profile takes effect immediately.
    client._request.side_effect = None
    client._request.return_value = {"schema_version": 1, "profile": "full"}
    recovered = await middleware(context(client), AsyncMock(return_value=original))
    assert recovered is original


@pytest.mark.anyio
async def test_fail_closed_still_passes_401_to_auth_refusal(monkeypatch, caplog):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "true")
    client = api_client()
    client._request.return_value = {"_status_code": 401}
    auth_refusal = {"_status_code": 401, "error": "Invalid token"}
    next_call = AsyncMock(return_value=auth_refusal)

    result = await UserProfileMiddleware()(
        context(client, method="tools/call", params={"name": "create_model", "arguments": {}}),
        next_call,
    )
    assert result is auth_refusal
    next_call.assert_awaited_once()
    assert not user_profiles._cache
    assert not caplog.records


@pytest.mark.anyio
async def test_default_fails_closed_and_explicit_false_preserves_fail_open_behavior(monkeypatch):
    client = api_client()
    client._request.return_value = {"_status_code": 500}
    original = {"tools": [{"name": "list_models"}, {"name": "create_model"}]}
    middleware = UserProfileMiddleware()

    # Default (unset) fails closed to read_only on hosted preference failure.
    monkeypatch.delenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", raising=False)
    default_list = await middleware(context(client), AsyncMock(return_value=original))
    assert [t["name"] for t in default_list["tools"]] == ["list_models"]
    default_call = await middleware(
        context(client, method="tools/call", params={"name": "create_model", "arguments": {}}),
        AsyncMock(return_value={"created": True}),
    )
    assert default_call.is_error is True
    assert default_call.structured_content["code"] == "profile_excluded"

    for setting in ("false", "0", "off", "no"):
        monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", setting)
        result = await middleware(context(client), AsyncMock(return_value=original))
        assert result is original
        next_call = AsyncMock(return_value={"created": True})
        called = await middleware(
            context(client, method="tools/call", params={"name": "create_model", "arguments": {}}),
            next_call,
        )
        assert called == {"created": True}
        next_call.assert_awaited_once()


@pytest.mark.anyio
@pytest.mark.parametrize(
    "payload",
    [
        {"schema_version": 1, "mcp_disabled": True},
        {"schema_version": 1, "profile": "full", "mcp_disabled": True},
        {"schema_version": 1, "profile": "full", "enforced_profile": "full", "mcp_disabled": True},
    ],
)
@pytest.mark.parametrize("as_dict", [False, True])
async def test_mcp_disabled_hides_all_tools_refuses_calls_and_caches(payload, as_dict):
    client = api_client()
    client._request.return_value = payload
    tools = [Tool(name=n, input_schema={"type": "object"}) for n in ("list_models", "create_model")]
    original = ListToolsResult(tools=tools, next_cursor="next")
    if as_dict:
        original = original.model_dump(by_alias=True)
    middleware = UserProfileMiddleware()

    listed = await middleware(context(client), AsyncMock(return_value=original))
    if as_dict:
        assert listed["tools"] == []
        assert listed["nextCursor"] == "next"
        assert len(original["tools"]) == 2
    else:
        assert listed.tools == []
        assert listed.next_cursor == "next"
        assert len(original.tools) == 2

    next_call = AsyncMock(return_value={"should_not_run": True})
    refused = await middleware(
        context(client, method="tools/call", params={"name": "list_models", "arguments": {}}),
        next_call,
    )
    next_call.assert_not_awaited()
    assert refused.is_error is True
    assert refused.structured_content["_status_code"] == 403
    assert refused.structured_content["code"] == "mcp_disabled_by_admin"
    assert refused.structured_content["_error_code"] == "mcp_disabled_by_admin"
    assert refused.structured_content["error"] == (
        "MCP access is disabled for your account by an administrator. "
        "Contact your administrator or info@1749.io for access."
    )
    assert "info@1749.io" in refused.structured_content["_next_action"]
    # Second request used cached disabled state.
    assert client._request.await_count == 1


@pytest.mark.anyio
async def test_enforced_profile_overrides_user_profile():
    client = api_client()
    client._request.return_value = {
        "schema_version": 1,
        "profile": "full",
        "enforced_profile": "read_only",
    }
    original = {
        "tools": [
            {"name": "list_models"},
            {"name": "get_model_results"},
            {"name": "create_model"},
            {"name": "run_optimizer"},
            {"name": "evaluate_study_run"},
        ]
    }
    middleware = UserProfileMiddleware()

    listed = await middleware(context(client), AsyncMock(return_value=original))
    assert [t["name"] for t in listed["tools"]] == ["list_models", "get_model_results"]
    assert len(original["tools"]) == 5

    next_call = AsyncMock()
    refused = await middleware(
        context(client, method="tools/call", params={"name": "run_optimizer", "arguments": {}}),
        next_call,
    )
    next_call.assert_not_awaited()
    assert refused.is_error is True
    assert refused.structured_content["_status_code"] == 403
    assert refused.structured_content["code"] == "profile_excluded"
    assert refused.structured_content["profile"] == "read_only"
    assert "administrator" in refused.structured_content["_next_action"].lower()
    assert client._request.await_count == 1  # cached


def test_real_hosted_fail_closed_enforced_and_disabled_wire(monkeypatch):
    monkeypatch.setenv("SIMBA_MCP_PREFERENCES_FAIL_CLOSED", "true")

    async def backend(request):
        bearer = request.headers["authorization"]
        if request.url.path == "/api/v1/mcp/preferences":
            if bearer.endswith("outage"):
                return httpx.Response(500, json={"error": "boom"})
            if bearer.endswith("unauth"):
                return httpx.Response(401, json={"error": "bad token"})
            if bearer.endswith("disabled"):
                return httpx.Response(
                    200, json={"schema_version": 1, "profile": "full", "mcp_disabled": True}
                )
            if bearer.endswith("locked"):
                return httpx.Response(
                    200,
                    json={
                        "schema_version": 1,
                        "profile": "full",
                        "enforced_profile": "read_only",
                    },
                )
            return httpx.Response(200, json={"schema_version": 1, "profile": "full"})
        if bearer.endswith("unauth"):
            return httpx.Response(401, json={"error": "Synthetic credential refused"})
        return httpx.Response(200, json={"caller": bearer})

    async def mocked(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url, transport=httpx.MockTransport(backend)
            )
        return self._client

    monkeypatch.setattr(SimbaAPIClient, "_get_client", mocked)
    with TestClient(runtime.create_app(create_server())) as client:
        outage_list = wire(client, "tools/list", "synthetic-outage")
        assert {t["name"] for t in outage_list["tools"]} == EVIDENCE
        outage_write = wire(
            client, "tools/call", "synthetic-outage", {"name": "create_model", "arguments": {}}
        )
        assert outage_write["isError"] is True
        assert outage_write["structuredContent"]["code"] == "profile_excluded"
        assert outage_write["structuredContent"]["profile"] == "read_only"
        outage_read = wire(
            client, "tools/call", "synthetic-outage", {"name": "list_models", "arguments": {}}
        )
        assert not outage_read.get("isError", False)

        locked_list = wire(client, "tools/list", "synthetic-locked")
        assert {t["name"] for t in locked_list["tools"]} == EVIDENCE
        locked_write = wire(
            client, "tools/call", "synthetic-locked", {"name": "create_model", "arguments": {}}
        )
        assert locked_write["isError"] is True
        assert locked_write["structuredContent"]["code"] == "profile_excluded"
        assert locked_write["structuredContent"]["profile"] == "read_only"

        disabled_list = wire(client, "tools/list", "synthetic-disabled")
        assert disabled_list["tools"] == []
        disabled_read = wire(
            client, "tools/call", "synthetic-disabled", {"name": "list_models", "arguments": {}}
        )
        assert disabled_read["isError"] is True
        assert disabled_read["structuredContent"]["code"] == "mcp_disabled_by_admin"
        assert disabled_read["structuredContent"]["_status_code"] == 403

        # 401 under fail-closed mode still flows through to auth refusal (read and write).
        unauth_read = wire(
            client, "tools/call", "synthetic-unauth", {"name": "list_models", "arguments": {}}
        )
        assert unauth_read["isError"] is True
        assert unauth_read["structuredContent"]["_status_code"] == 401
        unauth_write = wire(
            client,
            "tools/call",
            "synthetic-unauth",
            {"name": "delete_model", "arguments": {"model_hash": "synthetic-hash"}},
        )
        assert unauth_write["isError"] is True
        assert unauth_write["structuredContent"]["_status_code"] == 401

        # Normal full caller on the same shared server is completely unaffected.
        full_list = wire(client, "tools/list", "synthetic-full")
        assert len(full_list["tools"]) == 96
