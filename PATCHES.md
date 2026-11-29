# Patches and why

On top of official Godot (`GODOT_TAG` in VERSIONS).

## 1. The embedding patch set (`patches/`, 18 patches, always applied)

- **Source:** exported by `scripts/refresh-patches.sh` from `Preeternal/godot@0c6cef56` (MIT).
- **What it adds:** LibGodot mobile embedding. A host passes a native surface (`RenderingNativeSurfaceApple`, `DisplayServerEmbedded`), with the instance lifecycle, and Android and EGL fixes.
- **Size:** against 4.7.2-stable, 400 files, +9,867 / −946.
- **Upstream status:** LibGodot's create and destroy calls are upstream since 4.6; the mobile embedding is not.
- **Upkeep:** this is the main thing to re-port on each Godot release.

## 2. `scripts/prepare_api.py` (always)

godot-cpp does not compile against Godot's raw API dump on Apple platforms, because it declares `UINT8_MAX` … `INT64_MAX`, which are macros in Apple's `<stdint.h>`. The script drops those constants, and argument `meta` the pinned generator does not know, from a copy of the dump.

## 3. Packaging (`scripts/package_framework.sh`, always)

- **What it does:** wraps each static `libgodot.a` as a dynamic `libgodot.framework`.
- **Why:** it exports only `libgodot_create_godot_instance` and `libgodot_destroy_godot_instance`, so the engine's own copies of zstd, Basis Universal, meshoptimizer and stb cannot clash with an app's (Filament has the same libraries).
- **The simulator slice** links without MetalFX, which the simulator SDK does not have.

## 4. `SIM_METAL=yes`: Godot's Metal renderer in the iOS Simulator (`scripts/patch_sim_metal.py`, `scripts/sim_metal_stubs.m`)

**Not the default: it builds, then stops at run time.** It is kept as the record of why.

**Why upstream turns Metal off in the simulator.** Whose each piece is:
- **Upstream (official 4.7.2, `ed1daf0bf`):** `platform/ios/detect.py` sets `metal` off for simulator builds with the warning "iOS Simulator does not support the Metal rendering driver"; `drivers/metal/rendering_device_driver_metal.cpp:2895` requires the Apple4 GPU family. Upstream gives no further reason.
- **The fork (patch 0001, `a6d2735`), not upstream:** the `main/main.cpp` block that picks `opengl3_angle` for the simulator, with the comment "iOS Simulator only works with OpenGL renderer due to missing required Vulkan / Metal features"; `angle_libs` in `platform/ios/detect.py`; and the partial `!IOS_SIMULATOR` MetalFX guards (`metal_fx.cpp`, `render_forward_clustered.cpp`, `render_scene_buffers_rd.h`).

What our build ran into, step by step:
1. **MetalFX (Apple's upscaler) is not in the simulator SDK.** The patch guards every MetalFX block with `!IOS_SIMULATOR`, as the fork's patch 0001 already does in part (official 4.7.2 has no such guard), and reports MetalFX as unsupported.
2. **metal-cpp names two constants the simulator's Metal lacks** (`MTLIOErrorDomain`, `MTLTensorDomain`). The stub object defines them; Godot uses neither.
3. **The simulator's GPU reports Metal families Apple1 and Apple2 only; Godot's Metal renderers need Apple4.** The patch turns that check into a warning in simulator builds.
   - Godot then starts ("Metal 3.2 - Forward Mobile - Apple iOS simulator GPU (Apple2)").
   - Then Metal stops it: "Texture Cube Array is not supported on this device".
   - **This is what we take upstream's switch-off to protect against** (upstream does not say; this is from our run): the simulator emulates an Apple2-class GPU, without the cube-array textures and other features Godot's Metal renderers need.
   - Making it run would mean changing the renderer (L to XL).

## 5. `SIM_RENDERER=angle`: the simulator drawing through ANGLE on Metal

**Not working yet.** This is the recommended way to a Metal simulator path.
- **The route:** the fork's simulator route (patch 0001; official 4.7.2 has no iOS-simulator ANGLE route) is the Compatibility renderer on ANGLE (`opengl3_angle`), with Godot's prebuilt ANGLE (`godotengine/godot-angle-static`, `ANGLE_VERSION`). ANGLE draws through Metal on the Mac's GPU.
- **What `build.sh` does today:** it fetches ANGLE and builds the simulator slice with `angle_libs`.
- **Why it doesn't build:** the fork added the switch without the EGL side: neither official 4.7.2 nor the fork has an iOS `platform_egl.h` or EGL GL manager (macOS has both), and the embedding surface (patch set, `drivers/apple/rendering_native_surface_apple.mm`) is EAGL-only. The build fails at "'platform_egl.h' file not found" and an OpenGL ES 1 header clash.
- **To finish it** (estimate M, 1 to 2 days):
  - an iOS `platform_egl.h` (macOS's: 40 lines);
  - an iOS ANGLE GL manager on `drivers/egl` (macOS's: about 135 lines);
  - the native surface making a `CAMetalLayer` EGL surface for `opengl3_angle`.
