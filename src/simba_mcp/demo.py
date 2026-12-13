"""Zero-auth, read-only public MCP demo server backed strictly by synthetic data.

Deployed at ``/mcp/demo`` (or locally via ``simba-mcp --demo``) so anyone can try Simba's
Bayesian MMM tools and native interactive charts immediately with no signup or API key.

Security boundary:
- Registers strictly read-only tools (verified against ``READ_ONLY`` / zero write tools).
- Uses ``DemoSimbaAPIClient`` (100% in-memory synthetic fixtures, zero network/DB/S3 calls).
- Never reads ``SIMBA_API_KEY``, ``SIMBA_API_URL``, or caller ``Authorization`` headers.
- Enforces a 64 KiB request body ceiling on Streamable HTTP.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import error_tracking, logging_config, runtime
from .catalogue import description_for
from .demo_client import DemoSimbaAPIClient
from .demo_fixtures import DEMO_MODEL_HASH, DEMO_OPT_RUN_ID, DEMO_TARGET_OPT_RUN_ID
from .metadata import DESTRUCTIVE, READ_ONLY
from .runtime import AppContext
from .server import TOOLS, SimbaMCPServer, _wire_errors
from .visuals import RESOURCE_URI, VISUAL_TOOLS, chart_apps

DEMO_MAX_REQUEST_BODY_BYTES = 64 * 1024

# Strict allowlist of read-only tools exposed by the public zero-auth demo sandbox.
# Note: get_model_results is read-only here because no study/holdout DB exists in demo mode.
DEMO_TOOL_NAMES: frozenset[str] = frozenset(
    [
        "show_response_curves",
        "show_decomposition",
        "show_optimizer_allocation",
        "get_workflow_guidance",
        "get_backend_capabilities",
        "get_data_schema",
        "get_data_report",
        "list_uploads",
        "get_upload",
        "list_projects",
        "list_models",
        "get_model",
        "get_model_status",
        "get_model_results",
        "get_contribution_groups",
        "list_runs",
        "get_optimizer_results",
        "get_scenario_results",
        "get_scenario_template",
        "list_campaigns",
        "get_campaign_report",
        "get_campaign_incrementality",
        "get_campaign_marginal_returns",
        "recommend_campaign_bid_targets",
        "list_incrementality_tests",
        "get_incrementality_test",
        "recommend_incrementality_tests",
    ]
)

_DEMO_ALLOWED_EFFECTS = READ_ONLY | frozenset({"get_model_results"})

DEMO_INSTRUCTIONS = (
    "You are connected to Simba's public read-only MCP demo sandbox. "
    f"No signup or API key is required. Start by inspecting model_hash='{DEMO_MODEL_HASH}' "
    "(Acme Retail MMM, synthetic weekly retail dataset in USD with 4 media channels). "
    "You can inspect posterior ROI and 94% HDIs (get_model_results), view native interactive "
    "charts (show_response_curves, show_decomposition, show_optimizer_allocation), inspect "
    f"saved optimizer runs ('{DEMO_OPT_RUN_ID}' and goal-seeking '{DEMO_TARGET_OPT_RUN_ID}'), "
    "inspect campaign incrementality, and calculate bounded Target ROAS / Target CPA bidding "
    "recommendations (recommend_campaign_bid_targets). All numbers are synthetic sample data. "
    "Write operations (uploads, fits, mutations) are disabled here; request a full workspace "
    "at https://demo.simba-mmm.com/users/signup."
)


def select_demo_tools(tools=TOOLS) -> list:
    """Return strictly read-only tools for the demo sandbox, failing closed on any write tool."""
    unsafe = (DEMO_TOOL_NAMES & DESTRUCTIVE) | (DEMO_TOOL_NAMES - _DEMO_ALLOWED_EFFECTS)
    if unsafe:
        raise ValueError(f"Demo sandbox refuses non-read-only tools: {sorted(unsafe)}")
    selected = [t for t in tools if t.__name__ in DEMO_TOOL_NAMES]
    found = {t.__name__ for t in selected}
    missing = DEMO_TOOL_NAMES - found
    if missing:
        raise ValueError(f"Demo sandbox references missing tools: {sorted(missing)}")
    return selected


@asynccontextmanager
async def demo_lifespan(_server: MCPServer) -> AsyncIterator[AppContext]:
    client = DemoSimbaAPIClient()
    try:
        # serving_http=False keeps _client(ctx) from reading Authorization headers or
        # requiring BYOK tokens; DemoSimbaAPIClient never performs network I/O.
        yield AppContext(client=client, serving_http=False)
    finally:
        await client.close()


def create_demo_server(description_mode: str = "legacy") -> SimbaMCPServer:
    """Build a fresh zero-auth read-only synthetic demo SimbaMCPServer."""
    mode = runtime.description_mode(description_mode)
    instance = SimbaMCPServer(
        name="Simba MMM Demo (Read-Only Synthetic Sandbox)",
        version=runtime._own_version(),
        instructions=DEMO_INSTRUCTIONS,
        lifespan=demo_lifespan,
        extensions=[chart_apps()],
    )
    demo_annotations = ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )
    for tool in select_demo_tools(TOOLS):
        instance.add_tool(
            _wire_errors(tool),
            title=tool.__name__.replace("_", " ").title(),
            description=description_for(tool, mode),
            annotations=demo_annotations,
            meta={"ui": {"resourceUri": RESOURCE_URI}} if tool.__name__ in VISUAL_TOOLS else None,
        )
    return instance


def create_demo_app():
    """Build the stateless Streamable HTTP ASGI app for /mcp/demo (zero auth, 64 KiB body cap)."""
    logging_config.configure_logging(serving_http=True)
    error_tracking.init_error_tracking(release=f"simba-mcp@{runtime._own_version()}")
    demo_server = create_demo_server()
    return demo_server.streamable_http_app(
        streamable_http_path="/",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
        max_request_body_size=DEMO_MAX_REQUEST_BODY_BYTES,
    )


def __getattr__(name: str):
    if name == "app":
        global app
        app = create_demo_app()
        return app
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
