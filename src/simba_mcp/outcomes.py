"""Collect allowlisted measurements at hosted MCP dispatch, including profile refusals."""

import asyncio
import contextvars
import logging
import os
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from time import monotonic

import anyio
import httpx
from starlette.responses import Response

from .errors import NEXT_ACTIONS
from .measurements import compact
from .outcome_store import COOKIE, SESSION_SECONDS, OutcomeStore
from .request_context import bearer_token, extract_headers, header_value

CLIENT_NAMES = {
    "claude": "claude",
    "claude-ai": "claude",
    "claude code": "claude",
    "claude-code": "claude",
    "claude-desktop": "claude",
    "chatgpt": "chatgpt",
    "openai-chatgpt": "chatgpt",
    "codex": "codex",
    "codex-mcp-client": "codex",
    "codex_cli_rs": "codex",
    "antigravity": "antigravity",
    "daimon": "daimon",
    "simba-daimon": "daimon",
}
ERROR_CODES = frozenset(NEXT_ACTIONS) | {
    "invalid_request",
    "authentication_required",
    "entitlement_required",
    "unsupported_operation",
    "permission_denied",
    "not_found",
    "conflict",
    "revision_conflict",
    "payload_too_large",
    "rate_limited",
    "backend_unavailable",
    "request_overloaded",
    "request_deadline_exceeded",
    "profile_excluded",
    "mcp_disabled_by_admin",
    "transport_timeout",
    "not_hierarchical",
    "group_not_found",
}
CONSTRAINTS = {
    "pooling",
    "group",
    "hierarchical",
    "trademark_channels",
    "variable_group_scopes",
    "link",
    "priors",
    "max_response_bytes",
}
_STATUS = {
    400: "validation_400",
    422: "validation_400",
    401: "auth_401",
    403: "forbidden_403",
    404: "not_found_404",
    429: "rate_limited_429",
    504: "timeout",
}
_active = contextvars.ContextVar("simba_hosted_outcome", default=None)
_log = logging.getLogger(__name__)


def client_labels(name, version):
    if not isinstance(name, str) or not name:
        return "unknown", None
    family = CLIENT_NAMES.get(name.casefold(), "custom") if len(name) <= 64 else "custom"
    # Versions are deliberately coarse. Unknown products and build suffixes can
    # include a machine, an account, or an organization name.
    match = (
        re.fullmatch(r"(\d{1,2})\.(\d{1,2})(?:\.\d{1,6})?", version, flags=re.ASCII)
        if isinstance(version, str) and family != "custom"
        else None
    )
    return family, f"{int(match[1])}.{int(match[2])}" if match else None


def record_profile(profile):
    event = _active.get()
    # A full account preference leaves an operator's narrower catalogue in force.
    if event is not None and (
        event["profile"] in {"full", "data_scientist"} or profile not in {"full", "data_scientist"}
    ):
        event["profile"] = profile


def record_exception(*, timeout=False):
    event = _active.get()
    if event is not None:
        event["outcome"] = "timeout" if timeout else "server_5xx"


def record_response_bytes(size):
    event = _active.get()
    if event is not None:
        event["response_bytes"] = size


def _serialised_result_bytes(result):
    encoded = (
        compact(result)
        if isinstance(result, Mapping)
        else result.model_dump_json(by_alias=True, exclude_none=True)
    )
    return len(encoded.encode())


def _measure_result(event, result):
    if isinstance(result, Mapping):
        failed = result.get("isError", False)
        data = result.get("structuredContent")
    else:
        failed = getattr(result, "is_error", False)
        data = getattr(result, "structured_content", None)
    if not failed:
        event["outcome"] = "ok"
    elif isinstance(data, Mapping):
        status = data.get("_status_code")
        code = data.get("_error_code")
        event["error_code"] = code if isinstance(code, str) and code in ERROR_CODES else "other"
        if event["outcome"] == "timeout" and status == 503:
            event["error_code"] = "transport_timeout"
        elif type(status) is int:
            event["outcome"] = _STATUS.get(status, "server_5xx" if status >= 500 else "other_4xx")
        constraint = data.get("constraint")
        if isinstance(constraint, str) and constraint in CONSTRAINTS:
            event["constraint"] = constraint
        elif isinstance(code, str) and code in {"not_hierarchical", "group_not_found"}:
            event["constraint"] = "group"
        fields = data.get("fields")
        if code == "invalid_arguments" and isinstance(fields, list):
            for field in fields:
                path = field.get("field") if isinstance(field, dict) else None
                root = path.partition(".")[0] if isinstance(path, str) else ""
                if root in CONSTRAINTS or root == "control_priors":
                    event["constraint"] = "priors" if root == "control_priors" else root
                    break
        if status == 413 and event["tool"] == "get_model_results":
            event["response_limited"] = True
            if "result_bytes" in data:
                event["constraint"] = "max_response_bytes"
    if event["response_bytes"] is None:
        event["response_bytes"] = _serialised_result_bytes(result)


