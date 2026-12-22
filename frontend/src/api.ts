// Typed wrappers for the integration's WebSocket commands.
// Every command is permission-checked on the server; nothing here is a guard.

import type {
  HomeAssistant,
  Job,
  PeriodRequest,
  Recap,
  Scope,
  Status,
  WrappedInfo,
  PersonalSources,
  SourceOptions,
  NotificationOptions,
  NarrationPreview,
} from "./types.js";

export const getInfo = (hass: HomeAssistant): Promise<WrappedInfo> =>
  hass.connection.sendMessagePromise<WrappedInfo>({ type: "ha_wrapped/info" });

export const getRecap = async (
  hass: HomeAssistant,
  scope: Scope,
  period: PeriodRequest,
): Promise<Recap | null> => {
  const result = await hass.connection.sendMessagePromise<{
    recap: Recap | null;
  }>({
    type: "ha_wrapped/recap/get",
    scope,
    ...period,
  });
  return result.recap;
};

export const generate = async (
  hass: HomeAssistant,
  scope: Scope,
  period: PeriodRequest,
): Promise<Job> => {
  const result = await hass.connection.sendMessagePromise<{ job: Job }>({
    type: "ha_wrapped/generate",
    scope,
    ...period,
  });
  return result.job;
};

/** One subscription on the current socket; live.ts subscribes again after a reconnect. */
export const subscribeJobs = (
  hass: HomeAssistant,
  onJob: (job: Job) => void,
  onPrivacy: () => void = () => undefined,
): Promise<() => Promise<void>> =>
  hass.connection.subscribeMessage<{ job?: Job; privacy_changed?: boolean }>(
    (event) => {
      if (event.privacy_changed) onPrivacy();
      if (event.job) onJob(event.job);
    },
    { type: "ha_wrapped/subscribe" },
    { resubscribe: false },
  );

export const cancelJob = async (
  hass: HomeAssistant,
  job: Job,
): Promise<boolean> => {
  const result = await hass.connection.sendMessagePromise<{
    cancel_requested: boolean;
  }>({
    type: "ha_wrapped/cancel",
    job_id: job.job_id,
    scope: job.scope,
    year: job.year,
    ...(job.user_id ? { user_id: job.user_id } : {}),
    ...(job.month !== undefined ? { month: job.month } : {}),
    ...(job.start ? { start: job.start, end: job.end } : {}),
  });
  return result.cancel_requested;
};

/** A delayed action response must not regress a newer push for the same attempt. */
export const latestJob = (current: Job | null, incoming: Job): Job => {
  if (
    current?.job_id === incoming.job_id &&
    (current.finished !== null ||
      current.progress > incoming.progress ||
      (current.cancel_requested && !incoming.cancel_requested) ||
      (!current.can_cancel && incoming.can_cancel))
  )
    return current;
  return incoming;
};

export const setOptOut = (
  hass: HomeAssistant,
  optedOut: boolean,
): Promise<{ opted_out: boolean }> =>
  hass.connection.sendMessagePromise({
    type: "ha_wrapped/privacy/set",
    opted_out: optedOut,
  });

export const errorMessage = (err: unknown): string => {
  if (typeof err === "object" && err !== null && "message" in err) {
    return String(err.message);
  }
  return "Wrapped could not load. Check the connection and try again.";
};

export const getSources = (hass: HomeAssistant): Promise<SourceOptions> =>
  hass.connection.sendMessagePromise({ type: "ha_wrapped/sources/get" });

export const setSources = (
  hass: HomeAssistant,
  sources: PersonalSources,
): Promise<PersonalSources> =>
  hass.connection.sendMessagePromise({
    type: "ha_wrapped/sources/set",
    ...sources,
  });

export const getStatus = (hass: HomeAssistant): Promise<Status> =>
  hass.connection.sendMessagePromise<Status>({ type: "ha_wrapped/status" });

export const getNotifications = (
  hass: HomeAssistant,
): Promise<NotificationOptions> =>
  hass.connection.sendMessagePromise({ type: "ha_wrapped/notifications/get" });

export const setNotifications = (
  hass: HomeAssistant,
  targets: string[],
): Promise<{ targets: string[] }> =>
  hass.connection.sendMessagePromise({
    type: "ha_wrapped/notifications/set",
    targets,
  });

