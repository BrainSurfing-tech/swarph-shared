"""Release metadata must agree with the package's public version."""

from __future__ import annotations

import re
from pathlib import Path

import swarph_shared


def test_version_constant_matches_pyproject():
    root = Path(__file__).resolve().parents[1]
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert match, "pyproject.toml must declare the package version"
    assert swarph_shared.__version__ == match.group(1)


def test_publish_workflow_refuses_tags_outside_main_history():
    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "pypi-publish.yml").read_text(
        encoding="utf-8"
    )
    assert "fetch-depth: 0" in workflow
    assert 'git rev-parse "$GITHUB_SHA^{commit}"' in workflow
    assert 'git merge-base --is-ancestor "$tag_commit" origin/main' in workflow


def test_publish_waits_for_the_whole_suite_at_the_tagged_commit():
    """Card #588: a text check, so changing the gate means changing this test too."""
    workflows = Path(__file__).resolve().parents[1] / ".github" / "workflows"
    publish = (workflows / "pypi-publish.yml").read_text(encoding="utf-8")
    tests = (workflows / "tests.yml").read_text(encoding="utf-8")

    assert "\n  tests:\n    name: Tests\n    uses: ./.github/workflows/tests.yml\n" in publish
    publish_job = publish.split("\n  publish:\n")[1]
    assert "\n    needs: [build, tests]\n" in publish_job
    # either key could let the publish job run after a red suite
    assert not re.search(r"^[\s-]*(if|continue-on-error):", publish_job + tests, re.MULTILINE)
    # without a ref, checkout takes the commit of the event: the tagged one
    assert not re.search(r"^\s*ref:", tests, re.MULTILINE)
    assert "\n          env -u MESH_GATEWAY_URL pytest --junit-xml=junit.xml\n" in tests
    assert "\n          assert ran >= 200, " in tests
    for action in re.findall(r"uses:\s+([^.\s]\S*)", publish + tests):
        assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", action), f"{action} is not pinned to a commit"
