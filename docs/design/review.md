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
