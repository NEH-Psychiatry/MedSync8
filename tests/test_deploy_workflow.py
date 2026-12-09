"""Regression guard for the GHCR image reference in .github/workflows/deploy-azure.yml.

`github.repository_owner` preserves the organization's mixed case, and Docker
rejects an image reference whose repository name contains uppercase letters.
The first run of the workflow therefore failed before building anything:

    invalid tag "ghcr.io/<Mixed-Case-Org>/medsync8:sha-...": repository name must be lowercase

The test runs the workflow's own "Set image reference" script with a synthetic
mixed-case owner and checks the tags handed to docker/build-push-action.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO: Path = Path(__file__).resolve().parents[1]
WORKFLOW: Path = REPO / ".github" / "workflows" / "deploy-azure.yml"
BASH: str | None = None if sys.platform == "win32" else shutil.which("bash")

OWNER: str = "Example-Org"  # synthetic; mixed-case like a real organization name
SHA: str = "0123456789abcdef0123456789abcdef01234567"  # synthetic commit SHA
IMAGE: str = "ghcr.io/example-org/medsync8"

_EXPRESSION: re.Pattern[str] = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")


def _block(lines: list[str], header: str, after: str = "") -> str:
    """Dedented body of the first `header` block scalar at or below the `after` line."""
    stripped = [line.strip() for line in lines]
    start = stripped.index(header, stripped.index(after) if after else 0)
    indent = len(lines[start]) - len(lines[start].lstrip())
    body: list[str] = []
    for line in lines[start + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    return textwrap.dedent("\n".join(body))


def _render(text: str, outputs: dict[str, str]) -> str:
    """Evaluate the GitHub expressions these fields may use; any other one is a KeyError."""
    context = {
        "github.repository_owner": OWNER,
        "github.sha": SHA,
        **{f"steps.image.outputs.{name}": value for name, value in outputs.items()},
    }
    return _EXPRESSION.sub(lambda match: context[match.group(1)], text)


@pytest.mark.skipif(BASH is None, reason="runs the workflow's shell step; needs bash")
def test_image_tags_are_lowercase_for_a_mixed_case_owner(tmp_path: Path) -> None:
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    github_output = tmp_path / "github_output"
    subprocess.run(
        [BASH, "-e", "-c", _render(_block(lines, "run: |", after="id: image"), {})],
        check=True, timeout=30,
        env={"PATH": os.environ.get("PATH", os.defpath), "GITHUB_REPOSITORY_OWNER": OWNER,
             "GITHUB_SHA": SHA, "GITHUB_OUTPUT": str(github_output)},
    )
    outputs = dict(line.split("=", 1) for line in github_output.read_text().splitlines())

    # `ref` is the job output Azure Container Apps pulls; both tags are pushed.
    assert outputs["ref"] == f"{IMAGE}:sha-{SHA}"
    tags = _render(_block(lines, "tags: |"), outputs).split()
    assert tags == [f"{IMAGE}:sha-{SHA}", f"{IMAGE}:latest"]
