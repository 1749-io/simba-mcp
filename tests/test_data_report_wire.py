"""Data reporting over the real MCP wire: get_data_report, upload roles and the results window."""

import json

import httpx
import pytest
from starlette.testclient import TestClient

from simba_mcp import runtime, server
from simba_mcp.api_client import SimbaAPIClient
from tests.hosted_backend import hosted_transport

REPORT = {
    "dataset": {
        "id": 7,
        "name": "panel.csv",
        "source": "upload",
        "version": None,
        "sha256": "a" * 64,
        "data_through": "2024-02-05",
    },
    "granularity": "month",
    "rows": [
        {
            "period_start": "2024-01-01",
            "period_end": "2024-01-31",
            "group": "tv",
            "metric": "spend",
            "value": 40.0,
            "unit": "currency",
        }
    ],
    "meta": {
        "basis": "dataset",
        "aggregation": {"spend": "sum"},
        "roles": {"tv_spend": "spend"},
        "channels": {},
    },
}


def _call(monkeypatch, handle, tool, arguments):
    async def get_client(self):
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url="http://test", transport=hosted_transport(handle)
            )
        return self._client

    monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
    monkeypatch.setattr(SimbaAPIClient, "_get_client", get_client)
    profile = "data_scientist" if tool == "upload_data" else "reviewer"
    with TestClient(runtime.create_app(server.create_server(profile=profile))) as client:
        return client.post(
            "/",
            headers={
                "Accept": "application/json, text/event-stream",
                "Authorization": "Bearer synthetic-test-key",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": tool, "arguments": arguments},
            },
        ).json()["result"]


def test_get_data_report_passes_every_parameter(monkeypatch):
    seen = {}

    def handle(request):
        seen["path"] = request.url.path
        seen["params"] = dict(request.url.params)
        return httpx.Response(200, json=REPORT)

    result = _call(
        monkeypatch,
        handle,
        "get_data_report",
        {
            "dataset_id": 7,
            "start": "2024-01-01",
            "end": "2024-03-31",
            "granularity": "month",
            "group_by": "channel",
            "hierarchy": "North",
            "metrics": ["kpi", "spend"],
            "roles": {"revenue": "kpi", "tv_grps": {"role": "media:grps", "channel": "tv"}},
        },
    )
    assert not result.get("isError", False)
    assert result["structuredContent"] == REPORT
    assert seen["path"].endswith("/api/v1/datasets/7/report")
    params = seen["params"]
    assert {
        k: params[k] for k in ("start", "end", "granularity", "group_by", "hierarchy", "metrics")
    } == {
        "start": "2024-01-01",
        "end": "2024-03-31",
        "granularity": "month",
        "group_by": "channel",
        "hierarchy": "North",
        "metrics": "kpi,spend",
    }
    assert json.loads(params["roles"])["tv_grps"] == {"role": "media:grps", "channel": "tv"}


def test_get_data_report_defaults_send_only_granularity(monkeypatch):
    seen = {}

    def handle(request):
        seen["params"] = dict(request.url.params)
        return httpx.Response(200, json=REPORT)

    _call(monkeypatch, handle, "get_data_report", {"dataset_id": 7})
    assert seen["params"] == {"granularity": "native"}


def test_get_data_report_supports_pipeline_version_kind(monkeypatch):
    seen = {}
    pipeline_report = {
        **REPORT,
        "dataset": {
            **REPORT["dataset"],
            "id": 212,
            "source": "pipeline",
            "pipeline_version_id": 212,
            "version": 3,
        },
    }

    def handle(request):
        seen["path"] = request.url.path
        seen["params"] = dict(request.url.params)
        return httpx.Response(200, json=pipeline_report)

    result = _call(
        monkeypatch,
        handle,
        "get_data_report",
        {
            "dataset_id": 212,
            "dataset_kind": "pipeline_version",
            "start": "2024-08-01",
            "end": "2024-08-31",
            "granularity": "week",
            "roles": {"store_sales": "outcome:store_sales"},
        },
    )
    assert not result.get("isError", False)
    assert result["structuredContent"] == pipeline_report
    assert seen["path"].endswith("/api/v1/datasets/212/report")
    assert seen["params"]["kind"] == "pipeline_version"
    assert seen["params"]["granularity"] == "week"


def test_validate_dataset_supports_pipeline_version_kind(monkeypatch):
    seen = {}
    payload = {"dataset_id": 212, "dataset_name": "warehouse_v3.csv", "valid": True, "report": {}}

    def handle(request):
        seen["path"] = request.url.path
        seen["params"] = dict(request.url.params)
        return httpx.Response(200, json=payload)

    result = _call(
        monkeypatch,
        handle,
        "validate_dataset",
        {"dataset_id": 212, "dataset_kind": "pipeline_version"},
    )
    assert not result.get("isError", False)
    assert result["structuredContent"] == payload
    assert seen["path"].endswith("/api/v1/datasets/212/validate")
    assert seen["params"] == {"kind": "pipeline_version"}


