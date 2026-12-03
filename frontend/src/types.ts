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
  ): Promise<() => Promise<void>>;
}

export interface HomeAssistant {
  user: HassUser;
  connection: HassConnection;
  language: string;
}

export type Scope = "home" | "user";

export interface WrappedInfo {
  default_year: number;
  can_view_home: boolean;
  can_generate_home: boolean;
  has_user_wrapped: boolean;
  is_admin: boolean;
}

export type JobState = "generating" | "ready" | "error" | "cancelled";

export interface Job {
  scope: Scope;
  year: number;
  user_id: string | null;
  state: JobState;
  progress: number;
  started: string;
  finished: string | null;
}

export interface Recap {
  scope: Scope;
  year: number;
  user_id: string | null;
  generated: string;
  version: number;
  cards: Record<string, unknown>[];
}

export interface CardConfig {
  type: string;
  scope?: Scope;
}

declare global {
  interface Window {
    customCards?: { type: string; name: string; description: string; preview?: boolean }[];
  }
}
