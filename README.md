<p align="center">
  <img src="brand/banner.svg" alt="HA Wrapped: your home's year, unwrapped" width="100%">
</p>

<p align="center">
  <a href="https://www.buymeacoffee.com/JustBeanie"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" width="180" align="middle"></a>
  <a href="https://github.com/JustBeanie/chill-foss/blob/main/CHILL.md"><img src="docs/chill-button.svg" alt="Keep it chill: the Low-Cortisol Project Standard" width="180" align="middle"></a>
</p>

<p align="center">
  <a href="https://github.com/JustBeanie/ha-wrapped-integration/releases"><img src="https://img.shields.io/github/v/release/JustBeanie/ha-wrapped-integration?style=flat-square&color=FFB627" alt="Latest release"></a>
  <a href="https://developers.home-assistant.io/docs/core/integration-quality-scale/"><img src="https://img.shields.io/badge/quality-platinum-8E9AAF?style=flat-square&logo=homeassistant&logoColor=white" alt="Quality scale target: Platinum"></a>
  <img src="https://img.shields.io/badge/HACS-custom-41BDF5?style=flat-square" alt="HACS: custom">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-14213D?style=flat-square" alt="License: MIT"></a>
  <a href="CHILL.md"><img src="https://img.shields.io/badge/cortisol-low-6B8F71?style=flat-square&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0iI2ZmZiIgZD0iTTQgMjFjLS42LTYgMi4yLTExLjYgOS0xNC41IDMtMS4zIDUuOC0xLjYgNy0xLjUuNCA0LjgtMS4yIDkuNi01IDEyLjQtMi43IDItNiAyLjYtOC42IDIuMUw0IDIxem0yLjItMi4zYzIuNi0zLjggNi02LjcgMTAuMy04LjgtNC42IDEuMy04LjQgNC4zLTEwLjMgOC44eiIvPjwvc3ZnPg%3D%3D" alt="cortisol: low"></a>
</p>

**HA Wrapped** is a year-in-review for your Home Assistant. It reads what your home has already
recorded and turns it into a short story you swipe through: one for the whole home, and one for
each person who lives there.

<p align="center">
  <img src="docs/images/panel-story.png" alt="The Wrapped sidebar panel on a dark theme, showing the card &quot;Recorded script starts&quot; with five ranked scripts and the line &quot;That's about 2,374 script runs a day since Oct 20.&quot;" width="720">
</p>
<p align="center">
  <img src="docs/images/story-intro.png" alt="The intro card: &quot;Your Home Wrapped&quot; on coral with a large outlined 2026" width="360">
  <img src="docs/images/story-energy.png" alt="Grid electricity imported: 2,153 kWh with a bar per month and &quot;About 22 kWh a day since Aug 29.&quot;" width="360">
</p>
<p align="center">
  <img src="docs/images/story-changes.png" alt="Recorded state changes: 14M, &quot;About 3.6 things changed every second since Oct 20.&quot;" width="360">
  <img src="docs/images/story-personality.png" alt="The personality card: Gadget Collector, with badges for Tireless Automator and Spotless Floors" width="360">
</p>
<p align="center">
  <img src="docs/images/phone-story.png" alt="The story on a phone" width="240">
  <img src="docs/images/dashboard-card.png" alt="The Wrapped dashboard card playing the story inline" width="300">
  <img src="docs/images/share-image.png" alt="A share image of the automation card with names hidden: Automation 1 to 5" width="240">
</p>
<p align="center"><sub>Screenshots are from the maintainer's own home's 2026 recap.</sub></p>

## What you'll get

- **Home Wrapped:** the big picture for the whole house. Energy used and made, the hottest and
  coldest days, the light you switched most, your hardest-working automation, new devices, and more.
- **My Wrapped:** a recap for each person. What you switched, when you're most active, days home
  and away, the rooms and places you spent time in, chores done. Only you can see yours.
- **Real numbers.** Every card is calculated straight from your data, so the same data always
  gives the same story.
- **Uses everything you have.** Long-term statistics, recorder history, the logbook, the Energy
  dashboard, people and zones, devices and integrations. Got years of statistics? It uses them.
  Fresh install? You still get a recap, and it gets richer every year.
- **Optional AI touch.** Pick one of your Home Assistant AI Task entities and it rewords the cards.
  No extra keys or accounts: it uses whatever AI you already set up, cloud or local. It only sees
  the facts you allow, and you can preview exactly what it will be sent.
