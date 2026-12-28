"""Publishable saved-result fixtures with independently stated expected facts."""

from calendar import monthrange
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from random import Random

from .contracts import Case, Exchange, Step

FIXTURE_VERSION = 3
NATIVE_WINDOW = {"start": "2025-01-01", "end": "2025-02-28"}


def saved_results():
    """Synthetic GBP results, deliberately unequal spend and mixed section sizes."""
    payload = {
        "model_hash": "result-example",
        "status": "complete",
        "model_type": "mmm",
        "sections_available": [
            "channel_summary",
            "channel_map",
            "coefficients",
            "contributions",
            "model_config",
            "model_stats",
            "r_hat",
            "response_curves",
            "mroi_summary",
            "mroi_periods",
            "prediction_window",
        ],
        "results": {
            "channel_summary": [
                {"Channel": "Search Activity", "Revenue": 500.0, "Spend": 200.0, "ROI": 2.5},
                {"Channel": "TV_activity", "Revenue": 300.0, "Spend": 100.0, "ROI": 3.0},
            ],
            "channel_map": [
                {
                    "channel": "Search",
                    "activity_column": "Search Activity",
                    "spend_column": "search_spend",
                },
                {"channel": "TV", "activity_column": "TV_activity", "spend_column": "tv_spend"},
            ],
            "coefficients": [
                {
                    "Date": 1735689600000,
                    "Channel": "Search Activity",
                    "Revenue": 200.0,
                    "Spend": 50.0,
                    "ROI": 4.0,
                },
                {
                    "Date": 1738368000000,
                    "Channel": "Search Activity",
                    "Revenue": 300.0,
                    "Spend": 150.0,
                    "ROI": 2.0,
                },
            ],
            "contributions": [
                {
                    "Date": 1735689600000,
                    "Search Activity": 20.0,
                    "TV_activity": 15.0,
                    "Base": 80.0,
                    "price": -3.0,
                    "Overlap": -2.0,
                    "Model": 110.0,
                },
            ],
            "model_config": {"config": {"link": "log", "attribution": "removal_lift"}},
            "model_stats": [{"Test Name": "Max R_hat", "Output": "1.010", "Status": "success"}],
            "r_hat": [{"Parameter": "search_activity", "R_hat": 1.01}],
            "mroi_summary": {
                "hdi_prob": 0.94,
                "evaluation_point": "current_spend",
                "spend_convention": "mean_active_period",
                "channels": [
                    {
                        "channel": "Search",
                        "activity_column": "Search Activity",
                        "current_spend": 100.0,
                        "mroi_median": 1.4,
                        "mroi_hdi_3": 0.7,
                        "mroi_hdi_97": 2.1,
                    },
                ],
            },
            "response_curves": [
                {
                    "Spend": float(i),
                    "Search Activity": i * 2.0,
                    "Search Activity_lower": i * 1.5,
                    "Search Activity_lower_50": i * 1.8,
                    "Search Activity_upper_50": i * 2.2,
                    "Search Activity_upper": i * 2.5,
                    "TV_activity": i * 3.0,
                }
                for i in range(100)
            ],
        },
    }
    rows = payload["results"]
    rows["coefficients"].extend(
        {"Date": date, "Channel": "TV_activity", "Revenue": 150.0, "Spend": 50.0, "ROI": 3.0}
        for date in (1735689600000, 1738368000000)
    )
    # A declared synthetic revenue multiplier of ten keeps revenue and KPI units distinct.
    for row in rows["coefficients"] + rows["channel_summary"]:
        row["Sales"] = row["Revenue"] / 10
    rows["contributions"].append(
        {**rows["contributions"][0], "Date": 1738368000000, "Search Activity": 30.0, "Model": 120.0}
    )
    payload["sections_available"] = list(rows)
    return payload


