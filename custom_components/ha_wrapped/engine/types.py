"""Typed contracts shared by providers, insights and the story ranker."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, tzinfo
from enum import StrEnum
from typing import Any, Literal, Protocol

MAX_OPEN_RUNS = 3


class Capability(StrEnum):
    """Inputs an insight may require."""

    STATISTICS = "statistics"
    REGISTRIES = "registries"
    ENERGY = "energy"
    USERS = "users"
    SYSTEM = "system"
    BACKUPS = "backups"
    ACTIVITY = "activity"
    PRESENCE = "presence"
    CALENDAR = "calendar"
    TODO = "todo"
    MANUAL_SHARE = "manual_share"
    PHONE = "phone"
    SYSTEM_HISTORY = "system_history"
    HOUSEHOLD_PRESENCE = "household_presence"
    OBSERVATIONS = "observations"
    UPDATES = "updates"


@dataclass(frozen=True, slots=True)
class Period:
    """A half-open UTC query window, interpreted in the home's time zone."""

    start: datetime
    end: datetime
    zone: tzinfo = UTC

    @property
    def timezone(self) -> str:
        """IANA name of the zone, used in saved data and cache keys."""
        return str(self.zone)

    def as_dict(self) -> dict[str, str]:
        """Return the period used to compute a fact."""
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "timezone": self.timezone,
        }


@dataclass(frozen=True, slots=True)
class Coverage:
    """Observed bounds and confidence; gaps count against confidence."""

    start: datetime | None
    end: datetime | None
    fraction: float | None
    note: str

    def as_dict(self) -> dict[str, Any]:
        """Return JSON-safe coverage."""
        return {
            "start": self.start.isoformat() if self.start else None,
            "end": self.end.isoformat() if self.end else None,
            "fraction": round(self.fraction, 6) if self.fraction is not None else None,
            "note": self.note,
        }


