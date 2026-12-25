import "../src/index.js";
import type {
  CardConfig,
  HomeAssistant,
  Job,
  Recap,
  StoryCard,
  PersonalSources,
} from "../src/types.js";
import { WrappedCard } from "../src/card.js";
import { WrappedPanel } from "../src/panel.js";
import { samePeriod } from "../src/api.js";

const fact = (
  id: string,
  value: number,
  unit: string,
  details: Record<string, unknown> = {},
) => ({
  insight_id: id,
  value,
  unit,
  subject: null,
  label: id,
  period: {
    start: "2025-01-01T00:00:00Z",
    end: "2026-01-01T00:00:00Z",
    timezone: "UTC",
  },
  sources: ["S1"],
  coverage: {
    start: "2025-01-01T00:00:00Z",
    end: "2026-01-01T00:00:00Z",
    fraction: 0.85,
    note: "Observed hourly statistics; missing hours are not extrapolated.",
  },
  comparison: null,
  details,
});
const cards: StoryCard[] = [
  {
    id: "intro",
    visual: "intro",
    headline: "Your Home Wrapped",
    subline: "A year of small moments, recorded by your home.",
    period: {
      start: "2025-01-01T00:00:00-07:00",
      end: "2026-01-01T00:00:00-07:00",
      timezone: "America/Denver",
    },
  },
  {
    id: "energy",
    visual: "big_number",
    headline: "Electricity from the grid",
    fun: "About 13 kWh a day.",
    fact: {
      ...fact("energy_totals", 4812, "kWh", { comparison_valid: true }),
      comparison: 5200,
    },
  },
  {
    id: "top",
    visual: "ranked_list",
    headline: "Your biggest energy users",
    insight_id: "top_consumer",
    category: "energy",
    share: {
      headline: "Your top recorded energy consumer",
      rows: ["Device 1", "Device 2", "Device 3"],
    },
    fact: fact("top_consumer", 812, "kWh", {
      ranking: [
        { label: "Workshop", value: 812 },
        { label: "Heating", value: 640 },
        { label: "Kitchen", value: 321 },
      ],
    }),
  },
  {
    id: "monthly",
    visual: "monthly_bars",
    headline: "Your energy, month by month",
    category: "energy",
    fact: fact("monthly", 4812, "kWh"),
    data: [
      { label: "Jan", value: 420 },
      { label: "Feb", value: 350 },
      { label: "Mar", value: 380 },
      { label: "Apr", value: 310 },
      { label: "May", value: 290 },
      { label: "Jun", value: 450 },
    ],
  },
  {
    id: "heat",
    visual: "heat_strip",
    headline: "A week at home",
    category: "activity",
    fun: "Saturdays are for tinkering.",
    fact: fact("activity", 700, "actions"),
    data: [
      { label: "Mon", value: 20 },
      { label: "Tue", value: 80 },
      { label: "Wed", value: 40 },
      { label: "Thu", value: 60 },
      { label: "Fri", value: 90 },
      { label: "Sat", value: 100 },
      { label: "Sun", value: 40 },
    ],
  },
  {
    id: "clock",
    visual: "clock",
    headline: "When your home was busiest",
    category: "activity",
    fun: "Peak activity after dark. A true night shift.",
    fact: fact("clock", 600, "actions"),
    data: Array.from({ length: 24 }, (_, hour) => ({
      label: String(hour).padStart(2, "0"),
      value: hour >= 17 && hour < 23 ? 80 : 20,
    })),
  },
  {
    id: "comparison",
    visual: "comparison",
    headline: "Your warmest and coolest moments",
    category: "comfort",
    fact: fact("temperature_extremes", 32, "°C", {
      minimum: 12,
      maximum_date: "2025-07-14",
      minimum_date: "2025-01-03",
    }),
  },
  {
    id: "zones",
    visual: "zone_list",
    headline: "Places in your year",
    category: "presence",
    fact: fact("zones", 800, "hours"),
    data: [
      { label: "Home", value: 740 },
      { label: "Workshop", value: 60 },
    ],
  },
  {
    id: "archetype",
    visual: "archetype",
    headline: "Gadget Collector",
    subline: "You added seven devices during this period.",
    traits: ["Night Shift", "Tireless Automator"],
  },
  {
    id: "summary",
    visual: "summary_grid",
    headline: "Your home at a glance",
    card_ids: ["energy", "top", "comparison"],
    achievements: [
      {
        id: "automations_1000",
        headline: "1,000 Automations",
        subline: "Automations triggered 1,000 times.",
      },
      {
        id: "backups_12",
        headline: "Backed Up",
        subline: "At least 12 backups taken: one a month.",
      },
    ],
  },
  {
    id: "outro",
    visual: "outro",
    headline: "That's your Home Wrapped",
    subline: "Built from the history your home recorded.",
  },
];
const personalCards: StoryCard[] = [
  { id: "personal-intro", visual: "intro", headline: "My Wrapped" },
  {
    id: "first-action",
    visual: "big_number",
    headline: "Your typical first action of the day",
    display_value: "07:30",
    display_unit: "",
    subline: "America/Denver",
    fact: fact("my_first_action", 450, "minutes after midnight"),
  },
  {
    id: "personal-summary",
    visual: "summary_grid",
    headline: "Your recap at a glance",
    card_ids: ["first-action"],
  },
  { id: "personal-outro", visual: "outro", headline: "That's your Wrapped" },
];
const params = new URLSearchParams(location.search);
document.body.classList.toggle("dark", params.has("dark"));
const calls: Record<string, unknown>[] = [];
// ?down: Home Assistant is up, but the integration has not loaded yet.
let down = params.has("down");
const notLoaded = (): Error =>
  Object.assign(new Error("HA Wrapped is not set up."), { code: "not_loaded" });
