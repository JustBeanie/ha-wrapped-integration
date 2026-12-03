# M3 story player review

Verdict: **ship at the two-fix scope**. The fresh finish reviewer found no material visual fixes.
The two persistence findings are resolved: `PRODUCT.md` now records repository-established
product facts and links to SPEC, MILESTONES and BRAND; the FORM contract now quotes the explicit
new-work section 3 exemption and explains the fixed incumbent panel/card composition.
This is the reviewer's disposition on those two fixes, not whole-surface approval. Real iOS
and Android companion-app checks remain pending user validation.

## Evidence and limits

- Review used the production Lit components and synthetic fixtures. The valid current captures
  are `.impeccable/review/desktop.png`, `desktop-intro.png`, `mobile.png` and `mobile-dark.png`.
  The dark capture includes the complete metric text.
- All 27 browser functional tests passed in local Edge, including responsive emulation.
  Browser emulation does not establish native companion-app compatibility.
- `brand/BRAND.md` remains authoritative. This work extends the existing panel/card; the local
  extension exemption and direction contract are recorded in `story-player.md`.
- There is no approved comp, concept seed or QUALITY BAR card for this local extension.
  No new shipping raster was introduced, so no asset provenance entry was needed.
- The Impeccable launcher was unavailable. Context and finish work used direct reference reads
  and a generic delegated reviewer instead of launcher-backed commands. Documentation used
  a separate generic delegated documenter, following the documenter reference contract.

## Anti-slop detector report

Verdict: **detector did not pass; measured false positive retained with explanation**.
The final JSON (`wrapped-m3-anti-slop-final.json` in the local temporary directory) records
`pass: false`, severity 1 and one gating hit in each of four source-derived snapshots
(`scan-clock`, `scan-energy`, `scan-monthly`, `scan-summary`). External stylesheet count is 0
for all four. This is not a claim of a clean automated scan.

| Guard | Hits | Action | Why |
| --- | --- | --- | --- |
| `type/tiny-body-text` (gating) | 1 per snapshot; 4 total | Retain source sizing; record measured false positive | Detector normalizes `.metric span { font-size: .35em }` against 16px. The actual parent is `clamp(48px, 9vw, 96px)`, so units are at least 16.8px and 33.6px at the desktop maximum. The CSS opt-out was not honored in the detector snapshot. |
| `type/single-font-page` (advisory) | 1 per snapshot; 4 total | Retain incumbent system sans | `brand/BRAND.md` explicitly specifies the system sans identity. Introducing a font pairing would replace an established brand decision. |
| `layout/numbered-section-markers` (advisory) | 10 in clock snapshot only | Retain the hour labels | The detected leading-zero values are real 00–23 hour data labels, not decorative section indices. |

The detector's automatic fix was exercised only on the nonshipping `scan-energy.html` snapshot.
It was not applied to source: the replacement would shrink actual metric units to 12px.
Legible source sizing remains intact. No additional detector findings are asserted here.

## Recorded system and non-canonized drift

`DESIGN.md` and `.impeccable/design.json` record actual story surfaces, themed controls, responsive
geometry, typography and states. The sidecar's synthesized tonal ramps are preview metadata,
not new shipping palette tokens. The existing system sans is an explicit brand requirement.
Legacy `.kicker` styling in `frontend/src/styles.ts` is not promoted into a reusable heading rule;
the current story does not use it. The source's inherited body weight is documented honestly
rather than falsely claiming it declares the brand's semibold supporting-copy weight.

---

# M4 privacy controls review

Verdict: **ship for the reviewed privacy UI**. The fresh generic finish reviewer returned five
review sections and found no material UI fixes. The requested behavior/persistence note is now
recorded in [privacy-controls.md](privacy-controls.md). This verdict covers issue #27's privacy
controls, states and live recap invalidation; it is not a final test result or an M4 completion
claim. Rollups, personal sources and insights remain separate pending M4 work.

## Evidence and bounded review

- Current, valid captures are `.impeccable/review/m4-privacy/desktop.png`, `mobile.png`,
  `error.png` and `opted-out.png`. The main thread opened these captures. This documentation
  pass read the implementation and evidence records without adding a browser capture round.
- Both permitted desktop/mobile capture rounds are complete. The material fix batch addressed
  light-theme empty-story contrast, privacy retry placement, duplicated administrator-exclusion
  copy and the native checkbox accent. No further UI polish was requested or performed here.
