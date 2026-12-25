# Home insight catalogue

M2 generates Home Wrapped from long-term statistics and optional in-memory sources. Each fact
contains its source IDs, query period, observed coverage, value and unit. Unavailable insights
appear under `skipped` with a reason; missing data never becomes a fabricated zero or an estimate
of a whole year. The reason is `Missing capabilities: …` when a required source is absent, or the
specific reason an insight reports by raising `Skip(key)` with a key from `SKIP_REASONS` in
`engine/types.py` (for example `import_meters_missing` for `biggest_energy_month` or
`automation_too_few_days` for the automation rankings; `phantom_load` reports
`grid_meter_not_configured`, `grid_meters_multiple`, `grid_floor_hours_missing` or
`grid_floor_zero`, and `weekend_house` reports `weekend_too_few_days`). Any other empty result, or
an unknown key, keeps the generic "Insufficient matching data or coverage for this period."
Personal insights and daily retained evidence are described below.

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `energy_totals` | Differences in HA's normalised cumulative sum, in kWh; grid import/export and solar use configured meter groups. Configured groups are also compared with the same local window one year earlier (see [Year-over-year comparisons](#year-over-year-comparisons)) | S1, S6 when configured | Without Energy preferences, each energy meter gets its own labelled fact; meters are never added together into a guessed household total, and per-meter facts are not compared |
| `self_sufficiency` | `100 × (consumption − grid import) / consumption`, where consumption is import + solar + battery discharge − export − battery charge | S1, S6 | Requires complete configured flows, positive consumption and matching observed windows on every input; reports energy covered without grid imports during this period, without tracing the original source of stored charge |
| `top_consumer` | Highest recorded kWh among configured individual-device meters; includes the top five. A meter measured inside another (Energy dashboard `included_in_stat`, such as a PC behind a UPS) is subtracted from its parent, and a parent with nothing left over is not ranked | S1, S6 | Wh/kWh/MWh are normalised; unconfigured devices are not guessed |
| `temperature_extremes` | Highest maximum and lowest minimum, with sensor names and local dates | S1 | C/F/K converted to °C; unclassified fallback when no eligible placement selections exist; selected placements replace this mixed card |
| `indoor_temperature_extremes` | Highest maximum and lowest minimum among explicitly selected indoor sensors, with current rooms and local dates | S1/S5 | No location inference from entity names; selected sensors require valid temperature statistics and extrema dates; historical moves are unverified |
| `outdoor_temperature_extremes` | Highest maximum and lowest minimum among explicitly selected outdoor sensors | S1/S5 | Same temperature-unit conversion and coverage rules; unknown or excluded sources cannot establish an outdoor reading |
| `hottest_day` | Local calendar day with the highest mean of hourly outdoor means, averaged across the selected outdoor sensors, paired with that day's recorded state changes when activity is available | S1/S5, plus S3/S12 for the change count | Skipped when no outdoor sensor is selected; never uses coordinates or a weather entity. A sensor's day needs at least 18 hourly means, so partial days do not count. The change count is shown only when changes were recorded and activity history spans the whole day. Ties choose the earlier date |
| `humidity_range` | Lowest minimum and highest maximum from humidity statistics | S1 | A percent-valued sensor needs humidity classification |
| `co2_peak` | Highest maximum from CO₂ statistics | S1 | A ppm sensor needs CO₂ classification; no health inference |
| `devices_added` | Retained device entries created in the period | S5 | Ignore placeholder dates in 1970; entity creation churn is not counted; deleted devices may be missing |
| `integrations_added` | Retained config entries created in the period, excluding HA Wrapped, helpers (template, group, min/max and other `helper`-type integrations) and ignored discoveries | S5 | Deleted entries may be missing |
| `batteries_replaced` | Consecutive hourly battery means rising by at least 40 percentage points | S1 | Labelled possible replacements; charging can qualify, and rises across gaps are not counted |
| `backups_taken` | Retained backups dated inside the period | S8 | Inventory only; expired backups and unavailable agents can make it incomplete |

## Coverage and reproducibility

Year boundaries follow the home's time zone. Statistics use half-open windows and an extra
preceding hour for the consumption baseline. A single cumulative reading cannot prove any
consumption. The recorder helper handles meter resets through its normalised `sum` column.
Removed entities remain eligible through their statistic IDs.

