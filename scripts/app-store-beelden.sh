#!/usr/bin/env bash
#
# Maak de beelden voor de App Store en de marketingplaatjes opnieuw
# (docs/site/app/; HUISMUS_SCHERMEN=<map> bewaart ook de kale schermen): echte schermen van de app voor iPhone en iPad, op
# nepdata, in een toestelrand met een korte kop erboven. Nederlands en
# Engels. Draai dit als een scherm in de app er anders uit is gaan zien,
# kijk de beelden na, en commit ze. Duurt een paar minuten.
#
#   ./scripts/app-store-beelden.sh
#
# Alles draait in een tijdelijke map, los van data/ (scripts/app_store_beelden.py).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
# Zonder gecompileerde vertalingen is de Engelse app Nederlands.
uv run python manage.py compilemessages --ignore=.venv > /dev/null
uv run python scripts/app_store_beelden.py docs/site/app
