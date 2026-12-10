"""Explicit tool effects. MCP annotations are hints, never authorization."""

from mcp.types import ToolAnnotations

READ_ONLY = frozenset(
    [
        "show_response_curves",
        "show_decomposition",
        "show_optimizer_allocation",
        "get_workflow_guidance",
        "get_recipe_draft",
        "get_recipe_draft_template",
        "get_recipe_revision_authoring",
        "list_recipe_drafts",
        "get_data_schema",
        "get_data_report",
        "validate_dataset",
        "list_uploads",
        "get_upload",
        "list_models",
        "get_model",
        "get_model_status",
        "list_projects",
        "get_contribution_groups",
        "get_optimizer_results",
        "get_scenario_template",
        "get_scenario_results",
        "list_runs",
        "list_studies",
        "get_study",
        "get_study_overview",
        "get_launch_eligibility",
        "list_study_recipes",
        "get_recipe_revision",
        "diff_recipe_revisions",
        "validate_study_recipe",
        "list_study_runs",
        "get_study_run",
        "list_quality_policies",
        "get_quality_policy",
        "diff_quality_policies",
        "list_pipelines",
        "list_pipeline_versions",
        "get_pipeline_run",
        "list_campaigns",
        "get_campaign_report",
        "get_campaign_incrementality",
        "get_campaign_marginal_returns",
        "recommend_campaign_budgets",
        "recommend_campaign_bid_targets",
        "list_incrementality_tests",
        "recommend_incrementality_tests",
        "get_incrementality_test",
        "get_incrementality_test_design",
        "list_study_decisions",
        "get_study_champion",
        "get_study_prediction_access",
        "get_study_validation_resolutions",
        "get_backend_capabilities",
    ]
)
# Any operation that can replace/remove existing state is conservative/destructive.
DESTRUCTIVE = frozenset(
    [
        "update_recipe_draft",
        "delete_model",
        "unsave_model",
        "save_model",
        "rename_model",
        "rename_project",
        "link_var_model",
        "unlink_var_model",
        "set_contribution_groups",
        "update_run",
        "set_run_pinned",
        "update_study",
        "cancel_study_run",
        "retire_quality_policy",
        "set_pipeline_schedule",
        "set_campaign_mapping",
    ]
)
IDEMPOTENT_WRITES = frozenset(
    [
        "retire_quality_policy",
        "declare_study_holdout_use",
        "create_recipe_draft",
        "publish_recipe_draft",
        "update_recipe_draft",
        "launch_study_run",
        "design_incrementality_test",
        "save_incrementality_test_design",
        "delete_model",
        "rename_model",
        "rename_project",
        "set_run_pinned",
        "set_contribution_groups",
        "unlink_var_model",
        "set_pipeline_schedule",
        "set_campaign_mapping",
    ]
)
ADDITIVE_WRITES = frozenset(
    [
        "declare_study_holdout_use",
        "create_recipe_draft",
        "publish_recipe_draft",
        "upload_data",
        "create_model",
        "create_var_model",
        "create_project",
        "run_optimizer",
        "run_scenario",
        "run_pipeline",
        "create_incrementality_test",
        "import_incrementality_tests",
        "design_incrementality_test",
        "save_incrementality_test_design",
        "create_study",
        "create_study_recipe",
        "revise_study_recipe",
        "refreeze_recipe_revision",
        "launch_study_run",
        "create_quality_policy",
        "evaluate_study_run",
        "get_model_results",
        "list_study_evaluations",
        "assess_study_validation_pair",
        "compare_study_runs",
        "recommend_study_run",
        "adopt_model_into_study",
    ]
)


def annotations_for(name: str) -> ToolAnnotations:
    if name not in READ_ONLY | DESTRUCTIVE | ADDITIVE_WRITES:
        raise ValueError(f"Classify tool effects before registering {name}")
    return ToolAnnotations(
        read_only_hint=name in READ_ONLY,
        destructive_hint=name in DESTRUCTIVE,
        idempotent_hint=name in READ_ONLY | IDEMPOTENT_WRITES,
        open_world_hint=name != "get_workflow_guidance",
    )
