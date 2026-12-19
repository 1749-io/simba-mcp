# Executable synthetic examples

<!-- Generated from evaluation.role_workflows by guidance.coverage. -->

These examples execute through registered selected profiles with HTTPX MockTransport. Identifiers and outputs are synthetic, not live acceptance. Follow the declared prerequisites before using real objects. Refusals and uncertain writes never authorize a retry.

## create_mmm

Create one explicitly authorized synthetic MMM and inspect status.

Profiles: data_scientist, full.

Prerequisites: Dataset/schema prerequisites and user fit budget are supplied; fixture performs no real fit.

Interpretation and recovery: Marketer/reviewer must stop and reconnect with full before authoring. Pending status is not acceptance.

Step 1:

```json
{
  "name": "create_model",
  "arguments": {
    "uploaded_file_id": 1,
    "date_column": "date",
    "kpi_column": "units",
    "channels": [
      {
        "name": "Search",
        "activity_column": "search_clicks",
        "spend_column": "search_spend"
      }
    ],
    "seasonality": true,
    "sampler": {
      "chains": 2,
      "tune": 100,
      "n_samples": 100
    },
    "priors": [
      {
        "channel": "Search",
        "distribution": "halfnormal",
        "sd": 0.32
      }
    ],
    "seasonality_n": 0,
    "weekly_seasonality_n": 3,
    "seasonality_prior_scale": 0.5,
    "intercept_prior": 1.25,
    "intercept_lower": 0,
    "intercept_upper": 1.75
  }
}
```

Expected observable fields:

```json
{
  "model_hash": "model-example",
  "status": "pending"
}
```

Step 2:

```json
{
  "name": "get_model_status",
  "arguments": {
    "model_hash": "model-example"
  }
}
```

Expected observable fields:

```json
{
  "model_hash": "model-example",
  "status": "complete"
}
```
