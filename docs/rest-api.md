# Use the Simba REST API directly

The MCP server wraps the platform's REST API. For scripting, CI/CD, or environments without MCP, you can call the API directly.

## When to use MCP vs direct API

| | MCP (via AI assistant) | Direct API (curl / Python) |
|---|---|---|
| **Best for** | Exploratory analysis, conversational workflows | Automated pipelines, scheduled jobs, scripts |
| **Async polling** | The assistant can poll for you | You implement poll-until-complete logic |
| **Data cleaning** | The assistant can prepare tool inputs | You write the data prep code |
| **Reproducibility** | Conversational | Scriptable, version-controlled |

For API-key access, both use the same keys and scopes. See [authentication](setup.md#authentication) to create a key. The examples use placeholders and the demo endpoint. Set the host and key for your Simba instance.

## Quick start (Python)

```python
import requests, time

BASE = "https://demo.simba-mmm.com"
HEADERS = {"Authorization": "Bearer simba_sk_..."}

# Upload data
with open("marketing_data.csv", "rb") as f:
    r = requests.post(f"{BASE}/api/v1/ingest",
                      headers={**HEADERS, "Content-Type": "text/csv"},
                      data=f.read(), params={"name": "q1_data"})
file_id = r.json()["id"]

# Create model
r = requests.post(f"{BASE}/api/v1/models", headers=HEADERS, json={
    "data_source": {"uploaded_file_id": file_id},
    "date_column": "date",
    "kpi_column": "revenue",
    "hierarchy_column": "brand",
    "channels": [
        {"name": "TV", "activity_column": "tv_grps", "spend_column": "tv_spend"},
        {"name": "Search", "activity_column": "search_impressions", "spend_column": "search_spend"},
    ],
    "total_media_effect": "Retail",
})
model_hash = r.json()["model_hash"]

# Poll until complete with backoff and Retry-After handling
delay = 10
while True:
    resp = requests.get(f"{BASE}/api/v1/models/{model_hash}/status",
                        headers=HEADERS, timeout=30)
    if resp.status_code == 429:
        try:
            wait = int(resp.headers.get("Retry-After", delay))
        except ValueError:
            wait = delay
        time.sleep(max(wait, delay))
        delay = min(delay * 2, 60)
        continue
    resp.raise_for_status()
    status = resp.json()
    if status["status"] in ("complete", "failed"):
        break
    print(f"Fitting... {status.get('progress', '?')}%")
    time.sleep(delay)
    delay = min(delay * 2, 30)

# Get results
results = requests.get(f"{BASE}/api/v1/models/{model_hash}/results",
                       headers=HEADERS,
                       params={"sections": "channel_summary,model_stats"}).json()
for ch in results["results"]["channel_summary"]:
    print(f"{ch['Channel']}: ROI {ch['ROI']:.1f}")
```

## Quick start (curl)

```bash
API_KEY="simba_sk_..."
BASE="https://demo.simba-mmm.com"

# Upload data
curl -X POST "$BASE/api/v1/ingest?name=q1_data" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: text/csv" \
  --data-binary @marketing_data.csv

# Create model (replace uploaded_file_id with id from upload)
curl -X POST "$BASE/api/v1/models" \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"data_source": {"uploaded_file_id": 1}, "date_column": "date", "kpi_column": "revenue", "hierarchy_column": "brand", "channels": [{"name": "TV", "activity_column": "tv_grps", "spend_column": "tv_spend"}]}'

# Poll status (replace MODEL_HASH)
curl "$BASE/api/v1/models/MODEL_HASH/status" -H "Authorization: Bearer $API_KEY"

# Get results
curl "$BASE/api/v1/models/MODEL_HASH/results?sections=channel_summary,model_stats" \
  -H "Authorization: Bearer $API_KEY"
```

## Rate limits, backoff, and reasonable use

Direct REST API and MCP clients share the platform's Redis-backed rate limits, per-user and organization concurrency caps, and [reasonable use guardrails](https://getsimba.ai/terms/#reasonable-use):

- **Poll with backoff:** Start at 5 to 10 seconds and increase delay up to 30 to 60 seconds during long model fits or optimizations. Never poll in a tight loop.
- **Honor `429` responses:** Wait at least `Retry-After` (or `retry_after_seconds` on `compute_throttled`) before sending the next request. Model and result reads remain available while an organization compute queue is throttled or paused.
- **Stop retrying terminal errors:** Do not automatically retry `400`, `401`, `402`, `403`, `404`, `409`, `412`, or `422` responses (including `queue_limit` or `subscription_limit` until slots free up or entitlements change). Never auto-retry non-idempotent write endpoints (`POST /api/v1/models`, `POST .../optimize`, `POST .../scenario`) without inspecting existing runs first.

See the [Simba REST API rate limits guide](https://docs.simba-mmm.com/docs/api/#rate-limits) for per-route limits.
