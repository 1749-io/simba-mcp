# Developer setup and troubleshooting

Use [Simba's connection guide](https://docs.simba-mmm.com/docs/integrations/simba-mcp.html)
for hosted connections in Claude on the web and ChatGPT. This page covers local
clients, the Claude API connector and running your own server.

- [Local installation](#local-installation)
- [Cursor and Claude Code](#cursor-and-claude-code-local)
- [Claude API connector](#claude-api-mcp-connector)
- [Authentication](#authentication)
- [Transport modes](#transport-modes)
- [Configuration](#configuration)
- [Connection errors](#connection-errors)

## Local installation

The package requires Python 3.11 or later. Run it on demand with
[uv](https://docs.astral.sh/uv/), or install it with pip.

```bash
uvx simba-mcp
```

```bash
pip install simba-mcp
```

## Cursor and Claude Code (local)

Use this configuration in Cursor's project `.cursor/mcp.json` or its global MCP
settings. For Claude Code, add it to the project's `.mcp.json`. Set `SIMBA_API_URL`
to the Simba instance your account uses and supply your own API key.

```json
{
  "mcpServers": {
    "simba": {
      "command": "uvx",
      "args": ["simba-mcp"],
      "env": {
        "SIMBA_API_URL": "https://demo.simba-mmm.com",
        "SIMBA_API_KEY": "simba_sk_..."
      }
    }
  }
}
```

For hosted connections in these clients, see [Simba's connection guide](https://docs.simba-mmm.com/docs/integrations/simba-mcp.html#connect-a-client).

## Claude API (MCP connector)

Use the remote Streamable HTTP transport with the Anthropic MCP connector:

```python
import anthropic

client = anthropic.Anthropic()

response = client.beta.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=4096,
    messages=[{"role": "user", "content": "List my models"}],
    mcp_servers=[
        {
            "type": "url",
            "url": "https://demo.simba-mmm.com/mcp",
            "name": "simba",
            "authorization_token": "simba_sk_...",
        }
    ],
    tools=[{"type": "mcp_toolset", "mcp_server_name": "simba"}],
    betas=["mcp-client-2025-11-20"],
)
```

## Authentication

Create an API key in Simba under **Profile > API Keys** and select the scopes
your task needs. Listing models uses `read:models`, and reading results uses
`read:results`. Other tasks may require `ingest`, `create:models`, `optimize` or
`scenario`. Copy the key when it is shown.

- **Local stdio.** Set `SIMBA_API_KEY` in the client's MCP configuration.
- **Hosted HTTP.** API-key callers send their own `Authorization: Bearer` header.
  The Claude API connector sends it from `authorization_token`. The server
  authenticates each request as the caller and applies that account's permissions.
- **Hosted OAuth.** Deployments can enable resource-server mode with
  `MCP_OAUTH_ENABLED=1`. Follow the sign-in flow in [Simba's connection guide](https://docs.simba-mmm.com/docs/integrations/simba-mcp.html#connect-a-client).

API key creation, listing and revocation require a Simba session. Manage keys in
the application under **Profile > API Keys**. See [authentication modes](architecture.md#authentication-modes)
for how local, HTTP and OAuth credentials are handled.

## Transport modes

Choose a transport for the MCP host or deployment.

```bash
# stdio (default) for Cursor and Claude Code
simba-mcp

# Streamable HTTP for remote deployment
simba-mcp --transport streamable-http --port 8100

# SSE (legacy transport)
simba-mcp --transport sse --port 8100

# Or via uvicorn directly
uvicorn simba_mcp.server:app --host 0.0.0.0 --port 8100
```

## Configuration

The [generated server configuration reference](configuration.md) lists operator
settings, defaults, precedence and how to inspect the effective settings without
printing credentials. A development `.env` only configures the process that loads it.

For controls on backend downloads, see the [response byte ceilings](configuration.md#simba_api_max_encoded_bytes)
and [request budgets](performance-design.md#request-budgets-and-admission-issue-48).
Tool output limits are covered in [tool usage](tool-usage.md#results-sections).

To control which tools a client sees, see [tool profiles](tool-profiles.md), [candidate
acceptance](role-candidate-acceptance.md) and [compact tool descriptions](compact-descriptions.md).
The [native-discovery experiment](native-discovery.md) is an explicitly invoked host
evaluation using synthetic backends.

## Connection errors

| Error | What to check |
| --- | --- |
| `Authentication required` | Check the local `SIMBA_API_KEY` or reconnect the hosted client. |
| `No API key on this request` | Check that your hosted API-key client sends the bearer header. For the Claude API connector, check `authorization_token`. |
| `API key missing required scope: <scope>` | Create a key with the specific scope required by the task. |

For tool-specific errors, see [tool usage](tool-usage.md#common-errors).
