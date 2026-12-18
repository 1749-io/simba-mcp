"""Tests for the MCP server layer â€” tool registration, metadata, and lifespan."""

import importlib.metadata
import os
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

import anyio
import pytest

from simba_mcp import runtime
from simba_mcp.server import AppContext, app_lifespan, create_server, mcp
from simba_mcp.tools import data as data_tools


def _list_tools():
    """Snapshot the registered tools via the public (async) v2 listing."""
    return anyio.run(mcp.list_tools)


EXPECTED_TOOLS = [
    "show_response_curves",
    "show_decomposition",
    "show_optimizer_allocation",
    "recommend_incrementality_tests",
    "get_workflow_guidance",
    "publish_recipe_draft",
    "get_recipe_revision_authoring",
    "get_recipe_draft_template",
    "create_recipe_draft",
    "get_recipe_draft",
    "list_recipe_drafts",
    "update_recipe_draft",
    "get_backend_capabilities",
    "compare_study_runs",
    "list_studies",
    "create_study",
    "get_study",
    "get_study_overview",
    "get_launch_eligibility",
    "update_study",
    "list_study_recipes",
    "create_study_recipe",
    "revise_study_recipe",
    "get_recipe_revision",
    "diff_recipe_revisions",
    "refreeze_recipe_revision",
    "validate_study_recipe",
    "launch_study_run",
    "list_study_runs",
    "get_study_run",
    "cancel_study_run",
    "list_quality_policies",
    "diff_quality_policies",
    "get_quality_policy",
    "create_quality_policy",
    "retire_quality_policy",
    "evaluate_study_run",
    "list_study_evaluations",
    "list_study_decisions",
    "get_study_champion",
    "get_study_prediction_access",
    "get_study_validation_resolutions",
    "declare_study_holdout_use",
    "assess_study_validation_pair",
    "recommend_study_run",
    "adopt_model_into_study",
    "get_data_report",
    "validate_dataset",
    "get_data_schema",
    "upload_data",
    "list_uploads",
    "list_pipelines",
    "list_pipeline_versions",
    "run_pipeline",
    "get_pipeline_run",
    "set_pipeline_schedule",
    "list_incrementality_tests",
    "get_incrementality_test",
    "create_incrementality_test",
    "import_incrementality_tests",
    "design_incrementality_test",
    "get_incrementality_test_design",
    "save_incrementality_test_design",
    "get_upload",
    "list_models",
    "create_model",
    "get_model",
    "delete_model",
    "list_runs",
    "create_var_model",
    "link_var_model",
    "unlink_var_model",
    "set_contribution_groups",
    "get_contribution_groups",
    "rename_model",
    "save_model",
    "unsave_model",
    "list_projects",
    "create_project",
    "rename_project",
    "get_model_status",
    "get_model_results",
    "run_optimizer",
    "get_optimizer_results",
    "get_scenario_template",
    "run_scenario",
    "get_scenario_results",
    "update_run",
    "set_run_pinned",
    "list_campaigns",
    "get_campaign_report",
    "get_campaign_incrementality",
    "get_campaign_marginal_returns",
    "recommend_campaign_budgets",
    "recommend_campaign_bid_targets",
    "set_campaign_mapping",
]


class TestToolRegistration:
    def test_all_tools_registered(self):
        """All expected tools are registered on the mcp instance."""
        registered = {t.name for t in _list_tools()}
        assert registered == set(EXPECTED_TOOLS)

    def test_tool_count(self):
        """Exactly len(EXPECTED_TOOLS) tools are registered."""
        assert len(_list_tools()) == len(EXPECTED_TOOLS)

    def test_every_tool_has_description(self):
        """Every registered tool has a non-empty description."""
        for tool in _list_tools():
            assert tool.description, f"Tool {tool.name!r} has no description"


class TestHandshakeVersion:
    """The initialize handshake reports simba-mcp's own version, not the mcp SDK's (issue #41)."""

    def test_server_version_matches_installed_metadata(self):
        opts = mcp._lowlevel_server.create_initialization_options()
        assert opts.server_version == importlib.metadata.version("simba-mcp")

    def test_server_version_is_not_empty(self):
        """Regression guard for the v2 failure mode: an MCPServer constructed
        without version= reports "" (not the SDK fallback v1 had), so losing
        the kwarg would silently undo #41 in a new way."""
        opts = mcp._lowlevel_server.create_initialization_options()
        assert opts.server_version not in ("", None)

    def test_server_version_is_not_the_sdk_fallback(self):
        """Regression: v1 fell back to the mcp SDK's own package version; the
        handshake must never report that again."""
        opts = mcp._lowlevel_server.create_initialization_options()
        assert opts.server_version != importlib.metadata.version("mcp")


class TestResultsSectionsDoc:
    """Guard against the get_model_results section list going stale (issue #12)."""

    # Every section the API's results endpoint can serve must be discoverable
    # from the tool description â€” for agent-driven use the docstring IS the API.
    API_SECTIONS: ClassVar[list[str]] = [
        "channel_summary",
        "contributions",
        "coefficients",
        "params",
        "decay_curves",
        "response_curves",
        "marginal_curves",
        "saturation",
        "mroi_summary",
        "mroi_periods",
        "model_stats",
        "actual_vs_model",
        "long_run_rollup",
        "optimizer",
        "predictions",
        "prediction_window",
        "posterior",
        "posterior_transforms",
        "r_hat",
        "financials",
        "cohort_ledger",
        "model_config",
        "channel_map",
        "hierarchical",
    ]

    def _description(self, name):
        tool = next(t for t in _list_tools() if t.name == name)
        return tool.description

    def test_all_sections_documented(self):
        """Require the bullet form `- section_name:` so a name mentioned in
        passing (e.g. 'optimizer' inside another sentence) doesn't false-pass."""
        desc = self._description("get_model_results")
        missing = [s for s in self.API_SECTIONS if f"- {s}:" not in desc]
        assert not missing, (
            f"Sections missing as `- name:` bullets from get_model_results docstring: {missing}"
        )

    def test_activity_column_naming_rule_documented(self):
        """The activity-column key rule must appear in every tool that consumes
        channel keys."""
        for name in ("get_model_results", "run_optimizer", "run_scenario"):
            desc = self._description(name)
            assert "activity" in desc.lower() and "channels[].name" in desc, (
                f"{name} docstring must state that results/template keys are the "
                "activity-column names, not channels[].name"
            )

    def test_overlap_gate_states_attribution_convention(self):
        """Issue #32: Overlap is emitted only when link="log" AND
        attribution="removal_lift". Every docstring that mentions Overlap must
        carry the convention gate, or agents read its absence as 'additive
        model' on the dashboard-default conventions."""
        for name in ("create_model", "get_model_results"):
            desc = self._description(name)
            assert "Overlap" in desc, name
            assert "removal_lift" in desc, (
                f"{name} docstring mentions Overlap without the removal_lift "
                "attribution gate (issue #32)"
            )


