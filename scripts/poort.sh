#!/usr/bin/env bash
#
# De poort draaien zonder dubbel werk. Zo draai je hem zelf, en zo draait
# .claude/hooks/verify-gate.sh hem aan het eind van een beurt.
#
# scripts/verify.sh blijft de poort: groen is alleen wat dat hele script groen
# noemt. Dit script zet er drie dingen omheen:
#
# 1. Was precies deze inhoud al groen, dan draait hij niet nog eens. Een
#    commit verandert de inhoud niet, dus controleren en daarna committen kost
#    één keer de poort. Opnieuw toch: ./scripts/poort.sh --opnieuw
# 2. Eerst wat snel rood kan zijn: lint, typen, migraties en de tests die de
#    vorige keer faalden. Is dat rood, dan stopt hij daar.
# 3. De hele uitvoer gaat naar een logbestand; op het scherm komt alleen de
#    uitslag, en bij rood wat er mis is.
#
# ./scripts/poort.sh --snel draait alleen stap 2, plus de tests van de apps die
# deze branch wijzigt. Dat is geen groene poort, maar genoeg om te pushen: CI
# draait daarna de hele poort op vier machines naast elkaar.

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"

# In de cloud: de Chromium van de container (zie .claude/hooks/session-start.sh).
if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ] && [ -x /opt/pw-browsers/chromium ]; then
  export HUISMUS_CHROMIUM_EXECUTABLE="${HUISMUS_CHROMIUM_EXECUTABLE:-/opt/pw-browsers/chromium}"
fi

gitmap=$(git rev-parse --absolute-git-dir) || exit 1
groen="$gitmap/huismus-verify-groen"
log="$gitmap/huismus-poort.log"

# De inhoud van de werkboom als één code: wat git volgt, met wijzigingen en
# nieuwe bestanden erbij. Via een kopie van de index, zodat er niets gestaged
# wordt.
inhoud() {
  local index code
  index=$(mktemp) || return 1
  cp "$gitmap/index" "$index" \
    && GIT_INDEX_FILE="$index" git add -A \
    && code=$(GIT_INDEX_FILE="$index" git write-tree)
  local uitslag=$?
  rm -f "$index"
  [ $uitslag -eq 0 ] && echo "$code"
}

rood() {
  echo "POORT ROOD na $SECONDS s ($1). Hele uitvoer: $log"
  grep -E '^(FAILED|ERROR) |^  FOUT:' "$log" | sort -u | head -n 40
  echo "--- einde van de uitvoer"
  tail -n 60 "$log"
  exit 1
}

# Met een deel van de tests of eigen opties (CI) zegt groen niets over het geheel.
heel=1
if [ -n "${HUISMUS_SHARD:-}${PYTEST_ADDOPTS:-}" ]; then heel=0; fi

voor=$(inhoud)
if [ "${1:-}" != "--opnieuw" ] && [ "${1:-}" != "--snel" ] && [ $heel -eq 1 ] && [ -n "$voor" ] \
  && [ "$(cat "$groen" 2>/dev/null)" = "$voor" ]; then
  echo "POORT GROEN (deze inhoud was al groen, niet opnieuw gedraaid)"
  exit 0
fi

: > "$log"
snel() { "$@" >> "$log" 2>&1; }

snel uv run ruff check . || rood "ruff check"
snel uv run ruff format --check . || rood "ruff format"
snel uv run mypy || rood "mypy"
snel env SECRET_KEY=verify-only DEBUG=true uv run python manage.py makemigrations --check \
  || rood "ontbrekende migratie"

if [ -s .pytest_cache/v/cache/lastfailed ]; then
  snel uv run pytest -q -n auto --last-failed --last-failed-no-failures none
  # 5: geen van die tests bestaat nog.
  case $? in 0 | 5) ;; *) rood "tests die de vorige keer ook faalden" ;; esac
fi

if [ "${1:-}" = "--snel" ]; then
  # huismus/<app>/ hoort bij tests/<app>/; een gewijzigde test telt zelf mee.
  basis=$(git merge-base HEAD origin/main) || rood "origin/main ontbreekt: git fetch origin main"
  tests=$(
    {
      git diff --name-only --diff-filter=d "$basis"
      git ls-files --others --exclude-standard
    } | sed -nE -e 's#^huismus/([a-z_]+)/.*#tests/\1#p' -e '\#^tests/.*test_[^/]*\.py$#p' \
      | sort -u | while IFS= read -r pad; do [ -e "$pad" ] && echo "$pad"; done
  )
  if [ -n "$tests" ]; then
    # shellcheck disable=SC2086  # elk pad is een eigen argument, zonder spaties
    snel uv run pytest -q -n auto $tests || rood "tests van wat je wijzigde"
  fi
  echo "SNELLE CONTROLE GROEN na $SECONDS s, nog niet de poort. Getest: ${tests:-geen tests}"
  exit 0
fi

snel ./scripts/verify.sh || rood "scripts/verify.sh"

# Alleen onthouden als er tijdens het draaien niets veranderde.
if [ $heel -eq 1 ] && [ -n "$voor" ] && [ "$(inhoud)" = "$voor" ]; then
  echo "$voor" > "$groen"
fi
echo "POORT GROEN na $SECONDS s"
grep -E '^[0-9]+ passed|, [0-9]+ passed| passed' "$log" | tail -n 1
exit 0
