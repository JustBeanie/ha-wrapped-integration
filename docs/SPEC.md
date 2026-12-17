# HA Wrapped: specification

Status: **draft v0.4** (2026-12-03). Private until the first public release (see [MILESTONES.md](MILESTONES.md), M7).

> **v0.4 change:** M0 numbers folded into §3, §5, §6.4, §9 and §13; minimum HA is 2026.1. See
> [M0-FINDINGS.md](M0-FINDINGS.md).
>
> **v0.3 change:** HA Wrapped is now a **custom integration** (installed with HACS) that ships its
> own sidebar panel and a dashboard card. It is no longer a Supervisor app. All AI features go through
> Home Assistant's own **AI Task** (`ai_task.generate_data`). See §13 for the reasoning.

## 1. What it is

HA Wrapped is a Home Assistant **custom integration** that turns a home's history into a
year-in-review story: a sequence of full-screen, swipeable cards ("you turned the kitchen lights on
4,812 times", "your busiest day was 14 March", "you're a Night Owl"), in the spirit of the
year-end recaps music and fitness services publish.

It produces two kinds of recap from the same engine:

| Recap | Audience | Built from |
|---|---|---|
| **Home Wrapped** (instance) | Admins (optionally everyone) | Everything the instance recorded: all entities, automations, energy, climate, devices, uptime |
| **My Wrapped** (per user) | Each HA user sees only their own | Actions attributed to that user (`context.user_id`), their `person` entity, their zones, their phone's sensors, their Assist use |

Every number is computed **deterministically** from the data. AI is **optional** and only
rewrites and orders facts that the engine already computed, through an AI Task entity the user has
already set up in Home Assistant (§7).

### Goals

- Use *any and all* available data: long-term statistics, recorder states and events, logbook,
  registries, energy preferences, person and zone data. Degrade gracefully when a source is missing.
- Work on **every install type** (OS, Supervised, Container, Core), with default settings (SQLite,
  10-day `purge_keep_days`), and get better with more history: long-term statistics alone must be
  enough for a meaningful Home Wrapped.
- **Never hurt Home Assistant.** It runs inside Core, so it must not block the event loop, starve the
  recorder, or spike memory. Heavy work is chunked, throttled and runs off the loop (§9).
- Privacy first: nothing leaves the box unless the user picks an AI Task entity that uses a cloud
  service, and then only the allowlisted fact sheet, which the user can preview.
- Shareable: each card exports as an image with names redacted by default.

### Non-goals (v1)

- A live dashboard or continuous analytics. It's a periodic recap, not Grafana.
- Changing the user's setup. The integration reads; it only writes its own storage, its own few
  entities, and an optional "your Wrapped is ready" notification.
- Its own AI provider settings, API keys or model choices. That is AI Task's job.
- Cloud hosting or cross-home leaderboards.
- Recreating any third-party product's branding, look or copy.

## 2. Users and access

- **Identity comes from Home Assistant.** The panel and card talk to the integration over the
  authenticated WebSocket API, so every request carries `connection.user`. No headers to trust, no
  separate login.
- **Who sees what**
  - Any user: their own My Wrapped.
  - Admins (`user.is_admin`): Home Wrapped, plus the status view.
  - Option `home_wrapped_visibility: admins | everyone` (default `admins`).
  - Option `admins_can_view_user_wrapped: false` (default). Even admins don't read other people's
    recaps unless this is turned on.
  - Every WebSocket command checks permissions on the server. The frontend hiding a button is never
    the protection.
- **User to person mapping.** `person.*` entities carry `user_id`. A user without a person still
  gets a My Wrapped built from attributed actions only. System-generated users are excluded.
- **Opt-out.** Options list `excluded_users`, and an in-panel "don't generate mine" switch stored per
  user.

## 3. Data sources

Every source is a **provider** with a capability probe. The engine asks providers what they can
answer for the chosen period and only schedules insights whose inputs exist. Running inside Core,
providers call Home Assistant's Python APIs directly instead of going over the network.

| # | Source | Access in Core | Gives us | Retention / caveat |
|---|---|---|---|---|
| S1 | Long-term statistics | `recorder.statistics.statistics_during_period`, `list_statistic_ids` on the recorder executor | Hourly mean/min/max (measurement) and sum/state (total, total_increasing) **forever**. Energy, temperatures, humidity, CO₂, power, water, gas, any `state_class` sensor | Only entities with `state_class`; starts when the entity first had one. M0: 39 % of IDs covered a full year, so coverage is per insight. Removed or renamed entities keep their IDs: match on `statistic_id`, not live entities |
| S2 | Short-term statistics | same, `period="5minute"` | 5-min resolution for fine-grained peaks | ~10 days |
| S3 | Recorder states | Read-only recorder session (§5.2), or `recorder.history` helpers | Every state change: toggles, open/close counts, on-time, media playing time, person home/away | `purge_keep_days` (default 10). Usually the limiting factor |
| S4 | Recorder events + context | Read-only recorder session on `events`, `states.context_user_id_bin`, `context_parent_id_bin` | Automation and script runs, who caused a change (user attribution), HA start/stop, Assist/intent events | Same purge window. M0: `call_service` is often excluded by users, so no insight depends on it alone. **Assist/intent is never recorded** (see the assist row in §6.4). Mobile app events always carry the user |
| S5 | Registries | `entity_registry`, `device_registry`, `area_registry`, `floor_registry`, `label_registry`, config entries | Names, areas, floors, labels, integrations, **`created_at` / `modified_at`** (devices and entities added this year) | Pre-2024 entries hold the placeholder `1970-01-01`: ignore it. Entity `created_at` is mostly churn, so count devices and config entries instead. `deleted_devices` / `deleted_entities` keep removals with `modified_at` |
| S6 | Energy config | `energy.data.async_get_manager(hass)` | Which statistics are grid import/export, solar, battery, gas, water, individual devices | Only if the Energy dashboard is set up |
| S7 | Users | `hass.auth.async_get_users()` | Users, admin flag, display names | — |
| S8 | System | `hass.config`, `homeassistant_start` events, `hassio` helpers **only when present** | Core version, restarts, backups (count, sizes, dates) where available | Backup and Supervisor data only on OS/Supervised installs |
| S9 | Repairs and updates | Issue registry, `update.*` entity history | Updates installed this year (via S3/S1), open repairs | Update history only within purge window unless rolled up (§5.4) |
| S10 | Mobile app sensors | Entities from `mobile_app` devices, mapped to users via device registry | Steps, battery, activity, connection type (only if recorded) | Per-device opt-in on the phone side |
| S11 | Calendar and to-do | `calendar.get_events`, `todo.get_items` services | Events and chores completed (if the to-do lists keep completed items) | Provider dependent |
| S12 | **Own roll-ups** | The integration's own storage (§5.4) | Daily S3/S4 activity plus owned presence/phone reductions so next year's recap isn't limited by the purge window | Since installation, plus history still retained when backfilled; gaps remain unknown |
| S13 | Live observations | Device-registry events and observed Core versions at startup, saved in the integration's own yearly journal | Eligible device removals and observed version transitions | Prospective only; first version is a baseline, disabled collection/downtime and unobserved intermediate versions remain unknown; does not replace S9 update-entity history |

**Coverage reporting.** For every recap the engine records, per insight, which sources and date range
it actually used. The panel shows a "based on 47 days of detailed history and 3 years of statistics"
footnote, and the status view lists what was unavailable and why.

## 4. Architecture

```
┌──────────────────────── Home Assistant Core ────────────────────────┐
│                                                                      │
│  custom_components/ha_wrapped                                        │
│   ├─ config flow + options flow                                      │
│   ├─ websocket_api  ◄──── panel (sidebar) and card (dashboards)      │
│   ├─ job runner (one job at a time, cancellable, progress events)    │
│   │     │                                                            │
│   │     ▼                                                            │
│   ├─ providers ──► recorder executor / registries / energy / auth    │
│   │     │                                                            │
│   │     ▼                                                            │
│   ├─ insight engine ──► fact sheet ──► ranker ──► story (JSON)       │
│   │                          └──► ai_task.generate_data (optional)   │
│   ├─ storage (helpers.storage.Store + per-year files)                │
│   ├─ nightly roll-up (async_track_time_change)                       │
│   └─ static files: ha-wrapped.js (panel + card bundle)               │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

- **Integration:** Python, async, `config_flow: true`, single config entry, `iot_class: calculated`.
  Distributed through HACS as an *integration* repository (`hacs.json`, `custom_components/ha_wrapped/`).
- **Frontend:** TypeScript + Lit (Home Assistant's own stack), built with Vite into **one** JS bundle
  that the integration serves from its own folder with `hass.http.async_register_static_paths`.
  - **Panel:** registered with `panel_custom` as a sidebar entry ("Wrapped"), full-screen story
    player plus the status view. This is the main experience.
  - **Card:** `custom:ha-wrapped-card`, loaded with `frontend.add_extra_js_url` so users don't add a
    resource by hand. It shows a "Your 2026 Wrapped is ready" teaser that opens the panel, or plays a
    compact story inline. Has a visual editor.
  - One HACS install gives the integration, the panel and the card. No separate frontend repo.
- **Share images:** rendered in the browser (DOM → canvas → PNG). Nothing is rendered
  server-side. Since 1.1 a person may **Save to Media**: the browser uploads that one file
  (`POST /api/ha_wrapped/media`, authenticated) and a `media_source` platform lists it under its
  recap. Privacy trade-off: rendering on the server would need a second renderer that drifts from
  the canvas one, so the image is saved exactly as its author previewed it (names hidden unless
  they ticked Show names). Reads re-run the recap's `check_view` for the viewer behind the
  WebSocket message or HTTP request (`current_connection`, `current_request`); with no viewer
  (automations) nothing is visible. Files live in `.storage/ha_wrapped/<entry>/media_files`, never
  `www`, capped at 30 per recap, erased on opt-out and on removal.
- **Storage:** `.storage/ha_wrapped` (settings, per-user opt-outs, recap index) via `Store`;
  larger data (recaps, roll-ups, caches) in `.storage/ha_wrapped/` per year so a year is loaded only
  when needed. All of it is included in normal HA backups.
- **Min HA version:** **2026.1** (decided in M0). Recorder schema 53 has been unchanged since 2025.12,
  so there is one schema to support at launch.

### 4.1 Entities

Kept deliberately small:

| Entity | Purpose |
|---|---|
| `sensor.ha_wrapped_status` | `idle` / `generating` / `ready` / `error` |
| `sensor.ha_wrapped_last_generated` | Timestamp of the last successful generation (diagnostic) |
| `sensor.ha_wrapped_progress` | Current generation progress in % (diagnostic, disabled by default) |
| `button.ha_wrapped_generate` | Starts a Home Wrapped generation for the default period (admin) |
| `event.ha_wrapped_recap` | Fires `recap_ready` with period and scope, for user automations ("tell me when it's ready") |

Plus a service `ha_wrapped.generate` (`period`, `scope`, `user_id`) for automations and scripts.

### 4.2 Options (options flow)

Options land with the feature they control. M1 ships the first three (visibility, admins viewing
users, excluded users); they apply immediately without a reload.

| Option | Default | Notes |
|---|---|---|
| `period_default` | `year` | `year`, `month` or `custom` |
| `auto_generate` | on | Preview recap on 1 Dec, final on 1 Jan |
| `auto_generate_monthly` | off | Previous month's Home Wrapped on the 1st of each month |
| `home_wrapped_visibility` | `admins` | `admins` or `everyone` |
| `admins_can_view_user_wrapped` | off | |
| `excluded_users` | none | User picker |
| `excluded_entities` / `excluded_areas` | none | Entity and area selectors, plus glob patterns |
| `rollups` | on | Nightly roll-ups so next year covers the full year (§5.4) |
| `ai_task_entity` | none | AI Task entity selector. Empty = AI off. "Use default" uses the user's preferred AI Task entity |
| `ai_include_names` | off | Send real names instead of placeholders (§7) |
| `ai_tone` | `warm` | `warm`, `dry`, `playful` |
| `notify_when_ready` | off | Per-user notify targets |

## 5. Data access strategy

### 5.1 Use Home Assistant's own helpers first

Statistics always go through the recorder's statistics functions, run on the **recorder's executor**
(`get_instance(hass).async_add_executor_job`), never on the event loop. Registries, energy
preferences and users come straight from their in-memory managers.

### 5.2 Read-only recorder session for counting

Counting a year of state changes per entity through history helpers loads every row into memory.
Instead, providers run **aggregate** SQL (`COUNT`, `GROUP BY metadata_id, day`) through the
recorder's own read-only session (`session_scope(..., read_only=True)`). This works on SQLite,
MariaDB and PostgreSQL with no extra credentials, because the recorder already has the connection.

- **Schema gate:** read the recorder schema version at start-up and check it against a constant list
  of tested versions (at launch: `{53}`). Unknown version → disable the SQL path, fall back to history
  helpers over shorter windows, and say so in the status view.
- Queries run in **per-day chunks** with a pause between them (`CHUNK_PAUSE`, 10 ms), so the
  recorder's own writes never queue behind us. M0: one day of ~390,000 rows / 3,300 entities aggregated in ~1 s on MariaDB.
- Only aggregates come back into Python, never whole rows.
- Recorder internals are not a stable API. CI runs the test suite against the minimum supported HA
  version and the current beta (§11).

### 5.3 Attribution

My Wrapped depends on knowing who did what:

- `context_user_id` → the user who caused a change from the UI, the app, or a voice command tied to
  that user.
- `context_parent_id` chains → changes caused by an automation (credited to the automation, not
  the user). A change made by a script that a **user** started carries only the parent, never the
  user, so the engine walks the chain to its root context (cached per chunk).
- No user and no parent → physical/device-originated (wall switch, sensor). Shown in Home Wrapped as
  "the house did it itself".

**M0 reality check:** only 0.12 % of state rows carried a user (about 10 actions a day across two
users); 95.6 % came from devices on their own. So My Wrapped is built on **presence first**
(`person`, zones, mobile app events, which always carry the user), with attributed actions, steps
and to-dos after that. See `docs/M0-FINDINGS.md`.

### 5.4 Nightly roll-ups (making next year complete)

With default retention the detailed data covers only ~10 days, and even a generous 45 days is
about 12 % of a year (M0). Shortly after midnight the
integration rolls up the previous day: per-entity change counts, on-durations for binary-like
domains, per-user attributed action counts, automation run counts, HA starts. These are tiny
(KB/day) and let the next recap cover a full year without raising `purge_keep_days`. The first run
backfills whatever the recorder still holds. If HA was down at midnight, the next start catches up
on missed days.

## 6. Insight engine

### 6.1 Insight plugins

Each insight is a small module with a fixed contract:

```python
class Insight:
    id: str                    # "most_toggled_light"
    scope: Literal["home", "user", "both"]
    requires: set[Capability]  # e.g. {STATES_COUNTS} or {STATISTICS("energy")}
    category: str              # energy | comfort | activity | automation | devices | presence | system | fun

    async def compute(self, ctx: PeriodContext) -> list[Fact]: ...
    def score(self, fact: Fact, ctx) -> float: ...   # "interestingness", 0..1
    def render(self, fact: Fact) -> CardSpec: ...    # deterministic template copy + visual type
```

A **Fact** is structured and typed: `{insight_id, value, unit, subject (entity/area/user), period,
comparison (prior period / household median), sources[], coverage}`. Facts are the only thing the
renderer, the ranker and the AI ever see.

### 6.2 Ranking and story assembly

1. Compute every eligible insight (cached; bounded by running providers and insights one at a
   time in a single job, see [GENERATION.md](GENERATION.md#recorder-pacing-and-concurrency)).
2. Score: rarity (how unusual vs. this home's own baseline), magnitude, change vs. prior period,
   coverage confidence (facts based on 9 days of data score lower than 365-day ones), and diversity
   (penalise a second card from the same category or entity).
3. Fixed story shape: intro → 8 to 14 ranked cards → archetype → summary grid → outro. Some
   cards are "pinned" if available (totals, archetype). When fewer facts are available, show a
   shorter story; never pad it. No facts produces a clear waiting-for-data state.
4. Same data in, same story out. Ranking is seeded by period and scope so it's reproducible.

### 6.3 Archetypes

Deterministic personality labels from a small rule table over facts, e.g. *Night Owl* (most
attributed actions after 22:00), *Automator* (share of changes caused by automations), *Energy Saver*
(year-over-year consumption down), *Climate Controller*, *Gadget Collector* (devices added),
*Homebody* (time home). Copy is our own.

### 6.4 Initial insight catalogue

**Home Wrapped**

| Category | Insight | Source |
|---|---|---|
| activity | Total state changes; busiest day / hour; quietest day | S3/S12 |
| activity | Most-toggled light / switch; door or window opened most; motion events per area; lights-on hours per room | S3/S12 |
| activity | Hours of media played per player; most-used source/app | S3 |
| automation | Automation runs total; top 5 automations; share of changes made by automations vs people vs devices | S4 |
| automation | Steadiest (most days triggered) vs noisiest (triggers per active day) automation, longest daily trigger streak, scripts run. Never "reliable": success isn't recorded | S4 |
| energy | Grid import, export, solar produced, self-sufficiency %, biggest month | S1+S6 |
| energy | Top consuming device; peak power moment; gas / water totals | S1+S6 |
| comfort | Hottest/coldest indoor day and room; outdoor extremes; humidity range; CO₂ peaks | S1 |
| comfort | Hottest outdoor day (selected outdoor sensors) with that day's changes; heating and cooling hours from thermostat `hvac_action` | S1/S5; S3/S12 |
| devices | Devices and integrations added this year (devices + config entries, never entity `created_at`); devices removed; areas created | S5 |
| devices | The home's firsts: first device, integration and area added this year, with dates | S5 |
| devices | Batteries replaced (battery % jumps up ≥ 40) | S1/S3 |
| system | Uptime, restarts, Core versions upgraded through, backups taken (where available) | S4/S8/S9 |
| system | Updates installed (`update.*` on→off with a changed `installed_version`; skips excluded) | S9 via S3 |
| presence | Days someone was home; empty-house hours | S3 |
| fun | Robot vacuum area / runs; doorbell rings; coffee machine cycles (by domain/device_class heuristics) | S1/S3 |

**My Wrapped**

| Category | Insight | Source |
|---|---|---|
| activity | Things you switched; your favourite entity; your most-used room | S3/S4 attribution |
| activity | Your first and latest actions of the day (median), busiest weekday | S4 |
| presence | Days home vs away, zones visited, longest trip, time at each zone | S3 `person.*` / `device_tracker` |
| health | Steps / activity totals if the phone reports them | S10 / S1 |
| assist | Voice / Assist commands sent, top intent | **No recorder source (M0).** Needs a live counter in the roll-up (S12) if M1 finds a hook; otherwise dropped from v1 |
| chores | Retained dated to-do completions, scheduled calendar event starts (attendance cannot be established) | S11 |
| social | Your share of the household's manual actions (only if every user involved opts in) | S4 |

The implemented catalogue is in [INSIGHTS.md](INSIGHTS.md); every new insight must declare its
sources and a test fixture.

## 7. AI narration with AI Task

- **Off until the user picks an AI Task entity** in the options. The deterministic copy is the
  product; AI is a polish layer.
- **One path only:** the `ai_task.generate_data` action, with `task_name`, `instructions`, the
  chosen `entity_id` (or the user's default AI Task entity), and a `structure` describing the fields
  we want back. Whichever provider the user configured (cloud or local, e.g. Ollama) does the work.
  The integration stores no API keys and has no provider code.
- **Input:** only the ranked fact sheet after redaction, embedded in `instructions`. Never raw states,
  entity IDs, attributes or tokens. Names pass through only with `ai_include_names`; otherwise they
  become `<light 1>` placeholders and are substituted back after the response.
- **Preview:** the status view shows exactly what will be sent before the first call.
- **What the AI may do:** rewrite each card's headline and subline in the chosen tone, write the
  intro and outro, and suggest an order among the top-scored cards.
- **Requested structure:** flat text fields per card ref (`c1_headline`, `c1_subline`, …), plus
  `intro`, `outro` and `order` (card refs separated by commas). Refs map back to card ids on the
  server; flat fields avoid nested-object selectors so the structure validates on every
  supported Core.
- **Guardrails:**
  - Every number in the output must appear in the input facts. Otherwise that card falls back to
    template copy.
  - Unknown refs in `order` are dropped; unknown placeholders and over-long fields (headline 80,
    subline 160, intro/outro 280 characters) send that card back to template copy.
  - A timeout, an error, or a missing AI Task entity never fails the recap; it just stays
    deterministic.
  - Both versions are stored, so the user can switch between "AI" and "plain" in the panel.

## 8. UI

### 8.1 Panel (sidebar)

- **Story player:** full-screen vertical cards, tap/swipe to advance, keyboard arrows, hold to pause,
  progress bar. Respects `prefers-reduced-motion` (no auto-advance, no animation).
- **Picker:** Home Wrapped / My Wrapped, period (year, month, custom). Recaps are cached per period.
- **Status view (admins):** generation progress (live via WebSocket subscription), coverage per
  source, skipped insights with reasons, regenerate button, AI preview, data-access diagnostics.
- Works inside the iOS and Android companion apps.

### 8.2 Card (dashboards)

- `type: custom:ha-wrapped-card` with `scope: home | me`, `period`, `mode: teaser | story`.
- Teaser: the year, the top fact, and an "Open your Wrapped" button to the panel.
- Story: a compact inline player of the same cards.
- Visual card editor; respects the same permissions (a user can't put someone else's recap on a
  dashboard).

### 8.3 Look

- **Card visual types:** big number, ranked list (top 5), small chart (monthly bars / heat strip /
  24-hour clock), comparison (this year vs last), zone list, archetype badge, summary grid.
- **Theme:** the frame follows the HA theme (light/dark) via CSS variables; cards use the brand
  palette in [`brand/BRAND.md`](../brand/BRAND.md) at WCAG AA contrast.
- **Share:** per-card PNG and a summary-grid PNG, drawn on a canvas in the browser in the brand
  palette; names hidden by default, with a Show names toggle. Nothing is uploaded anywhere; the
  native share sheet is offered where the browser can share files. Each insight card carries a
  `share` block (`engine/redact.py`) with a generic headline and one label per ranking row:
  subjects become numbered nouns from the entity domain ("Light 1", "Automation 2"), named
  rooms and zones become "Room 1" and "Place 1", and labels made only of causes, weekdays or
  activity kinds are kept. Area names are not shown either, which is stricter than the original
  "a light in the kitchen" idea. Every insight must be listed as fixed-label or named (a test
  enforces it); an unknown one falls back to its category title. Recaps saved before `share`
  existed fall back the same way, with rows numbered "Item 1".
- **Video:** since 1.1 the whole story (without the summary grid) exports as a 1080 × 1920 clip,
  3 s a card, recorded in real time with `MediaRecorder` from a canvas stream (WebM, or MP4 on
  Safari, ~1.5 Mbit/s so a full story fits the 15 MiB Media cap). Every frame is the share
  renderer's card plus entrance, count-up and bar growth; reduced motion cross-fades. The same
  Show names rule applies, and the clip's text alternative is the drawn strings.

## 9. Generation lifecycle and performance

1. Triggered by the schedule (`auto_generate`), the panel, the button entity, the
   `ha_wrapped.generate` action, or the first open of a missing recap.
2. **One job at a time**, cancellable, with progress pushed to subscribers and mirrored on
   `sensor.ha_wrapped_status` and `sensor.ha_wrapped_progress`.
3. Provider probes → insight computation (bounded concurrency, chunked) → ranking → optional AI pass
   → recap written atomically → `event.ha_wrapped_recap` fires `recap_ready`.
4. Optional per-user notification; the tap URL opens the panel.
5. A recap is immutable once written; "regenerate" writes a new version and keeps the previous one.
6. Jobs survive nothing: if HA restarts mid-job, the job restarts from cached chunks on next start.

**Budgets** (M0 measures, M5 enforces), because this runs inside Core:

| Budget | Target |
|---|---|
| Event-loop blocking | No single call over 50 ms on the loop |
| Recorder impact | Our queries never delay a recorder commit by more than 1 s |
| Memory | Peak increase under 150 MB during generation, back to baseline after |
| Speed | Home Wrapped for a year on a 1,000-entity / 5 GB DB in under 15 minutes |
| Idle cost | Nothing running between the nightly roll-up and generations |

M0 measured the speed side: ~0.8 s per day of aggregated state changes on a 390,000-rows/day
MariaDB instance, so a full year of chunks is about 5 minutes. Inside Core, on a seeded 3.2 GB,
1,080-entity SQLite instance, a year generates in about 35 s, with recorder commits delayed at worst
91 ms and memory up at most 36 MB. No callback of ours runs over 50 ms; the runner yields after every
insight. One or two whole-process garbage collections (~230 ms each) still land during a generation
([M0-FINDINGS §8](M0-FINDINGS.md#8-in-core-benchmark-5-33)).

**Garbage collection is Core's cost, not a budget breach.** Python's generation-2 collection walks
the whole Home Assistant heap. Its pause scales with everything Core and every other integration
keep alive, not with what generation allocates, and the same pause happens whenever any part of
Core allocates enough to trigger one. The event-loop budget applies to code that HA Wrapped runs on
the loop; a collection that generation only happens to trigger does not count against it. Calling
`gc.freeze()`, disabling collection, or tuning thresholds would change process-wide behaviour that
belongs to Core, so the integration does none of these. If a later measurement shows generation
itself keeping large object graphs alive, the fix is fewer long-lived allocations in the insight pass.

## 10. Privacy and security

- Reads Home Assistant data; writes only its own storage, its own entities and optional notifications.
- Per-user recaps are only returned to their owner (plus admins if explicitly enabled), enforced in
  every WebSocket command.
- No telemetry. No network calls of its own. The only data that can leave the house is the redacted
  fact sheet, and only through the AI Task entity the user chose.
- Excluded entities/areas/users are filtered at the provider layer, before any computation.
- Location: zone names only; never coordinates in facts, cards, exports or AI input.

## 11. Code quality and testing

### 11.1 Quality scale: Platinum

HA Wrapped is held to Home Assistant's
[integration quality scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
at **Platinum**, the same bar as the best core integrations, from the first line of code.

- `custom_components/ha_wrapped/quality_scale.yaml` lists **every** Bronze, Silver, Gold and Platinum
  rule as `done` or `exempt` (with a written reason). No rule is ever `todo` on `master`.
- CI fails on any regression: hassfest, HACS validation, `mypy --strict`, ruff with Home Assistant's
  rule set, and **test coverage ≥ 95 %** for the whole integration (100 % for the config and options
  flows).
- Each PR that adds a feature says which rules it touches.

How the rules land for this integration:

| Tier | Rule | Plan |
|---|---|---|
| Bronze | `config-flow`, `config-flow-test-coverage`, `unique-config-entry`, `test-before-configure`, `test-before-setup` | Single-entry UI flow; setup checks the recorder is loaded and the schema is supported, else raises `ConfigEntryNotReady` |
| Bronze | `runtime-data`, `entity-unique-id`, `has-entity-name`, `entity-event-setup`, `action-setup`, `common-modules`, `dependency-transparency` | `entry.runtime_data` holds the engine; actions registered in `async_setup`; no third-party Python dependencies |
| Bronze | `appropriate-polling` | No polling: entities update from job events |
| Bronze | `brands` | Icon and logo from `brand/`; local `brand/` folder in the integration and a `home-assistant/brands` PR at release |
| Bronze | `docs-*` (high-level description, installation, removal, actions) | `docs/` pages, linked from `manifest.json` `documentation` |
| Silver | `config-entry-unloading`, `action-exceptions`, `entity-unavailable`, `log-when-unavailable`, `parallel-updates`, `integration-owner`, `test-coverage` | Clean unload cancels jobs and listeners; actions raise `ServiceValidationError` / `HomeAssistantError`; `PARALLEL_UPDATES = 0` |
| Silver | `docs-configuration-parameters`, `docs-installation-parameters` | Options documented field by field |
| Silver | `reauthentication-flow` | **Exempt:** no credentials |
| Gold | `diagnostics` | Config-entry diagnostics: options, capability probe, coverage, last job timings. Names, user ids and entity ids redacted |
| Gold | `devices`, `entity-category`, `entity-device-class`, `entity-disabled-by-default`, `entity-translations`, `icon-translations`, `exception-translations` | One service device "HA Wrapped"; status sensor is diagnostic; all strings and icons translated |
| Gold | `repair-issues` | Repairs for: unsupported recorder schema, chosen AI Task entity removed, roll-ups behind by more than 7 days |
| Gold | `reconfiguration-flow` | **Exempt:** setup asks for nothing, so there is nothing to reconfigure; every setting is an option (decided in M1) |
| Gold | `discovery`, `discovery-update-info`, `stale-devices`, `dynamic-devices` | **Exempt:** no discoverable or dynamic hardware |
| Gold | `docs-data-update`, `docs-examples`, `docs-known-limitations`, `docs-supported-functions`, `docs-troubleshooting`, `docs-use-cases`, `docs-supported-devices` | `docs/` pages; supported-devices exempt (no devices) |
| Platinum | `strict-typing` | Fully typed, `mypy --strict` clean, `py.typed` |
| Platinum | `async-dependency`, `inject-websession` | **Exempt:** no external library and no HTTP client of our own |

Two honest caveats, written into `quality_scale.yaml` comments:

- Reading the recorder through its read-only session (§5.2) is something core integrations avoid. It
  is kept behind the schema gate, covered by the version matrix, and can be switched off.
- The quality scale is formally awarded only to core integrations. For a custom integration it is a
  self-held standard, so CI is what keeps us honest.

The frontend bundle is held to the same spirit: TypeScript `strict`, ESLint with no warnings, and
component tests for the player and card.

### 11.2 Testing

- **`pytest-homeassistant-custom-component`** for config flow, options, services, WebSocket
  permissions (a non-admin can't fetch Home Wrapped or another user's recap), entities and events.
- **Fixture recorders:** a script builds SQLite recorder databases (small, medium, "5 GB-shaped"
  synthetic) from a seed; one per supported schema version.
- **Insight unit tests:** each insight against fixtures with expected facts.
- **Golden stories:** snapshot the ranked story for each fixture; diffs reviewed in PRs.
- **AI tests:** a fake AI Task entity returns canned responses; invented numbers and unknown card ids
  must be rejected.
- **Version matrix:** CI runs against the minimum supported HA version and the latest release/beta.
- **Frontend:** lint, type-check, and component tests for the player and card; manual check in the
  companion apps.
- **HACS:** `hacs/action` and `hassfest` validation in CI.
- **Dogfood:** run on Josh's instance (multi-year statistics, multi-GB DB) before every release,
  watching the §9 budgets.

## 12. Repository layout (planned)

```
ha-wrapped/
├─ custom_components/ha_wrapped/
│  ├─ manifest.json  __init__.py  config_flow.py  const.py
│  ├─ websocket_api.py  services.yaml  strings.json  translations/en.json
│  ├─ sensor.py  button.py  event.py  diagnostics.py  repairs.py
│  ├─ quality_scale.yaml  icons.json  py.typed
│  ├─ engine/  providers/  insights/  ai.py  storage.py  rollup.py
│  └─ frontend/ha-wrapped.js        # built bundle, committed for HACS
├─ frontend/                        # Lit + Vite source for the panel and card
├─ tests/                           # pytest-homeassistant-custom-component
├─ tools/fixtures/                  # fixture recorder generator
├─ brand/                           # logo, banner, icons
├─ docs/  SPEC.md  MILESTONES.md  INSIGHTS.md
├─ hacs.json
└─ .github/workflows/               # hassfest, HACS validation, tests, frontend build
```

Until the public release, test installs use HACS's *custom repository* option (needs a GitHub token
in HACS for a private repo) or a copy of `custom_components/ha_wrapped` dropped into the config folder.

## 13. Decisions

Decided 2026-12-02:

1. **Name:** keep **HA Wrapped**. "Wrapped" is the common name for year-in-review recaps
   in other projects too; the look and copy stay our own (§1 non-goals).
2. **Licence:** MIT.
3. **Comparing users:** off by default, opt-in by every user involved (§6.4 "social" card).
4. **Custom integration + panel + card, not a Supervisor app** (v0.3):
   - Runs on every install type, not only OS/Supervised.
   - Per-user identity comes free with the WebSocket connection.
   - Direct, credential-free access to the recorder, statistics and registries.
   - One HACS install delivers the integration, panel and card.
   - Trade-off: it runs inside Core, so §9's budgets and the version matrix in §11 are mandatory.
5. **AI only through AI Task** (`ai_task.generate_data`): the user picks the provider in Home
   Assistant; the integration holds no keys and has no provider code.
6. **Code quality: Platinum** on Home Assistant's integration quality scale, enforced in CI from M1
   (§11.1).

Decided 2026-12-03 (M0):

7. **Minimum Home Assistant 2026.1**, recorder schema 53 only at launch (`docs/M0-FINDINGS.md` §6).
