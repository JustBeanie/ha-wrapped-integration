---
name: HA Wrapped
description: Quiet, warm household recaps inside Home Assistant.
colors:
  ink: "#14213d"
  cream: "#fff6e9"
  ribbon: "#ff6b57"
  knot: "#e2473a"
  gold: "#ffb627"
typography:
  headline:
    fontFamily: 'var(--paper-font-body1_-_font-family, "Segoe UI", sans-serif)'
    fontSize: "clamp(27px, 4vw, 52px)"
    fontWeight: 800
    lineHeight: 1.12
  metric:
    fontFamily: 'var(--paper-font-body1_-_font-family, "Segoe UI", sans-serif)'
    fontSize: "clamp(48px, 9vw, 96px)"
    fontWeight: 800
    lineHeight: 1.05
  body:
    fontFamily: 'var(--paper-font-body1_-_font-family, "Segoe UI", sans-serif)'
    fontSize: "16px"
    lineHeight: 1.5
  label:
    fontFamily: 'var(--paper-font-body1_-_font-family, "Segoe UI", sans-serif)'
    fontSize: "14px"
  coverage:
    fontFamily: 'var(--paper-font-body1_-_font-family, "Segoe UI", sans-serif)'
    fontSize: "13px"
    lineHeight: 1.5
rounded:
  control: "8px"
  teaser: "16px"
  story: "24px"
spacing:
  tight: "6px"
  small: "8px"
  compact: "12px"
  standard: "16px"
  section: "24px"
  coverage: "32px"
components:
  story-surface:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.cream}"
    rounded: "{rounded.story}"
    padding: "clamp(22px, 5vw, 56px)"
  story-ribbon:
    backgroundColor: "{colors.ribbon}"
    textColor: "{colors.ink}"
    rounded: "{rounded.story}"
    padding: "clamp(22px, 5vw, 56px)"
  story-gold:
    backgroundColor: "{colors.gold}"
    textColor: "{colors.ink}"
    rounded: "{rounded.story}"
    padding: "clamp(22px, 5vw, 56px)"
  story-button:
    backgroundColor: "var(--card-background-color, #fff)"
    textColor: "var(--primary-text-color, #14213d)"
    rounded: "{rounded.control}"
    padding: "11px 15px"
  toolbar-field:
    backgroundColor: "var(--card-background-color, #fff)"
    textColor: "var(--primary-text-color, #14213d)"
    rounded: "{rounded.control}"
    padding: "10px 12px"
  teaser:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.cream}"
    rounded: "{rounded.teaser}"
    padding: "24px"
---

# Design System: HA Wrapped

## Overview

**Creative North Star: "A house wrapped like a gift"**

The established brand describes a warm, slightly playful mark that stays quiet. The frontend
carries that character through solid story surfaces, heavy sans headings and large measured
values. This is a record of the implemented panel and card, subordinate to
[BRAND.md](brand/BRAND.md); it does not establish a new identity.

The story occupies one generous surface. The surrounding operating frame follows Home
Assistant's theme, including dark mode. Supporting controls are compact, familiar and explicit.
The built story inherits Home Assistant's body font variable with a Segoe UI fallback; other
frame text inherits the host. The brand's system sans remains the typography authority.

**Key Characteristics:**

- Solid ink, ribbon and gold story surfaces with strong foreground contrast.
- Heavy factual headlines and tabular figures, with visible evidence and coverage.
- Home Assistant themed controls and a responsive single-story layout.
- Flat surfaces, restrained rounding and explicit playback controls.

## Colors

The palette combines dark ink and warm cream with a coral ribbon, deeper knot and golden accent.
Frontmatter records the actual frontend custom-property values from `frontend/src/styles.ts`.

### Primary

- **Ribbon:** Introductory and closing story surfaces, always with ink text in this frontend.
- **Knot:** Story progress, checkbox accents and visible focus outlines.

### Secondary

- **Gold:** Archetype story surface and text selection background, paired with ink.

### Neutral

- **Ink:** Default factual story and teaser surface; text on ribbon and gold.
- **Cream:** Text on ink story surfaces.
- **Home Assistant theme:** The frame uses `--primary-background-color`, `--primary-text-color`,
  `--card-background-color`, `--divider-color` and `--error-color`, with local fallbacks.
  These roles belong to the host theme rather than a second Wrapped palette.

**The Frame and Story Rule.** Preserve fixed Wrapped story colors while allowing Home Assistant
to theme the surrounding frame and controls.

The brand also reserves sage for the chill badge and button. It is not a token in the current
story implementation, so it is not extracted into the frontmatter.

## Typography

**Display and body family:** The implemented story uses Home Assistant's body font variable
with Segoe UI and sans-serif fallbacks. The brand specifies a system sans stack, heavy headings
and semibold supporting text. The current body copy inherits weight; its frontmatter does not
invent a semibold declaration.

### Hierarchy

- **Headline:** The responsive heavy heading leads each story, with balanced wrapping and a
  maximum width of 18 characters. Use the frontmatter headline role.
- **Metric:** The largest heavy figures use tabular numerals and the frontmatter metric role.
  Units are semibold at 0.35em of that metric: at least 16.8px, and 33.6px at its desktop maximum.
- **Chart total:** A secondary heavy figure (36px) appears above monthly bars.
- **Body:** Supporting prose follows the frontmatter body role, limited to 60 characters per line.
- **Label:** Toolbar and position labels use the label role. Summary labels are also 14px.
- **Coverage:** Evidence notes use the coverage role, limited to 65 characters per line.
- **Chart labels:** Compact bar labels (11px) and SVG clock labels (12px) accompany an expandable
  table that exposes the exact values. These sizes are not body-copy defaults.

