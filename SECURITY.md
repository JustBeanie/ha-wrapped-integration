# Security policy

## Supported versions

Only the latest release gets fixes. There are no releases yet.

## Reporting a vulnerability

Please don't open a public issue. Report it privately through
[GitHub's security advisories](https://github.com/JustBeanie/ha-wrapped-integration/security/advisories/new),
with what you found and how to reproduce it.

## What this integration can reach

HA Wrapped runs inside Home Assistant. It reads history, statistics and registries, including the
recorder database through Home Assistant's own read-only session. It writes only its own storage,
its own entities and optional notifications. It makes no network connections of its own; AI
requests go through the AI Task entity you choose.

In scope, for example:

- One user getting another user's recap, or a non-admin getting Home Wrapped, through the
  WebSocket API or the card
- Recaps, share images, diagnostics or AI requests leaking names, locations, tokens or entity IDs
  that should have been hidden
- Anything that lets the integration change your setup or write to the recorder
- Generation that can be triggered to block or crash Home Assistant