Statistics coverage is the number of observed hourly records divided by hours in the requested
period, including gaps. A composite uses the weakest input's coverage; its date bounds enclose
all inputs so disjoint sensor histories never produce an inverted range. Retained inventories
cannot establish historical completeness, so their coverage fraction is `null` with an explicit
inventory limitation; ranking treats this as uncertain evidence.

Energy facts also include measured monthly totals for the M3 bar chart and exact-value table.
The ranker scores magnitude and coverage, penalises repeated categories and subjects, and pins an
available energy total. Statistics weigh in at their measured hourly coverage. Sources that can't
count missing hours weigh between 0.25 and 0.5, by how much of the period their observed window
spans, so a few retained weeks rank below a full year. A valid year-over-year comparison
multiplies the score by 1.25. Ties use a stable hash seeded by period and scope. It selects at most
14 insight cards; fewer available facts produce a shorter story. No facts produces a clear empty
state. The story has an intro, ranked insights, a supported archetype when available, a summary
and an outro. The archetype rules are listed below.

### Year-over-year comparisons

S1 also reduces the sources below over the matching window one year earlier, shifted on the
home's local calendar (29 February maps to 28 February):

| Card | What is compared |
| --- | --- |
| `energy_totals` | Each configured grid import, export and solar group's total |
| `utility_totals` | Each configured gas and water group's total |
| `room_temperature_extremes`, `indoor_temperature_extremes`, `outdoor_temperature_extremes` | The same sensors' high, with their low in `details.comparison_minimum` |
| `hottest_day` | The hottest daily mean across the same outdoor sensors, dated in `details.comparison_date` |
| `my_steps` | The same step counter's total |

Only those sources are read, with the same weekly chunks, per-read execution budget and month
checkpoints as the current period, so the extra recorder work doesn't grow with every statistic
in the home. `temperature_extremes`, the mixed card used when no sensors are placed, isn't
compared: it would need every temperature sensor in the home read twice.

An unfinished period (a December preview, or the current month) is compared only up to its
last complete hour, and the earlier window stops at the same point on the calendar, so both
sides cover the same span. A window ending on 29 February takes the same number of hours a
year earlier. Coverage is judged on these compared windows.

`comparison` holds the prior window's value in the fact's own unit, and
`details.comparison_valid` is `true` only when every source behind the fact has prior-year
statistics and both compared windows reach at least 90% hourly coverage (the same threshold the archetypes use). The fact then also carries `comparison_period` and
`comparison_coverage`. Otherwise `comparison` stays `null`, `comparison_valid` is `false` and
`comparison_reason` says why: no statistics for every source last year, coverage below 90% in
either window, or prior readings that are physically implausible. The card shows that reason.
Missing prior-year sources are also listed under `unavailable` as `S1.prior_year`.
The current-year total is still shown; nothing is estimated or extrapolated. Energy Saver is
awarded only from a valid grid-import comparison of at least 28 days where import per hour is at
least 1% lower.

## Retained recorder detail (M4 foundation)

The Home provider also reduces retained history into these ten insight plugins. They describe
the observed window, including partial years; the integration never multiplies ten days of
history into an annual estimate. My Wrapped and nightly retention roll-ups are described below.

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `total_changes` | Count genuine state transitions with a retained preceding state | S3 | Attribute updates, initial readings, and transitions to/from unknown or unavailable are excluded |
| `busiest_day` | Most changes on an observed local calendar day | S3 | Ties choose the earlier date; missing days are not treated as quiet days |
| `busiest_hour` | Most changes at a local clock hour | S3 | The repeated hour when DST ends is combined |
| `most_toggled` | Top five lights and switches by transition count | S3 | Measures changes, not turn-on service calls |
| `doors_opened` | Top five opening-class binary sensors by transitions to on | S3 | Door/window/opening/garage-door classes only; no motion heuristic |
| `media_played` | The most-played media player's playing intervals, including a retained boundary state. One TV is often several `media_player` entities, so rows are grouped by device (then by area and name, ignoring a trailing number): a device keeps its largest value, never a sum, and is labelled with the device name | S3 | Paused, unknown and unavailable intervals are excluded; known recording-session gaps are excluded |
| `attribution_share` | Automation-attributed changes / all observed changes | S3, S4 | People, devices and unknown ancestry are shown alongside automations; unavailable if all causes are unknown |
| `automation_runs` | Retained `automation_triggered` events, with top five entities | S4 | A trigger does not prove successful completion |
| `script_runs` | Retained `script_started` events, with top five entities | S4 | Does not depend on `call_service` being recorded |
| `core_starts` | Retained `homeassistant_start` events | S4 | Includes cold starts and restarts; does not establish uptime |