class TestStudyQuestionGuidance:
    """jellyfish #812/#813: the guidance for the study question travels on the
    parameter schema an agent reads, not only in the tool docstring."""

    def _schema(self, name):
        return next(t for t in _list_tools() if t.name == name).input_schema

    def test_question_parameter_carries_description_and_examples(self):
        for tool in ("create_study", "update_study"):
            question = self._schema(tool)["properties"]["question"]
            assert "never executed" in question["description"], tool
            assert "quality policy" in question["description"], tool
            assert len(question.get("examples", [])) == 3, tool

    def test_context_is_optional_and_descriptive(self):
        for tool in ("create_study", "update_study"):
            schema = self._schema(tool)
            assert "context" not in schema["required"], tool
            assert "Not rules" in schema["properties"]["context"]["description"], tool

    def test_lifecycle_limits_are_stated(self):
        descriptions = {t.name: t.description for t in _list_tools()}
        assert "Does not launch models" in descriptions["create_study"]
        assert "412" in descriptions["update_study"]
        assert "descriptive text" in descriptions["get_study"]


class TestReadmeHost:
    """Issue #25: the canonical API host is demo.simba-mmm.com â€” verified live
    (app.simba-mmm.com does not answer). README examples regressed twice."""

    def test_no_stale_api_hosts_in_readme(self):
        readme = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
        for stale in ("app.simba-mmm.com", "app.getsimba.ai"):
            assert stale not in readme, (
                f"Stale API host {stale!r} found in README.md â€” the canonical "
                "host is demo.simba-mmm.com (issue #25)"
            )


class TestToolSchemaSnapshot:
    """Pin the wire-visible tool surface (issue #42's parity invariant): the
    committed snapshot was captured from the published 0.1.2 build and must
    stay byte-identical unless a PR deliberately changes a tool schema."""

    def test_input_schemas_match_snapshot(self):
        import json

        snap = json.loads(
            (Path(__file__).resolve().parent / "tool_schema_snapshot.json").read_text(
                encoding="utf-8"
            )
        )
        live = {t.name: t.input_schema for t in _list_tools()}
        assert live == snap, (
            "Tool input schemas drifted from tests/tool_schema_snapshot.json â€” "
            "if intentional, regenerate the snapshot in the same PR"
        )


class TestAsgiApp:
    """The deployed entrypoint (uvicorn simba_mcp.server:app): the lazy module
    attr must build a stateless, JSON-response app serving at "/" â€” previously
    asserted by nothing but the staging deploy."""

    def test_lazy_app_serves_stateless_json_at_root(self, monkeypatch):
        from starlette.testclient import TestClient

        import simba_mcp.server as srv

        monkeypatch.setenv("SIMBA_API_KEY", "sk_test")
        monkeypatch.setenv("SIMBA_API_URL", "http://test:9999")
        # _create_app flips the module-global HTTP-mode flag; register the
        # current value with monkeypatch so it is restored after the test.
        monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)

        app = srv.app  # lazy module __getattr__ â€” the uvicorn target
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        with TestClient(app) as client:
            init = client.post(
                "/",
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "test", "version": "0"},
                    },
                },
                headers=headers,
            )
            assert init.status_code == 200
            # json_response=True: plain JSON body, not SSE framing
            assert init.headers["content-type"].startswith("application/json")
            info = init.json()["result"]["serverInfo"]
            assert info["version"] == importlib.metadata.version("simba-mcp")
            # stateless_http=True: no session header required on the next call
            tools = client.post(
                "/",
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                headers=headers,
            )
            assert tools.status_code == 200
            assert len(tools.json()["result"]["tools"]) == len(EXPECTED_TOOLS)


class TestMainTransportKwargs:
    """v2 moved transport config off Settings onto run() kwargs â€” the CLI HTTP
    path must pass stateless_http/json_response itself (Bugbot on PR #47) or
    it silently reverts to stateful sessions, unlike the deployed ASGI app."""

    def _run_main(self, monkeypatch, argv):
        import sys

        import simba_mcp.__main__ as entry

        # main() flips the module-global HTTP-mode flag for http/sse â€” since
        # #51 that flag gates auth behavior, so register it for restore.
        monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)
        calls = {}
        monkeypatch.setattr(entry.mcp, "run", lambda **kw: calls.update(kw))
        monkeypatch.setattr(sys, "argv", ["simba-mcp", *argv])
        entry.main()
        return calls

    def test_streamable_http_is_stateless_json(self, monkeypatch):
        import simba_mcp.server as srv

        calls = self._run_main(
            monkeypatch, ["--transport", "streamable-http", "--host", "1.2.3.4", "--port", "9001"]
        )
        assert calls == {
            "transport": "streamable-http",
            "host": "1.2.3.4",
            "port": 9001,
            "json_response": True,
            "stateless_http": True,
            "max_request_body_size": srv.MAX_REQUEST_BODY_BYTES,
        }
        # The flag gates BYOK auth AND csv_path denial (#51 review): losing
        # set_http_mode(True) here would silently revert network callers to
        # the shared env identity with zero other test signal.
        assert runtime._serving_http is True

    def test_body_limit_covers_the_api_upload_cap(self):
        """Every HTTP entry point must allow a legal csv_content upload: the
        SDK's 4 MiB default sits below the API's 10 MB ingest cap."""
        import simba_mcp.server as srv

        assert srv.MAX_REQUEST_BODY_BYTES > srv.MAX_UPLOAD_BYTES

    def test_stdio_passes_no_transport_kwargs(self, monkeypatch):

        calls = self._run_main(monkeypatch, [])
        assert calls == {"transport": "stdio"}
        assert runtime._serving_http is False

    def test_sse_passes_host_and_port(self, monkeypatch):
        import simba_mcp.server as srv

        calls = self._run_main(monkeypatch, ["--transport", "sse", "--port", "9002"])
        assert calls == {
            "transport": "sse",
            "host": "0.0.0.0",
            "port": 9002,
            "max_request_body_size": srv.MAX_REQUEST_BODY_BYTES,
        }
        assert runtime._serving_http is True


class TestLifespan:
    @pytest.mark.anyio
    async def test_lifespan_creates_client(self):
        """The lifespan context manager yields an AppContext with a SimbaAPIClient."""
        env = {"SIMBA_API_URL": "http://test:9999", "SIMBA_API_KEY": "sk_test"}
        with patch.dict(os.environ, env):
            async with app_lifespan(create_server()) as ctx:
                assert isinstance(ctx, AppContext)
                assert ctx.client.base_url == "http://test:9999"

    @pytest.mark.anyio
    async def test_lifespan_closes_client(self):
        """The client is closed when the lifespan exits."""
        env = {"SIMBA_API_URL": "http://test:9999", "SIMBA_API_KEY": "sk_test"}
        with patch.dict(os.environ, env):
            async with app_lifespan(create_server()) as ctx:
                client = ctx.client
            assert client._client is None or client._client.is_closed

    @pytest.mark.anyio
    async def test_lifespan_warns_without_api_key(self, caplog):
        """A warning is logged when SIMBA_API_KEY is empty, with booking link."""
        env = {"SIMBA_API_URL": "http://test:9999", "SIMBA_API_KEY": ""}
        with patch.dict(os.environ, env, clear=False):
            os.environ.pop("SIMBA_API_KEY", None)
            async with app_lifespan(create_server()) as ctx:
                assert ctx.client is not None
        warnings = [r.message for r in caplog.records if "SIMBA_API_KEY" in r.message]
        assert len(warnings) == 1
        # Self-serve first (#938): the sign-up link comes before the demo link.
        assert warnings[0].index("demo.simba-mmm.com/users/signup") < warnings[0].index(
            "https://calendly.com/1749-info/"
        )
        assert "niall-oulton" not in warnings[0].lower()