def curve_results():
    """Synthetic standard fit with a close hurdle and distinct peak and active spend."""
    rows = {
        "mroi_summary": {
            "basis": "revenue",
            "evaluation_point": "current_spend",
            "spend_convention": "mean_active_period",
            "carryover_basis": "summed_adstock_lags",
            "hdi_prob": 0.94,
            "channels": [
                {
                    "channel": "Search",
                    "activity_column": "Search Activity",
                    "current_spend": 120,
                    "mroi_mean": 1.25,
                    "mroi_median": 1.18,
                    "mroi_hdi_3": 1.002,
                    "mroi_hdi_97": 1.58,
                }
            ],
        },
        "saturation": {
            "channels": {"Search Activity": {"sat_ref": 0.56}},
            "grid": {
                "max_spend_factor": 2.4,
                "max_spend_factor_basis": "peak_observed_spend_per_channel",
            },
        },
        "decay_summary": {
            "Search Activity": {
                "channel": "Search",
                "activity_column": "Search Activity",
                "adstock_type": "geometric",
                "mean": 0.7,
                "lower": 0.56,
                "upper": 0.81,
                "l_max": 8,
                "interval": "central 90% interval (5th to 95th percentiles)",
            }
        },
    }
    return {
        "model_hash": "result-example",
        "status": "complete",
        "model_type": "mmm",
        "results": rows,
        "sections_available": ["mroi_summary", "saturation"],
    }


def hurdle_results():
    """Public synthetic fit. Point estimates alone cannot resolve these intervals."""
    payload = curve_results()
    summary = payload["results"]["mroi_summary"]
    summary["parameter_group"] = "posterior"
    summary["channels"] = [
        {
            "channel": name,
            "activity_column": f"{name} Activity",
            "current_spend": 100,
            "mroi_mean": mean,
            "mroi_median": median,
            "mroi_hdi_3": lo,
            "mroi_hdi_97": hi,
        }
        for name, mean, median, lo, hi in (
            ("Search", 1.22, 1.16, 1.001, 1.44),
            ("Video", 1.74, 1.41, 0.45, 3.80),
            ("Audio", 0.81, 0.77, 0.22, 1.22),
            ("Print", 1.29, 1.21, 1.00, 1.77),
            ("Display", 0.62, 0.55, 0.16, 0.98),
            ("Social", 1.44, 1.35, None, 2.10),
        )
    ]
    payload["results"] = {"mroi_summary": summary}
    payload["sections_available"] = ["mroi_summary"]
    return payload


