"""End-to-end tests for the zero-auth read-only public MCP demo sandbox (simba_mcp.demo)."""

import anyio
import pytest
from starlette.testclient import TestClient

from simba_mcp import demo
from simba_mcp.demo.client import DemoSimbaAPIClient
from simba_mcp.demo.fixtures import DEMO_MODEL_HASH, DEMO_OPT_RUN_ID, DEMO_TARGET_OPT_RUN_ID
from simba_mcp.metadata import DESTRUCTIVE, READ_ONLY
from simba_mcp.visuals import RESOURCE_URI, VISUAL_TOOLS


def _rpc(client: TestClient, method: str, params: dict | None = None, req_id: int = 1) -> dict:
    payload: dict = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        payload["params"] = params
    response = client.post(
        "/",
        json=payload,
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_demo_server_exposes_only_read_only_tools_and_zero_write_tools():
    instance = demo.create_demo_server()
    tools = anyio.run(instance.list_tools)
    names = {t.name for t in tools}

    assert names == demo.DEMO_TOOL_NAMES
    assert not (names & DESTRUCTIVE)
    for forbidden in (
        "upload_data",
        "create_model",
        "delete_model",
        "run_optimizer",
        "run_scenario",
        "set_campaign_mapping",
        "create_project",
        "launch_study_run",
    ):
        assert forbidden not in names

    for tool in tools:
        assert tool.name in READ_ONLY | {"get_model_results"}
        assert tool.annotations.destructive_hint is False

    # Native interactive charts must remain available in the demo sandbox.
    visual_tools = {t.name for t in tools if t.meta and "ui" in t.meta}
    assert visual_tools == VISUAL_TOOLS
    resources = anyio.run(instance.list_resources)
    assert any(str(r.uri) == RESOURCE_URI for r in resources)


def test_demo_curve_interpretation_exposes_illustrative_bounds_and_omits_missing_sections():
    with TestClient(demo.create_demo_app()) as client:
        call = _rpc(
            client,
            "tools/call",
            {
                "name": "get_model_results",
                "arguments": {
                    "model_hash": DEMO_MODEL_HASH,
                    "sections": "mroi_summary,saturation,decay_summary",
                },
            },
        )
    payload = call["result"]["structuredContent"]
    assert payload["synthetic_demo"] is True
    assert set(payload["results"]) == {"mroi_summary"}
    rows = payload["results"]["mroi_summary"]["channels"]
    assert rows
    for row in rows:
        assert row["hdi_3%"] <= row["mroi_mean"] <= row["hdi_97%"]


def test_demo_asgi_app_works_without_auth_headers_end_to_end():
    with TestClient(demo.create_demo_app()) as client:
        init = _rpc(
            client,
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "demo-test", "version": "1.0"},
            },
        )
        assert "Simba MMM Demo" in init["result"]["serverInfo"]["name"]

        models = _rpc(client, "tools/call", {"name": "list_models", "arguments": {}}, req_id=2)
        body = models["result"]["structuredContent"]
        assert body["synthetic_demo"] is True
        assert body["models"][0]["model_hash"] == DEMO_MODEL_HASH

        results = _rpc(
            client,
            "tools/call",
            {
                "name": "get_model_results",
                "arguments": {
                    "model_hash": DEMO_MODEL_HASH,
                    "sections": "channel_summary,model_stats",
                },
            },
            req_id=3,
        )
        res_body = results["result"]["structuredContent"]
        assert "channel_summary" in res_body["results"]
        assert "model_stats" in res_body["results"]
        assert "response_curves" not in res_body["results"]

        curves = _rpc(
            client,
            "tools/call",
            {"name": "show_response_curves", "arguments": {"model_hash": DEMO_MODEL_HASH}},
            req_id=4,
        )
        assert not curves["result"].get("isError")
        assert len(curves["result"]["structuredContent"]["results"]["response_curves"]) == 25

        opt = _rpc(
            client,
            "tools/call",
            {
                "name": "show_optimizer_allocation",
                "arguments": {
                    "model_hash": DEMO_MODEL_HASH,
                    "run_id": DEMO_TARGET_OPT_RUN_ID,
                },
            },
            req_id=5,
        )
        opt_rows = opt["result"]["structuredContent"]["results"]
        total_row = next(r for r in opt_rows if r["Channel"] == "Total")
        assert total_row["Objective"] == "target_revenue"
        assert total_row["TargetValue"] == 580000.0
        assert total_row["Revenue"] >= total_row["TargetValue"]
        assert total_row["TargetAchieved"] is True
        assert total_row["SolvedBudget"] == 218500.0
        assert DEMO_OPT_RUN_ID != DEMO_TARGET_OPT_RUN_ID

        bids = _rpc(
            client,
            "tools/call",
            {
                "name": "recommend_campaign_bid_targets",
                "arguments": {
                    "model_hash": DEMO_MODEL_HASH,
                    "observation_window": {"start": "2025-11-01", "end": "2025-12-22"},
                    "currency": "USD",
                    "target_iroas": 2.5,
                    "max_step_fraction": 0.25,
                },
            },
            req_id=6,
        )
        bids_body = bids["result"]["structuredContent"]
        assert not bids["result"].get("isError")
        assert len(bids_body["rows"]) == 4
        assert all(r["recommended_target_platform_roas"] > 0 for r in bids_body["rows"])
        assert all(r["recommended_target_platform_cpa"] > 0 for r in bids_body["rows"])


