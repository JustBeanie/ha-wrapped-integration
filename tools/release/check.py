"""Check that a release tag matches every version in the repository, and print its notes.

Run by `.github/workflows/release.yml` on `v*` tags: `python -m tools.release.check v1.2.0`.
Exits non-zero, naming each mismatch, if `manifest.json`, `pyproject.toml`,
`frontend/package.json`, `frontend/package-lock.json` or the CHANGELOG disagree with the tag.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[2]
TAG = re.compile(r"v(?P<version>\d+\.\d+\.\d+)")


def versions(root: Path) -> dict[str, str]:
    """Return the version each release file declares, keyed by its path."""
    lock = json.loads((root / "frontend/package-lock.json").read_text(encoding="utf-8"))
    return {
        "custom_components/ha_wrapped/manifest.json": json.loads(
            (root / "custom_components/ha_wrapped/manifest.json").read_text(encoding="utf-8")
        )["version"],
        "pyproject.toml": tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]["version"],
        "frontend/package.json": json.loads(
            (root / "frontend/package.json").read_text(encoding="utf-8")
        )["version"],
        "frontend/package-lock.json": lock["version"],
        "frontend/package-lock.json (root package)": lock["packages"][""]["version"],
    }


def changelog_section(changelog: str, version: str) -> str | None:
    """Return the body of the CHANGELOG section for a version, without its heading."""
    match = re.search(
        rf"^## \[{re.escape(version)}\][^\n]*\n(?P<body>.*?)(?=^## \[|^\[[^\]]+\]: |\Z)",
        changelog,
        re.MULTILINE | re.DOTALL,
    )
    return match["body"].strip() if match else None


def check(tag: str, root: Path | None = None) -> tuple[list[str], str]:
    """Return the problems found for a tag and the release notes."""
    root = root or ROOT
    if (match := TAG.fullmatch(tag)) is None:
        return [f"Tag {tag!r} is not of the form v1.2.3"], ""
    version = match["version"]
    problems = [
        f"{path} says {found}, tag says {version}"
        for path, found in versions(root).items()
        if found != version
    ]
    notes = changelog_section((root / "CHANGELOG.md").read_text(encoding="utf-8"), version)
    if not notes:
        problems.append(f"CHANGELOG.md has no non-empty [{version}] section")
    return problems, notes or ""


def main(argv: list[str]) -> int:
    """Print the release notes, or each problem to stderr, and return the exit status."""
    if len(argv) != 1:
        sys.stderr.write("usage: python -m tools.release.check vX.Y.Z\n")
        return 2
    problems, notes = check(argv[0])
    if problems:
        sys.stderr.write("".join(f"::error::{problem}\n" for problem in problems))
        return 1
    sys.stdout.write(notes + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
