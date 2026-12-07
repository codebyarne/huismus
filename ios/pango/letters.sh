#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# The letters of the PDF in the app for iPhone and iPad (issue #74, step 6f):
# Liberation Sans from the same Debian package as the Docker image
# (fonts-liberation 1:2.1.5-3, Dockerfile), so a PDF made on the phone is the
# PDF made at home. SIL Open Font License 1.1. Out: ios/pango/uit/letters/.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/uit/letters
DEB=fonts-liberation_2.1.5-3_all.deb
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

rm -rf "$OUT"
mkdir -p "$OUT"
curl -fsSL -o "$WORK/$DEB" "https://deb.debian.org/debian/pool/main/f/fonts-liberation/$DEB"
(cd "$WORK" && ar x "$DEB" && mkdir data && tar xf data.tar.* -C data)
cd "$WORK/data/usr/share/fonts/truetype/liberation"
shasum -a 256 -c - <<SUMS
bade59d822652f76e6941aa87b40a87c13d1cc70db98ededb5011127efafd1d3  LiberationSans-Regular.ttf
1b5f2da6f4cadce4c05b9ecebe3a6fcd374eb95ae443605e799f4c3287978939  LiberationSans-Bold.ttf
93ff5260834141b6f9d8f2b846d427f3a5dc492dbdce8ebdad406e38a38f34bb  LiberationSans-Italic.ttf
352e9dc2be89f210dbd3c0fd5dfaf97135de70e0beb5f22378601861462493a7  LiberationSans-BoldItalic.ttf
SUMS
cp LiberationSans-Regular.ttf LiberationSans-Bold.ttf LiberationSans-Italic.ttf \
  LiberationSans-BoldItalic.ttf "$OUT/"
ls -la "$OUT"