@dataclass(frozen=True, slots=True)
class Fact:
    """One computed claim; rendering never queries the underlying data."""

    insight_id: str
    value: float
    unit: str
    subject: str | None
    label: str
    period: Period
    sources: tuple[str, ...]
    coverage: Coverage
    details: dict[str, Any] = field(default_factory=dict)
    comparison: float | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return an auditable fact for storage and future narration."""
        return {
            "insight_id": self.insight_id,
            "value": round(self.value, 6),
            "unit": self.unit,
            "subject": self.subject,
            "label": self.label,
            "period": self.period.as_dict(),
            "sources": list(self.sources),
            "coverage": self.coverage.as_dict(),
            "comparison": self.comparison,
            "details": self.details,
        }


@dataclass(slots=True)
class Statistic:
    """A bounded reduction of hourly statistics, never raw history."""

    statistic_id: str
    name: str
    unit: str
    kind: str
    first: datetime | None = None
    last: datetime | None = None
    samples: int = 0
    total: float = 0.0
    previous_sum: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    minimum_at: datetime | None = None
    maximum_at: datetime | None = None
    previous_mean: float | None = None
    previous_at: datetime | None = None
    battery_rises: int = 0
    months: dict[str, float] = field(default_factory=dict)
    # Outdoor temperature only: local date -> (sum of hourly means, hours with a mean).
    days: dict[str, tuple[float, int]] = field(default_factory=dict)
    # Smallest delta between two adjacent recorded hours; gaps never yield a delta.
    floor: float | None = None
    floor_at: datetime | None = None
    sum_at: datetime | None = None


@dataclass(slots=True)
class Inputs:
    """Provider outputs for one generation."""

    capabilities: set[Capability] = field(default_factory=set)
    statistics: dict[str, Statistic] = field(default_factory=dict)
    energy: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # Configured grid/solar meters reduced over the same window one year earlier, for the
    # year-over-year comparison on `energy_totals`. Empty when that window has no data.
    prior_period: Period | None = None
    # The part of this window that `prior_period` mirrors: an unfinished period stops at
    # its last complete hour. None means the whole period.
    compared_period: Period | None = None
    prior_statistics: dict[str, Statistic] = field(default_factory=dict)
    incomplete_energy: set[str] = field(default_factory=set)
    # Device meters measured inside another device meter (Energy dashboard
    # `included_in_stat`): child statistic -> parent statistic.
    energy_parents: dict[str, str] = field(default_factory=dict)
    devices: tuple[datetime, ...] = ()
    integrations: tuple[datetime, ...] = ()
    backups: tuple[datetime, ...] = ()
    areas: tuple[datetime, ...] = ()
    area_temperatures: dict[str, str] = field(default_factory=dict)
    temperature_places: dict[str, str] = field(default_factory=dict)
    user_count: int = 0
    core_version: str = ""
    unavailable: dict[str, str] = field(default_factory=dict)
    activity: dict[str, EntityActivity] = field(default_factory=dict)
    activity_coverage: Coverage | None = None
    activity_sources: tuple[str, ...] = ()
    events: dict[str, dict[str, int]] = field(default_factory=dict)
    event_sources: tuple[str, ...] = ()
    event_days: dict[str, dict[str, dict[str, int]]] = field(default_factory=dict)
    action_days: dict[str, tuple[float, float]] = field(default_factory=dict)
    rooms: dict[str, str] = field(default_factory=dict)
    presence: Presence | None = None
    calendars: dict[str, InventoryCount] = field(default_factory=dict)
    todos: dict[str, InventoryCount] = field(default_factory=dict)
    manual_share: tuple[int, int] | None = None
    phone_activity: dict[str, Presence] = field(default_factory=dict)
    user_action_counts: dict[str, int] = field(default_factory=dict)
    source_names: dict[str, str] = field(default_factory=dict)
    # Friendly names for ranked entities, resolved once after collection (rollups keep IDs).
    entity_names: dict[str, str] = field(default_factory=dict)
    # One physical thing is often several entities (a TV via Cast, ADB and its own
    # integration): entity_id -> (group key, device name or None), resolved with the names.
    entity_groups: dict[str, tuple[str, str | None]] = field(default_factory=dict)
    presence_sources: tuple[str, ...] = ()
    phone_sources: tuple[str, ...] = ()
    uptime_seconds: float = 0
    uptime_coverage: Coverage | None = None
    uptime_sources: tuple[str, ...] = ()
    household: HouseholdPresence | None = None
    removed_devices: int = 0
    version_changes: tuple[dict[str, str], ...] = ()
    # Installed updates per `update.*` entity within retained history (S9), and that window.
    updates_installed: dict[str, int] = field(default_factory=dict)
    updates_coverage: Coverage | None = None
    observations_coverage: Coverage | None = None
    rollup_changes: dict[tuple[str, str, str | None], ActorActivity] = field(default_factory=dict)
    rollup_events: dict[tuple[str, str, str | None, str | None, str], int] = field(
        default_factory=dict
    )


@dataclass(slots=True)
class HouseholdPresence:
    """Per-source home-day proofs and a separately guarded simultaneous-away aggregate."""

    members: dict[str, str] = field(default_factory=dict)
    home_days: dict[str, set[str]] = field(default_factory=dict)
    away_seconds: float = 0
    known_seconds: float = 0
    away_eligible: bool = True
    coverage: Coverage | None = None
    sources: tuple[str, ...] = ()


@dataclass(slots=True)
class ActorActivity:
    """Daily per-entity actor aggregates; no raw states or context identifiers."""

    hours: dict[int, int] = field(default_factory=dict)
    opened: int = 0
    first: float | None = None
    last: float | None = None
    cleaning_starts: int = 0
    unlocks: int = 0

    def add(
        self,
        hour: int,
        count: int,
        opened: int,
        first: float,
        last: float,
        *,
        cleaning_starts: int = 0,
        unlocks: int = 0,
    ) -> None:
        """Reduce query chunks before a daily record reaches storage."""
        self.hours[hour] = self.hours.get(hour, 0) + count
        self.opened += opened
        self.first = min(self.first, first) if self.first is not None else first
        self.last = max(self.last, last) if self.last is not None else last
        self.cleaning_starts += cleaning_starts
        self.unlocks += unlocks


@dataclass(slots=True)
class Presence:
    """One proven user's retained presence, reduced without coordinates or raw states."""

    entity_id: str
    seconds: dict[str, float] = field(default_factory=dict)
    home_days: set[str] = field(default_factory=set)
    away_days: set[str] = field(default_factory=set)
    longest_away: float = 0
    away_stretch: float = 0
    coverage: Coverage | None = None
    away_prefix: float = 0
    prefix_open: bool = True
    observed_until: datetime | None = None
    entity_ids: set[str] = field(default_factory=set)
    recording_verified: bool | None = None
    # Door Dash: observed away->home arrivals and the shortest observed home stay between an
    # arrival and the next departure. Carried state joins windows, months and saved days.
    arrivals: int = 0
    arrival_hours: dict[str, int] = field(default_factory=dict)
    fastest_turnaround: float | None = None
    last_known: str | None = None
    arrived_at: datetime | None = None
    first_departure: datetime | None = None
    home_open: bool = True
    arrivals_known: bool = True