## Additional Home catalogue

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `quietest_day` | Fewest changes among observed local days | S3/S12 | Unobserved days are never filled with zero; partial days can qualify |
| `motion_per_area` | Motion-class binary sensor activations grouped by current area | S3/S12 | Overlapping sensors can count the same movement; no unique-visit claim |
| `media_sources` | Playing hours per player and app name, otherwise source, grouped by device like `media_played` | S3/S12 | Only those two attribute scalars are selected; no titles or content IDs; missing labels are omitted; a bounded breakdown that overflows is suppressed |
| `automation_cadence` | Highest recorded automation trigger count on a local day | S4/S12 | Cadence does not prove successful completion or reliability |
| `automation_steadiest` | Automation that triggered on the most days, with its total triggers | S4/S12 | Steady is not reliable: a trigger shows a run, not success. Needs ≥ 7 active days |
| `automation_noisiest` | Highest mean triggers per active day | S4/S12 | Per *active* day, so one burst can't win. Needs ≥ 7 active days |
| `automation_streak` | Each automation's longest run of consecutive local days with at least one trigger, with its start and end dates | S4/S12 | A day without a recorded trigger ends the streak, including a day lost to downtime; ties go to the earlier start. Needs a streak of ≥ 7 days |
| `lights_on_hours` | Recorded `on` hours of `light` entities, summed per current area | S3/S12 | Only verified recording sessions count, so gaps add nothing; two lamps on for an hour count two hours; unassigned and excluded lights are left out; light groups in an area add to their members |
| `biggest_energy_month` | Largest monthly grid-import delta, or separate labelled meters without Energy preferences | S1/S6 | Missing hours are not extrapolated; incomplete configured groups are omitted |
| `peak_power` | Per-meter largest hourly power maximum, normalized to W | S1 | Reports the hour; the exact instant is not retained; separate meters' peaks are never summed |
| `utility_totals` | Configured gas/water meter deltas in a common unit | S1/S6 | Never guesses meter roles from names or combines incompatible units; a missing configured meter suppresses its group |
| `room_temperature_extremes` | Min/max and local dates for each area's configured temperature sensor | S1/S5 | Uses current area configuration; does not infer indoor/outdoor placement |
| `heating_cooling_hours` | Hours `climate` entities reported an `hvac_action` of `heating` or `cooling`, summed across thermostats, with a heating/cooling split | S3/S12 | Only that one attribute scalar is selected. Idle, off, fan, drying and unknown actions, a thermostat switched off and recording gaps are excluded. Run time only: no comfort, energy or cost claim. The history fallback reads no attributes, so the card is unavailable there |
| `areas_created` | Retained area creation dates in the period | S5 | Placeholder dates and excluded areas are omitted; deleted areas may be missing |
| `home_firsts` | Earliest retained creation date in the period of a device, an integration and an area, each with how many of that kind were added | S5 | Uses the same eligible devices, config entries and areas as `devices_added`, `integrations_added` and `areas_created`: placeholder 1970 dates and excluded items are ignored. Skips when none was added; deleted records may be missing |
| `recording_time` | Sum of verified recorder sessions, in hours | S3.sessions/S12 | A lower bound on HA running time, not host uptime; crashed sessions and gaps are omitted |
| `updates_installed` | `update.*` transitions straight from `on` to `off` whose `installed_version` changed, with the top five update entities | S9 via S3 | Skipped updates keep their installed version and never count. Reads only the two `installed_version` values of retained history, so it skips (S9 explains why) when the period is outside the recorder's purge window; not rolled up, and installs recorded through `unavailable` are missed |
| `vacuum_runs` | Transitions from docked/idle/off/standby into cleaning | S3/S12 | Pause/resume is not another start; old saved buckets without the start counter cannot support this card |
| `vacuum_area` | Cumulative cleaned-area meter deltas normalized to m² | S1 | Requires a meter sharing a device with an eligible vacuum; last-clean readings, non-vacuum area meters and blocked vacuum devices are omitted; repeated passes can cover the same floor |
| `doorbell_rings` | State changes of doorbell-class event entities | S3/S12 | Buttons and motion events are excluded; unavailable/unknown and initial states are not rings |
| `coffee_cycles` | Coffee-labelled switches turning on | S3/S12 | Explicitly an estimate of switch activations, not cups brewed |

