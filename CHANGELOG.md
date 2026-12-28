# Changelog

This changelog records notable changes to the MCP server.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

## 0.24.2 (2026-12-28)

### Changed

- Response Curves guidance now recommends one compact results request for interpretation. Use the chart tool to display curves and the full grid for specific spend levels or target crossings (#175).
- For fitted revenue models, compare the unrounded marginal ROI interval with 1. An interval that touches or crosses 1 is inconclusive. The guidance also explains how to interpret log-link curves and synthetic demo results (#175).

## 0.24.1 (2026-12-23)

### Changed

- Model tool help and workflow guidance now explain the standard limit of 300 distinct groups per hierarchical model. An Enterprise Order Form can specify a different limit. If the server returns `hierarchical_group_limit`, filter or combine groups before retrying (#173).

## 0.24.0 (2026-12-22)

### Added

- `upload_data` accepts an optional `storage_project_id` and `idempotency_key`. Supply a key when selecting a company project. Use a new key for a deliberate copy. Omitting both arguments preserves the existing request (#169).

Project selection and safe retries require a Simba server that honours both `X-Simba-Storage-Project` and `Idempotency-Key`. Confirm support before uploading company data. On a supported server, repeat the same upload with the same key to recover the original file after a lost response. Older servers may ignore the headers. Check your uploaded files before repeating an uncertain request.

### Changed

- Updated the Claude API connector example to use `claude-sonnet-5-6` (#170).

## 0.23.0 (2026-12-21)

### Added

- `create_model` accepts optional intercept settings (`intercept_prior`, `intercept_lower`, `intercept_upper`), annual and day-of-week Fourier orders (`seasonality_n`, `weekly_seasonality_n`), and `seasonality_prior_scale`. Explicit zeros are preserved. Omitting these options keeps existing requests unchanged (#165).
- Surface plain-word reasonable-use, compute-throttling (`compute_throttled`), queue-limit, and rate-limit recovery guidance plus safe REST/MCP polling backoff (#163).

### Changed

- Clarify that `create_var_model.lre_horizon` is specified in weeks and converted to dataset cadence for daily and monthly models (#167).
- Update `SECURITY.md` supported version line and pin it in contract tests (#164); link 1749 Ltd. directly to `1749.io` in `README.md` (#166).

### Removed

- Retire `create_model.reporting_kernel` and the `cohort_ledger` results section documentation from `get_model_results`, tool catalogue, generated references, packaged skills, and `tests/tool_schema_snapshot.json` (#167).

## 0.22.3 (2026-12-15)

### Changed

- Explain how to read compact response curve summaries, distinguish decay bounds from mROI uncertainty, and verify the spend reference and carryover basis.
- Suggest smaller section reads when a curve response exceeds the requested byte limit. The client still controls retries and full grids remain available.

## 0.22.2 (2026-12-14)

### Changed

- Default hosted user preference lookups (`SIMBA_MCP_PREFERENCES_FAIL_CLOSED`) to fail closed (`read_only` on backend/network failure) instead of fail open; operators needing legacy fail-open behavior can set `SIMBA_MCP_PREFERENCES_FAIL_CLOSED=false` (#160).
- Validate and URL-quote all caller-supplied API path segments before dispatch to block route traversal and query/fragment injection (#160).
- Disable `httpx` environment proxy/`netrc` inheritance (`trust_env=False`) on Bearer-authenticated backend and OAuth verifier clients (#160).

## 0.22.1 (2026-12-13)

### Added

- Expose `variable_group_scopes` on `create_model` and align hierarchical model configuration guidance and parity tests (#155).

### Changed

- Surface plain-word recovery guidance for `ai_disabled_by_org`, `mcp_plan_required`, and `mcp_disabled_by_admin` refusals, log non-secret OAuth 403 outcomes, and exclude dev-only evaluation harnesses from built PyPI wheels (#157).
- Group the offline synthetic demo sandbox modules into the `simba_mcp.demo` subpackage while preserving the `simba_mcp.demo:app` and `simba-mcp --demo` entry points (#158).
- Add architectural package-layout locks, Ruff lint gates, and demo observability parity checks (#156).

## 0.22.0 (2026-12-11)

### Added

- Add `recommend_campaign_bid_targets` tool (`POST /api/v1/campaigns/bid-targets`) to derive step-bounded implied platform Target ROAS and Target CPA recommendations from channel incrementality factors and target iROAS (#153).
- Add goal-seeking optimizer modes (`objective="target_revenue"` and `objective="target_roi"` with `target_value` and optional `min_budget`) on `run_optimizer`, preserving exact default payloads for `revenue` and `profit` runs (#153).
- Add a zero-auth, offline, strictly read-only synthetic MCP demo sandbox (`simba_mcp.demo:app` for `/mcp/demo` and `simba-mcp --demo` locally) exposing 27 read-only tools and all 3 native interactive MCP Apps charts with a 64 KiB body cap (#153).
- Add optional `dataset_kind="pipeline_version"` support on `get_data_report` and `validate_dataset` (#152).

### Changed

- Make `hierarchy_column` and `Channel.spend_column` optional in `create_model` (#150) and clarify Bayesian marketing mix modeling metadata in `README.md` (#151).

## 0.21.1 (2026-12-10)

### Changed

- Sync `create_model` and `get_model_results` tool descriptions, generated references, workflow skill guidance, and contract tests with the Aumann-Shapley log-link default and hierarchical attribution decomposition (#148).
- Support `sentry-sdk` 3 (`>=2,<4`) for optional error telemetry while preserving privacy redaction and disabling non-error signal collection (#141).
- Record ChatGPT native chart compatibility guidance in `docs/native-charts.md` (#147).

## 0.21.0 (2026-12-10)

### Added

- Add opt-in hosted MCP outcome collection and evaluation scenarios for client workflows.

## 0.20.0 (2026-12-09)

### Added

- Expose native hierarchical multidimensional MMM creation on `create_model` (`hierarchical`, `pooling`, `trademark_channels`) and per-group results slicing (`group`) on `get_model_results`, alongside updated tool reference, schema snapshot, and skill guidance (#142).

## 0.19.0 (2026-12-08)

### Added

- Add opt-in fail-closed hosted preference resolution (`SIMBA_MCP_PREFERENCES_FAIL_CLOSED`) restricting failed or invalid preference lookups to `read_only` tools, and honor admin-enforced `mcp_disabled` and `enforced_profile` fields returned by `GET /api/v1/mcp/preferences` (#139).

### Changed

- Replace the personal Calendly demo link in authentication help and startup warnings with the team booking link (`https://calendly.com/1749-info/`) (#138).

## 0.18.8 (2026-12-08)

### Changed

- Pool and reuse one `httpx.AsyncClient` (with explicit connection limits and timeouts) in `BackendTokenVerifier`, close it cleanly on `app_lifespan` shutdown, and bound the positive token cache (`max_cache_entries=1024`) with expired-first and oldest-entry eviction (#136).

## 0.18.7 (2026-12-07)

### Added

- Add optional `replace_model_hash` to `save_model` (`POST /api/v1/models/{model_hash}/save`) so agents can atomically overwrite an existing saved model in a full project (#134).

### Changed

- Update `save_model` and `unsave_model` docstrings and generated references to reflect enforced plan limits (3 projects x 10 saved models on paid plans, unlimited fits/re-trains/overwrites, Enterprise configurable/unlimited, Free Trial 1 project / 1 saved model + sample) (#134).

## 0.18.6 (2026-12-06)

### Added

- Add optional scrubbed Sentry error tracking (`MCP_SENTRY_DSN` / `SENTRY_DSN`) for unhandled hosted HTTP server and tool crashes (#131).
- Propagate `X-Request-ID` end to end through hosted HTTP middleware, auth, and outbound backend calls, add structured stderr JSON logging (`SIMBA_MCP_LOG_FORMAT`), and report backend 5xx refusals to Sentry with `service=mcp`, `tool`, and `request_id` tags (#108, #132).

### Changed

- Expand the supported `mcp` SDK version range to `>=2.1.1,<2.4` (#106) and verify relative Markdown links and UTF-8 encoding in docs tests (#130).

## 0.18.5 (2026-12-06)

### Changed

- Align `create_model` likelihood choices (`quantile` rejected with HTTP 400), margin-in-`config` HTTP 400 error documentation, and signup team-approval auth guidance (#126), advancing workflow guidance to version 24.
- Reframe `README.md` for client users connecting Claude or ChatGPT and organize developer setup, tool usage, REST API, and Studies references by topic (#125).
- Add disconnect-recovery and cooperative cancellation tests at the parse boundary (#69) and pin high-risk public claims in `tests/test_contract.py` (#128).

## 0.18.4 (2026-12-05)

### Changed

- Standardize American English in tool descriptions, workflow guidance, and package documentation.
- Advance workflow guidance to version 23.

## 0.18.3 (2026-12-05)

### Changed

- Align the PyPI project artwork with the Simba website wordmark.
- Clarify the MCP connection instructions and workflow guidance.

## 0.18.2 (2026-12-05)

### Changed

- Use "Simba MCP for marketing measurement" in the PyPI project description
  and identify the platform as Simba in the package summary.
- Improve setup links, example prompts and discovery of workflow guidance.

## 0.18.1 (2026-12-05)

### Changed

- Updated the package description, publisher credit, search keywords, and
  repository link for the Simba MCP server.
- Updated installation documentation and example prompts with clearer names
  for the platform and corrected punctuation.

## 0.18.0 (2026-10-14)

### Added

- Hosted account tool profiles, read from the Simba backend at
  `GET /api/v1/mcp/preferences` using each caller's bearer. A supporting backend
  provides the saved choice under Profile > Connected apps. Tool discovery and
  dispatch use the intersection of the operator's catalogue and the caller's
  profile; excluded calls return actionable `profile_excluded` errors. Successful
  lookups are cached for 30 seconds using a bearer hash and backend identity,
  with bounded retention. Lookup failures retain the operator's catalogue and
  backend authorisation remains definitive. Local stdio controls, tool schemas
  and profile membership are unchanged. Backend/UI rollout and named-client
  acceptance are separate deployment checks.
- A model's money currency over MCP. `rename_model` takes an optional
  `currency` and its `name` is now optional (send either or both): the owner
  declares the currency of a completed model without a refit, through the same
  `PATCH /api/v1/models/{hash}`. `create_model` takes an optional `currency` for
  the build. Supported codes are GBP, USD, EUR, CAD, AUD, NZD, CHF, SGD, HKD,
  JPY, KWD, BHD and OMR. Both descriptions, full and compact, tell the agent
  never to guess one. Requires a backend that accepts `currency` on that route
  (jellyfish#1318, #1305).

### Changed

- `run_optimizer`'s `currency` is optional and is left out of the request when
  not given: the run then uses the model's declared currency, a different code
  is refused, and a model that declares none prints bare numbers. Callers that
  pass the model's own code are unaffected. Requires a backend where the
  `/optimize` route's `currency` is optional (jellyfish#1321, #1305); an older
  backend answers 400 "Missing required fields: ['currency']".

## 0.17.0 (2026-10-04)

### Added
- Design an incrementality test from a saved model (#98). `design_incrementality_test(model_hash, submission_key, channel, design_type, intervention, inference, geo)` queues a bounded calculation that replays the saved posterior and returns a `calculation_id` at once; `get_incrementality_test_design` polls it and returns a result whose own state is `available`, `unsupported`, `insufficient_evidence` or `no_feasible_design` (none an error; only `available` carries the detectable effect, model-implied effect, posterior-averaged power and per-duration candidates); `save_incrementality_test_design` turns an available result into a planned registry record, idempotently per calculation. A planned record has no measured lift and cannot calibrate a model; nothing launches an experiment or changes a budget. Time-holdout records (`type: time_holdout`) are listed and read like any other but are created only through save. Submit and save require `create:models`; polling requires `read:results`. These require backend support for the test-designs routes. 94 tools.
- Current role coverage decisions, generated catalogue counts and executable synthetic
  workflow examples with negative drift gates. Guidance version 22 adds campaign facts,
  mapping, conditional budgets, experiment screening, actual-data reporting and native
  view/JSON fallback references. Existing Skills retain their names and section IDs.
- Configuration inventory and a non-sensitive operator check (`python -m simba_mcp.configuration`). It reports the effective process combination and its source without printing credentials. No application settings UI is added. Request-policy and byte ceilings remain opt-in; no numeric production default is selected.
- Opt-in evaluation grader 19 supports explicit calendar-month evidence contracts, complete native-row or exact monthly-summary alternatives, contribution atoms and persistent contradiction rejection. Historical grader 17/18 contracts and frozen reports remain unchanged.
- Evaluation harness for selective result tasks: shared session deadlines, result grading, and an xAI host adapter. Frozen task modules remain reproducible definitions for old experiments. They are not release acceptance, and this change does not alter server transport, profiles or defaults.

### Changed
- Marketer and reviewer include the read-only dataset discovery/reporting dependencies.
  Current counts and decisions are generated in the role-profile documentation.
  Historical 81/37/38-tool provider evidence remains frozen and explicitly historical.
- Results guidance version 21 requests `posterior` as well as `r_hat` for a diagnostic contrast, reports an absent section as `not_returned` rather than a null unknown, includes `channel_map` in the same read when the answer names a channel, and uses the `week` granularity token. An unwindowed channel-summary task credits one dated read whose own rows contain the expected summary. Windows are not mixed. This does not add `get_model_summary` and does not change `get_model_results` defaults.

## 0.16.0 (2026-10-02)

### Added

- Three read-only native result views for response curves, decomposition and saved optimiser allocations in compatible MCP Apps hosts. The bundled view preserves served values, missing-data gaps and uncertainty metadata, with exact-value tables and text fallback. No fit, forecast or optimiser run is started. Native-client compatibility must be checked in the intended host; synthetic iframe checks are not host acceptance.
- `recommend_incrementality_tests` reads an inspectable channel screening score from a supporting backend. It exposes the local normal-approximation perfect-information basis and exclusions, with qualified variance diagnostics. It does not create experiments, change budgets or infer compatible test history. Requires backend support for the test-priorities route.

## 0.15.0 (2026-10-02)

### Added

- `get_campaign_marginal_returns` reads channel-derived campaign or ad-set marginal returns. `recommend_campaign_budgets` calculates bounded daily-equivalent suggestions from explicit channel totals or a compatible saved optimiser run. Both require `read:models` and leave models, mappings and platform budgets unchanged. The backend validates currency, fact coverage and curve provenance; unsupported evidence stays unavailable. These require backend support for the campaign marginal and daily-budget routes.

## 0.14.0 (2026-10-01)

### Added

- `get_campaign_incrementality(model_hash, start, end, level)` (read-only): incremental ROAS per campaign or ad set beside the platform's own ROAS and last-click ROAS. Each model channel's incrementality factor (MMM incremental revenue over the platform-attributed value of its mapped campaigns) scales the platform's own split, so campaign incremental revenue sums to the channel's. The assumption is stated first and warned about: one factor per channel flatters retargeting and brand. Channels without platform value share revenue by spend (`method: spend_share`); a completed incrementality test can replace a channel's factor (`factor_source: test`); 94% bands come from the model's posterior draws through a background job (`interval: pending | ready | unavailable`), never invented. 85 tools.

## 0.13.0 (2026-10-01)

### Added

- `list_campaigns(model_hash, platform, unmapped_only, start, end, limit, cursor)` (read-only): the campaigns in the campaign facts with their totals and the model channel each counts towards under the model's declared map; unmapped campaigns are listed with their spend and a suggestion, never guessed into a channel.
- `get_campaign_report(model_hash, start, end, granularity, group_by, platform, channel, campaign_id, metrics)` (read-only): the data-report engine over the campaign facts (spend, impressions, clicks, the platforms' own conversions and value), by platform, model channel, campaign or ad set; unmapped spend is its own group.
- `set_campaign_mapping(model_hash, rows, tolerance)`: replaces the model's campaign → channel map (exact id or name pattern, effective-dated); refuses a campaign that would count towards two channels on any date, and returns the unmapped list and spend drift per channel as a warning. 84 tools.
- Registering a pipeline as the campaign facts source stays in the app (excluded by design: it binds data whose credentials the agent cannot see).

### Changed

- Server request reliability policy (bounded responses, #62) is on by default; request budgets (#65) stay off unless `SIMBA_API_REQUEST_POLICY_JSON` is set.

## 0.12.0 (2026-09-29)

### Added
- Optional **OAuth resource-server mode** (#59), off by default. With `MCP_OAUTH_ENABLED=1` the server serves `/.well-known/oauth-protected-resource/mcp`, answers 401 with `WWW-Authenticate: Bearer resource_metadata=…` to any request without a verified bearer (including `initialize` and `tools/list`), and verifies each bearer against the backend's token-info route with that same bearer. OAuth access tokens and API keys both verify; the token is forwarded unchanged (the MCP and the API are one protected resource). Positive answers are cached for 60 s under a hash of the token; a backend timeout or 5xx is a 401, never a crash. `SIMBA_PUBLIC_URL` names the issuer and resource.
- With the flag off, nothing changes: bring-your-own-key per request, and `initialize` / `tools/list` answer without a bearer.

### Changed
- The `mcp` SDK requirement is `>=2.1.1,<2.2`: 2.1.1 is the resource-server implementation this mode relies on, and the CI floor job now installs it.
- No tool changes; the generated reference is unchanged.

## 0.11.1 (2026-09-29)

### Changed

- `publish_recipe_draft` says how MMM priors are set at publication: any prior the draft leaves unset gets a smart default from the Prior Builder's own calculation over the whole source.
- The `api_mmm` recipe envelope schema says unknown `config` keys are rejected.
- `assess_validation_pair`: the `prior_provenance` report checks which rows the recorded smart priors read, and blocks priors that read past the declared training end.
- Descriptions only; no tool signature changes (#36).

## 0.11.0 (2026-09-28)

### Added

- `list_incrementality_tests(project_id, type, status, channel, limit, cursor)` (read-only): a project's recorded incrementality tests (geo, owned-media A/B, platform lift), with filters and opt-in paging. Null and negative results are listed like any other (#34).
- `get_incrementality_test(test_id, version, model_hash, channel, confirm_kpi)` (read-only): one versioned record. With `model_hash`, it also returns `calibration`: the likelihood row the test gives that saved model, with each derivation step, or a refusal reason such as `channel_not_in_model` or `kpi_mismatch`. A refusal is an answer, not an error.
- `create_incrementality_test(project_id, record)`: records one test as analysed in its own tool.
- `import_incrementality_tests(project_id, source, content, dry_run, defaults, overrides)`: imports from the CSV template, Meta Conversion Lift, GeoX, GeoLift, CausalPy or pymc-marketing output. It's a dry run by default; `defaults` fills fields a file doesn't carry, such as a GeoX result's channel and KPI.
- `create_model(..., calibration=...)`: calibrates the fit with recorded tests by reference (derived against the model's own data) or with observations you derived yourself. A test that can't calibrate the model fails the call with `calibration_refused` and a reason per test. The derived rows calibrate that fit only; lineage from a test to what used it is kept for study recipes and published drafts.
- `create_recipe_draft` and `update_recipe_draft` document the snapshot's `incrementality_tests` references.
- `_next_action` guidance for `calibration_refused` and `import_invalid`, and the MMM workflow skill says how to calibrate with recorded tests. 80 tools.

## 0.10.0 (2026-09-28)

### Added

- `run_pipeline(pipeline_ref, start_date, end_date)`: starts a refresh of an owned data pipeline and returns `{run_id, status: "queued"}` at once; the run executes on the server as the pipeline's owner. Optional dates limit the source steps to a range. One run per pipeline at a time: a second start returns `run_in_progress` with the active `run_id` and a `_next_action` to poll it (#32).
- `get_pipeline_run(pipeline_ref, run_id)` (read-only): `status` (queued, running, succeeded, failed), timestamps, the `version_id` a successful run saved (use it as `pipeline_version_id` in `get_recipe_draft_template`), and `error_code` / `error` on failure.
- `set_pipeline_schedule(pipeline_ref, cadence, hour_utc, enabled, weekday)` (replaces the schedule): a daily or weekly refresh at a whole UTC hour, returned with `next_run_at`; `enabled: false` pauses it. 76 tools.
- `_next_action` guidance for `run_in_progress` and `queue_unavailable`.
- The MMM workflow skill says how to refresh a pipeline before drafting on it.

## 0.9.0 (2026-09-27)

### Added

- `get_data_report(dataset_id, start, end, granularity, group_by, hierarchy, metrics, roles)` (read-only): a role-aware report over any stored dataset — any date window, native/week/month/quarter, filtered by hierarchy, grouped by hierarchy, channel or a dimension. Rows are `{period_start, period_end, group, metric, value, unit}` with dataset identity (`sha256`, `data_through`) and the aggregation rules in `meta`. Column roles are declared, never guessed (#30). 73 tools.
- `upload_data` takes optional `roles` to declare column roles at upload.
- `get_model_results` takes `start`, `end` and `granularity`: windows the per-period sections and recomputes `channel_summary` for the window (ΣRevenue/ΣSpend, profit with each period's margin); the response gains `meta`. Omitted, the call behaves exactly as before.
- The MMM workflow skill says when to use the data report and how to read a windowed result.

## 0.8.2 (2026-09-26)

### Added

- `docs/tools.md`: every tool, whether it reads or writes, its description and its parameters, generated from the running server by `python -m simba_mcp.reference` (`--check` exits non-zero when it is stale). A test keeps the committed page current, so the tool list and count can no longer drift from what the server serves (#28).

### Fixed

- Arguments that fail a tool's input schema now come back in the same refusal envelope as every other refusal — `code` / `_error_code` `invalid_arguments`, `_status_code` 422, `_next_action`, and `fields` (`field`, `problem`, `type` per failing argument) — instead of the SDK's plain text with no code. The rejected values are never echoed (they can carry dataset contents). The SDK validates arguments before a tool body runs, so the fix is a `call_tool` override on the server; tool bodies, schemas and the tool count are unchanged (72) (#26, found by the jellyfish Studies benchmark pilot, nialloulton/jellyfish#908).

## 0.8.1 (2026-09-26)

### Changed

- `get_recipe_revision`, `list_study_recipes`, `validate_study_recipe` and `adopt_model_into_study` describe the read-time `inspection.lineage` block of jellyfish #896 (recorded dataset origin with display names, `available` checked for the reader, `checked`, `reason`, `display`) and the import preview's `report.dataset.display`; the `RecipeSpecification` schema note states lineage is recorded at build and never inferred. The MMM workflow skill's "Reading a recipe" says how to read it. Wording only, no tool or schema change (72).

## 0.8.0 (2026-09-26)

### Added

- `diff_recipe_revisions(recipe_id, base, other)`: what changed between two revisions of one recipe, with the viewer's labels (settings, priors, dataset, counts) — jellyfish #881 (72 tools).
- `create_recipe_draft` takes an optional `target` `{recipe_id, base_revision_id}` (an edit session of that recipe, immutable after creation) and `publish_recipe_draft` an optional `target` `{recipe_id, expected_version}` (revision N+1 of the same recipe; `412 stale_version` keeps the draft and its edits; `409 target_requires_single_recipe` for a multi-brand draft). Omitted, both tools behave exactly as before on the wire.

### Changed

- `adopt_model_into_study` describes the executable, editable `base_model` revision 1 of jellyfish #880 and the preview's import report (`complete`, `dataset.recorded`, `settings.not_recorded`, `editable`, `evidence`). `get_recipe_revision_authoring` describes the kinds that carry a snapshot (`authoring_draft`, `wizard`, `base_model`) and the `source_available` rule. The MMM workflow skill gains "Starting a recipe from scratch" (three doors, none needs a fit) and "Editing a recipe" (edit in place, never overwrite; the stale path; the diff).

## 0.7.3 (2026-09-25)

### Changed

- `get_recipe_revision`, `validate_study_recipe`, `list_study_recipes` and the `RecipeSpecification` schema describe the read-time `inspection` block of jellyfish #831 (authored/default settings, inert prior fields with their gate, `engine.state` current/stale) and the recipe-envelope constraints (`api_mmm` request rules, `model_snapshot` review-only, smart priors and VAR only through authoring drafts). The MMM workflow skill gains a "Reading a recipe" section. Wording only, no tool change (71).

## 0.7.2 (2026-09-25)

### Changed

- `list_study_evaluations` and `get_study_prediction_access` state the recording rule of jellyfish #837: listing never records prediction access; events come only from deliberate actions that serve evidence (assessment, comparison, pair_assessment, dashboard_results, results_csv, results_json); the history carries `by_action`; nothing is deleted. Wording only, no tool or schema change (71).

## 0.7.1 (2026-09-24)

### Changed

- `QualityCheck` and `create_quality_policy` describe the artifact-backed rule kinds of jellyfish #843 (O-04): saved diagnostics, retained-sampling counts and provenance status, each in its own metric namespace; `expected` may be a status string for provenance rules. No new tool (71).

## 0.7.0 (2026-09-24)

### Added

- `diff_quality_policies(study_id, policy_id, other_policy_id)`: the server's diff between two saved policies (checks added / removed / changed by metric and field, protocol changes, name / rationale / rules flags). 71 tools.

### Changed

- `create_quality_policy` gains `derived_from_policy_id`; the response then carries `derived_from` and `diff`. Text covers built-in `operator`/`minimum`, the 20-check cap message and the one-message-per-bad-check rule (jellyfish #842).
- `get_quality_policy` documents `derived_from` and points at the diff tool.

## 0.6.3 (2026-09-24)

### Changed

- `evaluate_study_run` gains `preview` (see what an assessment would contain without writing) and `carry_forward` (reuse an earlier assessment's external evidence when the evidence basis and policy rules still match; manual sign-off is never carried). The text explains the closed `basis.reason` set and the 409 `why` codes (jellyfish #835).
- `list_study_evaluations` documents the per-row content `summary` and that a newer sparse report never replaces an earlier enriched one.
- `ExternalEvidence` points at `carry_forward` for reuse; new `CarryForward` schema.
- Workflow skill: a "Re-evaluating a run" paragraph.

## 0.6.2 (2026-09-24)

### Added

- `get_quality_policy`: one policy in full with `content_hash`, `rules_hash`, `is_newest`, `derived_from`, check and protocol summaries, and usage with the ids behind each count (jellyfish #841).

### Changed

- `list_quality_policies` documents the identity fields on every row and says that newest is information, not a recommendation.

## 0.6.1 (2026-09-24)

### Added

- `get_launch_eligibility`: read, before launching, exactly what `launch_study_run` would refuse with (stable code, message, next action), plus the budget, the policy used and the revision's engine state (jellyfish #804).
- `refreeze_recipe_revision`: recover from `engine_changed` by creating a new revision of the same recipe on the current engine; the old revision is untouched.

### Changed

- `launch_study_run` says it starts a new fit (never opens results), points at `get_launch_eligibility` and the re-freeze recovery, and asks for a deliberate policy choice.

## 0.6.0 (2026-09-23)

### Changed

- **Refused calls are tool execution errors on the wire.** Any result whose `_status_code` is 400 or higher now carries `isError: true`; the structured payload (`error`, `_status_code`, `_error_code`, `_next_action`, extras) is unchanged and the same JSON is in the text block. A backend `code` (jellyfish #824) wins over the status-derived `_error_code`, and `_next_action` names the recovery for each of the twelve Studies codes.
- **Bounded, summary-first lists.** `list_studies`, `list_study_runs`, `list_study_recipes`, `list_recipe_drafts`, `list_quality_policies`, `list_study_evaluations` and `list_study_decisions` take `limit` (1-200) and an opaque `cursor`; without `limit` every row is returned. `list_study_recipes` returns revision summaries and takes `expand` (`effective`, `inspection`, `specification`); `list_study_evaluations` returns assessment summaries and takes `expand` (`report`). On backends before jellyfish #824 the parameters are ignored and the old full rows come back.

### Added

- `get_study_overview`: a whole study in one small read (budget, recipes with latest revision, runs by state, active policies, champion, last decision).
- `list_pipelines` and `list_pipeline_versions`: pipeline discovery for keys with the `ingest` scope, identity fields only, same ownership rule as the app; `get_recipe_draft_template` points at them for `pipeline_version_id`.

## 0.5.2 (2026-09-23)

### Added

- `retire_quality_policy`: retire or restore a saved quality policy without changing it. A retired policy is refused for new launches, assessments and pair-review resolutions and stops counting as newest, while everything that already names it stays readable (nialloulton/jellyfish#823).

### Changed

- `list_quality_policies` documents the new row fields (`created_at`, `retired_at`, `retired_by`, `usage` counts) and states that deletion of an unreferenced policy is an owner-only frontend action, never available through an API key.

## 0.5.1 (2026-09-22)

### Changed

- Document the study `question` on the tool input schema (`StudyQuestion`: purpose, what not to put there, three examples) and add optional `context` (scope, assumptions, caveats) to `create_study` / `update_study`; `get_study` states both are descriptive text, never executed. Backends before jellyfish #812 ignore `context` only if it is omitted, so it is sent only when supplied (nialloulton/jellyfish#812, #813).
- Add a "Studies: where each concern belongs" section to the MMM workflow skill: question, context, recipe revision, quality policy and run settings each have one home; acceptance rules live only in quality policies.

## 0.5.0 (release candidate)

### Added

- Add read-only `get_recipe_draft_template` with optional owned upload/pipeline sources, shared authoring defaults and preserved frozen source manifests.
- Add policy-review and validation-resolution history, retained-sampling/prior/preprocessing provenance, holdout-access and explicit use declarations, and replacement-validation preflight contracts.
- Preserve same-study `source_revision_id` on derived recipes and drafts so supporting backends can trace inherited influence.

- Add optional predeclared temporal-holdout protocols and read-only `assess_study_validation_pair` with compatibility blockers and evidence fingerprints.

- Discover native prediction-window MAE/RMSE/WAPE checks with backend date-separation checks and explicit holdout-provenance limitations.

- Add read-only `get_study_champion` for incumbent, eligibility blockers and immutable replacement/revocation history; no agent promotion capability.

- Discover boolean equality and manual sign-off policies, forward strict boolean observations, and document session-only manual evidence.

- Add custom numeric quality-rule discovery and external calculation submission with basis freshness, method/source provenance and server-evaluated results.

- Preserve optional original calibration JSON references separately from current observation inputs.

- Discover and preserve bounded source edit history; clarify hash-chain-only verification. Complete pipeline-version origin schema metadata.

- Select an owned saved pipeline version with `get_recipe_draft_template(pipeline_version_id=...)`; preserve exact source identity and frozen bytes without running a pipeline.

- Explicit immutable draft publication and authoring recovery tools. Publication is atomic across brands, uses caller UUID recovery and never launches a fit.

- Discoverable create/read/list/update recipe-draft tools with complete authoring snapshot forwarding and optimistic concurrency. Requires a backend advertising `drafts.schema_version = 1`. Draft saving does not publish or launch; older recipe tools remain available.

### Changed

- Document strict MMM calibration publication and unsupported VAR calibration; verify calibration provenance survives publication responses.

- Document backend-gated VAR draft publication alongside fixed-prior MMM. VAR quality remains unavailable under MMM policies; capable backends freeze automatic MMM priors during draft publication and disable rebuilding during replay.

- Clarify optional backend study-budget status, blocked-capacity recovery and quality-policy requirements. Existing tool arguments and additive response forwarding remain compatible with older backends; absent budget is unknown rather than an eligibility claim.

### Compatibility and rollout

- Requires the matching backend capabilities for new tools; installing the package does not deploy those routes or migrate application data.
- Existing required inputs remain compatible. Optional lineage and additive evidence are forwarded unchanged.
- Human independence sign-off, resolution revocation and champion promotion remain signed-in owner actions; agents can inspect their status but cannot provide those sign-offs.
- This version is prepared for release, not yet published. After required review and merge, publish a GitHub release tagged `v0.5.0`; the existing publish workflow tests, builds and uploads to PyPI. Only then update hosted consumers to `simba-mcp==0.5.0`.

<a id="041-&#226;-2026-09-19"></a>

## 0.4.1 (2026-09-19)

### Added

- Connected-backend capability discovery, standard tool titles/effect annotations, and permissive wire schemas that preserve additive backend fields.
- Optional recipe input-hash preconditions and result-payload byte bounds.

### Changed

- Split server composition, runtime, authentication and domain tools into cohesive modules while preserving public entry points and existing tool imports.
- Send all writes once; reconcile uncertain mutations before repeating them. Study launch retries reuse identical submission keys and inputs.
- Add actionable error codes and next actions; omit raw transport exception details and sensitive request paths from MCP retry logs.
- Document study prerequisites, budgets, revision recovery and evidence limitations.

### Compatibility

- Existing tool names, required inputs and default payloads remain. Missing backend capability advertisements mean unknown.
- Result-byte bounds apply after download; study histories remain backend-unpaginated. Installing this release does not upgrade backend services.

<a id="040-&#226;-2026-09-19"></a>

## 0.4.0 (2026-09-19)

### Added

- Project-owned study tools for questions, budgets, immutable recipe revisions, quality policies, run launches, progress, cancellation, evaluations, comparisons, model adoption and recommendations.
- Explicit control transformations and coefficient priors in `create_model`, with a backend capability preflight before submitting overrides.

### Changed

- Workflow writes are sent once rather than automatically retried. Reuse the same submission key after an uncertain launch; a run pins its recipe revision and quality policy.
- Agents can inspect analyst-created recipes and recommend candidates. Analyst acceptance remains a frontend operation; missing scientific evidence is explicit rather than passed.

### Compatibility

- Study tools require the workflow API on the configured Simba backend. Control-prior overrides require the corresponding backend capability. Updating this package does not deploy those backend features.
- Existing model and optimisation tools remain available. No automatic fitting or model promotion is introduced.

<a id="032-&#226;-2026-08-26"></a>

## 0.3.2 (2026-08-26)

### Changed

- `LICENSE` now names the owning legal entity, 1749 Ltd, rather than the Simba brand. No change to the terms - the project remains MIT.
- `Homepage` metadata points at <https://getsimba.ai>, matching the repository's own homepage.
- `SECURITY.md`'s supported-versions table tracks the 0.3.x line instead of the long-superseded 0.1.x.
- Internal implementation paths removed from a source comment, a test docstring and a changelog line; each now describes the behaviour by its public API surface instead.

<a id="031-&#226;-2026-08-26"></a>

## 0.3.1 (2026-08-26)

### Added

- **`link_var_model` gains `channel_map` (#682)** - a declared `{var_exogenous_series: [mmm_channel, ...]}` mapping so a group-level VAR (the right specification for short monthly datasets) can bridge onto a tactic-level MMM that the exact-name join misses entirely. Each group's elasticity is allocated across its member channels pro-rata by KPI short-term contribution - slices sum exactly to the group elasticity, so the group's long-run effect is counted once, never once per member. Validation is strict and link-time (unknown names 400 with a did-you-mean; the MMM must be complete when a map is supplied; no channel in two groups). The map belongs to the link: every link replaces it (omitting `channel_map` clears a stored map), unlink clears it. Contract snapshot pins the key; tool schema snapshot regenerated.

### Changed

- `get_model_results` docstring: `long_run_rollup` now documents the map-aware join - per-row `var_group` + allocated elasticity, group truth in `metadata.groups`, and the new `reason: "no_channel_overlap"` carried on an `available: true` rollup where nothing joined (the coverage block says why; the bridge constants stay published).

<a id="030-&#226;-2026-08-26"></a>

## 0.3.0 (2026-08-26)

### Added

- **Project tools (issue #54)** - thin wrappers over #645's routes, closing the asymmetry where `save_model` took a `project_id` that could not be discovered or created over the MCP: `list_projects()` (owned + team-shared folders, `shared: true` on team ones, `model_count` counts SAVED models), `create_project(name, team_id?)` (201; names sanitized like model names), and `rename_project(project_id, name)` (owner-only). No delete - the API deliberately has none. `save_model`'s docstring now points at `list_projects` for discovering the id it accepts.
- **`unsave_model` (#673)** - the non-destructive inverse of `save_model`, for cap management at the 20-saved-models limit: releases the slot while the model stays addressable by hash (fetchable, renameable, re-saveable, visible via `list_models(include_unsaved=true)`). Idempotent. The docstring carries the two sharp edges: the unsaved pool is auto-pruned by *dashboard* model creation (10+ unsaved â†’ oldest hard-deleted), and unsaving a shared model hides it from recipients until re-saved.

### Changed

- **`create_model` docstring: saturation priors rewritten (issue #53).** The priors section now states the three mutually exclusive saturation-anchor forms explicitly, stops steering generalized_log users toward `half_saturation_*` (which overflows below `sat_shape_mean` 0.00097657 - exactly the near-log regime the family exists for), documents that `sat_shape_mean` MUST accompany `half_marginal_*` in the same override (#672), documents the new `effect_at_avg_mean/sd` coefficient coordinate (#671 - fractions, generalized_log-only, folded server-side; with `half_marginal_*` + `sat_shape_mean` it forms the full (x*, E, k) triple, the recommended generalized_log elicitation), and points at `model_config.priors_resolved` as the verification surface. Note: the issue's original premise was partially stale - `half_marginal_*`/`sat_shape_mean` were already documented by PR #39; this release syncs the doc with the new core semantics and fixes the residual steering.
- `get_model_results` docstring documents `priors_resolved`'s `overridden_fields` / `accepted_not_used` semantics (#643): a correctly spelled prior field can still be inert for the model's configuration, and the folded coordinates are never called inert.
- Contract test pins the four new endpoints; tool schema snapshot regenerated (29 tools).

<a id="022-&#226;-2026-08-25"></a>

## 0.2.2 (2026-08-25)

### Security

- **Bring-your-own-key on HTTP transports (issue #51).** Hosted deployments previously authenticated every caller's requests with the server's single env-configured key - the caller's `Authorization: Bearer` token (which the README told clients to send) was ignored, so anyone who could reach the URL acted as the shared internal account. Now, in HTTP/SSE mode each request uses **the caller's own bearer token** as the Simba API key: no token (or a malformed one) â†’ a structured 401 telling the caller to send `Authorization: Bearer simba_sk_...`, and there is deliberately **no fallback** to the env key. The credential rides a task-local ContextVar, so concurrent callers can never observe each other's keys - pinned by a concurrency test and a wire-level ASGI test asserting the env key never reaches the backend. stdio behavior is unchanged (`SIMBA_API_KEY` remains the local user's own key). In HTTP mode the shared client is additionally constructed **without** any default credential, so even a hypothetical code path that skipped the per-request gate fails closed with a 401 rather than authenticating as a shared identity. Deployment note - order matters: `MCP_INTERNAL_API_KEY` is still **required** by every simba-mcp release before 0.2.2; remove it only **after** the deployment's pin is on `simba-mcp>=0.2.2`, at which point it is unused.
- Streamable HTTP request-body limit raised from the SDK's 4 MiB default to 12 MiB so hosted `csv_content` uploads can actually carry the API's documented 10 MB CSV maximum (front proxies must allow the same - the hosted nginx `/mcp` location needs `client_max_body_size` â‰¥ 12m).

<a id="021-&#226;-2026-08-25"></a>

## 0.2.1 (2026-08-25)

### Added

- `get_model` and `delete_model` (issue #45), mirroring #658's model resource routes: `get_model` returns metadata + the create-time config echo for a model in ANY status - including failed models, with their error message - where `get_model_results` requires 'complete'. `delete_model` permanently deletes a FAILED model (any other status is a 409; the docstring says so plainly) and unlinks dependent VAR pointers. Scopes: `read:models` / `create:models`.
- Run history is reachable (issue #21): `list_runs(artifact="optimizer"|"scenario", ...)` lists a model's saved runs (pinned-first, newest-first) with paging - documenting two API sharp edges: `count` is the page length (not the total), and the optimizer `objective` is absent from summaries (fetch the run's `inputs` via `get_optimizer_results(run_id=...)`; profit runs carry the key, revenue runs omit it). `get_scenario_results` gains `run_id` - the scenario half of the by-run getter that #33 shipped for the optimizer - so back-to-back scenario runs can finally be disambiguated.
- Upload listing (issue #21): `list_uploads` (paging + case-insensitive filename filter; `count` here IS the true total) and `get_upload` (per-file detail including the `columns` [{name, dtype}] schema - enough to build `create_model` arguments without re-reading the CSV).
- `create_model` exposes the financial layer and the #26-scoped config options: top-level `operating_margin` / `operating_margin_column` (mutually exclusive; the column may be uniformly fractions (0,1] or percentages (1,100]; unlocks the `financials` section and automatic profit-optimizer margins - with an explicit warning that the API reads margin keys from the request ROOT and silently ignores them inside `config`), plus `config.attribution` (non-default values require `link="log"`; determines whether the Overlap column exists), `config.annual_discount_rate` (display-time PV discounting), `config.sampler` (strictly validated; cores 1-8), and `config.reporting_kernel` (`{"classes", "channel_classes"}` shape; affects only the cohort_ledger allocation). Defaults omit every new key - existing payloads are byte-identical. Four further accepted params (`config.sample_prior`, `config.base_share_prior`, scenario `scenario_space`/`periodicity`) are deliberately deferred with reasons pinned in the contract test (issue #49).
- Contract snapshot pins all new request parameters and endpoints; the tool schema snapshot is regenerated for the five new tools (25 total).
- `skills/` directory (issue #43): four workflow skills in the [Agent Skills](https://agentskills.io) format - `simba-mmm-workflow`, `simba-optimizer-runs`, `simba-prior-conventions`, `simba-var-workflow` - distilling the tool-use conventions (channel naming, Overlap/attribution gate, prior anchor families, VAR linking) into installable agent documentation, plus a README section. Repo artifacts only; no wire-surface change.

### Fixed

- Docstrings mislabeled the dashboard's default attribution convention: it is **aumann_shapley** for multiplicative models (since #509), not proportional_normalized. Three sites corrected; 0.2.0's changelog restated the error in passing. An agent picking a convention "to match the dashboard" now gets the right one - the wrong pick produces a channel table that silently fails to reconcile with a dashboard-built model.
- Unknown-artifact errors from `update_run` / `set_run_pinned` / `list_runs` now return the structured `{"error", "_status_code": 400}` payload instead of raising - SDK v2 masks raised exceptions to an info-free "Error executing tool ..." at the client, so a typo like `artifact="optimiser"` was a dead end with zero recovery guidance.
- New client wirings gained real HTTP-path tests (mock transport pinning URL/method/query) - the tool-level tests alone fully mocked the client, so a wrong route would have passed the whole suite.

<a id="020-&#226;-2026-08-25"></a>

## 0.2.0 (2026-08-25)

### Changed

- **Ported to MCP SDK v2** (`mcp>=2.1,<3`; issue #42): `FastMCP` â†’ `MCPServer`, v2 `Context[AppContext, Any]` annotations, transport options moved off the constructor onto the app builder/run kwargs. **No tool surface change** - all 20 tool bodies are untouched and a `tools/list` capture from a 0.1.2 install diffs empty against the ported build (names, descriptions, and input schemas identical).
- The server now speaks the 2026-07-28 stateless protocol revision alongside earlier ones automatically: `server/discover` answers without a handshake, and sessionless clients work against any worker. The `uvicorn --workers N` session-affinity hazard (a session created on one worker 404ing on another) is retired for stateless-revision clients.
- The #41 version workaround (`_mcp_server.version` assignment) is replaced by the v2 constructor's `version=` parameter. The handshake tests now also guard the v2 failure mode: an unversioned v2 server reports `""` rather than the SDK fallback.
- The lifespan now enters once per process under streamable HTTP (v1 entered it per session); the shared `SimbaAPIClient` is session-safe (server-wide internal key + stateless httpx pool) and the constraint is documented at the lifespan.
- The ASGI app opts out of the SDK's localhost-default DNS-rebinding protection (`host="0.0.0.0"`): the deployed server sits behind a reverse proxy with a public Host header, which the SDK's localhost allowlist would reject.
- Unexpected tool exceptions now reach clients as generic "Error executing tool ..." messages (SDK 2.1 behavior - the cause stays server-side). Simba API **status** errors were always structured payloads and are unaffected. Transport-level failures (backend unreachable/timeout after retries) previously *raised* - v1 forwarded the cause text to clients, v2 would mask it - so the client now returns them as a structured `{"error": ..., "_status_code": 503}` payload naming the cause, consistent with every other failure mode.
- **Downstream pin note:** mcp 2.1.x raises dependency floors - notably `pydantic>=2.12.0` (also `anyio>=4.9`, `sse-starlette>=3.0`, new `opentelemetry-api`, inert without an OTel SDK). A deployment that pins pydantic below 2.12 in the same environment (e.g. a shared backend image) must bump it in the same change as the simba-mcp pin or the image build fails with ResolutionImpossible.

### Fixed

- `run_optimizer` gamma docstring no longer inverts the semantics (issue #31): gamma is an uncertainty-aversion weight - 0 maximizes expected return (most aggressive), higher values penalize uncertainty (more conservative). The old text called 0 "conservative" and 1 "aggressive", contradicting both the objective (`mean âˆ’ gammaÂ·spread`) and its own next line. Also notes the dashboard's typical 0-0.1 range, and tags `alpha_sd`/`scalars`/`decay_lower`/`decay_upper` as legacy in `create_model`'s flat prior-field list.
- The `Overlap` emission gate is stated correctly in both docstrings that carry it (issue #32): Overlap requires `link="log"` AND `attribution="removal_lift"` (the API default). The 0.1.2 text claimed all multiplicative models add it and that absence means additive/pre-feature - false for aumann_shapley/shapley/proportional_normalized (the dashboard default), which allocate the interaction and close exactly without an Overlap column. A docstring guard test pins the corrected gate.
- `get_model_results` documents the four remaining undocumented sections (issue #27): `posterior_transforms` (importable transform-parameter posterior grid, keyed by activity column), `r_hat` (per-parameter R-hat over all posterior RVs, transform RVs included), `channel_map` (canonical name â†” activity/spend column mapping - the join key), and `cohort_ledger` (per-(channel, source-period) forward-allocation ledger with PV-discounted financials; `{available: false}` on pre-artifact models). All four re-verified against the live results route. Also documents that `financials.operating_margin_series` is a date-string-keyed dict, not a list. The section-list guard test now pins all 22 sections.
- README API host regression fixed (issue #25): all five example sites read `app.simba-mmm.com`, which does not serve the API (verified live: connection failure, while `demo.simba-mmm.com` answers). Swept back to `demo.simba-mmm.com` - the same regression 0.1.1 fixed - and a test now fails if a stale host reappears in the README.

<a id="012-&#226;-2026-08-25"></a>

## 0.1.2 (2026-08-25)

### Added

- `get_model_results` documents the `*_mean` keys the `mroi_summary` section carries on post-#629 fits (`mroi_mean`, `mroi_profit_mean`, `pv_kernel_mass_mean`, and the `allperiods_unweighted` / `spendweighted_active` variants). The median is the displayed headline; the mean is the statistic that reconciles with the marginal-revenue curve, because derivative and mean commute and the median has no such identity. Agents must feature-detect: there is no backfill, so the keys are absent on anything fitted earlier, and a mean cannot be recovered from a stored median and HDI. Documentation only - no tool surface, request parameter, or filtering behaviour changes.

- Model curation (#575): `create_model` gains `name` (honoured verbatim by the API; omitted â†’ generated `API_MMM_*` fallback, payload byte-identical), plus new tools `rename_model` (PATCH `/models/{hash}`) and `save_model` (POST `/models/{hash}/save` - files the model into a project so it appears in the default `list_models` listing and the dashboard's Saved Models; same saved-models cap as the dashboard, `error_type: "saved_limit"` at the cap). Contract snapshot pins all three surfaces.
- Saved-run curation (#576): `update_run` (PATCH rename/notes/tags - flips `auto_named` false permanently) and `set_run_pinned` (declarative, idempotent pin) over both artifacts (`optimizer` â†’ `/optimize/runs/{run_id}`, `scenario` â†’ `/scenario/runs/{run_id}`). Write scopes mirror creation: `optimize` / `scenario`. Contract snapshot pins the four route surfaces.
- `run_optimizer` exposes `group_bounds` (#570): joint budget constraints over channel sets in % of total budget, disjoint and feasibility-validated server-side; presence forces the slsqp engine and results gain `GroupBounds`/`GroupBoundsReport` columns. Contract snapshot pins the key.
- Long-term (VAR) models are now reachable through MCP (#569): `create_var_model` (endogenous/exogenous series, lags, forecast horizon, long-run-effects base/equity/horizon/ci, `var_priors`), plus `link_var_model`/`unlink_var_model` to attach a VAR to an MMM so `get_model_results` serves the `long_run_rollup` section. Contract snapshot pins all VAR request parameters.
- `set_contribution_groups`/`get_contribution_groups` (#436): persist the dashboard contributions-view driver groupings (colors, per-driver base adjustments, the `_channel_color_overrides` pseudo-group) next to the model via the new v1 route pair - with the explicit warning that this is NOT `create_model`'s adstock `channel_groups`. Contract snapshot pins the payload.

- `get_optimizer_results` accepts optional `run_id` (issue #33): with it, the tool fetches that specific optimization run via `GET /optimize/runs/{run_id}` - immune to later runs overwriting the model-level state, so pollers can reliably observe their own run's completion. Without it, behavior is unchanged (model-level latest). The docstring now documents the actual result surface and, critically, that the decision-math columns (`Revenue`/`ROI`, removal-lift counterfactual; `ObjectiveMarginal`) and the fitted-convention comparison columns (`OptimizedEvalRevenue`/`ROI`, `HistoricalRevenue`/`ROI`; `MroiAtOptimized` + 94% HDI bounds) answer different questions and must not be treated as interchangeable. Contract snapshot pins `run_id`.

- `create_model` exposes `control_reference` (#452, issue #28): per-control attribution reference points for multiplicative (`link="log"`) models - `{"control": "auto" | "absent" | "average" | "lowest" | "highest", "_default": ...}`, forwarded verbatim into `config.control_reference` on the same pattern as `channel_groups` (omitted when empty, so existing payloads are byte-identical). Fixes MCP-built multiplicative models silently getting unbounded control contributions (âˆ’157% of outcome) and a negative Base when a control never approaches zero. `get_model_results` documents the fit-time resolution reported back in `model_config.control_references` and the referenced control columns in `contributions`. Contract snapshot pins `config.control_reference`.

- `create_model` exposes the API's model-architecture options: `saturation_type` ("tanh"/"michaelis_menten"/"negative_exponential"/"generalized_log"), `transform_order` ("adstock_first"/"saturation_first"), and `link` ("identity" = additive, "log" = multiplicative Model Form). Defaults omit the keys, so existing payloads are byte-identical. Multiplicative, saturate-then-carry models are now reachable through MCP.
- `create_model` priors docstring documents the adstock/saturation prior-override fields the API already accepts: `half_life_lower`/`half_life_upper` (preferred over legacy decay bounds), `theta_mean`/`theta_sd` (delayed adstock), `dual_weight_mean`/`dual_weight_sd` (dual_geometric), `sat_shape_mean`/`sat_shape_sd` (generalized_log). These passed through before but were undiscoverable.
- `get_model_results` documents three previously undocumented sections - `posterior` (per-variable mean/sd/94% HDI/r_hat), `financials` (operating margin), `model_config` (resolved model specification) - plus the `Overlap` contribution column emitted by multiplicative models (negative shared-synergy reconciliation term; never a channel) and the `generalized_log` saturation family.
- `create_model` exposes `channel_groups` (adstock groups): named groups of channels that tie their carryover parameters - and optionally saturation - to one shared value (e.g. shared "Long"/"Short" carryover classes). Serialized only when non-empty. Requires an API with `config.channel_groups` support.
- Contract snapshot now pins `config.saturation_type`, `config.transform_order`, `config.link`, and `config.channel_groups` (snapshot re-reviewed against the core API as of 2026-08-09).

- `run_optimizer` now exposes the API's remaining optimizer options: `objective` ("revenue"/"profit"), `forward_margin`, `period_multiplier`, `include_historical_effect`, `enable_warm_start`. Profit optimization is now reachable through MCP; omitting the new params produces byte-identical payloads to 0.1.1 (issue #11).
- `upload_data` accepts `csv_path` (mutually exclusive with `csv_content`): the server reads the file directly, so large CSVs no longer transit the LLM conversation. Pre-flight existence/size checks; dataset name defaults to the file stem. Local (stdio) servers only - disabled on HTTP/SSE transports unless `SIMBA_MCP_ALLOW_LOCAL_FILES=1` (issue #14).
- `get_model_results` gains context-size controls for LLM use (issue #13): `format="csv"` (returns `{"format": "csv", "content": ...}`; the client now handles non-JSON responses instead of raising), `channels=[...]` client-side filtering (curve sections, decay_curves, saturation, channel_summary, coefficients, mroi_summary; name matching tolerates case/spaces and the `_activity`/`_spend` suffix), and `max_grid_points` downsampling of the 100-point curves (endpoints preserved). `contributions` is never filtered - its control columns are indistinguishable from channels client-side. Defaults unchanged.
- Parameter-completeness sweep vs API v1 (issue #15): `list_models` exposes `offset` (paging); `run_scenario` exposes `evaluate_holdout`, `skip_slicing`, `proxy_channels` (serialized only when non-default - existing payloads unchanged); `upload_data` exposes `filename`; `get_scenario_template` docstring documents the `operating_margin`, `variable_transforms`, and `variable_classification` response fields.
- Contract test (`tests/test_contract.py`) pinning the v1 request-parameter surface: it fails when a snapshot parameter isn't reachable through any MCP tool, with an `EXCLUDED_BY_DESIGN` list for the deliberate exclusions (API-key management). README documents that exclusion.
- Enriched MCP tool descriptions with inline gotchas (channel name matching, array requirements, NaN cleaning, async polling patterns) so AI agents get tips automatically.
- README: Gotchas & Tips section covering the 6 most common pitfalls.
- README: Common Errors table with causes and fixes.
- README: Direct API Access section with MCP vs API comparison, Python and curl quick-start examples.

### Fixed

- The MCP initialize handshake now reports simba-mcp's own package version instead of the mcp SDK's (issue #41). FastMCP 1.x accepts no version kwarg, and the low-level server falls back to `importlib.metadata.version("mcp")` when its version is unset - so clients saw the SDK version (e.g. `1.27.0`) as the server's.
- `create_model` likelihood docs listed `"negbinomial"`, which the API rejects - corrected to the canonical values: `normal`, `lognormal`, `logit`, `studentt`, `poisson`, `negativebinomial`, `quantile`.
- `get_model_results` docstring now documents all 14 API sections - previously `saturation`, `mroi_summary`, and `long_run_rollup` were undiscoverable - with per-section semantics (issue #12).
- `contributions` vs `coefficients` clarified: contributions are KPI/unit space (multiplier not applied); `coefficients` is the per-period per-channel revenue table.
- Channel-naming rule stated precisely in `get_model_results`, `run_optimizer`, and `run_scenario`: results/template keys are the channel's activity-column name, not `channels[].name`; plus a note that record dates are millisecond epoch integers.
- README: updated the channel-names gotcha and added a Results sections reference; snapshot test guards the section list against going stale.
- Upload size limit corrected: the API enforces **10 MB**, not the previously documented 50 MB. Docstring and README updated; oversized `csv_path` uploads fail fast with a clear message (issue #14).
- Row-minimum guidance no longer hardcodes "52 rows" - it defers to `get_data_schema` â†’ `x-simba-constraints.min_rows` and notes that the upload response's `warnings` field is authoritative (issue #14).

<a id="011-&#226;-2026-04-06"></a>

## 0.1.1 (2026-04-06)

### Fixed

- Updated API URL in README examples from `app.getsimba.ai` to `demo.simba-mmm.com` (Cursor IDE, Claude Code, and Claude API connector configs).

<a id="010-&#226;-2026-04-05"></a>

## 0.1.0 (2026-04-05)

### Added

- Initial release of the SIMBA MCP Server.
- 11 MCP tools: `get_data_schema`, `upload_data`, `list_models`, `create_model`, `get_model_status`, `get_model_results`, `run_optimizer`, `get_optimizer_results`, `get_scenario_template`, `run_scenario`, `get_scenario_results`.
- Async HTTP client (`SimbaAPIClient`) wrapping Simba API v1.
- Support for stdio, Streamable HTTP, and SSE transport modes.
- CLI entrypoint (`simba-mcp`).
- CI workflow (lint + test on Python 3.11/3.12/3.13).
- PyPI publish workflow on GitHub Release.
