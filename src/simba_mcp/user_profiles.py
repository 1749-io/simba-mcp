"""Caller-specific hosted tool views; backend permissions remain authoritative."""

import asyncio
import hashlib
import json
import logging
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass
from types import SimpleNamespace

from mcp.types import CallToolResult, TextContent

from . import outcomes
from .auth import _bearer_token
from .errors import api_error
from .profiles import EVIDENCE, PROFILE_NAMES, PROFILES
from .request_context import CALLER_API_KEY, REQUEST_ID, extract_headers, resolve_request_id

logger = logging.getLogger(__name__)
CACHE_SECONDS = 30.0
LOOKUP_SECONDS = 5.0
MAX_CACHE_ENTRIES = 1024
READ_ONLY_PROFILE = "read_only"
HOSTED_PROFILES: dict[str, frozenset[str]] = {
    **PROFILES,
    READ_ONLY_PROFILE: EVIDENCE,
}
HOSTED_PROFILE_NAMES = (*PROFILE_NAMES, READ_ONLY_PROFILE)
_TRUTHY_ENV = frozenset({"1", "true", "yes", "on"})
_FALSY_ENV = frozenset({"0", "false", "no", "off"})


@dataclass(frozen=True)
class _ProfileDecision:
    profile: str
    enforced: bool = False
    disabled: bool = False
    fail_closed_fallback: bool = False


_cache: OrderedDict[tuple[str, str], tuple[float, _ProfileDecision]] = OrderedDict()
_lock = threading.Lock()
_next_warning = 0.0


def preferences_fail_closed_effective(raw: str | None) -> tuple[bool, str]:
    """Return whether preference lookup failures fail closed and which rule decided it."""
    env = ("" if raw is None else raw).strip().lower()
    if env in _TRUTHY_ENV:
        return True, "explicit"
    if env in _FALSY_ENV:
        return False, "explicit"
    return False, "default"


def preferences_fail_closed_enabled() -> bool:
    """Return True when preference lookup failures must fail closed to read_only."""
    enabled, _ = preferences_fail_closed_effective(
        os.environ.get("SIMBA_MCP_PREFERENCES_FAIL_CLOSED")
    )
    return enabled


def _cached(identity, now) -> _ProfileDecision | None:
    with _lock:
        entry = _cache.get(identity)
        if entry is not None:
            expires, decision = entry
            if expires > now:
                _cache.move_to_end(identity)
                return decision
            del _cache[identity]
    return None


def _remember(identity, decision: str | _ProfileDecision):
    stored = _ProfileDecision(profile=decision) if isinstance(decision, str) else decision
    now = time.monotonic()
    with _lock:
        for key, (expires, _) in list(_cache.items()):
            if expires <= now:
                del _cache[key]
        _cache[identity] = (now + CACHE_SECONDS, stored)
        _cache.move_to_end(identity)
        while len(_cache) > MAX_CACHE_ENTRIES:
            _cache.popitem(last=False)


def _warn_fallback(*, fail_closed: bool = False):
    global _next_warning
    now = time.monotonic()
    with _lock:
        if now < _next_warning:
            return
        _next_warning = now + 60.0
    if fail_closed:
        logger.warning("Account tool profile unavailable; failing closed to read-only tools.")
    else:
        logger.warning("Account tool profile unavailable; using the operator's tool catalogue.")


def _tool_name(tool):
    return tool.get("name") if isinstance(tool, Mapping) else tool.name


def _parse_preference_response(result) -> _ProfileDecision | None:
    if (
        not isinstance(result, dict)
        or result.get("_status_code", 200) != 200
        or type(result.get("schema_version")) is not int
        or result["schema_version"] != 1
    ):
        return None
    mcp_disabled = result.get("mcp_disabled")
    if mcp_disabled is not None and not isinstance(mcp_disabled, bool):
        return None
    if mcp_disabled is True:
        return _ProfileDecision(profile=READ_ONLY_PROFILE, enforced=True, disabled=True)
    enforced = result.get("enforced_profile")
    if enforced is not None:
        if isinstance(enforced, str) and enforced in HOSTED_PROFILE_NAMES:
            return _ProfileDecision(profile=enforced, enforced=True)
        return None
    profile = result.get("profile")
    if isinstance(profile, str) and profile in HOSTED_PROFILE_NAMES:
        return _ProfileDecision(profile=profile)
    return None


def _refusal(payload: dict) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload))],
        structured_content=payload,
        is_error=True,
    )


