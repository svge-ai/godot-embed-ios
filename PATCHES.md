# Patches and why

On top of official Godot (`GODOT_TAG` in VERSIONS).

## 1. The embedding patch set (`patches/`, 18 patches, always applied)

- **Source:** exported by `scripts/refresh-patches.sh` from `svge-ai/godot@0c6cef56` (Preeternal's commits, unchanged; MIT).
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

## 4. `SIM_METAL=yes`: Godot's Metal renderer (Forward Mobile) in the iOS Simulator: PARKED (`scripts/patch_sim_metal.py`, `scripts/sim_metal_stubs.m`)

**Parked (29 Nov 2026): it runs, but textured meshes draw wrong. Kept, not deleted; not the default.** The route chosen is section 6 (ANGLE).

**Status at parking.** Forward Mobile runs on Metal in the simulator at 60 fps (the 4-companion card): geometry, rings and 2D text are right, but every textured mesh draws black or garbled. Ruled out, each by a run: argument buffers (`GODOT_MTL_DISABLE_ARGUMENT_BUFFERS=1`), mipmaps, the shader (the GLB's own materials), vertex compression (none), skinning (unskinned: same), texture format (plain RGBA8; forcing it with mipmaps changes the garbage to stripes, so the texture data on the GPU is wrong), memoryless storage, row alignment. Not found: most likely how the Metal pixel-format tables or the upload path treat an Apple2-family device that is really the Mac's GPU. Size to continue: unknown, likely M.

**What it would have bought** over Compatibility for companions: the device's Forward Mobile look on iOS only (Android draws Compatibility), which would give iOS a different look from Android.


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

Later steps, past the cube-array stop:
4. **The three default cube-array textures** (the only cube arrays Forward Mobile creates; it samples the sky radiance from an octahedral 2D array) are plain cube maps in simulator builds: the validation abort is gone.
5. **The simulator's command buffer lacks `presentDrawable:afterMinimumDuration:`:** simulator builds present without the pacing hint.
6. **No memoryless storage in simulator builds:** the simulator reports Apple2 but runs on the Mac's GPU, which has none.

## 5. `SIM_RENDERER=angle`: superseded by section 6

The earlier simulator-only switch. It now applies `patch_angle_ios.py` and builds the simulator slice with ANGLE; `RENDERER=angle` does both slices.

## 6. `RENDERER=angle`: Godot's Compatibility renderer through ANGLE on Metal, simulator AND device: THE ROUTE (`scripts/patch_angle_ios.py`, `scripts/angle_stubs.cpp`)

**Why:** one renderer and one look on every platform. Android draws Compatibility (GLES3); with ANGLE, iOS draws the same renderer through Metal, so simulator recordings match devices and Android. Apple's own OpenGL ES (deprecated) is not used.

**What the fork already had:** `GLManagerANGLE_Embedded` (EGL, `EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE`), the `opengl3_angle` driver in the embedded display server, `angle_libs` in `platform/ios/detect.py`.

**What `patch_angle_ios.py` adds** (four files):
1. `platform/ios/platform_egl.h` (as macOS's): ANGLE's static EGL headers.
2. `platform/ios/platform_gl.h`: GL through glad's GLES2 loader (fed by ANGLE's `eglGetProcAddress`), as macOS with ANGLE.
3. `platform/ios/detect.py`: `EGL_STATIC` and `GLAD_GLES2` with `angle_libs` (godot-angle-static's static libraries).
4. `drivers/apple/rendering_native_surface_apple.mm`: no EAGL manager in an iOS ANGLE build (Apple's ES1 headers clash with glad), and a `CAMetalLayer` as the native surface for `opengl3_angle` (ANGLE's Metal backend takes one as its EGL window).

**Packaging:** `package_framework.sh` links godot-angle-static's `libANGLE`/`libEGL`/`libGLES` into either slice when it references EGL, with `angle_stubs.cpp`: godot-angle-static's iOS libraries reference `angle::SetCurrentThreadName` without defining it.

**Host side** (the app, not this repo): ANGLE's output arrives upside down in a UIKit layer; the host flips the layer (`affineTransform`).

**Status:** the simulator slice runs (Metal through ANGLE, "ANGLE Metal Renderer: Apple iOS simulator GPU"): the 4-companion card at 60 fps, correctly textured. The device slice builds and links with ANGLE; it has not run on a device.
