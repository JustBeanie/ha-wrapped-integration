# Changelog

All notable changes to HA Wrapped. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.3.3] - 2027-01-01

Monthly maintenance: updated dependencies.

### Changed

- Updated typescript-eslint 8.79.0.

## [1.3.2] - 2026-12-31

Monthly maintenance: updated build tools. Your recaps and settings work exactly as before.

### Changed

- The panel and card are rebuilt with Vite 8.4.6. Nothing in them looks or works differently.
- Dependency updates now arrive once a month, in a maintenance release like this one.

### Security

- Updated `minimatch`, used only while building HA Wrapped, to fix a slow-pattern flaw. It was
  never part of what you install.

## [1.3.1] - 2026-12-26

Changes how HA Wrapped is packaged. Your recaps and settings work exactly as before.

### Changed

- Each release now carries `ha_wrapped.zip`, and HACS installs that file. This lets GitHub count
  downloads, which the README shows. Nothing is collected from your Home Assistant.

## [1.3.0] - 2026-12-24

Gets New Year recaps through reliably: failed and hidden ones are made again on their own. More
cards are compared with last year, and full-year data ranks higher.

### Added

- A recap made before its period ended says so, and tells you when the final one is due.
- The personality and closing cards have their own **Share this card** button.
- **Generation status** shows why an automatic recap is missing.
- Gas, water, room and placed temperature, hottest day and step cards are compared with the same
  period a year earlier, when both years have at least 90% of their hours recorded.
- Cards show the year-earlier figure, including the energy comparison that was worked out but never
  shown. When there's no comparison, the card says why.

### Changed

- Cards built on a full year of data rank above ones that only saw a few weeks, and a card with a
  valid year-over-year comparison ranks a little higher.
- Automatic recaps that fail are tried again every night. A recap hidden by a privacy, source or
  ownership change is made again about a minute after the last change. One you stop stays stopped
  until Home Assistant restarts.
- Choosing calendars or to-do lists hides only your own recaps until they are made again, and a
  phone gaining or losing sensors no longer hides any.
- **Energy Saver** needs at least 28 days to compare and a drop of 1% or more in hourly use, so a
  leap day or rounding no longer earns it.
- Clearer wording on the home firsts and standby power cards.
- **Install docs:** HA Wrapped is in the HACS default list, so the README and user guide now say to
  search for it in HACS instead of adding a custom repository first. The roadmap no longer lists
  the default listing as open.

### Fixed

- One insight that can't be worked out, or a damaged observation file, no longer stops the whole
  recap.
- An upload that finishes after its owner opts out is refused, and an opt-out that can't erase one
  file still erases the rest and offers a retry.
- A saved day stays complete when the recorder has already purged part of it.
- December previews and other unfinished periods are compared with the same span a year earlier,
  so a partial year no longer looks like an energy saving.
- The hottest day no longer reports "0 changes at home" when that day has no activity history.
- The **30-Day Streak** badge needs 30 days in a row, **Half Self-Sufficient** needs 90% coverage,
  and **Backed Up** no longer claims one backup a month.
- Sensor errors such as -127 °C no longer show up as room temperature records.
- Stories keep advancing in busy homes, where Home Assistant updates several times a minute.
- Shared images and videos no longer include AI-written intro or outro text when names are hidden.
- Safari and iOS export videos as MP4 again.
- Arrow keys keep working after a card with a focused control changes.
- If a share or video dialog can't load after an update, Wrapped asks you to reload the page.
- **Open Wrapped** opens the recap shown on the card, and an open panel follows links and the back
  button.
- Pausing on the last autoplay card no longer jumps to the first, and a held or cancelled press no
  longer leaves playback in the wrong state.
- The panel and card refresh after Home Assistant restarts, and a card that fails to load offers
  Retry.

## [1.2.0] - 2026-12-18

Ready for the HACS default review: no blocking time-zone loads, a faster startup, new insights
and story touches, status details as their own sensors, and every module at 95 % test coverage
or more.

### Added

