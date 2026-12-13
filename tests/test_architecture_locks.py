"""Architectural meta-locks enforcing docs/engineering.md structurally across simba-mcp.

Prevents silent package sprawl and security/observability regressions:
1. Top-level ``src/simba_mcp/*.py`` modules may only shrink (new subsystems belong in subpackages).
2. ``src/simba_mcp/evaluation/result_acceptance*.py`` may only shrink (retire old generations
   rather than stacking new ones in the published wheel).
3. Demo sandbox fixture/client modules never import network clients or read ``os.environ``, and
   ``create_demo_app`` initializes hosted JSON logging and scrubbed error tracking.
4. GitHub Actions pins in ``.github/workflows/ci.yml`` stay SHA-pinned and consistent across jobs.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "simba_mcp"

# Shrink-only baseline of top-level modules. Group new subsystems into cohesive subpackages.
LEGACY_TOP_LEVEL_MODULES = frozenset(
    {
        "__init__.py",
        "__main__.py",
        "api_client.py",
        "auth.py",
        "benchmark.py",
        "catalogue.py",
        "configuration.py",
        "demo.py",
        "demo_client.py",
        "demo_fixtures.py",
        "error_tracking.py",
        "errors.py",
        "logging_config.py",
        "measurements.py",
        "metadata.py",
        "oauth.py",
        "outcome_store.py",
        "outcomes.py",
        "performance.py",
        "profiles.py",
        "reference.py",
        "request_budget.py",
        "request_context.py",
        "runtime.py",
        "server.py",
        "telemetry.py",
        "user_profiles.py",
        "visuals.py",
    }
)

# Shrink-only cap on stacked historical acceptance harnesses inside the published package.
LEGACY_ACCEPTANCE_MODULES = frozenset(
    {
        "result_acceptance.py",
        "result_acceptance_fresh.py",
        "result_acceptance_v2.py",
        "result_acceptance_v3.py",
        "result_acceptance_v4.py",
    }
)

FORBIDDEN_DEMO_IMPORTS = frozenset({"httpx", "requests", "urllib", "socket", "http"})


def _imports_in(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    return found


def test_top_level_package_does_not_grow_flat_modules():
    present = {p.name for p in PKG.glob("*.py")}
    added = sorted(present - LEGACY_TOP_LEVEL_MODULES)
    assert not added, (
        "Do not add new flat modules to src/simba_mcp/; place new subsystems in cohesive "
        f"subpackages per docs/engineering.md: {added}"
    )
    removed = sorted(LEGACY_TOP_LEVEL_MODULES - present)
    assert not removed, (
        f"Top-level module(s) moved or removed; tighten LEGACY_TOP_LEVEL_MODULES: {removed}"
    )


def test_evaluation_does_not_stack_new_acceptance_versions():
    present = {p.name for p in (PKG / "evaluation").glob("result_acceptance*.py")}
    added = sorted(present - LEGACY_ACCEPTANCE_MODULES)
    assert not added, (
        "Retire older result_acceptance*.py modules instead of stacking new generations in "
        f"src/simba_mcp/evaluation/: {added}"
    )
    removed = sorted(LEGACY_ACCEPTANCE_MODULES - present)
    assert not removed, (
        f"Acceptance module(s) retired; tighten LEGACY_ACCEPTANCE_MODULES: {removed}"
    )


def test_demo_sandbox_stays_offline_and_initializes_observability():
    for name in ("demo_client.py", "demo_fixtures.py"):
        path = PKG / name
        bad_imports = sorted(_imports_in(path) & FORBIDDEN_DEMO_IMPORTS)
        assert not bad_imports, f"{name} must not import network libraries: {bad_imports}"
        source = path.read_text(encoding="utf-8")
        assert "os.environ" not in source and "os.getenv" not in source, (
            f"{name} must never read environment variables or credentials"
        )

    demo_source = (PKG / "demo.py").read_text(encoding="utf-8")
    assert "logging_config.configure_logging(serving_http=True)" in demo_source
    assert "error_tracking.init_error_tracking(" in demo_source


def test_ci_workflow_action_pins_are_sha_pinned_and_consistent():
    ci_text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    uses_by_action: dict[str, set[str]] = {}
    for match in re.finditer(r"uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)@([^\s#]+)", ci_text):
        action, ref = match.group(1), match.group(2)
        assert re.fullmatch(r"[0-9a-f]{40}", ref), f"{action}@{ref} must be pinned by 40-hex SHA"
        uses_by_action.setdefault(action, set()).add(ref)
    inconsistent = {a: sorted(refs) for a, refs in uses_by_action.items() if len(refs) > 1}
    assert not inconsistent, f"Inconsistent GitHub Action SHA pins in ci.yml: {inconsistent}"
