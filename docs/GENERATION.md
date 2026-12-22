# Generation jobs

HA Wrapped runs one recap job at a time. A job keeps its slot while stopping so that a
replacement cannot overlap its recorder work. Completed recaps remain available during
regeneration; cancellation leaves the previous version unchanged.

## Cancellation over WebSocket

`ha_wrapped/generate`, `ha_wrapped/status` and `ha_wrapped/subscribe` return the same job
representation. In addition to the scope, period, state and progress, it contains:

| Field | Meaning |
| --- | --- |
| `job_id` | Unique generation attempt; a retry for the same period has a different ID |
| `can_cancel` | Whether this attempt can currently accept a stop request |
| `cancel_requested` | A stop was accepted; the active worker may still be finishing |
| `work_units` | Completed executor operations, including recorder queries and reductions; not a row count or percentage |
| `resumed` | This attempt was automatically recovered from a saved interrupted request |

Send the exact period key and attempt ID from the job response:

```json
{
  "id": 42,
  "type": "ha_wrapped/cancel",
  "scope": "home",
  "year": 2025,
  "job_id": "the-job-id-returned-by-generate"
}
```

Include the job's `month`, or `start` and `end`, for those periods. For a personal recap use
`scope: "user"`; `user_id` defaults to the authenticated caller. A caller must have permission
to both generate and view the target recap. Home cancellation requires an administrator;
stopping another user's personal job also requires the explicit cross-user viewing grant.
Opted-out or excluded targets remain unavailable.

The result is `{"cancel_requested": true}` only after the matching recovery request has been
durably cleared, including a repeated
request for an already-stopping attempt. It is `false` for a stale ID, a different period,
no current job, or a job already publishing its result. Invalid and unauthorized requests use
the normal WebSocket error responses. After acceptance, follow the subscription until the
job reaches `cancelled`; the acceptance response alone does not mean its worker has stopped.
If clearing the recovery record fails, the command returns `storage_error`; retry the same
attempt ID when storage is available. A failed Stop is not acknowledged as durable cancellation.

Executor completions push live updates at most four times per second. Provider milestones,
stop requests and terminal states also notify immediately. Source exceptions and subscriber
failures are logged by exception class without raw source payloads.

## Worker and publication boundaries

The panel, dashboard tile and administrator status view share an attempt-specific Stop control.
The client sends the job's exact year/month/custom period and owner key, never the currently
selected period from another view. It distinguishes saving the stop request, draining workers,
final publication and terminal cancellation. A failed durable Stop remains retryable after the
worker has already reached `cancelled`. Existing saved stories remain visible throughout.

The tile reads current visible jobs when mounted or its scope/period changes, then follows push
updates. A status-read failure has its own retry and does not hide the recap. Delayed status or
generation responses cannot regress newer pushes. Stop receipts and errors are scoped to the
attempt, authenticated account, connection and component lifetime; an older response cannot
disable a replacement's controls or appear after an account switch.

Cancellation uses a per-job signal copied into executor workers. Query/reduction checkpoints
stop further work between bounded queries or row batches. Recorder reads also have the execution
limits described below. The owning task joins started operations
even if another lifecycle cancellation arrives while waiting. No replacement job starts while
the old worker can still touch recorder state or its generation inputs.

Final publication is a short non-cancellable phase: `can_cancel` becomes false before the
privacy checks and versioned save. Entry unload waits for that phase. A successful commit
reports `ready`; cancellation does not report a successfully committed version as cancelled.
Current privacy and ownership are checked before and after saving. A concurrent privacy
change revokes reads first, and opt-out deletion waits for the publication lock so an older
writer cannot recreate deleted personal data after cleanup completes.

Unload rejects new requests, stops nightly collection/listeners, joins recap and rollup
workers, and drains pending observation writes before removing the frontend. Saved rollup
and observation publications also retain their publication lock until their write finishes.

## Recorder read execution limits

