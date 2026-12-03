"""Compatibility with the range of Home Assistant versions we support.

Home Assistant 2026.10 replaced voluptuous with probatio, an API-compatible
fork. Schemas handed to Home Assistant must be built with the library it
uses, so import whichever is installed. Drop this when the minimum version
reaches 2026.10.
"""

from __future__ import annotations

try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef,unused-ignore]

__all__ = ["vol"]
