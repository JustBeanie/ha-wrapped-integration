# HA Wrapped user guide

> **Status: early preview (M4/M5 in progress).** Home Wrapped computes and saves a recap using available data,
> then plays it in the panel or dashboard card. Choose a year, month or custom dates. Personal
> insights use owned presence/phone data, attributed actions and selected lists. Real companion-app
> validation is still tracked separately. See
> [MILESTONES.md](MILESTONES.md).

HA Wrapped turns your home's history into a year-in-review story. **Home Wrapped** covers the
whole house. **My Wrapped** covers one person's year. It runs entirely inside Home Assistant and
makes no network calls of its own.

## Requirements

- Home Assistant **2026.1** or newer, on any installation type (OS, Container, Core, Supervised).
- The recorder, which is on by default. SQLite, MariaDB and PostgreSQL all work.

## Installation

1. In HACS, add `https://github.com/JustBeanie/ha-wrapped-integration` as a custom repository of type
   **Integration**. This step goes away once it's in the HACS default list.
2. Download **HA Wrapped** and restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → HA Wrapped** and confirm. Setup asks
   no questions. It checks that the recorder is running.

A **Wrapped** item appears in the sidebar. You don't need to add a dashboard resource for the
card; the integration loads it for you.

To install by hand instead, copy `custom_components/ha_wrapped` into your config folder's
`custom_components` folder and restart.

## Removal

1. **Settings → Devices & services → HA Wrapped → ⋮ → Delete.** This removes the sidebar panel,
   the card loader, saved recap versions, images saved to Media and any repair issues straight
   away.
2. Remove any `custom:ha-wrapped-card` cards from your dashboards.
3. In HACS, remove the repository and restart. Or delete `custom_components/ha_wrapped` by hand.

## Configuration options

These are under **Settings → Devices & services → HA Wrapped → Configure**. Changes apply
immediately, with no reload.

