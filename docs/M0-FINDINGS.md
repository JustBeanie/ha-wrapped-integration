# M0 findings: what the data really looks like

Measured on 2026-12-03 on one long-lived instance. Numbers are aggregates only; no names or
entity IDs from the instance are recorded here.

| | |
|---|---|
| Home Assistant | 2026.11.3 |
| Recorder | MariaDB, schema **53**, `purge_keep_days: 45`, `commit_interval: 20` |
| Recorder excludes | `call_service` events and ~40 noisy entities are excluded |
| Size | ~3,300 entities writing state in a day, ~390,000 state rows/day, 5.9 M statistics rows |
| Users | 2 users who show up in contexts, 1 `person` |

Each section below answers one M0 issue. What is **still open** is at the end.

## 1. Long-term statistics (#1)

- **621 statistic IDs:** 146 with a sum (`total` / `total_increasing`), 475 with a mean.
- All 621 come from the recorder itself (`source = recorder`). None are external statistics.
- **The oldest row is from 2021-11-13.** Statistics are never purged, so they reach years back.
- Each ID only starts when its entity first had a `state_class`, so coverage per ID varies a lot:

| | Sum IDs | Mean IDs | All |
|---|---|---|---|
| Total | 146 | 475 | 621 |
| Cover the full last year (first row ≤ 2025-12-01) | 72 | 169 | **241 (39 %)** |
| Cover the last six months | 114 | 296 | 410 (66 %) |
| No rows in the last 2 days (entity gone or renamed) | 4 | 33 | 37 |

- **Units:** the most common are `%` (180 IDs), no unit (118), `°F` (37), `kWh` (35), `W` (32), `V` (26),
  `A` (16) and `µg/m³` (14). The comfort and energy insights have plenty to work with.

**What this means:**

- Coverage has to be reported **per insight, not per recap**. A year recap on this instance is 39 %
  full-year statistics and 61 % partial.
- The coverage footnote (SPEC §3) is essential, and an insight whose ID started mid-year must say so
  ("since March").
- Stale IDs (entity removed or renamed) still hold history. The engine must match on
  `statistic_id`, not on live entities, or it loses that history. Renames split one sensor into two
  IDs; v1 doesn't try to join them.

## 2. Which events the recorder keeps (#2)

These are the event types recorded over the last 10 days, with the ones that matter for Wrapped:

| Event type | Per day | Carries a user? | Use |
|---|---|---|---|
| `automation_triggered` | ~6,000 | never | Automation runs and top automations |
| `script_started` | ~2,500 | 0.5 % | Script runs |
| `homeassistant_start` / `_stop` / `_started` | ~1 | — | Restarts, uptime |
| Mobile app events (`<platform>.zone_entered`, `.became_active`, …) | ~45 | **always** | Per-user presence and app use |
| `timer.*` | ~20 | never | Timers used |
| `call_service` | 0 | — | **Excluded on this instance.** It's recorded by default and is the biggest event type when present |
| Assist / intent / conversation | 0 | — | **Never recorded.** No such event type exists in the recorder |

- `automation_triggered` and `script_started` have a different payload on every row, so there's one
  `event_data` row each. Counting them per automation needs a JSON read of `event_data`, or a join
  on `context_id` to the automation's state row. The cheaper option is the state rows of the
  `automation.*` entity, whose `last_triggered` attribute changes on every run. That still needs
  checking in M2.
- **Assist cannot come from the recorder.** The My Wrapped "assist" insight has no source. It moves
  to the nightly roll-up (counting pipeline runs while the integration is running) or is dropped
  from v1; see the SPEC change below.
- `call_service` can't be relied on. The heavy installs most likely to want Wrapped are exactly the
  ones that exclude it. No insight may depend on it alone.
- Not done yet: comparing with what `logbook/get_events` returns for the same window.

## 3. User attribution (#3)

There were 3.9 M state rows over 10 days. Of those:

| | Rows | Share |
|---|---|---|
| Carry a `context_user_id` | 4,835 | **0.12 %** |
| Carry a `context_parent_id` (caused by an automation or script) | 168,848 | 4.3 % |
| Neither (device, sensor or wall switch) | the rest | 95.6 % |

The same counts for the domains people actually press:

| Domain | Rows | Real state changes | By a user | By an automation |
|---|---|---|---|---|
| light | 32,480 | 3,698 | 85 | 28,138 |
| switch | 35,285 | 4,350 | 76 | 372 |
| cover | 14,790 | 4,935 | 415 | 2,731 |
| climate | 12,579 | 498 | 56 | 437 |
| lock | 202 | 202 | 40 | 86 |
| script | 69,600 | 49,058 | 258 | 46,535 |

