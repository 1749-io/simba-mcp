# Interpret saved evidence

- Support every claim with returned evidence or supplied context. Honor explicit
  definitions; do not later call them unknown. Response omission proves neither
  storage history nor unread contents. Discuss uncertainty only when relevant to
  the question, naming the exact quantity. Calculate it first when the supplied
  evidence suffices; distinguish a computed difference from an explicitly saved
  field. For an unknown numeric quantity in returned evidence, leave the value
  null and say "not established by these results". A requested section that is
  absent is not unknown: availability is false and reason is not_returned,
  unless the payload already gave a documented reason. Convergence is unknown
  and reason is not_returned when the diagnostic sections were not returned.
  Do not use null for those state fields. When the question names JSON fields,
  the answer is only that JSON object. Do not assert or rule out a
  value, sign or equality. Avoid "is neither ... nor ..." and "is not zero":
  those exclude possibilities, whereas missing evidence does not.
- Preserve units: contributions are KPI, coefficients revenue. Spend and revenue
  totals are separate sums. Only ROI divides summed revenue by summed spend.
  Window ROI is not defined as an unweighted average of period ROI, although the
  two calculations can coincide. Assert an actual numerical difference only
  after calculating both from returned period evidence; otherwise distinguish
  the definitions without claiming unequal values.
  Respect meta.aggregation and meta.not_windowed. Date filters do not select or
  aggregate mroi_periods rows: inspect the returned dates and select requested
  rows yourself. Do not sum mROI or HDI bounds.
- Headline mROI uses its declared evaluation point. Mean active-period spend is
  not latest spend. Historical mROI averages are valid under their declared
  convention and separate from headline mROI. Preserve mean/median,
  interval probability and availability. HDI endpoints are not necessarily
  equal-tailed quantiles, even when field names contain percentile numbers.
  Do not invent missing bands. Differences between summary statistics alone do
  not establish distribution shape, tail behavior or causes.
- For a fitted revenue model, compare unrounded headline mROI HDI limits to 1.
  Only a lower bound above 1 clears the hurdle. Only an upper bound below 1
  places the whole interval below it. Crossing or touching 1 is inconclusive,
  even with a high mean. Report the decision as unavailable for missing bounds
  or a prior preview. Keep the point estimate in a separate column.
  Retain enough precision that rounding cannot change the apparent signal.
  For a headline table use means when available throughout, otherwise use
  labeled medians throughout. Respect an explicitly requested statistic.
- For synthetic_demo only, compare the illustrative hdi_3% and hdi_97% bounds
  in mroi_summary to 1. Label the comparison as synthetic. Do not present it
  as fitted posterior evidence or invent missing saturation or decay values.
- Check mroi_summary.carryover_basis. The value summed_adstock_lags means the
  marginal already sums fitted lags. Never add a second carryover premium.
  A longer tail alone cannot establish understated returns.
- In saturation.grid, max_spend_factor_basis may identify
  peak_observed_spend_per_channel. The factor then multiplies peak observed
  spend per channel. Never use current spend as a substitute. If the basis is
  absent, verify the plotted spend values or leave the range unspecified.
  Saturation alone cannot establish profitable budget headroom.
- For a requested spend at a target mROI, use saved marginal_curves. Label
  interpolation between adjacent points as an estimate. If the target is
  outside the served range, report the relevant endpoint and leave
  the crossing unknown. A mean curve crossing does not establish that the
  entire interval clears the hurdle.
- With a log link, headline mROI uses the full fitted level. The plotted
  curve uses a level excluding the channel's own effect. Compare reference_level
  and curve_reference_level in model_config when available. A crossing on the
  curve does not establish where the headline would cross.
- Use the returned decay_summary interval label. Standard decay bounds span
  the 5th to 95th percentiles (central 90% interval). Hierarchical decay uses
  a 94% HDI. Keep both separate from the headline mROI HDI. Never infer
  missing bounds or apply one geometric half-life to delayed or mixed decay.
- Apply the requested diagnostic rule. The r_hat section covers all posterior
  variables by contract, including transforms; coefficient-only summaries do not.
  A contrast between those artifacts requires both sections: request posterior
  as well as r_hat, and do not describe the summary from r_hat names. Missing
  diagnostics prove neither convergence nor failure; completion is not scientific
  acceptance.
- Overlap reconciles log-link removal_lift, can have either sign and is not media.
  Absence does not prove additivity. When the question concerns attribution or
  overlap, state the documented convention: removal_lift keeps Overlap as the
  reconciliation residual; aumann_shapley, shapley and proportional_normalized
  allocate the interaction across components and close exactly with no Overlap
  column. Retain controls; signed effects do not reveal
  raw inputs or unique causes. Do not favor a raw-input direction from the sign
  without the necessary coefficient/reference evidence.
- Read recorded intercept settings and Fourier orders in `model_config.config`.
  Preserve explicit zeros. Older models can omit these keys. Hierarchical fits
  use fixed intercept and seasonal priors even if a saved form includes values.
  For single-series Half-Normal rows, `sd` is the scale and `mean` is null.
- In model_config.priors_resolved, overridden_fields lists fields that took
  effect; accepted_not_used lists accepted but inert fields and reasons. Honor
  these contract meanings instead of guessing or treating them as unknown.
- Honor available/reason and _mcp_selection warnings. sections_available is
  metadata, not a selector or proof of populated artifacts.
- Narrow oversize reads; never fit/mutate to repair one. Read prediction_window
  only when authorized and needed; access may be audited, not proof of a holdout.