Home habits (`insights/habits.py`):

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `gatekeeper` | Lock transitions to unlocked/open from locked, locking, unlocking or jammed, and `garage`-class cover transitions to open from closed, closing or opening; the top lock and the top garage door are separate facts, each with a top-five ranking | S3/S12 | Locks and garage doors are never added together; door/window sensors stay on `doors_opened`. A latch step after unlocking is not another unlock. Saved days from before the unlock counter suppress that group rather than undercount it |
| `phantom_load` | Smallest grid-import delta between two adjacent recorded hours of the single configured import meter, shown as average W | S1, S6 | An hour next to a missing hour never yields a delta, so gaps are skipped rather than read as zero. Several import meters (such as tariff meters) are not summed and skip the card, as does a zero floor; solar or battery supply can hide part of the standby draw |
| `door_left_open` | Longest single continuous `on` interval of a door, window, opening or garage-door binary sensor, with its local start date | S3.sessions/S12 | Needs verified recording sessions. An interval ends at a session gap or an unavailable/unknown state and is never extended past them; touching days are joined. Days saved before open intervals were kept are noted under `S12.open_runs` |
| `weekend_house` | Mean changes per fully observed local Saturday/Sunday divided by the weekday mean | S3/S12 | Days without recorded changes and partly observed days are not counted, never treated as zero; each group needs at least 4 observed days |

Known recorder session boundaries also constrain personal presence and phone-activity durations.
A state observed before shutdown cannot establish a duration in the next session. Unsupported
schemas retain the public history fallback with an explicit unverified-session limitation.
Older saved activity keeps its transition counts but cannot supply durations without session
bounds. Older saved personal presence falls back to retained history. Coverage remains unknown
where observation completeness cannot be established.

Household presence is implemented as two further Home plugins:

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `days_someone_home` | Union of local dates with a positive known-home interval for any eligible person | S3.household/S12 | A date counts once across people; partial days qualify; missing observations do not establish absence |
| `all_tracked_away` | Intersection of simultaneous known-away intervals for every current tracked person | S3.household/S12 | Unknown states, missing person history, shutdown gaps and excluded/unmapped people cannot prove all-away; guests and untracked people are not measured |

Household queries run one local day and verified recording session at a time, on the recorder
executor. Window-function reductions return only aggregate seconds and positive home-source
proofs. The bounded roster supports up to 32 eligible `person` entities; larger rosters are
omitted with a source limitation, never silently truncated. Device trackers without a mapped
person do not establish a complete household roster. Unknown recorder schemas omit these
composites rather than estimating simultaneous presence through the history fallback.

The all-away card is the catalogue's presence-based empty-house estimate, labelled as recorded
tracked presence rather than a claim that the building was physically vacant. A currently
excluded or unmapped person suppresses that card. An interval with an unknown/missing member
does not contribute. The fact's coverage remains unknown and its details report the hours for
which every member had a known recorded state.

Saved home-day proofs remain separable by person and ownership. On opt-out, cleanup erases that
person's proofs and invalidates the simultaneous composite, preserving other people's positive
home-day evidence. Generation rechecks current ownership and exclusions; a changed roster cannot
reuse a previous group's all-away total. Saved days and retained raw gaps never overlap. Legacy
or empty saved household evidence and partial-day requests use retained history when available;
a home-timezone mismatch never reinterprets another zone's date buckets.

