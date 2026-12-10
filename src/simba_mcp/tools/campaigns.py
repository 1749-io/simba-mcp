"""Campaign facts tools backed by the shared Simba API.

Thin over the v1 routes the web app uses. Campaign and ad-set facts (spend, impressions, clicks,
the platform's own conversions and value) arrive through a Simba data pipeline that a human has
registered as the campaign facts source in the app; these tools read them and declare which
model channel each campaign counts towards. Nothing here fits a model.
"""

from typing import Any, Literal

from mcp.server.mcpserver import Context

from ..auth import _client, _page
from ..runtime import AppContext
from ..schemas import APIResult

Platform = Literal["meta", "google_ads", "tiktok", "other"]


async def get_campaign_marginal_returns(
    model_hash: str,
    start: str,
    end: str,
    level: Literal["campaign", "adset"] = "campaign",
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Read channel-derived marginal returns for campaigns or ad sets. Requires read:models.

    Campaign response shapes inherit the fitted channel shape, rescaled by observed spend
    share and relative efficiency. These are not independently measured campaign saturation
    curves or causal campaign effects. Daily spend is observed spend divided by inclusive
    calendar days, not a configured platform budget or a daily revenue forecast.

    Args:
        model_hash: Owned, completed MMM with compatible curve provenance and campaign facts.
        start, end: Inclusive observation-window ISO dates (YYYY-MM-DD).
        level: campaign or adset; ad sets inherit the campaign's channel.

    Returns {context_key, window, currency, minor_digits, channels: [{channel,
    current_daily_spend, status, reason}], rows, provenance}. Rows carry composite identity,
    method and marginal-return evidence. Missing or incompatible currency, curve basis or
    fact coverage makes recommendations unavailable; do not substitute defaults. Missing
    posterior marginal evidence means no uncertainty interval, not zero uncertainty.
    This reads existing evidence only: no fit, posterior job or platform change is started.
    """
    return await _client(ctx).workflow_request(
        "GET",
        "/campaigns/marginal",
        params={"model": model_hash, "start": start, "end": end, "level": level},
    )


async def recommend_campaign_budgets(
    model_hash: str,
    observation_window: dict[str, str],
    currency: str,
    channel_daily_budgets: dict[str, float] | None = None,
    optimizer_run_id: int | None = None,
    level: Literal["campaign", "adset"] = "campaign",
    max_step_fraction: float = 0.2,
    bounds: list[dict[str, Any]] | None = None,
    expected_context_key: str | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Calculate campaign budget suggestions without applying them. Requires read:models.

    Uses the same channel-derived marginal curves and bounded allocator as the web app.
    This POST is a read-only calculation: it creates no saved run, starts no fit or posterior
    job and does not change mappings or advertising-platform budgets. Results are conditional
    scenarios, not independently fitted campaign response curves or a day-by-day forecast.

    Args:
        model_hash: Owned, completed MMM with verified curve and currency provenance.
        observation_window: {start: YYYY-MM-DD, end: YYYY-MM-DD}, inclusive fact dates.
        currency: Explicit currency matching the model and facts, for example GBP.
        channel_daily_budgets: Exact channel keys mapped to daily totals in that currency.
            Supply exactly one of this or optimizer_run_id. Preserve currency minor precision.
        optimizer_run_id: Existing owned optimizer run for the same model, with verified
            planning dates and currency. Its totals become flat daily equivalents, not a
            daily schedule. The tool does not create or rerun an optimizer.
        level: campaign or adset.
        max_step_fraction: Maximum change from observed average daily spend; default 0.2.
        bounds: Optional rows keyed by full identity {platform, account_id, campaign_id,
            adset_id}, with min and/or max amounts in daily currency units. Use null adset_id
            at campaign grain. No platform floor is invented; the server validates bounds.
        expected_context_key: Optional context_key returned by get_campaign_marginal_returns.
            A changed model, facts, mapping or attribution basis refuses with 409 instead of
            calculating against evidence different from the scenario you reviewed.

    Returns {channels: [{channel, status, total_daily_budget, rows, explanation, assumptions,
    reason, feasible_range}], ...provenance}. Ready rows include current and recommended
    budgets, the continuous solution, marginal returns and binding constraints. Refusals
    retain their reasons and feasible ranges; never relax bounds or silently change a total.
    Rounded amounts reconcile in integer currency minor units; rounding does not imply exact
    equality of marginal returns. Missing marginal uncertainty remains explicitly unavailable.
    """
    body: dict[str, Any] = {
        "model": model_hash,
        "observation_window": observation_window,
        "currency": currency,
        "level": level,
        "max_step_fraction": max_step_fraction,
    }
    if channel_daily_budgets is not None:
        body["channel_daily_budgets"] = channel_daily_budgets
    if optimizer_run_id is not None:
        body["optimizer_run_id"] = optimizer_run_id
    if bounds is not None:
        body["bounds"] = bounds
    if expected_context_key is not None:
        body["expected_context_key"] = expected_context_key
    return await _client(ctx).workflow_request("POST", "/campaigns/daily-budgets", body)


async def recommend_campaign_bid_targets(
    model_hash: str,
    observation_window: dict[str, str],
    currency: str,
    target_iroas: float | None = None,
    channel_target_iroas: dict[str, float] | None = None,
    level: Literal["campaign", "adset"] = "campaign",
    max_step_fraction: float = 0.25,
    bounds: list[dict[str, Any]] | None = None,
    expected_context_key: str | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Calculate implied platform Target ROAS and Target CPA bidding bounds. Requires read:models.

    Translates a target incremental ROAS hurdle into implied ad-platform Target ROAS
    (target_iroas / incrementality_factor) and, when complete positive platform_conversions
    exist, implied Target CPA (AOV / implied_target_platform_roas). Results are step-bounded
    around observed platform ROAS/CPA to avoid destabilizing platform bidding algorithms.

    This POST is a read-only calculation: it creates no saved run, starts no fit or posterior
    job, and never pushes bid changes to ad platforms. Single channel incrementality factors
    assume uniform over-crediting within a channel; inspect retargeting and brand warnings
    before acting.

    Args:
        model_hash: Owned, completed MMM with declared currency and mapped campaign facts.
        observation_window: {start: YYYY-MM-DD, end: YYYY-MM-DD}, inclusive fact dates.
        currency: Explicit currency matching the model and facts, for example USD.
        target_iroas: Global positive target incremental ROAS hurdle applied to eligible channels.
            Supply target_iroas, channel_target_iroas, or both (channel overrides global).
        channel_target_iroas: Optional mapping of exact model channel names to positive target
            incremental ROAS hurdles.
        level: campaign or adset.
        max_step_fraction: Maximum fractional step relative to observed platform ROAS/CPA
            (0 to 1; default 0.25).
        bounds: Optional rows keyed by full identity {platform, account_id, campaign_id,
            adset_id} with min_target_roas and/or max_target_roas bounds.
        expected_context_key: Optional context_key from a prior read; refuses with 409 if
            campaign facts, mapping, or model attribution changed since review.

    Returns {model, context_key, window, level, currency, minor_digits, max_step_fraction,
    channels, rows, unmapped, warnings, assumptions, provenance}. Ready rows include
    observed/raw/recommended Target ROAS, optional 94% HDI bands, direction
    (tighten_roas/relax_roas/hold), binding constraint, and implied Target CPA when
    platform_conversions are complete.
    """
    body: dict[str, Any] = {
        "model": model_hash,
        "observation_window": observation_window,
        "currency": currency,
        "level": level,
        "max_step_fraction": max_step_fraction,
    }
    if target_iroas is not None:
        body["target_iroas"] = target_iroas
    if channel_target_iroas is not None:
        body["channel_target_iroas"] = channel_target_iroas
    if bounds is not None:
        body["bounds"] = bounds
    if expected_context_key is not None:
        body["expected_context_key"] = expected_context_key
    return await _client(ctx).workflow_request("POST", "/campaigns/bid-targets", body)


async def list_campaigns(
    model_hash: str,
    platform: Platform | None = None,
    unmapped_only: bool = False,
    start: str | None = None,
    end: str | None = None,
    limit: int | None = None,
    cursor: str | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """List the campaigns in the campaign facts, each with its totals and the model channel it
    counts towards for this model.

    The channel is DECLARED in the model's campaign map (set_campaign_mapping), never inferred:
    a campaign no map row covers is `status: "unmapped"` with `channel: null`, is listed with its
    spend, and is not counted towards any channel. `suggested_channel` is a hint from the
    platform's own label and the campaign's name (null when nothing is clear); it does nothing
    until it is written into the map.

    Returns {campaigns: [{platform, account_id, campaign_id, campaign_name, adsets, spend,
    impressions, clicks, platform_conversions, platform_value, platform_channel_type, first_seen,
    last_seen, channel, suggested_channel, status: "mapped" | "unmapped"}], window: {start, end},
    currency, as_of, next_cursor (only when `limit` was given)}. Sorted by platform, account and
    campaign id. Totals cover the window (default: every stored day).

    Args:
        model_hash: The model whose map decides each campaign's channel (the hash of a fitted MMM).
        platform: Keep one platform: meta, google_ads, tiktok or other.
        unmapped_only: Only campaigns without a channel for this model.
        start, end: Optional ISO dates (YYYY-MM-DD), inclusive, for the totals.
        limit: Page size (1-200). Without it every campaign is returned.
        cursor: The previous page's next_cursor.

    Errors carry a code: model_not_found (404). An empty list means no pipeline is registered as
    the campaign facts source yet, or it has not run; registration happens in the app.
    """
    params: dict = {"model": model_hash, **_page(limit, cursor)}
    if platform:
        params["platform"] = platform
    if unmapped_only:
        params["unmapped_only"] = "true"
    if start:
        params["start"] = start
    if end:
        params["end"] = end
    return await _client(ctx).workflow_request("GET", "/campaigns", params=params)


async def get_campaign_report(
    model_hash: str | None = None,
    start: str | None = None,
    end: str | None = None,
    granularity: Literal["native", "week", "month", "quarter", "year"] = "native",
    group_by: Literal["platform", "channel", "campaign", "adset"] | None = None,
    platform: Platform | None = None,
    channel: str | None = None,
    campaign_id: str | None = None,
    metrics: list[str] | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Report the campaign facts over any window, at any grain, by platform, model channel,
    campaign or ad set.

    The same report engine as get_data_report, over the campaign facts: spend, media:impressions,
    media:clicks, outcome:platform_conversions, outcome:platform_value and, where a source fills
    them, outcome:last_click_conversions and outcome:last_click_value. These are the PLATFORMS'
    own attributed numbers, not Simba's incremental attribution.

    `group_by: "channel"` groups by the model channel each campaign counts towards under the
    model's map (give model_hash); spend of unmapped campaigns appears as its own group,
    "unmapped", and is never dropped or guessed into a channel. Without model_hash every row is
    "unmapped".

    Returns {granularity, data_through, rows: [{period_start, period_end, group, metric, value,
    unit}], meta: {basis, aggregation, roles, channels}, as_of, source_versions, currency}.
    `as_of` is when the facts were last ingested; `source_versions` the pipeline versions they
    came from.

    Args:
        model_hash: The model whose map decides the channels (optional; needed for group_by=channel).
        start, end: Optional ISO dates (YYYY-MM-DD), inclusive.
        granularity: "native" (daily, as stored), "week", "month", "quarter" or "year".
        group_by: "platform", "channel", "campaign" or "adset". Default: one total per period.
        platform, channel, campaign_id: Filters applied before grouping.
        metrics: Roles to include, e.g. ["spend", "outcome:platform_conversions"]. Default: all.

    Errors carry a code: campaign_facts_empty (404, nothing matches), invalid_report_request
    (400), report_too_large (413: narrow the window or coarsen the granularity).
    """
    params: dict = {"granularity": granularity or "native"}
    for key, value in (
        ("model", model_hash),
        ("start", start),
        ("end", end),
        ("group_by", group_by),
        ("platform", platform),
        ("channel", channel),
        ("campaign_id", campaign_id),
    ):
        if value:
            params[key] = value
    if metrics:
        params["metrics"] = ",".join(metrics)
    return await _client(ctx).workflow_request("GET", "/campaigns/report", params=params)


async def set_campaign_mapping(
    model_hash: str,
    rows: list[dict[str, Any]],
    tolerance: float = 0.05,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Replace the model's campaign map: which model channel each campaign counts towards.

    Each row is {platform, campaign_id | name_pattern, channel, valid_from?, valid_to?}: exactly
    one of `campaign_id` (the platform's id, exact) or `name_pattern` (a glob on the campaign
    name, e.g. "YouTube*", case-insensitive); `channel` must be one of the model's channel names
    (as in get_model_results); dates are ISO and optional (open-ended when absent). An exact-id
    row beats any pattern row. The whole map is replaced by `rows`; send every row you want kept.

    Refused (422, code campaign_map_invalid, nothing saved) when a channel is not the model's
    (the error names the closest one), when a campaign would count towards two channels on any
    date (two exact rows on one campaign with overlapping dates, or two patterns matching one
    campaign with overlapping dates; `conflicts` lists them), or when a row is malformed.

    Returns the map report: {map, unmapped: [{platform, campaign_id, campaign_name, spend,
    first_seen, last_seen, platform_channel_type, suggested_channel}], conflicts: [], drift:
    [{channel, campaign_spend, model_spend, ratio, over_tolerance, campaigns}], tolerance,
    currency, currency_mismatch, window, channels}. `drift` compares the spend of the campaigns
    mapped to each channel with the model's own spend for that channel over the dates both have;
    `over_tolerance` is a WARNING (the map is saved), usually a campaign that belongs elsewhere
    or model data that stops before the campaigns do. Unmapped campaigns stay listed and are not
    counted; map them in a later call.

    Args:
        model_hash: The fitted MMM the map belongs to.
        rows: The complete map.
        tolerance: The drift warning threshold as a fraction (default 0.05).
    """
    return await _client(ctx).workflow_request(
        "PUT",
        "/campaigns/map",
        {"rows": rows, "tolerance": tolerance},
        params={"model": model_hash},
    )


async def get_campaign_incrementality(
    model_hash: str,
    start: str | None = None,
    end: str | None = None,
    level: Literal["campaign", "adset"] = "campaign",
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Incremental ROAS per campaign (or ad set), beside the platform's own ROAS and last-click
    ROAS, by pushing the model's channel incrementality down through the platform's attribution.

    THE ASSUMPTION, FIRST. Simba measures incrementality at channel grain. For each model channel
    over the window, the incrementality factor = the channel's MMM incremental revenue (the
    model's per-period rows, under its fitted attribution convention) / the platform-attributed
    value of the campaigns mapped to that channel. Each campaign's incremental ROAS is that
    factor x its platform ROAS, so campaign incremental revenue sums to the channel's. This
    assumes the platform over-credits every campaign in a channel equally. It does not:
    retargeting and brand search are over-credited more, so one factor flatters them. The
    response warns when such campaigns share a channel with prospecting
    (`retargeting_shares_channel_factor`); the remedies are to map them to their own model
    channel (set_campaign_mapping) or to calibrate the factor with an incrementality test.
    Nothing here is a causal per-campaign measurement; every row says how it was made.

    Per row, `method` is "attribution_scaled" or, when a channel's campaigns carry no platform
    value, "spend_share" (the channel's incremental revenue shared by spend). A campaign without
    platform value in a channel that has some gets `iroas: null` and is named
    (`platform_value_missing`); it is never given a share. `factor_source` is "mmm" or "test":
    a completed incrementality test in the model's project that names the channel and overlaps
    the window replaces the model's factor (lift in revenue units / the channel's platform value
    during the test); `factor_mmm` stays beside it.

    `interval` is "pending" (the 94% bands come from the model's posterior draws, computed by a
    background job the first time a window is asked for; ask again in a few minutes), "ready"
    (`factor_interval` per channel, `iroas_hdi` and `incremental_revenue_hdi` per row) or
    "unavailable" (`interval_reason` says why; point estimates stand, no band is invented).
    `uninformative` warns when a channel's band spans zero.

    Returns {model_hash, window: {start, end}, level, currency, interval, interval_reason,
    channels: [{channel, factor, factor_source, factor_mmm, factor_interval, revenue_interval,
    factor_draws_mean, method, mmm_revenue, platform_value, spend, campaigns, test, warnings}],
    rows: [{platform, account_id, campaign_id, campaign_name, adset_id, channel, spend,
    platform_value, last_click_value, days, platform_roas, last_click_roas, incremental_revenue,
    iroas, incremental_revenue_hdi, iroas_hdi, method, factor_source}], unmapped: [{..., spend,
    platform_roas, last_click_roas}], warnings: [{code, message, channel?, campaigns?,
    reason?}], provenance: {source_versions, as_of, map_version, attribution_convention, link}}.
    Warning codes: retargeting_shares_channel_factor, platform_value_missing, kpi_not_revenue,
    currency_mismatch, uninformative, unmapped_spend, interval_unavailable,
    test_override_skipped.

    Args:
        model_hash: A fitted MMM with a campaign map (set_campaign_mapping).
        start, end: Optional ISO dates (YYYY-MM-DD), inclusive. Default: the overlap of the
            model's data and the campaign facts.
        level: "campaign" (default) or "adset"; ad-set rows inherit their campaign's channel
            and factor and sum to the campaign row.

    Errors carry a code: model_not_found (404), campaign_facts_empty (404: no facts, or none in
    the window), invalid_window (400: empty or reversed; the body gives both spans),
    model_not_mmm (400: a VAR model has no channel revenue rows), model_incomplete (400).
    """
    params: dict = {"model": model_hash, "level": level or "campaign"}
    if start:
        params["start"] = start
    if end:
        params["end"] = end
    return await _client(ctx).workflow_request("GET", "/campaigns/incrementality", params=params)
