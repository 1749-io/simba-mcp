"""
Command-line entry point for the MCP server.

Usage:
    # stdio mode (for Cursor, Claude Code local config):
    simba-mcp

    # Streamable HTTP mode (for remote deployment):
    simba-mcp --transport streamable-http --port 8100

    # Read-only synthetic demo sandbox (no signup or API key required):
    simba-mcp --demo

    # Or via uvicorn directly:
    uvicorn simba_mcp.server:app --host 0.0.0.0 --port 8100
    uvicorn simba_mcp.demo:app --host 0.0.0.0 --port 8101
"""

import argparse

from .demo import DEMO_MAX_REQUEST_BODY_BYTES, create_demo_server
from .profiles import PROFILE_NAMES
from .server import MAX_REQUEST_BODY_BYTES, TOOL_DESCRIPTION_MODE, create_server, mcp, set_http_mode


def main():
    parser = argparse.ArgumentParser(description="MCP server for Bayesian marketing mix modeling")
    parser.add_argument(
        "--transport",
        default="stdio",
        choices=["stdio", "streamable-http", "sse"],
        help="MCP transport mode (default: stdio)",
    )
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8100, help="Port to bind (default: 8100)")
    parser.add_argument(
        "--profile",
        choices=PROFILE_NAMES,
        help="Fixed tool view; overrides SIMBA_TOOL_PROFILE (default: full)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the zero-auth read-only synthetic demo sandbox (no API key required)",
    )
    args = parser.parse_args()
    if args.demo:
        selected = create_demo_server(TOOL_DESCRIPTION_MODE)
        body_limit = DEMO_MAX_REQUEST_BODY_BYTES
    else:
        selected = (
            mcp
            if args.profile is None
            else create_server(TOOL_DESCRIPTION_MODE, profile=args.profile)
        )
        body_limit = MAX_REQUEST_BODY_BYTES

    if args.transport == "stdio":
        selected.run(transport="stdio")
    elif args.transport == "streamable-http":
        if not args.demo:
            set_http_mode(True)
        # v2 moved transport config off the shared Settings onto per-transport
        # run kwargs, so nothing inherits from the constructor: every option
        # the deployed ASGI app sets must be repeated here, or the CLI HTTP
        # path silently diverges (stateful sessions, 4 MiB body cap).
        selected.run(
            transport="streamable-http",
            host=args.host,
            port=args.port,
            json_response=True,
            stateless_http=True,
            max_request_body_size=body_limit,
        )
    else:  # sse (no stateless/json knobs on this transport)
        if not args.demo:
            set_http_mode(True)
        selected.run(
            transport="sse",
            host=args.host,
            port=args.port,
            max_request_body_size=body_limit,
        )


if __name__ == "__main__":
    main()
