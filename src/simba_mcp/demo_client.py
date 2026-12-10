"""Offline, read-only SimbaAPIClient drop-in backed strictly by synthetic demo fixtures.

Zero network calls, zero database access, zero environment credentials, and fail-closed
403 refusal for every mutating or non-allowlisted route.
"""

from __future__ import annotations

from typing import Any

from .api_client import SimbaAPIClient
from .demo_fixtures import (
    DEMO_CURRENCY,
    DEMO_MODEL_HASH,
    DEMO_NUM_WEEKS,
    DEMO_OPT_RUN_ID,
    DEMO_PROJECT_ID,
    DEMO_SCENARIO_RUN_ID,
    DEMO_TARGET_OPT_RUN_ID,
    DEMO_UPLOAD_ID,
    build_campaign_incrementality,
    build_campaigns,
    build_channel_map,
    build_model_config,
    build_model_results_full,
    build_optimizer_run,
    compute_demo_bid_targets,
)
from .errors import api_error

DEMO_SIGNUP_NOTE = (
    "This is Simba's public read-only synthetic demo sandbox (model: demo_mmm_v1). "
    "To upload your own data, fit models, or run live optimizations, request a Simba account "
    "at https://demo.simba-mmm.com/users/signup."
)


class DemoSimbaAPIClient(SimbaAPIClient):
    """In-memory read-only API client serving synthetic demo responses with zero I/O."""

    def __init__(self) -> None:
        super().__init__(base_url="http://demo.invalid", api_key="")

    async def _get_client(self):  # pragma: no cover - defensive fail-closed guard
        raise RuntimeError("DemoSimbaAPIClient never opens network connections.")

    async def close(self) -> None:
        return None

    async def _request(
        self,
        method: str,
        path: str,
        *,
        retry_safe: bool = True,
        **kwargs: Any,
    ) -> dict[str, Any]:
        verb = method.upper()
        params = kwargs.get("params") or {}
        body = kwargs.get("json") or {}

        if verb == "POST":
            return self._handle_readonly_post(path, body)
        if verb != "GET":
            return self._refuse_write(verb, path)
        return self._handle_get(path, params)

    def _refuse_write(self, verb: str, path: str) -> dict[str, Any]:
        return api_error(
            403,
            {
                "error": f"{verb} {path} is disabled in the public read-only MCP demo sandbox.",
                "code": "demo_read_only",
                "_next_action": DEMO_SIGNUP_NOTE,
            },
        )

    def _handle_readonly_post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        if path == "/api/v1/campaigns/bid-targets":
            res = compute_demo_bid_targets(body)
            if "_status_code" in res:
                return api_error(res["_status_code"], res)
            return res
        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/scenario/template":
            periods = int(body.get("periods_forward", 12))
            return {
                "model_hash": DEMO_MODEL_HASH,
                "periodicity": "weekly",
                "start_date": "2026-01-05",
                "periods_forward": periods,
                "operating_margin": 0.42,
                "avg_cpu_by_channel": {
                    "paid_search_clicks": 2.40,
                    "paid_social_impressions": 9.50,
                    "video_impressions": 18.00,
                    "display_impressions": 6.20,
                },
                "media_channels": [c["activity_column"] for c in build_channel_map()],
                "control_channels": [],
                "rows": [
                    {
                        "Date": f"2026-W{w:02d}",
                        "paid_search_clicks": 7500.0,
                        "paid_social_impressions": 1684.0,
                        "video_impressions": 667.0,
                        "display_impressions": 968.0,
                    }
                    for w in range(1, min(periods, 52) + 1)
                ],
                "synthetic_demo": True,
            }
        return self._refuse_write("POST", path)

    def _handle_get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        if path == "/api/v1/capabilities":
            return {
                "api_version": "v1",
                "demo_sandbox": True,
                "read_only": True,
                "demo_model_hash": DEMO_MODEL_HASH,
                "supported_objectives": ["revenue", "profit", "target_revenue", "target_roi"],
                "supported_adstock_types": ["geometric", "delayed", "dual_geometric"],
                "supported_saturation_types": [
                    "tanh",
                    "michaelis_menten",
                    "negative_exponential",
                    "generalized_log",
                ],
                "note": DEMO_SIGNUP_NOTE,
            }

        if path == "/api/v1/projects":
            return {
                "projects": [
                    {
                        "id": DEMO_PROJECT_ID,
                        "name": "Acme Retail Demo (Synthetic)",
                        "model_count": 1,
                        "synthetic_demo": True,
                    }
                ],
                "synthetic_demo": True,
            }

        if path == "/api/v1/ingest/schema":
            return {
                "format": "csv",
                "max_file_size_mb": 10,
                "required_roles": ["date", "kpi", "hierarchy", "media_activity", "media_spend"],
                "synthetic_demo": True,
            }

        if path == "/api/v1/ingest":
            return {
                "uploads": [
                    {
                        "id": DEMO_UPLOAD_ID,
                        "name": "acme_retail_weekly_synthetic.csv",
                        "rows": DEMO_NUM_WEEKS,
                        "date_min": "2024-01-01",
                        "date_max": "2025-12-22",
                        "synthetic_demo": True,
                    }
                ],
                "synthetic_demo": True,
            }

        if path == f"/api/v1/ingest/{DEMO_UPLOAD_ID}":
            return {
                "id": DEMO_UPLOAD_ID,
                "name": "acme_retail_weekly_synthetic.csv",
                "rows": DEMO_NUM_WEEKS,
                "columns": [
                    "date",
                    "revenue",
                    "brand",
                    "paid_search_clicks",
                    "paid_search_spend",
                    "paid_social_impressions",
                    "paid_social_spend",
                    "video_impressions",
                    "video_spend",
                    "display_impressions",
                    "display_spend",
                ],
                "synthetic_demo": True,
            }

        if path == f"/api/v1/datasets/{DEMO_UPLOAD_ID}/report":
            return {
                "dataset_id": DEMO_UPLOAD_ID,
                "granularity": params.get("granularity", "week"),
                "data_through": "2025-12-22",
                "currency": DEMO_CURRENCY,
                "rows": [
                    {
                        "period_start": "2025-10-01",
                        "period_end": "2025-12-22",
                        "group": "paid_search_spend",
                        "metric": "spend",
                        "value": 216000.0,
                        "unit": DEMO_CURRENCY,
                    },
                    {
                        "period_start": "2025-10-01",
                        "period_end": "2025-12-22",
                        "group": "paid_social_spend",
                        "metric": "spend",
                        "value": 192000.0,
                        "unit": DEMO_CURRENCY,
                    },
                ],
                "synthetic_demo": True,
            }

        if path == "/api/v1/models":
            return {
                "models": [
                    {
                        "model_hash": DEMO_MODEL_HASH,
                        "name": "Acme Retail MMM (Synthetic Demo)",
                        "status": "complete",
                        "model_type": "mmm",
                        "project_id": DEMO_PROJECT_ID,
                        "currency": DEMO_CURRENCY,
                        "periodicity": "weekly",
                        "created_at": "2026-01-01T09:00:00Z",
                        "synthetic_demo": True,
                    }
                ],
                "total": 1,
                "synthetic_demo": True,
            }

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}":
            return {
                "model_hash": DEMO_MODEL_HASH,
                "name": "Acme Retail MMM (Synthetic Demo)",
                "status": "complete",
                "model_type": "mmm",
                "project_id": DEMO_PROJECT_ID,
                "currency": DEMO_CURRENCY,
                "periodicity": "weekly",
                "model_config": build_model_config(),
                "channels": build_channel_map(),
                "synthetic_demo": True,
            }

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/status":
            return {
                "model_hash": DEMO_MODEL_HASH,
                "status": "complete",
                "progress": 100,
                "synthetic_demo": True,
            }

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/results":
            full = build_model_results_full()
            sections_raw = (params.get("sections") or "").strip()
            if not sections_raw:
                return full
            requested = [s.strip() for s in sections_raw.split(",") if s.strip()]
            filtered = {k: v for k, v in full["results"].items() if k in requested}
            return {**full, "results": filtered}

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/contribution-groups":
            return {
                "model_hash": DEMO_MODEL_HASH,
                "contribution_groups": [
                    {
                        "name": "Performance Media",
                        "channels": ["paid_search_clicks", "paid_social_impressions"],
                    },
                    {
                        "name": "Brand Awareness",
                        "channels": ["video_impressions", "display_impressions"],
                    },
                ],
                "synthetic_demo": True,
            }

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/optimize":
            return build_optimizer_run(DEMO_OPT_RUN_ID)

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/optimize/runs":
            return {
                "runs": [
                    {
                        "run_id": DEMO_OPT_RUN_ID,
                        "label": "Q1 $250k Revenue Optimization (Synthetic)",
                        "status": "complete",
                        "objective": "revenue",
                        "created_at": "2026-01-02T10:00:00Z",
                    },
                    {
                        "run_id": DEMO_TARGET_OPT_RUN_ID,
                        "label": "Q1 Target Revenue $900k (Synthetic)",
                        "status": "complete",
                        "objective": "target_revenue",
                        "created_at": "2026-01-02T11:30:00Z",
                    },
                ],
                "synthetic_demo": True,
            }

        if path.startswith(f"/api/v1/models/{DEMO_MODEL_HASH}/optimize/runs/"):
            run_id = path.rsplit("/", 1)[-1]
            if run_id in (DEMO_OPT_RUN_ID, DEMO_TARGET_OPT_RUN_ID):
                return build_optimizer_run(run_id)
            return api_error(
                404,
                {
                    "error": (
                        f"Demo run '{run_id}' not found. Available demo optimizer runs: "
                        f"{DEMO_OPT_RUN_ID}, {DEMO_TARGET_OPT_RUN_ID}."
                    ),
                    "code": "run_not_found",
                },
            )

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/scenario/runs":
            return {
                "runs": [
                    {
                        "run_id": DEMO_SCENARIO_RUN_ID,
                        "label": "Q1 +15% Video Reallocation Scenario (Synthetic)",
                        "status": "complete",
                        "created_at": "2026-01-02T12:00:00Z",
                    }
                ],
                "synthetic_demo": True,
            }

        if path in (
            f"/api/v1/models/{DEMO_MODEL_HASH}/scenario",
            f"/api/v1/models/{DEMO_MODEL_HASH}/scenario/runs/{DEMO_SCENARIO_RUN_ID}",
        ):
            return {
                "run_id": DEMO_SCENARIO_RUN_ID,
                "model_hash": DEMO_MODEL_HASH,
                "status": "complete",
                "currency": DEMO_CURRENCY,
                "predicted_total_revenue": 2584200.0,
                "predicted_incremental_media_revenue": 782400.0,
                "total_planned_spend": 250000.0,
                "blended_roi": 3.1296,
                "synthetic_demo": True,
            }

        if path == "/api/v1/campaigns":
            return {
                "campaigns": build_campaigns(),
                "window": {"start": "2025-11-01", "end": "2025-12-22"},
                "currency": DEMO_CURRENCY,
                "as_of": "2025-12-22T00:00:00Z",
                "synthetic_demo": True,
            }

        if path == "/api/v1/campaigns/report":
            return {
                "granularity": params.get("granularity", "week"),
                "data_through": "2025-12-22",
                "currency": DEMO_CURRENCY,
                "rows": [
                    {
                        "period_start": "2025-11-01",
                        "period_end": "2025-12-22",
                        "group": c["channel"],
                        "metric": "spend",
                        "value": c["spend"],
                        "unit": DEMO_CURRENCY,
                    }
                    for c in build_campaigns()
                ],
                "synthetic_demo": True,
            }

        if path == "/api/v1/campaigns/incrementality":
            return build_campaign_incrementality()

        if path == "/api/v1/campaigns/marginal":
            inc = build_campaign_incrementality()
            return {
                "context_key": "demo_context_v1",
                "window": inc["window"],
                "currency": DEMO_CURRENCY,
                "minor_digits": 2,
                "channels": [
                    {
                        "channel": c["channel"],
                        "current_daily_spend": round(c["spend"] / 52.0, 2),
                        "status": "ready",
                    }
                    for c in inc["channels"]
                ],
                "rows": inc["rows"],
                "provenance": inc["provenance"],
                "synthetic_demo": True,
            }

        if path == f"/api/v1/models/{DEMO_MODEL_HASH}/test-priorities":
            return {
                "model_hash": DEMO_MODEL_HASH,
                "currency": DEMO_CURRENCY,
                "recommendations": [
                    {
                        "rank": 1,
                        "channel": "paid_social_impressions",
                        "rationale": (
                            "Widest posterior ROI uncertainty and retargeting shares the "
                            "channel incrementality factor with prospecting."
                        ),
                        "recommended_test_type": "geo_lift",
                    },
                    {
                        "rank": 2,
                        "channel": "video_impressions",
                        "rationale": (
                            "Longest adstock half-life (1.6 weeks); geo holdout sharpens "
                            "carryover and upper-curve saturation."
                        ),
                        "recommended_test_type": "geo_lift",
                    },
                ],
                "synthetic_demo": True,
            }

        if path == "/api/v1/incrementality-tests":
            return {
                "tests": [
                    {
                        "id": 1,
                        "name": "Q3 Paid Search Geo Holdout (Synthetic)",
                        "channel": "paid_search_clicks",
                        "status": "completed",
                        "start_date": "2025-07-07",
                        "end_date": "2025-08-03",
                        "incremental_revenue": 148000.0,
                        "spend": 42000.0,
                        "iroas": 3.52,
                        "synthetic_demo": True,
                    }
                ],
                "synthetic_demo": True,
            }

        if path == "/api/v1/incrementality-tests/1":
            return {
                "id": 1,
                "name": "Q3 Paid Search Geo Holdout (Synthetic)",
                "channel": "paid_search_clicks",
                "status": "completed",
                "start_date": "2025-07-07",
                "end_date": "2025-08-03",
                "incremental_revenue": 148000.0,
                "spend": 42000.0,
                "iroas": 3.52,
                "synthetic_demo": True,
            }

        return api_error(
            404,
            {
                "error": (
                    f"Resource '{path}' is not part of the synthetic demo sandbox. "
                    f"Use model_hash='{DEMO_MODEL_HASH}' to inspect the sample MMM."
                ),
                "code": "demo_resource_not_found",
                "_next_action": f"Start with list_models or get_model_results('{DEMO_MODEL_HASH}').",
            },
        )
