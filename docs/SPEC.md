# HA Wrapped: specification

Status: **draft v0.1** (2026-12-02). Private until the first public release (see [MILESTONES.md](MILESTONES.md), M7).

## 1. What it is

HA Wrapped is a Home Assistant **app** (Supervisor add-on) that turns a home's history into a
year-in-review story: a sequence of full-screen, swipeable cards ("you turned the kitchen lights on
4,812 times", "your busiest day was 14 March", "you're a Night Owl"), in the spirit of the
year-end recaps music and fitness services publish.

It produces two kinds of recap from the same engine:

| Recap | Audience | Built from |
|---|---|---|
| **Home Wrapped** (instance) | Admins (optionally everyone) | Everything the instance recorded: all entities, automations, energy, climate, devices, uptime |
| **My Wrapped** (per user) | Each HA user sees only their own | Actions attributed to that user (`context.user_id`), their `person` entity, their zones, their phone's sensors, their Assist use |

Every number is computed **deterministically** from the data. An LLM is **optional** and only
rewrites and orders facts that the engine already computed (§7).

### Goals

- Use *any and all* available data: long-term statistics, recorder states and events, logbook,
  registries, energy preferences, person and zone data. Degrade gracefully when a source is missing.
- Work on any HA install with default settings (SQLite, 10-day `purge_keep_days`) and get better with
  more history: long-term statistics alone must be enough for a meaningful Home Wrapped.
- Privacy first: nothing leaves the box unless the user turns on an LLM provider, and then only the
  allowlisted fact sheet, which the user can preview.
- Fast enough on large databases (multi-GB, 1,000+ entities): generation runs in the background with
  progress and caches its intermediate results.
- Shareable: each card exports as an image with names redacted by default.

### Non-goals (v1)

- A live dashboard or continuous analytics. It's a periodic recap, not Grafana.
- Writing to Home Assistant config. The app reads only; the single exception is an optional
  "your Wrapped is ready" notification.
- Cloud hosting or cross-home leaderboards.
- Recreating any third-party product's branding, look or copy.

## 2. Users and access

- **Ingress only.** The UI is served through Supervisor ingress (sidebar panel). Supervisor injects
  `X-Remote-User-Id`, `X-Remote-User-Name` and `X-Remote-User-Display-Name`; the app trusts those
  headers only on the ingress interface, never on a published port.
- **Who sees what**
  - Any user: their own My Wrapped.
  - Admins (`is_admin` via `config/auth/list`): Home Wrapped, plus a generation/status page.
  - Option `home_wrapped_visibility: admins | everyone` (default `admins`).
  - Option `admins_can_view_user_wrapped: false` (default). Even admins don't read other people's
    recaps unless this is turned on.
- **User to person mapping.** `person.*` entities carry `user_id`. A user without a person still
  gets a My Wrapped built from attributed actions only. System users (`system_generated`) and
  integration/service users are excluded.
- **Opt-out.** Per-user option list `excluded_users` and an in-app "don't generate mine" toggle stored
  in `/data`.

## 3. Data sources

Every source is a **provider** with a capability probe. The engine asks providers what they can
answer for the chosen period and only schedules insights whose inputs exist.

| # | Source | Access | Gives us | Retention / caveat |
|---|---|---|---|---|
| S1 | Long-term statistics | WS `recorder/statistics_during_period`, `recorder/list_statistic_ids` | Hourly mean/min/max (measurement) and sum/state (total, total_increasing) **forever**. Energy, temperatures, humidity, CO₂, power, water, gas, any `state_class` sensor | Only entities with `state_class`; starts when the entity first had one |
| S2 | Short-term statistics | same WS, `period: 5minute` | 5-min resolution for fine-grained peaks | ~10 days |
| S3 | Recorder states | WS `history/history_during_period`, **or** read-only SQL (§5.2) | Every state change: toggles, open/close counts, on-time, media playing time, person home/away | `purge_keep_days` (default 10). Usually the limiting factor |
| S4 | Recorder events + context | Logbook WS `logbook/get_events`, or SQL on `events` / `states.context_user_id_bin` | Automation and script runs, who caused a change (user attribution), HA start/stop, Assist/intent events | Same purge window. `call_service` recording varies by version; M0 verifies |
| S5 | Registries | WS `config/entity_registry/list`, `device_registry`, `area_registry`, `floor_registry`, `label_registry`, `config_entries` | Names, areas, floors, labels, integrations, **`created_at` / `modified_at`** (devices and entities added this year) | Current state only, no history of deletions |
| S6 | Energy config | WS `energy/get_prefs` | Which statistics are grid import/export, solar, battery, gas, water, individual devices | Only if the Energy dashboard is set up |
| S7 | Auth | WS `config/auth/list` | Users, admin flag, display names | Admin-only call; the app runs with Supervisor's `homeassistant_api` role |
| S8 | Supervisor | Supervisor API | Core/OS version, installed apps, backups list (count, sizes, dates) | Backups only as far back as kept |
| S9 | Repairs and updates | WS `repairs/list_issues`, `update.*` entity history | Updates installed this year (via S3/S1), open repairs | Update history only within purge window unless snapshotted (§5.4) |
| S10 | Mobile app sensors | Entities from `mobile_app` per device, mapped to user via device registry | Steps, battery, activity, connection type (only if recorded) | Per-device opt-in on the phone side |
| S11 | Calendar and to-do | `calendar.get_events`, `todo.get_items` | Events and chores completed (if the user's to-do lists keep completed items) | Provider dependent |
| S12 | **Own snapshots** | `/data/snapshots/*.jsonl` written by the app | Daily roll-ups of S3/S4 so next year's recap isn't limited by the purge window | Only from the day the app was installed (§5.4) |

**Coverage reporting.** For every recap the engine records, per insight, which sources and date range
it actually used. The UI shows a "based on 47 days of detailed history and 3 years of statistics"
footnote, and the status page lists what was unavailable and why.

## 4. Architecture

```
┌────────────────────── HA app container ──────────────────────┐
│                                                               │
│  web (aiohttp)  ── ingress ──►  SPA (story player, status)    │
│      │                                                         │
│  job runner  ──►  providers (WS / SQL / Supervisor / snapshot) │
│      │                 │                                       │
│      │            cache (/data/cache, per source+entity+month) │
│      ▼                                                         │
│  insight engine ──► fact sheet (JSON) ──► ranker ──► story     │
│                                   │                            │
│                                   └─► optional LLM narrator    │
│                                                               │
│  snapshotter (daily roll-up of states/events → /data)         │
└───────────────────────────────────────────────────────────────┘
```

- **Backend:** Python 3.13, aiohttp, one process, asyncio. HA access over the Supervisor WS proxy
  (`ws://supervisor/core/websocket`, `SUPERVISOR_TOKEN`).
- **Frontend:** TypeScript + Lit (matches HA's own stack, themable via HA CSS variables), built with
  Vite into static assets served by the backend. Works inside the companion apps' webview.
- **Share images:** rendered client-side (DOM → canvas → PNG). No headless browser in the image.
- **Storage (`/data`):** `options.json` (Supervisor), `recaps/<period>/<scope>.json` (immutable
  generated recaps), `cache/`, `snapshots/`, `prefs.json` (per-user opt-outs).
- **Arches:** `amd64`, `aarch64`. Base image: HA's official Python base.
- **Min HA version:** decided in M0 (target: current stable minus 6 months).

### 4.1 App config (`config.yaml` options)

```yaml
period_default: year          # year | month | custom
auto_generate: true           # build last year's recap on 1 Dec (preview) and 1 Jan (final)
home_wrapped_visibility: admins
admins_can_view_user_wrapped: false
excluded_users: []
excluded_entities: []         # globs, e.g. "sensor.*_rssi"
excluded_areas: []
data_access: api              # api | api+sql
database_url: ""              # only for api+sql with MariaDB/Postgres; SQLite is found automatically
snapshots: true               # daily roll-ups so next year covers the full year
llm:
  mode: off                   # off | ha_ai_task | ollama | openai_compatible
  ai_task_entity: ""          # e.g. ai_task.openai
  endpoint: ""
  model: ""
  api_key: ""                 # stored by Supervisor, never logged, never in recaps
notify_when_ready: false
notify_targets: []            # notify.* services, per user mapping
```

## 5. Data access strategy

### 5.1 API first

The WS API is the supported, schema-stable path and is the default. Statistics (S1/S2) are always
fetched through the API: one call per statistic id, `period: month` for the overview and `day` or
`hour` only where an insight needs it.

### 5.2 Optional read-only SQL fast path

Counting state changes per entity across a year through `history_during_period` is slow and
memory-heavy on large instances. With `data_access: api+sql` the app reads the recorder DB directly:

- SQLite: `homeassistant_config:ro` map, opened with `?mode=ro&immutable=0`, `PRAGMA query_only`.
  Never holds a write lock; queries run in short time-boxed chunks (per month) so the recorder never
  waits on us.
- MariaDB/Postgres: `database_url` with a read-only user (documented grant).
- **Schema gate:** read `schema_changes` / `recorder_runs` for the schema version. Unknown version:
  fall back to the API and say so on the status page. Supported versions live in one table in code.
- Only aggregate queries (`COUNT`, `GROUP BY metadata_id, date`), never `SELECT *` into memory.

### 5.3 Attribution

My Wrapped depends on knowing who did what:

- `states.context_user_id_bin` / event `context.user_id` → the user who caused a change from the UI,
  the app, or a voice command tied to that user.
- `context.parent_id` chains → changes caused by an automation (credited to the automation, not
  the user).
- No user and no parent → physical/device-originated (wall switch, sensor). Shown in Home Wrapped as
  "the house did it itself".

### 5.4 Snapshots (making next year complete)

With default retention the detailed data covers only ~10 days. The snapshotter runs nightly and
appends one roll-up line per day: per-entity change counts, on-durations for binary-like domains,
per-user attributed action counts, automation run counts, HA starts. These are tiny (KB/day) and let
the next recap cover a full year of detail without raising `purge_keep_days`. First run backfills
whatever the recorder still has.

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
renderer, the ranker and the LLM ever see.

### 6.2 Ranking and story assembly

1. Compute every eligible insight (parallel, cached).
2. Score: rarity (how unusual vs. this home's own baseline), magnitude, change vs. prior period,
   coverage confidence (facts based on 9 days of data score lower than 365-day ones), and diversity
   (penalise a second card from the same category or entity).
3. Fixed story shape: intro → 8 to 14 ranked cards → archetype → summary grid → outro. Some
   cards are "pinned" if available (totals, archetype).
4. Same data in, same story out. Ranking is seeded by period+scope so it's reproducible.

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
| activity | Most-toggled light / switch; door or window opened most; motion events per area | S3/S12 |
| activity | Hours of media played per player; most-used source/app | S3 |
| automation | Automation runs total; top 5 automations; share of changes made by automations vs people vs devices | S4 |
| automation | Most reliable vs most noisy automation (runs per day), scripts run | S4 |
| energy | Grid import, export, solar produced, self-sufficiency %, biggest month | S1+S6 |
| energy | Top consuming device; peak power moment; gas / water totals | S1+S6 |
| comfort | Hottest/coldest indoor day and room; outdoor extremes; humidity range; CO₂ peaks | S1 |
| devices | Devices and integrations added this year; areas created; total entity count change | S5 |
| devices | Batteries replaced (battery % jumps up ≥ 40) | S1/S3 |
| system | Uptime, restarts, Core versions upgraded through, backups taken | S4/S8/S9 |
| presence | Days someone was home; empty-house hours | S3 |
| fun | Robot vacuum area / runs; doorbell rings; coffee machine cycles (by domain/device_class heuristics) | S1/S3 |

**My Wrapped**

| Category | Insight | Source |
|---|---|---|
| activity | Things you switched; your favourite entity; your most-used room | S3/S4 attribution |
| activity | Your first and latest actions of the day (median), busiest weekday | S4 |
| presence | Days home vs away, zones visited, longest trip, time at each zone | S3 `person.*` / `device_tracker` |
| health | Steps / activity totals if the phone reports them | S10 / S1 |
| assist | Voice / Assist commands sent, top intent | S4 |
| chores | To-do items completed, calendar events attended | S11 |
| social | Your share of the household's manual actions (only if more than one user and the user opts in) | S4 |

The catalogue lives in `docs/INSIGHTS.md` once M2 starts; every new insight must declare its sources
and a test fixture.

## 7. Optional LLM narration

- **Off by default.** The deterministic copy is the product; the LLM is a polish layer.
- **Input:** only the ranked fact sheet JSON after redaction. Never raw states, entity IDs,
  attributes, or tokens. Entity names pass through only when `llm_include_names: true`; otherwise
  they become `<light 1>` placeholders and are substituted back after the response.
- **Preview:** the status page shows exactly what will be sent before the first call.
- **Providers**
  1. `ha_ai_task` (preferred): call `ai_task.generate_data` on an AI Task entity the user already
     configured in HA (OpenAI, Anthropic, Google, Ollama...). No extra credentials in the app.
  2. `ollama`: local endpoint.
  3. `openai_compatible`: any OpenAI-style endpoint + key.
- **Tasks the LLM may do:** rewrite each card's headline/subline in a chosen tone (warm / dry /
  playful), write the intro and outro, suggest an order among the top-scored cards.
- **Guardrails:** structured JSON output; every number in the output must match a number in the input
  facts (validator rejects otherwise and falls back to template copy per card); length limits per
  field; the deterministic version is always stored alongside so the user can toggle between them.

## 8. UI

- **Story player:** full-screen vertical cards, tap/swipe to advance, keyboard arrows, pause on hold,
  progress bar. Respects `prefers-reduced-motion` (no auto-advance, no animation).
- **Card visual types:** big number, ranked list (top 5), small chart (monthly bars / heat strip /
  24-hour clock), comparison (this year vs last), map-free zone list, archetype badge, summary grid.
- **Theme:** follows the HA theme (light/dark) via CSS variables; a bolder "story" palette inside cards
  that still meets WCAG AA contrast.
- **Share:** per-card PNG and a summary-grid PNG; names redacted by default ("a light in the
  kitchen"), toggle to show names. Nothing is uploaded anywhere.
- **Status page (admins):** generation progress, coverage per source, skipped insights with reasons,
  regenerate button, LLM preview, data-access diagnostics.
- **Period picker:** year (default), month, custom range. Recaps are cached per period.

## 9. Generation lifecycle

1. Triggered by schedule (`auto_generate`), the status page, or the first open of a missing recap.
2. Job runs in the background; progress streamed to the UI over SSE.
3. Provider probes → insight computation (bounded concurrency, per-month chunks) → ranking →
   optional LLM pass → recap JSON written atomically.
4. Optional notification per user when their recap is ready (tap URL = the ingress panel).
5. A recap is immutable once written; "regenerate" writes a new version and keeps the previous one.

Budget targets (M0 measures, M5 enforces): Home Wrapped for a year on a 1,000-entity / 5 GB DB in
under 10 minutes with `api+sql`, under 30 minutes API-only; app RAM below 300 MB peak; recorder
never blocked more than 1 s by our queries.

## 10. Privacy and security

- Read-only access to HA except the optional notify call.
- Per-user recaps are only readable by their owner (plus admins if explicitly enabled).
- No telemetry. No outbound network except the configured LLM endpoint.
- `api_key` / `database_url` never logged and never written to recaps or exports.
- Excluded entities/areas/users are filtered at the provider layer, before any computation.
- Location: zone names only; never coordinates in facts, cards, exports or LLM input.

## 11. Testing

- **Fixture databases:** generated SQLite recorder DBs (small, medium, "5 GB-shaped" synthetic) built by a
  script from a seed so tests are reproducible; one per supported schema version.
- **Insight unit tests:** each insight against fixtures with expected facts.
- **Golden stories:** snapshot the ranked story for each fixture; diffs reviewed in PRs.
- **LLM validator tests:** canned responses with invented numbers must be rejected.
- **Integration:** run the app against a dev HA container in CI (`hass` dev image) with demo
  integrations, check ingress headers handling and WS calls.
- **Manual:** dogfood on Josh's instance (multi-year statistics, multi-GB DB) before every release.

## 12. Repository layout (planned)

```
ha-wrapped/
├─ ha_wrapped/                # the app (Supervisor add-on folder)
│  ├─ config.yaml  Dockerfile  build.yaml  CHANGELOG.md  DOCS.md  icon.png  logo.png
│  ├─ translations/en.yaml
│  └─ rootfs/…
├─ backend/                   # Python package: providers, insights, ranker, llm, web
├─ frontend/                  # Lit + Vite SPA
├─ tools/fixtures/            # fixture DB generator
├─ docs/  SPEC.md  MILESTONES.md  INSIGHTS.md
├─ repository.yaml            # lets the repo itself be added as an app repository
└─ .github/workflows/         # lint, test, build multi-arch images
```

The repo is its own app repository for now. It is **not** added to `JustBeanie/ha-addons` until
the public release decision (M7).

## 13. Open questions

1. **Naming.** "HA Wrapped" is a working title; "Wrapped" is closely associated with another
   company's campaign. Pick a distinct public name before M7 (candidates: *Home Rewind*,
   *Year at Home*, *Homecap*).
2. **"An app for each user and one for the instance":** this spec reads it as *one* HA app that
   produces both a per-user recap and an instance recap. The alternative is a separate
   companion-app/mobile experience per user; out of scope for v1 unless you want it.
3. **Licence** for the public release (MIT vs Apache-2.0).
4. Should My Wrapped compare users with each other at all ("you made 62% of manual changes")? Default
   in this spec: off, opt-in by every user involved.
5. Minimum HA version and whether to support non-Supervisor installs later (a standalone container
   with a long-lived token would reuse everything except ingress auth).