/** The card a `#card=<id>` link asks to open at, if any; the story checks the id exists. */
export const linkedCard = (hash: string): string | undefined =>
  new URLSearchParams(hash.replace(/^#/, "")).get("card") ?? undefined;

/** The query that names a recap, for the panel's address and the media upload. */
export const recapQuery = (
  scope: Scope,
  period: PeriodRequest,
): URLSearchParams => {
  const query = new URLSearchParams({ scope, year: String(period.year) });
  if (period.month !== undefined) query.set("month", String(period.month));
  if (period.start) query.set("start", period.start);
  if (period.end) query.set("end", period.end);
  return query;
};

/** A notification carries a period, never an owner or an authorization decision. */
export const notificationRequest = (
  search: string,
  info: WrappedInfo,
): { scope: Scope; request: PeriodRequest } | null => {
  const params = new URLSearchParams(search);
  const scope = params.get("scope");
  const yearText = params.get("year") ?? "";
  const year = Number(yearText);
  if (
    (scope !== "home" && scope !== "user") ||
    !/^\d{4}$/.test(yearText) ||
    year < 2000 ||
    year > new Date().getFullYear()
  )
    return null;
  const request: PeriodRequest = { year };
  const month = params.get("month");
  const start = params.get("start");
  const end = params.get("end");
  if (month !== null) {
    if (!/^(?:[1-9]|1[0-2])$/.test(month) || start !== null || end !== null)
      return null;
    request.month = Number(month);
  } else if (start !== null || end !== null) {
    const valid = (day: string | null): day is string =>
      day !== null &&
      /^\d{4}-\d{2}-\d{2}$/.test(day) &&
      Number.isFinite(Date.parse(day)) &&
      new Date(day).toISOString().slice(0, 10) === day;
    if (
      !valid(start) ||
      !valid(end) ||
      start >= end ||
      Number(start.slice(0, 4)) !== year
    )
      return null;
    if (Date.parse(end) - Date.parse(start) > 366 * 24 * 60 * 60 * 1000)
      return null;
    request.start = start;
    request.end = end;
  }
  return {
    scope: scope === "home" && !info.can_view_home ? "user" : scope,
    request,
  };
};

export const samePeriod = (a: PeriodRequest, b: PeriodRequest): boolean =>
  a.year === b.year &&
  a.month === b.month &&
  a.start === b.start &&
  a.end === b.end;

export const periodLabel = (period: PeriodRequest, language = "en"): string => {
  if (period.start && period.end) {
    const last = new Date(`${period.end}T00:00:00Z`);
    last.setUTCDate(last.getUTCDate() - 1);
    const options: Intl.DateTimeFormatOptions = {
      dateStyle: "medium",
      timeZone: "UTC",
    };
    return `${new Date(`${period.start}T00:00:00Z`).toLocaleDateString(language, options)} to ${last.toLocaleDateString(language, options)}`;
  }
  return period.month
    ? new Date(period.year, period.month - 1, 1).toLocaleDateString(language, {
        month: "long",
        year: "numeric",
      })
    : String(period.year);
};

/** Says a recap was made before its period ended; empty for a complete one. */
export const soFarNote = (
  recap: Recap,
  request: PeriodRequest,
  { language = "en", automatic = false, canGenerate = false } = {},
): string => {
  const end = recap.cards.find((card) => card.period)?.period?.end;
  if (!end || Date.parse(recap.generated) >= Date.parse(end)) return "";
  const made = new Date(recap.generated).toLocaleDateString(language, {
    dateStyle: "long",
  });
  const label = periodLabel(request, language);
  if (Date.parse(end) <= Date.now())
    return `Made on ${made}, before ${label} was over.${canGenerate ? " Regenerate for the full story." : ""}`;
  const wholeYear = !request.month && !request.start;
  return `The story so far, made on ${made}.${
    automatic && wholeYear
      ? ` The final ${label} recap is made automatically once the year is over.`
      : ""
  }`;
};

/** Exactly what AI narration sends for this recap; nothing is sent by asking. */
export const getNarrationPreview = (
  hass: HomeAssistant,
  scope: Scope,
  period: PeriodRequest,
): Promise<NarrationPreview> =>
  hass.connection.sendMessagePromise<NarrationPreview>({
    type: "ha_wrapped/narration/preview",
    scope,
    ...period,
  });
