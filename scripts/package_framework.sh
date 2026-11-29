#!/bin/sh
# Wrap the static libgodot.a slices as dynamic libgodot.framework slices (one xcframework) that export only the
# LibGodot C entry points, so the engine's own copies of zstd, Basis, meshoptimizer etc. cannot clash with an
# app's. The frameworks it links are the ones the reference build links.
set -eu
cd "$(dirname "$0")/.."; ROOT=$PWD; W=${WORK:-$ROOT/work}; OUT=${OUT:-$ROOT/out}
FW="AVFAudio AudioToolbox CFNetwork CoreAudio CoreFoundation CoreGraphics CoreHaptics CoreImage CoreMIDI CoreMedia CoreText CoreVideo FileProvider Foundation GameController IOSurface ImageIO Metal MetalFX OpenGLES QuartzCore Security UIKit UserNotifications"
printf '_libgodot_create_godot_instance\n_libgodot_destroy_godot_instance\n' > "$W/exports.txt"
# Zero copy: an ANGLE build also exports ANGLE's EGL and GL entry points, so the host can wrap
# an IOSurface as a GL texture in Godot's context and blit the slots into it. Looked up with dlsym on libgodot's own
# handle (Apple's OpenGL ES exports the same gl* names).
[ "${EXPORT_ANGLE:-yes}" = yes ] && printf '_egl*\n_gl*\n' >> "$W/exports.txt"
mkdir -p "$W/fw"
for slice in device simulator; do
  if [ $slice = device ]; then SDK=iphoneos; T=arm64-apple-ios15.0; A="$W/src/bin/libgodot.ios.template_release.arm64.a"
  else SDK=iphonesimulator; T=arm64-apple-ios15.0-simulator; A="$W/src/bin/libgodot.ios.template_release.arm64.simulator.a"; fi
  D="$W/fw/$slice/libgodot.framework"; rm -rf "$W/fw/$slice"; mkdir -p "$D/Headers"
  LINK=""; for f in $FW; do [ $slice = simulator ] && [ $f = MetalFX ] && continue; LINK="$LINK -framework $f"; done # no MetalFX in the simulator SDK
  STUBS=""
  if [ $slice = simulator ] && nm "$A" 2>/dev/null | grep -q " U _MTLIOErrorDomain"; then # a Metal simulator slice (SIM_METAL)
    xcrun -sdk $SDK clang -target $T -fobjc-arc -c "$ROOT/scripts/sim_metal_stubs.m" -o "$W/sim_metal_stubs.o"; STUBS="$W/sim_metal_stubs.o"
  fi
  # An ANGLE slice (RENDERER=angle): link godot-angle-static's static libraries into the framework.
  if nm "$A" 2>/dev/null | grep -q " U _egl"; then
    if [ $slice = simulator ]; then AD="$W/angle-ios-sim"; SUF=".simulator"; else AD="$W/angle-ios"; SUF=""; fi
    xcrun -sdk $SDK clang++ -target $T -std=c++17 -c "$ROOT/scripts/angle_stubs.cpp" -o "$W/angle_stubs_$slice.o"
    STUBS="$STUBS $W/angle_stubs_$slice.o $AD/libANGLE.ios.arm64$SUF.a $AD/libEGL.ios.arm64$SUF.a $AD/libGLES.ios.arm64$SUF.a"
  fi
  time xcrun -sdk $SDK clang++ -dynamiclib -target $T -Wl,-all_load "$A" $STUBS $LINK -lz \
    -Wl,-exported_symbols_list,"$W/exports.txt" -Wl,-dead_strip -install_name @rpath/libgodot.framework/libgodot -o "$D/libgodot"
  strip -x "$D/libgodot"
  cp "$W/src/core/extension/libgodot.h" "$W/src/core/extension/gdextension_interface.h" "$D/Headers/" 2>/dev/null || true
  /usr/libexec/PlistBuddy -c "Add :CFBundleExecutable string libgodot" -c "Add :CFBundleIdentifier string net.svge.libgodot" \
    -c "Add :CFBundlePackageType string FMWK" -c "Add :CFBundleShortVersionString string 4.7.2" -c "Add :CFBundleVersion string 1" \
    -c "Add :MinimumOSVersion string 15.0" "$D/Info.plist" >/dev/null
done
rm -rf "$OUT/libgodot-dynamic.xcframework"
xcodebuild -create-xcframework -framework "$W/fw/device/libgodot.framework" -framework "$W/fw/simulator/libgodot.framework" -output "$OUT/libgodot-dynamic.xcframework"
du -sk "$W"/fw/*/libgodot.framework/libgodot
