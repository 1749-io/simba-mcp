<a id="simply-bayesian-ai-mcp-server"></a>
<a id="simba-mcp-server"></a>
<a id="mcp-server-for-marketing-mix-modelling"></a>

# Simba MCP: Model Context Protocol Server for Marketing Mix Modeling (MMM)

Open-source Model Context Protocol (MCP) server for [Simba](https://getsimba.ai), the Bayesian marketing mix modeling (MMM) platform built on PyMC and pinned PyMC-Marketing plugins with custom Simba extensions.

Connect Claude, ChatGPT, Cursor, automated marketing mix modeling agents, or collaborative agents such as [Daimon](https://github.com/pymc-labs/daimon) to inspect datasets, fit single-market or hierarchical Bayesian MMMs, review channel ROI and 94% HDI uncertainty intervals, optimize budgets under constraints, compare what-if scenarios, and work with shared Studies while keeping Champion approval with a human analyst.

**[Connect Claude or ChatGPT](https://docs.simba-mmm.com/docs/integrations/simba-mcp.html#connect-a-client)** · [Try it with a sample model](https://docs.simba-mmm.com/docs/integrations/try-the-mcp.html) · [Simba MCP overview](https://getsimba.ai/mcp-server/)

![SIM·BA. An illustrative forecast compares baseline sales with lower paid search spend and shows an uncertainty band.](https://raw.githubusercontent.com/1749-io/simba-mcp/0157812788f26348a58f1be51a3392e3f0333dd7/docs/images/mcp-scenario-overview.png)

## What you can do with MCP for Marketing Mix Modeling

- **Inspect data and run pipelines:** Check schemas (`get_data_schema`), upload CSVs, explore spend and sales (`get_data_report`), and trigger registered pipelines.
- **Author and fit Bayesian MMMs:** Build versioned Study recipes, fit single-market, hierarchical, or VAR models, and track sampling progress.
- **Challenge diagnostics and compare runs:** Inspect posterior distributions, response curves, and quality-policy evaluations across candidate runs.
- **Optimize budgets and simulate scenarios:** Run constrained budget optimizations, compare what-if forecasts, and design or import incrementality lift tests.

## Example prompts

- “Which Simba models can I access?”
- “What drove sales in my latest completed model, and how uncertain are those estimates?”
- “What would happen to forecast sales if we moved 10% of our paid search budget into TV?”

For more ways to use Simba with an assistant or agent, see the [Simba MCP guides](https://docs.simba-mmm.com/docs/integrations/), our [Agentic MMM guide](https://getsimba.ai/blog/marketing-mix-modeling-agents/), and [Daimon, PyMC-Marketing, and Simba](https://getsimba.ai/blog/daimon-pymc-marketing-simba/).

<a id="quick-start"></a>
<a id="installation"></a>

## For developers

Run the MCP server with `uvx simba-mcp` (Python 3.11+). For a persistent local
installation, use `pip install simba-mcp`, then run `simba-mcp`.

- [Developer setup and troubleshooting](https://github.com/1749-io/simba-mcp/blob/main/docs/setup.md) · [Claude API example](https://github.com/1749-io/simba-mcp/blob/main/docs/setup.md#claude-api-mcp-connector)
- [Tool reference](https://github.com/1749-io/simba-mcp/blob/main/docs/tools.md) · [Tool usage examples](https://github.com/1749-io/simba-mcp/blob/main/docs/tool-usage.md) · [Agent guidance and Skills](https://github.com/1749-io/simba-mcp/blob/main/docs/workflow-guidance.md)
- [Direct REST API examples](https://github.com/1749-io/simba-mcp/blob/main/docs/rest-api.md) · [Studies reference](https://github.com/1749-io/simba-mcp/blob/main/docs/studies-workflows.md)

[PyPI](https://pypi.org/project/simba-mcp/) · [MIT license](https://github.com/1749-io/simba-mcp/blob/main/LICENSE) · Operated by [1749 Ltd.](https://1749.io/) ([Company details](https://getsimba.ai/company-details/))
