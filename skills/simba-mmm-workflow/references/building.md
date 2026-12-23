## 1. Upload

1. Call `get_data_schema` first and validate the CSV against it; especially
   `x-simba-constraints.min_rows` and the media naming rule
   `{channel}_activity` / `{channel}_spend`. Inactive periods are `0`, never
   blank/NA. CSV only, 10 MB max.
2. `upload_data` with `csv_path` when the server runs locally (stdio) ,
   large files must not transit the conversation. On hosted servers pass
   `csv_content`. The response's `warnings` field is authoritative on row
   sufficiency. For company storage, confirm the owned project ID and pass
   `storage_project_id` with a unique `idempotency_key`. Reuse both for a retry
   of that upload. Only change the key to create a separate copy. Shared read
   access does not authorize an upload.
3. `list_uploads` / `get_upload` recover past uploads; `get_upload`'s
   `columns` ([{name, dtype}]) is enough to build `create_model` arguments
   without re-reading the CSV.
4. To report actual data (any window, any column, by brand/channel/market)
   use `get_data_report`, not model results. Declare column roles; at
   upload (`upload_data(roles=...)`) or per call; for the KPI, hierarchy and
   any outcome, media or control column; only `date`, `{channel}_spend` and
   `{channel}_activity` are recognized without a declaration, and roles are
   never guessed.

## 2. Create

- Minimal call: `uploaded_file_id`, `date_column`, `kpi_column`, `channels`
  (`[{name, activity_column, spend_column?}]`; omit `spend_column` or set it
  equal to `activity_column` for spend-based media). `hierarchy_column` is
  optional for single-series datasets (1 unique value when supplied for
  standard models; at least 2 unique values required when `hierarchical=true`).
  Check the [per-model group limit](https://docs.simba-mmm.com/docs/pricing/#groups-per-hierarchical-model).
  Count distinct values across dates. If the server returns `hierarchical_group_limit`,
  explain the project limit and ask which groups to filter or combine before resubmitting.
  `multiplier_column` is optional for direct-revenue KPIs (defaults to 1.0) and
  may reuse a price column from `control_columns`. For multi-group panels, set
  `hierarchical=true`, optional `pooling` (`"hierarchical"`, `"tied"`, or
  `"none"`), optional `trademark_channels` for shared spend drivers, and
  optional `variable_group_scopes` to restrict or allocate variables across
  groups (`pooling`, `trademark_channels`, and `variable_group_scopes` are
  rejected with HTTP 400 unless `hierarchical=true`; hierarchical models
  support `channel_groups` with homogeneous group priors, direct lift-test
  `calibration.observations` at group or national scope while recorded-test
  derivation remains single-brand only, all log-link attribution conventions
  defaulting to `aumann_shapley`, decompose controls, `Seasonality`, and
  `Event Effect` out of `Base`, and must keep at least one non-trademark
  channel).
- Simba detects daily, weekly or monthly observations from the dates.
  Pass seasonal settings directly to `create_model`. For weekday effects alone
  on a daily single series, set `seasonality=true`, `seasonality_n=0` and
  `weekly_seasonality_n=3`. For weekly or monthly observations omit the weekly
  order. Monthly models accept at most five annual pairs.
- For a single series, keep `intercept_lower` below `intercept_upper` and
  use a nonnegative lower bound with `link="log"`. Use positive values for
  `intercept_prior` and `seasonality_prior_scale`. Omit all four for hierarchical
  fits and keep at least one annual pair when using seasonal effects.
- Decide **at create time** if profit analysis is ever wanted: pass
  `operating_margin` (scalar fraction) or `operating_margin_column`. These
  are TOP-LEVEL parameters; a margin key placed inside `config` is
  rejected with HTTP 400 naming the unknown config key. Without a stored margin,
  `financials` never appears and every profit optimization must re-supply
  `forward_margin`.
- Multiplicative form: `link="log"` defaults to `aumann_shapley`; attribution
  conventions other than deprecated `removal_lift` require `link="log"`. Priors: read the bundled prior reference before overriding anything.
- The response is a `model_hash` immediately; fitting is async.
- **Calibrate with recorded incrementality tests.** `list_incrementality_tests`
  shows the project's geo, owned-media and platform-lift results (Simba records
  tests analyzed elsewhere; it fits nothing). Check a test against a saved model
  on the same data with `get_incrementality_test(test_id, model_hash=...)`: its
  `calibration` is the likelihood row, or a refusal reason (e.g.
  `channel_not_in_model`: pass `channel`; `kpi_mismatch`: pass `confirm_kpi`
  only if the outcome truly is the model's KPI). Then
  `create_model(..., calibration={"tests": [{"test_id": ...}]})`. A refused test
  fails the call with `calibration_refused` and a reason per test; nothing is
  created. New results: `create_incrementality_test`, or
  `import_incrementality_tests` (dry run first, then `dry_run=false`).
- **Design a test before running one.** On a saved, complete model,
  `design_incrementality_test(model_hash, submission_key, channel, design_type,
  intervention)` queues a calculation and returns a `calculation_id`; poll
  `get_incrementality_test_design` until `status` is `complete`, `failed` or
  `cancelled`. Read the result by its own `state`: `available` carries the
  detectable effect, the model-implied effect and posterior-averaged power per
  candidate duration; `unsupported`, `insufficient_evidence` and
  `no_feasible_design` are answers with `reasons`, not errors. Power assumes the
  model is correctly specified; it is not the chance this experiment detects the
  effect. `save_incrementality_test_design` records an available design as a
  `planned` test (no measured lift, so it cannot calibrate a model); nothing here
  launches an experiment or changes a budget.

## 3. Poll

- `get_model_status` until `complete` or `failed`. Fits take minutes to
  tens of minutes; poll with backoff, don't spin.
- On `failed`: `get_model` returns the error message plus the full config
  echo (it works for every status). Fix the config and re-create;
  `delete_model` cleans up the failed entry (failed-only; destructive).
- Models start unsaved (invisible to default `list_models`); `save_model`
  files them into a project; `rename_model` names without saving.


If the backend returns `fit_liveness`, use its heartbeat age and configured
threshold to describe liveness separately from fit progress. The threshold
countdown is not completion ETA or an exact termination time. An absent field
or `available: false` means unknown liveness, not a healthy or stalled fit.
An exceeded threshold does not itself change model status. Poll with backoff;
do not automatically restart or duplicate a fit based on this metadata.
