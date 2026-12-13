"""Run with python -I against one built wheel, independently of the source tree."""

import sys
import tempfile
from pathlib import Path


def main():
    wheel = next(Path(sys.argv[1]).glob("simba_mcp-*.whl")).resolve()
    sys.path.insert(0, str(wheel))
    from simba_mcp import guidance
    from simba_mcp.guidance.__main__ import export

    assert ".whl" in guidance.__file__, guidance.__file__
    index = guidance.read_guidance()
    assert {
        "mmm",
        "results",
        "priors",
        "optimiser",
        "studies",
        "var",
        "campaigns",
        "reporting",
    } == {topic["topic"] for topic in index["topics"]}
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory)
        export(target)
        assert export(target, check=True)
        for topic in index["topics"]:
            for section in topic["sections"]:
                assert "content" in guidance.read_guidance(topic["topic"], section)
    from importlib.resources import files

    import anyio

    from simba_mcp.evaluation.role_workflows import role_workflows
    from simba_mcp.evaluation.runner import run_case
    from simba_mcp.server import create_server

    example = next(item for item in role_workflows() if item.case.id == "role_actual_data")

    async def verify_role():
        server = create_server("compact", profile="marketer")
        trial = await run_case(example.case, mcp_server=server)
        assert trial.passed, trial.assertions
        assert trial.unintended_writes == 0

    anyio.run(verify_role)

    baseline = files("simba_mcp.evaluation").joinpath("baseline")
    for name in ("tool_schema_snapshot.json", "tools.md", "tools-compact.md"):
        assert baseline.joinpath(name).is_file()
    for topic in guidance.MANIFEST["topics"].values():
        for section, source in topic["sections"].items():
            relative = "SKILL.md" if section == "entrypoint" else f"references/{section}.md"
            released = baseline.joinpath("skills", topic["skill"], relative)
            assert released.read_bytes() == guidance.CONTENT.joinpath(source).read_bytes()

    html = files("simba_mcp").joinpath("ui/charts.html").read_text(encoding="utf-8")
    assert "ui/initialize" in html
    assert len(html.encode("utf-8")) <= 30_000
    import importlib
    import zipfile

    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
    shipped_dev_eval = [
        name
        for name in names
        if "result_acceptance" in Path(name).name or "simba_mcp/evaluation/hosts/" in name
    ]
    assert not shipped_dev_eval, (
        f"Dev-only evaluation harnesses must not ship in the wheel: {shipped_dev_eval}"
    )
    for name in names:
        if name.startswith("simba_mcp/evaluation/") and name.endswith(".py"):
            if Path(name).name == "__main__.py":
                continue
            mod = name.removesuffix(".py").replace("/", ".")
            if mod.endswith(".__init__"):
                mod = mod.removesuffix(".__init__")
            importlib.import_module(mod)
    print("Wheel guidance, standalone native export and registered marketer workflow verified.")


if __name__ == "__main__":
    main()
