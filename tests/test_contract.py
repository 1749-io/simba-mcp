"""API-surface contract test (issue #15).

Pins a snapshot of the Simba API v1 request parameters and asserts every one is
reachable through some MCP tool parameter — so tools can't silently trail the
API. When core adds a request parameter:

1. Add it to CONTRACT below (this is the reviewable act), pointing at the tool
   parameter that should carry it — the test now fails.
2. Expose it on the tool.

Parameters deliberately not exposed go in EXCLUDED_BY_DESIGN with a reason.

Snapshot source: the Simba public API v1 surface (ingest, results, models,
optimizer, scenario and project routes), reviewed 2026-08-26.
"""

import inspect
from pathlib import Path

from simba_mcp import api_client, server

# endpoint -> {api_request_param: "tool_name.tool_param"}
CONTRACT = {
    "GET /api/v1/models/{model_hash}/results (native curves)": {
        "model_hash": "show_response_curves.model_hash"
    },
    "GET /api/v1/models/{model_hash}/results (native decomposition)": {
        "model_hash": "show_decomposition.model_hash"
    },
    "GET /api/v1/models/{model_hash}/optimizer (native allocation)": {
        "model_hash": "show_optimizer_allocation.model_hash",
        "run_id": "show_optimizer_allocation.run_id",
    },
    "GET /api/v1/models/{hash}/test-priorities": {
        "model_hash": "recommend_incrementality_tests.model_hash",
        "budget": "recommend_incrementality_tests.budget",
        "hurdle": "recommend_incrementality_tests.hurdle",
        "limit": "recommend_incrementality_tests.limit",
    },
    "POST /api/v1/ingest": {
        "name": "upload_data.name",
        "filename": "upload_data.filename",
        "roles": "upload_data.roles",
        "X-Simba-Storage-Project": "upload_data.storage_project_id",
        "Idempotency-Key": "upload_data.idempotency_key",
    },
    "GET /api/v1/datasets/{id}/report": {
        "dataset_id": "get_data_report.dataset_id",
        "start": "get_data_report.start",
        "end": "get_data_report.end",
        "granularity": "get_data_report.granularity",
        "group_by": "get_data_report.group_by",
        "hierarchy": "get_data_report.hierarchy",
        "metrics": "get_data_report.metrics",
        "roles": "get_data_report.roles",
    },
    "GET /api/v1/datasets/{id}/validate": {
        "dataset_id": "validate_dataset.dataset_id",
    },
    "GET /api/v1/ingest": {
        "limit": "list_uploads.limit",
        "offset": "list_uploads.offset",
        "name": "list_uploads.name",
    },
    "GET /api/v1/ingest/{id}": {
        "file_id": "get_upload.file_id",
    },
    "GET /api/v1/models": {
        "include_unsaved": "list_models.include_unsaved",
        "limit": "list_models.limit",
        "offset": "list_models.offset",
    },
    "POST /api/v1/models": {
        "data_source": "create_model.uploaded_file_id",
        "date_column": "create_model.date_column",
        "kpi_column": "create_model.kpi_column",
        "hierarchy_column": "create_model.hierarchy_column",
        "channels": "create_model.channels",
        "multiplier_column": "create_model.multiplier_column",
        "control_columns": "create_model.control_columns",
        "total_media_effect": "create_model.total_media_effect",
        "priors": "create_model.priors",
        "config.trend": "create_model.trend",
        "config.seasonality": "create_model.seasonality",
        "config.seasonality_n": "create_model.seasonality_n",
        "config.weekly_seasonality_n": "create_model.weekly_seasonality_n",
        "config.seasonality_prior_scale": "create_model.seasonality_prior_scale",
        "config.intercept_prior": "create_model.intercept_prior",
        "config.intercept_lower": "create_model.intercept_lower",
        "config.intercept_upper": "create_model.intercept_upper",
        "config.likelihood": "create_model.likelihood",
        "config.saturation_type": "create_model.saturation_type",
        "config.transform_order": "create_model.transform_order",
        "config.link": "create_model.link",
        "config.channel_groups": "create_model.channel_groups",
        "config.control_reference": "create_model.control_reference",
        "config.attribution": "create_model.attribution",
        "config.annual_discount_rate": "create_model.annual_discount_rate",
        "config.sampler": "create_model.sampler",
        "config.currency": "create_model.currency",
        "config.hierarchical": "create_model.hierarchical",
        "config.pooling": "create_model.pooling",
        "config.trademark_channels": "create_model.trademark_channels",
        "config.variable_group_scopes": "create_model.variable_group_scopes",
        "operating_margin": "create_model.operating_margin",
        "operating_margin_column": "create_model.operating_margin_column",
        "name": "create_model.name",
        "calibration": "create_model.calibration",
    },
    "GET /api/v1/models/{hash}": {
        "model_hash": "get_model.model_hash",
    },
    "DELETE /api/v1/models/{hash}": {
        "model_hash": "delete_model.model_hash",
    },
    "PATCH /api/v1/models/{hash}": {
        "name": "rename_model.name",
        "currency": "rename_model.currency",
    },
    "POST /api/v1/models/{hash}/save": {
        "name": "save_model.name",
        "project_id": "save_model.project_id",
        "replace_model_hash": "save_model.replace_model_hash",
    },
    "POST /api/v1/models/{hash}/unsave": {
        "model_hash": "unsave_model.model_hash",
    },
    "GET /api/v1/projects": {
        # The endpoint takes no request parameters — pin reachability of the
        # tool itself via its context param.
        "(none)": "list_projects.ctx",
    },
    "POST /api/v1/projects": {
        "name": "create_project.name",
        "team_id": "create_project.team_id",
    },
    "PATCH /api/v1/projects/{id}": {
        "project_id": "rename_project.project_id",
        "name": "rename_project.name",
    },
    "POST /api/v1/models (model_type=var)": {
        "data_source": "create_var_model.uploaded_file_id",
        "date_column": "create_var_model.date_column",
        "config.endogenous_vars": "create_var_model.endogenous_vars",
        "config.exogenous_vars": "create_var_model.exogenous_vars",
        "config.lags": "create_var_model.lags",
        "config.forecast_horizon": "create_var_model.forecast_horizon",
        "config.base_variable": "create_var_model.base_variable",
        "config.equity_variables": "create_var_model.equity_variables",
        "config.lre_horizon": "create_var_model.lre_horizon",
        "config.lre_ci": "create_var_model.lre_ci",
        "config.var_priors": "create_var_model.var_priors",
        "name": "create_var_model.name",
    },
    "POST /api/v1/models/{hash}/link_var": {
        "var_model_hash": "link_var_model.var_model_hash",
        "channel_map": "link_var_model.channel_map",
    },
    "DELETE /api/v1/models/{hash}/link_var": {
        "model_hash": "unlink_var_model.model_hash",
    },
    "PUT /api/v1/models/{hash}/contribution-groups": {
        "contribution_groups": "set_contribution_groups.contribution_groups",
    },
    "GET /api/v1/models/{hash}/contribution-groups": {
        "model_hash": "get_contribution_groups.model_hash",
    },
    "GET /api/v1/models/{hash}/results": {
        "sections": "get_model_results.sections",
        "format": "get_model_results.format",
        "start": "get_model_results.start",
        "end": "get_model_results.end",
        "granularity": "get_model_results.granularity",
        "group": "get_model_results.group",
    },
    "POST /api/v1/models/{hash}/optimize": {
        "total_budget": "run_optimizer.total_budget",
        "num_periods": "run_optimizer.num_periods",
        "gamma": "run_optimizer.gamma",
        "currency": "run_optimizer.currency",
        "bounds": "run_optimizer.bounds",
        "laydown_weights": "run_optimizer.laydown_weights",
        "period_cpm": "run_optimizer.period_cpm",
        "objective": "run_optimizer.objective",
        "forward_margin": "run_optimizer.forward_margin",
        "target_value": "run_optimizer.target_value",
        "min_budget": "run_optimizer.min_budget",
        "period_multiplier": "run_optimizer.period_multiplier",
        "include_historical_effect": "run_optimizer.include_historical_effect",
        "enable_warm_start": "run_optimizer.enable_warm_start",
        "optimizer_engine": "run_optimizer.optimizer_engine",
        "sigma_penalty": "run_optimizer.sigma_penalty",
        "group_bounds": "run_optimizer.group_bounds",
    },
    "GET /api/v1/models/{hash}/optimize/runs": {
        "limit": "list_runs.limit",
        "offset": "list_runs.offset",
    },
    "GET /api/v1/models/{hash}/scenario/runs": {
        "limit": "list_runs.limit",
        "offset": "list_runs.offset",
    },
    "GET /api/v1/models/{hash}/optimize/runs/{run_id}": {
        "run_id": "get_optimizer_results.run_id",
    },
    "GET /api/v1/models/{hash}/scenario/runs/{run_id}": {
        "run_id": "get_scenario_results.run_id",
    },
    "PATCH /api/v1/models/{hash}/optimize/runs/{run_id}": {
        "name": "update_run.name",
        "notes": "update_run.notes",
        "tags": "update_run.tags",
    },
    "POST /api/v1/models/{hash}/optimize/runs/{run_id}/pin": {
        "pinned": "set_run_pinned.pinned",
    },
    "PATCH /api/v1/models/{hash}/scenario/runs/{run_id}": {
        "name": "update_run.name",
        "notes": "update_run.notes",
        "tags": "update_run.tags",
    },
    "POST /api/v1/models/{hash}/scenario/runs/{run_id}/pin": {
        "pinned": "set_run_pinned.pinned",
    },
    "POST /api/v1/models/{hash}/scenario/template": {
        "periods_forward": "get_scenario_template.periods_forward",
    },
    "POST /api/v1/models/{hash}/scenario": {
        "scenario_data": "run_scenario.scenario_data",
        "spend_metadata": "run_scenario.spend_metadata",
        "rebuild_model": "run_scenario.rebuild_model",
        "evaluate_holdout": "run_scenario.evaluate_holdout",
        "skip_slicing": "run_scenario.skip_slicing",
        "proxy_channels": "run_scenario.proxy_channels",
    },
    "POST /api/v1/pipelines/{ref}/runs": {
        "pipeline_ref": "run_pipeline.pipeline_ref",
        "start_date": "run_pipeline.start_date",
        "end_date": "run_pipeline.end_date",
    },
    "GET /api/v1/pipelines/{ref}/runs/{run_id}": {
        "pipeline_ref": "get_pipeline_run.pipeline_ref",
        "run_id": "get_pipeline_run.run_id",
    },
    "PUT /api/v1/pipelines/{ref}/schedule": {
        "pipeline_ref": "set_pipeline_schedule.pipeline_ref",
        "cadence": "set_pipeline_schedule.cadence",
        "hour_utc": "set_pipeline_schedule.hour_utc",
        "weekday": "set_pipeline_schedule.weekday",
        "enabled": "set_pipeline_schedule.enabled",
    },
    "GET /api/v1/campaigns": {
        "model": "list_campaigns.model_hash",
        "platform": "list_campaigns.platform",
        "unmapped_only": "list_campaigns.unmapped_only",
        "start": "list_campaigns.start",
        "end": "list_campaigns.end",
        "limit": "list_campaigns.limit",
        "cursor": "list_campaigns.cursor",
    },
    "GET /api/v1/campaigns/report": {
        "model": "get_campaign_report.model_hash",
        "start": "get_campaign_report.start",
        "end": "get_campaign_report.end",
        "granularity": "get_campaign_report.granularity",
        "group_by": "get_campaign_report.group_by",
        "platform": "get_campaign_report.platform",
        "channel": "get_campaign_report.channel",
        "campaign_id": "get_campaign_report.campaign_id",
        "metrics": "get_campaign_report.metrics",
    },
    "GET /api/v1/campaigns/incrementality": {
        "model": "get_campaign_incrementality.model_hash",
        "start": "get_campaign_incrementality.start",
        "end": "get_campaign_incrementality.end",
        "level": "get_campaign_incrementality.level",
    },
    "GET /api/v1/campaigns/marginal": {
        "model": "get_campaign_marginal_returns.model_hash",
        "start": "get_campaign_marginal_returns.start",
        "end": "get_campaign_marginal_returns.end",
        "level": "get_campaign_marginal_returns.level",
    },
    "POST /api/v1/campaigns/daily-budgets": {
        "model": "recommend_campaign_budgets.model_hash",
        "observation_window": "recommend_campaign_budgets.observation_window",
        "currency": "recommend_campaign_budgets.currency",
        "channel_daily_budgets": "recommend_campaign_budgets.channel_daily_budgets",
        "optimizer_run_id": "recommend_campaign_budgets.optimizer_run_id",
        "level": "recommend_campaign_budgets.level",
        "max_step_fraction": "recommend_campaign_budgets.max_step_fraction",
        "bounds": "recommend_campaign_budgets.bounds",
        "expected_context_key": "recommend_campaign_budgets.expected_context_key",
    },
    "POST /api/v1/campaigns/bid-targets": {
        "model": "recommend_campaign_bid_targets.model_hash",
        "observation_window": "recommend_campaign_bid_targets.observation_window",
        "currency": "recommend_campaign_bid_targets.currency",
        "target_iroas": "recommend_campaign_bid_targets.target_iroas",
        "channel_target_iroas": "recommend_campaign_bid_targets.channel_target_iroas",
        "level": "recommend_campaign_bid_targets.level",
        "max_step_fraction": "recommend_campaign_bid_targets.max_step_fraction",
        "bounds": "recommend_campaign_bid_targets.bounds",
        "expected_context_key": "recommend_campaign_bid_targets.expected_context_key",
    },
    "PUT /api/v1/campaigns/map": {
        "model": "set_campaign_mapping.model_hash",
        "rows": "set_campaign_mapping.rows",
        "tolerance": "set_campaign_mapping.tolerance",
    },
    "GET /api/v1/projects/{id}/incrementality-tests": {
        "project_id": "list_incrementality_tests.project_id",
        "type": "list_incrementality_tests.type",
        "status": "list_incrementality_tests.status",
        "channel": "list_incrementality_tests.channel",
        "limit": "list_incrementality_tests.limit",
        "cursor": "list_incrementality_tests.cursor",
    },
    "POST /api/v1/projects/{id}/incrementality-tests": {
        "project_id": "create_incrementality_test.project_id",
        "record": "create_incrementality_test.record",
    },
    "POST /api/v1/projects/{id}/incrementality-tests/import": {
        "project_id": "import_incrementality_tests.project_id",
        "source": "import_incrementality_tests.source",
        "content": "import_incrementality_tests.content",
        "dry_run": "import_incrementality_tests.dry_run",
        "defaults": "import_incrementality_tests.defaults",
        "overrides": "import_incrementality_tests.overrides",
    },
    "GET /api/v1/incrementality-tests/{id}": {
        "test_id": "get_incrementality_test.test_id",
        "version": "get_incrementality_test.version",
    },
    "POST /api/v1/models/{hash}/test-designs": {
        "model_hash": "design_incrementality_test.model_hash",
        "submission_key": "design_incrementality_test.submission_key",
        "channel": "design_incrementality_test.channel",
        "design_type": "design_incrementality_test.design_type",
        "intervention": "design_incrementality_test.intervention",
        "inference": "design_incrementality_test.inference",
        "geo": "design_incrementality_test.geo",
    },
    "GET /api/v1/models/{hash}/test-designs/{calculation_id}": {
        "model_hash": "get_incrementality_test_design.model_hash",
        "calculation_id": "get_incrementality_test_design.calculation_id",
    },
    "POST /api/v1/models/{hash}/test-designs/{calculation_id}/save": {
        "model_hash": "save_incrementality_test_design.model_hash",
        "calculation_id": "save_incrementality_test_design.calculation_id",
        "project_id": "save_incrementality_test_design.project_id",
        "name": "save_incrementality_test_design.name",
    },
    "GET /api/v1/incrementality-tests/{id}/calibration": {
        "test_id": "get_incrementality_test.test_id",
        "model_hash": "get_incrementality_test.model_hash",
        "version": "get_incrementality_test.version",
        "channel": "get_incrementality_test.channel",
        "confirm_kpi": "get_incrementality_test.confirm_kpi",
    },
}

