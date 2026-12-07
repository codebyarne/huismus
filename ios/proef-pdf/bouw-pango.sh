#!/usr/bin/env bash
# Proef 6f (#74): Pango en wat eronder ligt (GLib, HarfBuzz, FriBidi, FreeType,
# Fontconfig) voor iOS, statisch gebouwd met Meson en samen in één dylib, zodat
# WeasyPrint ze op iOS vindt. Alleen op een Mac met Xcode.
#
#   ios/proef-pdf/bouw-pango.sh iphonesimulator   # of iphoneos
#
# Uit: ios/proef-pdf/uit/<sdk>/pangostack.so (de naam .so zodat Briefcase hem
# als framework in de app zet, zoals elke binaire module).
set -euo pipefail

SDK=${1:-iphonesimulator}
PANGO=1.56.4
MIN=13.0
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HERE/werk/$SDK}
OUT=$HERE/uit/$SDK
SYSROOT=$(xcrun --sdk "$SDK" --show-sdk-path)
if [ "$SDK" = iphonesimulator ]; then TARGET=arm64-apple-ios$MIN-simulator; else TARGET=arm64-apple-ios$MIN; fi
mkdir -p "$WORK" "$OUT"
cd "$WORK"

# Alleen expat komt uit de SDK van iOS (die van Meson wil sys/random.h, dat iOS
# niet heeft); al het andere bouwt Meson zelf.
mkdir -p pc
cat > pc/expat.pc <<PC
Name: expat
Description: expat uit de SDK van iOS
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
# GLib asks these by running a program; that cannot when cross-compiling.
growing_stack = false
have_c99_vsnprintf = true
have_c99_snprintf = true
have_unix98_printf = true
va_val_copy = true
have_strlcpy = true
have_proc_self_cmdline = false

[host_machine]
system = 'darwin'
subsystem = '$( [ "$SDK" = iphonesimulator ] && echo ios-simulator || echo ios )'
kernel = 'xnu'
cpu_family = 'aarch64'
cpu = 'arm64'
endian = 'little'
INI

if [ ! -d pango-$PANGO ]; then
  curl -fsSL "https://download.gnome.org/sources/pango/${PANGO%.*}/pango-$PANGO.tar.xz" | tar xJ
fi
# iOS heeft geen ApplicationServices: Pango zonder CoreText, alleen FreeType en
# Fontconfig (zoals op Linux).
python3 - "pango-$PANGO/meson.build" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
s = s.replace("has_core_text = false\nif host_system == 'darwin'", "has_core_text = false\nif false")
open(p, "w").write(s)
PY
# GLib op een vaste versie, niet op main.
sed -i '' 's/^revision = main/revision = 2.86.0/' pango-$PANGO/subprojects/glib.wrap
ls pango-$PANGO/subprojects
(cd pango-$PANGO && for w in glib harfbuzz fribidi fontconfig freetype2 libffi pcre2 proxy-libintl; do [ -e subprojects/$w.wrap ] || meson wrap install $w || true; done)
ls pango-$PANGO/subprojects

rm -rf build prefix
meson setup build pango-$PANGO --cross-file cross.ini --prefix "$WORK/prefix" \
  --buildtype release --wrap-mode=default \
  --force-fallback-for=glib,harfbuzz,fribidi,fontconfig,freetype2,libffi,pcre2,proxy-libintl \
  -Dintrospection=disabled -Dfontconfig=enabled -Dfreetype=enabled -Dcairo=disabled \
  -Dxft=disabled -Dlibthai=disabled -Dbuild-testsuite=false -Dbuild-examples=false \
  -Ddocumentation=false -Dman-pages=false \
  -Dglib:tests=false -Dglib:introspection=disabled -Dglib:nls=disabled \
  -Dglib:libmount=disabled -Dglib:selinux=disabled -Dglib:xattr=false \
  -Dglib:sysprof=disabled -Dglib:man-pages=disabled -Dglib:documentation=false \
  -Dharfbuzz:tests=disabled -Dharfbuzz:docs=disabled -Dharfbuzz:cairo=disabled \
  -Dharfbuzz:coretext=disabled -Dharfbuzz:icu=disabled -Dharfbuzz:freetype=enabled \
  -Dharfbuzz:glib=enabled -Dharfbuzz:gobject=disabled -Dharfbuzz:introspection=disabled \
  -Dharfbuzz:utilities=disabled -Dharfbuzz:benchmark=disabled \
  -Dfribidi:docs=false -Dfribidi:tests=false -Dfribidi:bin=false \
  -Dfontconfig:tests=disabled -Dfontconfig:tools=disabled -Dfontconfig:doc=disabled \
  -Dfontconfig:cache-build=disabled -Dfontconfig:nls=disabled \
  -Dpcre2:jit=disabled -Dpcre2:grep=false -Dpcre2:test=false \
  -Dfreetype2:png=disabled -Dfreetype2:brotli=disabled -Dfreetype2:bzip2=disabled \
  -Dfreetype2:harfbuzz=disabled -Dfreetype2:zlib=enabled \
  2>&1 | tail -80
# De SDK van iOS kent pipe2 bij het linken, maar niet in de headers voor
# iOS; Meson denkt dan dat hij er is.
sed -i '' '/HAVE_PIPE2/d' build/subprojects/glib/config.h
ninja -C build
meson install -C build --no-rebuild >/dev/null
ls -la prefix/lib/*.a

# Alles in één dylib: WeasyPrint opent pango, pangoft2, gobject, harfbuzz,
# harfbuzz-subset en fontconfig los; hier wijzen ze allemaal naar dit bestand.
force=()
for lib in prefix/lib/*.a; do
  case $(basename "$lib") in
    libharfbuzz*) ;;  # hieronder: de delen van HarfBuzz delen objecten
    *) force+=(-Wl,-force_load,"$lib") ;;
  esac
done
# Van HarfBuzz alleen wat WeasyPrint aanroept (en wat dat nodig heeft).
used=()
for sym in $(python3 - <<'PY'
import importlib.util, pathlib, re
folder = importlib.util.find_spec("weasyprint").submodule_search_locations[0]
text = (pathlib.Path(folder) / "text" / "ffi.py").read_text()
text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)  # zonder commentaar
names = set(re.findall(r"\b(hb_[a-z0-9_]+) *\(", text))
print("\n".join(sorted(names)))
PY
); do used+=(-Wl,-u,_$sym); done
echo "HarfBuzz: ${#used[@]} functies van WeasyPrint"
clang -target "$TARGET" -isysroot "$SYSROOT" -dynamiclib -o "$OUT/pangostack.so" \
  -install_name @rpath/pangostack.so "${force[@]}" "${used[@]}" \
  prefix/lib/libharfbuzz-subset.a prefix/lib/libharfbuzz-vector.a prefix/lib/libharfbuzz.a \
  -lz -liconv -lresolv -lc++ -lexpat \
  -framework CoreFoundation -framework Foundation
strip -x "$OUT/pangostack.so"
ls -la "$OUT/pangostack.so"
nm -gU "$OUT/pangostack.so" | grep -c " T " || true
for sym in _pango_font_map_new _pango_ft2_font_map_new _g_type_init _hb_face_create _hb_subset_or_fail _FcConfigGetCurrent _pango_fc_font_map_set_config; do
  if nm -gU "$OUT/pangostack.so" | grep " $sym\$" >/dev/null; then echo "ok $sym"; else echo "MIST $sym"; fi
done
