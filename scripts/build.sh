#!/bin/sh
# Build LibGodot for iOS from OFFICIAL Godot source + patches/, then package xcframeworks.
#   SIM_METAL=yes   build the simulator slice with Metal (the third-party build uses OpenGL ES, software-rendered)
set -eu
cd "$(dirname "$0")/.."; ROOT=$PWD; . ./VERSIONS
W=${WORK:-$ROOT/work}; OUT=${OUT:-$ROOT/out}; mkdir -p "$W" "$OUT"
JOBS=$(sysctl -n hw.logicalcpu)
# scons in a private venv (nothing installed for the user)
[ -x "$W/venv/bin/scons" ] || { python3 -m venv "$W/venv"; "$W/venv/bin/pip" -q install "scons==$SCONS_VERSION"; }
PATH="$W/venv/bin:$PATH"
if [ "${SKIP_ENGINE:-no}" != yes ]; then
# 1. official source at the pinned tag, with the embedding patches
rm -rf "$W/src"; git clone -q --depth 1 --branch "$GODOT_TAG" https://github.com/godotengine/godot.git "$W/src"
cd "$W/src"; git -c user.name=build -c user.email=build@localhost am -q "$ROOT"/patches/*.patch
# SIM_METAL=yes: upstream forces Metal off for the iOS Simulator (platform/ios/detect.py). Remove that, to see whether
# Godot's Metal driver builds and runs there (an experiment).
if [ "${SIM_METAL:-no}" = yes ]; then python3 "$ROOT/scripts/patch_sim_metal.py"; fi
# RENDERER=angle (the route chosen): Godot's Compatibility renderer through ANGLE on Metal, on BOTH slices
# (simulator and device): one renderer and one look on Android and iOS. See PATCHES.md section 6.
if [ "${RENDERER:-}" = angle ]; then python3 "$ROOT/scripts/patch_angle_ios.py"; SIM_RENDERER=angle; fi
# 2. host editor, only to dump the extension API and interface for godot-cpp
# use_volk/angle/accesskit: no MoltenVK SDK, ANGLE or AccessKit is needed just to dump the API (as the reference build does)
time scons -j$JOBS p=macos target=editor dev_build=no use_volk=yes angle=no accesskit=no "cache_path=$W/scons-cache"
EDITOR=$(ls bin/godot.macos.editor.* | head -1)
"$EDITOR" --headless --dump-extension-api --dump-gdextension-interface
# 3. the iOS static libraries
COMMON="target=template_release vulkan=no sdl=yes builtin_sdl=yes library_type=static_library swappy=no cache_path=$W/scons-cache"
DEV=""
if [ "${RENDERER:-}" = angle ]; then
  AD="$W/angle-ios"
  if [ ! -f "$AD/libANGLE.ios.arm64.a" ]; then
    mkdir -p "$AD"; curl -sSL -o "$AD/a.zip" "https://github.com/godotengine/godot-angle-static/releases/download/$(echo "$ANGLE_VERSION" | sed 's|/|%2F|')/godot-angle-static-arm64-ios-release.zip"
    (cd "$AD" && unzip -q -o a.zip && rm a.zip)
  fi
  DEV="metal=no angle_libs=$AD"
fi
time scons -j$JOBS p=ios arch=arm64 $COMMON $DEV
SIM="ios_simulator=yes metal=no"; [ "${SIM_METAL:-no}" = yes ] && SIM="ios_simulator=yes metal=yes"
# SIM_RENDERER=angle: the simulator slice draws through ANGLE, which runs on Metal (the fork's simulator route,
# added in its patch 0001 to main.cpp and detect.py; official 4.7.2 has no iOS-simulator ANGLE route).
if [ "${SIM_RENDERER:-}" = angle ]; then
  A="$W/angle-ios-sim"
  if [ ! -f "$A/libANGLE.ios.arm64.simulator.a" ]; then
    mkdir -p "$A"; curl -sSL -o "$A/a.zip" "https://github.com/godotengine/godot-angle-static/releases/download/$(echo "$ANGLE_VERSION" | sed 's|/|%2F|')/godot-angle-static-arm64-ios-sim-release.zip"
    (cd "$A" && unzip -q -o a.zip && rm a.zip)
  fi
  SIM="ios_simulator=yes metal=no angle_libs=$A"
fi
time scons -j$JOBS p=ios arch=arm64 $COMMON $SIM
ls -la bin/
fi
# 4. godot-cpp against this API (integer-limit constants removed: see prepare_api.py)
cd "$W"; rm -rf godot-cpp; git clone -q "$GODOT_CPP_REPO" godot-cpp; cd godot-cpp; git checkout -q "$GODOT_CPP_COMMIT"
mkdir -p "$W/gdext"; cp "$W/src/extension_api.json" "$W/src/gdextension_interface.h" "$W/gdext/"
python3 "$ROOT/scripts/prepare_api.py" "$W/gdext/extension_api.json" "$W/gdext/godotcpp_api.json"
for slice in device simulator; do
  S="ios_simulator=no"; [ $slice = simulator ] && S="ios_simulator=yes"
  time scons -j$JOBS platform=ios arch=arm64 target=template_release $S custom_api_file="$W/gdext/godotcpp_api.json" gdextension_dir="$W/gdext" generate_bindings=yes
done
ls -la bin/
# 5. xcframeworks (static)
cd "$W/src"
DEV=$(ls bin/libgodot.ios.template_release.arm64.a); SIMA=$(ls bin/libgodot.ios.template_release.arm64.simulator.a)
rm -rf "$OUT/libgodot.xcframework"
xcodebuild -create-xcframework -library "$DEV" -library "$SIMA" -output "$OUT/libgodot.xcframework"
CPPD=$(ls "$W"/godot-cpp/bin/libgodot-cpp.ios.template_release.arm64.a); CPPS=$(ls "$W"/godot-cpp/bin/libgodot-cpp.ios.template_release.arm64.simulator.a)
# godot-cpp's headers go in with it: its own, the ones generated from this engine's API (they are made by the scons
# run above and match no other build), and the GDExtension interface they were generated against. A host that links
# the library compiles against exactly these.
CPPH="$W/godot-cpp-headers"; rm -rf "$CPPH"; mkdir -p "$CPPH"
cp -R "$W/godot-cpp/include/." "$CPPH/"
cp -R "$W/godot-cpp/gen/include/." "$CPPH/"
cp "$W/gdext/gdextension_interface.h" "$CPPH/"
[ -f "$CPPH/godot_cpp/godot.hpp" ] && [ -f "$CPPH/godot_cpp/classes/godot_instance.hpp" ] || { echo "build.sh: godot-cpp's headers are not where expected" >&2; exit 1; }
rm -rf "$OUT/libgodot-cpp.xcframework"
xcodebuild -create-xcframework -library "$CPPD" -headers "$CPPH" -library "$CPPS" -headers "$CPPH" -output "$OUT/libgodot-cpp.xcframework"
ls -la "$OUT"; du -sh "$OUT"/*
