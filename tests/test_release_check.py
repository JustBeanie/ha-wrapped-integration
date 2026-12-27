"""The release check that `.github/workflows/release.yml` runs on version tags."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest

from tools.release import check as release

CHANGELOG = """# Changelog

## [Unreleased]

## [2.0.0] - 2026-12-31

### Fixed

- Something.

## [1.0.0] - 2026-01-01

- First.

[2.0.0]: https://example.invalid/v2.0.0
"""


def test_repository_versions_agree_and_have_notes() -> None:
    """Every release file names the same version, and the CHANGELOG has its section."""
    found = set(release.versions(release.ROOT).values())
    assert len(found) == 1
    (version,) = found
    problems, notes = release.check(f"v{version}")
    assert problems == []
    assert notes


def _fixture_repo(tmp_path: Path, version: str) -> Path:
    for path in (
        "custom_components/ha_wrapped/manifest.json",
        "pyproject.toml",
        "frontend/package.json",
    ):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(release.ROOT / path, target)
        target.write_text(
            target.read_text(encoding="utf-8").replace(
                release.versions(release.ROOT)["pyproject.toml"], version, 1
            ),
            encoding="utf-8",
        )
    lock = {"version": version, "packages": {"": {"version": version}}}
    (tmp_path / "frontend/package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    return tmp_path


def test_matching_tag_returns_only_its_section(tmp_path: Path) -> None:
    """The notes stop at the next version heading and leave out the heading itself."""
    problems, notes = release.check("v2.0.0", _fixture_repo(tmp_path, "2.0.0"))
    assert problems == []
    assert notes == "### Fixed\n\n- Something."


def test_last_section_stops_at_link_references(tmp_path: Path) -> None:
    """The oldest section ends where the link references begin."""
    assert release.changelog_section(CHANGELOG, "1.0.0") == "- First."


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("v2.0.1", "pyproject.toml says 2.0.0, tag says 2.0.1"),
        ("v2.0.1", "CHANGELOG.md has no non-empty [2.0.1] section"),
        ("2.0.0", "Tag '2.0.0' is not of the form v1.2.3"),
    ],
)
def test_mismatches_are_named(tmp_path: Path, tag: str, expected: str) -> None:
    """Each disagreeing file, a missing section and a malformed tag are reported."""
    problems, _ = release.check(tag, _fixture_repo(tmp_path, "2.0.0"))
    assert expected in problems


def test_main_prints_notes_or_errors(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The exit status and output are what the workflow relies on."""
    monkeypatch.setattr(release, "ROOT", _fixture_repo(tmp_path, "2.0.0"))
    assert release.main(["v2.0.0"]) == 0
    assert capsys.readouterr().out == "### Fixed\n\n- Something.\n"
    assert release.main(["v9.9.9"]) == 1
    assert "::error::" in capsys.readouterr().err
    assert release.main([]) == 2


def test_release_carries_the_file_hacs_installs() -> None:
    """HACS can't install a release that lacks the file named in hacs.json."""
    hacs = json.loads((release.ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["zip_release"] is True
    workflow = (release.ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert f'gh release create "$GITHUB_REF_NAME" "$RUNNER_TEMP/{hacs["filename"]}"' in workflow
