# M4 privacy controls

Issue #27 is an ordinary extension of the existing panel and Home Assistant options flow.
Mode: Operate. Preserve the world, tokens and frame/story rule in [DESIGN.md](../../DESIGN.md)
and the local-extension FORM exemption in [story-player.md](story-player.md). No new direction
seed, world, comp or QUALITY BAR card applies.

## Control and persistence contract

Eligible authenticated users open the native **My Wrapped privacy** disclosure above the story
and select **Don’t generate mine**. The native checkbox changes only the caller's own persistent
preference. The server owns identity, permissions and the saved state; the browser is not a
permission boundary. Personal opt-outs are stored separately from administrator options and
survive integration reloads.

The explanation stays attached through `aria-describedby`: opting out removes saved personal
recaps, excludes owned person/phone data and attributed actions from new recaps, and requires
Home Wrapped regeneration after privacy changes. Clearing an opt-out permits future generation;
it does not restore deleted personal recaps. An administrator's exclusion remains effective when
the user clears their own preference, with an explicit explanatory note in the disclosure.

Administrators use the existing integration options flow to exclude users, entities, areas or
entity-ID glob patterns. User exclusions cover owned person/phone data and attributed actions;
entity filtering applies to statistics, history and inventory. An entity inherits its device's
area unless the entity has its own area. Pattern help explains `*` and `?` with a concrete example.
These controls retain native HA selectors rather than adding a second settings surface.

## States and live recaps

- While saving, the checkbox shows the requested value, disables further changes and announces
  **Saving your preference…**. Success announces **Your preference was saved.**
- A failed save exposes an alert and **Retry saving privacy preference** beside the control.
  The panel refreshes authoritative state after the attempt; retry retains the requested value.
  A preference commit and recap cleanup may fail at different points, so the returned state is
  authoritative even when the request reports a failure. Failure must never imply successful
  deletion or restore a deleted recap.
- Privacy notifications clear loaded panel/card information and tile recap content, refresh
  eligibility and reload the current recap. Stale tile responses cannot replace a newer load.
  An opted-out personal view reads **My Wrapped is off.**; an ineligible dashboard card disappears.
  Story disconnection clears playback timers; changed cards reset position and playback.
- Empty story text uses the HA frame foreground so it remains readable without a colored story
  surface. Privacy errors and retry remain within the disclosure rather than replacing the story.

## Existing visual language

The disclosure, checkbox and retry action belong to the host-themed operating frame. Retain
the native checkbox with knot accent, visible keyboard focus and ordinary text hierarchy.
Measured evidence records a (24px) checkbox, a (44px) high consent label and (16px) explanation
text. At desktop (1280px) and mobile (390px), measured scroll width equals viewport width.
No new reusable token or sidecar component is needed for this local control variant.

## Review record

The M4 section of [review.md](review.md) records the bounded privacy-UI review, four valid
captures, clean snapshot detector result, tool substitutions and final local verification.
The review is scoped to privacy UI; it does not establish companion-app support or completion
of the remaining M4 rollups, personal sources and insights.
