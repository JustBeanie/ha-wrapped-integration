# Story player direction

Extend the existing Wrapped panel and card in the established brand. The panel is an experience
surface with an operating toolbar; the admin status view is an operating surface. Repository
SPEC sections 2 and 8 define permissions, content and interaction. No new visual identity.

## Direction contract

THESIS: A household reads one measured fact at a time, then sees its recap together. The story
is the content; navigation and generation status stay quiet and predictable.

OWN-WORLD: Inherit brand/BRAND.md: ink #14213D, cream #FFF6E9, ribbon #FF6B57, knot #E2473A,
gold #FFB627. Heavy system sans headings and semibold supporting copy, as the brand specifies.
Home Assistant theme variables own the surrounding frame. Use ink text on ribbon and gold.

STORY: Choose Home or My, choose a period, read the available recap or generate it. Every fact
keeps its coverage visible. Keyboard, swipe, tap and explicit playback controls do the same work.

FIRST VIEWPORT: A compact HA header, scope and period controls, then one large story surface.
The fact headline leads; the number or chart uses the center; coverage anchors the bottom.
Previous, play/pause and next controls follow. Admin status is an explicit separate view.

FORM: Code-led extension of the existing panel and card, fixed by SPEC section 8. No direction
seed applies to this local extension. Explicit exemption: Impeccable
`reference/new-work.md`, section 3, says, "Never run the script for a local extension or a precisely
specified narrow request; shape those directly." This player extends the existing panel and
card inside the fixed SPEC section 8 composition and BRAND identity. The signature interaction is advancing a real fact while
the progress indicator, coverage and summary remain coherent.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Verification

Browser tests cover production components with synthetic facts, API ownership, stale responses,
keyboard/touch, reduced motion, themes, short/empty stories, chart values and configuration.
Capture desktop and mobile together. Real iOS/Android companion checks remain distinct from
browser emulation and must be reported honestly. Preserve the existing brand authority.