Live system and registry observations add two further Home plugins:

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `devices_removed` | Eligible device-registry removal events observed while collection was enabled | S13 | Retains minimal source identifiers for later exclusions; current registry inventory cannot reconstruct earlier removals |
| `core_version_changes` | Changes between Core versions observed at startup, including downgrades | S13 | First observation establishes a baseline; intermediate unseen versions and exact installation times are unknown |

The live journal starts in the background after successful frontend setup, so loading it and
scanning the device registry never delays setup, and it follows **Keep nightly rollups**. A
corrupt index or year file pauses collection with an initialization error; the entry still loads.
It uses registry event listeners, with no polling. Disabling collection or unloading removes
listeners; already-started publications finish before entry task cancellation. Facts do not
backfill events or versions into years preceding collection. A write-ahead Core baseline and
stable event identities let failed commits recover their original dates without double counting.

Each year holds at most 2,048 events; each device snapshot holds bounded entity, area, config-entry
and owner references. Names, locations, connection addresses, serial numbers and device attributes
are not retained. Larger or unresolved snapshots are omitted. A bounded pending queue reports
overflow, and a journal-year limit records partial evidence. Coverage remains unknown across
downtime, disabled collection and lost observations. Current exclusions and active-user ownership
apply before facts are computed, including after devices/entities are deleted. Opt-out purges
matching ownership records under the publication lock. Removing the integration deletes the
indexed journal and baseline. Diagnostics and admin status expose health without source identifiers.

Indoor/outdoor placement comes from the integration's optional temperature selectors. The lists
default to empty, and the options flow rejects a sensor selected in both lists while preserving
the submitted choices. Provider-side conflict handling also omits ambiguous sources if options
were edited outside the flow. Current exclusions apply before placement metadata reaches inputs.
An entity's own area overrides its device's area; unassigned sensors remain labelled as such.
Facts identify the high/low rooms and sensors and use home-local dates. Coverage includes the
weakest of all considered sensors, including those that did not win an extreme. Changing a
placement invalidates persisted recap caches, and diagnostics redact selected entity IDs.

The catalogue's "most reliable vs most noisy" pair is defined from what the recorder can show.
Neither traces nor failures are recorded, so no card claims an automation *worked*:
`automation_steadiest` counts days with a trigger, and `automation_noisiest` the mean triggers per
active day. Both ignore automations active on fewer than 7 days. `automation_streak` is the
longest unbroken run of trigger days, which also shows a run, not success.

Queries use the recorder's connection and executor, and issue only SELECT statements. The
integration does not ask for database credentials. SQL aggregation is enabled only for tested
schema 53. Entity batches contain at most 128 IDs, days follow the home's timezone, aggregate
results stream in partitions of 512, and missing ancestors are fetched in batches of 400.
Attribution preloads at most 4,096 contexts per window, subdividing busy windows before querying
their aggregates. More than 4,096 contexts within one second leaves excess ancestry unknown
with an explicit source limitation. A chunk walks at most 16 ancestors. Missing, cyclic,
conflicting or deeper ancestry stays unknown; it is never credited to a user. Automation
contexts take precedence over user contexts, including automations with no parent context.

On an unknown schema, the provider calls HA's history helpers over 30-minute windows and
batches of 32 current entity IDs, plus logbook's event helper when logbook is loaded. Removed
entities may be missing on this fallback. History helpers omit context ancestry, so fallback
state changes remain unattributed; personal action totals cannot be reconstructed from them.
Core starts are unavailable on the logbook fallback. Both paths use half-open boundaries and
avoid duplicate counts at chunk edges. SQL date bounds come from retained state/event rows;
fallback bounds start at the helper's oldest retained state. Coverage fractions remain unknown
because bounds alone cannot prove continuous recording or absence of downtime. The insight's
note states that limitation. Durations integrate known retained states and stop at the
observed boundary; no coordinates, event payloads or state attributes enter the reductions.

