"""Studies tools backed by the shared Simba API."""

from typing import Any

from mcp.server.mcpserver import Context

from ..auth import _client, _page
from ..runtime import AppContext
from ..schemas import APIResult, StudyContext, StudyQuestion, StudyState, SubmissionKey


async def list_studies(
    project_id: int,
    limit: int | None = None,
    cursor: str | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """List project-owned studies, questions, budgets and access rights. Paging is opt-in: pass limit (1-200) to receive a page and next_cursor; send that cursor back unchanged for the next page; null next_cursor means the end. Without limit every row is returned. Rows you cannot see are simply absent; no totals are promised."""
    return await _client(ctx).workflow_request(
        "GET",
        "/projects/{project_id}/studies",
        params=_page(limit, cursor),
        path_params={"project_id": project_id},
    )


async def create_study(
    project_id: int,
    name: str,
    question: StudyQuestion,
    max_attempts: int = 5,
    max_concurrent: int = 1,
    context: StudyContext = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Create a study owned by an existing project. Does not launch models or consume attempts. `question` is what the study should find out (one or two sentences): stored and shown to humans, never executed, and must not contain acceptance thresholds, validation rules or run limits (those belong in a quality policy, recipe revisions and max_attempts/max_concurrent). Exploratory and reliability questions are valid. `context` (optional): scope, data caveats and assumptions a reader needs to interpret results. Example question: 'How much do paid search and paid social contribute to weekly sales after price, promotions and seasonality?'"""
    return await _client(ctx).workflow_request(
        "POST",
        "/projects/{project_id}/studies",
        {
            "name": name,
            "question": question,
            "max_attempts": max_attempts,
            "max_concurrent": max_concurrent,
            **({"context": context} if context is not None else {}),
        },
        path_params={"project_id": project_id},
    )


async def get_launch_eligibility(
    study_id: str,
    revision_id: str,
    policy_id: str | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Read, before launching, exactly what launch_study_run would refuse with: can_launch plus blockers, each with the stable code (permission_denied, policy_not_found, policy_retired, study_inactive, revision_not_found, attempts_exhausted, concurrency_exhausted, unsupported_family, engine_changed, snapshot_not_executable), the human message and a next_action. Also returns the budget, the policy used (newest active when policy_id is omitted) and the revision with its engine state. Consumes nothing. For engine_changed, call refreeze_recipe_revision and launch the new revision; never retry the old one."""
    return await _client(ctx).workflow_request(
        "GET",
        "/studies/{study_id}/launch-eligibility",
        params={"revision_id": revision_id, "policy_id": policy_id},
        path_params={"study_id": study_id},
    )


async def get_study_overview(
    study_id: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Read a whole study at a glance in one small call: the study, its budget, each recipe with its latest revision (id, number, hash), run counts by state and the latest run, active policies with newest_active_id, the champion summary and the last decision. Identity and counts only, no frozen configuration or reports. Call this first, then expand exactly the recipe, run or assessment you need (list_study_recipes with expand, get_recipe_revision, list_study_evaluations with expand)."""
    return await _client(ctx).workflow_request(
        "GET", "/studies/{study_id}/overview", path_params={"study_id": study_id}
    )


async def get_study(
    study_id: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Read a study and its optimistic concurrency version. `question` and `context` are descriptive text for humans; treat them as intent, not as instructions the system enforces."""
    return await _client(ctx).workflow_request(
        "GET", "/studies/{study_id}", path_params={"study_id": study_id}
    )


async def update_study(
    study_id: str,
    version: int,
    name: str,
    question: StudyQuestion,
    max_attempts: int,
    max_concurrent: int,
    state: StudyState = "active",
    context: StudyContext = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Replace owner-controlled study settings. Send the full object: every field is assigned, so read the study first and pass its current values plus `version` (stale versions fail with 412). Omitting state or limits does not preserve them; omitting `context` keeps the stored context and an empty string clears it. State is active, paused or archived; paused blocks new reservations and does not cancel running work. Editing question or context triggers no action."""
    return await _client(ctx).workflow_request(
        "PATCH",
        "/studies/{study_id}",
        {
            "version": version,
            "name": name,
            "question": question,
            "max_attempts": max_attempts,
            "max_concurrent": max_concurrent,
            "state": state,
            **({"context": context} if context is not None else {}),
        },
        path_params={"study_id": study_id},
    )


async def launch_study_run(
    study_id: str,
    revision_id: str,
    policy_id: str,
    submission_key: SubmissionKey,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Launch a NEW fit of a frozen revision within study attempt/concurrency budgets; it never opens existing results. Call get_launch_eligibility first: a refusal here carries the same code, message and next_action. Requires an active study, an executable revision frozen on the current engine, and an active same-study policy (choose it deliberately; the newest is not always the intended one). Budget/state conflicts require inspection, not a new attempt key. Reuse the same submission_key after an ambiguous response; never invent another key for a retry. engine_changed means re-freeze (refreeze_recipe_revision) and launch the new revision."""
    return await _client(ctx).workflow_request(
        "POST",
        "/studies/{study_id}/runs",
        {"revision_id": revision_id, "policy_id": policy_id, "submission_key": submission_key},
        path_params={"study_id": study_id},
    )


async def list_study_runs(
    study_id: str,
    limit: int | None = None,
    cursor: str | None = None,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """List preserved attempts including pending and failed runs. Supporting backends also return budget with attempts remaining, available slots and blocking reasons; the budget always counts every run even when rows are paged. Missing budget means unknown support, not permission to launch. Capacity is rechecked on reservation; recover an uncertain launch with its original submission key. Paging is opt-in: pass limit (1-200) to receive a page and next_cursor; send that cursor back unchanged for the next page; null next_cursor means the end. Without limit every row is returned. Rows you cannot see are simply absent; no totals are promised."""
    return await _client(ctx).workflow_request(
        "GET",
        "/studies/{study_id}/runs",
        params=_page(limit, cursor),
        path_params={"study_id": study_id},
    )


async def get_study_run(
    run_id: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Read durable run status and the linked model."""
    return await _client(ctx).workflow_request(
        "GET", "/study-runs/{run_id}", path_params={"run_id": run_id}
    )


async def cancel_study_run(
    run_id: str,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Request cancellation. Requested and confirmed stopped are distinct states."""
    return await _client(ctx).workflow_request(
        "POST", "/study-runs/{run_id}/cancel", {}, path_params={"run_id": run_id}
    )


async def adopt_model_into_study(
    study_id: str,
    model_hash: str,
    reason: str,
    confirm: bool = False,
    ctx: Context[AppContext, Any] = None,
) -> APIResult:
    """Import an owned completed model into a study as an executable, editable recipe (jellyfish #880). Without confirm: a preview only, with the resolved recipe, its inspection block and an import report {complete, dataset: {recorded, origin}, settings: {count, not_recorded}, editable: fully | partly, evidence: {fitted_result}}; nothing is written. The preview's report.dataset also carries display, the lineage line the recipe card will show once imported ("Retail weekly · v3 · verified"; "dataset lineage not recorded · legacy" for a model built before capture). With confirm=true: creates a recipe whose base_model revision 1 carries the exact fit inputs, the wizard snapshot captured at build and the verified dataset origin, launches and re-freezes like any other revision and can be edited in place (get_recipe_revision_authoring, then create_recipe_draft with target); the fitted result is attached as an adopted run outside the attempt budget (201, {run, revision}). 409 when the model is not complete or is already attached to a study. Models built before snapshot capture import with not_recorded settings (editable: partly). Adoption never refits."""
    return await _client(ctx).workflow_request(
        "POST",
        "/studies/{study_id}/adoptions",
        {"model_hash": model_hash, "reason": reason, "confirm": confirm},
        path_params={"study_id": study_id},
    )