@dataclass(frozen=True, slots=True)
class InventoryCount:
    """A selected calendar/list's dated counts, without item titles or event payloads."""

    entity_id: str
    name: str
    count: int
    coverage: Coverage
    # Local completion dates (to-do lists only), for streaks; never titles.
    days: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class PeriodContext:
    """Inputs visible to an insight, scoped before computation."""

    period: Period
    inputs: Inputs
    scope: Literal["home", "user"] = "home"
    user_id: str | None = None

    def name(self, entity_id: str, fallback: str | None = None) -> str:
        """Prefer the resolved friendly name; a provider's own name beats a bare ID."""
        if named := self.inputs.entity_names.get(entity_id):
            return named
        if fallback and fallback != entity_id:
            return fallback
        return readable_id(entity_id)

    def group(self, entity_id: str) -> tuple[str, str | None]:
        """Return the physical thing an entity belongs to, and its device name if known."""
        return self.inputs.entity_groups.get(entity_id, (entity_id, None))


def readable_id(entity_id: str) -> str:
    """Turn a removed entity's ID into words: automation.shelly_sync -> Shelly sync."""
    _, _, object_id = entity_id.partition(".")
    words = object_id.replace("_", " ").strip()
    return words[:1].upper() + words[1:] if words else entity_id


@dataclass(slots=True)
class EntityActivity:
    """Small reductions of genuine changes; never states, coordinates or contexts."""

    entity_id: str
    name: str
    changes: int = 0
    opened: int = 0
    causes: dict[str, int] = field(default_factory=dict)
    hours: dict[int, int] = field(default_factory=dict)
    days: dict[str, int] = field(default_factory=dict)
    seconds: dict[str, float] = field(default_factory=dict)
    device_class: str = ""
    cleaning_starts: int = 0
    media_sources: dict[str, float] = field(default_factory=dict)
    media_incomplete: bool = False
    cleaning_complete: bool = True
    # Lock unlocks and cover openings; saved days from before this counter cannot prove zero.
    unlocks: int = 0
    unlocks_complete: bool = True
    # Opening-class "on" runs as (start, end) timestamps: the first, the longest and the last,
    # enough to join a run across a contiguous day or chunk boundary without keeping history.
    open_runs: list[tuple[float, float]] = field(default_factory=list)

    def add_open_runs(self, runs: Iterable[tuple[float, float]]) -> None:
        """Join touching runs, then keep only the first, the longest and the last."""
        merged: list[list[float]] = []
        for start, end in sorted([*self.open_runs, *runs]):
            if end <= start:
                continue
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        if len(merged) > MAX_OPEN_RUNS:
            longest = max(merged[1:-1], key=lambda run: run[1] - run[0])
            merged = [merged[0], longest, merged[-1]]
        self.open_runs = [(start, end) for start, end in merged]

    def add(self, cause: str, count: int, hour: int, day: str, opened: int = 0) -> None:
        """Accumulate aggregate rows from either source without keeping raw history."""
        self.changes += count
        self.opened += opened
        self.causes[cause] = self.causes.get(cause, 0) + count
        self.hours[hour] = self.hours.get(hour, 0) + count
        self.days[day] = self.days.get(day, 0) + count