// Job subscriptions on the current socket, and whether Home Assistant's connection would
// subscribe each one again by itself after a reconnect.
const listeners = new Map<
  (event: { job?: Job; privacy_changed?: boolean }) => void,
  boolean
>();
const readyListeners = new Set<() => void>();
let staleUnsubscribes = 0;
const optedOut = new Set<string>();
let privacyRevision = 0;
let privacyFailure = false;
let privacyDelay = 0;
let staleRecaps = false;
const personalSources = new Map<string, PersonalSources>();
let sourcesFailure = false;
let sourcesDelay = 0;
const notificationTargets = new Map<string, string[]>();
let notificationsFailure = false;
let notificationsDelay = 0;
let sequence = 1;
let generationDelay = 100;
let generationResponseDelay = 0;
let stopDelay = 0;
let stopDrainDelay = 100;
let stopFailure = false;
let statusDelay = 0;
let statusFailure = false;
let jobSequence = 0;
const jobs = new Map<string, Job>();
const publishJob = (job: Job, notify = true): void => {
  const key = JSON.stringify([
    job.scope,
    job.user_id,
    job.year,
    job.month,
    job.start,
    job.end,
  ]);
  jobs.set(key, { ...job });
  if (notify)
    for (const listener of listeners.keys()) listener({ job: { ...job } });
};
const lastJob = (): Job | undefined => [...jobs.values()].at(-1);
const recap: Recap = {
  scope: "home",
  year: 2025,
  user_id: null,
  // ?early: made in December, before the year was over.
  generated: params.has("early")
    ? "2025-12-01T07:10:00Z"
    : "2026-01-01T07:10:00Z",
  version: 1,
  cards,
  skipped: { backups_taken: "Backup inventory unavailable." },
  capabilities: ["statistics"],
  unavailable: { S8: "Backup inventory unavailable." },
};
// ?ai: the home recap carries AI copy for two cards and a suggested order.
const aiOrder = [
  "monthly",
  ...cards
    .filter((card) => card.fact && card.id !== "monthly")
    .map((card) => card.id),
];
const aiCards: StoryCard[] = cards.map((card) =>
  card.id === "top"
    ? {
        ...card,
        ai: {
          headline: "Workshop led the year",
          subline: "812 kWh, well ahead of everything else",
        },
      }
    : card.id === "intro"
      ? { ...card, ai: { subline: "Here is how your home spent 2025." } }
      : card,
);
const narration = {
  status: "partial",
  entity_id: "ai_task.helper",
  generated: "2026-01-01T00:00:00Z",
  tone: "friendly",
  include_names: false,
  order: aiOrder,
  fallback: ["energy"],
};
let delay = 0;
let fail = false;
const uploads: { path: string; type: string; size: number }[] = [];
let uploadStatus = 200;
const hass: HomeAssistant = {
  user: { id: "owner", name: "Fixture owner", is_admin: !params.has("user") },
  language: "en",
  // Absent with ?nomedia, like a frontend that can't make authenticated uploads.
  ...(params.has("nomedia")
    ? {}
    : {
        fetchWithAuth: async (path: string, init?: RequestInit) => {
          const body = init?.body as Blob;
          uploads.push({ path, type: body.type, size: body.size });
          await Promise.resolve();
          return new Response("{}", { status: uploadStatus });
        },
      }),
  connection: {
    async sendMessagePromise<T>(message: Record<string, unknown>): Promise<T> {
      calls.push(message);
      if (down) throw notLoaded();
      if (fail) throw new Error("Recorder unavailable. Try again.");
      if (message.type === "ha_wrapped/info")
        return {
          default_year: 2025,
          can_view_home: !params.has("user"),
          can_generate_home: !params.has("user"),
          has_user_wrapped:
            !optedOut.has(hass.user.id) && !params.has("excluded"),
          is_admin: !params.has("user"),
          user_opted_out: optedOut.has(hass.user.id),
          user_excluded_by_admin: params.has("excluded"),
          can_set_privacy: true,
          privacy_revision: privacyRevision,
          // Fixture recaps carry no engine revision; ?stale makes the engine newer.
          engine: params.has("stale") ? 2 : 0,
          auto_generate: true,
        } as T;
      if (message.type === "ha_wrapped/privacy/set") {
        if (privacyDelay)
          await new Promise((resolve) => setTimeout(resolve, privacyDelay));
        if (privacyFailure)
          throw new Error("Your preference could not be saved. Try again.");
        if (message.opted_out) {
          optedOut.add(hass.user.id);
          notificationTargets.delete(hass.user.id);
        } else optedOut.delete(hass.user.id);
        privacyRevision++;
        staleRecaps = true;
        for (const listener of listeners.keys())
          listener({ privacy_changed: true });
        return { opted_out: optedOut.has(hass.user.id) } as T;
      }
      if (message.type === "ha_wrapped/sources/get") {
        const result = {
          enabled: !optedOut.has(hass.user.id) && !params.has("excluded"),
          sources: personalSources.get(hass.user.id) ?? {
            calendars: [],
            todos: [],
            share_manual_actions: false,
          },
          candidates: params.has("no-sources")
            ? []
            : [
                {
                  entity_id: "calendar.mine",
                  name: "Personal calendar",
                  domain: "calendar",
                },
                {
                  entity_id: "todo.mine",
                  name: "Personal tasks",
                  domain: "todo",
                },
              ],
        };
        if (sourcesDelay)
          await new Promise((resolve) => setTimeout(resolve, sourcesDelay));
        if (sourcesFailure)
          throw new Error("Your sources could not be loaded. Try again.");
        return result as T;
      }
      if (message.type === "ha_wrapped/notifications/get") {
        const owner = hass.user.id;
        const result = {
          enabled: !optedOut.has(owner) && !params.has("excluded"),
          targets: notificationTargets.get(owner) ?? [],
          candidates: params.has("no-notifications")
            ? []
            : [{ id: `phone-${owner}`, name: "Fixture phone" }],
        };
        if (notificationsDelay)
          await new Promise((resolve) =>
            setTimeout(resolve, notificationsDelay),
          );
        if (notificationsFailure)
          throw new Error("Notification settings could not load. Try again.");
        return result as T;
      }
      if (message.type === "ha_wrapped/notifications/set") {
        const owner = hass.user.id;
        if (notificationsDelay)
          await new Promise((resolve) =>
            setTimeout(resolve, notificationsDelay),
          );
        if (notificationsFailure)
          throw new Error(
            "Notification settings could not be saved. Try again.",
          );
        const targets = message.targets as string[];
        notificationTargets.set(owner, [...targets]);
        return { targets } as T;
      }
      if (message.type === "ha_wrapped/sources/set") {
        const owner = hass.user.id;
        if (sourcesDelay)
          await new Promise((resolve) => setTimeout(resolve, sourcesDelay));
        if (sourcesFailure)
          throw new Error("Your sources could not be saved. Try again.");
        const sources = {
          calendars: message.calendars,
          todos: message.todos,
          share_manual_actions: message.share_manual_actions,
        } as PersonalSources;
        personalSources.set(owner, sources);
        privacyRevision++;
        staleRecaps = true;
        for (const listener of listeners.keys())
          listener({ privacy_changed: true });
        return sources as T;
      }
      if (message.type === "ha_wrapped/recap/get") {
        const result = {
          recap:
            params.has("empty") || staleRecaps
              ? null
              : {
                  ...recap,
                  scope: message.scope,
                  year: message.year,
                  user_id: message.scope === "user" ? hass.user.id : null,
                  cards:
                    message.scope === "user"
                      ? params.has("personal")
                        ? personalCards
                        : []
                      : params.has("ai")
                        ? aiCards
                        : cards,
                  ...(params.has("ai") && message.scope === "home"
                    ? { narration }
                    : {}),
                  ...(message.month ? { month: message.month } : {}),
                  ...(message.start
                    ? { start: message.start, end: message.end }
                    : {}),
                },
        };
        if (delay) await new Promise((resolve) => setTimeout(resolve, delay));
        // Every answer is a new object, as it is over a real websocket.
        return structuredClone(result) as T;
      }
      if (message.type === "ha_wrapped/narration/preview")
        return {
          enabled: params.has("ai"),
          preview: params.has("ai")
            ? {
                task_name: "HA Wrapped narration",
                entity_id: "ai_task.helper",
                instructions: [
                  "Facts (JSON):",
                  '{"cards": [{"ref": "c1", "title": "Your top recorded energy consumer"}]}',
                ].join(String.fromCharCode(10)),
                structure: {},
              }
            : null,
        } as T;
      if (message.type === "ha_wrapped/generate") {
        if ([...jobs.values()].some((job) => job.state === "generating"))
          throw new Error(
            "Another recap is being generated. Try again shortly.",
          );
        const job = {
          job_id: `fixture-job-${String(++jobSequence)}`,
          can_cancel: true,
          cancel_requested: false,
          work_units: 10,
          resumed: false,
          scope: message.scope,
          year: message.year,
          user_id: message.scope === "user" ? hass.user.id : null,
          state: "generating",
          progress: 0.5,
          started: new Date().toISOString(),
          finished: null,
          ...(message.month ? { month: message.month } : {}),
          ...(message.start ? { start: message.start, end: message.end } : {}),
        } as Job;
        publishJob(job);
        setTimeout(() => {
          const current = [...jobs.values()].find(
            (candidate) => candidate.job_id === job.job_id,
          );
          if (
            !current ||
            current.state !== "generating" ||
            current.cancel_requested
          )
            return;
          publishJob({
            ...current,
            state: "ready",
            progress: 1,
            can_cancel: false,
            finished: new Date().toISOString(),
          });
        }, generationDelay);
        if (generationResponseDelay)
          await new Promise((resolve) =>
            setTimeout(resolve, generationResponseDelay),
          );
        return { job } as T;
      }
      if (message.type === "ha_wrapped/cancel") {
        const job = [...jobs.values()].find(
          (candidate) => candidate.job_id === message.job_id,
        );
        const accepted = Boolean(
          job &&
          job.scope === message.scope &&
          samePeriod(job, message as unknown as Job) &&
          (job.scope === "home" || job.user_id === message.user_id) &&
          (job.can_cancel || job.cancel_requested),
        );
        if (accepted && job && job.state === "generating") {
          const stopping = {
            ...job,
            cancel_requested: true,
            can_cancel: false,
          };
          publishJob(stopping);
          setTimeout(() => {
            const current = [...jobs.values()].find(
              (candidate) => candidate.job_id === job.job_id,
            );
            if (current?.state === "generating")
              publishJob({
                ...current,
                state: "cancelled",
                finished: new Date().toISOString(),
              });
          }, stopDrainDelay);
        }
        if (stopDelay)
          await new Promise((resolve) => setTimeout(resolve, stopDelay));
        if (stopFailure)
          throw new Error("The stop request could not be saved. Try again.");
        return { cancel_requested: accepted } as T;
      }
      const result = {
        jobs: [...jobs.values()]
          .filter((job) =>
            job.scope === "home"
              ? hass.user.is_admin
              : job.user_id === hass.user.id,
          )
          .map((job) => ({ ...job })),
        running: [...jobs.values()].some((job) => job.state === "generating"),
        schedule: {
          enabled: true,
          running: false,
          error: params.has("schedule-error")
            ? "An automatic Wrapped could not be made. It is tried again every night."
            : null,
        },
        recorder: {
          dialect: "sqlite",
          schema_version: 53,
          schema_supported: true,
        },
      };
      if (statusDelay)
        await new Promise((resolve) => setTimeout(resolve, statusDelay));
      if (statusFailure) throw new Error("Generation status unavailable.");
      return result as T;
    },
    // eslint-disable-next-line @typescript-eslint/no-unnecessary-type-parameters -- mirror the HA generic subscription contract
    subscribeMessage<T>(
      callback: (event: T) => void,
      _message: Record<string, unknown>,
      options?: { resubscribe?: boolean },
    ): Promise<() => Promise<void>> {
      if (down) return Promise.reject(notLoaded());
      const listener = (event: {
        job?: Job;
        privacy_changed?: boolean;
      }): void => {
        callback(event as T);
      };
      listeners.set(listener, options?.resubscribe !== false);
      return Promise.resolve(() => {
        if (!listeners.delete(listener)) staleUnsubscribes++;
        return Promise.resolve();
      });
    },
    addEventListener(_type: "ready", listener: () => void): void {
      readyListeners.add(listener);
    },
    removeEventListener(_type: "ready", listener: () => void): void {
      readyListeners.delete(listener);
    },
  },
};
const app = document.querySelector<HTMLDivElement>("#app");
if (!app) throw new Error("Fixture root missing");
let element: WrappedPanel | WrappedCard | HTMLElement;
if (params.has("editor")) {
  // The same lazy path the dashboard editor takes.
  const editor = await WrappedCard.getConfigElement();
  editor.classList.add("editor");
  element = editor;
} else if (params.has("card")) {
  const card = new WrappedCard();
  card.setConfig({
    type: "custom:ha-wrapped-card",
    scope: params.has("user") ? "me" : "home",
    mode: params.has("story") ? "story" : "teaser",
    ...(params.has("bare") ? { controls: "none" as const } : {}),
    ...(params.has("autoplay") ? { autoplay: true } : {}),
  });
  card.hass = hass;
  element = card;
} else {
  const panel = new WrappedPanel();
  panel.hass = hass;
  element = panel;
}
app.append(element);
declare global {
  interface Window {
    fixture: {
      calls: Record<string, unknown>[];
      uploads: { path: string; type: string; size: number }[];
      uploadStatus: (status: number) => void;
      cards: StoryCard[];
      hass: HomeAssistant;
      delay: (ms: number) => void;
      fail: (value: boolean) => void;
      listeners: () => number;
      /** Drop the socket and come back on the same connection object. */
      reconnect: () => void;
      down: (value: boolean) => void;
      readyListeners: () => number;
      staleUnsubscribes: () => number;
      config: (value: CardConfig) => void;
      sequence: () => number;
      privacyFail: (value: boolean) => void;
      privacyDelay: (ms: number) => void;
      privacy: (value: boolean) => Promise<void>;
      sourcesFail: (value: boolean) => void;
      sourcesDelay: (ms: number) => void;
      notificationsFail: (value: boolean) => void;
      notificationsDelay: (ms: number) => void;
      generationDelay: (ms: number) => void;
      generationResponseDelay: (ms: number) => void;
      stopDelay: (ms: number) => void;
      stopDrainDelay: (ms: number) => void;
      stopFail: (value: boolean) => void;
      statusDelay: (ms: number) => void;
      statusFail: (value: boolean) => void;
      lastJob: () => Job | undefined;
      publishJob: (patch: Partial<Job>, notify?: boolean) => void;
    };
  }
}
window.fixture = {
  calls,
  uploads,
  uploadStatus: (status) => {
    uploadStatus = status;
  },
  cards,
  notificationsFail: (value) => {
    notificationsFailure = value;
  },
  notificationsDelay: (ms) => {
    notificationsDelay = ms;
  },
  hass,
  delay: (ms) => {
    delay = ms;
  },
  fail: (value) => {
    fail = value;
  },
  listeners: () => listeners.size,
  reconnect: () => {
    for (const [listener, resubscribe] of [...listeners])
      if (down || !resubscribe) listeners.delete(listener);
    for (const listener of [...readyListeners]) listener();
  },
  down: (value) => {
    down = value;
  },
  readyListeners: () => readyListeners.size,
  staleUnsubscribes: () => staleUnsubscribes,
  config: (value) => {
    if ("setConfig" in element) element.setConfig(value);
  },
  sequence: () => sequence++,
  privacyFail: (value) => {
    privacyFailure = value;
  },
  privacyDelay: (ms) => {
    privacyDelay = ms;
  },
  privacy: async (value) => {
    await hass.connection.sendMessagePromise({
      type: "ha_wrapped/privacy/set",
      opted_out: value,
    });
  },
  sourcesFail: (value) => {
    sourcesFailure = value;
  },
  sourcesDelay: (ms) => {
    sourcesDelay = ms;
  },
  generationDelay: (ms) => {
    generationDelay = ms;
  },
  generationResponseDelay: (ms) => {
    generationResponseDelay = ms;
  },
  stopDelay: (ms) => {
    stopDelay = ms;
  },
  stopDrainDelay: (ms) => {
    stopDrainDelay = ms;
  },
  stopFail: (value) => {
    stopFailure = value;
  },
  statusDelay: (ms) => {
    statusDelay = ms;
  },
  statusFail: (value) => {
    statusFailure = value;
  },
  lastJob,
  publishJob: (patch, notify = true) => {
    const job = lastJob();
    if (!job) throw new Error("No fixture job exists");
    publishJob({ ...job, ...patch }, notify);
  },
};
