"""Wire tests for recommend_campaign_bid_targets and run_optimizer goal-seeking target modes."""

import json

import anyio
import httpx
from starlette.testclient import TestClient

from simba_mcp import runtime, server
from simba_mcp.api_client import SimbaAPIClient
from tests.hosted_backend import hosted_transport
from tests.test_wire_errors import _call


def test_recommend_campaign_bid_targets_wire_forwards_body_and_preserves_response(monkeypatch):
    captured = {}

    def handle(request):
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "m1",
                "context_key": "ctx1",
                "currency": "USD",
                "rows": [
                    {
                        "campaign_id": "c1",
                        "status": "ready",
                        "recommended_target_platform_roas": 4.0,
                        "recommended_target_platform_cpa": 12.5,
                    }
                ],
            },
        )

    async def get_client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url="https://example.test", transport=hosted_transport(handle)
            )
        return self._client

    monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
    monkeypatch.setattr(SimbaAPIClient, "_get_client", get_client)
    with TestClient(server._create_app()) as client:
        res = _call(
            client,
            "recommend_campaign_bid_targets",
            {
                "model_hash": "m1",
                "observation_window": {"start": "2026-01-01", "end": "2026-01-31"},
                "currency": "USD",
                "target_iroas": 2.4,
                "max_step_fraction": 0.3,
                "expected_context_key": "ctx0",
            },
        )
    assert not res.get("isError")
    assert captured["method"] == "POST"
    assert captured["path"] == "/api/v1/campaigns/bid-targets"
    assert captured["body"] == {
        "model": "m1",
        "observation_window": {"start": "2026-01-01", "end": "2026-01-31"},
        "currency": "USD",
        "level": "campaign",
        "max_step_fraction": 0.3,
        "target_iroas": 2.4,
        "expected_context_key": "ctx0",
    }
    assert res["structuredContent"]["rows"][0]["recommended_target_platform_roas"] == 4.0


def test_recommend_campaign_bid_targets_is_read_only_in_all_profiles():
    for profile in ("full", "marketer", "reviewer"):
        instance = server.create_server(profile=profile)
        tools = {t.name: t for t in anyio.run(instance.list_tools)}
        assert "recommend_campaign_bid_targets" in tools
        hints = tools["recommend_campaign_bid_targets"].annotations
        assert hints.read_only_hint is True
        assert hints.destructive_hint is False


def test_run_optimizer_forwards_target_revenue_and_omits_on_default(monkeypatch):
    seen = []

    def handle(request):
        seen.append(json.loads(request.content))
        return httpx.Response(202, json={"run_id": "opt1", "status": "pending"})

    async def get_client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url="https://example.test", transport=hosted_transport(handle)
            )
        return self._client

    monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
    monkeypatch.setattr(SimbaAPIClient, "_get_client", get_client)
    base_args = {
        "model_hash": "m1",
        "total_budget": 100000,
        "num_periods": 4,
        "gamma": 0.1,
        "bounds": {"tv": {"lower": 10, "upper": 90}},
        "laydown_weights": {"tv": [1, 1, 1, 1]},
        "period_cpm": {"tv": [10, 10, 10, 10]},
    }
    with TestClient(server._create_app()) as client:
        r_default = _call(client, "run_optimizer", base_args)
        r_target = _call(
            client,
            "run_optimizer",
            {
                **base_args,
                "objective": "target_revenue",
                "target_value": 250000,
                "min_budget": 20000,
            },
        )
    assert not r_default.get("isError")
    assert not r_target.get("isError")
    assert "objective" not in seen[0]
    assert "target_value" not in seen[0]
    assert "min_budget" not in seen[0]
    assert seen[1]["objective"] == "target_revenue"
    assert seen[1]["target_value"] == 250000
    assert seen[1]["min_budget"] == 20000
