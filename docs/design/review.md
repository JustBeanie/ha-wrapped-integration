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
