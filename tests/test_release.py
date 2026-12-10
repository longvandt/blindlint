"""Checks that keep the release files and the README example honest."""

import json
import re
import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parent.parent


def test_changelog_has_current_version():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    changelog = (ROOT / "CHANGELOG.md").read_text()
    assert re.search(rf"^## \[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}$", changelog, re.M)
    assert f"[{version}]: https://github.com/longvandt/blindlint/releases/tag/v{version}" in changelog


def test_readme_example_matches_real_output():
    readme = (ROOT / "README.md").read_text()
    command = "blindlint check examples/leaky-paper.pdf --venue iclr"
    shown = readme.split(f"$ {command}\n", 1)[1].split("```", 1)[0].strip()
    run = subprocess.run(
        [sys.executable, "-m", "blindlint", *command.split()[1:]],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 1
    assert run.stdout.strip() == shown, "README example is out of date: rerun the command and paste its output"


def test_mcp_registry_entry_matches():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    server = json.loads((ROOT / "server.json").read_text())
    assert server["version"] == version and [p["version"] for p in server["packages"]] == [version]
    assert server["packages"][0]["identifier"] == "blindlint" and len(server["description"]) <= 100
    # the registry checks that the PyPI description (the README) names the server
    assert f"<!-- mcp-name: {server['name']} -->" in (ROOT / "README.md").read_text()


def test_citation_file_has_current_version():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert re.search(rf"^version: {re.escape(version)}$", (ROOT / "CITATION.cff").read_text(), re.M)
