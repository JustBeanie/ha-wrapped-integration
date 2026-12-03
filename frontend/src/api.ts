// Typed wrappers for the integration's WebSocket commands.
// Every command is permission-checked on the server; nothing here is a guard.

import type { HomeAssistant, Job, Recap, Scope, WrappedInfo } from "./types.js";

export const getInfo = (hass: HomeAssistant): Promise<WrappedInfo> =>
  hass.connection.sendMessagePromise<WrappedInfo>({ type: "ha_wrapped/info" });

export const getRecap = async (
  hass: HomeAssistant,
  scope: Scope,
  year: number,
): Promise<Recap | null> => {
  const result = await hass.connection.sendMessagePromise<{ recap: Recap | null }>({
    type: "ha_wrapped/recap/get",
    scope,
    year,
  });
  return result.recap;
};

export const generate = async (hass: HomeAssistant, scope: Scope, year: number): Promise<Job> => {
  const result = await hass.connection.sendMessagePromise<{ job: Job }>({
    type: "ha_wrapped/generate",
    scope,
    year,
  });
  return result.job;
};

export const subscribeJobs = (
  hass: HomeAssistant,
  onJob: (job: Job) => void,
): Promise<() => Promise<void>> =>
  hass.connection.subscribeMessage<{ job: Job }>((event) => {
    onJob(event.job);
  }, { type: "ha_wrapped/subscribe" });

export const errorMessage = (err: unknown): string => {
  if (typeof err === "object" && err !== null && "message" in err) {
    return String(err.message);
  }
  return "Something went wrong.";
};
