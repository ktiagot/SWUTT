#!/bin/sh
# Runs on nginx container start (/docker-entrypoint.d/). Writes the browser
# runtime config from environment variables; empty values keep the defaults
# from src/environments/environment.ts.
set -eu

json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}

cat > /usr/share/nginx/html/assets/env.js <<EOF
window.__env = {
  socketUrl: "$(json_escape "${SOCKET_URL:-}")",
  cardIdentifierUrl: "$(json_escape "${CARD_IDENTIFIER_URL:-}")",
  contactEmail: "$(json_escape "${CONTACT_EMAIL:-}")",
  discordUrl: "$(json_escape "${DISCORD_URL:-}")"
};
EOF
echo "runtime-env: wrote assets/env.js"