class OutcomeCookieMiddleware:
    """Return the optional measurement cookie only on a successful initialize response."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def with_cookie(message):
            cookie = (
                scope.pop("simba.outcome_cookie", None)
                if message["type"] == "http.response.start"
                else None
            )
            if cookie and message["status"] == 200:
                response = Response()
                response.set_cookie(
                    COOKIE,
                    cookie,
                    max_age=SESSION_SECONDS,
                    path="/",
                    secure=True,
                    httponly=True,
                    samesite="strict",
                )
                message = {
                    **message,
                    "headers": [
                        *message.get("headers", []),
                        (b"set-cookie", response.headers["set-cookie"].encode("ascii")),
                    ],
                }
            await send(message)

        await self.app(scope, receive, with_cookie)


class OutcomeMiddleware:
    def __init__(self, tools, profile, version, directory):
        self.tools = tools
        self.profile = profile
        self.version = version
        self.store = OutcomeStore(directory)
        self.next_warning = 0.0

    def warn(self):
        if monotonic() >= self.next_warning:
            self.next_warning = monotonic() + 60
            _log.warning("Hosted outcome measurement unavailable for a request.")

    async def __call__(self, ctx, call_next):
        if not ctx.lifespan_context.serving_http or ctx.request is None:
            return await call_next(ctx)
        if header_value(extract_headers(ctx), "DNT").strip() == "1":
            return await call_next(ctx)
        bearer = bearer_token(ctx)
        if ctx.method == "initialize" and bearer:
            result = await call_next(ctx)
            try:
                params = ctx.params or {}
                info = params.get("clientInfo", {})
                labels = client_labels(info.get("name"), info.get("version"))
                cookie = await anyio.to_thread.run_sync(self.store.start_session, bearer, *labels)
                ctx.request.scope["simba.outcome_cookie"] = cookie
            except Exception:  # noqa: BLE001 - measurement failures cannot change tool behavior
                self.warn()
            return result
        if ctx.method != "tools/call" or not isinstance(ctx.params, Mapping):
            return await call_next(ctx)

        start = monotonic()
        at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        params = ctx.params
        name = params.get("name")
        tool = name if isinstance(name, str) and name in self.tools else "other"
        args = params.get("arguments")
        info = getattr(ctx.session.client_params, "client_info", None)
        family, version = client_labels(getattr(info, "name", None), getattr(info, "version", None))
        session_id = None
        try:
            nonce = ctx.request.cookies.get(COOKIE)
            if nonce and bearer:
                session = await anyio.to_thread.run_sync(self.store.session, nonce, bearer)
                if session:
                    session_id, family, version = session
        except Exception:  # noqa: BLE001 - measurement failures cannot change tool behavior
            self.warn()

        event = {
            "schema_version": 1,
            "at": at,
            "tool": tool,
            "simba_mcp_version": self.version,
            "client_family": family,
            "client_version": version,
            "profile": self.profile,
            "session_id": session_id,
            "outcome": "tool_error",
            "error_code": None,
            "constraint": None,
            "response_bytes": None,
            "response_limited": False,
            "narrow_slice": tool == "get_model_results"
            and isinstance(args, Mapping)
            and any(
                key in args
                for key in ("sections", "channels", "group", "start", "end", "max_grid_points")
            ),
        }
        token = _active.set(event)
        try:
            result = await call_next(ctx)
            try:
                _measure_result(event, result)
            except Exception:  # noqa: BLE001 - measurement failures cannot change tool behavior
                self.warn()
            return result
        except (asyncio.CancelledError, anyio.get_cancelled_exc_class()):
            event["outcome"] = "cancelled"
            raise
        except (TimeoutError, httpx.TimeoutException):
            event["outcome"] = "timeout"
            raise
        finally:
            _active.reset(token)
            event["latency_ms"] = round((monotonic() - start) * 1000)
            try:
                # Offload disk access; the tool response never depends on a working sink.
                with anyio.CancelScope(shield=True):
                    await anyio.to_thread.run_sync(self.store.append, event)
            except Exception:  # noqa: BLE001 - measurement failures cannot change tool behavior
                self.warn()


def configured_middleware(tools, profile, version):
    directory = os.environ.get("SIMBA_MCP_OUTCOMES_DIR")
    return OutcomeMiddleware(tools, profile, version, directory) if directory else None