_DEMO_TOOL_CALL_ARGS: dict[str, dict] = {
    "show_response_curves": {"model_hash": DEMO_MODEL_HASH},
    "show_decomposition": {"model_hash": DEMO_MODEL_HASH},
    "show_optimizer_allocation": {"model_hash": DEMO_MODEL_HASH, "run_id": DEMO_OPT_RUN_ID},
    "get_workflow_guidance": {"topic": "results"},
    "get_backend_capabilities": {},
    "get_data_schema": {},
    "get_data_report": {"dataset_id": 1},
    "list_uploads": {},
    "get_upload": {"file_id": 1},
    "list_projects": {},
    "list_models": {},
    "get_model": {"model_hash": DEMO_MODEL_HASH},
    "get_model_status": {"model_hash": DEMO_MODEL_HASH},
    "get_model_results": {"model_hash": DEMO_MODEL_HASH, "sections": "channel_summary,financials"},
    "get_contribution_groups": {"model_hash": DEMO_MODEL_HASH},
    "list_runs": {"artifact": "optimizer", "model_hash": DEMO_MODEL_HASH},
    "get_optimizer_results": {"model_hash": DEMO_MODEL_HASH, "run_id": DEMO_OPT_RUN_ID},
    "get_scenario_results": {"model_hash": DEMO_MODEL_HASH},
    "get_scenario_template": {"model_hash": DEMO_MODEL_HASH, "periods_forward": 4},
    "list_campaigns": {"model_hash": DEMO_MODEL_HASH},
    "get_campaign_report": {"model_hash": DEMO_MODEL_HASH},
    "get_campaign_incrementality": {"model_hash": DEMO_MODEL_HASH},
    "get_campaign_marginal_returns": {
        "model_hash": DEMO_MODEL_HASH,
        "start": "2025-11-01",
        "end": "2025-12-22",
    },
    "recommend_campaign_bid_targets": {
        "model_hash": DEMO_MODEL_HASH,
        "observation_window": {"start": "2025-11-01", "end": "2025-12-22"},
        "currency": "USD",
        "target_iroas": 2.5,
    },
    "list_incrementality_tests": {"project_id": 1},
    "get_incrementality_test": {"test_id": "demo_test_1"},
    "recommend_incrementality_tests": {"model_hash": DEMO_MODEL_HASH},
}


def test_every_tool_in_demo_allowlist_succeeds_end_to_end():
    assert set(_DEMO_TOOL_CALL_ARGS) == demo.DEMO_TOOL_NAMES
    with TestClient(demo.create_demo_app()) as client:
        for idx, (tool_name, args) in enumerate(sorted(_DEMO_TOOL_CALL_ARGS.items()), start=10):
            res = _rpc(client, "tools/call", {"name": tool_name, "arguments": args}, req_id=idx)
            result = res["result"]
            assert not result.get("isError"), f"{tool_name} failed: {result}"
            sc = result.get("structuredContent") or {}
            assert sc.get("_status_code", 200) < 400, f"{tool_name} returned error: {sc}"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/v1/ingest"),
        ("POST", "/api/v1/models"),
        ("POST", f"/api/v1/models/{DEMO_MODEL_HASH}/optimize"),
        ("DELETE", f"/api/v1/models/{DEMO_MODEL_HASH}"),
        ("PATCH", f"/api/v1/models/{DEMO_MODEL_HASH}"),
        ("PUT", "/api/v1/campaigns/map"),
    ],
)
def test_demo_client_fails_closed_on_all_writes(method: str, path: str):
    client = DemoSimbaAPIClient()
    res = anyio.run(client._request, method, path)
    assert res["_status_code"] == 403
    assert res["code"] == "demo_read_only"


def test_demo_wires_errors_titles_readonly_hints_and_chart_resource():
    with TestClient(demo.create_demo_app()) as client:
        listed = _rpc(client, "tools/list", {}, req_id=100)
        tools = listed["result"]["tools"]
        assert len(tools) == len(demo.DEMO_TOOL_NAMES)
        for tool in tools:
            assert tool.get("title"), f"missing title on {tool['name']}"
            assert tool["annotations"]["readOnlyHint"] is True
            assert tool["annotations"]["destructiveHint"] is False

        # Unknown run_id must surface as isError=True via _wire_errors
        missing = _rpc(
            client,
            "tools/call",
            {
                "name": "get_optimizer_results",
                "arguments": {"model_hash": DEMO_MODEL_HASH, "run_id": "nonexistent_run"},
            },
            req_id=101,
        )
        assert missing["result"].get("isError") is True
        assert missing["result"]["structuredContent"]["_status_code"] == 404

        # Chart UI resource served by chart_apps() extension must return HTML
        res_read = _rpc(
            client,
            "resources/read",
            {"uri": "ui://simba/charts.html"},
            req_id=102,
        )
        html = res_read["result"]["contents"][0]["text"]
        assert "<html" in html.lower() or "<!doctype html" in html.lower()