class TestRunOptimizerPayload:
    """Payload construction for run_optimizer, incl. profit objective (issue #11)."""

    LEGACY_ARGS: ClassVar[dict] = {
        "model_hash": "abc123",
        "total_budget": 1_000_000.0,
        "num_periods": 4,
        "gamma": 0.0,
        "currency": "USD",
        "bounds": {"TV": {"lower": 0, "upper": 40}},
        "laydown_weights": {"TV": [1, 1, 1, 1]},
        "period_cpm": {"TV": [10.0, 10.0, 10.0, 10.0]},
    }

    def _ctx_capturing(self):
        """A fake Context whose client records the payload passed to run_optimizer."""
        from unittest.mock import AsyncMock, MagicMock

        client = MagicMock()
        client.run_optimizer = AsyncMock(return_value={"optimizer_status": "pending"})
        ctx = MagicMock()
        ctx.request_context.lifespan_context.client = client
        return ctx, client

    @pytest.mark.anyio
    async def test_legacy_args_produce_legacy_payload(self):
        """Backward compat: without new params the payload has exactly the 7 legacy keys."""
        from simba_mcp.server import run_optimizer

        ctx, client = self._ctx_capturing()
        await run_optimizer(**self.LEGACY_ARGS, ctx=ctx)
        _, payload = client.run_optimizer.call_args.args
        assert set(payload) == {
            "total_budget",
            "num_periods",
            "gamma",
            "currency",
            "bounds",
            "laydown_weights",
            "period_cpm",
        }

    @pytest.mark.anyio
    async def test_currency_left_out_uses_the_models(self):
        """#1305: without a currency the request carries none, so the backend uses the model's."""
        from simba_mcp.server import run_optimizer

        ctx, client = self._ctx_capturing()
        args = {k: v for k, v in self.LEGACY_ARGS.items() if k != "currency"}
        await run_optimizer(**args, ctx=ctx)
        _, payload = client.run_optimizer.call_args.args
        assert "currency" not in payload

    @pytest.mark.anyio
    async def test_profit_objective_passthrough(self):
        from simba_mcp.server import run_optimizer

        ctx, client = self._ctx_capturing()
        await run_optimizer(**self.LEGACY_ARGS, objective="profit", forward_margin=0.18, ctx=ctx)
        _, payload = client.run_optimizer.call_args.args
        assert payload["objective"] == "profit"
        assert payload["forward_margin"] == 0.18

    @pytest.mark.anyio
    async def test_period_multiplier_and_flags_passthrough(self):
        from simba_mcp.server import run_optimizer

        ctx, client = self._ctx_capturing()
        await run_optimizer(
            **self.LEGACY_ARGS,
            period_multiplier=[1.5] * 4,
            include_historical_effect=False,
            enable_warm_start=False,
            ctx=ctx,
        )
        _, payload = client.run_optimizer.call_args.args
        assert payload["period_multiplier"] == [1.5] * 4
        assert payload["include_historical_effect"] is False
        assert payload["enable_warm_start"] is False

    @pytest.mark.anyio
    async def test_default_flags_not_sent(self):
        """True defaults for the booleans are omitted, not serialized as True."""
        from simba_mcp.server import run_optimizer

        ctx, client = self._ctx_capturing()
        await run_optimizer(**self.LEGACY_ARGS, objective="revenue", ctx=ctx)
        _, payload = client.run_optimizer.call_args.args
        assert "objective" not in payload
        assert "include_historical_effect" not in payload
        assert "enable_warm_start" not in payload

    @pytest.mark.anyio
    async def test_engine_and_penalty_passthrough(self):
        """#502: non-default engine/penalty selections reach the payload."""
        from simba_mcp.server import run_optimizer

        ctx, client = self._ctx_capturing()
        await run_optimizer(
            **self.LEGACY_ARGS,
            optimizer_engine="marginal",
            sigma_penalty="variance",
            ctx=ctx,
        )
        _, payload = client.run_optimizer.call_args.args
        assert payload["optimizer_engine"] == "marginal"
        assert payload["sigma_penalty"] == "variance"

    @pytest.mark.anyio
    async def test_default_engine_and_penalty_not_sent(self):
        """#502: defaults are omitted so pre-#502 payload hashes (and the
        server-side dedup cache) stay valid."""
        from simba_mcp.server import run_optimizer

        ctx, client = self._ctx_capturing()
        await run_optimizer(
            **self.LEGACY_ARGS,
            optimizer_engine="slsqp",
            sigma_penalty="std",
            ctx=ctx,
        )
        _, payload = client.run_optimizer.call_args.args
        assert "optimizer_engine" not in payload
        assert "sigma_penalty" not in payload


class TestRenameModelForwarding:
    """Simba #1305: rename_model sends a name, a currency or both, never an empty name."""

    def _ctx_capturing(self):
        from unittest.mock import AsyncMock, MagicMock

        client = MagicMock()
        client.rename_model = AsyncMock(return_value={"model_hash": "h"})
        ctx = MagicMock()
        ctx.request_context.lifespan_context.client = client
        return ctx, client

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        ("args", "forwarded"),
        [
            ({"currency": "GBP"}, {"name": None, "currency": "GBP"}),
            ({"name": "Q3 model"}, {"name": "Q3 model", "currency": None}),
            ({"name": "Q3 model", "currency": "EUR"}, {"name": "Q3 model", "currency": "EUR"}),
        ],
    )
    async def test_only_the_given_fields_are_forwarded(self, args, forwarded):
        from simba_mcp.server import rename_model

        ctx, client = self._ctx_capturing()
        await rename_model("h", **args, ctx=ctx)
        assert client.rename_model.call_args.args == ("h",)
        assert client.rename_model.call_args.kwargs == forwarded