# api_param -> reason it is intentionally unreachable via MCP
EXCLUDED_BY_DESIGN = {
    "PUT /api/v1/campaigns/source": "Registering a pipeline as the campaign facts source binds "
    "data whose credentials the agent cannot see; a human registers it in the app.",
    "DELETE /api/v1/campaigns/source/{pipeline}": "See PUT /api/v1/campaigns/source.",
    "GET /api/v1/campaigns/source": "See PUT /api/v1/campaigns/source.",
    "GET /api/v1/campaigns/map": "set_campaign_mapping returns the same report, and "
    "list_campaigns carries each campaign's channel and suggestion.",
    "POST /api/v1/keys": "API-key management is session-auth only; an MCP tool "
    "holding one key must not mint or revoke keys.",
    "GET /api/v1/keys": "See POST /api/v1/keys.",
    "DELETE /api/v1/keys/{id}": "See POST /api/v1/keys.",
    # Deferred (tracked in issue #49) — accepted by the API but not yet
    # exposed; each needs its semantics documented before agents get it:
    "POST /api/v1/models config.sample_prior": "Deferred: prior-predictive "
    "mode (#395) returns a different artifact class than a fitted model; "
    "needs its own workflow docs before exposure (issue #49).",
    "POST /api/v1/models config.base_share_prior": "Deferred: elicited "
    "base-share prior (#442) is a strictly-validated nested object with "
    "elicitation semantics to document first (issue #49).",
    "POST /api/v1/models/{hash}/scenario scenario_space": "Deferred: raw- "
    "vs model-space flag (#573) silently changes how scenario rows are "
    "transformed — semantics-changing, document before exposing (issue #49).",
    "POST /api/v1/models/{hash}/scenario periodicity": "Deferred: scenario "
    "periodicity override; document interaction with the model's own "
    "periodicity first (issue #49).",
    "PATCH /api/v1/incrementality-tests/{id}": "Deferred: editing a recorded "
    "test replaces a shared, versioned record other models may cite; add when "
    "an agent needs it (issue #34).",
    "GET /api/v1/incrementality-tests/{id}/versions": "Deferred with PATCH: the "
    "version list matters once agents can edit (issue #34).",
    "DELETE /api/v1/incrementality-tests/{id}": "Deferred: retiring removes a "
    "test from every project member's list; add when an agent needs it (issue #34).",
    "POST /api/v1/incrementality-tests/preview": "The web wizard's preview for an "
    "unsaved model; agents derive through get_incrementality_test(model_hash=...) "
    "or create_model(calibration=...).",
    "POST /api/v1/models/{hash}/test-designs/{calculation_id}/cancel": "An unpolled "
    "test-design calculation completes on its own and saves nothing, so an agent has "
    "no reason to cancel it; cancellation serves the web dialog. Study runs expose "
    "cancel because a run holds a fit slot; this calculation does not.",
    "GET /api/v1/models/{hash}/test-designs": "Not exposed in this version: the agent "
    "holds the calculation_id it submitted and reads it with "
    "get_incrementality_test_design; recovery after a lost response reuses the "
    "submission_key.",
}


