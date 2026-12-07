#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Pango and what it stands on (GLib, HarfBuzz, FriBidi, FreeType, Fontconfig)
# for iOS, so WeasyPrint makes the PDFs in the app for iPhone and iPad
# (issue #74, step 6f; ios/README.md). Only on a Mac with Xcode; CI runs it in
# .github/workflows/ios.yml and keeps the result by the hash of ios/pango/.
#
#   ios/pango/bouw.sh iphonesimulator     # or iphoneos
#
# Out: ios/pango/uit/<sdk>/pangostack.so. All of it in one library: WeasyPrint
# opens pango, pangoft2, gobject, harfbuzz and fontconfig each by name, and in
# the app they all point at this one file (ios/src/huismus_ios/pdf.py). Named
# .so so Briefcase puts it in the app as a framework, as every binary module.
#
# Every source is fixed: Pango by its sha256 below, the others by the commit or
# sha256 in ios/pango/wraps/, which replace Pango's own (those follow main).
set -euo pipefail

SDK=${1:-iphonesimulator}
PANGO=1.56.4
PANGO_SHA256=17065e2fcc5f5a5bdbffc884c956bfc7c451a96e8c4fb2f8ad837c6413cb5a01
# The oldest iOS the app runs on: Python's own (Python.framework).
MIN=13.0
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HERE/werk/$SDK}
OUT=$HERE/uit/$SDK
SYSROOT=$(xcrun --sdk "$SDK" --show-sdk-path)
if [ "$SDK" = iphonesimulator ]; then
  TARGET=arm64-apple-ios$MIN-simulator SUBSYSTEM=ios-simulator
else
  TARGET=arm64-apple-ios$MIN SUBSYSTEM=ios
fi
rm -rf "$WORK" "$OUT"
mkdir -p "$WORK/pc" "$OUT"
cd "$WORK"

# Only expat comes from the iOS SDK (Meson's own wants sys/random.h, which iOS
# lacks); Meson builds all the rest.
cat > pc/expat.pc <<PC
Name: expat
Description: expat of the iOS SDK
Version: 2.6.0
Libs: -lexpat
Cflags:
PC
export PKG_CONFIG_LIBDIR=$WORK/pc PKG_CONFIG_PATH=

cat > cross.ini <<INI
[binaries]
c = ['clang', '-target', '$TARGET', '-isysroot', '$SYSROOT']
cpp = ['clang++', '-target', '$TARGET', '-isysroot', '$SYSROOT']
objc = ['clang', '-target', '$TARGET', '-isysroot', '$SYSROOT']
ar = 'ar'
strip = 'strip'
pkg-config = 'pkg-config'

[built-in options]
c_args = ['-fno-common']
default_library = 'static'

[properties]
needs_exe_wrapper = true
# GLib asks these by running a program, which a cross build cannot.
growing_stack = false
have_c99_vsnprintf = true
have_c99_snprintf = true
have_unix98_printf = true
va_val_copy = true
have_strlcpy = true
have_proc_self_cmdline = false

[host_machine]
system = 'darwin'
subsystem = '$SUBSYSTEM'
kernel = 'xnu'
cpu_family = 'aarch64'
cpu = 'arm64'
endian = 'little'
INI