Source policies exclude configured actors before publishing reductions and keep personal
actions separate from household durations. Person and mobile-app ownership is resolved from
HA metadata; personal permission checks require current entity IDs. Persistent personal opt-outs,
user/entity/area/glob exclusions, policy-aware cache invalidation and publication checks now apply
across these providers. Opt-outs remove every saved personal period/version, including an
administrator's own recap, and clearing one does not restore deleted copies. Excluded energy
inputs suppress incomplete composite insights. When user exclusions apply, unmapped historical
statistics are omitted except configured household energy meters, and unknown actors are omitted
from counts. Fallback state counts cannot enforce actor exclusions and are therefore unavailable
under that policy. Source availability explains these omissions. Ownership and permission changes
also invalidate cached recaps.

## Daily retained evidence (S12)

Completed local days are reduced at 00:05, with retained-history backfill and catch-up once Home
Assistant has started (not while it is still booting). A daily file stores per-entity actor/cause/hour counts, opening counts, first/latest
action bounds, durations and allowlisted event counts. Owned presence and phone activity retain
only known-duration reductions and boundary metadata needed to join contiguous away observations.
There are no event/task titles, coordinates, raw state rows or context identifiers in these files.

Files are lazy per day and year, with a small date/timezone index. Writes replace the whole day;
the prior day is refreshed for late commits, and older successful days are reused. An indexed
interrupted write remains discoverable for retry and deletion. Recorder work is serialized with
recap generation one day at a time and yields between chunks. Disable/unload removes the timer
and cancels pending work. Turning collection off preserves existing history; integration removal
deletes indexed daily files and their index.

Saved days and contiguous raw gaps are disjoint. Partial-day requests use raw history rather
than a whole-day bucket. Source S12 appears on facts backed by saved reductions. Stored actors
and captured private ownership are checked against current source policies before reduction;
this also protects removed phone entities. Personal opt-out physically purges owned private
records, actor buckets and presence/phone reductions, including uncertain ancestry. Unrelated
device and automation totals remain available.

Daily boundaries follow the home's timezone, including 23/25-hour DST days. Old local-hour
buckets are never reinterpreted after a timezone change. Saved coverage reports observed bounds
with unknown completeness: a file is not proof of continuous recording. Unknown gaps and changed
primary presence sources break away-streak joins. Source outages do not become fabricated zeros.

`tests/test_rollups.py` exercises real recorder purge, persistent reload, startup backfill,
downtime catch-up, idempotence, partial/raw boundaries, current permissions and privacy cleanup.
It also covers shared-work queuing, failed setup, cancellation, failed writes, source changes,
and an opt-out racing a daily publication. The two database tests encode the production daily
buckets on MariaDB and PostgreSQL; numeric aggregates are normalized at the recorder boundary
so MariaDB's decimal opening sums cannot leak into JSON storage or facts.

