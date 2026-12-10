# Native result charts

Three read-only tools render saved Simba results in clients that support MCP Apps. For a walkthrough and ChatGPT screenshots, see [Native result charts in the Simba docs](https://docs.simba-mmm.com/docs/integrations/native-result-charts.html).

## Requirements

Use `simba-mcp` 0.16.0 or later with a compatible Simba backend. Check the connected server's tool list for the chart tools. A hosted server's version is set by its deployment.

| Tool | Inputs | View |
| --- | --- | --- |
| [`show_response_curves`](tools.md#show_response_curves) | `model_hash` | Response curves, served uncertainty, and current spend where available |
| [`show_decomposition`](tools.md#show_decomposition) | `model_hash` | Contribution series in KPI units, with Overlap shown separately when available |
| [`show_optimizer_allocation`](tools.md#show_optimizer_allocation) | `model_hash`, optional `run_id` | Allocated and historical mix spend, plus separate decision and accounting tables |

The three chart tools require `read:results`. Use [`list_models`](tools.md#list_models) with `read:models` to find an authorized model. Use [`list_runs`](tools.md#list_runs) with `artifact="optimizer"` to find a completed allocation. Pass its `run_id` to select it explicitly. Omitting `run_id` reads the latest model-level result. Opening an allocation does not require the `optimize` scope used to start an optimization.

Expand **Inspect exact served values** where available to read individual chart values. Missing curve observations remain gaps. Sparse legacy grids are identified in the view. Current spend is a historical reference point. Decomposition is in KPI units and shows `Overlap` as a separate reconciliation term when the model supplies it.

In the allocation view, `HistoricalSpend` is the recorded historical mix scaled to the run budget. **Decision quantities** report `Revenue` and `ROI` used for the optimizer decision. **Comparison quantities** reports `OptimizedEvalRevenue`, `OptimizedEvalROI`, `HistoricalRevenue`, and `HistoricalROI` on the fitted-model comparison basis.

## Client verification

| Client | Evidence |
| --- | --- |
| ChatGPT on the web | Verified December 10, 2026, through the [hosted Simba MCP](https://demo.simba-mmm.com/mcp). All three native views rendered on synthetic data. The viewer values matched the returned results at a TV curve point, a dated baseline contribution, and a channel's saved allocation. |
| Local synthetic browser fixture | Automated rendering checks cover all three views and the handling of missing data. The fixture screenshots below show the local test host. |

Clients without MCP Apps support can use the same structured and text results. Use the [underlying model result sections](tools.md#get_model_results) and [saved optimizer results](tools.md#get_optimizer_results) if you need the values without an interactive view.

## Resource and host compatibility

The tools advertise `ui://simba/charts.html` as `text/html;profile=mcp-app`. The packaged resource uses inline SVG and script, requests no external resources, and declares an empty resource CSP. Credentials stay outside the iframe.

The resource follows the [MCP Apps lifecycle](https://apps.extensions.modelcontextprotocol.io/api/documents/Overview.html). In the ChatGPT verification, the active iframe used the [generated origin for the configured MCP endpoint](https://developers.openai.com/plugins/guides/widget-origin-migration). The current chart resource does not depend on a fixed widget origin.

## Local synthetic fixture examples

![Response curves in the local synthetic test host](images/native-curves-synthetic.png)

The response view keeps missing values as gaps and exposes the served numeric values.

![Decomposition in the local synthetic test host](images/native-decomposition-synthetic.png)

The decomposition view separates Overlap into a reconciliation panel when it is present.
