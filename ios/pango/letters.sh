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
shasum -a 256 LiberationSans-*.ttf
shasum -a 256 -c - <<SUMS
4659bc0c58c5028dd488ec928d41d9265db43d9b669fc14ca8b0832daca7b144  LiberationSans-Regular.ttf
3973aa5054fb467dd5627245d3dc82e37bf16fe075756156a570455871351582  LiberationSans-Bold.ttf
830c5fa600505fb4c1a271b4271c53c44bae43f492b2a240d0e98a3a7a380121  LiberationSans-Italic.ttf
c80fa7f2ffa0e01d4d8dcd6a6d1e43eda665222d1b4db597dde1174c456006cf  LiberationSans-BoldItalic.ttf
SUMS
cp LiberationSans-Regular.ttf LiberationSans-Bold.ttf LiberationSans-Italic.ttf \
  LiberationSans-BoldItalic.ttf "$OUT/"
ls -la "$OUT"
