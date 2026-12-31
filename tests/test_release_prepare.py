"""The monthly maintenance release that `.github/workflows/maintenance.yml` prepares."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import shutil

import pytest

from tools.release import check, prepare

DAY = date(2027, 1, 1)
FILES = (
    "custom_components/ha_wrapped/manifest.json",
    "pyproject.toml",
    "frontend/package.json",
    "frontend/package-lock.json",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    "CHANGELOG.md",
)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a copy of the repository's own release files."""
    for path in FILES:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(check.ROOT / path, target)
    return tmp_path


def _lock(**installed: str) -> str:
    packages: dict[str, object] = {"": {"devDependencies": {"vite": "^8", "eslint": "^10"}}}
    packages |= {f"node_modules/{name}": {"version": v} for name, v in installed.items()}
    return json.dumps({"packages": packages})


def test_only_changed_direct_dependencies_are_named() -> None:
    old = _lock(vite="8.0.0", eslint="10.0.0", nested="1.0.0")
    new = _lock(vite="8.1.0", eslint="10.0.0", nested="1.0.1")
    assert prepare.updated_packages(old, new) == ["vite 8.1.0"]


@pytest.mark.parametrize(
    ("unreleased", "expected"),
    [("", "1.3.3"), ("### Fixed\n\n- A bug.", "1.3.3"), ("### Added\n\n- A card.", "1.4.0")],
)
def test_waiting_features_make_a_minor_release(unreleased: str, expected: str) -> None:
    assert prepare.next_version("1.3.2", unreleased) == expected


def test_notes_keep_what_was_waiting() -> None:
    assert prepare.release_notes("", ["vite 8.1.0"]) == (
        "Monthly maintenance: updated dependencies.\n\n### Changed\n\n- Updated vite 8.1.0."
    )
    assert prepare.release_notes("### Fixed\n\n- A bug.", []) == (
        "### Fixed\n\n- A bug.\n\n### Changed\n\n- Updated indirect build dependencies."
    )
    assert prepare.release_notes("### Changed\n\n- Words.", ["vite 8.1.0"]) == (
        "### Changed\n\n- Updated vite 8.1.0.\n- Words."
    )


def test_the_real_release_files_are_prepared(repo: Path) -> None:
    """Every file moves to the new version, and only those lines of the lock file change."""
    (current,) = set(check.versions(repo).values())
    lock = (repo / "frontend/package-lock.json").read_text(encoding="utf-8")
    before = (repo / "CHANGELOG.md").read_text(encoding="utf-8")

    version = prepare.prepare(repo, lock, DAY)

    assert set(check.versions(repo).values()) == {version}
    assert check.check(f"v{version}", repo)[0] == []
    after = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [Unreleased]\n\n## [{version}] - 2027-01-01\n" in after
    assert f"/compare/v{current}...v{version}\n" in after
    assert check.changelog_section(after, "Unreleased") == ""
    assert check.changelog_section(after, current) == check.changelog_section(before, current)
    new_lock = (repo / "frontend/package-lock.json").read_text(encoding="utf-8")
    changed = [
        pair
        for pair in zip(lock.splitlines(), new_lock.splitlines(), strict=True)
        if len(set(pair)) > 1
    ]
    assert len(changed) == 2


def test_disagreeing_versions_stop_the_release(repo: Path) -> None:
    manifest = repo / "custom_components/ha_wrapped/manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    manifest.write_text(json.dumps(data | {"version": "0.0.1"}), encoding="utf-8")
    with pytest.raises(ValueError, match="disagree"):
        prepare.prepare(repo, "{}", DAY)


def test_main_prints_the_version(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The workflow reads the version from stdout."""
    monkeypatch.setattr(check, "ROOT", repo)
    assert prepare.main([str(repo / "frontend/package-lock.json")]) == 0
    assert capsys.readouterr().out.strip() == check.versions(repo)["pyproject.toml"]
    assert prepare.main([]) == 2