SKIP_REASONS: dict[str, str] = {
    "insufficient_data": "Insufficient matching data or coverage for this period.",
    "import_meters_missing": "A configured grid import meter has no energy statistics "
    "for this period.",
    "automation_too_few_days": "No automation triggered on at least 7 observed days.",
    "unlocks_not_counted": "Saved days from before unlocks and openings were counted cannot "
    "rank locks or garage doors.",
    "grid_meter_not_configured": "Energy preferences list no grid import meter.",
    "grid_meters_multiple": "Several grid import meters are configured; their quietest hours "
    "differ, so their floors cannot be added together.",
    "grid_floor_hours_missing": "The grid import meter has no two adjacent recorded hours in "
    "this period.",
    "grid_floor_zero": "The grid import meter recorded an hour with no import, so the standby "
    "draw cannot be seen.",
    "no_open_intervals": "No door or window sensor recorded an open interval in this period.",
    "open_runs_not_recorded": "Saved days from before open intervals were recorded cannot "
    "show how long a door or window stayed open.",
    "weekend_too_few_days": "Weekends and weekdays each need at least 4 fully observed days "
    "with recorded changes.",
    "weekend_one_side_unobserved": "Actions were recorded only on weekends or only on weekdays, "
    "so no share is claimed.",
    "arrivals_not_tracked": "Some saved days predate arrival tracking, so arrivals cannot be "
    "counted.",
    "no_arrivals": "No away-to-home arrival was observed in this period.",
    "no_tasks_completed": "No dated completions on the selected to-do lists in this period.",
}
"""Diagnostic text for each skip reason key; unknown keys fall back to `insufficient_data`."""


class Skip(Exception):  # noqa: N818 -- a result, not an error
    """Raised by an insight to say why it has nothing to show; `reason` is a SKIP_REASONS key."""

    def __init__(self, reason: str) -> None:
        """Store the reason key."""
        super().__init__(reason)
        self.reason = reason

    @property
    def message(self) -> str:
        """Return the diagnostic text, or the generic reason for an unknown key."""
        return SKIP_REASONS.get(self.reason, SKIP_REASONS["insufficient_data"])


class Provider(Protocol):
    """A source probes capabilities and collects only available inputs."""

    id: str

    async def collect(self, ctx: PeriodContext) -> None:
        """Populate the context and declare capabilities actually available."""
        ...


class Insight(Protocol):
    """A small, independently testable deterministic insight plugin."""

    @property
    def id(self) -> str:
        """Return the stable plugin identifier."""
        ...

    @property
    def scope(self) -> str:
        """Return the eligible scope."""
        ...

    @property
    def requires(self) -> frozenset[Capability]:
        """Return required capabilities."""
        ...

    @property
    def category(self) -> str:
        """Return the diversity category."""
        ...

    @property
    def pinned(self) -> bool:
        """Return whether this insight is a story anchor."""
        ...

    async def compute(self, ctx: PeriodContext) -> list[Fact]:
        """Return facts whose sources exist for this period, or raise Skip with a reason."""
        ...

    def score(self, fact: Fact, ctx: PeriodContext) -> float:
        """Return interestingness from zero to one."""
        ...

    def render(self, fact: Fact) -> dict[str, Any]:
        """Render template copy and a visual specification from a fact."""
        ...