class TestCreateModelPayload:
    """Payload construction for create_model architecture params
    (saturation_type / transform_order / link)."""

    BASE_ARGS: ClassVar[dict] = {
        "uploaded_file_id": 7,
        "date_column": "date",
        "kpi_column": "sales",
        "hierarchy_column": "brand",
        "channels": [{"name": "TV", "activity_column": "tv_activity", "spend_column": "tv_spend"}],
    }

    def _ctx_capturing(self):
        from unittest.mock import AsyncMock, MagicMock

        client = MagicMock()
        client.create_model = AsyncMock(return_value={"model_hash": "h"})
        ctx = MagicMock()
        ctx.request_context.lifespan_context.client = client
        return ctx, client

    @pytest.mark.anyio
    async def test_default_config_unchanged(self):
        """Defaults keep the config byte-identical to pre-0.2 payloads."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert payload["config"] == {
            "trend": False,
            "seasonality": False,
            "likelihood": "normal",
        }

    @pytest.mark.anyio
    async def test_explicit_zero_orders_and_bounds_survive(self):
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(
            **self.BASE_ARGS,
            ctx=ctx,
            seasonality_n=0,
            weekly_seasonality_n=0,
            intercept_prior=1.25,
            intercept_lower=-1,
            intercept_upper=0,
            seasonality_prior_scale=None,
        )
        assert client.create_model.call_args.args[0]["config"] == {
            "trend": False,
            "seasonality": False,
            "likelihood": "normal",
            "seasonality_n": 0,
            "weekly_seasonality_n": 0,
            "intercept_prior": 1.25,
            "intercept_lower": -1,
            "intercept_upper": 0,
        }

    @pytest.mark.anyio
    @pytest.mark.parametrize("mode", ["legacy", "compact"])
    async def test_weekly_only_daily_fit_over_mcp(self, mode):
        ctx, client = self._ctx_capturing()
        options = {
            "seasonality": True,
            "seasonality_n": 0,
            "weekly_seasonality_n": 3,
            "seasonality_prior_scale": 0.45,
            "intercept_prior": 1.25,
            "intercept_lower": 0,
            "intercept_upper": 1.75,
        }
        priors = [{"channel": "TV", "distribution": "halfnormal", "sd": 0.32}]
        args = {**self.BASE_ARGS, **options, "priors": priors, "link": "log"}
        result = await create_server(description_mode=mode).call_tool("create_model", args, ctx)
        assert result.structured_content == {"model_hash": "h"}
        payload = client.create_model.call_args.args[0]
        assert payload["config"] == {
            "trend": False,
            "likelihood": "normal",
            "link": "log",
            **options,
        }
        assert payload["priors"] == priors
        assert options.keys().isdisjoint(payload)

    @pytest.mark.anyio
    async def test_architecture_params_passthrough(self):
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(
            **self.BASE_ARGS,
            saturation_type="generalized_log",
            transform_order="saturation_first",
            link="log",
            ctx=ctx,
        )
        (payload,) = client.create_model.call_args.args
        assert payload["config"]["saturation_type"] == "generalized_log"
        assert payload["config"]["transform_order"] == "saturation_first"
        assert payload["config"]["link"] == "log"

    @pytest.mark.anyio
    async def test_channel_groups_passthrough(self):
        from simba_mcp.server import create_model

        groups = [{"name": "Long", "channels": ["TV", "OOH"]}]
        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, channel_groups=groups, ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert payload["config"]["channel_groups"] == groups

    @pytest.mark.anyio
    async def test_empty_channel_groups_omitted(self):
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, channel_groups=[], ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert "channel_groups" not in payload["config"]

    @pytest.mark.anyio
    async def test_control_reference_passthrough(self):
        """#452: control attribution reference points forward verbatim into
        config.control_reference (same pattern as channel_groups)."""
        from simba_mcp.server import create_model

        reference = {"_default": "auto", "relative_price": "average"}
        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, link="log", control_reference=reference, ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert payload["config"]["control_reference"] == reference

    @pytest.mark.anyio
    async def test_empty_control_reference_omitted(self):
        """Omitted/empty keeps legacy all-'absent' semantics â€” the key must
        not appear in the payload at all."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, control_reference=None, ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert "control_reference" not in payload["config"]

    @pytest.mark.anyio
    async def test_currency_lands_in_config(self):
        """Simba #1305: a stated currency is a config key; none leaves config unchanged."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, currency="GBP", ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert payload["config"]["currency"] == "GBP"
        assert "currency" not in payload

    @pytest.mark.anyio
    async def test_name_passthrough(self):
        """#575: a caller-supplied name lands in the payload verbatim."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, name="custom-name-A1-r11", ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert payload["name"] == "custom-name-A1-r11"

    @pytest.mark.anyio
    async def test_absent_name_omitted(self):
        """Default payloads stay byte-identical â€” no empty name key."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert "name" not in payload

    @pytest.mark.anyio
    async def test_margin_keys_are_top_level_not_config(self):
        """#26: the API reads operating_margin/operating_margin_column from
        the REQUEST ROOT and silently drops them inside config â€” placement
        is the whole bug class this guards."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, operating_margin=0.18, ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert payload["operating_margin"] == 0.18
        assert "operating_margin" not in payload["config"]

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, operating_margin_column="margin", ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert payload["operating_margin_column"] == "margin"
        assert "operating_margin_column" not in payload["config"]

    @pytest.mark.anyio
    async def test_config_extras_passthrough(self):
        """#26: attribution / annual_discount_rate / sampler / reporting_kernel
        land under config."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        kernel = {"classes": {"short": {"horizon": 8}}, "channel_classes": {"TV": "short"}}
        await create_model(
            **self.BASE_ARGS,
            link="log",
            attribution="aumann_shapley",
            annual_discount_rate=0.08,
            sampler={"cores": 2, "n_samples": 2000},
            reporting_kernel=kernel,
            ctx=ctx,
        )
        (payload,) = client.create_model.call_args.args
        assert payload["config"]["attribution"] == "aumann_shapley"
        assert payload["config"]["annual_discount_rate"] == 0.08
        assert payload["config"]["sampler"] == {"cores": 2, "n_samples": 2000}
        assert payload["config"]["reporting_kernel"] == kernel

    @pytest.mark.anyio
    async def test_absent_margin_and_extras_omitted(self):
        """Defaults keep payloads byte-identical: none of the #26 keys appear
        when unset (annual_discount_rate=0 IS sent â€” 0 is a valid rate)."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(**self.BASE_ARGS, ctx=ctx)
        (payload,) = client.create_model.call_args.args
        assert "operating_margin" not in payload
        assert "operating_margin_column" not in payload
        for key in ("attribution", "annual_discount_rate", "sampler", "reporting_kernel"):
            assert key not in payload["config"], key

    @pytest.mark.anyio
    async def test_omitted_hierarchy_column_omitted_from_payload(self):
        """Single-series models may omit hierarchy_column completely."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(
            uploaded_file_id=7,
            date_column="date",
            kpi_column="sales",
            channels=[{"name": "TV", "activity_column": "tv_activity", "spend_column": "tv_spend"}],
            ctx=ctx,
        )
        (payload,) = client.create_model.call_args.args
        assert "hierarchy_column" not in payload

        ctx, client = self._ctx_capturing()
        await create_model(
            uploaded_file_id=7,
            date_column="date",
            kpi_column="sales",
            hierarchy_column="   ",
            channels=[{"name": "TV", "activity_column": "tv_activity", "spend_column": "tv_spend"}],
            ctx=ctx,
        )
        (payload,) = client.create_model.call_args.args
        assert "hierarchy_column" not in payload

    @pytest.mark.anyio
    async def test_omitted_spend_column_defaults_to_activity_column(self):
        """Channels omitting or blanking spend_column normalize spend_column to activity_column."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(
            uploaded_file_id=7,
            date_column="date",
            kpi_column="sales",
            channels=[
                {"name": "Search", "activity_column": "search_spend"},
                {"name": "Social", "activity_column": "social_spend", "spend_column": "  "},
                {"name": "TV", "activity_column": "tv_grps", "spend_column": "tv_spend"},
            ],
            ctx=ctx,
        )
        (payload,) = client.create_model.call_args.args
        assert payload["channels"] == [
            {"name": "Search", "activity_column": "search_spend", "spend_column": "search_spend"},
            {"name": "Social", "activity_column": "social_spend", "spend_column": "social_spend"},
            {"name": "TV", "activity_column": "tv_grps", "spend_column": "tv_spend"},
        ]

    @pytest.mark.anyio
    async def test_multiplier_column_reusing_control_column_forwarded(self):
        """Reusing a control column as multiplier_column forwards both fields intact."""
        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        await create_model(
            uploaded_file_id=7,
            date_column="date",
            kpi_column="volume",
            channels=[{"name": "Search", "activity_column": "search_spend"}],
            multiplier_column="price_per_unit",
            control_columns=["price_per_unit", "promo_flag"],
            ctx=ctx,
        )
        (payload,) = client.create_model.call_args.args
        assert payload["multiplier_column"] == "price_per_unit"
        assert payload["control_columns"] == ["price_per_unit", "promo_flag"]


