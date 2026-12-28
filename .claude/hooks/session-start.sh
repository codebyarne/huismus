#!/usr/bin/env bash
#
# Draait bij de start van een Claude Code-sessie in de cloud, zodat de
# verify-poort daar meteen groen kán worden. Lokaal doet hij niets: daar
# volg je de commando's uit CLAUDE.md.

set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}"

# compilemessages (tests/conftest.py) heeft msgfmt nodig.
if ! command -v msgfmt >/dev/null; then
  apt-get install -y -qq gettext >/dev/null 2>&1 \
    || { apt-get update -qq && apt-get install -y -qq gettext >/dev/null; }
fi

uv sync --locked

# Past de Chromium van Playwright niet op deze container, dan die van de container.
chromium=$(./scripts/cloud-chromium.sh)
if [ -n "$chromium" ] && [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo "export HUISMUS_CHROMIUM_EXECUTABLE=$chromium" >> "$CLAUDE_ENV_FILE"
fi
