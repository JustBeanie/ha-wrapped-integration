"""Prepare the monthly maintenance release after `npm update` has changed the lock file.

Run by `.github/workflows/maintenance.yml`: `python -m tools.release.prepare OLD_LOCK`, where
OLD_LOCK is a copy of `frontend/package-lock.json` from before the update. Sets the next version
in every file `tools.release.check` compares, moves the CHANGELOG's Unreleased notes into it and
prints the new version. Anything waiting under Unreleased > Added makes it a minor release.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
import json
from pathlib import Path
import re
import sys

from tools.release import check

REPOSITORY = "https://github.com/JustBeanie/ha-wrapped-integration"
INTRO = "Monthly maintenance: updated dependencies."


def updated_packages(old_lock: str, new_lock: str) -> list[str]:
    """Return `name version` for each direct dependency whose installed version changed."""
    old, new = (json.loads(text)["packages"] for text in (old_lock, new_lock))
    direct = {**new[""].get("dependencies", {}), **new[""].get("devDependencies", {})}
    return [
        f"{name} {new[key]['version']}"
        for name in sorted(direct)
        if (key := f"node_modules/{name}") in new
        and old.get(key, {}).get("version") != new[key]["version"]
    ]


def next_version(current: str, unreleased: str) -> str:
    """Return the next minor version if features are waiting, otherwise the next patch."""
    major, minor, patch = map(int, current.split("."))
    if re.search(r"^### Added$", unreleased, re.MULTILINE):
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def release_notes(unreleased: str, packages: list[str]) -> str:
    """Return the waiting notes with the dependency updates added under Changed."""
    updates = ", ".join(packages) if packages else "indirect build dependencies"
    bullet = f"- Updated {updates}."
    heading = "### Changed\n\n"
    if heading in unreleased:
        return unreleased.replace(heading, f"{heading}{bullet}\n", 1)
    return "\n\n".join(part for part in (unreleased or INTRO, f"{heading}{bullet}") if part)


def update_changelog(changelog: str, current: str, version: str, notes: str, day: date) -> str:
    """Return the CHANGELOG with the new section, an empty Unreleased and updated links."""
    head, rest = changelog.split("## [Unreleased]\n", 1)
    older = rest[rest.index("\n## [") + 1 :]
    link = f"[Unreleased]: {REPOSITORY}/compare/"
    if f"{link}v{current}...HEAD\n" not in older:
        raise ValueError(f"CHANGELOG.md has no Unreleased link from v{current}")
    older = older.replace(
        f"{link}v{current}...HEAD\n",
        f"{link}v{version}...HEAD\n[{version}]: {REPOSITORY}/compare/v{current}...v{version}\n",
    )
    return f"{head}## [Unreleased]\n\n## [{version}] - {day.isoformat()}\n\n{notes}\n\n{older}"


def _replace(path: Path, old: str, new: str, count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise ValueError(f"{path.name} has no {old!r}")
    path.write_text(text.replace(old, new, count), encoding="utf-8", newline="\n")


def prepare(root: Path, old_lock: str, day: date) -> str:
    """Write the next release into the repository and return its version."""
    found = set(check.versions(root).values())
    if len(found) != 1:
        raise ValueError(f"The release files disagree on the version: {sorted(found)}")
    (current,) = found
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    unreleased = check.changelog_section(changelog, "Unreleased") or ""
    version = next_version(current, unreleased)
    new_lock = (root / "frontend/package-lock.json").read_text(encoding="utf-8")
    notes = release_notes(unreleased, updated_packages(old_lock, new_lock))
    updated = update_changelog(changelog, current, version, notes, day)

    quoted = f'"version": "{current}"', f'"version": "{version}"'
    _replace(root / "custom_components/ha_wrapped/manifest.json", *quoted)
    _replace(root / "frontend/package.json", *quoted)
    # The lock file names the project's version twice, before any package.
    _replace(root / "frontend/package-lock.json", *quoted, count=2)
    _replace(root / "pyproject.toml", f'version = "{current}"', f'version = "{version}"')
    _replace(
        root / ".github/ISSUE_TEMPLATE/bug_report.yml",
        f'placeholder: "{current}"',
        f'placeholder: "{version}"',
    )
    (root / "CHANGELOG.md").write_text(updated, encoding="utf-8", newline="\n")
    if problems := check.check(f"v{version}", root)[0]:
        raise ValueError("; ".join(problems))
    return version


def main(argv: list[str]) -> int:
    """Prepare the release and print its version."""
    if len(argv) != 1:
        sys.stderr.write("usage: python -m tools.release.prepare OLD_LOCK\n")
        return 2
    old_lock = Path(argv[0]).read_text(encoding="utf-8")
    sys.stdout.write(prepare(check.ROOT, old_lock, datetime.now(UTC).date()) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