class TestNewResourceTools:
    """#45/#21: get_model / delete_model / list_runs / list_uploads /
    get_upload wire the right client calls, and get_scenario_results routes
    on run_id."""

    def _ctx_capturing(self, method_name):
        from unittest.mock import AsyncMock, MagicMock

        client = MagicMock()
        setattr(client, method_name, AsyncMock(return_value={"ok": True}))
        ctx = MagicMock()
        ctx.request_context.lifespan_context.client = client
        return ctx, client

    @pytest.mark.anyio
    async def test_get_model_forwards_hash(self):
        from simba_mcp.server import get_model

        ctx, client = self._ctx_capturing("get_model")
        await get_model("abc123", ctx=ctx)
        client.get_model.assert_awaited_once_with("abc123")

    @pytest.mark.anyio
    async def test_delete_model_forwards_hash(self):
        from simba_mcp.server import delete_model

        ctx, client = self._ctx_capturing("delete_model")
        await delete_model("abc123", ctx=ctx)
        client.delete_model.assert_awaited_once_with("abc123")

    def test_delete_model_docstring_states_destructive_and_failed_only(self):
        """The docstring is the only guard an agent sees before a destructive
        call â€” it must say permanent AND failed-only."""
        tool = next(t for t in _list_tools() if t.name == "delete_model")
        desc = tool.description
        assert "PERMANENTLY" in desc or "permanent" in desc.lower()
        assert "failed" in desc.lower()
        assert "409" in desc

    @pytest.mark.anyio
    async def test_list_runs_forwards_paging(self):
        from simba_mcp.server import list_runs

        ctx, client = self._ctx_capturing("list_runs")
        await list_runs("scenario", "abc123", limit=10, offset=20, ctx=ctx)
        client.list_runs.assert_awaited_once_with("scenario", "abc123", limit=10, offset=20)

    @pytest.mark.anyio
    async def test_scenario_results_routes_on_run_id(self):
        from simba_mcp.server import get_scenario_results

        ctx, client = self._ctx_capturing("get_scenario_results")
        await get_scenario_results("abc123", ctx=ctx)
        client.get_scenario_results.assert_awaited_once_with("abc123", run_id=None)

        ctx, client = self._ctx_capturing("get_scenario_results")
        await get_scenario_results("abc123", run_id="scn_42", ctx=ctx)
        client.get_scenario_results.assert_awaited_once_with("abc123", run_id="scn_42")

    @pytest.mark.anyio
    async def test_list_uploads_forwards_filter(self):
        from simba_mcp.server import list_uploads

        ctx, client = self._ctx_capturing("list_uploads")
        await list_uploads(limit=5, name="q3", ctx=ctx)
        client.list_uploads.assert_awaited_once_with(limit=5, offset=0, name="q3")

    @pytest.mark.anyio
    async def test_get_upload_forwards_id(self):
        from simba_mcp.server import get_upload

        ctx, client = self._ctx_capturing("get_upload")
        await get_upload(17, ctx=ctx)
        client.get_upload.assert_awaited_once_with(17)


class TestRunCurationTools:
    """#576: update_run / set_run_pinned forward only what was given."""

    def _ctx_capturing(self):
        from unittest.mock import AsyncMock, MagicMock

        client = MagicMock()
        client.update_run = AsyncMock(return_value={"ok": True})
        client.set_run_pinned = AsyncMock(return_value={"ok": True})
        ctx = MagicMock()
        ctx.request_context.lifespan_context.client = client
        return ctx, client

    @pytest.mark.anyio
    async def test_update_run_forwards_only_given_fields(self):
        from simba_mcp.server import update_run

        ctx, client = self._ctx_capturing()
        await update_run("optimizer", "h1", "opt_1", name="Reference plan", ctx=ctx)
        assert client.update_run.call_args.args == ("optimizer", "h1", "opt_1")
        assert client.update_run.call_args.kwargs == {"name": "Reference plan"}

    @pytest.mark.anyio
    async def test_update_run_empty_notes_clears(self):
        """notes="" is an explicit clear; omitted notes stay untouched."""
        from simba_mcp.server import update_run

        ctx, client = self._ctx_capturing()
        await update_run("scenario", "h1", "scn_1", notes="", ctx=ctx)
        assert client.update_run.call_args.kwargs == {"notes": ""}

    @pytest.mark.anyio
    async def test_set_run_pinned_forwards_state(self):
        from simba_mcp.server import set_run_pinned

        ctx, client = self._ctx_capturing()
        await set_run_pinned("optimizer", "h1", "opt_1", True, ctx=ctx)
        assert client.set_run_pinned.call_args.args == (
            "optimizer",
            "h1",
            "opt_1",
            True,
        )

    def test_docstring_no_invalid_likelihood(self):
        """The API rejects 'negbinomial'; the docstring must name the canonical
        values instead (negativebinomial et al.)."""
        tool = next(t for t in _list_tools() if t.name == "create_model")
        assert "negbinomial" not in tool.description.replace("negativebinomial", "")
        assert "negativebinomial" in tool.description
        assert "lognormal" in tool.description

    def test_docstring_documents_new_prior_fields(self):
        """Half-life, theta, dual-weight, and sat-shape prior overrides must be
        discoverable from the docstring."""
        tool = next(t for t in _list_tools() if t.name == "create_model")
        for field in (
            "half_life_lower",
            "half_life_upper",
            "theta_mean",
            "theta_sd",
            "dual_weight_mean",
            "dual_weight_sd",
            "sat_shape_mean",
            "sat_shape_sd",
        ):
            assert field in tool.description, f"{field} missing from docstring"


