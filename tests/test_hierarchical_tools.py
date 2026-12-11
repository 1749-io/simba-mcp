"""Behavioral tests for hierarchical MMM creation and per-group results in simba-mcp."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

from simba_mcp.api_client import SimbaAPIClient
from simba_mcp.tools import models as models_tools
from simba_mcp.tools import results as results_tools


class _DummyClient:
    def __init__(self, results_payload: dict | None = None) -> None:
        self.create_model = AsyncMock(return_value={"model_hash": "hier123", "status": "pending"})
        self.get_model_results = AsyncMock(
            return_value=results_payload if results_payload is not None else {"channel_summary": []}
        )


def _make_ctx(client: _DummyClient):
    class _ReqCtx:
        lifespan_context = type("AppCtx", (), {"client": client})()

    return type("Ctx", (), {"request_context": _ReqCtx()})()


def test_create_model_default_and_whitespace_pooling_omit_hierarchical_keys():
    client = _DummyClient()
    ctx = _make_ctx(client)
    res = asyncio.run(
        models_tools.create_model(
            uploaded_file_id=10,
            date_column="date",
            kpi_column="sales",
            hierarchy_column="brand",
            channels=[{"name": "TV", "activity_column": "tv_act", "spend_column": "tv_spend"}],
            pooling="   ",
            ctx=ctx,
        )
    )
    assert res["model_hash"] == "hier123"
    sent_payload = client.create_model.call_args.args[0]
    assert "hierarchical" not in sent_payload["config"]
    assert "pooling" not in sent_payload["config"]
    assert "trademark_channels" not in sent_payload["config"]
    assert "variable_group_scopes" not in sent_payload["config"]


def test_create_model_sends_hierarchical_pooling_and_trademark_channels():
    client = _DummyClient()
    ctx = _make_ctx(client)
    res = asyncio.run(
        models_tools.create_model(
            uploaded_file_id=10,
            date_column="date",
            kpi_column="sales",
            hierarchy_column="brand",
            channels=[
                {"name": "TV", "activity_column": "tv_act", "spend_column": "tv_spend"},
                {"name": "Corp", "activity_column": "corp_act", "spend_column": "corp_spend"},
            ],
            hierarchical=True,
            pooling="TIED",
            trademark_channels=["corp_act"],
            variable_group_scopes={
                "tv_act": {"mode": "include", "groups": ["EMEA/UK"]},
            },
            ctx=ctx,
        )
    )
    assert res["model_hash"] == "hier123"
    cfg = client.create_model.call_args.args[0]["config"]
    assert cfg["hierarchical"] is True
    assert cfg["pooling"] == "tied"
    assert cfg["trademark_channels"] == ["corp_act"]
    assert cfg["variable_group_scopes"] == {
        "tv_act": {"mode": "include", "groups": ["EMEA/UK"]},
    }


def test_create_model_forwards_pooling_and_trademark_when_hierarchical_false():
    """Never silently drop settings when hierarchical=False; let the backend refuse explicitly."""
    client = _DummyClient()
    ctx = _make_ctx(client)
    asyncio.run(
        models_tools.create_model(
            uploaded_file_id=10,
            date_column="date",
            kpi_column="sales",
            hierarchy_column="brand",
            channels=[{"name": "TV", "activity_column": "tv_act", "spend_column": "tv_spend"}],
            hierarchical=False,
            pooling="tied",
            trademark_channels=["corp_act"],
            variable_group_scopes={"tv_act": {"mode": "include", "groups": ["US"]}},
            ctx=ctx,
        )
    )
    cfg = client.create_model.call_args.args[0]["config"]
    assert "hierarchical" not in cfg
    assert cfg["pooling"] == "tied"
    assert cfg["trademark_channels"] == ["corp_act"]
    assert cfg["variable_group_scopes"] == {"tv_act": {"mode": "include", "groups": ["US"]}}


def test_create_model_rejects_invalid_pooling_with_structured_api_error():
    client = _DummyClient()
    ctx = _make_ctx(client)
    res = asyncio.run(
        models_tools.create_model(
            uploaded_file_id=10,
            date_column="date",
            kpi_column="sales",
            hierarchy_column="brand",
            channels=[{"name": "TV", "activity_column": "tv_act", "spend_column": "tv_spend"}],
            hierarchical=True,
            pooling="invalid_mode",
            ctx=ctx,
        )
    )
    assert res["_status_code"] == 400
    assert "hierarchical" in res["error"] and "tied" in res["error"] and "none" in res["error"]
    client.create_model.assert_not_awaited()


def test_get_model_results_forwards_group_with_filtering_and_csv():
    payload = {
        "channel_summary": [
            {"Channel": "tv_act", "Sales": 100.0, "Spend": 50.0, "Revenue": 200.0, "ROI": 4.0},
            {"Channel": "radio_act", "Sales": 40.0, "Spend": 20.0, "Revenue": 80.0, "ROI": 4.0},
        ],
        "hierarchical": {
            "dim": "brand",
            "groups": ["EMEA/UK", "US"],
            "pooling": "hierarchical",
            "trademark_channels": ["corp_act"],
        },
    }
    client = _DummyClient(results_payload=payload)
    ctx = _make_ctx(client)

    asyncio.run(results_tools.get_model_results("hier123", sections="channel_summary", ctx=ctx))
    assert "group" not in client.get_model_results.call_args.kwargs

    filtered = asyncio.run(
        results_tools.get_model_results(
            "hier123",
            sections="channel_summary,hierarchical",
            channels=["tv_act"],
            group="EMEA/UK",
            ctx=ctx,
        )
    )
    assert client.get_model_results.call_args.kwargs["group"] == "EMEA/UK"
    assert [r["Channel"] for r in filtered["channel_summary"]] == ["tv_act"]
    assert filtered["hierarchical"]["groups"] == ["EMEA/UK", "US"]

    asyncio.run(
        results_tools.get_model_results(
            "hier123",
            sections="channel_summary",
            format="csv",
            group="EMEA/UK",
            ctx=ctx,
        )
    )
    assert client.get_model_results.call_args.kwargs["group"] == "EMEA/UK"
    assert client.get_model_results.call_args.kwargs["fmt"] == "csv"


def test_api_client_get_model_results_sends_group_query_param():
    api = SimbaAPIClient("http://example.test", "sk_test")
    api._request = AsyncMock(return_value={"channel_summary": []})

    asyncio.run(api.get_model_results("hier123", sections="channel_summary", group="Brand A"))
    method, path = api._request.call_args.args
    params = api._request.call_args.kwargs["params"]
    assert method == "GET"
    assert path == "/api/v1/models/hier123/results"
    assert params["group"] == "Brand A"