Wrapped-issued recorder reads use a five-second read-session budget. This includes metadata,
statistics, recording-session bounds, context ancestry, aggregate counts and durations, presence
history and the Logbook fallback. Statistics, history and Logbook retain Core's query builders,
unit conversion, filters and reductions through their session-taking helpers. These adapters use
some recorder internals and are checked against both supported HA releases; they are not a claim
that those internal APIs are stable.

- SQLite uses its VM progress callback and a bounded busy timeout. Cancellation can stop a running
  query at a progress callback. Nested reads retain the outer deadline and restore its handler.
- PostgreSQL uses a transaction-local statement timeout. MariaDB wraps each data SELECT in
  `SET STATEMENT max_statement_time=… FOR …`. Existing stricter server limits are preserved,
  including MariaDB limits below one millisecond. MySQL's session timeout is restored explicitly.
- Data statements are SELECT-only. SQLite's `query_only` flag and server read-only transactions
  provide an additional guard. Connection-local control statements configure execution limits;
  they do not change HA rows or persistent database settings.

The connection stays leased until result consumption finishes. Timeout settings, SQLite flags
and callbacks are reset before check-in; a failed reset invalidates that connection. A nested
scoped session does not close its caller's transaction, and the session's original bind is restored
after each lease. Engine views inherit HA's pool and configuration without changing the recorder's
engine, dialect event dispatch or session factory. Their parameters are hidden even in SQL debug
logs. Driver failures are translated at that connection boundary before Core's helper retry/logging
path can expose SQL parameters.

A timed-out or failed read aborts generation and preserves the previous saved version. The engine
does not turn a partly reduced source into a new recap. Server-side cancellation waits for the
bounded statement to stop before releasing the job slot; no unrelated recorder query is cancelled.
The limits cover SQL execution, not a promise to preempt connection acquisition, network stalls or
arbitrary Python/database extension callbacks. They also do not prove the separate commit-delay,
memory, loop-blocking and total-generation budgets in #33.