class TestUploadData:
    """upload_data csv_path support and validation (issue #14)."""

    def _ctx_capturing(self):
        from unittest.mock import AsyncMock, MagicMock

        client = MagicMock()
        client.upload_csv = AsyncMock(return_value={"id": 1})
        ctx = MagicMock()
        ctx.request_context.lifespan_context.client = client
        return ctx, client

    @pytest.fixture(autouse=True)
    def _local_files_on(self, monkeypatch):
        monkeypatch.setenv("SIMBA_MCP_ALLOW_LOCAL_FILES", "1")

    @pytest.mark.anyio
    async def test_csv_path_reads_file_and_defaults_name(self, tmp_path):
        from simba_mcp.server import upload_data

        f = tmp_path / "mydata.csv"
        f.write_text("date,kpi\n2024-01-01,1\n", encoding="utf-8")
        ctx, client = self._ctx_capturing()
        await upload_data(csv_path=str(f), ctx=ctx)
        content, name = client.upload_csv.call_args.args
        assert content.startswith("date,kpi")
        assert name == "mydata"

    @pytest.mark.anyio
    async def test_both_args_rejected_without_api_call(self):
        from simba_mcp.server import upload_data

        ctx, client = self._ctx_capturing()
        res = await upload_data(csv_content="a,b\n", csv_path="x.csv", ctx=ctx)
        assert res["_status_code"] == 400
        client.upload_csv.assert_not_called()

    @pytest.mark.anyio
    async def test_neither_arg_rejected(self):
        from simba_mcp.server import upload_data

        ctx, client = self._ctx_capturing()
        res = await upload_data(ctx=ctx)
        assert res["_status_code"] == 400
        client.upload_csv.assert_not_called()

    @pytest.mark.anyio
    async def test_missing_file_rejected(self, tmp_path):
        from simba_mcp.server import upload_data

        ctx, client = self._ctx_capturing()
        res = await upload_data(csv_path=str(tmp_path / "nope.csv"), ctx=ctx)
        assert res["_status_code"] == 400
        assert "not found" in res["error"].lower()
        client.upload_csv.assert_not_called()

    @pytest.mark.anyio
    async def test_oversized_file_rejected_preflight(self, tmp_path, monkeypatch):
        import simba_mcp.server as server_mod

        monkeypatch.setattr(data_tools, "MAX_UPLOAD_BYTES", 10)
        f = tmp_path / "big.csv"
        f.write_text("x" * 100, encoding="utf-8")
        ctx, client = self._ctx_capturing()
        res = await server_mod.upload_data(csv_path=str(f), ctx=ctx)
        assert res["_status_code"] == 413
        client.upload_csv.assert_not_called()

    @pytest.mark.anyio
    async def test_csv_path_disabled_on_http_transport(self, tmp_path, monkeypatch):
        import simba_mcp.server as server_mod

        monkeypatch.delenv("SIMBA_MCP_ALLOW_LOCAL_FILES", raising=False)
        monkeypatch.setattr(runtime, "_serving_http", True)
        f = tmp_path / "d.csv"
        f.write_text("a,b\n", encoding="utf-8")
        ctx, client = self._ctx_capturing()
        res = await server_mod.upload_data(csv_path=str(f), ctx=ctx)
        assert res["_status_code"] == 403
        assert "HTTP/SSE" in res["error"]
        client.upload_csv.assert_not_called()

    @pytest.mark.anyio
    async def test_csv_path_disabled_by_env_on_stdio(self, tmp_path, monkeypatch):
        """Explicit SIMBA_MCP_ALLOW_LOCAL_FILES=0 must not blame HTTP/SSE."""
        import simba_mcp.server as server_mod

        monkeypatch.setenv("SIMBA_MCP_ALLOW_LOCAL_FILES", "0")
        monkeypatch.setattr(runtime, "_serving_http", False)
        f = tmp_path / "d.csv"
        f.write_text("a,b\n", encoding="utf-8")
        ctx, client = self._ctx_capturing()
        res = await server_mod.upload_data(csv_path=str(f), ctx=ctx)
        assert res["_status_code"] == 403
        assert "SIMBA_MCP_ALLOW_LOCAL_FILES" in res["error"]
        assert "HTTP/SSE" not in res["error"]
        client.upload_csv.assert_not_called()

    @pytest.mark.anyio
    async def test_env_override_reenables_on_http(self, tmp_path, monkeypatch):
        import simba_mcp.server as server_mod

        monkeypatch.setenv("SIMBA_MCP_ALLOW_LOCAL_FILES", "1")
        monkeypatch.setattr(runtime, "_serving_http", True)
        f = tmp_path / "d.csv"
        f.write_text("a,b\n", encoding="utf-8")
        ctx, client = self._ctx_capturing()
        await server_mod.upload_data(csv_path=str(f), ctx=ctx)
        client.upload_csv.assert_called_once()

    @pytest.mark.anyio
    async def test_csv_content_path_unchanged(self):
        """Backward compat: csv_content behaves exactly as before."""
        from simba_mcp.server import upload_data

        ctx, client = self._ctx_capturing()
        await upload_data(csv_content="a,b\n1,2\n", name="x", ctx=ctx)
        assert client.upload_csv.call_args.args == ("a,b\n1,2\n", "x")

    def test_docstring_no_stale_limits(self):
        """Docstring must not claim 50 MB or a hardcoded 52-row minimum."""
        tool = next(t for t in _list_tools() if t.name == "upload_data")
        assert "50 MB" not in tool.description
        assert "Minimum 52 rows" not in tool.description
        assert "min_rows" in tool.description