- Grid import, export and solar totals are compared with the same window last year when both
  years have at least 90% statistics coverage, so the **Energy Saver** personality can now be
  awarded. Without a full prior year the comparison is skipped with a reason (#120).
- **Home Wrapped:** three new cards. **Gatekeeper** ranks lock unlocks and garage-door
  openings, with the top lock and the top garage door shown separately. **Phantom load** shows
  the standby power floor: the quietest adjacent recorded hour of grid import, in watts.
  **Door left open** shows the longest single recorded open interval of a door or window,
  ending at recording gaps (#142).
- **Home Wrapped:** a **Weekend house** card compares average changes per observed weekend day
  with weekdays, and a **Weekend Warrior** home personality appears when weekends run at least
  1.3 times busier (#143).
- **My Wrapped:** Door Dash counts the times you came home, your busiest arrival hour and your
  fastest turnaround, from your own person's presence only (#144).
- **My Wrapped:** Checklist Champion counts to-dos completed on your selected lists and your
  longest streak of days with a completion, without titles (#144).
- **My Wrapped:** "Weekend you" shows your share of actions on weekends versus weekdays, using
  local dates and only days with recorded actions (#143).
- **Story:** achievements: deterministic milestone badges (such as 1,000 automation runs, a
  30-day automation streak or half self-sufficient on energy) shown as a badge row on the summary
  card. Each rule is listed in `docs/INSIGHTS.md` (#139).
- **Guess the number:** before the first headline number in the story, guess it with a slider,
  then reveal it to see how close you were, or skip. Keyboard-friendly, follows reduced motion,
  pauses playback while you guess, and never appears on wall-tablet or autoplay cards (#138).
- A `#card=<id>` link (for example `/wrapped#card=top`) opens the story at that card, so
  notifications and dashboard tiles can point at one card; an unknown id opens at card 1 (#119).

- **Story:** a short blurred *Your home's personality is…* teaser before the personality card (a tap,
  Enter or Space reveals it at once) and a one-shot confetti burst in the story colours on the closing
  summary; both are skipped with Reduced motion and left out of share images and videos (#128).
- **Read aloud:** an optional, off-by-default ⋯ More options toggle that narrates each card with the
  browser's own speech engine (no TTS entities or HA services), following next, previous, pause and
  auto-advance (#141).
- **Insights:** *Your home's firsts this year* dates the first device, integration and area added
  in the period (#124).
- **Insights:** *Updates installed* counts `update.*` entities turning off with a changed
  installed version, so skipped updates don't count. It reads retained recorder history only and
  skips with a reason outside the purge window (#126).
- **Lights-on hours by room:** a card ranking rooms by how long their lights were on, counting
  only recorded time and leaving out unassigned and excluded lights (#122).
- **Longest automation streak:** the most consecutive days an automation triggered at least once,
  shown once a streak reaches a week (#123).
- **Heating and cooling hours:** a new card adds up the time thermostats reported heating or
  cooling. Idle, off and unknown time doesn't count (#125).
- **Hottest day:** a new card finds the day with the highest mean outdoor temperature from your
  selected outdoor sensors, with how many changes your home recorded that day (#127).
- **Monthly recaps:** a new option, **Generate a monthly Home Wrapped automatically** (off by
  default), makes Home Wrapped for the previous month on the 1st of each month at 00:10 and
  catches up after a restart (#140).

### Changed

- Story playback pauses while the browser tab is hidden or the card is off screen, and resumes
  on the same card when it's visible again (#114).
- Frontend tests scan the panel, inline card, share dialog and video dialog with axe in light and
  dark themes, and fail on serious or critical violations (#115).
- **Skip reasons:** the status view now says why some insights were skipped, such as a configured
  grid import meter with no energy statistics, or no automation triggering on 7 days, instead of
  the generic "Insufficient matching data" (#121).
- **Entities:** the status sensor's `last_generated` and `progress` attributes are now separate
  diagnostic sensors: **Last generated** (a timestamp, kept across restarts) and **Progress**
  (percent, disabled by default). Automations reading the old attributes need updating.
- **Entities:** the ready-event entity is now named **Recap**; new installs get
  `event.ha_wrapped_recap`. Existing entity IDs are kept.
- The generate button now starts the job directly instead of calling its own action; permission
  checks and errors are unchanged.
- A failed setup no longer leaves the sidebar panel and card loader registered.
- Only the newest 3 versions of each recap are kept; regenerating no longer grows storage without
  limit (#110).

- **Faster loading:** the share and video dialogs and the card editor now load on first use instead
  of shipping in the main bundle, which drops from 145 kB to 117 kB (36.6 to 30.1 kB gzipped).
  `ha-wrapped.js` is now a small entry beside content-hashed chunk files (#136).
- **Skip reasons:** Gatekeeper, Phantom load, Door left open, Weekend house, Weekend you, Door Dash
  and Checklist Champion now say why they were skipped, such as several grid import meters, saved
  days from before unlocks or arrivals were tracked, or too few observed weekend days.

### Fixed

- **Faster rollup catch-up:** startup and nightly catch-up check the daily rollup index instead
  of loading every saved day's file, so large histories no longer slow each run. The first run
  after updating checks each existing day once (#109).
- Setup is faster: the panel bundle is hashed once per Home Assistant run, independent startup
  reads run together, and the live observation journal starts in the background instead of
  holding up setup (#108).
- The retained-history backfill for nightly rollups waits until Home Assistant has started,
  instead of querying the recorder while it is still busy booting (#107).
- A corrupt live observation index or year file pauses collection with a health error instead of
  failing setup; the rest of the integration loads normally (#111).
- A Wrapped card that Home Assistant moves between views or edit mode keeps getting live
  updates instead of going quiet until a reload (#135).
- Closing the story while a video export or share image is being made now stops the recording
  and frees its memory (#135).
- Screen readers hear each card's headline as the story moves on, the ⋯ menu moves focus into
  itself when opened, and count-up numbers stop at once if reduced motion turns on (#116).
- Time zones no longer load from disk on the event loop. Each recap now resolves its zone from
  Home Assistant's already-loaded default zone and passes the `tzinfo` object down, so building a
  recap, the nightly rollups and the season schedule never construct `ZoneInfo` from a name
  ([hacs/default#15625](https://github.com/hacs/default/pull/15625)).
- Saved media is no longer cached by the browser, so revoked access applies at once, and uploads
  without a length are capped while they are read.
- Unreadable recaps return a storage error over the WebSocket API instead of an unhandled one.
- Storage verification and per-user purges run off the event loop.

- The single-instance abort message now uses Home Assistant's current wording. A test now
  fails CI when `translations/en.json` drifts from `strings.json`.

- The Wrapped sidebar panel keeps getting live updates when Home Assistant detaches and
  reattaches it, instead of going quiet until a reload (#137).

- High contrast (forced colors) mode keeps story progress segments, chart bars, summary tiles,
  badges and focus rings visible, drawn with system colors and borders (#117).

## [1.1.0] - 2026-12-04

Story videos, recaps in the Media panel, and fixes found on real homes.

### Added

- **Story video:** Export video in the ⋯ menu records the whole story as a vertical
  1080 × 1920 clip with the story's motion, names hidden unless shown. Download it, share it, or
  save it to the Media panel (#89).
- **Save to Media:** the share dialog can save the image to Home Assistant's Media panel, under
  **Media → HA Wrapped**, in a folder per recap. Each saved image is shown only to people who
  may open its recap, and opting out or removing the integration deletes them (#90).

- Fun lines for the busiest and quietest day, days someone was home, temperature and humidity
  ranges, and personal cards (actions, days home and away, longest trip, steps, calendar). The
  busiest-hour line now says how many changes happened in that hour (#95).
- Recaps record the engine revision that made them. A recap made by an older version shows a
  quiet "New in this version: regenerate for the latest cards" note in the ⋯ menu (#94).

### Fixed

- Summary-grid share images lift tiles that share the grid's dark background with a lighter
  surface and an edge, and draw with the theme's font when the browser has it (#96).
- One TV seen through several integrations is ranked once, under its device name, with its
  largest value rather than a sum (#91).
- Device energy meters inside another meter (a PC behind a UPS) are subtracted from it, as the
  Energy dashboard does, so nothing is counted twice (#92).
- Personality strengths are log-scaled and capped, so one runaway count no longer decides the
  personality, and "Integrations added" no longer counts helpers or ignored discoveries (#93).

### Changed

- An inline story on a dashboard card shows only its controls underneath. "Open Wrapped" is in
  the ⋯ menu, and "Recap ready." no longer sits under the story.

## [1.0.0] - 2026-12-04

The first stable release. Requires Home Assistant 2026.1 or newer.

### Added

- Dashboard card options for inline stories: `controls: none` hides every button, and
  `autoplay: true` plays on load and loops. Both are in the visual editor.

### Fixed

- The quietest day ignores partly observed days, so today is never "your quietest day", and it
  reads like a date ("Your quietest day: Saturday, January 4").
- Statistics use the full friendly name ("Washing Machine Power", not "Power").
- Removed entities read as words ("Shelly gen2 mqtt discovery") instead of raw IDs.
- The CO₂ card's headline is "Your highest CO₂ level" instead of the sensor's name.
- Numbers on charts and rankings round like the headline number ("2,153 kWh", not "2,152.69").
- Most story cards share one height, so the playback buttons stay put.
- Previous and Next are visible on dark themes that don't set a secondary background.

### Changed

- Share images now match the story: the card's own colour world, glows and ring, the outlined
  year on the intro, fun lines, personality badges, and low and high values on comparisons.

## [0.6.0] - 2026-12-04

A second pre-release for testing on real installs: the fun pass and fixes found on a real home.
Install or update it as a custom repository in HACS. Requires Home Assistant 2026.1 or newer.

### Added

- Playful one-liners on story cards, such as "About 3 a minute, every minute since Oct 20."
  They restate the card's own number and never name a device, area or person.
- More personalities, scored by how strongly the data supports them, with up to two runner-up
  traits as badges: Tireless Automator, Couch Command Center, Spotless Floors, Data Firehose,
  Homebody House, Night Shift, Early Riser, Midday Rush, Early Bird and Explorer.
- A redesigned story: a colour world for each topic, slide transitions, count-up numbers,
  drifting backgrounds and a segmented progress bar. Reduced motion turns all of it off.

### Changed

- Story controls are playback only (Previous, Play, Next). Share image, Reduced motion, AI
  narration and Regenerate recap moved into a ⋯ More options menu, on the panel and the
  dashboard card.
- Rankings show friendly names instead of entity IDs, even from saved roll-ups.
- Numbers drop needless decimals ("213 starts", not "213.00 starts").
- Sensor glitches, such as a 21,293 ppm CO2 reading, no longer become records.
- "Automator" is now "Tireless Automator".

### Fixed

- A personal recap was cancelled, or hidden after it finished, when unrelated entities appeared
  in Home Assistant while it was generating.
- Unloading HA Wrapped no longer races the recorder shutdown (#78).

## [0.5.0] - 2026-12-04

A pre-release for testing on real installs. Install it as a custom repository in HACS.
Requires Home Assistant 2026.1 or newer (recorder schema 53).

### Added

- **Home Wrapped:** a year, month or custom-period recap of the whole home.
  - Sources: long-term statistics, recorder history and events, the Energy dashboard, registries, backups and the calendar.
  - Topics: energy, comfort, devices, automations, presence, media and system.
  - Every card states its coverage.
- **My Wrapped:** a recap for each person.
  - Topics: what they switched, when they are most active, presence, rooms and places, phone activity, calendars and to-dos.
  - It is presence-first, because few recorded actions carry a user.
  - Each person can opt out and choose which of their own sources to include.
- **Story player:**
  - a swipeable story in the **Wrapped** sidebar panel and in a dashboard card;
  - keyboard, touch and reduced-motion support;
  - a summary grid and an archetype card.
- **Share images:**
  - 1080×1350 PNGs of one card or a summary grid;
  - names hidden unless shown on purpose;
  - download or the native share sheet. Nothing is uploaded.
- **AI narration (optional):** rewording through any `ai_task` entity.
  - Off by default. HA Wrapped holds no API keys and has no provider code.
  - Only a redacted fact sheet is sent; you can preview exactly what is sent.
  - Guardrails per card: numbers must appear in the facts, names stay placeholders, and lengths are limited. Any failure falls back to the plain copy.
  - The story keeps both versions, and an AI/plain toggle switches between them.
- **Scale and reliability:**
  - completed months are checkpointed for every history source;
  - recorder reads are paced;
  - one job lane;
  - interrupted generation resumes after a restart;
  - every recap version is kept.
- **Seasonal recaps:** automatic previews on 1 December and finals on 1 January, plus opt-in ready notifications to each person's own Companion app devices.
- **Nightly roll-ups:** keep a daily summary beyond recorder retention, so the next year's recap is complete.
- **Privacy controls:** leave out users, entities, areas or ID patterns. Home Wrapped can be admin-only. Admins see only their own My Wrapped unless that is allowed.
- **Platinum quality scale:**
  - typed and translated throughout;
  - diagnostics with private IDs redacted;
  - repairs for an untested recorder schema, stale roll-ups and a removed AI Task entity;
  - a generate button, a status sensor and a `recap_ready` event;
  - the `ha_wrapped.generate` action.

[Unreleased]: https://github.com/JustBeanie/ha-wrapped-integration/compare/v1.3.3...HEAD
[1.3.3]: https://github.com/JustBeanie/ha-wrapped-integration/compare/v1.3.2...v1.3.3
[1.3.2]: https://github.com/JustBeanie/ha-wrapped-integration/compare/v1.3.1...v1.3.2
[1.3.1]: https://github.com/JustBeanie/ha-wrapped-integration/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/JustBeanie/ha-wrapped-integration/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/JustBeanie/ha-wrapped-integration/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/JustBeanie/ha-wrapped-integration/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/JustBeanie/ha-wrapped-integration/releases/tag/v1.0.0
[0.6.0]: https://github.com/JustBeanie/ha-wrapped-integration/releases/tag/v0.6.0
[0.5.0]: https://github.com/JustBeanie/ha-wrapped-integration/releases/tag/v0.5.0
