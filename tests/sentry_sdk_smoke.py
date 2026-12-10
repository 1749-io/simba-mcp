"""Exercise the real optional SDK with synthetic HTTP requests and no network transport."""

from __future__ import annotations

import asyncio
import json
from importlib.metadata import version
from unittest.mock import patch

import httpx
import sentry_sdk
from mcp.server.mcpserver.exceptions import ToolError
from sentry_sdk.transport import Transport
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.routing import Route

from simba_mcp.error_tracking import (
    capture_backend_error,
    capture_unexpected_tool_error,
    init_error_tracking,
)
from simba_mcp.request_context import REQUEST_ID


class InMemoryTransport(Transport):
    def __init__(self):
        super().__init__()
        self.items = []

    def capture_envelope(self, envelope):
        self.items.extend(envelope.items)


def private_marker(category: str) -> str:
    return f"private-{category}-marker"


async def crash(request: Request):
    body = await request.body()
    assert body == private_marker("body").encode()
    sentry_sdk.set_user({"id": private_marker("user")})
    email = f"smoke@{request.url.hostname}"
    raise RuntimeError(f"Unexpected failure for {email}")


async def send_request():
    app = Starlette(routes=[Route("/mcp", crash, methods=["POST"])])
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://local.invalid") as client:
        response = await client.post(
            "/mcp",
            params={"search": private_marker("query")},
            headers={
                "X-Custom": private_marker("header"),
                "Cookie": "sid=" + private_marker("cookie"),
            },
            content=private_marker("body").encode(),
        )
    assert response.status_code == 500


def main():
    sdk_version = version("sentry-sdk")
    transport = InMemoryTransport()
    real_init = sentry_sdk.init

    def init_with_local_transport(**options):
        return real_init(transport=transport, **options)

    with patch.object(sentry_sdk, "init", side_effect=init_with_local_transport):
        assert init_error_tracking(dsn="https://smoke@sentry.invalid/1")

    client = sentry_sdk.get_client()
    assert client.is_active()
    try:
        asyncio.run(send_request())

        request_id_token = REQUEST_ID.set("request-smoke")
        try:
            assert capture_unexpected_tool_error(
                RuntimeError("tool crash"), tool_name="list_models"
            )
            assert capture_backend_error(tool_name="list_models", status_code=503)
            assert (
                capture_unexpected_tool_error(ToolError("expected"), tool_name="list_models")
                is None
            )
        finally:
            REQUEST_ID.reset(request_id_token)

        if sdk_version.startswith("3."):
            collection = client.options["data_collection"]
            assert collection["http_bodies"] == []
            assert collection["http_headers"]["request"]["mode"] == "off"
            assert collection["cookies"]["mode"] == "off"
            assert collection["url_query_params"]["mode"] == "off"
            assert collection["mcp"] == {"inputs": False, "outputs": False}
            assert collection["gen_ai"] == {"inputs": False, "outputs": False}
            assert collection["stack_frame_variables"] is False
            sentry_sdk.logger.info(private_marker("log"))
            sentry_sdk.metrics.count(
                "privacy_smoke", 1, attributes={"source": private_marker("metric")}
            )

        client.flush()
        assert [item.headers["type"] for item in transport.items] == ["event"] * 3
        http_event, tool_event, backend_event = [item.payload.json for item in transport.items]
        assert http_event["request"] == {"method": "POST", "url": "http://local.invalid/mcp"}
        assert "user" not in http_event
        exception = http_event["exception"]["values"][0]
        assert exception["type"] == "RuntimeError"
        assert all("vars" not in frame for frame in exception["stacktrace"]["frames"])
        assert tool_event["tags"]["request_id"] == "request-smoke"
        assert backend_event["tags"]["status_code"] == "503"
        encoded = json.dumps([http_event, tool_event, backend_event])
        assert "smoke@local.invalid" not in encoded
        for category in ("body", "cookie", "header", "query", "user", "log", "metric"):
            assert private_marker(category) not in encoded, category
        print(f"Sentry SDK {sdk_version}: startup, capture and privacy checks passed")
    finally:
        client.close()


if __name__ == "__main__":
    main()