**What this means:**

- On a home that is mostly automated or switched by hand, very little carries a user. Here that's
  about **10 attributed actions a day across both users**. "Things you switched" is still a fun card,
  but it can't carry My Wrapped.
- **My Wrapped leans on presence first:** `person`, zones, and mobile-app events, which always carry the
  user. Attributed actions, steps and to-dos come after that.
- "Automations vs people vs devices" (Home Wrapped) works well and is striking: 95.6 % of rows came from devices on their own.
- **No row carries both a user and a parent.** When a user runs a script, the script's own row has
  the user, but every change the script makes has only a `context_parent_id`. To credit those
  changes to the user, the engine must walk the parent chain back to a root context that has a
  user. That's one lookup per distinct parent, so it should be cached per chunk.

## 4. Registry `created_at` (#4)

Entries created before `created_at` existed hold the placeholder **`1970-01-01`**, not a missing value.

| Registry | Entries | `1970-01-01` | Real dates start |
|---|---|---|---|
| Devices | 402 | 91 (23 %) | 2024-08 |
| Entities | 4,657 | 886 (19 %) | 2024-08 |
| Config entries | 296 | 44 (15 %) | 2024-08 |

- **Entities "created" in 2026: 2,910 of 4,657.** That's mostly churn: integrations re-creating
  entities, migrations and renames. **"Entities added this year" is not a usable insight.** Devices
  (184 in 2026) are more honest. Config entries are the best "integrations added" signal.
- **Deletions do have history**, contrary to SPEC S5. The registries keep `deleted_devices` (1,754
  here) and `deleted_entities` (21,801) with `created_at` and `modified_at`. That gives "devices
  removed this year", but bulk clean-ups show up as spikes (1,632 deleted devices stamped in one
  year here), so use it as a count, never a highlight.
- Rule for the engine: ignore `created_at` ≤ 1970-01-02, and say "added since we started counting"
  when the year overlaps the first real date.

## 5. Counting cost inside Core (#5), partly done

What was measured: an aggregate query run by the `sql.query` action. That runs inside Core on an
executor thread, with its own connection to the same MariaDB.

| Query | Rows scanned | Groups out | Time |
|---|---|---|---|
| Real state changes per entity, one day | ~392,000 | 3,316 | **1.04 s** |
| Real state changes per entity per day, 7 days | ~2.7 M | 16,351 | **5.58 s** (0.8 s/day) |

- **Speed is fine.** At this density a full year of per-day chunks would take about 5 minutes,
  well inside the 15-minute budget. Only aggregates come back, so the memory cost is a few thousand
  small tuples per chunk.
- **One day is the natural chunk:** about 1 s each with a pause between them.
- **No instance has a year of states.** Even at 45 days' retention, `states` covers about 12 % of
  a year. "Count a year of changes" is really "count the retention window, then use roll-ups". This
  confirms that §5.4 roll-ups are what make year two complete, and that year one's activity cards
  are partial by nature.
- **Not measured yet**, because these need code running in Core:
  - the history-helper path;
  - event-loop stalls;
  - peak memory;
  - delay to recorder commits.

  On MariaDB (InnoDB) and SQLite in WAL mode a reader does not block the writer, so commit delay
  should be close to zero, but that is reasoned, not measured. These move to a benchmark script run
  on the M1 dev instance.

## 6. Minimum Home Assistant version (#6)

- This instance has been on **recorder schema 53 since 2025-12-17** (HA 2025.12), with no schema change
  through 2026.11.
- **Decision: minimum Home Assistant 2026.1.**
  - Only one recorder schema to support at launch (53). The schema gate treats anything else as
    unknown and falls back to history helpers.
  - AI Task has been in Home Assistant for well over a release cycle by then.
  - The version matrix (SPEC §11) tests 2026.1 and the current beta.
- The supported schema list is a constant in the integration. Adding a version means a test run on
  that version, not just a number bump.

## Still open

| Item | Why | Where it moves |
|---|---|---|
| Fresh default install (SQLite, 10 days, nothing excluded) | No test instance on hand | First thing on the M1 dev instance |
| History helpers vs aggregate; loop stalls; memory; recorder commit delay | Needs code inside Core | Benchmark script on the M1 dev instance; issue #5 stays open |
| `logbook/get_events` comparison | Not run | #2 stays open |
| Counting automation runs per automation cheaply | Two candidate paths | M2 |
