"""Measure named Python limits and reject regressions against the PR base."""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUDGET = ".github/ratchets/python.json"
SOURCES = ("src", "scripts")
STANDARDS = "docs/engineering.md"


def sizes(source, path):
    """Count physical lines, excluding only a leading module docstring."""
    tree = ast.parse(source, filename=path)
    lines = len(source.splitlines())
    if ast.get_docstring(tree) is not None:
        doc = tree.body[0]
        lines -= doc.end_lineno - doc.lineno + 1
    limits = {}
    locations = {}
    if lines > 800:
        limits[f"module {path}"] = lines
    seen = Counter()

    def visit(parent, prefix):
        for node in ast.iter_child_nodes(parent):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                visit(node, prefix)
                continue
            name = prefix + node.name
            seen[name] += 1
            if seen[name] > 1:
                name += f"#{seen[name]}"
            locations[node.lineno] = name
            kind, ceiling = ("class", 600) if isinstance(node, ast.ClassDef) else ("function", 150)
            span = node.end_lineno - node.lineno + 1
            if span > ceiling:
                limits[f"{kind} {path}:{name}"] = span
            visit(node, name + ".")

    visit(tree, "")
    return limits, locations


def measure():
    limits = {}
    locations = {}
    for folder in SOURCES:
        files = list((ROOT / folder).rglob("*.py"))
        if not files:
            raise ValueError(f"No Python sources in {folder}")
        for file in files:
            path = file.relative_to(ROOT).as_posix()
            counts, locations[path] = sizes(file.read_text(encoding="utf-8"), path)
            limits.update(counts)
    report = subprocess.check_output(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--isolated",
            "--no-cache",
            "--no-respect-gitignore",
            "--ignore-noqa",
            "--select",
            "C901,PLR0915",
            "--output-format",
            "json",
            "--exit-zero",
            *SOURCES,
        ],
        cwd=ROOT,
    )
    for item in json.loads(report):
        path = Path(item["filename"]).relative_to(ROOT).as_posix()
        name = locations[path][item["location"]["row"]]
        value = re.search(r"\((\d+) > \d+\)", item["message"])
        if not value:
            raise ValueError(item["message"])
        limits[f"{item['code']} {path}:{name}"] = int(value[1])
    return limits


def compare(head, base):
    for name, value in head["ceilings"].items():
        old = base["ceilings"].get(name)
        if old is None or value > old:
            yield f"{name}: {value} exceeds {old if old is not None else 'normal limit'}"
    if head["coverage"] < base["coverage"]:
        yield "Coverage floor decreased"


def validate(budget):
    floor = budget["coverage"]
    if type(floor) is not int or not 0 < floor <= 100:
        raise ValueError("Expected an integer coverage floor in 1..100")
    if any(type(n) is not int or n < 1 for n in budget["ceilings"].values()):
        raise ValueError("Expected positive integer ceilings")
    return budget


def base_budget(ref):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True)

    sha = git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
    if not git("ls-tree", "--name-only", sha, "--", BUDGET):
        # The first PR installs both the checker and its baseline.
        if git("ls-tree", "--name-only", sha, "--", "scripts/engineering.py"):
            raise ValueError("Missing base budget")
        return None
    return validate(json.loads(git("show", f"{sha}:{BUDGET}")))


def coverage_check(totals, floor):
    covered = totals["covered_lines"]
    count = totals["num_statements"]
    if count <= 0 or covered * 100 < floor * count:
        raise ValueError(f"Coverage {covered}/{count} is below {floor}%")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    parser.add_argument("--coverage", type=Path)
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    if not (ROOT / STANDARDS).read_text(encoding="utf-8").strip():
        raise ValueError("Missing engineering standards")
    actual = measure()
    if args.measure:
        sys.stdout.write(json.dumps(actual, indent=2, sort_keys=True) + "\n")
        return
    budget = validate(json.loads((ROOT / BUDGET).read_text(encoding="utf-8")))
    errors = list(compare({**budget, "ceilings": actual}, budget))
    for name, value in budget["ceilings"].items():
        if actual.get(name, 0) < value:
            errors.append(f"Tighten or remove {name} ({value} -> {actual.get(name, 0)})")
    if args.base:
        base = base_budget(args.base)
        if base is not None:
            errors.extend(compare(budget, base))
    if args.coverage:
        coverage_check(json.loads(args.coverage.read_bytes())["totals"], budget["coverage"])
    if errors:
        raise SystemExit("\n".join(errors))
    sys.stdout.write(f"Checked {len(actual)} named ceilings and {budget['coverage']}% floor.\n")


if __name__ == "__main__":
    main()
