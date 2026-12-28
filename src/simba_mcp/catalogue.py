"""Optional model-facing wording; handlers, schemas and effects keep their existing owners."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Description:
    text: str
    domain: str
    topic: str


# Deliberately curate the largest descriptions first. All other tools retain their
# full descriptions; no automatic truncation or second schema/effect registry.
COMPACT = {
    "create_model": Description(
        """Create and queue a Bayesian MMM fit; returns model_hash immediately. This writes
state and can consume fitting resources. Poll get_model_status with backoff; inspect
get_model on failure. Reconcile an uncertain submission before repeating a write.

Required: uploaded_file_id, date_column, kpi_column,
channels=[{name, activity_column, spend_column?}]. Use exact dataset columns.
Omit spend_column (or match activity_column) for spend-based media. Optional
hierarchy_column (omit for single-series datasets; >= 2 unique values required
when hierarchical=true). The standard maximum is 300 distinct groups per model.
Enterprise may agree a different limit. Filter or combine groups if over the limit.
For hierarchical panels set hierarchical=true, optional
pooling (hierarchical, tied, or none), and optional trademark_channels for shared
corporate spend.
For new data validate get_data_schema first. Supply requested settings explicitly;
never drop unsupported settings to make a fit succeed. Unspecified priors use smart
defaults based on configured assumptions, not independent scientific evidence.
Pass currency only when the user or the data states it; never guess one.

Simba detects frequency from dates. Set seasonality=true to fit annual pairs
(seasonality_n, default 2, max 25 or 5 monthly). For daily data only, add
weekly_seasonality_n (1 to 7) for weekday effects. Zero omits a cycle.
Hierarchical seasonal fits need annual pairs. Omit intercept_prior,
intercept_lower, intercept_upper and seasonality_prior_scale for hierarchical fits.
For a single-series Half-Normal prior use distribution="halfnormal" and positive sd.

sampler uses n_samples (posterior samples), tune (tuning iterations) and chains;
draws is not a supported key. Media priors are a list of overrides, for example
[{"channel": "Search", "mean": 0.2, "sd": 0.1}] for the coefficient prior.
Media priors identify channels[].name via channel. Supply only overrides. Unknown
prior/sampler keys reject. Carryover types: geometric, delayed, dual_geometric.
half_life_lower/upper are periods; theta_* only applies to delayed, dual_weight_*
only to dual_geometric. Inspect accepted_not_used for inert parameters.
Choose one saturation anchor: half_saturation_mean/sd in activity units, legacy
alpha_sd/scalars, or half_marginal_mean/sd for generalized_log. For generalized_log,
half_marginal_* and effect_at_avg_* require sat_shape_mean in the same override.
effect_at_avg_mean is a fraction in (0, 0.95], sd > 0; do not combine with raw
mean/sd or half_saturation_*. Check get_model model_config.priors_resolved and
overridden_fields after creation. Read priors/conventions guidance before advanced
overrides; read mmm/tool-reference for the complete parameter contract.

link=log selects multiplicative modeling (defaults to aumann_shapley); non-removal_lift
attribution requires log. Overlap under deprecated removal_lift is a reconciliation term, not a channel. For profit,
operating_margin (fraction) or operating_margin_column belongs at the request root,
not inside config. multiplier_column converts a volume KPI to revenue (may reuse a
column from control_columns; omit for direct-revenue KPIs, defaulting to 1.0).
control_columns selects exact controls; control_priors names control, not channel.
Explicit control overrides require advertised support, enforced by this tool; use
priors/conventions for transform units and family fields. Preserve requested settings.

calibration.tests references recorded incrementality test IDs. Refused calibration
creates nothing; inspect reasons and do not claim absent evidence is validated.
Saved training/prediction windows and diagnostics must support subsequent claims;
fit completion alone is not convergence, holdout validation or human acceptance.
Models begin unsaved; use save_model to file a completed model into a project.
Full guidance: get_workflow_guidance(topic=mmm, section=tool-reference).""",
        "models",
        "mmm",
    ),
    "get_model_results": Description(
        """Read selected results from a completed model. Request sections as a comma-separated
string; use channels, max_grid_points and max_response_bytes to bound output.
The byte cap is checked after backend download, not a transport download limit.
Existing-result questions need no mandatory capability/schema discovery. A missing
artifact is unavailable evidence, not zero or a passing diagnostic.

