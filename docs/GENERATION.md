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

## Remaining M5 work

Issue #30 remains open: the stop control in the panel, status sensor and restart recovery
from computation checkpoints are still pending. Jobs are currently in memory; after an HA
restart, only completed recaps and saved daily reductions persist. Issue #29 tracks the
source/entity/month computation cache and remaining query time budgets. This cancellation
foundation does not establish the large-instance performance budgets in issue #33.

The normal CI test matrix runs cancellation regressions on the minimum supported HA version
and the newer pinned harness. Tests hold real executor workers across repeated cancellation
and actual config-entry unload, exercise the final-save boundary and old-version preservation,
and verify WebSocket permissions, stale attempt IDs, subscriptions and privacy-safe failures.