def selected_payload(sections, *, fixture=None, start="", end="", granularity=""):
    """Synthetic native windows and calendar-bucket totals; no fits or audit writes.

    Unknown and absent sections are omitted, as observed in live responses. This
    supports native and week/month/quarter additive totals. Week anchors are a
    declared Monday-Sunday synthetic assumption, not a verified backend convention.
    """
    payload = deepcopy(fixture) if fixture is not None else saved_results()
    if granularity not in ("", "native", "week", "month", "quarter"):
        raise ValueError(
            "Synthetic fixture only supports native, week, month or quarter granularity"
        )
    rows = payload["results"]
    if start or end or granularity:
        lower = (
            datetime.fromisoformat(start).replace(tzinfo=UTC).timestamp() * 1000
            if start
            else float("-inf")
        )
        upper = (
            datetime.fromisoformat(end).replace(tzinfo=UTC).timestamp() * 1000
            if end
            else float("inf")
        )
        if lower > upper:
            raise ValueError("start must not be after end")
        for section in ("coefficients", "contributions", "actual_vs_model"):
            if section in rows:
                rows[section] = [r for r in rows[section] if lower <= r["Date"] <= upper]
        totals = {}
        for row in rows.get("coefficients", []):
            total = totals.setdefault(
                row["Channel"],
                {"Channel": row["Channel"], "Revenue": 0.0, "Spend": 0.0, "Sales": 0.0},
            )
            for key in ("Revenue", "Spend", "Sales"):
                total[key] += row[key]
        for total in totals.values():
            total["ROI"] = total["Revenue"] / total["Spend"] if total["Spend"] else 0.0
        rows["channel_summary"] = list(totals.values())
    if granularity in ("week", "month", "quarter"):
        for section in ("coefficients", "contributions", "actual_vs_model"):
            if section not in rows:
                continue
            buckets = {}
            for row in rows[section]:
                day = datetime.fromtimestamp(row["Date"] / 1000, UTC).date()
                if granularity == "week":
                    # Synthetic calendar assumption: Monday through Sunday.
                    # The public tool names week granularity but does not specify its anchor.
                    period_start = day - timedelta(days=day.weekday())
                    period_end = period_start + timedelta(days=6)
                elif granularity == "quarter":
                    first_month = ((day.month - 1) // 3) * 3 + 1
                    last_month = first_month + 2
                    period_start = day.replace(month=first_month, day=1)
                    period_end = day.replace(
                        month=last_month, day=monthrange(day.year, last_month)[1]
                    )
                else:
                    period_start = day.replace(day=1)
                    period_end = day.replace(day=monthrange(day.year, day.month)[1])
                key = (
                    (period_start, row["Channel"]) if section == "coefficients" else (period_start,)
                )
                bucket = buckets.setdefault(
                    key,
                    {
                        "period_start": period_start.isoformat(),
                        "period_end": period_end.isoformat(),
                    },
                )
                if section == "coefficients":
                    bucket["Channel"] = row["Channel"]
                    additive = ("Sales", "Revenue", "Spend", "Media Units")
                elif section == "actual_vs_model":
                    # Predictive interval endpoints are not additive.
                    additive = ("Actual", "Model")
                else:
                    additive = tuple(
                        k for k, v in row.items() if k != "Date" and type(v) in (int, float)
                    )
                for field in additive:
                    if field in row:
                        bucket[field] = bucket.get(field, 0) + row[field]
            if section == "coefficients":
                for bucket in buckets.values():
                    bucket["ROI"] = bucket["Revenue"] / bucket["Spend"] if bucket["Spend"] else 0.0
                    if "Media Units" in bucket:
                        for label, numerator in (
                            ("Cost", "Spend"),
                            ("Revenue", "Revenue"),
                            ("Sales", "Sales"),
                        ):
                            bucket[f"{label} per Media Unit"] = (
                                bucket[numerator] / bucket["Media Units"]
                                if bucket["Media Units"]
                                else 0.0
                            )
            rows[section] = [buckets[key] for key in sorted(buckets)]
    selected = (
        set(sections)
        if sections
        else set(rows) - {"mroi_periods", "prediction_window", "decay_summary"}
    )
    payload["results"] = {k: v for k, v in rows.items() if k in selected}
    if "mroi_periods" in sections:
        payload["results"].setdefault(
            "mroi_periods",
            {
                "available": False,
                "reason": "fitted_before_mroi_periods",
            },
        )
    payload["sections_available"] = list(payload["results"])
    for optional in ("mroi_periods", "prediction_window"):
        if (
            optional in rows
            and optional not in selected
            and (optional != "mroi_periods" or rows[optional].get("available"))
        ):
            payload["sections_available"].append(optional)
    if start or end or granularity:
        payload["meta"] = {
            "window": {
                "start": start or None,
                "end": end or None,
                "granularity": granularity or "native",
            },
            "aggregation": {"channel_summary": "ROI = sum(Revenue) / sum(Spend); 0 without spend"},
            "not_windowed": {
                k: "mROI is not re-aggregated; rows returned as fitted"
                if k == "mroi_periods"
                else "not a per-period section"
                for k in payload["results"]
                if k not in ("coefficients", "contributions", "channel_summary", "actual_vs_model")
            },
        }
    return payload


def varied_results(seed):
    """Fresh numerical evidence; generated after guidance selection, never a fit.

    These variants test transfer beyond memorised development values. They are
    procedurally generated validation, not externally authored hidden benchmarks.
    """
    rng = Random(seed)
    payload = saved_results()
    rows = payload["results"]
    period_spend = (rng.randrange(4, 12) * 25, rng.randrange(15, 30) * 25)
    period_ratio = (rng.choice((1.5, 2.0, 3.5, 4.5)), rng.choice((0.5, 1.0, 2.5, 3.0)))
    for row, spend, ratio in zip(rows["coefficients"][:2], period_spend, period_ratio, strict=True):
        row.update(Spend=float(spend), Revenue=spend * ratio, Sales=spend * ratio / 10, ROI=ratio)
    search_spend = sum(period_spend)
    search_revenue = sum(s * r for s, r in zip(period_spend, period_ratio, strict=True))
    rows["channel_summary"][0].update(
        Spend=float(search_spend),
        Revenue=search_revenue,
        Sales=search_revenue / 10,
        ROI=search_revenue / search_spend,
    )
    tv_spend, tv_ratio = rng.randrange(5, 20) * 40, rng.choice((0.75, 1.25, 2.25, 3.25))
    rows["channel_summary"][1].update(
        Spend=float(tv_spend),
        Revenue=tv_spend * tv_ratio,
        Sales=tv_spend * tv_ratio / 10,
        ROI=tv_ratio,
    )
    for row in rows["coefficients"][2:]:
        row.update(
            Spend=tv_spend / 2,
            Revenue=tv_spend * tv_ratio / 2,
            Sales=tv_spend * tv_ratio / 20,
            ROI=tv_ratio,
        )
    median = rng.choice((0.8, 1.2, 1.8, 2.4))
    rows["mroi_summary"]["channels"][0].update(
        mroi_median=median,
        current_spend=search_spend / 2,
        mroi_hdi_3=round(median / 2, 2),
        mroi_hdi_97=round(median * 1.5, 2),
    )
    overlap = float(rng.choice((-1, 1)) * rng.randrange(3, 10))
    for i, row in enumerate(rows["contributions"]):
        row.update(
            {
                "Search Activity": rows["coefficients"][i]["Sales"],
                "TV_activity": rows["coefficients"][i + 2]["Sales"],
                "Overlap": overlap,
            }
        )
        row["Model"] = sum(
            row[k] for k in ("Search Activity", "TV_activity", "Base", "price", "Overlap")
        )
    return payload


def result_cases():
    """Exact requests test forwarding; expected facts are not computed by the handler."""
    suite = []
    for name, sections, expected, extra in [
        (
            "roi",
            "channel_summary,channel_map",
            {
                "channel_summary": [
                    {
                        "Channel": "Search Activity",
                        "Revenue": 500.0,
                        "Spend": 200.0,
                        "Sales": 50.0,
                        "ROI": 2.5,
                    },
                    {
                        "Channel": "TV_activity",
                        "Revenue": 300.0,
                        "Spend": 100.0,
                        "Sales": 30.0,
                        "ROI": 3.0,
                    },
                ]
            },
            {"start": "2025-01-01", "end": "2025-02-28", "granularity": "native"},
        ),
        (
            "missing",
            "model_stats,r_hat",
            {"model_stats": [{"Test Name": "Max R_hat", "Output": "1.010", "Status": "success"}]},
            {},
        ),
        (
            "old",
            "mroi_periods",
            {"mroi_periods": {"available": False, "reason": "fitted_before_mroi_periods"}},
            {},
        ),
        ("marginal", "mroi_summary", {"mroi_summary": {"hdi_prob": 0.94}}, {}),
        (
            "prediction",
            "prediction_window",
            {},
            {},
        ),
    ]:
        suite.append(
            Case(
                id=f"result_{name}",
                purpose="Selective saved evidence with source metadata",
                steps=[
                    Step(
                        tool="get_model_results",
                        arguments={"model_hash": "result-example", "sections": sections, **extra},
                        exchanges=[
                            Exchange(
                                method="GET",
                                path="/api/v1/models/result-example/results",
                                query={"format": "json", "sections": sections, **extra},
                                response=selected_payload(sections.split(","), **extra),
                            )
                        ],
                        expected={"results": deepcopy(expected)},
                    )
                ],
            )
        )
    return suite
