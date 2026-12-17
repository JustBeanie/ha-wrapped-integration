"""Keep translations/en.json in step with strings.json."""

import json
from pathlib import Path

COMPONENT = Path(__file__).parent.parent / "custom_components" / "ha_wrapped"
SINGLE_INSTANCE_KEY = "[%key:common::config_flow::abort::single_instance_allowed%]"
SINGLE_INSTANCE_TEXT = "Already configured. Only a single configuration possible."


def test_en_json_matches_strings_json() -> None:
    """Custom integrations load en.json only, so it must be strings.json with keys resolved."""
    strings = (COMPONENT / "strings.json").read_text(encoding="utf-8")
    assert SINGLE_INSTANCE_KEY in strings
    resolved = json.loads(strings.replace(SINGLE_INSTANCE_KEY, SINGLE_INSTANCE_TEXT))
    english = json.loads((COMPONENT / "translations" / "en.json").read_text(encoding="utf-8"))
    assert english == resolved
