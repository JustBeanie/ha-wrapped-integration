# M4 personal sources and recap facts

This is an ordinary local extension of the existing panel and dashboard card. Mode: Operate.
Preserve [PRODUCT.md](../../PRODUCT.md), the brand and frame/story rule in
[DESIGN.md](../../DESIGN.md), and the explicit local-extension FORM exemption in
[story-player.md](story-player.md). No new visual world, direction seed, approved comp or
QUALITY BAR card applies. The source controls extend the existing **My Wrapped privacy**
disclosure; personal facts reuse the shared story, summary and teaser.

## Sources, consent and persistence

The authenticated user opens **Sources for My Wrapped** within the privacy disclosure. Person
and phone sources use Home Assistant's owned-user mapping. Calendars and to-do lists require
explicit selection from entities readable by that user; neither domain is selected by default.
The adjacent explanation asks users to select sources that belong to them. Read permission and
user selection are distinct from automatic proof of personal ownership.

**Include my manual changes in the household comparison** is a separate, default-off consent.
The explanation remains attached with `aria-describedby`. A personal recap can publish the
user's own share and anonymous household totals only when every participating user consents.
Unresolved actors or missing consent suppress that comparison. Other users' names and individual
counts do not enter the published comparison.

Selections and comparison consent persist per user. A successful change announces **Your sources
were saved. Regenerate your recap to use them.** Source changes increment the privacy revision,
invalidate cached recaps and prevent publication against stale consent. They do not rewrite an
already generated story in place. Regeneration uses the current eligible sources; Home Wrapped
also needs regeneration after privacy changes. Opt-out deletion and administrator exclusion
continue to follow [privacy-controls.md](privacy-controls.md). Source controls are unavailable
while the user's data is excluded, with a direct explanation.

## Saving, failure and recovery

- Each checkbox change saves immediately. The requested value stays visible while saving,
  further source edits disable, and a status announces **Saving your sources…**.
- On failure, controls return to the previously accepted values. The error is an alert beside
  the controls; **Retry saving sources** preserves and retries the failed request. The failed
  state must never suggest that an unsaved selection was accepted.
- Loading announces **Loading your sources…**. A load failure exposes its error and **Retry
  loading sources**. A readable-source list with no candidates states **No readable calendars
  are available.** or **No readable to-do lists are available.**; it does not fabricate choices.
- Account, connection, availability and revision changes refresh the source state. Epoch guards
  reject obsolete load/save responses, and disconnection invalidates pending work. Privacy
  notifications invalidate panel/card recaps and refresh eligibility.

## Claims and presentations

The personal engine evaluates 17 scoped plugins, with source IDs, observed coverage and skip
reasons as described in [INSIGHTS.md](../INSIGHTS.md). Attributed changes and current room/entity
rankings use only the user's resolved activity. Presence integrates known intervals from one
owned primary person or tracker; unknown gaps do not become home/away time. Named zones expose
names and durations, without coordinates. Steps remain separate by device; phone activity labels
do not establish exercise or health outcomes.

Calendar counts describe scheduled starts, including local-midnight all-day events, without
claiming attendance. To-do counts describe currently retained items with dated completions;
due dates never substitute for completion dates. Event/task titles and coordinates are not
saved in recap facts. Missing or sparse evidence produces an omission or clear empty state.

Typical first/last action times are the median of the first/latest action on each observed local
day. Numeric minutes after midnight remain auditable in the fact, while the UI displays
**HH:MM** without the numeric unit. Story, summary link and teaser each show **Home time ·
{timezone}**, derived from authoritative `fact.period.timezone`. The current synthetic captures
show **07:30** and **Home time · UTC** in all three presentations. This clock-time metric is
distinct from the existing activity-by-hour radial chart. Weekday heat strips and named-zone
lists reuse the shared visual renderers and exact-value disclosure where applicable.

## Local visual and accessibility contract

The sources remain a flat host-themed operating form: native fieldsets, legends, checkboxes,
plain explanations and a nearby retry action. Use the incumbent knot checkbox accent and visible
keyboard focus, with no nested decorative cards or new tokens. Source body text is (16px),
checkboxes are (24px) square, and labels provide at least (44px) height. Labels and prose wrap on
narrow screens. Evidence at (1280px) desktop and (390px) mobile records matching viewport and
scroll widths. Story colors, typography, controls and reduced-motion behavior remain governed
by the existing system.

## Review and limits

The appended M4 personal section of [review.md](review.md) records the scoped ship disposition,
the seven inspected PNGs, metric measurements, clean four-control-snapshot detector result,
tool substitutions and the boundary of functional verification. The documenter added no browser
capture round. Browser emulation does not establish native iOS/Android companion compatibility.
No shipping raster, brand identity, global token or sidecar component was added by this extension.