To interpret Response Curves use sections="mroi_summary,saturation,decay_summary"
in one read. Keep the requested group. Opt-in decay_summary retains all channels.
Use its interval label (standard central 90% interval, hierarchical 94% HDI).
Keep the mROI 94% HDI separate.
Default to mroi_mean throughout, or labeled medians if any mean is missing.
Judge fitted revenue by unrounded bounds, not point estimates. Only mroi_hdi_3 > 1
clears 1. Only mroi_hdi_97 < 1 is below. Touching or crossing 1 is inconclusive.
With missing bounds or a prior preview, leave the decision unavailable.
Show enough digits to preserve close calls. grid.max_spend_factor_basis can identify peak
observed spend per channel. Never scale current spend by that factor. Check
carryover_basis before interpreting lags. summed_adstock_lags includes carryover
already. Do not add a carryover premium or infer profitable headroom from saturation.
If too large, split by section. Use show_response_curves only to display a chart.
Use marginal_curves for specific points or target crossings. Avoid extrapolation.
For a log link the curve excludes the channel from its reference level and
the headline does not. A curve crossing need not be a headline crossing.
For synthetic_demo only, compare illustrative hdi_3% and hdi_97% bounds to 1.
Do not claim posterior certainty or infer missing saturation or decay.

For channel identity use channel_summary or channel_map: result keys are exact, case-sensitive
ACTIVITY-COLUMN names, not channels[].name. Use these keys in optimiser/scenario
inputs. contributions is KPI units; coefficients is per-period revenue space;
channel_summary provides aggregated revenue/spend/ROI. Never equate largest
contribution with highest ROI. posterior and posterior_transforms use 94% HDIs
(hdi_3%/hdi_97%); actual_vs_model has its own 50%/95% bands. model_stats gives fit
diagnostics; r_hat covers all posterior variables, including transforms. Interpret
against the declared policy; missing diagnostics do not establish convergence.

start/end are inclusive ISO dates. granularity windows per-period sections and
recomputes channel_summary: ROI is summed revenue / summed spend, not averaged ROI.
Never sum mROI; read meta.aggregation. Contribution/coefficient dates are epoch
milliseconds. Overlap only occurs for log + deprecated removal_lift: it is reconciliation,
never a channel to rank, share or optimize. Its absence does not imply additive form.

sections_available is authoritative. response_curves/decay_curves/marginal_curves
describe fitted responses; mroi_summary is marginal ROI at current spend, with
optional means/conventions. mroi_periods and prediction_window are opt-in sections.
Serving prediction_window for a study-linked model appends an access-audit event;
it does not certify an untouched holdout. Channel/grid filters do not alter it.
financials is absent for marginless models; operating_margin_series is a date-keyed
dict. long_run_rollup requires an available saved artifact. A missing
VAR link is not a zero long-term effect; check rollup coverage and channel mapping.
model_config reports effective inputs and priors_resolved, including accepted_not_used.
For hierarchical models, read the hierarchical section for group names and pooling
summaries, and pass group="<name>" to slice results for a single group.
On refusal follow the structured next action, narrow deliberately rather than
silently losing evidence. Full section/filter/export semantics:
get_workflow_guidance(topic=results, section=tool-reference).""",
        "results",
        "results",
    ),
    "run_optimizer": Description(
        """Queue budget optimization on a completed model and return run_id. This writes
state; confirm the objective and constraints first. Poll get_optimizer_results
with that run_id and backoff, not the mutable model-level latest result. Reconcile
uncertain writes through run history before resubmitting.

Use exact ACTIVITY-COLUMN channel keys from channel_summary/get_scenario_template,
not display names. total_budget is currency; bounds are percentages (0-100) of
that total, not money. Leave currency out to use the model's declared one; a
different code is refused, and nothing converts between currencies.
bounds, laydown_weights and period_cpm must name the same channels. bounds maps each channel to {"lower": 20, "upper": 100}, not an array.
Each laydown/CPM value is an array of length num_periods; CPMs are positive.
gamma controls uncertainty aversion: zero maximizes expected return.
objective=revenue is default; profit needs a stored operating margin or
forward_margin (scalar fraction). target_revenue finds the minimum budget in
[min_budget, total_budget] achieving revenue >= target_value; target_roi finds
the maximum budget keeping blended ROI >= target_value. period_multiplier is a
num_periods array converting KPI to revenue. Preserve requested settings on refusal.

optimizer_engine=slsqp is default; marginal supports water-filling with SLSQP
fallback. sigma_penalty defaults to std. group_bounds uses disjoint feasible
channel sets with percentage lower/upper, forces slsqp, and a binding group's
channels need not share the unconstrained global marginal.
include_historical_effect and enable_warm_start default true.

Revenue/ROI are solver decision values; OptimizedEvalRevenue/ROI and
HistoricalRevenue/ROI are fitted-convention comparisons. For profit the decision
values use the profit basis. ObjectiveMarginal differs from posterior
MroiAtOptimized. Report the basis and constraints; output is not approval to spend.
Full parameter and interpretation contract:
get_workflow_guidance(topic=optimiser, section=tool-reference).""",
        "scenarios",
        "optimiser",
    ),
}


def description_for(handler: Callable, mode: str) -> str | None:
    if mode not in ("legacy", "compact"):
        raise ValueError("Tool description mode must be legacy or compact")
    entry = COMPACT.get(handler.__name__)
    return entry.text if mode == "compact" and entry else None
