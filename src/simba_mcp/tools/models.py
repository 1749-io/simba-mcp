"""Models tools backed by the shared Simba API."""

from typing import Any

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import StrictFloat, StrictInt

from ..auth import _client
from ..errors import api_error
from ..runtime import AppContext
from ..schemas import APIResult, Channel, ControlPrior, ModelCalibration


async def list_models(
    include_unsaved: bool = False,
    limit: int = 50,
    offset: int = 0,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """List all Marketing Mix Models for the authenticated user.

    Returns model name, hash, status (pending/under way/complete/failed),
    type (mmm/var), hierarchy value, and timestamps.

    NOTE: All other model endpoints use model_hash (string, e.g. "f835671a25")
    as the identifier. Use the model_hash from this response.

    Args:
        include_unsaved: Include draft/unsaved models (default false).
        limit: Maximum number of models to return (default 50, max 500).
        offset: Number of models to skip, for paging past `limit` (default 0).
    """
    return await _client(ctx).list_models(
        include_unsaved=include_unsaved, limit=limit, offset=offset
    )


async def create_model(
    uploaded_file_id: int,
    date_column: str,
    kpi_column: str,
    channels: list[Channel],
    hierarchy_column: str = "",
    multiplier_column: str = "",
    control_columns: list[str] | None = None,
    total_media_effect: str = "Other",
    priors: list[dict] | None = None,
    trend: bool = False,
    seasonality: bool = False,
    likelihood: str = "normal",
    saturation_type: str = "tanh",
    transform_order: str = "adstock_first",
    link: str = "identity",
    channel_groups: list[dict] | None = None,
    control_reference: dict | None = None,
    name: str = "",
    currency: str = "",
    operating_margin: float | None = None,
    operating_margin_column: str = "",
    attribution: str = "",
    annual_discount_rate: float | None = None,
    sampler: dict | None = None,
    reporting_kernel: dict | None = None,
    control_priors: list[ControlPrior] | None = None,
    calibration: ModelCalibration | None = None,
    hierarchical: bool = False,
    pooling: str = "",
    trademark_channels: list[str] | None = None,
    variable_group_scopes: dict | None = None,
    ctx: Context[AppContext, Any] = None,
    *,
    intercept_prior: StrictFloat | None = None,
    intercept_lower: StrictFloat | None = None,
    intercept_upper: StrictFloat | None = None,
    seasonality_n: StrictInt | None = None,
    weekly_seasonality_n: StrictInt | None = None,
    seasonality_prior_scale: StrictFloat | None = None,
) -> APIResult:
    """Create and start fitting a new Bayesian Marketing Mix Model.

    This queues an async model fit and returns immediately with a model_hash.
    Use get_model_status to poll for progress until status is 'complete'.

    Priors are calculated automatically using smart defaults based on cost
    shares, industry benchmarks, and channel-type detection. You can
    override individual channels via the priors parameter.

    Args:
        uploaded_file_id: The file ID returned by upload_data.
        date_column: Name of the date column in the CSV.
        kpi_column: Name of the KPI/dependent variable column.
        channels: List of channel definitions, each with keys: name, activity_column, and optional
                  spend_column (omit spend_column or set it equal to activity_column when modeling
                  media directly in spend).
                  Example: [{"name": "TV", "activity_column": "tv_grps", "spend_column": "tv_spend"}]
        hierarchy_column: Optional name of the brand/segment column. Omit for single-series datasets;
                          standard single-brand models require 1 unique value when supplied, and
                          hierarchical=True requires at least 2 unique values.
        multiplier_column: Optional column to convert a volume KPI into revenue (for example unit
                           price; may reuse a column from control_columns). Omit when the KPI is
                           already revenue (defaults to unit multiplier 1.0).
        control_columns: Non-media control variable column names (e.g. ["price", "distribution"]).
        total_media_effect: Controls prior strength. Either an industry name for a benchmark
                           ("FMCG"=6%, "Retail"=9%, "TelCo"=30%, "Financial Services"=19%,
                           "E-Commerce"=22%, "Other"=12%) or a custom decimal like "0.15"
                           meaning "I believe all media drives 15% of my KPI". Default "Other".
        priors: Optional per-channel prior overrides. Each dict should have "channel" matching
                a channels[].name, plus any fields to override: distribution, mean, sd, lower,
                upper, transform, adstock_type, effect_period.
                For single-series distribution="halfnormal", supply a positive sd
                as the underlying Normal scale and omit mean. Hierarchical media
                use both mean and sd. Omitted fields keep their smart defaults.
                Adstock-kernel fields: half_life_lower/half_life_upper (carryover half-life
                bounds in periods — preferred over the legacy decay_lower/decay_upper),
                theta_mean/theta_sd (peak-lag prior, adstock_type="delayed" only),
                dual_weight_mean/dual_weight_sd (long-term/slow-component share prior,
                adstock_type="dual_geometric" only).
                SATURATION ANCHOR — state it ONCE, in exactly one of three
                mutually exclusive forms (two in one override -> 400 "state
                the saturation prior once"):
                (1) half_marginal_mean/half_marginal_sd — CANONICAL for
                saturation_type="generalized_log" (rejected on other
                families): the activity level where MARGINAL returns have
                halved, finite at every curvature (#632).
                sat_shape_mean MUST accompany the pair in the same override
                (#672) — the fold pairs your coefficient with the
                stated curvature, so omitting it is a 400, never a silent
                default.
                (2) half_saturation_mean/half_saturation_sd — the
                50%-of-maximum point in activity units, for the
                single-parameter families (tanh/michaelis_menten/
                negative_exponential). Do NOT use it for generalized_log
                near-log work: it overflows below sat_shape_mean 0.00097657
                and is rejected with a 400 — precisely the regime that
                family exists for.
                (3) alpha_sd + scalars — legacy internal coordinates,
                accepted for backward compat.
                Curvature (generalized_log only): sat_shape_mean/sat_shape_sd
                — small values are near-logarithmic, 1.0 is michaelis_menten.
                COEFFICIENT in a human coordinate (generalized_log only,
                #671): effect_at_avg_mean/effect_at_avg_sd — the
                effect share at the channel's AVERAGE activity, as FRACTIONS
                (mean in (0, 0.95], sd > 0; 0.2 means 20%). Folded
                server-side into mean/sd at the row's operating point with
                the same arithmetic as the dashboard. Requires sat_shape_mean
                in the same override; cannot be combined with mean/sd
                ("state the coefficient prior once") or with
                half_saturation_*. Stating half_marginal_* + effect_at_avg_*
                + sat_shape_mean together is the full (x*, E, k) triple —
                the recommended generalized_log elicitation, since only
                beta*k is identified and raw beta spans orders of magnitude.
                VERIFY what was applied via get_model's
                model_config.priors_resolved: rows carry the FOLDED
                mean/sd/scalars/alpha_sd, and overridden_fields lists the
                field names you sent.
                UNKNOWN KEYS ARE REJECTED with a 400 naming the field
                (#630); they used to be dropped silently, fitting a
                hybrid of the override and the smart defaults. Common misses:
                "beta"/"beta_mean" -> mean, "beta_sd" -> sd, "sat_shape" ->
                sat_shape_mean. "name" and "parameter" are rejected too — they
                identify the smart-prior row the override merges onto.
        trend: Enable dynamic baseline trend component.
        seasonality: Enable seasonal effects (default false). Simba detects the
                     observation frequency from date_column independently.
        seasonality_n: Annual Fourier pairs (default 2, range 0 to 25, up to 5
                       for monthly data). Use 0 to omit annual patterns in a single
                       series. Hierarchical seasonal models require at least 1.
        weekly_seasonality_n: Day-of-week Fourier pairs for daily data only.
                       Set seasonality=true and choose 1 to 7. Omit or set 0 to disable.
        seasonality_prior_scale: Positive Fourier coefficient scale. Defaults to
                       0.5 for link="log" and 10 for "identity".
        intercept_prior: Positive multiplier (default 1). With trend it sets the
                       baseline ceiling relative to the scaled KPI mean. Otherwise
                       it sets the intercept prior location and scale before truncation.
        intercept_lower: Lower bound on the scaled intercept (default 0).
                       Use a nonnegative value for link="log".
        intercept_upper: Upper bound (default 2). Keep it above intercept_lower.
                       Omit intercept settings and seasonality_prior_scale for
                       hierarchical models, which use fixed priors.
        likelihood: Likelihood function: "normal" (default), "lognormal", "logit",
                    "studentt", "poisson", or "negativebinomial". ("quantile"
                    is unavailable and rejected with HTTP 400.)
        saturation_type: Diminishing-returns curve family applied to media:
                         "tanh" (default), "michaelis_menten", "negative_exponential",
                         or "generalized_log" (two-parameter Box-Cox/power-log family
                         1 - (1+x/K)^(-shape); tune per channel via the
                         sat_shape_mean/sat_shape_sd prior fields).
        transform_order: "adstock_first" (default: carryover accumulates, then
                         saturates) or "saturation_first" (each period's spend
                         saturates, then the effect spreads over time through the
                         normalized adstock kernel).
        link: Model Form. "identity" (default) fits an additive model: components
              add on the outcome scale. "log" fits a multiplicative model:
              components add on the log scale and media effects are percentage
              lifts. Multiplicative models default to "aumann_shapley" (along
              with "shapley" and "proportional_normalized", these allocate the
              interaction across components and close exactly WITHOUT an Overlap
              column). Deprecated "removal_lift" remains accepted for legacy
              compatibility and adds an Overlap reconciliation column (see
              get_model_results).
        channel_groups: Optional adstock groups: [{"name": ..., "channels":
                        [...], "share_saturation": bool}]. Member channels tie
                        their carryover parameters (decay/theta/dual-weight —
                        plus saturation when share_saturation is true) to one
                        shared value, e.g. grouping channels into shared
                        "Long"/"Short" carryover classes. Members are
                        channels[].name values; each group needs >= 2 members;
                        groups must be disjoint; and tied members must have
                        identical adstock_type/effect_period/bound overrides
                        (the API rejects divergent groups at request time).
        control_reference: Control attribution reference points (#452),
                        multiplicative models (link="log") only: maps control
                        column names (plus optional "_default") to
                        "auto" | "absent" | "average" | "lowest" | "highest" —
                        which counterfactual "remove this control" means in
                        the contributions. "absent" measures against the
                        variable at zero (legacy behavior; honest only when
                        zero is observed). "average"/"lowest"/"highest"
                        reference the control at its observed mean/min/max —
                        use for controls that never approach zero (price
                        indices, distribution levels), where a zero
                        counterfactual produces unbounded contributions and a
                        negative Base. "auto" detects per control whether
                        zero is inside the observed data range. Example:
                        {"_default": "auto", "relative_price": "average",
                        "promo_flag": "absent"}. Omit entirely to keep every
                        control at "absent" (byte-identical legacy output).
                        Unknown control names/modes are rejected at request
                        time; any value other than "absent" requires
                        link="log". The fit reports the resolution in
                        model_config.control_references (see
                        get_model_results).
        name: Display name for the created model, honoured verbatim (#575).
              Falls back to a generated API_MMM_{brand}_{hash} string when
              omitted. Either way the model starts unsaved — invisible to
              list_models unless include_unsaved=true — until save_model
              files it into a project.
        currency: The model's money currency, as an uppercase code (GBP, USD,
              EUR, CAD, AUD, NZD, CHF, SGD, HKD, JPY, KWD, BHD or OMR). Leave
              empty when unknown: money then prints as bare numbers, and the
              owner can declare it later with rename_model, without a refit.
              Never guess one.
        operating_margin: Scalar operating margin as a decimal fraction in
              (0, 1], e.g. 0.18 = 18%. Mutually exclusive with
              operating_margin_column (the API 400s when both are given).
              Storing a margin unlocks the `financials` results section and
              lets run_optimizer(objective="profit") use it automatically
              instead of requiring forward_margin on every call.
        operating_margin_column: Name of a column in the uploaded CSV holding
              a per-date margin series. The column may be uniformly in
              fractions (0, 1] OR uniformly in percentages (1, 100] — the
              API detects the unit and normalizes percentages; mixed units
              are rejected. Same unlocks as operating_margin; the column
              must exist in the uploaded file. CAUTION: the API reads the
              margin keys from the request root; placing a margin key inside
              config is rejected with HTTP 400 naming the unknown config key.
        attribution: Attribution convention for the contribution decomposition,
              resolved at fit time: "aumann_shapley" (default for multiplicative
              link="log" models on both the dashboard and the API; closes
              exactly WITHOUT an Overlap column), "shapley",
              "proportional_normalized", or deprecated "removal_lift"
              (one-at-a-time removal, which emits an Overlap reconciliation
              column; kept for legacy compatibility). Any value other than
              "removal_lift" requires link="log" (the API rejects it on additive
              models). The non-removal conventions allocate the interaction
              across all non-base components (media, controls, seasonality, and
              events) and close exactly WITHOUT an Overlap column.
        annual_discount_rate: Annual discount rate (decimal >= 0, e.g. 0.08)
              used by the display-time financial bridge and cohort ledger PV
              discounting. Display-time only — does not change the fit.
        sampler: MCMC sampler overrides, e.g. {"n_samples": 2000,
              "tune": 1500, "chains": 4, "cores": 2, "target_accept": 0.95}.
              STRICTLY validated: unknown keys inside sampler are rejected
              with a 400 naming the field; cores must be 1-8. Only the keys
              you send are overridden.
        reporting_kernel: Reporting-kernel class override (#450) for
              the cohort_ledger section's forward allocation. Shape:
              {"classes": {...}, "channel_classes": {...}} — ONLY those two
              top-level keys are accepted (anything else, e.g. "mode", 400s
              with the unknown key named). channel_classes names channels by
              channels[].name or activity_column, validated at request time.
              Affects only how the cohort_ledger allocates effects over the
              horizon — not the fit, and not the contributions /
              channel_summary decompositions. (The related "complete" /
              "in_window" choice is a separate cohort_horizon QUERY parameter
              on the results endpoint, not part of this config.)

    control_priors: Optional root-level control slope overrides. Each entry names
        a selected control_columns column with "control", plus transform
        (N, DM, STA, DDM, LOG), distribution (normal, inversegamma,
        truncatednormal, halfnormal), mean/sd/lower/upper as applicable.
        LOG is log(x/mean(x)); STA divides by sample sd without centering.
        Priors are in transformed units; changing transform does not convert
        coefficients. Nonempty overrides require backend capability version 1;
        unsupported or unavailable checks stop before creating a model.

    calibration: Optional lift-test calibration: likelihood observations the
        fit must respect. Either {"tests": [{"test_id": ..., "version"?,
        "channel"?, "confirm_kpi"?}]} (recorded tests from
        list_incrementality_tests, each derived against THIS model's data),
        or {"units":
        "revenue" | "response", "observations": [{channel, x, delta_x,
        delta_y, sigma}]} for rows you derived yourself. If any test can't
        calibrate this model, nothing is created: the error has
        code "calibration_refused" and `tests` gives each test's reason.
        Preview a test's row with get_incrementality_test(model_hash=...).
        The derived rows calibrate this fit only; the model does not keep a
        link to the tests. To keep that lineage (the test then lists the
        model under used_by and can't be deleted), build through a study
        recipe or a recipe draft that references the tests.

    hierarchical: Set True to fit one pooled native hierarchical MMM across
        multiple groups in hierarchy_column (requires at least 2 unique values;
        leave False for standard single-brand models). Hierarchical models
        support channel_groups (shared carryover and optional shared
        saturation, with homogeneous priors within a shared group), direct
        calibration.observations (optional group per row, or blank/"all" for
        national aggregate lift tests; automatic derivation from recorded tests
        via calibration.tests remains single-brand only), and
        variable_group_scopes. Multiplicative (link="log") hierarchical fits
        support the same attribution conventions as single-brand models
        (defaulting to "aumann_shapley") and decompose controls, Seasonality,
        and Event Effect out of Base.
    pooling: Cross-group pooling mode for hierarchical models: "hierarchical"
        (partial pooling, default), "tied" (shared parameters across groups),
        or "none" (unpooled per group). Only valid when hierarchical=True
        (rejected with HTTP 400 otherwise).
    trademark_channels: Optional list of shared corporate/trademark channel
        names (matching channels[].name or activity_column) for hierarchical
        models where one shared spend series lifts every group; at least one
        non-trademark media channel must remain. Only valid when
        hierarchical=True (rejected with HTTP 400 otherwise).
    variable_group_scopes: Optional per-variable group scoping map for
        hierarchical models ({column: {mode: "all" | "include" |
        "allocate_national", groups?: [...]}}). National allocation splits
        values across active groups using fixed training-period KPI shares.
        Only valid when hierarchical=True (rejected with HTTP 400 otherwise).

    Returns the model_hash for status polling.
    """
    normalized_channels = [
        (
            {**ch, "spend_column": ch["activity_column"]}
            if isinstance(ch, dict)
            and ch.get("activity_column")
            and not str(ch.get("spend_column") or "").strip()
            else ch
        )
        for ch in channels
    ]
    payload: dict = {
        "data_source": {"uploaded_file_id": uploaded_file_id},
        "date_column": date_column,
        "kpi_column": kpi_column,
        "channels": normalized_channels,
        "control_columns": control_columns or [],
        "total_media_effect": total_media_effect,
        "config": {
            "trend": trend,
            "seasonality": seasonality,
            "likelihood": likelihood,
        },
    }
    if hierarchy_column.strip():
        payload["hierarchy_column"] = hierarchy_column.strip()
    # An omitted option leaves the API default in place. Zero is an explicit choice.
    for key, value in (
        ("intercept_prior", intercept_prior),
        ("intercept_lower", intercept_lower),
        ("intercept_upper", intercept_upper),
        ("seasonality_n", seasonality_n),
        ("weekly_seasonality_n", weekly_seasonality_n),
        ("seasonality_prior_scale", seasonality_prior_scale),
    ):
        if value is not None:
            payload["config"][key] = value
    # Non-default architecture options only (keeps default payloads
    # byte-identical to pre-0.2 versions).
    if saturation_type != "tanh":
        payload["config"]["saturation_type"] = saturation_type
    if transform_order != "adstock_first":
        payload["config"]["transform_order"] = transform_order
    if link != "identity":
        payload["config"]["link"] = link
    if channel_groups:
        payload["config"]["channel_groups"] = channel_groups
    if control_reference:
        payload["config"]["control_reference"] = control_reference
    if attribution:
        payload["config"]["attribution"] = attribution
    if annual_discount_rate is not None:
        payload["config"]["annual_discount_rate"] = annual_discount_rate
    if sampler:
        payload["config"]["sampler"] = sampler
    if reporting_kernel:
        payload["config"]["reporting_kernel"] = reporting_kernel
    if currency:
        payload["config"]["currency"] = currency
    norm_pooling = pooling.strip().lower() if pooling else ""
    if norm_pooling:
        if norm_pooling not in ("hierarchical", "tied", "none"):
            return api_error(
                400,
                {
                    "constraint": "pooling",
                    "error": (
                        f"Unsupported pooling '{pooling}'. Choose one of "
                        "'hierarchical', 'tied', or 'none'."
                    ),
                },
            )
        payload["config"]["pooling"] = norm_pooling
    if hierarchical:
        payload["config"]["hierarchical"] = True
    if trademark_channels:
        payload["config"]["trademark_channels"] = trademark_channels
    if variable_group_scopes:
        payload["config"]["variable_group_scopes"] = variable_group_scopes
    if multiplier_column:
        payload["multiplier_column"] = multiplier_column
    if priors:
        payload["priors"] = priors
    if name:
        payload["name"] = name
    # Margin keys are TOP-LEVEL request fields, not config: the API reads them
    # from the request root and rejects unknown keys inside config (#26).
    if operating_margin is not None:
        payload["operating_margin"] = operating_margin
    if operating_margin_column:
        payload["operating_margin_column"] = operating_margin_column
    if calibration:
        payload["calibration"] = calibration

    client = _client(ctx)
    if control_priors:
        schema = await client.get_schema()
        capabilities = (
            schema.get("x-simba-model-capabilities") if isinstance(schema, dict) else None
        )
        feature = capabilities.get("control_priors") if isinstance(capabilities, dict) else None
        version = feature.get("version") if isinstance(feature, dict) else None
        transforms = feature.get("transforms") if isinstance(feature, dict) else None
        if (
            type(version) is not int
            or version < 1
            or not isinstance(transforms, list)
            or not all(t in transforms for t in ("N", "DM", "STA", "DDM", "LOG"))
        ):
            raise ToolError(
                "Backend does not advertise control_priors version 1 support; model was not created."
            )
        payload["control_priors"] = control_priors
    return await client.create_model(payload)


async def create_var_model(
    uploaded_file_id: int,
    date_column: str,
    endogenous_vars: list[str],
    exogenous_vars: list[str] | None = None,
    lags: int = 1,
    forecast_horizon: int = 12,
    base_variable: str | None = None,
    equity_variables: list[str] | None = None,
    lre_horizon: int | None = None,
    lre_ci: float | None = None,
    var_priors: dict | None = None,
    name: str = "",
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Create and start fitting a long-term (VAR) model (#569).

    VAR models capture the joint dynamics of several series (e.g. sales and
    brand-equity metrics) and produce the long-run elasticity bridge behind
    the MMM's `long_run_rollup` results section. Fit one, then link it to an
    MMM with link_var_model.

    Args:
        uploaded_file_id: Dataset id from upload_data (must contain every
            named column).
        date_column: Date column name. Cannot also be a series.
        endogenous_vars: At least two column names — the jointly-modeled
            series.
        exogenous_vars: Optional outside drivers; must not overlap the
            endogenous set.
        lags: VAR order (>= 1). The dataset needs at least lags + 10 rows
            with no missing values across the modeled columns.
        forecast_horizon: Periods forecast for diagnostics (default 12).
        base_variable: The outcome series (must be endogenous) long-run
            multipliers are measured against. Required for long-run effects.
        equity_variables: Endogenous columns (excluding the base) whose
            long-run IRF multipliers are estimated. Required for long-run
            effects.
        lre_horizon: Long-run effects horizon in periods (default 156).
        lre_ci: Credible-interval mass for the effects table, in (0, 1).
        var_priors: Advanced prior overrides (lag_coefs / alpha / coefs /
            noise_chol); unknown keys are rejected.
        name: Display name for the created model, honoured verbatim (#575).
            Falls back to a generated API_VAR_* string when omitted.

    Returns 202-style payload with model_hash; poll get_model_status.
    """
    config: dict = {
        "endogenous_vars": endogenous_vars,
        "lags": lags,
        "forecast_horizon": forecast_horizon,
    }
    if exogenous_vars:
        config["exogenous_vars"] = exogenous_vars
    if base_variable:
        config["base_variable"] = base_variable
    if equity_variables:
        config["equity_variables"] = equity_variables
    if lre_horizon is not None:
        config["lre_horizon"] = lre_horizon
    if lre_ci is not None:
        config["lre_ci"] = lre_ci
    if var_priors:
        config["var_priors"] = var_priors

    payload = {
        "model_type": "var",
        "data_source": {"uploaded_file_id": uploaded_file_id},
        "date_column": date_column,
        "config": config,
    }
    if name:
        payload["name"] = name
    return await _client(ctx).create_model(payload)


async def link_var_model(
    model_hash: str,
    var_model_hash: str,
    channel_map: dict[str, list[str]] | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Link a completed VAR model to an MMM (#569).

    After linking, the MMM's get_model_results `long_run_rollup` section
    joins the VAR's long-run elasticities with the MMM's short-term revenue.
    A VAR links to at most one MMM at a time — the error names the current
    owner if it is already linked elsewhere.

    The join is by exact name unless channel_map declares which MMM channels
    each VAR exogenous series stands for (#682) — required whenever
    the VAR is fitted on group spends (e.g. four spend groups) while the MMM
    is tactic-level. Each group's elasticity is allocated across its member
    channels pro-rata by KPI short-term contribution, so the group's long-run
    effect is counted exactly once. Validation is strict: keys must be VAR
    exogenous series, values must be channel names of the (completed) MMM,
    and no channel may belong to two groups. The map belongs to the link:
    every link replaces it (omitting channel_map clears any stored map) and
    unlink clears it.

    Args:
        model_hash: The MMM to attach the long-run view to.
        var_model_hash: The VAR model (from create_var_model).
        channel_map: Optional {var_exogenous_series: [mmm_channel, ...]}
            mapping for group-level VARs.
    """
    return await _client(ctx).link_var_model(model_hash, var_model_hash, channel_map)


async def unlink_var_model(
    model_hash: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Remove an MMM's VAR link (#569). Idempotent."""
    return await _client(ctx).unlink_var_model(model_hash)


async def set_contribution_groups(
    model_hash: str,
    contribution_groups: list[dict],
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Persist the driver groupings the dashboard contributions view renders
    (#436) — configure grouping once and every viewer sees it.

    Each group: {"name": str, "drivers": [column names], "color": "#hex"?,
    "baseAdjustments": {driver: "min"|"max"|"none"}?}. Driver names are
    validated against the model's media/control/halo/trademark factors
    (400 with a did-you-mean hint on typos); each driver may belong to at
    most one group; baseAdjustments must reference the group's own drivers.
    The special "_channel_color_overrides" pseudo-group carries a
    channelColors map instead of drivers.

    NOTE: this is the CONTRIBUTIONS-VIEW grouping. create_model's
    channel_groups is the unrelated adstock parameter-sharing feature —
    do not confuse them.
    """
    return await _client(ctx).put_contribution_groups(model_hash, contribution_groups)


async def get_contribution_groups(
    model_hash: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Read the stored contribution groups for a model (#436).
    Legacy dashboard-saved configs are served verbatim."""
    return await _client(ctx).get_contribution_groups(model_hash)


async def rename_model(
    model_hash: str,
    name: str = "",
    currency: str = "",
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Rename a model and/or declare its money currency. Pass name, currency or both.

    The model's saved/unsaved state is untouched (use save_model to file it
    into a project). The name is HTML-sanitized server-side and must be
    non-empty.

    The currency labels the model's spend and money outcomes everywhere
    (results, optimizer and scenario runs, PDFs). It changes nothing fitted,
    so there is no refit. Only the model's owner may set it, and only on a
    completed model. Refused (409) for a model that is study evidence (change
    it in a revision of the recipe), for one whose campaign curves were built
    in another currency, and for one with old-format settings. Never guess a
    currency: use the one the user or the data states.

    Args:
        model_hash: Hash of the model.
        name: New display name; leave empty to keep the current one.
        currency: Uppercase code: GBP, USD, EUR, CAD, AUD, NZD, CHF, SGD,
                  HKD, JPY, KWD, BHD or OMR. Leave empty to keep the current one.
    """
    return await _client(ctx).rename_model(model_hash, name=name or None, currency=currency or None)


async def save_model(
    model_hash: str,
    name: str,
    project_id: int | None = None,
    replace_model_hash: str | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Save a model into a project under a display name.

    API-created models start unsaved and are invisible to list_models
    (without include_unsaved=true). Saving files them into a project so
    they appear in the default listing and the dashboard's Saved Models.

    Enforces the same plan limits as the dashboard: paid plans allow up to
    3 projects and 10 saved models per project (30 total), Enterprise / Custom
    plans are configurable or unlimited, and Free Trial allows 1 project and
    1 saved model beside the synthetic sample. At the cap, the API returns a
    400 with error_type "project_model_limit" or "saved_limit". Pass
    replace_model_hash to atomically overwrite an existing saved model you own
    in the target project (moving the replaced model back to unsaved without
    deleting it). Re-saving an already-saved model in the same project renames
    it without consuming a new slot.

    Args:
        model_hash: Hash of the model to save.
        name: Display name to save under (non-empty).
        project_id: Optional target project ID; must be a project you own
            or one shared with a team you belong to. Discover ids with
            list_projects; create a folder with create_project. Defaults
            to your default project.
        replace_model_hash: Optional hash of an existing saved model you own
            in the target project to atomically replace (unsaves the replaced
            model and saves this one into its slot, even at the project or
            account cap). Models retained as study evidence cannot be replaced.
    """
    return await _client(ctx).save_model(
        model_hash,
        name,
        project_id=project_id,
        replace_model_hash=replace_model_hash,
    )


async def unsave_model(
    model_hash: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Release a model's saved slot without deleting anything, the inverse
    of save_model (#673).

    Use this for cap management when a project or account is at its saved-model
    limit (or pass replace_model_hash directly to save_model to overwrite in
    one step). The model reverts to the state API-created models start in
    (unsaved, no project; the name is kept): it leaves the default listing and
    the dashboard's Saved Models but stays fully addressable by hash
    (fetchable, renameable, exportable, re-saveable, and visible via
    list_models with include_unsaved=true). Idempotent: unsaving an unsaved
    model returns success with freed_project_id null. delete_model remains
    failed-only.

    Two caveats: the UNSAVED pool is auto-pruned by dashboard model creation
    (at 10+ unsaved models the oldest is hard-deleted, artifacts included),
    so re-save anything worth keeping rather than parking it unsaved
    long-term; and unsaving a shared model hides it from every recipient
    until it is saved again.

    Args:
        model_hash: Hash of the model whose slot to release.

    Returns: {model_hash, is_saved: false, freed_project_id}.
    """
    return await _client(ctx).unsave_model(model_hash)


async def get_model(
    model_hash: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Get a model's metadata and configuration echo; works for EVERY status,
    including failed and time-exceeded models (unlike get_model_results, which needs 'complete').

    Use this to inspect what a model was configured with, why a model, optimizer,
    or scenario run failed, or where it lives. Returns: id, model_hash, name,
    status, model_type ("mmm"/"var"), hierarchy_value, periodicity, is_saved,
    project_id/name, linked_var_model_hash, created_at/completed_at, error (the
    failure message, non-null when status is "failed" or "time exceeded"),
    optimizer_status, optimizer_error (non-null when the latest optimization
    failed), scenario_error (non-null when the latest scenario prediction
    failed), and model_config (the create-time configuration echo: data_source,
    columns, channels, priors as resolved, and the config flags).

    NOTE: the echo omits a few accepted create_model inputs
    (operating_margin, annual_discount_rate, reporting_kernel) — absence
    there does not mean they weren't applied; check the financials results
    section for the stored margin.

    Args:
        model_hash: The model hash (any status).
    """
    return await _client(ctx).get_model(model_hash)


async def delete_model(
    model_hash: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """PERMANENTLY DELETE a FAILED model. Destructive and irreversible.

    Only models with status "failed" can be deleted over the API — any other
    status returns a 409 with the model's current status (delete is for
    cleaning up failed fits, not curating good ones). Deleting also unlinks
    any MMMs that pointed at it as their VAR model and removes stored
    artifacts. On success returns {"deleted_model_hash": ..., "status":
    "deleted"}.

    Check first with get_model or get_model_status if unsure of the status.

    Args:
        model_hash: Hash of the FAILED model to delete permanently.
    """
    return await _client(ctx).delete_model(model_hash)


async def get_model_status(
    model_hash: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Check the fitting progress and latest failure details of a model.

    Returns status (pending/under way/complete/failed/time exceeded), progress
    percentage, estimated time remaining, timestamps, error (non-null when
    status is "failed" or "time exceeded"), optimizer_status, optimizer_error
    (non-null when the latest optimization failed), and scenario_error (non-null
    when the latest scenario prediction failed). When supported by the backend,
    fit_liveness reports heartbeat age and the configured stall threshold in
    seconds, with last_heartbeat_at as Unix seconds. seconds_until_stall_threshold
    is time to the stale-heartbeat threshold, not fit ETA or an exact kill time.
    stall_threshold_exceeded does not change the model status. If fit_liveness
    is absent or available is false, liveness is unknown: do not infer a healthy
    or stalled fit. Reasons include heartbeat_unavailable and not_fitting.
    Continue polling with backoff; do not automatically restart a fit.

    Args:
        model_hash: The model hash returned by create_model or list_models.
    """
    return await _client(ctx).get_model_status(model_hash)
