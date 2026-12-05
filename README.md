<a id="simply-bayesian-ai-mcp-server"></a>
<a id="simba-mcp-server"></a>
<a id="mcp-server-for-marketing-mix-modelling"></a>

# Simba MCP for marketing measurement

Connect Claude or ChatGPT to [Simba](https://getsimba.ai) to ask what drove sales,
compare spending plans and review the evidence behind model recommendations.

**[Connect Claude or ChatGPT](https://docs.simba-mmm.com/docs/integrations/simba-mcp.html#connect-a-client)** · [Try it with a sample model](https://docs.simba-mmm.com/docs/integrations/try-the-mcp.html)

![SIM·BA. An illustrative forecast compares baseline sales with lower paid search spend and shows an uncertainty band.](https://raw.githubusercontent.com/1749-io/simba-mcp/0157812788f26348a58f1be51a3392e3f0333dd7/docs/images/mcp-scenario-overview.png)

## Example prompts

- “Which Simba models can I access?”
- “What drove sales in my latest completed model, and how uncertain are those estimates?”
- “What would happen to forecast sales if we moved 10% of our paid search budget into TV?”

For more ways to use Simba with an assistant, see the [Simba MCP guides](https://docs.simba-mmm.com/docs/integrations/).

<a id="quick-start"></a>
<a id="installation"></a>

## For developers

Run the MCP server with `uvx simba-mcp` (Python 3.11+). For a persistent local
installation, use `pip install simba-mcp`, then run `simba-mcp`.

- [Developer setup and troubleshooting](https://github.com/1749-io/simba-mcp/blob/main/docs/setup.md) · [Claude API example](https://github.com/1749-io/simba-mcp/blob/main/docs/setup.md#claude-api-mcp-connector)
- [Tool reference](https://github.com/1749-io/simba-mcp/blob/main/docs/tools.md) · [Tool usage examples](https://github.com/1749-io/simba-mcp/blob/main/docs/tool-usage.md) · [Agent guidance and Skills](https://github.com/1749-io/simba-mcp/blob/main/docs/workflow-guidance.md)
- [Direct REST API examples](https://github.com/1749-io/simba-mcp/blob/main/docs/rest-api.md) · [Studies reference](https://github.com/1749-io/simba-mcp/blob/main/docs/studies-workflows.md)

[PyPI](https://pypi.org/project/simba-mcp/) · [MIT licence](https://github.com/1749-io/simba-mcp/blob/main/LICENSE) · Operated by [1749 Ltd](https://getsimba.ai/company-details/)
