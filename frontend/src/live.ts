// Job and privacy updates that keep coming after Home Assistant restarts.
//
// Home Assistant keeps one Connection object across reconnects and fires "ready" on it each
// time. Its own resubscribing gives up for good when the integration has not loaded yet, which
// is normal right after a restart, so this subscribes itself and retries for a while.

import { subscribeJobs } from "./api.js";
import type { HomeAssistant, Job } from "./types.js";

/** Waits between tries while the integration is not loaded: about three minutes in all. */
const RETRY_MS = [1, 2, 4, 8, 15, 30, 30, 30, 30, 30].map((s) => s * 1000);
/** The error code Home Assistant's connection uses for a dropped socket. */
const CONNECTION_LOST = 3;

const codeOf = (err: unknown): unknown =>
  typeof err === "object" && err !== null && "code" in err ? err.code : err;

export interface JobFeed {
  job: (job: Job) => void;
  privacy: () => void;
  /** Subscribed again after a gap: anything may have changed meanwhile. */
  live: () => void;
  /** No updates will come until the next reconnect or a new call. */
  failed: (err: unknown) => void;
}

/** Follow job updates until the returned function is called. */
export function followJobs(hass: HomeAssistant, feed: JobFeed): () => void {
  const { connection } = hass;
  // Bumped on every reconnect and at the end; answers to older subscriptions are ignored.
  let session = 0;
  let tries = 0;
  let gap = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let unsubscribe: (() => Promise<void>) | undefined;
  const release = (stop: () => Promise<void>): void => {
    void stop().catch(() => undefined);
  };
  const subscribe = (): void => {
    const mine = session;
    subscribeJobs(
      hass,
      (job) => {
        if (mine === session) feed.job(job);
      },
      () => {
        if (mine === session) feed.privacy();
      },
    ).then(
      (stop) => {
        if (mine !== session) {
          release(stop);
          return;
        }
        unsubscribe = stop;
        tries = 0;
        if (gap) feed.live();
        gap = false;
      },
      (err: unknown) => {
        if (mine !== session) return;
        gap = true;
        const code = codeOf(err);
        // "ready" follows a dropped socket and subscribes again.
        if (code === CONNECTION_LOST) return;
        const delay =
          code === "not_loaded" || code === "unknown_command"
            ? RETRY_MS[tries++]
            : undefined;
        if (delay === undefined) feed.failed(err);
        else timer = setTimeout(subscribe, delay);
      },
    );
  };
  const ready = (): void => {
    session++;
    clearTimeout(timer);
    // The old subscription went with its socket. Its id may already belong to another
    // command on the new one, so it must not be unsubscribed.
    unsubscribe = undefined;
    tries = 0;
    gap = true;
    subscribe();
  };
  connection.addEventListener("ready", ready);
  subscribe();
  return () => {
    session++;
    clearTimeout(timer);
    connection.removeEventListener("ready", ready);
    if (unsubscribe) release(unsubscribe);
    unsubscribe = undefined;
  };
}