Implementation commit `b506176` passes all seven jobs in
[CI run 47105564028](https://github.com/JustBeanie/ha-wrapped-integration/actions/runs/47105564028):
153 backend tests on HA 2026.1.3 and 2026.10.4 with 97.83% coverage, two live isolated database
checks, 57 Chromium/WebKit browser cases, strict typing/lint, frontend build/bundle consistency,
Hassfest and HACS validation. The remaining Home catalogue and real-instance logbook/performance
exit checks are separate pending work.

## My Wrapped

The personal engine evaluates 20 plugins over inputs scoped to the authenticated target user:

| Category | Plugins | Evidence and limits |
|---|---|---|
| Activity | `my_actions`, `my_favourite_entity`, `my_room` | Direct user or resolved user-started script changes; automation ancestors remain automation. Room uses current area metadata. |
| Timing | `my_first_action`, `my_last_action`, `my_weekday` | Median first/latest action per observed local day and weekday counts. Numeric minutes remain in the fact; the UI uses HH:MM. |
| Presence | `my_home_time`, `my_away_time`, `my_days_home`, `my_days_away`, `my_zones`, `my_longest_away` | One owned primary person, falling back to an owned mobile tracker. Known state intervals only; a day can include home and away. Unknown gaps break away streaks, and boundary stretches may be partial. Named zones only. |
| Phone | `my_steps`, `my_phone_activity` | Owned cumulative step statistics and allowlisted activity labels. First cumulative reading is a baseline; separate devices are never summed. |
| Chores | `my_calendar`, `my_todos` | Explicit selected readable calendars/lists. Scheduled starts are not attendance. Retained dated completions are not due dates. Counts only, without event/task titles. |
| Habits | `my_weekend`, `my_door_dash`, `my_checklist_champion` | See the table below. |
| Comparison | `my_manual_share` | Off by default. Own and anonymous aggregate counts publish only with all participating actors' consent; missing ancestry or unconsenting actors suppress the comparison. Other identities stay in the temporary reduction, never the final facts. |

| Insight ID | Calculation | Sources | Limits |
| --- | --- | --- | --- |
| `my_weekend` | "Weekend you": share of your attributed changes on local Saturdays and Sundays, with averages per active weekend day and weekday | S3/S4 (the `my_weekday` counts) | No new query. Local dates decide weekends; days without recorded actions are never counted as zero. Skips unless both a weekend day and a weekday have actions |
| `my_door_dash` | Door Dash: observed away→home changes of your own person (or owned tracker), the busiest arrival hour, and the fastest turnaround (shortest home stay between an arrival and the next departure) | S3.presence/S12 | Same intervals and session bounds as `my_home_time`. Unknown states and recording gaps break a stay; stays under a minute are tracker flicker. Older saved days without arrival tracking suppress the card |
| `my_checklist_champion` | Checklist Champion: dated completions across your selected to-do lists and the longest run of consecutive local days with at least one | S11 (the `my_todos` source) | Counts and local dates only, never titles. Currently retained, dated completions only |

S3 presence and S10 activity helpers run in 30-minute windows with attributes disabled. S11
calendar requests use seven-day windows and partition counts by start timestamp, including
local-midnight all-day events. S11 to-do reads the entity's current retained items. Every source
honors exclusions and read permissions before reduction. Persistent source changes increment the
privacy revision, invalidate caches and cancel publication made against stale consent.

`tests/test_personal.py` checks real recorder ownership/ancestry, unknown presence gaps, DST and
quarter-hour timezone buckets, list date boundaries, no-title/no-coordinate outputs, explicit
selection persistence, entity permissions, save failures, consent and production recap reloads.
Assist counts are deliberately unavailable in v1: recorder has no usable events and no supported
per-user pipeline hook was found. The SPEC's conditional live-counter path is therefore omitted.

Archetypes are scored rules over computed facts. Each rule has an evidence threshold, and its
strength is how far the data clears it, log-scaled and capped: 1× the threshold scores 1, 2×
scores 2, and 4× or more scores 3. Without the cap a count grows without bound (191 integrations
once scored 19× and swamped everything). The strongest becomes the personality; up to two more
ride along as `traits` badges. Equal strengths keep the table order, which puts how the home
behaved before how much was added to it.

| Scope | Personality | Evidence |
| --- | --- | --- |
| Home | Tireless Automator | 75% automation share over at least 100 changes, or 1,000 automation runs a day |
| Home | Energy Saver | Grid import per hour fell by at least 1% against a validated matched prior period, with at least 28 days compared, 90% coverage on both sides and 90% of the whole period recorded |
| Home | Couch Command Center | At least 3 media hours a day |
| Home | Spotless Floors | At least one vacuum run a day |
| Home | Data Firehose | At least 100,000 recorded changes a day |
| Home | Gadget Collector | At least 5 devices or 10 integrations added |
| Home | Homebody House | Someone home on at least 90% of at least 14 days |
| Home | Weekend Warrior | `weekend_house` ratio of at least 1.3 |
| Home | Night Shift / Early Riser / Midday Rush | Busiest hour after 22:00, between 05:00 and 09:00, or around lunch |
| Personal | Night Owl / Early Bird | Strict majority of at least 10 actions over 3 days after 22:00, or 05:00 to 09:00 |
| Personal | Climate Controller | Strict majority of those actions on climate entities |
| Personal | Homebody / Explorer | At least 70% home, or at least 50% away, over at least 72 known hours |

Achievements (`engine/achievements.py`) are a separate, deterministic list of milestone badges,
carried as `achievements` on the summary card. There is no scoring: each rule reads the largest
value of one existing fact, with no extra queries, and awards a badge when it reaches the
threshold. Counts over retained history are lower bounds, so partial coverage can hide an
achievement but never invent one. A tiered rule shows only its highest tier. Badges keep table
order, and their copy never contains a device, area or person name.

| Scope | Badge (`id`) | Rule |
| --- | --- | --- |
| Home | 100 Automations (`automations_100`) | `automation_runs` ≥ 100 |
| Home | 1,000 Automations (`automations_1000`) | `automation_runs` ≥ 1,000; replaces the 100 tier |
| Home | 30-Day Streak (`steady_30`) | `automation_streak` ≥ 30: one automation triggered on at least 30 consecutive local days |
| Home | Million Changes (`changes_1m`) | `total_changes` ≥ 1,000,000 |
| Home | Half Self-Sufficient (`self_sufficient_50`) | `self_sufficiency` ≥ 50% with at least 90% hourly coverage |
| Home | 100 Cleans (`vacuum_100`) | `vacuum_runs` ≥ 100 |
| Home | Backed Up (`backups_12`) | `backups_taken` ≥ 12 |
| Personal | 1,000 Actions (`actions_1000`) | `my_actions` ≥ 1,000 |
| Personal | Million Steps (`steps_1m`) | `my_steps` ≥ 1,000,000 on one device; separate devices are never summed |
| Personal | 100 Days Home (`home_100`) | `my_days_home` ≥ 100 |

`tests/test_achievements.py` has a fixture for every badge, at and just under its threshold.

Rates use the fact's own coverage clipped to the period, never the whole year, so a home with
six weeks of history is not judged as if it had a year. Sparse or unknown evidence produces no
archetype.

Story cards may also carry a `fun` line from `engine/fun.py`: a rate, a unit conversion or a
nudge that restates the card's own number ("About 3 a minute, every minute since Oct 20."). A fun
line never contains a device, area or person name, so it is safe on share images with names
hidden, and it says "since <date>" whenever the data starts more than a week into the period.
Home cards with fun lines: automation and script runs, total changes, busiest and quietest day,
busiest hour, media, vacuum runs, CO₂, peak power, devices and integrations added, recording
time, grid import, days someone was home, and temperature and humidity ranges. Personal cards:
your actions, days home and away, longest stretch away, steps, calendar events, weekend share,
Door Dash and Checklist Champion.

Each recap stores the `engine` revision that made it (`const.ENGINE_REVISION`, bumped whenever
cards gain copy or fields). `ha_wrapped/info` reports the current revision, so the frontend can
suggest regenerating a recap made by an older engine.

`tests/test_activity.py` checks numeric timelines through the actual recorder and history and
logbook helpers. `tests/test_recorder_backends.py` runs the production queries on isolated
MariaDB and PostgreSQL databases in CI, verifies the same counts and durations, and asserts
SELECT-only access. These synthetic checks do not replace the real-instance logbook comparison
or the large-instance performance measurements required by M0/M4/M5.

Every completed recap version is saved with Home Assistant `Store` before readiness is published.
Files are separated by config entry and year, loaded on demand, included in normal HA backups,
and removed when the integration entry is deleted. Regeneration keeps older versions.

## Synthetic recorder fixtures

Run these from the repo root in the same Python environment as the test suite:

```sh
python -m tools.fixtures.generate /tmp/wrapped-small.db --size small --seed 42
python -m tools.fixtures.generate /tmp/wrapped-medium.db --size medium --seed 42
python -m tools.fixtures.generate /tmp/wrapped-large.db --size large --seed 42
```

The generator creates real recorder schema-53 SQLite tables, hourly statistics, a baseline row,
and a JSON manifest. It refuses to overwrite an existing file. Small, medium and large profiles
have 12, 100 and 1,000 statistic IDs. The default 365-day large fixture contains about 8.76 million
rows; use `--days` for a smaller sample. Inserts are bounded to 1,000 rows per batch.

Tests read these tables through HA's actual recorder helpers. Golden stories in `tests/golden/`
cover a full-year small fixture and partial medium/large fixtures (14 and 2 days). Independent
assertions check arithmetic, mixed units, missing sources, coverage and privacy. To deliberately
refresh snapshots after reviewing a behavior change:

```sh
UPDATE_GOLDENS=1 python -m pytest tests/test_engine.py -q
```

The fixture generator adapts table metadata to the minimum and newest supported HA harnesses.
The CI matrix must pass before adding a recorder schema version to the supported list.