class TestGetModelResultsFiltering:
    """Channel filtering, grid downsampling, and csv format (issue #13)."""

    @staticmethod
    def _payload():
        def curve_row(i):
            return {
                "Spend": float(i),
                "tv_activity": i * 1.0,
                "tv_activity_lower": i * 0.8,
                "tv_activity_upper_50": i * 1.1,
                "search_activity": i * 2.0,
                "search_activity_lower": i * 1.6,
            }

        return {
            "model_hash": "abc",
            "sections_available": ["response_curves"],
            "results": {
                "response_curves": [curve_row(i) for i in range(100)],
                "marginal_curves": [curve_row(i) for i in range(100)],
                "decay_curves": {"tv_activity": {"mean": 0.5}, "search_activity": {"mean": 0.4}},
                "saturation": {
                    "saturation_type": "tanh",
                    "channels": {"tv_activity": {}, "search_activity": {}},
                },
                "channel_summary": [
                    {"Channel": "tv_activity", "ROI": 2.0},
                    {"Channel": "search_activity", "ROI": 5.0},
                ],
                "coefficients": [{"Channel": "tv_activity"}, {"Channel": "search_activity"}],
                "mroi_summary": {
                    "channels": [{"channel": "tv_activity"}, {"channel": "search_activity"}]
                },
                "mroi_periods": {
                    "available": True,
                    "rows": [
                        {"channel": "tv_activity", "date": "2025-06-01"},
                        {"channel": "search_activity", "date": "2025-06-01"},
                    ],
                },
                "contributions": [
                    {"Date": 1, "tv_activity": 1.0, "category_trend": 2.0, "Base": 3.0}
                ],
            },
        }

    def _ctx_returning(self, payload):
        from unittest.mock import AsyncMock, MagicMock

        client = MagicMock()
        client.get_model_results = AsyncMock(return_value=payload)
        ctx = MagicMock()
        ctx.request_context.lifespan_context.client = client
        return ctx, client

    @pytest.mark.anyio
    async def test_channel_filter_applies_across_sections(self):
        from simba_mcp.server import get_model_results

        ctx, _ = self._ctx_returning(self._payload())
        res = await get_model_results("abc", channels=["search"], ctx=ctx)
        r = res["results"]
        assert set(r["response_curves"][0]) == {"Spend", "search_activity", "search_activity_lower"}
        assert list(r["decay_curves"]) == ["search_activity"]
        assert list(r["saturation"]["channels"]) == ["search_activity"]
        assert r["saturation"]["saturation_type"] == "tanh"  # non-channel keys kept
        assert [row["Channel"] for row in r["channel_summary"]] == ["search_activity"]
        assert [row["Channel"] for row in r["coefficients"]] == ["search_activity"]
        assert [row["channel"] for row in r["mroi_summary"]["channels"]] == ["search_activity"]
        assert [row["channel"] for row in r["mroi_periods"]["rows"]] == ["search_activity"]

    @pytest.mark.anyio
    async def test_contributions_never_filtered(self):
        from simba_mcp.server import get_model_results

        ctx, _ = self._ctx_returning(self._payload())
        res = await get_model_results("abc", channels=["search"], ctx=ctx)
        assert set(res["results"]["contributions"][0]) == {
            "Date",
            "tv_activity",
            "category_trend",
            "Base",
        }

    @pytest.mark.anyio
    async def test_grid_downsampling_keeps_endpoints(self):
        from simba_mcp.server import get_model_results

        ctx, _ = self._ctx_returning(self._payload())
        res = await get_model_results("abc", max_grid_points=10, ctx=ctx)
        recs = res["results"]["response_curves"]
        assert len(recs) == 10
        assert recs[0]["Spend"] == 0.0
        assert recs[-1]["Spend"] == 99.0
        spends = [r["Spend"] for r in recs]
        assert spends == sorted(spends)

    @pytest.mark.anyio
    async def test_no_new_params_passthrough_unchanged(self):
        from simba_mcp.server import get_model_results

        payload = self._payload()
        ctx, client = self._ctx_returning(payload)
        res = await get_model_results("abc", sections="channel_summary", ctx=ctx)
        assert res is payload  # untouched object
        assert client.get_model_results.call_args.kwargs["fmt"] == "json"

    @pytest.mark.anyio
    async def test_csv_format_passthrough(self):
        from simba_mcp.server import get_model_results

        csv_res = {"format": "csv", "content": "# channel_summary\na,b\n"}
        ctx, client = self._ctx_returning(csv_res)
        res = await get_model_results("abc", format="csv", channels=["search"], ctx=ctx)
        assert res is csv_res  # filtering skipped for csv
        assert client.get_model_results.call_args.kwargs["fmt"] == "csv"

    @pytest.mark.anyio
    async def test_error_payload_not_filtered(self):
        from simba_mcp.server import get_model_results

        err = {"error": "nope", "_status_code": 404}
        ctx, _ = self._ctx_returning(err)
        res = await get_model_results("abc", channels=["search"], ctx=ctx)
        assert res is err

    def test_channel_name_normalization(self):
        from simba_mcp.server import _column_channel, _norm_channel

        assert _norm_channel("Search_Activity") == "search"
        assert _norm_channel("search") == "search"
        assert _norm_channel("Digital impressions") == "digital_impressions"
        assert _column_channel("search_activity_lower_50") == "search"
        assert _column_channel("search_activity_upper") == "search"


class TestBringYourOwnKey:
    """#51: hosted callers authenticate with their own bearer token; no
    fallback to the env key in HTTP mode."""

    def _ctx_with_headers(self, headers):
        from unittest.mock import MagicMock

        ctx = MagicMock()
        ctx.headers = headers
        return ctx

    def test_bearer_token_extraction(self):
        from simba_mcp.server import _bearer_token

        cases = [
            ({"Authorization": "Bearer simba_sk_x"}, "simba_sk_x"),
            ({"authorization": "bearer simba_sk_y"}, "simba_sk_y"),  # HTTP/2 lowercase
            ({"Authorization": "Basic dXNlcg=="}, ""),  # wrong scheme
            ({"Authorization": "Bearer   "}, ""),  # empty token
            ({"Authorization": "simba_sk_bare"}, ""),  # no scheme
            ({}, ""),
            (None, ""),
        ]
        for headers, expected in cases:
            assert _bearer_token(self._ctx_with_headers(headers)) == expected, headers

    def test_client_sets_caller_key_only_in_http_mode(self, monkeypatch):
        from simba_mcp.api_client import CALLER_API_KEY
        from simba_mcp.server import _client

        ctx = self._ctx_with_headers({"Authorization": "Bearer simba_sk_h"})

        monkeypatch.setattr(runtime, "_serving_http", True)
        token = CALLER_API_KEY.set(None)  # register restore point
        try:
            _client(ctx)
            assert CALLER_API_KEY.get() == "simba_sk_h"
            # unconditional re-set: a keyless request must not inherit a key
            _client(self._ctx_with_headers({}))
            assert CALLER_API_KEY.get() == ""
        finally:
            CALLER_API_KEY.reset(token)

        monkeypatch.setattr(runtime, "_serving_http", False)
        token = CALLER_API_KEY.set(None)
        try:
            _client(ctx)
            assert CALLER_API_KEY.get() is None  # stdio: env key applies
        finally:
            CALLER_API_KEY.reset(token)

    def test_asgi_end_to_end_key_gate_and_passthrough(self, monkeypatch):
        """Through the real wire path: a keyless tools/call gets the 401
        guidance payload without any backend request; a caller's bearer
        token reaches the backend verbatim."""
        import httpx
        from starlette.testclient import TestClient

        import simba_mcp.server as srv
        from simba_mcp.api_client import SimbaAPIClient

        recorded = []

        class RecordingTransport(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request):
                await request.aread()
                recorded.append(dict(request.headers))
                return httpx.Response(200, json={"ok": True})

        async def fake_get_client(self):
            if self._client is None or self._client.is_closed:
                self._client = httpx.AsyncClient(
                    base_url="http://test:1", transport=RecordingTransport()
                )
            return self._client

        monkeypatch.setenv("SIMBA_API_KEY", "simba_sk_env_should_never_appear")
        monkeypatch.setenv("SIMBA_API_URL", "http://test:1")
        monkeypatch.setattr(SimbaAPIClient, "_get_client", fake_get_client)
        monkeypatch.setattr(runtime, "_serving_http", runtime._serving_http)

        # A fresh app, not the module-cached `srv.app`: each app's session
        # manager is single-use, and TestAsgiApp already consumed the cache.
        app = srv._create_app()
        base_headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        call = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "get_data_schema", "arguments": {}},
        }
        init = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "t", "version": "0"},
            },
        }
        with TestClient(app) as client:
            client.post("/", json=init, headers=base_headers)
            # keyless: guidance payload, zero backend requests
            r = client.post("/", json=call, headers=base_headers)
            text = r.json()["result"]["content"][0]["text"]
            assert "No API key on this request" in text
            assert recorded == []
            # with a caller token: it reaches the backend, env key never does
            r2 = client.post(
                "/",
                json={**call, "id": 3},
                headers={**base_headers, "Authorization": "Bearer simba_sk_caller99"},
            )
            assert '"ok": true' in r2.json()["result"]["content"][0]["text"].lower()
            assert recorded[0]["authorization"] == "Bearer simba_sk_caller99"
            assert "should_never_appear" not in str(recorded)

    @pytest.mark.anyio
    async def test_http_lifespan_builds_client_without_env_key(self, monkeypatch):
        """Fail closed at the boundary (#51 review): in HTTP mode the shared
        client carries NO default credential, so even a code path that
        bypasses _client(ctx) â€” leaving the ContextVar at None â€” gets a 401
        instead of silently authenticating as the env identity."""

        monkeypatch.setattr(runtime, "_serving_http", True)
        env = {"SIMBA_API_URL": "http://test:9999", "SIMBA_API_KEY": "simba_sk_env_leak"}
        with patch.dict(os.environ, env):
            async with app_lifespan(mcp) as app_ctx:
                assert app_ctx.client._api_key == ""
                # Direct client use, no _client(ctx): must refuse pre-flight.
                result = await app_ctx.client.get_schema()
        assert result["_status_code"] == 401
        assert "simba_sk_env_leak" not in str(result)


