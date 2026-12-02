# HA Wrapped: milestones

Each milestone has an exit check and a matching [GitHub milestone](https://github.com/JustBeanie/ha-wrapped/milestones) with its issues. Nothing goes public before M7. The spec is in [SPEC.md](SPEC.md).

| | Milestone | Ships | Exit check |
|---|---|---|---|
| [M0](https://github.com/JustBeanie/ha-wrapped/milestone/1) | Data spike | Throwaway scripts, findings doc | Every source in SPEC §3 probed on a real instance; numbers recorded |
| [M1](https://github.com/JustBeanie/ha-wrapped/milestone/2) | App skeleton | Installable app, ingress, user identity, status page | Installs from this repo on a dev HA; shows "hello, <display name>" and admin status |
| [M2](https://github.com/JustBeanie/ha-wrapped/milestone/3) | Engine core + Home Wrapped (statistics only) | Providers S1/S5/S6, insight contract, 10 insights, ranker, JSON recap | A year recap from long-term statistics alone, reproducible run-to-run |
| [M3](https://github.com/JustBeanie/ha-wrapped/milestone/4) | Story player | Lit SPA, card types, theming, reduced motion | Home Wrapped readable end to end on desktop and the companion app |
| [M4](https://github.com/JustBeanie/ha-wrapped/milestone/5) | Detail + My Wrapped | States/events providers, attribution, SQL fast path, snapshotter, per-user recaps | Each user sees only their own recap; attribution checked by hand against the logbook |
| [M5](https://github.com/JustBeanie/ha-wrapped/milestone/6) | Scale + polish | Caching, chunking, progress over SSE, share PNGs with redaction, scheduling, notifications | Budget targets in SPEC §9 met on the 5 GB instance |
| [M6](https://github.com/JustBeanie/ha-wrapped/milestone/7) | LLM narration | AI Task / Ollama / OpenAI-compatible providers, redaction, preview, number validator | Invented-number fixtures rejected; toggling LLM off restores template copy |
| [M7](https://github.com/JustBeanie/ha-wrapped/milestone/8) | Public release | Docs, CI, images, repo goes public, decision on `ha-addons` | Release checklist below all ticked |

## M0: Data spike (decide before building)

- Confirm on Josh's instance and on a fresh default install (SQLite, 10-day retention):
  - which statistic ids exist and how far back (`recorder/list_statistic_ids`, first row per id);
  - whether `call_service` and Assist/intent events are recorded in the current version;
  - `context_user_id_bin` coverage: what share of state changes carries a user;
  - `created_at` on device/entity registry entries for older items (pre-2024 entries may be null);
  - time for `history_during_period` vs direct SQL to count a year of changes for 1,000 entities.
- Choose the minimum HA version and the supported recorder schema versions.
- Output: `docs/M0-FINDINGS.md` with the numbers, and edits to SPEC §3/§5 where reality differs.

## M1: App skeleton

- `ha_wrapped/` app folder: `config.yaml` (ingress, `homeassistant_api`, `hassio_api`,
  `homeassistant_config:ro` map), Dockerfile on HA's Python base, `build.yaml`, amd64 + aarch64.
- aiohttp server, ingress header auth, admin check via `config/auth/list`.
- WS client wrapper with reconnect and request batching.
- `repository.yaml` so the repo can be added as an app repository. While it's private, test by copying
  into the local `addons` share instead.
- CI: ruff, mypy, pytest, image build (no publish yet).

## M2: Engine core + Home Wrapped (statistics only)

- Provider interface and capability probe; S1 statistics, S5 registries, S6 energy prefs, S8 Supervisor.
- `Insight` contract, `Fact` model, coverage tracking.
- First 10 insights: energy totals, self-sufficiency, top consumer, hottest/coldest day, humidity
  range, CO₂ peak, devices added, integrations added, batteries replaced, backups taken.
- Ranker v1 (magnitude, coverage, diversity) and story assembly.
- Fixture DB generator (`tools/fixtures/`), golden-story tests.

## M3: Story player

- Lit + Vite SPA served by the backend; story player, progress bar, keyboard/touch.
- Card visual types from SPEC §8; HA theme variables; reduced-motion mode.
- Status page: coverage per source, skipped insights with reasons, regenerate.
- Check in the iOS/Android companion app webview.

## M4: Detail data + My Wrapped

- S3/S4 providers through the API, then the optional read-only SQL path with the schema gate.
- Attribution (user / automation / device) per SPEC §5.3.
- Snapshotter (§5.4) with backfill from whatever the recorder still holds.
- Person/zone, mobile-app, Assist, to-do providers.
- Per-user insights, archetypes, privacy options (`excluded_users`, opt-out, admin visibility).
- Remaining Home insights: activity, automation, presence, media, system.

## M5: Scale + polish

- Per-source/entity/month cache; bounded concurrency; per-month SQL chunks with time boxes.
- Background jobs with SSE progress; immutable, versioned recaps.
- Share PNGs with name redaction; summary grid.
- `auto_generate` schedule (1 Dec preview, 1 Jan final) and optional ready notifications.
- Measure and meet the SPEC §9 budgets on the large instance.

## M6: LLM narration

- Fact-sheet redaction and placeholder substitution; send preview.
- Providers: `ai_task.generate_data` first, then Ollama, then OpenAI-compatible.
- Structured output, number validator, per-card fallback, tone option.
- Tests with canned good and bad responses.

## M7: Public release checklist

- [x] Name: HA Wrapped (SPEC §13)
- [x] Licence: MIT, `LICENSE` added
- [ ] `DOCS.md` (app info tab), README with screenshots from a fixture home, not Josh's real data
- [ ] Privacy review: no names, coordinates, tokens or entity IDs in exports or logs
- [ ] Public links point at GitHub only; grep for `git.beanie.zip` before publishing
- [ ] Images published to GHCR for both arches; CHANGELOG for 1.0.0
- [ ] Git history checked for anything private before flipping visibility
- [ ] Repo made public; Forgejo copy switched to a plain pull mirror (no credential needed once public)
- [ ] Decide: stay a standalone app repository, or move into `JustBeanie/ha-addons`