def test_get_data_report_errors_keep_the_backend_code(monkeypatch):
    def handle(request):
        return httpx.Response(413, json={"error": "too many rows", "code": "report_too_large"})

    result = _call(monkeypatch, handle, "get_data_report", {"dataset_id": 7})
    assert result["isError"] is True
    body = result["structuredContent"]
    assert body["_status_code"] == 413 and body["code"] == "report_too_large"


def test_upload_roles_travel_as_json(monkeypatch):
    seen = {}

    def handle(request):
        assert "X-Simba-Storage-Project" not in request.headers
        assert "Idempotency-Key" not in request.headers
        seen["params"] = dict(request.url.params)
        return httpx.Response(201, json={"id": 9})

    _call(
        monkeypatch,
        handle,
        "upload_data",
        {"csv_content": "date,revenue\n2024-01-01,1\n", "roles": {"revenue": "kpi"}},
    )
    assert json.loads(seen["params"]["roles"]) == {"revenue": "kpi"}


def test_upload_retries_preserve_destination_and_authorization(monkeypatch):
    calls = []
    csv = "date,revenue\n2024-01-01,1\n"

    def handle(request):
        assert request.method == "POST" and request.url.path == "/api/v1/ingest"
        assert request.headers["X-Simba-Storage-Project"] == "17"
        assert request.headers["Authorization"] == "Bearer synthetic-test-key"
        assert request.content == csv.encode()
        assert not request.url.params
        calls.append(request.headers["Idempotency-Key"])
        if len(calls) == 3:
            return httpx.Response(403, json={"error": "Access changed", "code": "storage_scope"})
        return httpx.Response(201, json={"id": 9})

    args = {"csv_content": csv, "storage_project_id": 17, "idempotency_key": "one"}
    for key in ("one", "copy"):
        result = _call(monkeypatch, handle, "upload_data", {**args, "idempotency_key": key})
        assert result["structuredContent"]["id"] == 9
    refused = _call(monkeypatch, handle, "upload_data", args)
    assert refused["isError"] and refused["structuredContent"]["_status_code"] == 403
    assert "own" in refused["structuredContent"]["_next_action"]
    assert calls == ["one", "copy", "one"]


@pytest.mark.parametrize(
    "project,key", [(0, "key"), (2147483648, "key"), (7, None), (7, "a\nb"), (7, "x" * 129)]
)
def test_invalid_upload_headers_never_reach_api(monkeypatch, project, key):
    result = _call(
        monkeypatch,
        lambda _: pytest.fail("Unexpected API request"),
        "upload_data",
        {"csv_content": "date,revenue\n", "storage_project_id": project, "idempotency_key": key},
    )
    assert result["isError"] and result["structuredContent"]["_status_code"] == 400


@pytest.mark.parametrize(
    "window,expected",
    [
        ({}, {}),
        (
            {"start": "2024-01-01", "end": "2024-03-31", "granularity": "quarter"},
            {"start": "2024-01-01", "end": "2024-03-31", "granularity": "quarter"},
        ),
    ],
)
def test_model_results_window_parameters(monkeypatch, window, expected):
    seen = {}

    def handle(request):
        seen["params"] = dict(request.url.params)
        return httpx.Response(
            200, json={"model_hash": "m1", "results": {}, "meta": {"window": expected}}
        )

    _call(
        monkeypatch,
        handle,
        "get_model_results",
        {"model_hash": "m1", "sections": "channel_summary", **window},
    )
    sent = {k: v for k, v in seen["params"].items() if k in ("start", "end", "granularity")}
    assert sent == expected


def test_validate_dataset_returns_deterministic_report(monkeypatch):
    seen = {}
    payload = {
        "dataset_id": 7,
        "dataset_name": "panel.csv",
        "valid": False,
        "report": {
            "dataset": {"rows": 52, "columns": 6, "cadence": "weekly"},
            "verdict": {"tone": "fix", "text": "Fix 1 thing before modeling."},
            "counts": {"must_fix": 1, "worth_checking": 0, "looks_good": 0},
            "groups": [
                {
                    "key": "must_fix",
                    "title": "Fix before modeling",
                    "findings": [
                        {
                            "id": "duplicate_dates",
                            "title": "Duplicate dates",
                            "columns": ["date"],
                            "fix": "Aggregate duplicate dates.",
                            "evidence": ["2024-01-01 appears twice"],
                        }
                    ],
                }
            ],
            "overview": None,
            "copy_text": "Data Validator report",
        },
    }

    def handle(request):
        seen["method"] = request.method
        seen["path"] = request.url.path
        return httpx.Response(200, json=payload)

    result = _call(monkeypatch, handle, "validate_dataset", {"dataset_id": 7})
    assert not result.get("isError", False)
    assert result["structuredContent"] == payload
    assert seen["method"] == "GET"
    assert seen["path"].endswith("/api/v1/datasets/7/validate")


def test_validate_dataset_errors_preserve_backend_code(monkeypatch):
    def handle(request):
        return httpx.Response(
            404, json={"error": "Dataset 999 not found", "code": "dataset_not_found"}
        )

    result = _call(monkeypatch, handle, "validate_dataset", {"dataset_id": 999})
    assert result["isError"] is True
    body = result["structuredContent"]
    assert body["_status_code"] == 404 and body["code"] == "dataset_not_found"