The database mechanisms are documented by [Python's SQLite interface](https://docs.python.org/3.14/library/sqlite3.html),
[PostgreSQL SET LOCAL](https://www.postgresql.org/docs/current/sql-set.html) and
[MariaDB SET STATEMENT](https://mariadb.com/docs/server/reference/sql-statements/administrative-sql-statements/set-commands/set-statement).

## Restart recovery

Before source computation begins, Wrapped saves one verified request record containing the
exact scope/period, original caller, privacy/ownership/timezone snapshot, recorder database/schema
fingerprint and next recap version. It stores no names, source contents, attributes or credentials.
Calls from automations keep their existing system authorization; user calls retain the caller's
identity so later permission changes can be checked.

Config-entry unload and the actual HA stop event reject new work, drain workers and preserve an
interrupted request. After setup, recovery waits for `homeassistant_started` so source ownership
and registries are initialized. It rechecks the original caller's active account and generation
permission, the target user's eligibility, current consent/exclusions, source fingerprint and
target version. Changed or invalid requests are discarded, with a generic administrator status
message. It schedules one attempt; there is no polling or automatic failure-retry loop.

The automatic schedule is separate. Every night at 00:10 it compares the due recaps with what can
still be read, and makes only those that are missing: a run that failed, or a recap hidden by a
later ownership, exclusion or consent change. The same check runs one minute after the last privacy
or source change. That is at most one attempt per recap and check. A run someone stopped is not
started again until Home Assistant restarts.

### What makes a saved recap unreadable

Each recap stores a hash of the consent it was made with. A change to exclusions, opt-outs, shared
manual actions, temperature placement, time zone, or the owner of a person or phone hides every
recap it affects. A user's calendar and to-do choices hide only their own. Phones adding or
dropping sensors change nothing. Recaps saved by 1.2.0 or earlier are checked against the older
hash, which also covers every phone sensor, until they are made again.

The new attempt has a fresh `job_id` and `resumed: true`. It keeps the exact year, month or custom
dates and reuses eligible completed statistics, presence, phone-activity and household checkpoints.
Other providers read their saved daily reductions or available current/retained sources again.
A version already saved before
shutdown is recognized as complete, so recovery does not generate an extra version even if
clearing the old request was interrupted.

Explicit Stop clears the matching request before success is acknowledged. Opt-out erases pending
recovery metadata. A manual generation can replace a request waiting for startup; stopping that
replacement before its worker begins also clears the superseded request. Conditional clearing
and attempt IDs prevent stale Stop requests from deleting another generation's metadata.

Setup retries when recovery storage cannot be read. Corrupt metadata is discarded safely.
Recovery failures report generic operational state in the administrator WebSocket status and
diagnostics; neither exports the stored caller, target, request ID or fingerprints. User-facing
job updates retain their normal visibility checks. If recovery cannot validate saved version
data, the request remains saved and can be retried after storage is available.

Unload also joins already-started privacy, source-selection and Stop operations before a new
runtime can load their state. This prevents a reload from reading consent before an in-flight
write commits, or an old request from modifying the replacement runtime's recovery metadata.

## Statistics checkpoints

S1 statistics now save completed entity batches in provider/month files. Each record is a
reduction through that month, including the previous cumulative reading and adjacent-hour
battery state. These boundary values let a retry continue across sparse month boundaries
without losing consumption or counting a battery rise twice. They are not raw hourly history.

If a generation is interrupted, recovery or a new request for the same period can reuse completed
statistics reductions for the next unpublished recap version. Generating after a successful recap
uses a new version namespace and
reads statistics again, including historical corrections. Requested month spans whose end has
not passed are always read again so new readings are included.

Checkpoint identity includes the full period key, privacy/ownership snapshot, home timezone and
next recap version. Records also verify the recorder database/schema, source unit/kind/mean and
sum metadata, and incoming reduction. If an earlier prefix changes, later dependent reductions
are recomputed. An output digest detects changed reduction payloads, including valid JSON with
corrupted numeric values. Names are reprobed from current metadata rather than saved in checkpoints.
Current source permissions and exclusions are applied before selecting any cached entity.

The entry retains at most eight period/policy/version namespaces, 128 provider/month files per
namespace and 4,096 entity reductions per file. It loads one month at a time. Cache failures
fall back to recorder reads and add a source-status explanation; they do not make otherwise
available statistics unavailable. Corrupt entity records are recomputed independently. Storage
failure messages omit raw error payloads.

Index and payload writes are read back before being accepted, because HA's Store can suppress
disk-write failures. Index verification precedes payload publication. Checkpoints stop accepting
writes during shutdown, retain the publication lock while a started write drains, and recheck
the current privacy snapshot. Opt-out erases all computation checkpoints under that same lock;
removing the integration erases its checkpoint namespace too. An interrupted index-first write
remains discoverable for retry, eviction and deletion.

## Presence and phone checkpoints

Owned presence (S3) and mobile activity (S10) also checkpoint completed requested spans per entity
and local month. Cumulative known durations, local-day sets and away-trip boundary values allow a
retry to skip completed history queries without splitting a trip at midnight or a month boundary.
Separate interval keys let multiple raw days coexist in a month when saved daily rollups cover
the rest of the period. Saved days and retained history keep their existing disjoint selection.

Reuse checks the exact period and retained query bounds, database/schema, verified recording
windows and incoming reduction. Changed recording-session proofs or an earlier prefix invalidate
dependent chunks. Live partial months are read again. Explicit regeneration uses the next version
namespace and rereads history. Names are read from current sources rather than cached.

These records share the bounded, verified storage and current privacy guard described above.
Malformed flags, non-finite/negative or impossible durations, invalid dates, naive/out-of-range
timestamps and changed output digests are cache misses, never partially applied reductions.
Presence keeps the same zone labels used by personal facts. Phone snapshots normalize and retain
only recognized activity labels; arbitrary phone text, attributes, coordinates and friendly names
never enter these checkpoint payloads.

Tests interrupt real native SQLite history reductions across months and between phone sources,
verify cached raw-day gaps, fresh-version reads, live-month refresh, changed recording proofs,
corruption with a recomputed digest and revoked access. Both supported HA versions run these
regressions. The separate three-process Core verifier continues to exercise the S1 recovery path.

## Household presence checkpoints

Household presence (S3) checkpoints per-member home-day sets and the roster's aggregate known/away
seconds per local month. These are simultaneous household intervals, not the sum of separate
people's away time. Reuse requires the exact member ownership and eligibility, verified recording
windows, requested bounds and incoming reduction. Roster, consent or recording-session changes
invalidate dependent prefixes; an old all-away composite is never relabelled for a new roster.

Both direct generation and raw gaps beside saved daily rollups use these checkpoints. Payloads
retain member ownership and reduced proofs, without zone names or raw presence intervals. Current
coverage and source labels are reprobed. Invalid flags, durations, member/day records or output
digests are atomic cache misses. Numeric snapshot normalization keeps empty/ineligible prefixes
stable across serialization and retries.

Household and personal providers determine completed spans from the requested month end. At
exactly 1 February, January is cacheable while the current February span stays live. Stored day
proofs also respect the half-open period: a day starting at the exclusive end cannot be restored.
Regressions exercise actual SQL across month boundaries, unknown intervals, explicit new versions,
roster changes, recording-session changes and corrupt member records with a recomputed digest.
The standard three-process Core verifier still exercises S1; these household cases use real SQLite
reductions within the HA test harness on both supported versions.

## Verified storage commits

Recaps, privacy preferences, daily rollups, observations and computation checkpoints use the
same verified Store wrapper. JSON normalization runs off the event loop; each save is read back
through a fresh Store before the caller updates its committed state. Started writes drain
before cancellation propagates, and shutdown-deferred writes are rejected.

A failed recap save reports `error` and keeps the previous version both in memory and on disk.
A failed privacy save does not acknowledge consent or advance its revision. Privacy requests
drain their complete operation, including opt-out deletion, even if their caller is cancelled.
If deletion fails after consent has been saved, reads stay revoked and cleanup can be retried.
Daily index failures cannot publish unindexed payloads; indexed failed payloads remain retryable.
A new day is indexed as unconfirmed before its file is written and marked committed only after
the file verifies, so startup and nightly catch-up decide which days to capture from the index
alone, without loading any day file. Entries from the 1.1 index, which did not record whether
the file write finished, are confirmed by loading each matching day once; the result is saved.
Observation write-ahead records are acknowledged only after verified yearly publication, so
recovery retains the original transition identity and does not duplicate events.

Tests inject `WriteError` into HA's low-level writer, where the normal Store logs the error and
returns. This verifies the real failure boundary rather than only making `async_save` raise.

## Native generation entities

The diagnostic enum status sensor mirrors the runner's push notifications and has no extra
attributes; it never restores an in-flight job state. Separate diagnostic sensors carry the last
successful completion timestamp (restored across restarts) and the current progress in percent
(disabled by default). The generate button and the `ha_wrapped.generate` action share one helper
that uses the original HA context, retaining active-user/admin checks and the normal busy error.

The event entity emits `recap_ready` once per newly completed attempt, only after verified recap
publication and runner finalization. It includes scope and the exact UTC period bounds plus home
timezone. No owner, actor, request ID, source ID, story or exception enters shared entity state.
Failures and cancellations emit no ready event. Entity enable/reload does not replay old jobs.
Each entity has a stable unique ID, translated names/states/icons, and belongs to the one fixed
service device. Listeners attach on entity addition and detach on removal; all platforms unload
before the runtime is stopped. A failed platform unload leaves the runner alive.

The standard minimum/latest HA CI matrix includes entity lifecycle, button permissions,
busy/cancelled/failed generation, publication barriers, personal metadata redaction, duplicate
notifications and restore-state regressions. Entity state restoration is HA's standard mechanism;
it is not a second recap index or proof that a particular recap remains readable after exclusions.

## Recovery across real Core processes

The CI minimum/newer HA matrix also runs `python -m tools.fixtures.recovery_process` outside
pytest. It creates a new synthetic configuration and SQLite database, then runs three separate
Core processes against that configuration. The real config flow creates the integration; Core's
normal config-entry storage restores it. The production action starts work and the production
startup callback recovers it. Providers and storage are used directly; a barrier pauses the first
February statistics chunk so the restart occurs after January's checkpoint is committed.

1. The first process generates from 60 days of hourly fixture statistics, reaches the barrier,
   drains the worker during Core shutdown and exits with Core's restart code, 100.
2. A new process automatically recovers the same request as a new attempt. Its first S1 data
   chunk starts in February. The recovered total is 1,440 kWh, version 1, and the request is cleared.
3. Another process performs no automatic generation or S1 data queries. The saved ready-event
   timestamp and version-1 digest survive unchanged. Explicit regeneration rereads the baseline,
   produces the same total as version 2, and preserves the original version's contents.

The verifier checks distinct process IDs, config-entry/request identity, the committed month,
query bounds, version history and recorder-thread shutdown. Each child has a deadline and a
separate log. CI retains synthetic reports/logs and excludes the generated HA configuration.
See [CONTRIBUTING.md](../CONTRIBUTING.md#fresh-process-recovery-fixture) for the local command.

This covers normal Core restart with synthetic SQLite history. Large-instance budgets and other
source caches remain independent M5 work.

## Recorder event checkpoints

SQL event counts (S4) reuse completed requested local-month windows in the existing
privacy/version checkpoint session. Each reduction contains event-type/entity/day counts and a
fixed flag for omitted unresolved actors. Raw event payloads, context IDs, user IDs, names and
arbitrary error messages are excluded. Current policy fields, database/schema/dialect and exact
query bounds guard reuse; policy normalization, validation, hashing and merging run on workers.
Every restored event type, entity, local date and positive bounded integer count is validated
before any counts are merged. An invalid reduction is recomputed from recorder.

The SQL reader still queries disjoint local days and subdivides dense context windows. Completed
months survive interruption; the live requested window is reread. An explicit new recap version
uses a new cache namespace. Raw gaps beside saved rollups have independent interval keys, so two
gaps in the same month cannot overwrite or double-count one another. Nightly capture and the
history/Logbook fallback retain their original paths. Separate S3 activity checkpoints skip
eligible state reads. Neither cache establishes the large-instance performance budgets.

Real SQLite regressions compare resumed and fresh event totals, local days and attribution. They
cover interruption across months, exclusion changes with a deliberately reused attempt key,
database/timezone changes, exact midnight, corrupt rehashed records, raw gaps, failed cache reads,
revoked privacy and the capture/helper bypasses. The separate native three-process verifier
continues to exercise S1.

## Activity checkpoints

SQL activity (S3) checkpoints completed requested local months in batches of at most 128 entities.
Each batch retains per-entity changes, causes, local days/hours, openings, cleaning starts,
held-state durations and the bounded media source/app breakdown. Aggregate actor counts and
personal first/last action times are retained so resumed personal facts and consenting manual
comparisons use the same evidence. Raw recorder contexts, attributes and display names are never
copied into these files. Labels already used by duration/media facts remain local reductions;
current names, device classes and rooms are reprobed.

Reuse checks exact interval/batch/mode, database/schema/dialect, every current policy field and
clipped recording sessions, including each true session start. The existing privacy/version
namespace, publication lock, cancellation guards, verified storage bounds and opt-out cleanup
also apply. Live requested months are reread. Raw gaps beside saved daily rollups have separate
keys. Manual-only counts have separate keys and comparison consent is checked again normally.
Nightly capture and unsupported-schema history/Logbook fallback keep their original readers.

Restoration validates the whole batch before merging: bounded nonnegative counts, consistent
cause/day/hour totals, exact local dates, permitted actors, personal timestamp bounds, finite
duration sums and sanitized bounded media labels. Invalid or unreadable records are misses;
failed cache writes leave recorder computation available. Media labels retain the global
128-source limit across month boundaries. Encoding, validation, policy/session hashing and
merging run on workers; recorder work still uses the original daily chunks and yields between
queries. Real SQLite regressions compare interrupted/reloaded and fresh results, names,
attribution, timing, session changes, policy changes, custom/local boundaries, storage failures
and raw gaps. Large-instance performance remains an independent measurement.

## Seasonal scheduling and ready notifications

`auto_generate` is on by default in the integration's options. At 00:10 in the home timezone,
1 December requests current-year previews and 1 January requests final recaps for the previous
year. Startup and re-enabling catch up the latest due season. Before that day's 00:10 boundary,
the new season waits for its timer. Home Wrapped and currently eligible, non-excluded users run
sequentially through the normal job manager, authorization, cancellation, recovery and publication
paths. A manual job is allowed to finish first. Disabling the option stops queued automatic work;
the accepted job keeps its normal controls.

`auto_generate_monthly` is off by default and independent of `auto_generate`. At 00:10 on the
1st of each month in the home timezone it requests Home Wrapped for the previous calendar month
(`RecapKey("home", year, month=…)`); startup and enabling catch up only that month. It joins the
same sequential queue after any due seasonal work, so on 1 January the annual final runs before
December's monthly recap. Thin months publish normally: insights without enough data land in
`skipped`.

A bounded, verified ledger records successful scope/period/timezone receipts for the twelve newest
phase dates (the 1st of a month). Its keys contain hashes rather than recipient names or facts. A publication made since
the season's boundary also satisfies that season, including after a crash between publication and
receipt writing. Preview and final use the same annual recap key, so the final creates a new
version and preserves the preview. Failed or cancelled jobs are not successful receipts. Current
privacy and ownership still guard every publication. Timezone changes request a new check;
overlapping requests coalesce. Unload removes triggers and joins accepted work. Diagnostics and
administrator status API expose only enabled/running/error health, without recipient selections.

Ready notifications are off by default and separate from source consent. In **My Wrapped privacy**,
each authenticated user can select only their own registered, currently push-enabled Companion app
devices. The Mobile App adapter resolves the actual registered service and rechecks the config
entry's owner and service availability before delivery. It never guesses a device service slug,
uses a broadcast target, or copies a webhook/push token into Wrapped storage or service-call data.
Preferences retain only selected config-entry IDs. Changing them does not cancel generation or
invalidate a recap; opting out erases the selection. Integration removal erases the preferences
and seasonal ledger.

The adapter reads only an already-loaded Mobile App registry; it does not import or set up that
optional integration. Its registration-map boundary is checked against the supported HA versions.

Only new jobs that reach verified publication and runner finalization can send a message. Personal
messages go only to their owner; Home messages additionally require current Home visibility.
The generic message includes no facts or names. Its relative panel link keeps the exact scope and
year/month/custom bounds and contains no owner ID. The panel treats this as navigation and checks
the authenticated user's permissions normally. Both `url` and `clickAction` are supplied for the
[Companion app's supported notification links](https://companion.home-assistant.io/docs/notifications/notifications-basic/#opening-a-url).
Delivery uses the existing Companion app's local/cloud notification configuration. Reload does
not replay old ready jobs. Delivery failures do not change saved recap success, and unload joins
accepted delivery tasks. There are no automatic notification retries that could duplicate a push.

Integration tests use real job authorization, verified recap/preference storage, timers and
lifecycle boundaries; only the recap builder and external notification delivery are controlled.
They cover preview/final versions, restart catch-up, current exclusions, timer/timezone changes,
busy/manual work, failed receipts/publication, owner changes, opt-out and draining shutdown.
Browser regressions cover optional selection, keyboard focus during saving, rollback/retry,
empty/error recovery, account changes, privacy revocation and exact notification links. These are
separate from physical Companion app delivery and native-webview checks.

## Calendar checkpoints

Selected calendars (S11) are read in local-month windows, each split into requests of at most
seven days, and events are partitioned by their start, so an event is counted once. Every
completed month saves two integers per calendar, the start count and the number of events
with an unusable naive start, under source key `S11` in the same privacy/version checkpoint
session. Titles, descriptions, locations, attendees and calendar names are never saved; the
name is read again on each run. The fingerprint covers the calendar, the requested period
and the exact month bounds. The live month is always read again. A calendar that fails
mid-period is reported unavailable for that attempt, but the months it completed are kept,
so a retry reads only the rest. A checkpoint storage failure adds `S11.checkpoints` and the
calendar is read directly.

## Recorder pacing and concurrency

After every recorder chunk (a statistics week, a SQL activity or event day/entity batch, a
household span or a presence helper window) the job waits `CHUNK_PAUSE` (10 ms) before the
next read, so the recorder's own commits never queue behind a stream of our queries
(SPEC §5.2). Pure CPU loops still only yield. The value is tuned against the §9 budgets in
issue #33. Concurrency is bounded by construction: one job runs at a time, and inside it
providers and insights run one after another, each read on the recorder executor and joined
before the next starts. Nothing reads the recorder in parallel, so no semaphore is needed.

## AI narration

With an AI Task entity chosen, the job narrates after the story is assembled and before it is
published, inside the same work lock (SPEC §7). `narration.async_narrate` never raises: a missing
entity or `ai_task` service, a timeout (`NARRATION_TIMEOUT`, 180 s) or a provider error records a
status and keeps the plain cards. Only the exception type is logged, because a provider's message
can echo the prompt. Accepted copy goes on each card as `ai`; the recap stores `narration`
(entity, tone, names opt-in, status, suggested order, cards that fell back). Cancelling the job
cancels the call. Regenerating is the only way to narrate again; the preview command rebuilds the
exact request from the stored plain cards without calling anything.

## Remaining M5 work

The frontend Stop controls, native status sensor and fresh-process recovery verifier are implemented.
Jobs are currently
in memory; the pending request, completed recaps, daily reductions and S1 computation checkpoints
persist, allowing a new authorized attempt after restart.
Every source that reads history now checkpoints completed months (issue #29): statistics,
SQL activity and event counts, owned presence, phone activity, household presence and selected
calendars. Mutable registries, energy preferences, users, backups and to-do lists are in-memory
or current-state reads and are probed fresh on every attempt.
Neither cancellation nor checkpoint reuse establishes the large-instance performance budgets
in issue #33.

The normal CI test matrix runs cancellation regressions on the minimum supported HA version
and the newer pinned harness. Tests hold real executor workers across repeated cancellation
and actual config-entry unload, exercise the final-save boundary and old-version preservation,
and verify WebSocket permissions, stale attempt IDs, subscriptions and privacy-safe failures.
Checkpoint regressions interrupt a production statistics job, reload the integration, prove
that completed months are skipped, and verify that the next successful regeneration reads
them again. Sparse counters, cross-month battery events, entity-batch interruption, live months,
database/metadata changes, corrupt records, write verification, bounded eviction and opt-out
publication races have dedicated coverage.
Recovery tests fire the real HA stop event and separately exercise integration unload, real HA
startup and automatic S1 checkpoint reuse. They verify caller demotion/deletion, inactive targets,
opt-out, changed timezone/database/exclusions, exact personal periods, committed-version deduplication,
durable Stop failure/retry, corrupt metadata, redacted status and reload during a privacy write.

The browser suite covers shared story/card/admin cancellation, keyboard activation, exact custom
periods, durable retries after worker completion, publication boundaries, resumed-job hydration,
account changes and stale action/status responses. Local phone runs emulate viewports in Edge;
CI also runs the iPhone cases in WebKit. Physical companion-app validation remains separate.