def _disabled_refusal() -> CallToolResult:
    payload = api_error(
        403,
        {
            "error": (
                "MCP access is disabled for your account by an administrator. "
                "Contact your administrator or info@1749.io for access."
            ),
            "code": "mcp_disabled_by_admin",
            "_next_action": (
                "Contact your administrator or info@1749.io to request MCP access for your account."
            ),
        },
    )
    return _refusal(payload)


def _excluded_refusal(decision: _ProfileDecision) -> CallToolResult:
    if decision.fail_closed_fallback:
        error = (
            "This tool is unavailable because your account's tool profile could not be "
            "verified. Only read-only tools are allowed right now."
        )
        next_action = (
            "Wait a moment and retry your request, or reconnect your assistant once the "
            "Simba backend is reachable. Reconcile any uncertain write before retrying."
        )
    elif decision.enforced:
        error = "This tool is excluded by your account's tool profile."
        next_action = (
            "Your tool profile is enforced by an administrator. Contact your administrator "
            "or info@1749.io if you need access to this tool. Reconcile any uncertain write "
            "before retrying."
        )
    else:
        error = "This tool is excluded by your account's tool profile."
        next_action = (
            "Change the tool profile under Profile > Connected apps, or choose Full. "
            "Wait up to a minute, then reconnect your assistant. "
            "Reconcile any uncertain write before retrying."
        )
    payload = api_error(
        403,
        {
            "error": error,
            "code": "profile_excluded",
            "profile": decision.profile,
            "_next_action": next_action,
        },
    )
    return _refusal(payload)


class UserProfileMiddleware:
    """Narrow each hosted list/call without mutating registered tools or credentials."""

    async def __call__(self, ctx, call_next):
        app = ctx.lifespan_context
        if ctx.method not in {"tools/list", "tools/call"} or not app.serving_http:
            return await call_next(ctx)
        # Share header extraction and bind the inbound X-Request-ID (or a fresh
        # 32-hex ID) for both the preference lookup and the downstream tool call.
        headers = extract_headers(ctx)
        rid_token = REQUEST_ID.set(resolve_request_id(headers))
        try:
            return await self._dispatch(ctx, call_next, app, headers)
        finally:
            REQUEST_ID.reset(rid_token)

    async def _dispatch(self, ctx, call_next, app, headers):
        bearer = _bearer_token(SimpleNamespace(headers=headers))
        if not bearer:
            return await call_next(ctx)

        client = app.client
        identity = (client.base_url, hashlib.sha256(bearer.encode()).hexdigest())
        decision = _cached(identity, time.monotonic())
        if decision is None:
            token = CALLER_API_KEY.set(bearer)
            try:
                async with asyncio.timeout(LOOKUP_SECONDS):
                    result = await client._request(
                        "GET", "/api/v1/mcp/preferences", timeout=LOOKUP_SECONDS, retry_safe=False
                    )
            except Exception:  # noqa: BLE001 - approved fallback for any preference failure
                # Preference failure must not crash hosted tools. Cancellation remains
                # a BaseException and propagates; never log exception payloads.
                result = None
            finally:
                CALLER_API_KEY.reset(token)
            decision = _parse_preference_response(result)
            if decision is not None:
                _remember(identity, decision)
            else:
                # Authentication failures flow to the existing tool/backend refusal.
                if isinstance(result, dict) and result.get("_status_code") == 401:
                    return await call_next(ctx)
                fail_closed = preferences_fail_closed_enabled()
                _warn_fallback(fail_closed=fail_closed)
                if not fail_closed:
                    return await call_next(ctx)
                decision = _ProfileDecision(profile=READ_ONLY_PROFILE, fail_closed_fallback=True)

        outcomes.record_profile("disabled" if decision.disabled else decision.profile)
        if decision.disabled:
            if ctx.method == "tools/call":
                params = ctx.params
                # Leave malformed protocol requests to the SDK's normal validation.
                if isinstance(params, Mapping) and isinstance(params.get("name"), str):
                    return _disabled_refusal()
                return await call_next(ctx)
            allowed: frozenset[str] = frozenset()
        else:
            if decision.profile in {"full", "data_scientist"}:
                return await call_next(ctx)
            allowed = HOSTED_PROFILES[decision.profile]
            if ctx.method == "tools/call":
                params = ctx.params
                # Leave malformed protocol requests to the SDK's normal validation.
                if (
                    isinstance(params, Mapping)
                    and isinstance(params.get("name"), str)
                    and params["name"] not in allowed
                ):
                    return _excluded_refusal(decision)
                return await call_next(ctx)

        result = await call_next(ctx)
        if isinstance(result, dict):
            return {**result, "tools": [t for t in result["tools"] if _tool_name(t) in allowed]}
        return result.model_copy(update={"tools": [t for t in result.tools if t.name in allowed]})
