# HA Wrapped: milestones

Each milestone has an exit check and a matching [GitHub milestone](https://github.com/JustBeanie/ha-wrapped-integration/milestones) with its issues. The spec is in [SPEC.md](SPEC.md).

**Where it's at (2026-12-22):** 1.3.0 makes the automatic New Year recaps recover on their own and
fixes playback in busy homes. 1.2.0 put HA Wrapped in the HACS default list. M0–M6 are
built; one check stays open on real hardware: the Companion app pass (#20, M3).

**Standing rule from M1 on:** every merge keeps the integration at **Platinum** on Home Assistant's
quality scale ([SPEC §11.1](SPEC.md#111-quality-scale-platinum)). `quality_scale.yaml` has no `todo`
rules, and CI (hassfest, HACS, `mypy --strict`, ruff, coverage ≥ 95 %) is green.

| | Milestone | Ships | Exit check |
|---|---|---|---|
| [M0](https://github.com/JustBeanie/ha-wrapped-integration/milestone/1) | Data spike | Throwaway scripts, findings doc | Every source in SPEC §3 probed on a real instance; numbers and timings recorded |
| [M1](https://github.com/JustBeanie/ha-wrapped-integration/milestone/2) | Integration skeleton | Config flow, WebSocket API with permissions, panel + card shell, Platinum CI | Installs through HACS on a dev HA; the panel greets the signed-in user; all quality rules done or exempt |
| [M2](https://github.com/JustBeanie/ha-wrapped-integration/milestone/3) | Engine + Home Wrapped (statistics) | Providers S1/S5/S6/S7, insight contract, 10 insights, ranker, stored recap | A year recap from long-term statistics alone, reproducible run to run |
| [M3](https://github.com/JustBeanie/ha-wrapped-integration/milestone/4) | Story player | Panel story player, dashboard card, theming, reduced motion | Home Wrapped readable end to end in the panel, the card and the companion app |
| [M4](https://github.com/JustBeanie/ha-wrapped-integration/milestone/5) | Detail data + My Wrapped | Read-only recorder counts, attribution, nightly roll-ups, per-user recaps | Each user sees only their own recap; attribution checked by hand against the logbook |
| [M5](https://github.com/JustBeanie/ha-wrapped-integration/milestone/6) | Scale + polish | Chunking, cancellable jobs, share images, schedule, entities, events, repairs | SPEC §9 budgets met on the 5 GB instance |
| [M6](https://github.com/JustBeanie/ha-wrapped-integration/milestone/7) | AI narration | `ai_task.generate_data` narration, redaction, preview, number validator | Invented-number fixtures rejected; removing the AI Task entity falls back cleanly |
| [M7](https://github.com/JustBeanie/ha-wrapped-integration/milestone/8) | Public release | Docs, brands, HACS release, repo goes public | Release checklist below all ticked |
| [1.1](https://github.com/JustBeanie/ha-wrapped-integration/milestone/9) | Video and media | Story video export, recaps in the Media panel, fixes found on real homes | Video exports with names hidden; the Media panel respects per-user permissions |

## M0: Data spike (decide before building)

- Confirm on Josh's instance and on a fresh default install (SQLite, 10-day retention):
  - which statistic ids exist and how far back;
  - which event types the recorder keeps in the current version (service calls, Assist/intent,
    automation and script runs);
  - `context_user_id` coverage: what share of state changes carries a user;
  - `created_at` on device/entity registry entries for older items (old entries may hold a placeholder);
  - time, memory and recorder-lock impact of counting a year of changes for 1,000 entities through
    history helpers vs an aggregate query on the read-only recorder session, run **inside Core**.
- Choose the minimum HA version (at least the AI Task release) and the supported recorder schema versions.
- Output: `docs/M0-FINDINGS.md` with the numbers, and edits to SPEC §3, §5 and §9 where reality differs.

**Status (2026-12-03):** findings written in [M0-FINDINGS.md](M0-FINDINGS.md) and folded into the
spec; minimum HA is 2026.1. The fresh default install, the logbook comparison and the in-Core
benchmark were added on 2026-12-04 from a throwaway instance (§7, §8). M0 is complete. The
real-instance performance run and the GC pauses it found move to M5's #33.

## M1: Integration skeleton

- `custom_components/ha_wrapped/`: manifest, single-entry config flow, options flow, reconfigure
  step, `runtime_data`, clean unload, translations, icons, diagnostics, `quality_scale.yaml`.
- WebSocket commands (`ha_wrapped/recap/get`, `/generate`, `/status`, `/subscribe`) with server-side
  permission checks on `connection.user`.
- Static path for the JS bundle; sidebar panel via `panel_custom`; card registered with
  `add_extra_js_url`. Both render a placeholder that shows the signed-in user.
- `frontend/` Lit + Vite + TypeScript strict project that builds into the integration folder.
- `hacs.json`; CI: hassfest, HACS validation, ruff, `mypy --strict`, pytest with coverage gate,
  frontend lint/type-check/build, and a check that the committed bundle matches the source.

**Status (2026-12-03):** built. 41 tests at 100 % coverage on HA 2026.1.3 and 2026.10.4, ruff and
`mypy --strict` clean, and checked by hand on a throwaway HA 2026.12.0 (`tools/dev/throwaway-ha.sh`).
Supporting both 2026.1 and 2026.10+ needed one shim: HA 2026.10 replaced voluptuous with probatio
(`_compat.py`). Recaps are empty placeholders kept in memory until M2.

## M2: Engine + Home Wrapped (statistics only)

- Provider interface and capability probe; S1 statistics (on the recorder executor), S5 registries,
  S6 energy, S7 users, S8 system.
- `Insight` contract, `Fact` model, coverage tracking.
- First 10 insights: energy totals, self-sufficiency, top consumer, hottest/coldest day, humidity
  range, CO₂ peak, devices added, integrations added, batteries replaced, backups taken.
- Ranker v1 (magnitude, coverage, diversity) and story assembly; recaps saved to storage.
- Fixture recorder generator (`tools/fixtures/`), golden-story tests.

**Implementation (2026-12-03):** providers, typed facts and coverage, all ten Home insight plugins,
deterministic ranking and versioned per-year storage are implemented. Tests use real recorder
helpers over seeded SQLite fixtures and verify numeric results, sparse data, units, permissions,
reloads and failed writes. The insight calculations and limitations are in [INSIGHTS.md](INSIGHTS.md).
M2 is merged and its reproducible saved-year exit check is verified; the GitHub milestone is
closed. The M3 player and completed M4 slices are also merged. M0's measurements are complete.

## M3: Story player

- Panel: story player, Home/My and period pickers, keyboard/touch, progress bar.
- Card: `custom:ha-wrapped-card` with teaser and inline story modes and a visual editor.
- Card visual types from SPEC §8.3; HA theme variables; reduced-motion mode.
- Status view for admins: coverage per source, skipped insights with reasons, regenerate.
- Check in the iOS/Android companion apps.

**Implementation (2026-12-03):** shared Lit story player, teaser/inline card and visual editor,
year/month/custom periods, all visual renderers, HA theming, reduced motion and admin status are
implemented. Browser tests cover desktop and mobile viewports, chart values, keyboard, swipe,
hold-to-pause, period requests and stale responses. Actual iOS/Android companion checks (#20)
remain open; browser emulation is not that exit check. AI preview remains explicitly off until M6.

## M4: Detail data + My Wrapped

- Aggregate counting on the read-only recorder session with the schema gate, chunked per day/week.
- Attribution (user / automation / device) per SPEC §5.3.
- Nightly roll-ups (§5.4) with backfill and catch-up after downtime.
- Person/zone, mobile-app, Assist, calendar and to-do providers.
- Per-user insights, archetypes, privacy options (`excluded_users`, opt-out, admin visibility).
- Remaining Home insights: activity, automation, presence, media, system.

**In progress (2026-12-03):** the recorder foundation implements SELECT-only schema-53
aggregates, bounded context ancestry and the history/logbook fallback. Ten Home detail insights
use retained counts and durations with explicit coverage limits. Queries are executed against
SQLite, MariaDB 11.4 and PostgreSQL 17 fixtures. Persistent in-panel opt-out, provider exclusions,
privacy-aware cache invalidation and publication checks are implemented. Owned person/mobile-app
sources, selected calendar/to-do inventories, 17 personal insight plugins and evidence-threshold
archetypes are implemented. Calendars count scheduled starts,
not attendance; Assist counts are unavailable because no supported per-user hook was found.
Nightly roll-ups cover completed local days, startup backfill,
downtime catch-up, idempotent daily files, current-policy filtering and opt-out cleanup. Saved
counts and owned presence feed recaps without overlapping raw history. Thirteen additional Home
plugins use daily trigger buckets, media source/app durations, normalized power/volume statistics
and verified recording-session bounds for durations. Household presence adds unique local home
days and simultaneous known-away hours, including per-person saved proofs, current-roster filtering
and opt-out cleanup of the unseparable composite. System observations cover prospective device
removals, observed Core-version transitions and proven cumulative
vacuum-area meters. Initial Core observation is a baseline, not an upgrade; absent registry history
is not reconstructed. Optional native HA selectors support
indoor/outdoor sensors, separate classified extrema with current room names, provider exclusions,
conflict validation and cache invalidation. The "reliable vs noisy" pair became steadiest and
noisiest automation, because success isn't recorded (#28). The real-instance
performance run was #33, closed on 17 December 2026.

## M5: Scale + polish

- Per source/entity/month cache; bounded concurrency; pauses between recorder chunks.
- One cancellable job at a time with progress over WebSocket; immutable, versioned recaps.
- `sensor.ha_wrapped_status`, `button.ha_wrapped_generate`, `event.ha_wrapped_recap`,
  `ha_wrapped.generate` action.
- Repair issues (unsupported schema, AI Task entity removed, roll-ups behind).
- Share PNGs with name redaction; summary grid.
- `auto_generate` schedule (1 Dec preview, 1 Jan final) and optional ready notifications.
- Measure and meet the SPEC §9 budgets on the large instance.

**In progress (2026-12-03):** the cancellation foundation uses attempt IDs, permission-checked
WebSocket stop requests, live executor-work updates and cooperative worker checkpoints. A stopping
job retains its slot until actual work drains. Final publication finishes before unload releases
its lock, and cancellation preserves the previous recap version. Unchanged privacy saves do not
stop running work. [GENERATION.md](GENERATION.md) documents the API and lifecycle guarantees.
S1 now checkpoints completed entity batches per local month, retaining counter/battery boundary
state. Interrupted generations reuse those reductions on the next request, including after
reload; a successful regeneration advances the cache version and reads again. Current source
metadata, database/schema, full privacy snapshot and incoming reductions guard reuse. Live month
spans are reread; names are reprobed. Verified index-first storage is bounded, loads one month at
a time, fails back to recorder, and is erased on opt-out/removal under the publication lock.
Owned presence and phone activity also checkpoint completed entity/month reductions, including
trip boundaries and separate raw-day intervals alongside daily rollups. Reuse verifies recording
windows, incoming state, exact bounds and the current privacy/version namespace. Phone checkpoints
retain only recognized activity labels. Live partial months, corrupt records and changed session
proofs are reread. Household reductions now checkpoint per-member home days and exact-roster
known/away totals, guarded by recording-session proofs and the incoming prefix. Raw gaps beside
saved days receive the same checkpoint session. Household/personal caches honor exact completed
month boundaries and the half-open period's final day. SQL event counts checkpoint monthly
entity/day totals. SQL activity now checkpoints bounded entity batches per month, retaining
attribution, personal action times, durations and bounded media summaries. Current policy,
exact intervals, database/schema and recording-session proofs guard reuse. Names/classes are
reprobed, corrupt batches are reread, and disjoint rollup gaps and manual comparisons use separate
keys. Selected calendars (S11) now checkpoint completed months as two integers per calendar, so
every history-reading source resumes from completed months; registries, users, energy
preferences, backups and to-do lists stay fresh in-memory reads. A 10 ms pause follows every
recorder chunk, and sequential providers in one job are the documented concurrency bound (#29).
Job recovery (#30) is verified across fresh Core processes. A verified single pending request
now survives integration unload and HA stop, then resumes after HA startup using eligible S1
checkpoints. Original caller permissions, target eligibility, current consent, exact period,
recorder source and target version are revalidated. Explicit Stop is acknowledged only after
durable request clearing; already committed versions are not regenerated. Setup retries unreadable
recovery metadata, invalid requests are discarded, and administrator status omits stored identities.
Reload joins in-flight privacy/source/Stop operations before a replacement runtime loads their state.
Recorder reads now use leased, bounded read-only sessions, including native statistics/history and
Logbook helper paths. SQLite VM/busy deadlines and server statement limits preserve stricter
settings and are cleaned up before a connection returns to HA. Read failures stop publication of
partial facts; private parameters are hidden from SQL debug and helper-error logs. Compatibility,
real query interruption and writable connection reuse are tested on SQLite, MariaDB and PostgreSQL.
Share images, the
removed-AI-entity repair and the large-instance performance exit check remain pending.
Seasonal scheduling and optional ready notifications are implemented: 1 December previews and
1 January finals run at 00:10 in the home timezone, with startup/re-enable catch-up and verified
deduplication receipts. The normal single-job lane, permissions, versioning and recovery still
apply. Personal notification choices are self-only, default off and limited to the user's owned
registered Companion app devices. Generic messages open the exact authorized period without an
owner ID or recap facts. Timers, timezone changes, manual/busy work, failed receipts/publication,
opt-out, device ownership changes and draining unload have integration regressions. Browser
coverage includes keyboard saves, rollback/retry, empty/error states, account changes and links.
Diagnostics now summarize cached capability/coverage evidence and job duration without exporting
facts or private source metadata. Enabled daily roll-ups raise a repair after more than seven
completed local days of lag; restoration checks saved day contents and the current timezone.
The unsupported-recorder-schema repair is also implemented, and the removed-AI-entity repair
landed with M6 narration (#45).

Native generation controls (#44) provide a diagnostic enum status sensor with fractional progress
and a restored last-completion timestamp, an authenticated Home Wrapped generate button, and one
`recap_ready` event per durably committed recap. All three have stable IDs, translations/icons and
one service device. Shared state contains operational metadata only: the ready event carries scope
and exact period without owner IDs or story content. Listeners follow entity lifecycle, cancellation
returns to idle, and reload does not replay a completion or restore stale running state. Normal CI
runs lifecycle, permissions, publication/failure and privacy regressions on both supported HA versions.

Shared story, dashboard and administrator Stop controls send the exact attempt and period to the
permission-checked backend. They distinguish saving a stop, draining work and non-cancellable
publication; failed durable stops can be retried after worker completion. Saved recaps remain
visible. Mounting a story hydrates current/resumed work, and stale responses cannot overwrite newer
pushes or another account's state. Browser regressions cover those paths across desktop and phone
viewports. A three-process native Core fixture now checks automatic recovery after restart,
January checkpoint reuse, preserved arithmetic, committed-version deduplication, ready-event
restoration and immutable history on explicit regeneration. Both supported HA versions run that
fixture in CI. The large-instance budgets remain unverified exit work.

Storage fault injection also exposed false success when HA Store logged and suppressed a disk
write failure. All Wrapped stores now verify readback before publishing ready, acknowledging
consent, advancing daily indexes or clearing observation write-ahead state. Failed recap writes
preserve the prior version; failed preference writes preserve the prior revision. Opt-out and
source-selection requests drain their authorized operation before caller cancellation propagates.
Tests inject failures at the low-level HA writer and check recovery and immutable prior data.

Share images (#31) are implemented: a per-card PNG and a summary-grid PNG are drawn on a canvas
in the browser and never uploaded. Names are hidden by default through a backend `share` block on
every insight card (generic headline, numbered nouns for ranked subjects, rooms and places); a
test requires every insight to be classified, and recaps saved earlier fall back to category
titles and numbered rows. Show names, Download PNG and the native share sheet (where files can be
shared) are covered by browser tests on desktop, iPhone and Android viewports.

## M6: AI narration

- Fact-sheet redaction and placeholder substitution; send preview in the status view.
- `ai_task.generate_data` with a `structure` for headlines, sublines, intro, outro and order.
- Number validator, unknown-id filter, per-card fallback, tone option.
- Tests with a fake AI Task entity returning good and bad responses.

**Implemented (2026-12-04):** `narration.py` builds the fact sheet from the name-free share copy
(#31): insight cards only, allowlisted fields, `<Light 1>`/`<Subject>` placeholders unless the
admin opts in to names, never entity IDs. One `ai_task.generate_data` call per recap uses flat
text fields (`c1_headline`, `c1_subline`, …, `intro`, `outro`, `order`) rather than a nested
object, so the structure validates on every supported Core. Accepted copy is stored as each
card's `ai` block next to the plain copy, with a recap-level `narration` record (status, order,
fallback cards). The validator rejects any number not in that card's facts (exact value and its
0/1/2-decimal roundings, plus the period dates and card count), unknown placeholders and over-long
fields, per card. Timeouts, errors and missing entities never fail the recap. The status view's
send preview (`ha_wrapped/narration/preview`) shows the exact instructions for the selected recap;
the story offers an AI/plain toggle. A repair covers a removed AI Task entity (#45).

## M7: Public release checklist

- [x] Name: HA Wrapped (SPEC §13)
- [x] Licence: MIT, `LICENSE` added
- [x] `quality_scale.yaml` all done or exempt, CI green on minimum HA and latest
- [x] Docs pages for every Bronze–Gold docs rule; README screenshots from the maintainer's own home, with consent (2026-12-04), names reviewed; `tests/screenshots.spec.ts` regenerates them from a saved recap
- [x] Privacy review (2026-12-24): share images hide names unless the user shows them, diagnostics redact user and source IDs, and log messages carry only error types
- [x] Public links point at GitHub only; grep for `git.beanie.zip` before publishing
- [x] Brand images in the integration's `brand/` folder. Since HA 2026.3 custom integrations ship their own brand images, so no `home-assistant/brands` PR is needed (its `custom_integrations` folder is legacy)
- [x] Git history checked for anything private (2026-12-24, after the repo went public): every commit was scanned for credentials, private addresses, email addresses, coordinates and personal paths, and every screenshot was looked at. Nothing private found
- [x] Repo made public; Forgejo copy is a pull mirror
- [x] GitHub release 1.0.0 with CHANGELOG; HACS custom repository tested (0.5.0 and 0.6.0 on a real home); HACS default PR opened (#40)