def _tool_params(tool_name: str) -> set[str]:
    fn = getattr(server, tool_name)
    return set(inspect.signature(fn).parameters)


class TestContract:
    def test_chart_and_results_steer_interpretation_to_the_same_read(self):
        import anyio

        sections = 'sections="mroi_summary,saturation,decay_summary"'
        for mode in ("legacy", "compact"):
            tools = anyio.run(server.create_server(mode).list_tools)
            descriptions = {t.name: " ".join(t.description.split()) for t in tools}
            chart = descriptions["show_response_curves"]
            results = descriptions["get_model_results"]
            assert "get_model_results" in chart and sections in chart
            assert "display" in chart and "interpret" in chart
            assert sections in results
            for rule in (
                "mroi_mean",
                "mroi_hdi_3 > 1",
                "mroi_hdi_97 < 1",
                "inconclusive",
                "missing bounds",
                "marginal_curves",
                "log link",
                "A curve crossing need not be a headline crossing",
                "synthetic_demo only",
                "hdi_3% and hdi_97%",
            ):
                assert rule in results, (mode, rule)

    def test_curve_interpretation_is_discoverable_in_both_catalogues(self):
        from simba_mcp.catalogue import COMPACT

        for description in (
            inspect.getdoc(server.get_model_results),
            COMPACT["get_model_results"].text,
        ):
            words = " ".join(description.split())
            for term in (
                'sections="mroi_summary,saturation,decay_summary"',
                "central 90% interval",
                "94% HDI",
                "peak observed spend per channel",
                "max_spend_factor_basis",
                "carryover_basis",
                "summed_adstock_lags",
            ):
                assert term in words

    def test_group_limit_is_disclosed_in_both_model_catalogues(self):
        from simba_mcp.catalogue import COMPACT

        for description in (inspect.getdoc(server.create_model), COMPACT["create_model"].text):
            words = " ".join(description.split())
            assert "300 distinct groups per model" in words
            assert "Enterprise may agree a different limit" in words
            assert "Filter or combine groups" in words

        assert "hierarchical_group_limit" in inspect.getdoc(server.create_model)
        guide = (
            Path(__file__).resolve().parents[1]
            / "src/simba_mcp/guidance/content/simba-mmm-workflow/references/building.md"
        ).read_text(encoding="utf-8")
        assert "hierarchical_group_limit" in guide
        assert "filter or combine" in guide

    def test_group_limit_recovery_uses_server_code_and_keeps_the_count(self):
        from simba_mcp.errors import api_error
        from simba_mcp.outcomes import ERROR_CODES

        message = "This model has 301 distinct groups. Your plan allows up to 300 groups."
        for key in ("code", "error_type"):
            result = api_error(400, {key: "hierarchical_group_limit", "error": message})
            assert result["_status_code"] == 400
            assert result["error"] == message
            assert result["_error_code"] == "hierarchical_group_limit"
            assert result["_error_code"] in ERROR_CODES
            assert "Filter or combine groups" in result["_next_action"]

    def test_every_contract_param_reachable(self):
        missing = []
        for endpoint, mapping in CONTRACT.items():
            for api_param, target in mapping.items():
                tool_name, _, tool_param = target.partition(".")
                if tool_param not in _tool_params(tool_name):
                    missing.append(f"{endpoint} param {api_param!r} -> {target}")
        assert not missing, (
            "API v1 request parameters unreachable through MCP tools:\n  " + "\n  ".join(missing)
        )

    def test_contract_tools_exist(self):
        for mapping in CONTRACT.values():
            for target in mapping.values():
                tool_name = target.partition(".")[0]
                assert hasattr(server, tool_name), f"unknown tool {tool_name!r}"

    def test_exclusions_have_reasons(self):
        for endpoint, reason in EXCLUDED_BY_DESIGN.items():
            assert len(reason) > 10, f"exclusion {endpoint!r} needs a real reason"

    def test_public_claims_in_tool_docstrings_and_auth_help(self):
        doc = inspect.getdoc(server.create_model) or ""
        assert "daily data only" in doc
        assert "Omit intercept settings and seasonality_prior_scale" in doc
        assert "automatic seasonality detection" not in doc
        for likelihood in (
            '"normal"',
            '"lognormal"',
            '"logit"',
            '"studentt"',
            '"poisson"',
            '"negativebinomial"',
        ):
            assert likelihood in doc, (
                f"create_model docstring missing shipped likelihood {likelihood}"
            )
        assert '"quantile"' in doc and "HTTP 400" in doc
        assert "rejected with HTTP 400" in doc
        assert "margin key inside" in doc
        assert "at least 2" in doc and "hierarchical=True" in doc
        assert "Only valid when hierarchical=True" in doc
        assert "trademark_channels" in doc
        assert "variable_group_scopes" in doc
        assert "do not support channel_groups or lift-test calibration" not in doc
        assert "unit multiplier 1.0" in doc
        assert "may reuse a column from control_columns" in doc
        assert "optional spend_column" in " ".join(doc.split())
        assert '"aumann_shapley"' in doc
        assert "removal_lift (the API" not in doc and '"removal_lift" (the API' not in doc
        assert 'require attribution="removal_lift"' not in doc
        assert "reporting_kernel" not in doc
        assert "cohort_ledger" not in doc

        var_doc = inspect.getdoc(server.create_var_model) or ""
        assert "lre_horizon: Long-run effects horizon in weeks" in var_doc

        results_doc = inspect.getdoc(server.get_model_results) or ""
        assert "aumann_shapley" in results_doc
        assert 'attribution="removal_lift" (the API' not in results_doc
        assert "cohort_ledger" not in results_doc

        for help_text in (api_client.AUTH_HELP, api_client.HTTP_AUTH_HELP):
            assert "require team approval" in help_text
            assert "no approval step" not in help_text.lower()
            assert "https://calendly.com/1749-info/" in help_text
            assert "niall-oulton" not in help_text.lower()

        pkg_root = Path(api_client.__file__).resolve().parent
        for py_file in pkg_root.rglob("*.py"):
            text = py_file.read_text(encoding="utf-8")
            assert "niall-oulton" not in text.lower(), (
                f"Retired personal Calendly link found in {py_file.relative_to(pkg_root)}"
            )

    def test_org_ai_policy_and_entitlement_error_codes_return_plain_next_actions(self):
        from simba_mcp.errors import api_error
        from simba_mcp.outcomes import ERROR_CODES

        ai_err = api_error(
            403,
            {
                "error": "AI assistant access is disabled by your organization policy.",
                "code": "ai_disabled_by_org",
            },
        )
        assert ai_err["_error_code"] == "ai_disabled_by_org"
        assert "Teams > Organizations" in ai_err["_next_action"]
        assert "programmatic API key" in ai_err["_next_action"]
        assert "ai_disabled_by_org" in ERROR_CODES

        plan_err = api_error(403, {"error": "Plan required.", "code": "mcp_plan_required"})
        assert plan_err["_error_code"] == "mcp_plan_required"
        assert "Platform + AI Agent MCP" in plan_err["_next_action"]
        assert "mcp_plan_required" in ERROR_CODES

        throttled = api_error(
            429,
            {
                "error": "Your organization has limited compute capacity. Retry in a minute.",
                "code": "compute_throttled",
                "retry_after_seconds": 60,
            },
        )
        assert throttled["_error_code"] == "compute_throttled"
        assert "retry_after_seconds" in throttled["_next_action"]
        assert "compute_throttled" in ERROR_CODES

        queue_err = api_error(
            400,
            {"error": "Training queue full.", "error_type": "queue_limit"},
        )
        assert queue_err["_error_code"] == "queue_limit"
        assert "concurrency slot" in queue_err["_next_action"]
        assert "queue_limit" in ERROR_CODES

        sub_err = api_error(
            402,
            {"error": "Trial limit reached.", "error_type": "subscription_limit"},
        )
        assert sub_err["_error_code"] == "subscription_limit"
        assert "Stop retrying" in sub_err["_next_action"]
        assert "subscription_limit" in ERROR_CODES

        rate_err = api_error(429, {"status": "error", "message": "Too many requests."})
        assert rate_err["_error_code"] == "rate_limited"
        assert "Retry-After" in rate_err["_next_action"]

        # Existing error_type values outside NEXT_ACTIONS keep their released status-derived code.
        saved_err = api_error(
            400, {"error": "Project saved model cap reached.", "error_type": "project_model_limit"}
        )
        assert saved_err["_error_code"] == "invalid_request"

    def test_security_md_supported_version_matches_pyproject(self):
        import tomllib

        repo_root = Path(__file__).resolve().parents[1]
        pyproject = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
        version = pyproject["project"]["version"]
        major, minor, *_ = version.split(".")
        expected_minor = f"{major}.{minor}.x"

        security_md = (repo_root / "SECURITY.md").read_text(encoding="utf-8")
        supported_rows = [
            [cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in security_md.splitlines()
            if line.strip().startswith("|")
        ]
        yes_versions = {
            row[0] for row in supported_rows if len(row) >= 2 and row[1].lower() == "yes"
        }
        assert expected_minor in yes_versions, (
            f"SECURITY.md must list current minor line {expected_minor!r} as supported "
            f"(found: {sorted(yes_versions)})"
        )
        assert not ({"0.4.x", "0.3.x"} & yes_versions), (
            f"SECURITY.md still lists retired version lines as supported: {sorted(yes_versions)}"
        )
