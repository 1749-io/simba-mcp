"""Safe, actionable additions to legacy error dictionaries."""

from typing import Any

# Backend workflow codes (jellyfish #824) and the recovery each one calls for. The backend
# sends `code` beside its unchanged human message; it wins over the status-derived guess.
NEXT_ACTIONS: dict[str, str] = {
    "hierarchical_group_limit": (
        "Check the project's group limit. Filter or combine groups in the input before resubmitting."
    ),
    "engine_changed": "Validate and save a new recipe revision, then launch that revision.",
    "snapshot_not_executable": "Author a validated API recipe from the snapshot before launching.",
    "study_inactive": "The study is paused or archived; ask the owner to reactivate or pick another study.",
    "attempts_exhausted": "The attempt budget is used up; stop launching or ask the owner to raise max_attempts.",
    "concurrency_exhausted": "Wait for a running fit to finish, then retry with the same submission_key.",
    "stale_version": "Reload the object, reconcile your change, and resend with the current version.",
    "stale_evidence": "Re-run the pair assessment, then resolve against the new evidence hash.",
    "policy_not_found": "List the study's quality policies and pick one that belongs to it.",
    "policy_retired": "Choose the newest policy whose retired_at is null.",
    "provenance_missing": "Supply the source dataset or pipeline version again, or proceed without lineage claims.",
    "manual_signoff_requires_session": "Hand this step to the signed-in owner in the app; do not retry with an API key.",
    "submission_key_conflict": "Reuse a submission_key only with identical inputs; otherwise choose a new key.",
    "run_in_progress": "A run of this pipeline is already queued or running; poll get_pipeline_run with the returned run_id instead of starting another.",
    "queue_unavailable": "The run could not be queued and will not run; wait a minute, then call run_pipeline again.",
    "calibration_refused": "Nothing was created. Read each entry in `tests` (its reason and message): pass channel (a model activity column) for channel_not_in_model, confirm_kpi only if the test truly measured this model's KPI, add incremental spend to the test for no_spend, or drop that test.",
    "import_invalid": "The file is not in the chosen source's format; check that source matches the tool that produced the file, or use the csv template.",
    "ai_disabled_by_org": (
        "Your organization disabled AI assistant and OAuth MCP access. Ask an organization "
        "administrator to enable Allow AI assistant under Teams > Organizations, or use a "
        "programmatic API key if allowed by your policy."
    ),
    "mcp_plan_required": (
        "Simba MCP and API access requires the Platform + AI Agent MCP or Enterprise plan. "
        "Contact info@1749.io to upgrade."
    ),
    "mcp_disabled_by_admin": (
        "Contact your administrator or info@1749.io to request MCP access for your account."
    ),
    "mcp_disabled_by_org": (
        "Hosted MCP access is currently disabled for your organization. Contact your "
        "administrator or info@1749.io before retrying."
    ),
    "rest_api_disabled_by_org": (
        "Direct REST API access is currently disabled for your organization. Contact your "
        "administrator or info@1749.io before retrying."
    ),
    "queue_limit": (
        "Your user or organization concurrency slot limit is full. Wait for an active job to "
        "finish (or revoke an unneeded queued fit) before submitting another job; do not "
        "retry in a tight loop."
    ),
    "compute_throttled": (
        "Your organization's compute queue is temporarily throttled or paused under reasonable "
        "use. Wait for retry_after_seconds (at least 60 seconds) or check with your "
        "administrator before submitting new jobs; model and result reads remain available."
    ),
    "subscription_limit": (
        "Your plan or trial quota was reached. Stop retrying and review Profile > Subscription "
        "or contact info@1749.io to upgrade."
    ),
    "storage_scope": "Check your access and choose a project you own and can edit.",
    "storage_limit": "Review storage usage or contact your administrator before uploading.",
    "storage_unresolved": "Contact support to review storage ownership before uploading.",
    "company_usage_limit": (
        "Your organization's 30-day usage allowance was reached. Stop retrying and check with "
        "your organization administrator."
    ),
    # simba-mcp#26: raised by this server, not the backend, before the tool body runs.
    "invalid_arguments": (
        "Fix the listed fields to match the tool's input schema (e.g. pass a list, not a "
        "comma-separated string; an object, not a JSON string), then call again."
    ),
}


def api_error(status: int, payload: Any = None) -> dict:
    # Never expose HTML gateway bodies or transport exception strings.
    result = dict(payload) if isinstance(payload, dict) else {"error": "Backend request failed."}
    result.setdefault("error", "Backend request failed.")
    result["_status_code"] = status
    code, action = {
        400: ("invalid_request", "Check the input fields against backend schema/validation."),
        401: ("authentication_required", "Supply this caller's Simba API key."),
        402: (
            "entitlement_required",
            "Review the backend subscription or usage limit before proceeding.",
        ),
        405: (
            "unsupported_operation",
            "Check whether this backend supports the requested operation.",
        ),
        422: ("invalid_request", "Check the input fields against backend schema/validation."),
        403: ("permission_denied", "Check this caller's scopes and object access."),
        404: ("not_found", "Check the object ID and whether this backend supports the operation."),
        409: (
            "conflict",
            "Reload the object and inspect budget, state and evidence before proceeding.",
        ),
        412: (
            "revision_conflict",
            "Reload the latest revision and reconcile changes; do not blindly repeat.",
        ),
        413: (
            "payload_too_large",
            "Reduce upload size or request fewer result sections/channels or smaller pages; do not silently truncate evidence.",
        ),
        429: (
            "rate_limited",
            "Honor Retry-After (or retry_after_seconds) with backoff before another read; "
            "reconcile uncertain writes before repeating and never spin in a tight loop.",
        ),
    }.get(
        status,
        (
            "backend_unavailable",
            "Retry reads later. Reconcile writes; reuse the same study submission key and inputs.",
        ),
    )
    backend_code = result.get("code")
    if not (isinstance(backend_code, str) and backend_code):
        error_type = result.get("error_type")
        if isinstance(error_type, str) and error_type in NEXT_ACTIONS:
            backend_code = error_type
    if isinstance(backend_code, str) and backend_code:
        code, action = backend_code, NEXT_ACTIONS.get(backend_code, action)
    result.setdefault("_error_code", code)
    result.setdefault("_next_action", action)
    return result
