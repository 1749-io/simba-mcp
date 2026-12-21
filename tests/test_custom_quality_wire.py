"""Custom calculations remain data across the actual MCP transport."""

import json

import httpx
import pytest
from starlette.testclient import TestClient

from simba_mcp import runtime, server
from simba_mcp.api_client import SimbaAPIClient
from tests.hosted_backend import hosted_transport


@pytest.mark.parametrize(
    "operation",
    [
        "define",
        "submit",
        "legacy",
        "boolean",
        "manual_definition",
        "champion_read",
        "resolution_read",
        "access_read",
        "declare_use",
        "prediction",
        "protocol",
        "pair",
        "pair_training",
        "preview",
        "carry",
        "derive",
        "diff_read",
    ],
)
def test_custom_quality_wire(monkeypatch, operation):
    provenance = (
        {
            "status": "review_required",
            "preprocessing_status": "training_only",
            "reason": "Holdout history still requires review",
        }
        if operation == "pair_training"
        else {"status": "blocked", "reason": "Full-input preprocessing"}
    )
    if operation == "pair_training":
        operation = "pair"
    evidence = {
        "metric": "custom:benchmark",
        "value": 8,
        "method": "Manual ratio",
        "source_reference": "Synthetic export",
        "source_sha256": "b" * 64,
    }
    if operation == "pair":
        tool = "assess_study_validation_pair"
        arguments = {
            "study_id": "s",
            "full_run_id": "full",
            "validation_run_id": "holdout",
            "policy_id": "p",
        }
        expected = {k: v for k, v in arguments.items() if k != "study_id"}
    elif operation == "declare_use":
        tool = "declare_study_holdout_use"
        arguments = {
            "run_id": "r",
            "declaration_id": "request",
            "source_access_id": "access",
            "disposition": "informed_revision",
            "affected_revision_id": "revision",
            "reason": "Changed assumptions",
        }
        expected = {
            "id": "request",
            "source_access_id": "access",
            "disposition": "informed_revision",
            "affected_revision_id": "revision",
            "reason": "Changed assumptions",
        }
    elif operation == "access_read":
        tool = "get_study_prediction_access"
        arguments = {"run_id": "r"}
        expected = None
    elif operation == "resolution_read":
        tool = "get_study_validation_resolutions"
        arguments = {"study_id": "s"}
        expected = None
    elif operation == "champion_read":
        tool = "get_study_champion"
        arguments = {"study_id": "s"}
        expected = None
    elif operation == "diff_read":  # #842: read-only diff between two saved policies
        tool = "diff_quality_policies"
        arguments = {"study_id": "s", "policy_id": "p", "other_policy_id": "q"}
        expected = None
    elif operation in ("define", "manual_definition", "prediction", "protocol", "derive"):
        tool = "create_quality_policy"
        arguments = {
            "study_id": "s",
            "name": "Custom",
            "rationale": "Declared rule",
            "checks": [
                {
                    "metric": "custom:benchmark",
                    "name": "Benchmark",
                    "units": "%",
                    "operator": "between",
                    "minimum": -10,
                    "maximum": 10,
                    "required": True,
                }
            ],
        }
        if operation == "protocol":
            arguments["validation_protocol"] = {
                "kind": "temporal_holdout",
                "training_end": "2026-01-08",
                "prediction_start": "2026-01-15",
                "prediction_end": "2026-01-22",
                "min_draws": 1000,
                "min_tune": 1500,
                "min_chains": 2,
                "max_r_hat": 1.01,
                "max_prediction_wape": 0.15,
                "require_policy_review": True,
                "retained_sampling": {
                    "min_ess_bulk": 400,
                    "min_ess_tail": 300,
                    "max_divergences": 0,
                },
            }
        if operation == "prediction":
            arguments["checks"] = [{"metric": "prediction_wape", "maximum": 0.15, "required": True}]
        if operation == "manual_definition":
            arguments["checks"] = [
                {
                    "metric": "custom:review",
                    "name": "Review",
                    "kind": "manual",
                    "operator": "equals",
                    "expected": True,
                }
            ]
        if operation == "derive":  # #842: lineage travels as a plain top-level key
            arguments["derived_from_policy_id"] = "p0"
        expected = {key: value for key, value in arguments.items() if key != "study_id"}
    else:
        tool = "evaluate_study_run"
        arguments = {"run_id": "r", "policy_id": "p"}
        if operation in ("submit", "boolean"):
            if operation == "boolean":
                evidence["value"] = False
            arguments.update(expected_basis_hash="a" * 64, external_evidence=[evidence])
        if operation == "preview":  # #835: a dry run travels as the same body plus preview
            arguments.update(preview=True)
        if operation == "carry":  # #835: carried metrics name one earlier assessment
            arguments.update(
                expected_basis_hash="a" * 64,
                carry_forward={"from_evaluation_id": "earlier", "metrics": ["custom:benchmark"]},
            )
        expected = {key: value for key, value in arguments.items() if key != "run_id"}

    champion = {
        "current": {"status": "review_required", "decision_grade_ready": False},
        "candidates": [
            {
                "eligible": False,
                "blockers": ["Fresh validation required"],
                "holdout_use": {
                    "status": "fresh_validation_required",
                    "declaration_ids": ["report-1"],
                },
            }
        ],
    }

    def handle(request):
        assert request.method == (
            "GET"
            if operation in ("champion_read", "access_read", "resolution_read", "diff_read")
            else "POST"
        )
        if operation == "access_read":
            assert request.url.path == "/api/v1/study-runs/r/prediction-access"
        elif operation == "resolution_read":
            assert request.url.path == "/api/v1/studies/s/validation-resolutions"
        elif operation == "champion_read":
            assert request.url.path == "/api/v1/studies/s/champion"
        elif operation == "diff_read":
            assert request.url.path == "/api/v1/studies/s/quality-policies/p/diff/q"
        else:
            assert json.loads(request.content) == expected
        return httpx.Response(
            201,
            json={
                **(champion if operation == "champion_read" else {}),
                **(
                    {
                        "resolutions": [
                            {"status": "stale", "action": "accept", "evidence_hash": "a" * 64}
                        ]
                    }
                    if operation == "resolution_read"
                    else {}
                ),
                "id": "saved",
                "status": "not_evaluated",
                **(
                    {
                        "fresh_validation": {
                            "status": "blocked",
                            "resolves_champion_block": False,
                            "checks": [{"name": "later_prediction_window", "status": "blocked"}],
                        },
                        "holdout_provenance": provenance,
                        "prediction_access": {
                            "status": "partial_coverage",
                            "recorded_accesses": 2,
                            "history_complete": False,
                        },
                        "prior_provenance": {
                            "status": "blocked",
                            "reason": "Prior source window crosses training end",
                        },
                        "sampling_evidence": [
                            {"role": "full", "record": {"divergences": 0}},
                            {"role": "validation", "record": None},
                        ],
                    }
                    if operation == "pair"
                    else {}
                ),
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
    profile = "data_scientist" if tool == "create_quality_policy" else "reviewer"
    with TestClient(runtime.create_app(server.create_server(profile=profile))) as client:
        result = client.post(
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
    assert not result.get("isError", False)
    assert result["structuredContent"]["id"] == "saved"
    if operation == "resolution_read":
        assert result["structuredContent"]["resolutions"][0]["status"] == "stale"
    if operation == "champion_read":
        for key, value in champion.items():
            assert result["structuredContent"][key] == value
    if operation == "pair":
        assert result["structuredContent"]["fresh_validation"]["status"] == "blocked"
        assert result["structuredContent"]["fresh_validation"]["resolves_champion_block"] is False
        assert result["structuredContent"]["holdout_provenance"] == provenance
        assert result["structuredContent"]["prediction_access"]["history_complete"] is False
        assert result["structuredContent"]["prior_provenance"]["status"] == "blocked"
        assert result["structuredContent"]["sampling_evidence"][0]["record"]["divergences"] == 0
        assert result["structuredContent"]["sampling_evidence"][1]["record"] is None