- `metrics.json` records desktop width (1280px) and mobile width (390px), each with matching
  scroll width; checkbox dimensions are (24px) square, consent label height is (44px), and
  explanation text is (16px). These are browser measurements, not real-device verification.
- iOS and Android companion-app checks remain unverified. The reviewer's packet did not contain
  a test execution report, so the visual verdict must not be read as functional test approval.
- This ordinary local extension inherits the story-player FORM exemption and existing brand.
  No new seed, world, approved comp, QUALITY BAR card or shipping raster was introduced.

## Privacy behavior and persistence

The native disclosure presents a caller-owned persistent opt-out separately from administrator
user/entity/area/glob exclusions. Administrator exclusions cannot be overridden by clearing the
personal preference. Saving is explicit; a failure stays beside the control with a retry action
and refreshes authoritative state. Opting out removes saved personal recaps; clearing the
preference enables future generation without resurrecting deleted recaps. Privacy notifications
invalidate loaded stories and eligibility across panel and card. Home Wrapped needs regeneration
after privacy changes. The extension brief records the exact state and accessibility contract.

## Anti-slop detector report

Verdict: **four snapshot targets passed**. `.impeccable/review/m4-privacy/anti-slop.json` records
`pass: true`, severity 0, zero gating/advisory findings and external stylesheet count 0 for each
of `desktop.html`, `mobile.html`, `error.html` and `opted-out.html`.

Initial missing-language flags belonged to the nonshipping snapshot wrappers. The actual
`frontend/preview.html` already declares `lang="en"`. The deterministic fixer added language,
text-wrapping and font-smoothing declarations only to those wrappers; it did not modify shipping
source or screenshots. The result is a clean scan of these four privacy snapshots, not a claim
that all repository surfaces were rescanned.

## Functional verification

- The final complete browser suite passes all 39 cases on the installed Edge desktop, iPhone
  and Android viewport projects. CI separately exercises Chromium and WebKit.
- All 112 backend tests pass on HA 2026.1.3 and HA 2026.10.4, with 98.59% coverage and 100%
  configuration-flow coverage. Two additional tests pass against isolated MariaDB 11.4 and
  PostgreSQL 17 servers. The statistics-only production-path regression is covered in the full suite.
