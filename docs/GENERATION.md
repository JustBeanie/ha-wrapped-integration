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

The result is `{"cancel_requested": true}` when the request was accepted, including a repeated
request for an already-stopping attempt. It is `false` for a stale ID, a different period,
no current job, or a job already publishing its result. Invalid and unauthorized requests use
the normal WebSocket error responses. After acceptance, follow the subscription until the
job reaches `cancelled`; the acceptance response alone does not mean its worker has stopped.

Executor completions push live updates at most four times per second. Provider milestones,
stop requests and terminal states also notify immediately. Source exceptions and subscriber
failures are logged by exception class without raw source payloads.

## Worker and publication boundaries

Cancellation uses a per-job signal copied into executor workers. Query/reduction checkpoints
stop further work between bounded queries or row batches. A started SQL statement is allowed
to finish; this is not a database statement timeout. The owning task joins started operations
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

## Statistics checkpoints

S1 statistics now save completed entity batches in provider/month files. Each record is a
reduction through that month, including the previous cumulative reading and adjacent-hour
battery state. These boundary values let a retry continue across sparse month boundaries
without losing consumption or counting a battery rise twice. They are not raw hourly history.

If a generation is interrupted, requesting the same period after reload can reuse completed
statistics reductions for the next unpublished recap version. The request is not automatically
restarted on setup yet. Generating after a successful recap uses a new version namespace and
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
Observation write-ahead records are acknowledged only after verified yearly publication, so
recovery retains the original transition identity and does not duplicate events.

Tests inject `WriteError` into HA's low-level writer, where the normal Store logs the error and
returns. This verifies the real failure boundary rather than only making `async_save` raise.

## Remaining M5 work

Issue #30 remains open: the stop control in the panel, status sensor and restart recovery
from computation checkpoints are still pending. Jobs are currently in memory; after an HA
restart, completed recaps, saved daily reductions and S1 computation checkpoints persist.
Issue #29 still tracks caching the other source reductions and enforcing SQL time budgets.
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
