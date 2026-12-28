#!/usr/bin/env bash
#
# Welke Chromium de browsertests in een cloudsessie nodig hebben. Start die van
# Playwright zelf, dan zegt dit script niets en is er niets nodig. Anders het pad
# van de Chromium van de container, voor HUISMUS_CHROMIUM_EXECUTABLE
# (tests/e2e/conftest.py).
#
# De eigen gaat voor: die van de container is een volledige Chrome, en op diens
# pdf-pagina geeft Playwrights instelling zonder service worker een JavaScript-fout
# die geen gebruiker ziet (17 rode tests op 2026-12-28).

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

start='from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    p.chromium.launch().close()'

if ! uv run python -c "$start" >/dev/null 2>&1 && [ -x /opt/pw-browsers/chromium ]; then
  echo /opt/pw-browsers/chromium
fi