- Ruff, formatting, strict typing and frontend build checks pass. All seven jobs in
  [CI run 47087579820](https://github.com/JustBeanie/ha-wrapped-integration/actions/runs/47087579820)
  passed on implementation commit `da5e812`, including 39 Chromium/WebKit browser cases.
  The main thread checked these execution results after the documenter handoff.

## Tooling and preserved system

The Impeccable launcher and its detector directory were unavailable. Direct project/reference
reads, generic reviewer/documenter adapters and the available anti-slop detector supplied the
finish workflow. This substitution is disclosed rather than presented as launcher-backed review.

`DESIGN.md` and `.impeccable/design.json` are unchanged: the existing token values, canonical
sections and system components remain authoritative. The privacy checkbox is a native local
control variant documented in its surface brief. The M3 review above is preserved verbatim.
Pre-existing legacy kicker styling, inherited body weight versus the brand's semibold prose,
and synthesized sidecar tonal ramps remain the previously recorded drift/limits; this pass
does not repair or canonize them.

---

# M4 personal sources and clock-time review

Verdict: **Resolved. Scoped disposition: ship this extension.** The fresh generic reviewer
initially requested visible home-timezone context for personal first/last-action metrics. The
material fix now displays that context in the story, recap summary and dashboard teaser, using
the authoritative fact period timezone. The reviewer's final disposition covers this personal
sources/clock-time extension; it does not establish completion of all M4 work or replace final
functional verification. The behavior contract is recorded in
[personal-recaps.md](personal-recaps.md).

## Evidence and capture accounting

- The valid evidence directory is `.impeccable/review/m4-personal/`. The documenter opened
  `desktop.png` (1280px), `mobile.png` (390px, dark theme), `error.png` (390px), `empty.png`
  (390px), `clock.png` (390px), `clock-summary.png` and `clock-teaser.png`.
- All three clock-time captures visibly show **07:30** and **Home time · UTC**. Source inspection
  confirms the shared context comes from `fact.period.timezone`, rather than an optional subline
  or a browser timezone assumption.
- Two initial batched capture attempts occurred: the first stopped on the immediate failed-save
  checkbox rollback issue; the second completed. One subsequent material-fix recapture round
  recorded the timezone correction. This documenter performed no additional browser capture.
- `metrics.json` records body text (16px), square checkboxes (24px), label height (44px), and
  viewport/scroll-width equality for desktop (1280px) and mobile/error/empty/clock (390px).
  These measurements and synthetic captures are browser evidence. Real native iOS and Android
  companion-app checks remain unverified.

## Behavior reviewed

Source selectors are persistent and caller-owned. Calendar/list selection and the household
manual-action comparison start off; owned person/phone sources follow Home Assistant mapping.
Only readable calendar/list candidates are offered, and the copy asks users to choose their own
sources. Scheduled starts do not claim attendance; retained dated completions do not use a
due-date proxy. Recap facts retain no event/task titles or coordinates. The manual comparison
requires all participating users' consent and publishes no other user's name or individual count.

Changes save immediately with a busy status and disabled edits. Failed saves restore the
accepted checkbox values, show an adjacent alert and offer a retry of the requested values.
Load failures have a separate loading retry; absent readable sources have truthful empty text.
Account/connection and revision guards reject stale source responses. Exclusion makes personal
sources unavailable. Successful saves explicitly request regeneration; privacy revision changes
invalidate cached content and publication based on stale consent. The extension brief records
the detailed failure, consent, persistence and regeneration contract.

## Anti-slop detector report

Verdict: **four source-control snapshot targets passed**. The available substitute detector's
`.impeccable/review/m4-personal/anti-slop.json` records `pass: true`, severity 0, zero gating and
advisory findings, and external stylesheet count 0 for `desktop.html`, `mobile.html`, `error.html`
and `empty.html`. These nonshipping source-control snapshots have bounded coverage.
`clock.html` does not contain the clock-time DOM and is not a clock scan. No automated clean-scan
claim is made for the clock story, summary, teaser or all repository surfaces. Those three
clock-time presentations were checked through their PNGs and shared production renderer source.

## Functional verification boundary

Implementation commit `9373684` passes all seven jobs in
[CI run 47097156873](https://github.com/JustBeanie/ha-wrapped-integration/actions/runs/47097156873).
Both HA 2026.1.3 and 2026.10.4 pass 135 backend tests with 97.94% coverage and 100% config-flow
coverage. Two real isolated MariaDB 11.4/PostgreSQL 17 fixture tests pass, including own-actor
counts, first/last timestamps and quarter-hour local-hour buckets. All 57 Chromium/WebKit
browser cases pass, including the timezone correction. Ruff, formatting, strict typing,
frontend build/bundle consistency, Hassfest and HACS checks pass. The documenter did not execute
these suites; the main thread verified the CI results. The PR remains a draft, and native-device
approval remains outside this record.

## Tooling, preserved system and checked files

The shipped Impeccable launcher and agent were unavailable. Direct reference reads and generic
reviewer/documenter adapters supplied the finish work, with the available anti-slop detector as
the scan substitute. This is disclosed as a fallback, not launcher-backed review. The ordinary
Operate extension inherits the explicit FORM exemption in `story-player.md`. No new visual
world, seed, approved comp, QUALITY BAR card or shipping raster was introduced.

`DESIGN.md` and `.impeccable/design.json` remain entirely unchanged. Previously recorded legacy
kicker styling, inherited body weight versus brand semibold prose, and synthesized preview tonal
ramps remain existing drift/limits; this pass does not repair or canonize them.

This documenter checked `PRODUCT.md`, `DESIGN.md`, `.impeccable/design.json`,
`docs/design/story-player.md`, `docs/design/privacy-controls.md`, the existing `docs/design/review.md`,
`frontend/src/sources.ts`, `frontend/src/panel.ts`, `frontend/src/visuals.ts`, `frontend/src/tile.ts`,
`custom_components/ha_wrapped/insights/personal.py`, and `docs/INSIGHTS.md`; it also read the
Impeccable `reference/document.md` contract. Evidence checked comprises the seven PNGs named
above, `metrics.json` and `anti-slop.json` in the personal evidence directory. The only writes
were the new `docs/design/personal-recaps.md` and this appended section. No outstanding scoped
documentation or material visual issue was found. Native companion checks, remaining M4 work
and real-instance measurements remain outside this extension's verdict.
