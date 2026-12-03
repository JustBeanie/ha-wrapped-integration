# HA Wrapped user guide

> **Status: early preview (M4 in progress).** Home Wrapped computes and saves a recap using available data,
> then plays it in the panel or dashboard card. Choose a year, month or custom dates. Personal
> insights arrive in M4. Real companion-app validation is still tracked separately. See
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
   the card loader, saved recap versions and any repair issues straight away.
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

More options, such as automatic generation and AI narration, arrive with the
features they control.

## Your privacy preference

Open **Wrapped → My Wrapped privacy → Don’t generate mine** to opt out. This changes only your
own preference, persists through reloads, blocks personal generation and reads, and removes your
saved personal recap versions. Clearing the preference allows future generation; it does not
restore deleted recaps. An administrator's exclusion still applies after you clear your own.

Home recaps need regeneration after privacy changes. Open panels and dashboard cards clear their
cached stories when notified. A running job checks the current privacy policy before publishing.
If saving or cleanup fails, the panel refreshes the stored preference and offers a retry beside
the control; an opt-out already saved remains enforced while cleanup is retried.

Exclusions apply before facts are computed. Excluding a meter can make a composite energy total
unavailable. With user exclusions, historical statistics lacking current ownership metadata are
omitted except configured household energy meters; unresolved action actors are also omitted.
History-helper fallback cannot enforce actor exclusions, so its state counts are unavailable
while those exclusions apply. Source availability explains these omissions; each remaining fact
keeps its own coverage details.

## Who sees what

- Eligible users can see and generate **their own** My Wrapped unless excluded or opted out.
- Home Wrapped is for administrators unless you set it to **Everyone**.
- Nobody reads another person's My Wrapped unless **Admins can see other users' Wrapped** is on,
  and then only admins can.
- These checks run in Home Assistant for every request. Hiding a button in the UI is not what
  protects a recap.

## The dashboard card

```yaml
type: custom:ha-wrapped-card
scope: home   # home or me; user remains a supported alias for me
mode: teaser # teaser or story
period:
  year: 2025
```

The card can show a teaser or play the story inline, and has a visual configuration editor.
Leaving `period` out uses the integration's default year. Add `month: 3` for March, or use
`start` and `end` dates for a custom period. Custom `end` is exclusive, so February 2025 uses
`start: '2025-02-01'` and `end: '2025-03-01'`. Custom periods are limited to 366 days.
The card shows nothing to a user who isn't allowed to see that recap.

## Reading a story

Use Previous and Next, arrow keys, a tap, or a horizontal swipe. Holding a story pauses playback
until release. Play story starts optional six-second advancement; Pause stops it. Reduced motion
turns automatic playback off, including when the operating system requests reduced motion.
The progress rail shows your actual position. Summary items jump back to their source cards.

Each fact includes coverage. Charts offer a Chart values table for exact numbers and assistive
technology. The admin Generation status view shows progress, recorder support, coverage by source
and insight, skipped reasons, and a button to regenerate the selected period. AI send preview
explains that narration is currently off; no facts are sent.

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

```yaml
action: ha_wrapped.generate
data:
  scope: home
  year: 2026
```

The same permission rules apply when a person runs the action. Automations have no user behind
them, so they can generate any recap except for excluded users.

## How data is updated

Nothing polls. A recap is built only when someone presses the button, calls the action, or (in a
later release) when the schedule fires. A finished recap never changes. Generating again makes a
new version.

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

## Supported functions

- Sidebar panel **Wrapped** for every user.
- Dashboard card `custom:ha-wrapped-card`.
- Action `ha_wrapped.generate`.
- Diagnostics download, with user ids redacted.
- A repair issue when the recorder's database schema hasn't been tested with this release.

## Known limitations

- **Preview:** Home stories are available. Personal insights, detailed activity, and attribution
  arrive in M4. Some visual types therefore appear only when a later provider supplies their data.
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

When you report a bug, attach the diagnostics download from **Settings → Devices & services → HA
Wrapped → ⋮ → Download diagnostics**. User ids are already removed from it.
