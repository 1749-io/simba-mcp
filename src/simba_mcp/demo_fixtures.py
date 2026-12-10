"""Self-contained synthetic retail MMM fixtures for the read-only public MCP demo sandbox.

All figures in this module are synthetic sample data generated from deterministic closed-form
formulas for the fictional "Acme Retail Demo (Synthetic)" workspace. Nothing here reads a
database, S3 bucket, customer workspace, or external API.
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

DEMO_MODEL_HASH = "demo_mmm_v1"
DEMO_PROJECT_ID = 1
DEMO_UPLOAD_ID = 1
DEMO_OPT_RUN_ID = "demo_opt_q1"
DEMO_TARGET_OPT_RUN_ID = "demo_opt_target_rev"
DEMO_SCENARIO_RUN_ID = "demo_scen_q1"
DEMO_CURRENCY = "USD"
DEMO_START_DATE = date(2024, 1, 1)
DEMO_NUM_WEEKS = 104

_CHANNELS: tuple[dict[str, Any], ...] = (
    {
        "channel": "Paid Search",
        "activity_column": "paid_search_clicks",
        "spend_column": "paid_search_spend",
        "weekly_spend": 18000.0,
        "cpm": 2.40,
        "alpha": 24000.0,
        "max_rev": 76000.0,
        "decay": 0.22,
        "half_life": 0.46,
        "inc_factor": 0.68,
        "factor_hdi": [0.56, 0.80],
    },
    {
        "channel": "Paid Social",
        "activity_column": "paid_social_impressions",
        "spend_column": "paid_social_spend",
        "weekly_spend": 16000.0,
        "cpm": 9.50,
        "alpha": 22000.0,
        "max_rev": 62000.0,
        "decay": 0.42,
        "half_life": 0.80,
        "inc_factor": 0.58,
        "factor_hdi": [0.46, 0.71],
    },
    {
        "channel": "Video",
        "activity_column": "video_impressions",
        "spend_column": "video_spend",
        "weekly_spend": 12000.0,
        "cpm": 18.00,
        "alpha": 26000.0,
        "max_rev": 54000.0,
        "decay": 0.65,
        "half_life": 1.61,
        "inc_factor": 0.84,
        "factor_hdi": [0.69, 0.99],
    },
    {
        "channel": "Display",
        "activity_column": "display_impressions",
        "spend_column": "display_spend",
        "weekly_spend": 6000.0,
        "cpm": 6.20,
        "alpha": 14000.0,
        "max_rev": 22000.0,
        "decay": 0.35,
        "half_life": 0.66,
        "inc_factor": 0.52,
        "factor_hdi": [0.39, 0.66],
    },
)


def _weekly_rev(ch: dict[str, Any], spend: float) -> float:
    return ch["max_rev"] * math.tanh(spend / ch["alpha"])


def _weekly_mroi(ch: dict[str, Any], spend: float) -> float:
    x = spend / ch["alpha"]
    sech = 1.0 / math.cosh(x)
    return (ch["max_rev"] / ch["alpha"]) * (sech * sech)


def _dates() -> list[date]:
    return [DEMO_START_DATE + timedelta(days=7 * i) for i in range(DEMO_NUM_WEEKS)]


def build_channel_map() -> list[dict[str, str]]:
    return [
        {
            "channel": c["channel"],
            "activity_column": c["activity_column"],
            "spend_column": c["spend_column"],
        }
        for c in _CHANNELS
    ]


def build_response_curves() -> list[dict[str, float]]:
    spends = [round(i * 2500.0, 2) for i in range(25)]
    rows: list[dict[str, float]] = []
    for spend in spends:
        row: dict[str, float] = {"Spend": spend}
        for c in _CHANNELS:
            key = c["activity_column"]
            mean = round(_weekly_rev(c, spend), 2)
            row[key] = mean
            row[f"{key}_lower"] = round(mean * 0.84, 2)
            row[f"{key}_lower_50"] = round(mean * 0.94, 2)
            row[f"{key}_upper_50"] = round(mean * 1.06, 2)
            row[f"{key}_upper"] = round(mean * 1.16, 2)
        rows.append(row)
    return rows


def build_contributions() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, dt in enumerate(_dates()):
        seasonal = 1.0 + 0.14 * math.sin(2.0 * math.pi * idx / 52.0)
        base = round(142000.0 * seasonal + 120.0 * idx, 2)
        entry: dict[str, Any] = {"Date": dt.isoformat(), "Base": base}
        total = base
        for c_idx, c in enumerate(_CHANNELS):
            pulse = 1.0 + 0.15 * math.cos(2.0 * math.pi * (idx + c_idx * 7) / 26.0)
            contrib = round(_weekly_rev(c, c["weekly_spend"] * pulse), 2)
            entry[c["activity_column"]] = contrib
            total += contrib
        entry["Model"] = round(total, 2)
        entry["Actual"] = round(total * (1.0 + 0.015 * math.sin(idx * 1.7)), 2)
        rows.append(entry)
    return rows


def build_channel_summary() -> list[dict[str, Any]]:
    rows = []
    for c in _CHANNELS:
        total_spend = round(c["weekly_spend"] * DEMO_NUM_WEEKS, 2)
        total_rev = round(_weekly_rev(c, c["weekly_spend"]) * DEMO_NUM_WEEKS, 2)
        roi = round(total_rev / total_spend, 4)
        rows.append(
            {
                "Channel": c["activity_column"],
                "DisplayName": c["channel"],
                "Spend": total_spend,
                "Revenue": total_rev,
                "ROI": roi,
                "ROI_hdi_3%": round(roi * 0.84, 4),
                "ROI_hdi_97%": round(roi * 1.16, 4),
                "mROI": round(_weekly_mroi(c, c["weekly_spend"]), 4),
            }
        )
    return rows


def build_mroi_summary() -> dict[str, Any]:
    channels = []
    for c in _CHANNELS:
        mroi = round(_weekly_mroi(c, c["weekly_spend"]), 4)
        channels.append(
            {
                "channel": c["activity_column"],
                "display_name": c["channel"],
                "current_spend": c["weekly_spend"],
                "mroi_mean": mroi,
                "hdi_3%": round(mroi * 0.80, 4),
                "hdi_97%": round(mroi * 1.20, 4),
            }
        )
    return {
        "basis": "weekly_average_spend",
        "currency": DEMO_CURRENCY,
        "channels": channels,
    }


def build_model_config() -> dict[str, Any]:
    return {
        "currency": DEMO_CURRENCY,
        "config": {
            "currency": DEMO_CURRENCY,
            "saturation_type": "tanh",
            "transform_order": "adstock_first",
            "link": "identity",
            "attribution": "removal_lift",
            "seasonality": True,
            "trend": True,
        },
        "operating_margin": 0.42,
        "curve_reference_level": "additive_outcome",
        "attribution_convention": "removal_lift",
        "synthetic_demo": True,
    }


def build_model_results_full() -> dict[str, Any]:
    summary = build_channel_summary()
    total_spend = sum(r["Spend"] for r in summary)
    total_rev = sum(r["Revenue"] for r in summary)
    blended_roi = round(total_rev / total_spend, 4) if total_spend > 0 else 0.0
    operating_margin = 0.42
    return {
        "model_hash": DEMO_MODEL_HASH,
        "model_name": "Acme Retail MMM (Synthetic Demo)",
        "model_type": "mmm",
        "currency": DEMO_CURRENCY,
        "synthetic_demo": True,
        "sections_available": [
            "channel_summary",
            "channel_map",
            "contributions",
            "response_curves",
            "mroi_summary",
            "posterior",
            "posterior_transforms",
            "model_stats",
            "financials",
            "model_config",
        ],
        "results": {
            "channel_summary": summary,
            "channel_map": build_channel_map(),
            "contributions": build_contributions(),
            "response_curves": build_response_curves(),
            "mroi_summary": build_mroi_summary(),
            "posterior": [
                {
                    "parameter": f"beta_{c['activity_column']}",
                    "mean": round(c["max_rev"] / 100000.0, 4),
                    "sd": 0.06,
                    "hdi_3%": round((c["max_rev"] / 100000.0) * 0.84, 4),
                    "hdi_97%": round((c["max_rev"] / 100000.0) * 1.16, 4),
                    "r_hat": 1.00,
                    "ess_bulk": 1480,
                }
                for c in _CHANNELS
            ],
            "posterior_transforms": [
                {
                    "channel": c["activity_column"],
                    "adstock_type": "geometric",
                    "decay_mean": c["decay"],
                    "half_life_periods": c["half_life"],
                    "saturation_type": "tanh",
                    "half_saturation_spend": c["alpha"],
                }
                for c in _CHANNELS
            ],
            "model_stats": {
                "r_squared": 0.914,
                "mape": 0.041,
                "rmse": 9840.2,
                "max_r_hat": 1.01,
                "min_ess_bulk": 1240,
                "divergences": 0,
                "training_periods": DEMO_NUM_WEEKS,
            },
            "financials": {
                "currency": DEMO_CURRENCY,
                "operating_margin": operating_margin,
                "blended_media_roi": blended_roi,
                "blended_media_profit_roi": round(blended_roi * operating_margin, 4),
            },
            "model_config": build_model_config(),
        },
    }


def build_optimizer_run(run_id: str = DEMO_OPT_RUN_ID) -> dict[str, Any]:
    if run_id == DEMO_TARGET_OPT_RUN_ID:
        # Goal-seeking target_revenue run (minimum budget to reach $580,000 incremental revenue)
        alloc = {
            "paid_search_clicks": 92400.0,
            "paid_social_impressions": 68100.0,
            "video_impressions": 46500.0,
            "display_impressions": 11500.0,
        }
        total_budget = sum(alloc.values())
        target_revenue = 580000.0
        inputs = {
            "objective": "target_revenue",
            "target_value": target_revenue,
            "total_budget": 300000.0,
            "min_budget": 100000.0,
            "num_periods": 12,
            "gamma": 0.05,
            "currency": DEMO_CURRENCY,
            "planning_window": {"start": "2026-01-05", "end": "2026-03-23"},
        }
        label = "Q1 Target Revenue $580k (Synthetic)"
    else:
        alloc = {
            "paid_search_clicks": 98500.0,
            "paid_social_impressions": 74500.0,
            "video_impressions": 62000.0,
            "display_impressions": 15000.0,
        }
        total_budget = sum(alloc.values())
        target_revenue = None
        inputs = {
            "objective": "revenue",
            "total_budget": total_budget,
            "num_periods": 12,
            "gamma": 0.05,
            "currency": DEMO_CURRENCY,
            "planning_window": {"start": "2026-01-05", "end": "2026-03-23"},
        }
        label = "Q1 $250k Revenue Optimization (Synthetic)"

    hist_sum = sum(c["weekly_spend"] for c in _CHANNELS)
    rows: list[dict[str, Any]] = []
    tot_opt_rev = 0.0
    tot_hist_rev = 0.0
    for c in _CHANNELS:
        key = c["activity_column"]
        opt_spend = alloc[key]
        hist_spend = round(total_budget * (c["weekly_spend"] / hist_sum), 2)
        opt_rev = round(_weekly_rev(c, opt_spend / 12.0) * 12.0, 2)
        hist_rev = round(_weekly_rev(c, hist_spend / 12.0) * 12.0, 2)
        mroi = round(_weekly_mroi(c, opt_spend / 12.0), 4)
        tot_opt_rev += opt_rev
        tot_hist_rev += hist_rev
        rows.append(
            {
                "Channel": key,
                "OptimalSpend": opt_spend,
                "HistoricalSpend": hist_spend,
                "Revenue": opt_rev,
                "ROI": round(opt_rev / opt_spend, 4),
                "ObjectiveMarginal": mroi,
                "MroiAtOptimized": mroi,
                "MroiAtOptimizedHdi3": round(mroi * 0.82, 4),
                "MroiAtOptimizedHdi97": round(mroi * 1.18, 4),
                "OptimizedEvalRevenue": opt_rev,
                "OptimizedEvalROI": round(opt_rev / opt_spend, 4),
                "HistoricalRevenue": hist_rev,
                "HistoricalROI": round(hist_rev / hist_spend, 4),
                "SpendShare": round(100.0 * opt_spend / total_budget, 2),
            }
        )
    tot_opt_rev = round(tot_opt_rev, 2)
    tot_hist_rev = round(tot_hist_rev, 2)
    rows.append(
        {
            "Channel": "Total",
            "OptimalSpend": total_budget,
            "HistoricalSpend": total_budget,
            "Revenue": tot_opt_rev,
            "ROI": round(tot_opt_rev / total_budget, 4),
            "ObjectiveMarginal": None,
            "MroiAtOptimized": None,
            "OptimizedEvalRevenue": tot_opt_rev,
            "OptimizedEvalROI": round(tot_opt_rev / total_budget, 4),
            "HistoricalRevenue": tot_hist_rev,
            "HistoricalROI": round(tot_hist_rev / total_budget, 4),
            "SpendShare": 100.0,
        }
    )
    if target_revenue is not None:
        extra_cols = {
            "Objective": "target_revenue",
            "TargetValue": target_revenue,
            "BudgetCeiling": 300000.0,
            "BudgetFloor": 100000.0,
            "SolvedBudget": total_budget,
            "TargetAchieved": tot_opt_rev >= target_revenue,
            "TargetStatus": "achieved" if tot_opt_rev >= target_revenue else "unmet",
            "TargetIterations": 11,
        }
        rows = [{**row, **extra_cols} for row in rows]
    return {
        "run_id": run_id,
        "model_hash": DEMO_MODEL_HASH,
        "status": "complete",
        "optimizer_status": "complete",
        "label": label,
        "created_at": "2026-01-02T10:00:00Z",
        "inputs": inputs,
        "results": rows,
        "synthetic_demo": True,
    }


def build_scenario_run() -> dict[str, Any]:
    """Build a self-consistent 12-week scenario run directly from the demo curves."""
    alloc = {
        "paid_search_clicks": 95000.0,
        "paid_social_impressions": 72000.0,
        "video_impressions": 68000.0,
        "display_impressions": 15000.0,
    }
    total_spend = sum(alloc.values())
    inc_rev = round(
        sum(_weekly_rev(c, alloc[c["activity_column"]] / 12.0) * 12.0 for c in _CHANNELS), 2
    )
    base_rev = 1740000.0
    return {
        "run_id": DEMO_SCENARIO_RUN_ID,
        "model_hash": DEMO_MODEL_HASH,
        "status": "complete",
        "currency": DEMO_CURRENCY,
        "predicted_total_revenue": round(base_rev + inc_rev, 2),
        "predicted_incremental_media_revenue": inc_rev,
        "total_planned_spend": total_spend,
        "blended_roi": round(inc_rev / total_spend, 4),
        "synthetic_demo": True,
    }


def build_campaigns() -> list[dict[str, Any]]:
    return [
        {
            "platform": "google_ads",
            "account_id": "demo-gads-01",
            "campaign_id": "camp_search_nb",
            "campaign_name": "US Non-Brand Core Search",
            "adsets": 3,
            "channel": "paid_search_clicks",
            "status": "mapped",
            "spend": 48000.0,
            "impressions": 920000,
            "clicks": 20000,
            "platform_conversions": 2250.0,
            "platform_value": 240000.0,
            "last_click_value": 195000.0,
            "first_seen": "2025-11-01",
            "last_seen": "2025-12-22",
        },
        {
            "platform": "google_ads",
            "account_id": "demo-gads-01",
            "campaign_id": "camp_search_brand",
            "campaign_name": "US Brand Search",
            "adsets": 1,
            "channel": "paid_search_clicks",
            "status": "mapped",
            "spend": 24000.0,
            "impressions": 410000,
            "clicks": 10000,
            "platform_conversions": 1800.0,
            "platform_value": 192000.0,
            "last_click_value": 180000.0,
            "first_seen": "2025-11-01",
            "last_seen": "2025-12-22",
        },
        {
            "platform": "meta",
            "account_id": "demo-meta-01",
            "campaign_id": "camp_social_prosp",
            "campaign_name": "Meta Broad Prospecting",
            "adsets": 4,
            "channel": "paid_social_impressions",
            "status": "mapped",
            "spend": 46000.0,
            "impressions": 4840000,
            "clicks": 64000,
            "platform_conversions": 1960.0,
            "platform_value": 211600.0,
            "last_click_value": 98000.0,
            "first_seen": "2025-11-01",
            "last_seen": "2025-12-22",
        },
        {
            "platform": "meta",
            "account_id": "demo-meta-01",
            "campaign_id": "camp_social_retarget",
            "campaign_name": "Meta Dynamic Retargeting",
            "adsets": 2,
            "channel": "paid_social_impressions",
            "status": "mapped",
            "spend": 18000.0,
            "impressions": 1895000,
            "clicks": 28000,
            "platform_conversions": 1080.0,
            "platform_value": 118800.0,
            "last_click_value": 64000.0,
            "first_seen": "2025-11-01",
            "last_seen": "2025-12-22",
        },
    ]


def build_campaign_incrementality() -> dict[str, Any]:
    camps = build_campaigns()
    by_ch = {c["activity_column"]: c for c in _CHANNELS}
    rows = []
    channels_out = []
    seen_ch: dict[str, list[dict[str, Any]]] = {}
    for camp in camps:
        seen_ch.setdefault(camp["channel"], []).append(camp)

    for ch_key, items in seen_ch.items():
        ch = by_ch[ch_key]
        factor = ch["inc_factor"]
        hdi = ch["factor_hdi"]
        tot_spend = sum(i["spend"] for i in items)
        tot_pv = sum(i["platform_value"] for i in items)
        mmm_rev = round(tot_pv * factor, 2)
        channels_out.append(
            {
                "channel": ch_key,
                "factor": factor,
                "factor_source": "mmm",
                "factor_mmm": factor,
                "factor_interval": hdi,
                "method": "attribution_scaled",
                "mmm_revenue": mmm_rev,
                "platform_value": tot_pv,
                "spend": tot_spend,
                "campaigns": len(items),
                "warnings": (
                    ["retargeting_shares_channel_factor"]
                    if any("retarget" in i["campaign_name"].lower() for i in items)
                    else []
                ),
            }
        )
        for i in items:
            plat_roas = round(i["platform_value"] / i["spend"], 4)
            iroas = round(plat_roas * factor, 4)
            inc_rev = round(i["platform_value"] * factor, 2)
            rows.append(
                {
                    "platform": i["platform"],
                    "account_id": i["account_id"],
                    "campaign_id": i["campaign_id"],
                    "campaign_name": i["campaign_name"],
                    "adset_id": None,
                    "channel": ch_key,
                    "spend": i["spend"],
                    "platform_value": i["platform_value"],
                    "last_click_value": i["last_click_value"],
                    "platform_conversions": i["platform_conversions"],
                    "days": 52,
                    "platform_roas": plat_roas,
                    "last_click_roas": round(i["last_click_value"] / i["spend"], 4),
                    "incremental_revenue": inc_rev,
                    "iroas": iroas,
                    "iroas_hdi": [round(plat_roas * hdi[0], 4), round(plat_roas * hdi[1], 4)],
                    "method": "attribution_scaled",
                    "factor_source": "mmm",
                }
            )

    return {
        "model_hash": DEMO_MODEL_HASH,
        "window": {"start": "2025-11-01", "end": "2025-12-22"},
        "level": "campaign",
        "currency": DEMO_CURRENCY,
        "interval": "ready",
        "channels": channels_out,
        "rows": rows,
        "unmapped": [],
        "warnings": [
            {
                "code": "retargeting_shares_channel_factor",
                "channel": "paid_social_impressions",
                "message": (
                    "Meta Dynamic Retargeting shares a channel incrementality factor with "
                    "prospecting. Separate retargeting into its own channel or calibrate with "
                    "an incrementality test."
                ),
            }
        ],
        "provenance": {
            "as_of": "2025-12-22T00:00:00Z",
            "attribution_convention": "removal_lift",
            "link": "identity",
            "synthetic_demo": True,
        },
        "synthetic_demo": True,
    }


def compute_demo_bid_targets(body: dict[str, Any]) -> dict[str, Any]:
    """Compute bounded implied platform Target ROAS / Target CPA on the synthetic demo rows."""
    inc = build_campaign_incrementality()
    global_target = body.get("target_iroas")
    ch_targets = body.get("channel_target_iroas") or {}
    if global_target is None and not ch_targets:
        return {
            "error": "Provide target_iroas, channel_target_iroas, or both.",
            "code": "invalid_request",
            "_status_code": 400,
        }
    max_step = float(body.get("max_step_fraction", 0.25))
    max_step = max(0.0, min(1.0, max_step))

    ch_lookup = {c["channel"]: c for c in inc["channels"]}
    unknown_channels = sorted(set(ch_targets) - set(ch_lookup))
    if unknown_channels:
        return {
            "error": f"Unknown demo channel(s): {', '.join(unknown_channels)}.",
            "code": "unknown_channel",
            "available_channels": sorted(ch_lookup),
            "_status_code": 400,
        }
    out_rows = []
    out_channels = []
    for ch_key, ch_info in ch_lookup.items():
        target = ch_targets.get(ch_key, global_target)
        if target is None:
            continue
        target = float(target)
        if target <= 0:
            return {
                "error": "target_iroas must be strictly positive.",
                "code": "invalid_request",
                "_status_code": 400,
            }
        factor = float(ch_info["factor"])
        f_lo, f_hi = ch_info["factor_interval"]
        raw_roas = target / factor
        roas_hdi = [round(target / f_hi, 4), round(target / f_lo, 4)]
        ch_rows = [r for r in inc["rows"] if r["channel"] == ch_key]
        for r in ch_rows:
            obs_roas = float(r["platform_roas"])
            lo_step = obs_roas * (1.0 - max_step)
            hi_step = obs_roas * (1.0 + max_step)
            if raw_roas < lo_step:
                rec_roas, binding = lo_step, "step_lower"
            elif raw_roas > hi_step:
                rec_roas, binding = hi_step, "step_upper"
            else:
                rec_roas, binding = raw_roas, None
            direction = (
                "tighten_roas"
                if rec_roas > obs_roas + 1e-4
                else ("relax_roas" if rec_roas < obs_roas - 1e-4 else "hold")
            )
            aov = float(r["platform_value"]) / float(r["platform_conversions"])
            obs_cpa = float(r["spend"]) / float(r["platform_conversions"])
            raw_cpa = aov / raw_roas
            cpa_lo = obs_cpa * (1.0 - max_step)
            cpa_hi = obs_cpa * (1.0 + max_step)
            rec_cpa = min(max(raw_cpa, cpa_lo), cpa_hi)
            out_rows.append(
                {
                    "platform": r["platform"],
                    "account_id": r["account_id"],
                    "campaign_id": r["campaign_id"],
                    "campaign_name": r["campaign_name"],
                    "adset_id": None,
                    "channel": ch_key,
                    "status": "ready",
                    "target_iroas": target,
                    "incrementality_factor": factor,
                    "observed_iroas": r["iroas"],
                    "observed_platform_roas": obs_roas,
                    "raw_target_platform_roas": round(raw_roas, 4),
                    "recommended_target_platform_roas": round(rec_roas, 4),
                    "target_platform_roas_hdi": roas_hdi,
                    "roas_direction": direction,
                    "roas_binding": binding,
                    "observed_platform_cpa": round(obs_cpa, 2),
                    "raw_target_platform_cpa": round(raw_cpa, 2),
                    "recommended_target_platform_cpa": round(rec_cpa, 2),
                    "target_platform_cpa_hdi": [
                        round(aov / roas_hdi[1], 2),
                        round(aov / roas_hdi[0], 2),
                    ],
                    "cpa_status": "ready",
                }
            )
        out_channels.append(
            {
                "channel": ch_key,
                "status": "ready",
                "target_iroas": target,
                "factor": factor,
                "factor_interval": ch_info["factor_interval"],
                "implied_channel_target_platform_roas": round(raw_roas, 4),
                "ready_items": len(ch_rows),
                "total_items": len(ch_rows),
                "warnings": ch_info["warnings"],
            }
        )

    return {
        "model": DEMO_MODEL_HASH,
        "context_key": "demo_context_v1",
        "window": inc["window"],
        "level": body.get("level", "campaign"),
        "currency": DEMO_CURRENCY,
        "minor_digits": 2,
        "max_step_fraction": max_step,
        "channels": out_channels,
        "rows": out_rows,
        "unmapped": [],
        "warnings": inc["warnings"],
        "assumptions": [
            "Synthetic demo calculation using Acme Retail Demo (Synthetic) channel factors.",
            "Implied platform Target ROAS = target_iroas / incrementality_factor.",
            "Read-only recommendation for review; never pushed automatically to ad platforms.",
        ],
        "provenance": inc["provenance"],
        "synthetic_demo": True,
    }