- **Sidebar and dashboards.** Watch the full story from the **Wrapped** sidebar panel, or put a
  Wrapped card on any dashboard.
- **Seasonal recaps.** Automatic previews arrive on 1 December and final recaps on 1 January,
  using your home's timezone. Turn this off in the integration's options. Each person can opt in
  to a ready message on their own registered Companion app devices under **My Wrapped privacy**.
- **Fun to watch.** Every topic has its own colour, slides move, numbers count up, and cards add
  playful lines like "About 3.6 things changed every second". Your home even gets a personality:
  Night Shift, Tireless Automator, Couch Command Center and more, only when the data backs it up.
- **Shareable.** Save any card, or a grid of all of them, as an image that looks just like the
  story, with names hidden unless you choose to show them.
- **Wall-tablet ready.** The dashboard card can hide every button and autoplay on a loop.
- **Built to a high bar.** It's written to Home Assistant's Platinum integration quality level:
  fully typed, fully tested, translated, with diagnostics and repairs.

## How it works

1. Install **HA Wrapped** with HACS and restart Home Assistant. Until it appears in the HACS default
   list, add it as a custom repository first:
   [![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JustBeanie&repository=ha-wrapped-integration&category=integration)
2. Add the integration under **Settings → Devices & services**.
3. Open **Wrapped** in the sidebar, or add the Wrapped card to a dashboard. Each person sees their own recap.

It works on every kind of Home Assistant install: OS, Container, Core or Supervised. Everything
runs inside your Home Assistant. Recap facts stay local unless you choose an AI Task entity that
uses a cloud service, and then only the facts you've previewed. Optional ready notifications use
your Companion app's existing delivery setup and contain a generic message and a link to Wrapped.

## Privacy

- It **only reads** your Home Assistant data. It never changes your setup; it only keeps its own
  recaps and a small daily summary.
- Each person sees **only their own** recap. Admins can't read other people's unless you allow it.
- Leave out any person, room or entity you like.
- No tracking or extra accounts. Optional notifications use your existing Companion app delivery
  setup; they contain no recap facts, names or coordinates.
- Places show as zone names only, never coordinates.

## Roadmap

| Milestone | What it brings | Status |
|---|---|---|
| [M0 Data spike](https://github.com/JustBeanie/ha-wrapped-integration/milestone/1) | Check what data a real home actually has | Done |
| [M1 Integration skeleton](https://github.com/JustBeanie/ha-wrapped-integration/milestone/2) | An installable integration, sidebar panel and card that know who you are | Done |
| [M2 Home Wrapped](https://github.com/JustBeanie/ha-wrapped-integration/milestone/3) | The first recap, from long-term statistics | Done |
| [M3 Story player](https://github.com/JustBeanie/ha-wrapped-integration/milestone/4) | The swipeable story in the sidebar, on dashboards and on your phone | Done; Companion app check open |
| [M4 My Wrapped](https://github.com/JustBeanie/ha-wrapped-integration/milestone/5) | A recap for every person | Done |
| [M5 Polish](https://github.com/JustBeanie/ha-wrapped-integration/milestone/6) | Faster on big homes, share images, schedules | Done; performance budgets open |
| [M6 AI narration](https://github.com/JustBeanie/ha-wrapped-integration/milestone/7) | Optional reworded cards through AI Task | Done |
| [M7 Release](https://github.com/JustBeanie/ha-wrapped-integration/milestone/8) | 1.0 on HACS for everyone | 1.0 released; HACS default listing in review |
| [1.1 Video and media](https://github.com/JustBeanie/ha-wrapped-integration/milestone/9) | Export the story as a video, recaps in the Media panel, fixes from 1.0 | Next |

The full design is in the [spec](docs/SPEC.md).

## Help out

Ideas for recap cards are the most useful thing right now. Open an
[insight idea](https://github.com/JustBeanie/ha-wrapped-integration/issues/new?template=insight_idea.yml)
and tell us what you'd love to learn about your home's year. See [CONTRIBUTING](CONTRIBUTING.md)
for the rest. This project keeps it chill: read the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE). The logo and brand art live in [`brand/`](brand/BRAND.md).

HA Wrapped is a community project and isn't affiliated with or endorsed by Home Assistant or the
Open Home Foundation.