**The Measured Unit Rule.** Resolve relative unit sizes against their metric parent before
judging legibility; retain the implemented minimum rather than normalizing the em to 16px.

## Layout

The panel has a Home Assistant header and a centered main area capped at 920px, including its
horizontal padding. Main content uses 24px top padding, at least 16px on either side and at
least 36px below; safe-area insets can enlarge the side and bottom padding.

The toolbar wraps with a 16px gap. Story position precedes the story surface; navigation follows
with an 8px gap and wrapping. The surface uses fluid padding from the frontmatter and a minimum
height of 440px. Content can grow beyond that height. Headlines, values, charts and coverage
remain in normal document flow, with 32px above coverage.

At widths up to 480px, story corners use the teaser radius, the minimum story height becomes
400px, toolbar gaps become 12px and the motion control no longer pushes to the far edge.
Summary entries use two columns; the larger layout uses auto-fit columns with a 170px minimum.
Comparison values use two equal columns with a 24px gap. The card wrapper uses 16px padding
and renders the same teaser or story component.

## Elevation & Depth

The custom story, teaser and controls use no box shadows. Depth comes from solid surface
contrast, borders on controls and simple current-color dividers in rankings and summaries.
The outer dashboard `ha-card` remains a host component and may follow Home Assistant's
theme; this record does not replace its elevation rules.

## Shapes

Stories use broad, softly rounded rectangles. Teasers and narrow stories use the smaller
surface radius. Operating controls use the control radius and a thin theme-colored border.
The card editor independently uses 6px corners. Rankings and summary entries use flat rules,
without nested pill or card decoration. The archetype mark is an inline house outline.

## Components

### Buttons and fields

Story buttons have a minimum height of 44px and use host card and text colors. Their hover
border changes to current text color; keyboard focus has a 3px knot outline, offset by 3px.
Disabled story buttons have half opacity. Generation buttons share the same geometry with
11px by 16px padding; while busy they use a progress cursor. Toolbar fields and buttons use
the frontmatter toolbar-field padding and the same 44px minimum height.

Generation controls use the same native button treatment in the story, dashboard and status view.
An inline status message precedes fractional progress and Stop; the group wraps on narrow screens.
Saving, stopping, final publication and retry states stay next to the affected attempt. Disabled
administrator actions also use half opacity and the progress cursor.

### Story navigation

An announced current position and a native progress element precede the surface. Previous,
Play story/Pause and Next follow it; end controls disable at the corresponding boundary.
Playback advances every six seconds and stops at the final story. Keyboard arrows, tap and
horizontal swipe advance the story; holding pauses temporarily. Reduced motion disables
playback, including when the operating system preference is active. Navigation remains usable.
The personality card opens with a 1.3 s blurred teaser under a *…personality is…* kicker; a tap,
Enter or Space reveals it at once without advancing, and auto-advance and read aloud wait for the
reveal. The teaser also runs in autoplay, where it ends by itself. The closing summary card plays a
one-shot, 1.5 s burst of flat brand-colour confetti (`aria-hidden`, `pointer-events: none`, absolutely
positioned so nothing shifts), skipped in forced colors or a hidden tab. Reduced motion turns both
off. Share images and videos are drawn separately and never include them.

### Stories and teasers

The default fact surface is ink; intro/outro are ribbon; archetype is gold. Coverage and method
stay attached to facts. Loading, errors with retry, empty stories, absent chart data and insufficient
recorded data use direct text states. Generation progress and its disabled action remain explicit.
The teaser contains the recap scope, period and first available fact or an honest empty message.

### Charts, rankings and recap summary

Monthly bars, heat strips and the hour clock are generated from real fact rows. Bar height and
heat opacity encode values. The clock's leading-zero labels represent hours. A native details
control exposes the exact chart values in a table. Ranked rows use a bottom rule and tabular
values. Summary entries are flat, underlined buttons that jump to their referenced facts.

### Panel and dashboard frame

Scope and period selectors precede the story. Generation status is a separate admin view with
theme-colored fields and readable definition lists. The dashboard card offers teaser or inline
story mode and an Open Wrapped link; configuration uses native select and number/date fields.

### Documentation site

The [homepage](overrides/story.html) opens as a house wrapped like a gift. Scrolling unties the
ribbon, then sample recap cards stack over each other in the story's color worlds. Scroll position
drives everything through three CSS values: a card's arrival, its playback and how far the next card
covers it. Parts rise in turn, charts draw and the background shapes move at their own speed. The
personality teaser and closing confetti follow the player. Reduced motion and pages without script
get the finished cards in normal page order. Each guide's title uses the same world as its homepage tile.

## Do's and Don'ts

### Do:

- **Do** preserve the brand palette and system sans authority.
- **Do** keep coverage, method and exact chart values available with their facts.
- **Do** let the Home Assistant theme control the frame and operating controls.
- **Do** preserve keyboard focus, explicit navigation, reduced motion and wrapping controls.

### Don't:

- **Don't** introduce gradients or imitate another recap campaign's shapes or typography.
- **Don't** place cream body text on ribbon or gold; the current story uses ink on both.
- **Don't** replace measured facts with decorative chart data.
- **Don't** copy legacy teaser kicker styling into new story headings.
