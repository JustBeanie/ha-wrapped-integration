// The small part of Home Assistant's frontend objects that we use.

export interface HassUser {
  id: string;
  name: string;
  is_admin: boolean;
}

export interface HassConnection {
  sendMessagePromise<T>(message: Record<string, unknown>): Promise<T>;
  // Mirrors Home Assistant's own signature: the caller names the event type.
  // eslint-disable-next-line @typescript-eslint/no-unnecessary-type-parameters
  subscribeMessage<T>(
    callback: (event: T) => void,
    message: Record<string, unknown>,
    options?: { resubscribe?: boolean },
  ): Promise<() => Promise<void>>;
  /** "ready" fires after every reconnect; the connection object stays the same. */
  addEventListener(type: "ready", listener: () => void): void;
  removeEventListener(type: "ready", listener: () => void): void;
}

export interface HomeAssistant {
  user: HassUser;
  connection: HassConnection;
  language: string;
  /** Authenticated fetch against Home Assistant's REST API (the real frontend provides it). */
  fetchWithAuth?: (path: string, init?: RequestInit) => Promise<Response>;
}

/** Save a drawn share image (or video) to the Media panel under the current recap. */
export type SaveToMedia = (
  file: Blob,
  details: { title: string; names: boolean },
) => Promise<void>;

export type Scope = "home" | "user";

export interface WrappedInfo {
  default_year: number;
  can_view_home: boolean;
  can_generate_home: boolean;
  has_user_wrapped: boolean;
  is_admin: boolean;
  user_opted_out: boolean;
  user_excluded_by_admin: boolean;
  can_set_privacy: boolean;
  privacy_revision: number;
  /** The engine revision new recaps get; older recaps can be regenerated for new cards. */
  engine?: number;
  /** Whether year recaps are made on their own in December and January. */
  auto_generate?: boolean;
}

export type JobState = "generating" | "ready" | "error" | "cancelled";

export interface PersonalSources {
  calendars: string[];
  todos: string[];
  share_manual_actions: boolean;
}

export interface SourceOptions {
  enabled: boolean;
  sources: PersonalSources;
  candidates: {
    entity_id: string;
    name: string;
    domain: "calendar" | "todo";
  }[];
}

export interface NotificationOptions {
  enabled: boolean;
  targets: string[];
  candidates: { id: string; name: string }[];
}

export interface Job {
  job_id: string;
  can_cancel: boolean;
  cancel_requested: boolean;
  work_units: number;
  resumed: boolean;
  scope: Scope;
  year: number;
  user_id: string | null;
  state: JobState;
  progress: number;
  started: string;
  finished: string | null;
  month?: number;
  start?: string;
  end?: string;
}

export interface PeriodRequest {
  year: number;
  month?: number;
  start?: string;
  end?: string;
}
export interface Coverage {
  start: string | null;
  end: string | null;
  fraction: number | null;
  note: string;
}
export interface Fact {
  insight_id: string;
  value: number;
  unit: string;
  subject: string | null;
  label: string;
  period: { start: string; end: string; timezone: string };
  sources: string[];
  coverage: Coverage;
  comparison: number | null;
  details: Record<string, unknown>;
}
/** Share-image copy with names hidden; absent on recaps saved before it existed. */
export interface ShareCopyData {
  headline: string;
  rows: string[];
}
/** AI-written copy stored beside the plain copy (SPEC §7). */
export interface AiCopy {
  headline?: string;
  subline?: string;
}
export interface Narration {
  status: "ok" | "partial" | "fallback" | "timeout" | "error" | "unavailable";
  entity_id: string;
  generated: string;
  tone: string;
  include_names: boolean;
  order?: string[];
  fallback?: string[];
}
export interface NarrationPreview {
  enabled: boolean;
  preview: {
    task_name: string;
    entity_id: string | null;
    instructions: string;
    structure: Record<string, unknown>;
  } | null;
}
/** A deterministic milestone badge; copy never names a device, area or person. */
export interface Achievement {
  id: string;
  headline: string;
  subline: string;
}
export interface StoryCard {
  id: string;
  ai?: AiCopy;
  /** Set on the copy shown when AI narration is on. */
  narrated?: boolean;
  /** The plain card behind that copy; AI text may name people, so hidden names use this. */
  plain?: StoryCard;
  visual: string;
  headline: string;
  insight_id?: string;
  category?: string;
  share?: ShareCopyData;
  subline?: string;
  /** A playful, name-free line that restates the card's own number. */
  fun?: string;
  /** Runner-up personalities shown as badges on the archetype card. */
  traits?: string[];
  /** Milestone badges reached this period, carried on the summary card. */
  achievements?: Achievement[];
  period?: { start: string; end: string; timezone: string };
  fact?: Fact;
  card_ids?: string[];
  insight_count?: number;
  data?: { label: string; value: number }[];
  display_value?: string;
  display_unit?: string;
}
export interface Status {
  jobs: Job[];
  running: boolean;
  schedule?: { enabled: boolean; running: boolean; error: string | null };
  recovery?: { pending: boolean; restoring: boolean; error: string | null };
  recorder?: {
    dialect: string;
    schema_version: number;
    schema_supported: boolean;
  };
}

export interface Recap {
  scope: Scope;
  year: number;
  user_id: string | null;
  generated: string;
  version: number;
  /** Engine revision that made this recap; recaps from before 1.1 have none. */
  engine?: number;
  cards: StoryCard[];
  skipped: Record<string, string>;
  capabilities: string[];
  unavailable: Record<string, string>;
  narration?: Narration | null;
  month?: number;
  start?: string;
  end?: string;
}

export interface CardConfig {
  type: string;
  scope?: Scope | "me";
  mode?: "teaser" | "story";
  /** Inline story only: playback buttons with a ⋯ menu (default), or no controls at all. */
  controls?: "playback" | "none";
  /** Inline story only: play on load and loop, for wall tablets. */
  autoplay?: boolean;
  period?: PeriodRequest;
}

declare global {
  interface Window {
    customCards?: {
      type: string;
      name: string;
      description: string;
      preview?: boolean;
    }[];
  }
}