class TestControlPriors:
    BASE_ARGS = TestCreateModelPayload.BASE_ARGS
    _ctx_capturing = TestCreateModelPayload._ctx_capturing

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        "capability",
        [None, {}, {"version": 0}, {"version": True}, {"version": 1, "transforms": []}],
    )
    async def test_unsupported_backend_never_creates(self, capability):
        from unittest.mock import AsyncMock

        from mcp.server.mcpserver.exceptions import ToolError

        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        client.get_schema = AsyncMock(
            return_value={"x-simba-model-capabilities": {"control_priors": capability}}
        )
        with pytest.raises(ToolError, match="not created"):
            await create_model(
                **self.BASE_ARGS,
                control_columns=["price"],
                control_priors=[{"control": "price", "transform": "LOG"}],
                ctx=ctx,
            )
        client.create_model.assert_not_called()

    @pytest.mark.anyio
    async def test_forward_exact_overrides_after_capability(self):
        from unittest.mock import AsyncMock

        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        client.get_schema = AsyncMock(
            return_value={
                "x-simba-model-capabilities": {
                    "control_priors": {"version": 1, "transforms": ["N", "DM", "STA", "DDM", "LOG"]}
                }
            }
        )
        overrides = [{"control": "price", "transform": "LOG", "mean": -1.0}]
        await create_model(
            **self.BASE_ARGS, control_columns=["price"], control_priors=overrides, ctx=ctx
        )
        assert client.create_model.call_args.args[0]["control_priors"] == overrides
        client.get_schema.assert_awaited_once()

    @pytest.mark.anyio
    async def test_schema_failure_never_creates(self):
        from unittest.mock import AsyncMock

        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        client.get_schema = AsyncMock(side_effect=RuntimeError("unavailable"))
        with pytest.raises(RuntimeError, match="unavailable"):
            await create_model(**self.BASE_ARGS, control_priors=[{"control": "price"}], ctx=ctx)
        client.create_model.assert_not_called()

    @pytest.mark.anyio
    @pytest.mark.parametrize("overrides", [None, []])
    async def test_legacy_no_preflight_or_payload(self, overrides):
        ctx, client = self._ctx_capturing()
        from simba_mcp.server import create_model

        await create_model(**self.BASE_ARGS, control_priors=overrides, ctx=ctx)
        client.get_schema.assert_not_called()
        assert "control_priors" not in client.create_model.call_args.args[0]

    def test_control_override_is_advertised(self):
        tool = next(t for t in _list_tools() if t.name == "create_model")
        assert "control_priors" in tool.input_schema["properties"]

    @pytest.mark.anyio
    async def test_api_configuration_error_is_returned_unchanged(self):
        from unittest.mock import AsyncMock

        from simba_mcp.server import create_model

        ctx, client = self._ctx_capturing()
        client.get_schema = AsyncMock(
            return_value={
                "x-simba-model-capabilities": {
                    "control_priors": {"version": 1, "transforms": ["N", "DM", "STA", "DDM", "LOG"]}
                }
            }
        )
        error = {
            "error": "Control price: LOG requires strictly positive values",
            "status_code": 400,
        }
        client.create_model.return_value = error
        assert (
            await create_model(
                **self.BASE_ARGS, control_priors=[{"control": "price", "transform": "LOG"}], ctx=ctx
            )
            == error
        )
        client.create_model.assert_awaited_once()


class TestImportEditArchitecture:
    """jellyfish #884 (T6 of #818): the agent door describes the import/edit path the
    backend has — a recipe edited in place, never overwritten."""

    def _tools(self):
        return {t.name: t for t in _list_tools()}

    def test_registered_tools_with_the_diff_read_only(self):
        tools = self._tools()
        assert len(tools) == len(EXPECTED_TOOLS)
        diff = tools["diff_recipe_revisions"]
        assert diff.annotations.read_only_hint
        assert set(diff.input_schema["required"]) == {"recipe_id", "base", "other"}

    def test_target_travels_on_both_draft_writes(self):
        tools = self._tools()
        create = tools["create_recipe_draft"].input_schema["properties"]["target"]
        publish = tools["publish_recipe_draft"].input_schema["properties"]["target"]
        assert "target" not in tools["create_recipe_draft"].input_schema["required"]
        assert "target" not in tools["publish_recipe_draft"].input_schema["required"]
        # Optional → nullable anyOf; the object branch carries the schema and its description.
        create_obj, publish_obj = create["anyOf"][0], publish["anyOf"][0]
        assert create["default"] is None and publish["default"] is None
        assert create_obj["required"] == ["recipe_id"]
        assert publish_obj["required"] == ["recipe_id", "expected_version"]
        assert "immutable" in create_obj["description"].lower()
        assert "412 stale_version" in publish_obj["description"]

    def test_docstrings_state_the_rules(self):
        d = {t.name: t.description for t in _list_tools()}
        assert "409 target_requires_single_recipe" in d["publish_recipe_draft"]
        assert "412 stale_version" in d["publish_recipe_draft"]
        assert "source_revision_id" in d["create_recipe_draft"]
        for word in ("base_model", "wizard", "source_available"):
            assert word in d["get_recipe_revision_authoring"], word
        for word in ("editable", "not_recorded", "confirm=true", "never refits"):
            assert word in d["adopt_model_into_study"], word

    def test_lineage_is_described_where_an_inspection_is_read(self):
        """jellyfish #897 (L4 of #819): the lineage block is named on every read that carries it."""
        d = {t.name: t.description for t in _list_tools()}
        assert "inspection.lineage" in d["get_recipe_revision"]
        for word in ("available", "display", "pipeline_name", "Nothing is inferred"):
            assert word in d["get_recipe_revision"], word
        assert "lineage" in d["list_study_recipes"] and "display line" in d["list_study_recipes"]
        assert (
            "lineage" in d["validate_study_recipe"]
            and "unavailable dataset" in d["validate_study_recipe"]
        )
        assert (
            "report.dataset" in d["adopt_model_into_study"]
            and "display" in d["adopt_model_into_study"]
        )
