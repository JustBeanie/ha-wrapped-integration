#!/usr/bin/env bash
# Throwaway Home Assistant for trying HA Wrapped by hand. Run inside Linux/WSL with Docker.
#   tools/dev/throwaway-ha.sh up     start it, onboard it, add HA Wrapped (http://localhost:8123)
#   tools/dev/throwaway-ha.sh down   stop it and delete its config
# The generated test login goes to tools/dev/.dev-credentials (gitignored). Nothing here is real.
# On WSL the distro (and Docker) stops once no command is running: keep a shell open, or run
#   docker logs -f ha-wrapped-dev
# in a terminal while you use it.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
NAME=ha-wrapped-dev
IMAGE="${HA_IMAGE:-ghcr.io/home-assistant/home-assistant:stable}"
CONFIG="${HA_DEV_CONFIG:-$HOME/.cache/ha-wrapped-dev}"
URL=http://localhost:8123
CREDS="$HERE/.dev-credentials"

api() { curl -fsS -H "Content-Type: application/json" "$@"; }

up() {
  mkdir -p "$CONFIG/custom_components"
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  docker run -d --name "$NAME" -p 8123:8123 \
    -v "$CONFIG:/config" \
    -v "$REPO/custom_components/ha_wrapped:/config/custom_components/ha_wrapped:ro" \
    "$IMAGE" >/dev/null
  printf 'Waiting for Home Assistant'
  until curl -fsS "$URL/api/onboarding" >/dev/null 2>&1; do printf .; sleep 2; done; echo

  if [ ! -f "$CREDS" ]; then
    printf 'HA_USER=owner\nHA_PASS=%s\n' "$(head -c 18 /dev/urandom | base64 | tr -d '/+=')" > "$CREDS"
    chmod 600 "$CREDS"
  fi
  # shellcheck source=/dev/null
  . "$CREDS"

  if api "$URL/api/onboarding" | grep -q '"step":"user","done":false'; then
    code=$(api -X POST "$URL/api/onboarding/users" -d "{\"client_id\":\"$URL/\",\"name\":\"Dev Owner\",\"username\":\"$HA_USER\",\"password\":\"$HA_PASS\",\"language\":\"en\"}" \
      | python3 -c 'import json,sys; print(json.load(sys.stdin)["auth_code"])')
    token=$(curl -fsS -X POST "$URL/auth/token" -d "grant_type=authorization_code&code=$code&client_id=$URL/" \
      | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
    auth=(-H "Authorization: Bearer $token")
    api "${auth[@]}" -X POST "$URL/api/onboarding/core_config" -d '{}' >/dev/null
    api "${auth[@]}" -X POST "$URL/api/onboarding/analytics" -d '{}' >/dev/null
    api "${auth[@]}" -X POST "$URL/api/onboarding/integration" -d "{\"client_id\":\"$URL/\",\"redirect_uri\":\"$URL/?auth_callback=1\"}" >/dev/null
    flow=$(api "${auth[@]}" -X POST "$URL/api/config/config_entries/flow" -d '{"handler":"ha_wrapped"}' \
      | python3 -c 'import json,sys; print(json.load(sys.stdin)["flow_id"])')
    api "${auth[@]}" -X POST "$URL/api/config/config_entries/flow/$flow" -d '{}' >/dev/null
    echo "Onboarded and added HA Wrapped."
  fi
  echo "Open $URL and sign in with the login in $CREDS"
}

down() {
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  docker run --rm -v "$(dirname "$CONFIG"):/c" alpine rm -rf "/c/$(basename "$CONFIG")"
  rm -f "$CREDS"
  echo "Removed."
}

"${1:-up}"
