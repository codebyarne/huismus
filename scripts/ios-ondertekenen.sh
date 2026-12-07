#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Zet het ondertekenen van de app voor iPhone en iPad klaar (issue #74, stap 6d),
# één keer, op een Mac, met je Apple Developer-account. Het script:
#   1. laat je de app bij Apple aanmelden (bundle-id en App Store Connect);
#   2. maakt een sleutel en een aanvraag voor een Apple Distribution-certificaat;
#   3. laat je een provisioning profile voor de App Store ophalen;
#   4. zet alles in GitHub, waar .github/workflows/ios.yml (TestFlight) het gebruikt.
# De sleutels komen niet op het scherm en blijven niet op deze Mac achter.
# De API-sleutel voor het uploaden is die van de Mac-app (scripts/mac-ondertekenen.sh).
#
# Gebruik: ./scripts/ios-ondertekenen.sh [bundle-id]   (nodig: gh, ingelogd)
set -euo pipefail

REPO=codebyarne/huismus
DOWNLOADS="$HOME/Downloads"
openssl=/usr/bin/openssl  # LibreSSL: maakt een .p12 die macOS kan inlezen
bundle=${1:-nl.mijnhuismus.huismus}

if ! gh auth status >/dev/null 2>&1; then
    echo "Log eerst in bij GitHub: gh auth login" >&2
    exit 1
fi

work=$(mktemp -d)
chmod 700 "$work"
request="" certificate="" profile=""
# Also when it stops early: the key, and the request, certificate and profile in Downloads.
trap 'rm -rf "$work"; rm -f "$request" "$certificate" "$profile"' EXIT
# A download counts when it is newer than this file: the start of the script.
touch "$work/start"

newest() {
    find "$DOWNLOADS" -maxdepth 1 -name "$1" -newer "$work/start" -print0 \
        | xargs -0 ls -t 2>/dev/null | head -n 1
}

wait_for() {
    local pattern=$1 file
    while true; do
        read -r -p "Druk op Enter als het bestand in Downloads staat. "
        file=$(newest "$pattern")
        if [ -n "$file" ]; then
            echo "$file"
            return
        fi
        echo "Geen nieuw bestand $pattern in $DOWNLOADS gevonden. Probeer het nog eens." >&2
    done
}

echo
echo "Stap 1 van 4: de app bij Apple aanmelden ($bundle)"
cat <<EOF
In je browser opent Apple de pagina voor een nieuwe identifier.
  - Kies "App IDs", dan "App", en klik op Continue.
  - Description: Huismus. Bundle ID: Explicit, $bundle
  - Vink niets extra aan en klik op Continue en Register.
EOF
open "https://developer.apple.com/account/resources/identifiers/add/bundleId"
read -r -p "Druk op Enter als de identifier er staat. "
cat <<EOF
Nu opent App Store Connect.
  - Klik op + en dan op New App.
  - Platform: iOS. Name: Huismus. Primary Language: Dutch.
  - Bundle ID: $bundle. SKU: huismus-ios. User Access: Full Access.
  - Klik op Create. Verder hoef je er nu niets in te vullen.
EOF
open "https://appstoreconnect.apple.com/apps"
read -r -p "Druk op Enter als de app er staat. "

echo
echo "Stap 2 van 4: het certificaat"
request="$DOWNLOADS/Huismus-iOS.certSigningRequest"
"$openssl" req -new -newkey rsa:2048 -nodes -keyout "$work/key.pem" \
    -subj "/CN=Huismus iOS Distribution/C=NL" -out "$request" 2>/dev/null
cat <<EOF
In je browser opent Apple de pagina voor een nieuw certificaat.
  - Kies "Apple Distribution" en klik op Continue.
  - Kies bij "Choose File" het bestand Huismus-iOS.certSigningRequest in Downloads.
  - Klik op Continue en dan op Download.
EOF
open "https://developer.apple.com/account/resources/certificates/add"
certificate=$(wait_for "distribution*.cer" 2>/dev/tty)

"$openssl" x509 -inform DER -in "$certificate" -out "$work/certificate.pem"
if [ "$("$openssl" x509 -noout -modulus -in "$work/certificate.pem")" != \
    "$("$openssl" rsa -noout -modulus -in "$work/key.pem" 2>/dev/null)" ]; then
    echo "Dit certificaat hoort niet bij de aanvraag van zojuist. Draai het script opnieuw." >&2
    exit 1
fi
team=$("$openssl" x509 -noout -subject -in "$work/certificate.pem" | sed -n 's/.*OU *= *\([A-Z0-9]\{10\}\).*/\1/p')
if [ -z "$team" ]; then
    echo "Geen Team ID in het certificaat gevonden. Draai het script opnieuw." >&2
    exit 1
fi
password=$("$openssl" rand -hex 24)
P12_PASSWORD=$password "$openssl" pkcs12 -export -inkey "$work/key.pem" -in "$work/certificate.pem" \
    -out "$work/certificate.p12" -passout env:P12_PASSWORD

echo
echo "Stap 3 van 4: het provisioning profile"
cat <<EOF
In je browser opent Apple de pagina voor een nieuw profile.
  - Kies bij Distribution "App Store Connect" en klik op Continue.
  - Kies de App ID $bundle en klik op Continue.
  - Kies het certificaat van zojuist (Apple Distribution, met de datum van vandaag).
  - Provisioning Profile Name: Huismus App Store. Klik op Generate en dan op Download.
EOF
open "https://developer.apple.com/account/resources/profiles/add"
profile=$(wait_for "*.mobileprovision" 2>/dev/tty)
security cms -D -i "$profile" > "$work/profile.plist"
if [ "$(plutil -extract Entitlements.application-identifier raw "$work/profile.plist")" != "$team.$bundle" ]; then
    echo "Dit profile hoort niet bij $bundle. Draai het script opnieuw." >&2
    exit 1
fi

echo
echo "Stap 4 van 4: naar GitHub"
base64 -i "$work/certificate.p12" | gh secret set IOS_CERTIFICATE --repo "$REPO"
printf %s "$password" | gh secret set IOS_CERTIFICATE_PASSWORD --repo "$REPO"
base64 -i "$profile" | gh secret set IOS_PROFILE --repo "$REPO"
gh variable set IOS_BUNDLE_ID --repo "$REPO" --body "$bundle"
gh variable set IOS_TEAM_ID --repo "$REPO" --body "$team"

cat <<EOF

Klaar. Start in GitHub bij Actions › iOS › Run workflow een build met
"Naar TestFlight" aangevinkt. Na een kwartier staat hij in de app TestFlight
op je iPhone; Apple vraagt in App Store Connect eenmalig naar versleuteling.
De sleutels staan alleen nog in GitHub. Raak je ze kwijt, draai dit script
dan opnieuw.
EOF
