# Security policy

## Supported versions

Only the latest release gets fixes. There are no releases yet.

## Reporting a vulnerability

Please don't open a public issue. Report it privately through
[GitHub's security advisories](https://github.com/JustBeanie/ha-wrapped/security/advisories/new),
with what you found and how to reproduce it.

## What this app can reach

HA Wrapped reads your Home Assistant history, statistics and registries, and optionally the
recorder database read-only. It writes nothing back except an optional notification. It makes
no outbound connections except to an AI provider you configure.

In scope, for example:

- One user seeing another user's recap without permission
- Recap data, share images or AI requests leaking names, locations, tokens or entity IDs that
  should have been hidden
- Anything that lets the app change Home Assistant or the database
- The app's web interface being reachable without Home Assistant's sign-in