| Option | Default | What it does |
|---|---|---|
| Who can see Home Wrapped | Administrators only | Set it to **Everyone** to let every user read Home Wrapped. Only admins can generate it either way |
| Admins can see other users' Wrapped | Off | Off means even admins see only their own My Wrapped |
| Leave these users out | none | These users get no My Wrapped. An automation can't generate one for them either |
| Leave these entities out | none | Exclude selected entities from statistics, history and related inventories |
| Leave these areas out | none | Exclude entities in these areas; an entity's own area overrides its device's area |
| Entity ID patterns to leave out | none | Match IDs with `*` and `?`, for example `sensor.phone_*` |
| Keep nightly rollups | On | Save completed days of activity and owned presence/phone activity beyond recorder retention. Off stops collection; existing saved history remains available |
| Generate seasonal recaps automatically | On | Create previews on 1 December and final recaps on 1 January at 00:10 in your home's timezone. Catches up after a restart or when turned on. Privacy exclusions still apply. Off stops queued automatic work |
| Generate a monthly Home Wrapped automatically | Off | On the 1st of each month at 00:10, make Home Wrapped for the month that just ended. See [Monthly recaps](#monthly-recaps) |
| Indoor temperature sensors | none | Select sensors measuring indoor air; current Home Assistant area assignments provide room names |
| Outdoor temperature sensors | none | Select sensors measuring outdoor air; a sensor can belong to only one placement list |
| AI Task entity for narration | none (off) | Optional. New recaps send a redacted fact sheet to this AI Task entity and keep an AI-written version beside the plain one. See [AI narration](#ai-narration) |
| Narration tone | Friendly | Friendly, Playful or Plain |
| Send names to the AI | Off | Off replaces device, room, calendar and list names with placeholders such as `<Light 1>`; entity IDs are never sent |

### AI narration

AI narration is off until you pick an AI Task entity. Any provider you have set up as an AI Task
works, cloud or local (for example Ollama); HA Wrapped holds no API keys and has no provider code.
Narration only rewrites wording. The plain story is always generated first and always kept.

- **What is sent:** one `ai_task.generate_data` call per recap. It holds the ranked insight cards'
  titles, values, units, top ranking rows and coverage, nothing else: no raw states, attributes,
  entity IDs or tokens. Unless **Send names to the AI** is on, names become placeholders such as
  `<Light 1>` or `<Subject>` and are put back after the answer arrives.
- **Preview:** **Generation status → AI send preview** shows the exact text the next regeneration
  of the selected recap sends, and how the last narration went.
- **Checks:** a card keeps its plain copy if the AI writes a number that is not in the facts, an
  unknown placeholder, or text over the length limit (80 characters for a headline, 160 for a
  subline). The intro and outro may not contain placeholders. A timeout (3 minutes), an error or a
  missing entity never fails the recap; it simply stays plain.
- **Switching:** stories with accepted AI copy show an **AI narration** checkbox in the **⋯ More
  options** menu. Clear it to read the plain copy and order.
- If the chosen entity is removed, a repair asks you to pick another one or clear the option.

Selected temperature placements produce separate indoor/outdoor extreme cards with high/low
rooms, sensors and home-local dates. Celsius, Fahrenheit and Kelvin readings are compared in °C.
The lists do not infer placement from names, and sensor moves during a past period are not
tracked. Outdoor sensors also give a **hottest day** card: the local day with the highest mean
outdoor temperature, with how many changes the home recorded that day. Without an outdoor
sensor that card is skipped; it never uses your location or a weather entity. Eligible
selections replace the mixed, unclassified temperature card. A placement
change invalidates cached recaps; regenerate the period to apply the new choices. Exclusions
still take priority, and selected entity IDs are redacted from diagnostics.

### Monthly recaps

Any month can be generated and played at any time: pick **Month** in the period menu, or call
`ha_wrapped.generate` with `month`. To get one without asking, turn on **Generate a monthly Home
Wrapped automatically**. On the 1st of each month at 00:10 in your home's timezone, HA Wrapped
makes Home Wrapped for the month that just ended. If Home Assistant was off at that moment, or
you turn the option on mid-month, it catches up on last month once; it doesn't go back further.
My Wrapped is not made monthly. Ready notifications, when turned on, cover these recaps too.

A month has less to go on than a year. Cards whose data is too thin for the month, such as
automation rankings that need at least a week of activity or sources that weren't recorded, are
left out of the story rather than shown with made-up numbers. Activity older than the recorder's
retention (10 days by default) comes from nightly rollups, so keep **Keep nightly rollups** on
for full monthly recaps.

## Your privacy preference

Open **Wrapped → My Wrapped privacy → Don’t generate mine** to opt out. This changes only your
own preference, persists through reloads, blocks personal generation and reads, and removes your
saved personal recap versions. Clearing the preference allows future generation; it does not
restore deleted recaps. An administrator's exclusion still applies after you clear your own.

Home recaps need regeneration after privacy changes. Open panels and dashboard cards clear their
cached stories when notified. A running job checks the current privacy policy before publishing.
If saving or cleanup fails, the panel refreshes the stored preference and offers a retry beside
the control; an opt-out already saved remains enforced while cleanup is retried.
Saved changes are acknowledged after storage verification. An interrupted privacy request finishes
its storage and deletion work before stopping, so caller cancellation cannot abandon cleanup.

Exclusions apply before facts are computed. Excluding a meter can make a composite energy total
unavailable. With user exclusions, historical statistics lacking current ownership metadata are
omitted except configured household energy meters; unresolved action actors are also omitted.
History-helper fallback cannot enforce actor exclusions, so its state counts are unavailable
while those exclusions apply. Source availability explains these omissions; each remaining fact
keeps its own coverage details.

Home Wrapped can show days when a tracked person was recorded home and hours when every tracked
person was recorded away at the same time. These are observations from mapped `person` entities,
not a count of guests or proof that a building was empty. Unknown states, missing history and
recording gaps cannot establish all-away. Excluding a person suppresses the shared away card.
Opting out erases that person's saved home-day evidence and invalidates shared away totals;
other people's positive home-day evidence remains available. Changing the tracked group or its
ownership also invalidates a previously saved group's shared away total.

## Sources for My Wrapped

Open **Wrapped → My Wrapped privacy → Sources for My Wrapped**. Person and mobile-app entities
use Home Assistant's user mapping. Unknown or other users' ownership is never assumed. Choose
only your own readable calendars and to-do lists; HA does not reliably expose their owner.
Every checkbox saves immediately. A failed save restores the previous selection and offers retry.
Selections persist through reloads; source or consent changes invalidate existing recaps, so
regenerate to use them. The controls are unavailable while your data is excluded or opted out.

My Wrapped can show retained home/away time, named zones, observed away stretches, your attributed
entity/room changes, typical first/latest action and busiest weekday. Phone steps and recognized
activity labels appear only when available and provably owned. Separate phones are not summed.
Unknown presence intervals do not count as away time. Coverage reflects retained observations;
it never turns a short history into a full year's estimate. No coordinates are retained in facts.

Calendars count **scheduled event starts**, without claiming attendance. To-do lists count
currently retained completed items with completion timestamps in the selected period. Due dates
are never completion dates; undated/deleted completions cannot be reconstructed. Event and task
titles are not saved in recap inputs or facts.

**Include my manual changes in the household comparison** is off by default. Your share appears
only when every identifiable participant has enabled it and attribution can be resolved. Other
users' names and individual counts are not shown. Clearing consent invalidates existing stories.
Assist command counts are unavailable in v1: retained recorder events provide no source and no
supported per-user pipeline hook was found.

## Nightly history

The same **Keep nightly rollups** option enables prospective device-removal observations and
Core-version tracking at startup. The first version is a baseline; later observed transitions
can include downgrades. Dates show when Wrapped observed a version, not its exact installation
time. Removals and versions before collection, during downtime or while disabled cannot be
reconstructed. Device names and attributes are not saved in this journal; current exclusions
and opt-outs still apply after a device is deleted.

Vacuum cleaning area appears when a cumulative area meter belongs to an eligible vacuum device.
Last-clean area readings are not added together. The total is cleaned area across passes, which
can cover the same floor repeatedly.

With **Keep nightly rollups** enabled, Wrapped saves each completed local day at 00:05. Once Home
Assistant has finished starting, Wrapped backfills the recorder history that still exists;
starting after downtime catches up on retained missed days. A day is replaced on retry, so running twice cannot double its counts. Yesterday is
refreshed for delayed recorder commits. Current-day data continues to use the recorder directly.

Saved daily counts include state changes by cause, attributed user actions, binary-like state
durations, automation/script starts and Home Assistant starts. Owned presence and recognized
phone activity are also reduced daily. Event/task titles, coordinates and raw context IDs are
not stored. Days live in separate files under Wrapped's own storage, so generating a recap
loads one day at a time. Normal HA backups include them, and removing the integration deletes them.

Facts can combine saved days with retained history. Each interval has one source: a saved day
or a recorder query, never both. Missing history, downtime and partial retention stay unknown;
rollups do not prove a complete year or attendance. Current permissions, ownership and exclusions
still apply before facts are computed, and an opt-out erases that user's saved daily reductions.
Changing the home's timezone does not reinterpret old local-hour buckets; retained history can
be backfilled in the new timezone, while incompatible saved days are omitted.

Turning collection off removes the nightly timer and cancels in-flight rollup work. It keeps
already saved history available for recaps. Diagnostic downloads and the admin status API report
the last saved day, current activity and a fixed error message if a retry is needed. A failed
write is retried at the next startup or nightly run.

## Who sees what

- Eligible users can see and generate **their own** My Wrapped unless excluded or opted out.
- Home Wrapped is for administrators unless you set it to **Everyone**.
- Nobody reads another person's My Wrapped unless **Admins can see other users' Wrapped** is on,
  and then only admins can.
- Images saved to Media follow the recap they were saved from: the Media panel shows each one
  only to people who may open that recap, and checks again every time a file is fetched.
- These checks run in Home Assistant for every request. Hiding a button in the UI is not what
  protects a recap.

## The dashboard card

```yaml
type: custom:ha-wrapped-card
scope: home   # home or me; user remains a supported alias for me
mode: teaser # teaser or story
controls: playback # story only: playback (default) or none
autoplay: false    # story only: play on load and loop
period:
  year: 2025
```

The card can show a teaser or play the story inline, and has a visual configuration editor.
Leaving `period` out uses the integration's default year. Add `month: 3` for March, or use
`start` and `end` dates for a custom period. Custom `end` is exclusive, so February 2025 uses
`start: '2025-02-01'` and `end: '2025-03-01'`. Custom periods are limited to 366 days.
The card shows nothing to a user who isn't allowed to see that recap.

In an inline story, `controls: playback` shows Previous, Play and Next with the ⋯ menu, which
also holds Open Wrapped.
`controls: none` hides every button, including the menu, so Share image and Regenerate recap are
only on the HA Wrapped page; tap, swipe and the arrow keys still move between cards.
`autoplay: true` starts playing when the card loads and loops back to the first card, which suits
a wall tablet. Reduced motion still stops automatic playback.
Playback waits while the browser tab is hidden or the card is scrolled off screen, and carries on
from the same card when it's back in view.

## Reading a story

Below the story are only the playback buttons: Previous, Play story (Pause while playing) and
Next. You can also use the arrow keys, a tap, or a horizontal swipe. Holding a story pauses
playback until release. Play story advances every six seconds, and the segmented bar along the
top fills as each card plays.

Everything else lives in the **⋯ More options** menu: Share image, Reduced motion, the AI
narration switch and Regenerate recap. If the recap was made by an older version of HA Wrapped,
the menu also says "New in this version: regenerate for the latest cards"; regenerating picks up
new card copy, fun lines and fixes. Reduced motion turns off automatic playback, slide
transitions, number count-ups and the drifting background, and it is on automatically when the
operating system asks for reduced motion.

**Read aloud** (also in ⋯ More options, off by default and remembered on this device) narrates
each card with your browser's built-in speech: the headline, the number and the playful line, or
the AI narration when that is shown. It follows the playback controls: Next, Previous, swipes and
arrow keys read the new card, Pause pauses the voice, and automatic playback waits for a card to
finish being read. A "Guess the number" card's number is only read once revealed. Nothing is sent
to Home Assistant or a TTS service. The option is hidden when the browser has no speech support
and in bare/autoplay cards.

Each topic has its own colour world (energy in gold, comfort in teal, activity in purple and so
on). Some cards add a playful line that restates their own number, such as "About 13 kWh a day",
and the personality card can show up to two runner-up traits as badges. Summary items jump back
to their source cards.

### Share images

Share image (in the ⋯ menu) opens a preview of the current card as a 1080 × 1350 PNG. Names are hidden by
default: headlines that would name a device, room, calendar or list are replaced by a generic
one, and ranked rows become "Light 1", "Room 2" and so on. Tick Show names to include them.
Summary grid switches to one image of every story card; tiles that share the grid's dark
background get a lighter surface and an edge so they still stand out. Images use your theme's
font when your browser has it, otherwise the system font. Download PNG saves the image; Share
appears where your browser or companion app can share files. The image is drawn on your device
and nothing is uploaded. Recaps generated before share images existed hide every insight
headline behind its category ("An energy insight") until you regenerate them.

### Story videos

**Export video** (in the ⋯ menu) records the whole story as a vertical 1080 × 1920 video,
three seconds a card, with each card rising in, its number counting up and its bars growing.
With Reduced motion on, cards cross-fade instead. Names are hidden unless you tick Show names;
changing it after recording asks for a new recording. The video is recorded on your device in
real time, so keep the tab open until it finishes (about a minute for a full story). Download
video saves it (WebM in Chrome, Edge and Firefox, MP4 in Safari), Share appears where your
browser can share files, and Save to Media keeps it under **Media → HA Wrapped** like an
image. The option is missing where the browser can't record a canvas.

### Saving to the Media panel

**Save to Media** in the share or video dialog keeps the image or video you see in the preview, names hidden or
shown as you chose, in Home Assistant. Find it under **Media → HA Wrapped**, in a folder per
recap ("Home Wrapped 2026", "My Wrapped 2026"), where you can view it or play it on a screen
or speaker display that shows images. Nothing is drawn on the server; only the file you save
is uploaded, to your own Home Assistant.

- The Media panel shows a saved image only to people who may open its recap. Home images follow
  the Home Wrapped visibility setting. Personal images are visible to their owner, and to admins
  only when **Admins can see other users' Wrapped** is on.
- Automations have no user behind them, so they can't browse or play saved images.
- Each recap keeps its latest 30 saved files; older ones are removed. Files are stored in
  `.storage/ha_wrapped/` and included in backups. Opting out deletes your personal images, and
  removing the integration deletes them all.

Each fact includes coverage. Charts offer a Chart values table for exact numbers and assistive
technology. The admin Generation status view shows progress, recorder support, coverage by source
and insight, skipped reasons, and a button to regenerate the selected period. AI send preview
explains that narration is currently off; no facts are sent.

## Native entities

HA Wrapped creates one service device named **HA Wrapped**, with five entities. All but
**Progress** are enabled by default because each provides a primary control or status function.
Home Assistant can rename, enable or disable them in the entity settings; the IDs below are the
initial English IDs.

| Entity | Function |
|---|---|
| `sensor.ha_wrapped_status` | Diagnostic status: `idle`, `generating`, `ready` or `error`. |
| `sensor.ha_wrapped_last_generated` | Diagnostic timestamp of the last successful generation. |
| `sensor.ha_wrapped_progress` | Diagnostic progress of the current generation, 0 to 100 %. Disabled by default. |
| `button.ha_wrapped_generate` | Generates Home Wrapped for the default year. Signed-in callers must be active administrators; automations can also press it. |
| `event.ha_wrapped_recap` | Emits `recap_ready` after a recap has been saved and verified. Its attributes include `scope` (`home` or `user`) and `period` (`start`, `end`, `timezone`). |

These push updates do not poll the recorder. Cancellation returns the status to `idle`; failures
show `error` and preserve the previous completion time. After a reload, status starts at `idle`
until a new or resumed job runs. The completion time survives reloads; old ready events are not
emitted again. Unloading makes the entities unavailable and removes their job listeners.

Entity states are shared operational metadata under HA's normal entity permissions. They contain
no owner IDs, source IDs, recap cards or error payloads. A personal completion reports only the
`user` scope and requested period; it does not identify whose recap completed. Use the authenticated
Wrapped panel to read a recap or view detailed administrator status. Automation consumers should
filter the event's scope and period; this shared event cannot target a named person's completion.

## Actions

### `ha_wrapped.generate`

Generates a recap. Only one runs at a time.

| Field | Required | Description |
|---|---|---|
| `scope` | yes | `home` or `user` |
| `year` | no | Defaults to this year in December, and to last year the rest of the year |
| `user_id` | no | For `scope: user`. Defaults to the user who runs the action. Automations must set it |
| `month` | no | Calendar month 1–12; leave empty for a year recap |
| `start` / `end` | no | Custom dates, with an inclusive start and exclusive end; at most 366 days; cannot be combined with `month` |

It returns the job (`scope`, `year`, `state`, `progress`, …) if you ask for a response.
Jobs also include an attempt ID and cancellation availability. The permission-checked WebSocket
stop API is documented in [GENERATION.md](GENERATION.md).

While generating, **Stop generation** appears beside the progress in the story, dashboard card
and administrator Generation status view. It stops that exact attempt and period. Your saved
recap stays visible and unchanged. **Saving stop request…** means Wrapped is recording the stop;
**Stopping generation** means current work is still finishing. Wait for **Generation stopped**
before starting another generation.

If the stop cannot be saved, use **Retry saving stop**, even if the worker has already stopped.
Until that retry succeeds, an interrupted request may still be recovered after a restart.
During final publication the control explains that stopping is unavailable; the saved result
then becomes ready. Reopening the story restores live job status, including resumed generation,
without requiring you to start another job.

```yaml
action: ha_wrapped.generate
data:
  scope: home
  year: 2026
```

The same permission rules apply when a person runs the action. Automations have no user behind
them, so they can generate any recap except for excluded users.

## How data is updated

Nothing polls. A recap is built only when someone presses the button, calls the action, or when
the seasonal or monthly schedule fires. A finished recap never changes. Generating again makes a
new version. Only the newest 3 versions of each recap are kept; older ones are deleted when a new
version is saved, so storage does not grow with every regeneration.

After an interrupted generation, requesting the same period can reuse completed historical
statistics reductions, including after a reload. A successful recap's next regeneration reads
statistics afresh. Privacy or source changes invalidate affected checkpoints; unfinished month
spans are always read again. Interrupted jobs resume after Home Assistant starts, provided the
original caller is still authorized and the period, privacy choices and sources remain eligible.
An explicitly stopped job stays stopped. If a stop reports a storage error, retry it; a durable
stop has not yet been confirmed. An already saved version is not generated again after restart.

## Use cases and examples

- **End-of-year moment:** a card on the family dashboard showing everyone their own My Wrapped
  in December.
- **Wall tablet:** a Home Wrapped card with **Who can see Home Wrapped** set to **Everyone**.
- **Automation:** generate Home Wrapped on 31 December at 20:00 so it's ready to show:

  ```yaml
  triggers:
    - trigger: time
      at: "20:00:00"
  conditions:
    - condition: template
      value_template: "{{ now().month == 12 and now().day == 31 }}"
  actions:
    - action: ha_wrapped.generate
      data:
        scope: home
  ```

## Supported devices

HA Wrapped does not talk to physical devices. It adds one service device, **HA Wrapped**, for
each config entry. That device holds five entities: **Status**, **Last generated**, **Progress**
(disabled by default), the **Generate** button and the **Recap** event. See
[Native entities](#native-entities).

Recaps read whatever the recorder holds for your existing entities, from any integration. Nothing
needs to be paired or set up for HA Wrapped itself.

## Supported functions

- Sidebar panel **Wrapped** for every user.
- Dashboard card `custom:ha-wrapped-card`.
- Action `ha_wrapped.generate`.
- Diagnostics download, with user ids redacted.
- A repair issue when the recorder's database schema hasn't been tested with this release.
- A repair issue if enabled daily roll-ups fall more than seven completed local days behind.
  A new installation gets seven completed days of grace. Only saved day contents in the current
  home timezone count as progress; the index alone does not. The warning clears after collection
  catches up, when roll-ups are disabled, or when the integration is removed.

## Known limitations

- **Recorded durations:** known recorder shutdown gaps are excluded. Verified recording hours
  are a lower bound on Home Assistant running time, not host uptime. A crashed recording session
  cannot prove its duration. Media source cards use recorded app/source labels, never titles.
  Automation cadence describes triggers, and does not establish successful completion.

- **Cards depend on your data.** Some visual types appear only when your home has the data that
  feeds them, and a young install covers only the history it has recorded.
- **AI narration rewrites wording only.** It can't add facts, and a card whose AI copy fails the
  checks keeps its plain wording. How good the wording is depends on the AI Task entity you pick;
  small local models fall back more often. Narration runs when a recap is generated, so changing
  the AI options takes effect on the next regeneration.
- **Companion apps:** automated browser checks cover responsive layouts and mobile interactions.
  Real iOS and Android companion-app checks remain open until recorded on those apps.
- **Available data controls the story.** Missing inputs are skipped with a reason. Inventory counts
  include only retained entries, and possible battery replacements are a heuristic. See
  [the insight catalogue](INSIGHTS.md) for calculations and limits.
- **Detail depends on retention.** Detailed history only goes back as far as the recorder keeps
  it, which is 10 days by default. Long-term statistics go back years. Nightly roll-ups (M4) fill
  the gap from the day you install.
- **Few actions carry a user.** Wall switches, sensors and automations don't record who caused a
  change, so My Wrapped leans on presence and phone data. See
  [M0-FINDINGS.md](M0-FINDINGS.md) §3.
- **Voice (Assist) commands** are not recorded by Home Assistant, so they can't appear yet.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Setup says the recorder isn't ready | Wait for Home Assistant to finish starting and try again. Setup retries on its own after a restart |
| A repair says the recorder version hasn't been tested | Update HA Wrapped. Until then, recaps still work from long-term statistics |
| No **Wrapped** item in the sidebar | Check the integration is loaded under Devices & services, then reload the browser |
| The card says it isn't set up | The integration isn't loaded. See the line above |
| "Another recap is being generated" | Only one runs at a time. Wait for it to finish |
| No **AI narration** checkbox in a story's ⋯ menu | Narration is off, or every card failed the checks. **Generation status → AI send preview** shows which, and what was sent |
| A repair says the AI Task entity is missing | Pick another AI Task entity in the options, or clear the field to turn narration off |

When you report a bug, attach the diagnostics download from **Settings → Devices & services → HA
Wrapped → ⋮ → Download diagnostics**. User and selected source IDs are redacted. The download
includes recorder compatibility, job duration, collection health, and capability/coverage summaries
from completed recaps already cached during this run. Coverage counts refer to the facts on those
recap cards; unknown coverage remains unknown. Downloading diagnostics does not query recorder or
load other saved years. It excludes card text, names, coordinates and source metadata. An empty
generation summary after restart means no recap is currently cached; it does not mean there is no
saved recap or historical data.
