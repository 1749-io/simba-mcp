"""Verify relative Markdown links and UTF-8 encoding across tracked repository docs."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[1]
# Guidance source templates are verified after export by tests/guidance/test_coverage.py.
SKIP_PREFIXES = ("src/simba_mcp/guidance/content/",)

FENCE_RE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
LINK_RE = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
OUTSIDE = "../"


def extract_links(text: str) -> list[tuple[int, str]]:
    """Return (line_number, target) pairs for Markdown links outside code."""
    found: list[tuple[int, str]] = []
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        bare = INLINE_CODE_RE.sub("", line)
        found.extend((lineno, match.group(1)) for match in LINK_RE.finditer(bare))
    return found


def resolve_relative_target(source: str, target: str) -> str | None:
    """Resolve a Markdown link target to a repo-relative POSIX path, or None if external."""
    if SCHEME_RE.match(target) or target.startswith(("#", "//")):
        return None
    path = target.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return None
    base = PurePosixPath() if path.startswith("/") else PurePosixPath(source).parent
    parts: list[str] = []
    for part in (base / unquote(path).lstrip("/")).parts:
        if part == "..":
            if not parts:
                return OUTSIDE
            parts.pop()
        elif part != ".":
            parts.append(part)
    return "/".join(parts)


@pytest.fixture(scope="module")
def tracked_paths() -> tuple[set[str], set[str]]:
    if not (ROOT / ".git").exists():
        pytest.skip("git checkout not present")
    proc = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        pytest.skip(f"git ls-files failed: {proc.stderr.decode(errors='replace')}")
    files = {entry for entry in proc.stdout.decode("utf-8").split("\0") if entry}
    folders = {str(p) for f in files for p in PurePosixPath(f).parents if str(p) != "."}
    return files, folders


def test_tracked_markdown_relative_links_resolve(tracked_paths: tuple[set[str], set[str]]):
    files, folders = tracked_paths
    broken: list[str] = []
    for rel in sorted(files):
        if not rel.lower().endswith(".md") or rel.startswith(SKIP_PREFIXES):
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for lineno, target in extract_links(text):
            resolved = resolve_relative_target(rel, target)
            if resolved is not None and resolved not in files and resolved not in folders:
                broken.append(f"{rel}:{lineno} -> {target}")
    assert not broken, "Broken relative Markdown links:\n  " + "\n  ".join(broken)


def test_tracked_markdown_has_no_utf8_bom(tracked_paths: tuple[set[str], set[str]]):
    files, _ = tracked_paths
    offenders: list[str] = []
    for rel in sorted(files):
        if not rel.lower().endswith(".md"):
            continue
        path = ROOT / rel
        if path.is_file() and path.read_bytes().startswith(b"\xef\xbb\xbf"):
            offenders.append(rel)
    assert not offenders, f"Tracked Markdown files start with UTF-8 BOM: {offenders}"


def test_link_resolver_ignores_code_and_detects_escapes():
    sample = (
        "[ok](docs/setup.md#install) [ext](https://example.com) [hash](#top)\n"
        "`[inline](missing.md)`\n"
        "```markdown\n"
        "[fenced](missing.md)\n"
        "```"
    )
    assert extract_links(sample) == [
        (1, "docs/setup.md#install"),
        (1, "https://example.com"),
        (1, "#top"),
    ]
    assert resolve_relative_target("README.md", "docs/setup.md#install") == "docs/setup.md"
    assert resolve_relative_target("docs/a.md", "../README.md") == "README.md"
    assert resolve_relative_target("README.md", "../outside.md") == OUTSIDE
    assert resolve_relative_target("README.md", "https://example.com") is None