curl -fsSL -o pango.tar.xz "https://download.gnome.org/sources/pango/${PANGO%.*}/pango-$PANGO.tar.xz"
echo "$PANGO_SHA256  pango.tar.xz" | shasum -a 256 -c -
tar xJf pango.tar.xz
SRC=$WORK/pango-$PANGO
rm -f "$SRC"/subprojects/*.wrap
cp "$HERE"/wraps/*.wrap "$SRC/subprojects/"
# iOS has no ApplicationServices: Pango without CoreText, with FreeType and
# Fontconfig only, as on Linux.
python3 - "$SRC/meson.build" <<'PY'
import sys

path = sys.argv[1]
text = open(path).read()
old = "has_core_text = false\nif host_system == 'darwin'"
assert old in text, "Pango's CoreText block moved"
open(path, "w").write(text.replace(old, "has_core_text = false\nif false"))
PY

# In this order: our wraps in, GLib downloaded, patched, then meson setup
# (which builds with what is there and downloads the rest).
# GLib checks macOS's Carbon and Cocoa with a compile, which an iOS SDK can
# pass without having what GLib then uses: off for iOS.
(cd "$SRC" && meson subprojects download glib > /dev/null)
python3 - "$SRC/subprojects/glib/meson.build" <<'PY'
import sys

path = sys.argv[1]
text = open(path).read()
for name in ("carbon", "cocoa"):
    old = f"glib_have_{name} = objcc.compiles("
    assert old in text, f"GLib's {name} check moved"
    text = text.replace(old, f"glib_have_{name} = false and objcc.compiles(")
open(path, "w").write(text)
PY

meson setup build "$SRC" --cross-file cross.ini --prefix "$WORK/prefix" \
  --buildtype release --wrap-mode=default \
  --force-fallback-for=glib,harfbuzz,fribidi,fontconfig,freetype2,libffi,pcre2,proxy-libintl \
  -Dintrospection=disabled -Dfontconfig=enabled -Dfreetype=enabled -Dcairo=disabled \
  -Dxft=disabled -Dlibthai=disabled -Dbuild-testsuite=false -Dbuild-examples=false \
  -Ddocumentation=false -Dman-pages=false \
  -Dglib:tests=false -Dglib:introspection=disabled -Dglib:nls=disabled \
  -Dglib:libmount=disabled -Dglib:selinux=disabled -Dglib:xattr=false \
  -Dglib:sysprof=disabled -Dglib:man-pages=disabled -Dglib:documentation=false \
  -Dglib:dtrace=disabled -Dglib:systemtap=disabled \
  -Dharfbuzz:tests=disabled -Dharfbuzz:docs=disabled -Dharfbuzz:cairo=disabled \
  -Dharfbuzz:coretext=disabled -Dharfbuzz:icu=disabled -Dharfbuzz:freetype=enabled \
  -Dharfbuzz:glib=enabled -Dharfbuzz:gobject=disabled -Dharfbuzz:introspection=disabled \
  -Dharfbuzz:utilities=disabled -Dharfbuzz:benchmark=disabled \
  -Dfribidi:docs=false -Dfribidi:tests=false -Dfribidi:bin=false \
  -Dfontconfig:tests=disabled -Dfontconfig:tools=disabled -Dfontconfig:doc=disabled \
  -Dfontconfig:cache-build=disabled -Dfontconfig:nls=disabled \
  -Dpcre2:jit=disabled -Dpcre2:grep=false -Dpcre2:test=false \
  -Dfreetype2:png=disabled -Dfreetype2:brotli=disabled -Dfreetype2:bzip2=disabled \
  -Dfreetype2:harfbuzz=disabled -Dfreetype2:zlib=enabled

# What was built, for the record: each git source at the commit of its wrap.
for wrap in "$HERE"/wraps/*.wrap; do
  directory=$(sed -n 's/^directory = //p' "$wrap")
  revision=$(sed -n 's/^revision = //p' "$wrap")
  if [ -n "$revision" ]; then
    head=$(git -C "$SRC/subprojects/$directory" rev-parse HEAD)
    [ "$head" = "$revision" ] || { echo "$directory is at $head, not $revision"; exit 1; }
    echo "bron: $directory $head"
  else
    echo "bron: $directory (sha256 in $(basename "$wrap"))"
  fi
done

# What GLib's checks find in the iOS SDK but its code can't use there: pipe2
# links but has no declaration for iOS; libproc.h passes the check but is not
# there for iOS when compiling.
for define in HAVE_PIPE2 HAVE_LIBPROC_H; do
  grep -q "$define" build/subprojects/glib/config.h || echo "GLib found no $define now"
done
sed -i '' -e '/HAVE_PIPE2/d' -e '/HAVE_LIBPROC_H/d' build/subprojects/glib/config.h
ninja -C build
meson install -C build --no-rebuild > /dev/null

# All in one library. HarfBuzz's own static libraries share objects, so of
# those only what WeasyPrint calls (and what that needs) goes in.
force=()
for lib in prefix/lib/*.a; do
  case $(basename "$lib") in
    libharfbuzz*) ;;
    *) force+=(-Wl,-force_load,"$lib") ;;
  esac
done
used=()
for sym in $(python3 - <<'PY'
import importlib.util
import pathlib
import re

folder = importlib.util.find_spec("weasyprint").submodule_search_locations[0]
text = (pathlib.Path(folder) / "text" / "ffi.py").read_text()
text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)  # not the comments
print("\n".join(sorted(set(re.findall(r"\b(hb_[a-z0-9_]+) *\(", text)))))
PY
); do used+=(-Wl,-u,_$sym); done
echo "HarfBuzz: ${#used[@]} functions of WeasyPrint"
clang -target "$TARGET" -isysroot "$SYSROOT" -dynamiclib -o "$OUT/pangostack.so" \
  -install_name @rpath/pangostack.so "${force[@]}" "${used[@]}" \
  prefix/lib/libharfbuzz-subset.a prefix/lib/libharfbuzz-vector.a prefix/lib/libharfbuzz.a \
  -lz -liconv -lresolv -lc++ -lexpat \
  -framework CoreFoundation -framework Foundation
strip -x "$OUT/pangostack.so"
ls -la "$OUT/pangostack.so"
# Each HarfBuzz function WeasyPrint calls, and a few of the others, must be in.
for sym in ${used[@]#-Wl,-u,} _pango_ft2_font_map_new _g_type_init _hb_face_create \
  _FcConfigGetCurrent _pango_fc_font_map_set_config; do
  if ! nm -gU "$OUT/pangostack.so" | grep " $sym\$" > /dev/null; then
    echo "missing: $sym"
    exit 1
  fi
done
