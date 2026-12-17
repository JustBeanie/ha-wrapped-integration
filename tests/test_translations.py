"""translations/en.json must match strings.json with its references resolved, as HA does."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from awesomeversion import AwesomeVersion
import homeassistant
from homeassistant.const import __version__ as ha_version
import pytest

from custom_components.ha_wrapped.const import DOMAIN

INTEGRATION = Path(__file__).parent.parent / "custom_components" / DOMAIN
CORE_STRINGS = Path(homeassistant.__file__).parent / "strings.json"

# Same pattern as Home Assistant's script/translations/develop.py.
REFERENCE = re.compile(r"\[%key:([a-z0-9_]+(?:::(?:[a-z0-9-_])+)+)%\]")

# Home Assistant sometimes rewords its shared `common::` strings. en.json follows the
# wording of this release or newer; older harnesses still check every key and every
# literal string, but don't hold `common::` text to the newer wording.
COMMON_WORDING_FROM = AwesomeVersion("2026.10.0")


def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _flatten(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Flatten nested strings into `a::b::c` keys, like HA's translation tooling."""
    flat: dict[str, str] = {}
    for key, value in data.items():
        path = f"{prefix}::{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten(value, path))
        else:
            assert isinstance(value, str), f"{path} is not a string: {value!r}"
            flat[path] = value
    return flat


def _resolve(value: str, sources: dict[str, str], seen: tuple[str, ...] = ()) -> str:
    """Replace every `[%key:...%]` reference, recursively, or fail on an unknown key."""
    for key in REFERENCE.findall(value):
        assert key not in seen, f"circular reference: {' -> '.join((*seen, key))}"
        assert key in sources, f"unknown reference [%key:{key}%] in {value!r}"
        value = value.replace(f"[%key:{key}%]", _resolve(sources[key], sources, (*seen, key)))
    return value


def _sources() -> dict[str, str]:
    """Everything a reference can point at: core's `common` and this integration's strings."""
    own = _load(INTEGRATION / "strings.json")
    return _flatten({**_load(CORE_STRINGS), "component": {DOMAIN: own}})


def test_reference_resolution_matches_home_assistant() -> None:
    """References resolve recursively, inside longer text, and unknown keys fail."""
    sources = {"common::a": "A", "common::b": "[%key:common::a%] and B"}
    assert _resolve("x [%key:common::b%] y", sources) == "x A and B y"
    with pytest.raises(AssertionError, match="unknown reference"):
        _resolve("[%key:common::missing%]", sources)
    with pytest.raises(AssertionError, match="circular reference"):
        _resolve("[%key:common::c%]", {"common::c": "[%key:common::c%]"})


def test_en_translation_matches_strings() -> None:
    """translations/en.json has the same keys and text as strings.json after resolution."""
    strings = _flatten(_load(INTEGRATION / "strings.json"))
    english = _flatten(_load(INTEGRATION / "translations" / "en.json"))
    sources = _sources()
    expected = {key: _resolve(value, sources) for key, value in strings.items()}

    missing = sorted(expected.keys() - english.keys())
    extra = sorted(english.keys() - expected.keys())
    loose_common = AwesomeVersion(ha_version) < COMMON_WORDING_FROM
    changed = [
        f"  {key}\n    strings.json: {expected[key]!r}\n    en.json:      {english[key]!r}"
        for key in sorted(expected.keys() & english.keys())
        if expected[key] != english[key] and not (loose_common and "[%key:common::" in strings[key])
    ]

    problems = []
    if missing:
        listed = "\n".join(f"  {k}" for k in missing)
        problems.append(f"Missing from translations/en.json:\n{listed}")
    if extra:
        problems.append("Not in strings.json:\n" + "\n".join(f"  {k}" for k in extra))
    if changed:
        problems.append("Text differs:\n" + "\n".join(changed))
    assert not problems, (
        "translations/en.json has drifted from strings.json. Update en.json to the resolved "
        "strings.json text.\n\n" + "\n\n".join(problems)
    )
