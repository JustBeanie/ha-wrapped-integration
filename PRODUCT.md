# HA Wrapped

<!-- impeccable:product-schema 1 -->

## Platform

web

## Product purpose

HA Wrapped is a Home Assistant custom integration that turns recorded household history into
period recaps. The sidebar panel and dashboard card share one frontend bundle. The authoritative
requirements are [SPEC.md](docs/SPEC.md), [MILESTONES.md](docs/MILESTONES.md), and
[BRAND.md](brand/BRAND.md). This records their established product facts, without new scope decisions.

## Users and jobs

Household members read their own My Wrapped. Administrators generate and inspect Home Wrapped
and generation diagnostics. Home Wrapped can be made readable to everyone through an option.
Users select a period, generate a recap, read its story, and inspect the evidence and coverage.

## Stack and delivery

The existing integration is Python, distributed through HACS. The existing frontend uses Lit and
TypeScript, built by Vite into one JavaScript module. It runs in Home Assistant's desktop browser
and the iOS/Android companion app webviews; this remains a web interface, not a native UI redesign.

## Trust and privacy

Identity comes from Home Assistant's authenticated WebSocket connection. Server checks enforce
scope and ownership for every read and generation request. Facts are deterministic and preserve
their sources and coverage. Missing inputs produce skip reasons instead of fabricated facts.
The integration writes its own storage and entities; it does not change household configurations.
AI is optional through HA's AI Task and is outside M3. Zone data uses names, never coordinates.

## Experience and accessibility

The established brand authority fixes the palette and system sans typography. The surrounding
frame follows Home Assistant's theme. The story works with keyboard, tap and swipe, offers
explicit playback controls, respects reduced motion, and keeps coverage visible. Controls must
remain usable on narrow viewports and within companion webviews.

## Current boundaries

M2 supplies Home insights, ranking and saved recaps. M3 adds playback, card configuration, period
selection and admin status. Personal data providers arrive in M4, scale and sharing in M5, and AI
narration in M6. Browser emulation is distinct from a verified real companion-app check.
