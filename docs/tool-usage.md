# Use Simba MCP tools

The [generated tool reference](tools.md) describes tool names, inputs and whether
each tool reads or writes. The [workflow instructions](workflow-guidance.md)
cover task-specific steps and examples. For connection errors, see [developer setup](setup.md#connection-errors).

## Check backend support

Use `get_backend_capabilities` for the connected backend's model families,
transforms, priors and workflows. Treat a missing capability as unknown.
Tool annotations describe expected behavior. The backend applies permissions.

## Models are identified by `model_hash`

All model endpoints use the string `model_hash` (e.g. `"f835671a25"`) returned by `create_model` and `list_models`.

## Data upload requirements

- Upload a **CSV**. Maximum **10 MB** (API-enforced).
- Row minimum: check `x-simba-constraints.min_rows` in `get_data_schema`; the upload response's `warnings` field is authoritative. The existing guidance recommends 104 or more weekly rows.
- Media columns: `{channel}_activity` and `{channel}_spend` per channel.
- Use `0` for inactive periods, not blank or NA.
- Large file? Pass `csv_path` (a local file path) instead of `csv_content`. The server reads it directly instead of the CSV going through the conversation. Local (stdio) servers only; disabled on HTTP/SSE deployments unless `SIMBA_MCP_ALLOW_LOCAL_FILES=1`.

## Channel names are exact-match

Model results are keyed by the channel's **activity column** name (e.g. `"search_activity"`, `"TV_impressions"`), **not** by the `channels[].name` you passed to `create_model`. Keys can contain spaces and matching is **case-sensitive and space-sensitive**. The optimizer and scenario tools use them as dictionary keys.

If you need the exact channel keys for a budget or scenario run, request
`get_model_results` with `sections="channel_summary"` and use those keys verbatim.

## Results sections

`get_model_results` serves these sections (request only what you need via `sections=`):
`channel_summary`, `contributions` (KPI/unit space, with no multiplier applied), `coefficients` (per-period per-channel **revenue** table), `params`, `decay_curves`, `response_curves`, `marginal_curves`, `saturation`, `mroi_summary` (marginal ROI at current spend with 94% HDI; post-#591 fits add the `allperiods_unweighted` / `spendweighted_active` convention scalars, and post-#629 fits add a `*_mean` beside every `*_median`. The median is displayed and the mean reconciles with the marginal-revenue curve), `mroi_periods` (**opt-in only**. The per-period marginal ROI series; never in the default payload, request it by name), `model_stats`, `actual_vs_model`, `long_run_rollup`, `optimizer`, `predictions`, `posterior`, `financials`, `model_config`. Use the response's `sections_available` field for the sections your server exposes.

For bounded results, request `sections="channel_summary,model_stats"` first and use
`channels` / `max_grid_points` where appropriate. Optional `max_response_bytes`
returns an actionable 413 instead of partial evidence when the filtered JSON
payload is too large. It bounds payload serialization. The server applies separate limits to the backend
download, and the MCP envelope adds its own overhead.

See [native result charts](native-charts.md) for response curves, decomposition and
saved allocations in clients that support MCP Apps.

## Budget optimization arrays

`laydown_weights` and `period_cpm` must be **objects of arrays**, each array having exactly `num_periods` elements:

```json
{
  "period_cpm": {"TV": [10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10]}
}
```

The same channel keys must appear in `bounds`, `laydown_weights`, and `period_cpm`. Bounds values are **percentages** (0-100) of `total_budget`, not currency amounts.

## Clean NaN from scenario templates

The template from `get_scenario_template` may contain `NaN`/`null` for channels without historical data. Replace them with `0` before passing to `run_scenario`:

```python
import math
for row in scenario_data:
    for key, val in row.items():
        if val is None or (isinstance(val, float) and math.isnan(val)):
            row[key] = 0
```

## Poll model, budget and scenario jobs

These return 202 and require polling:

| Action | Start | Poll |
| --- | --- | --- |
| Fit model | `create_model` | `get_model_status` |
| Optimize | `run_optimizer` | `get_optimizer_results` |
| Scenario | `run_scenario` | `get_scenario_results` |

Poll with backoff (for example 5 to 10 seconds initially, increasing toward 30 seconds for longer runs) rather than a tight loop. Check the `status` field for `"complete"` or `"failed"`. On HTTP `429` (`rate_limited` or `compute_throttled`), wait for `Retry-After` or `retry_after_seconds` before sending another request. On `queue_limit` (HTTP `400` for model fits or HTTP `429` for optimizations and scenarios), do not auto-retry in a tight loop; wait for an active job to finish (or revoke an unneeded queued fit) before submitting another. Stop retrying immediately on terminal client or entitlement errors (`400`, `401`, `402`, `403`, `404`, `409`, `412`, `422`), and never automatically restart or duplicate a write call without inspecting existing runs first.

Automated and MCP usage is governed by [Simba REST API rate limits](https://docs.simba-mmm.com/docs/api/#rate-limits) and [Terms of Service Section 7: Reasonable Use & Technical Guardrails](https://getsimba.ai/terms/#reasonable-use).

## Fit heartbeat visibility

On backends that support it, `get_model_status` also returns `fit_liveness`.
The MCP server passes the response through unchanged; older backends may omit
this field. With `available: true`, `heartbeat_age_seconds`,
`stall_timeout_seconds`, and `seconds_until_stall_threshold` are in seconds;
`last_heartbeat_at` is a Unix timestamp in seconds. `stall_threshold_exceeded`
reports whether heartbeat age is strictly greater than the configured threshold.

The countdown is to a stale-heartbeat threshold, not completion ETA or an exact
termination time: the watchdog runs periodically. It does not change `status`.
With `available: false`, `reason` is `heartbeat_unavailable` (including unavailable
heartbeat storage) or `not_fitting`. Missing or unavailable metadata is unknown,
not evidence that a fit is healthy or stalled. Continue polling with backoff and
use the reported model status; do not automatically restart or duplicate a fit.

## Explicit control priors and transforms

Use `control_columns` to include controls and optional `control_priors` to
configure them. Overrides select an exact column via `control`; media `priors`
continue to select a channel via `channel`.

```json
{"control_columns": ["price", "discount_depth"], "control_priors": [
  {"control": "price", "transform": "LOG", "distribution": "normal", "mean": -1, "sd": 0.5},
  {"control": "discount_depth", "transform": "N", "distribution": "normal", "mean": 1, "sd": 0.5}
]}
```

These are illustrative coefficients, not fitted estimates or recommended priors.
Native transforms: N = x; DM = x/mean(x); STA = x/sample_sd(x) without centering;
DDM = x/mean(KPI); LOG = log(x/mean(x)), requiring positive x.
Under a log link, a LOG coefficient is an elasticity; N is a semi-elasticity.
Changing a transform does not convert prior units: explicitly choose suitable
coefficient priors. Normal and inversegamma use mean/sd (positive mean for
inversegamma); truncatednormal also requires ordered lower/upper bounds;
halfnormal uses only sd. Unused fields, unknown keys, null field values and
nonselected/duplicate controls are rejected. Omitted fields preserve applicable
smart defaults; changing family clears inapplicable bounds/mean.

Nonempty overrides preflight `get_data_schema` for
`x-simba-model-capabilities.control_priors` version 1 and all five transforms.
Unsupported, malformed or unavailable capability checks stop before creation;
never retry by removing requested settings. Omitted/None/empty overrides keep
legacy calls unchanged. Backend support must be deployed before using this
option. Direct REST clients must perform the same capability check and put
`control_priors` at the request root. Check `get_model`'s resolved priors and
`overridden_fields` after creation. Prediction uses existing fit-time constants;
this feature does not change preprocessing split order or fit a model for you.

## Example prompts

**Explore your models:**
> "List my models and show me the channel ROI summary for the most recent complete model."

**Build a model:**
> "Upload this CSV and create a marketing mix model with TV, Search, and Social as media channels. Use 'revenue' as the KPI and 'date' as the date column."

**Check progress:**
> "What's the fitting status of model a1b2c3d4?"

**Get results:**
> "Show me the model diagnostics and channel contributions for model a1b2c3d4."

**Optimize budget:**
> "Run a budget optimization on model a1b2c3d4 with a total budget of 1M in the model's currency over 12 months. Set TV bounds to 5-40% and Search to 10-50%. Use uniform laydown weights."

**Response curves:**
> "Show me the response curves for model a1b2c3d4. At what spend level does TV hit diminishing returns?"

**Scenario planning:**
> "Get a scenario template for model a1b2c3d4 for the next 12 weeks. Then run a scenario where I increase TV by 20% and cut Search by 10%. What happens to revenue?"

**Full workflow:**
> "I have marketing data I want to analyze. First get the schema so I know what format is needed, then upload my data, create a model, and once it's done show me the ROI by channel."

For the evidence and limits of experiment screening, see [what to test next](experiment-priorities.md).

## Common errors

| Error | Cause | Fix |
| --- | --- | --- |
| `Missing required fields: [...]` | Payload missing required keys | Check the tool's parameter list |
| `Model status is '<status>'. Optimization requires a 'complete' model.` | Model still fitting or failed | Wait for a running fit to complete, or inspect a failed fit. |
| `laydown_weights['TV'] must be an array of length 12` | Scalar instead of array, or wrong length | Use arrays matching `num_periods` |
| `period_cpm['TV'] values must all be positive` | Zero or negative CPM | All CPM values must be > 0 |
| `Channels in bounds missing from period_cpm: [...]` | Mismatched channel names | Same keys in bounds, laydown_weights, and period_cpm |
| `Columns not found in data: [...]` | Column name typo | Check CSV headers match exactly |
| `File exceeds 10 MB limit` | CSV too large | Reduce file size or aggregate data |
| `429 Too Many Requests` (`rate_limited`) | API or polling rate limit reached | Wait for `Retry-After` seconds and poll with backoff instead of a tight loop |
| `queue_limit` (`400` or `429`) | User or organization concurrency slot cap reached | Wait for an active fit, optimization, or scenario to finish (or revoke an unneeded queued fit) before submitting another |
| `compute_throttled` (`429`) | Organization compute queue temporarily throttled or paused under reasonable use | Wait at least `retry_after_seconds` (60s) or check with your organization administrator; model and result reads remain available |
