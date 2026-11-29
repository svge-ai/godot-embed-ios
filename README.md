# godot-embed-ios (private)

Builds an embeddable Godot ("LibGodot") for iOS from **official Godot source** plus a pinned patch set, and
packages it as xcframeworks: the device slice (arm64, Metal) and the simulator slice (arm64; OpenGL ES by
default, `SIM_METAL=yes` to try Metal). Made to embed Godot in an iOS app.
Nothing here is published publicly.

## Inputs (all pinned in `VERSIONS`)

- Godot: the official tag (`GODOT_TAG`), cloned from github.com/godotengine/godot.
- The embedding patch set (`patches/`): exported by `scripts/refresh-patches.sh` from a fork commit
  (`PATCH_SOURCE_COMMIT`, Preeternal/godot, MIT). These add mobile embedding to LibGodot (a host-supplied
  native surface, `DisplayServerEmbedded`, lifecycle). LibGodot itself (`libgodot_create_godot_instance`)
  is upstream since 4.6.
- godot-cpp: `GODOT_CPP_COMMIT` (migeran/godot-cpp, with the lifecycle extensions).
- SCons, in a private virtualenv.

## Build (macOS with Xcode)

    scripts/refresh-patches.sh   # only when VERSIONS changes
    scripts/build.sh             # official source + patches; SKIP_ENGINE=yes reuses a built engine
    scripts/package_framework.sh # dynamic libgodot.framework slices, exporting only the LibGodot entry points

## Keeping it current

Bump `GODOT_TAG` (and the patch source when its maintainer ports the patches, or port them ourselves), run
`refresh-patches.sh`, then `build.sh`. A patch that no longer applies is the main cost of a Godot release.

## Proven so far (29 Nov 2026, Space Panda, M2 Max)

- The 18 patches apply cleanly to `4.7.2-stable`.
- `build.sh` + `package_framework.sh` build both slices in about 12 minutes:
  - editor 4 min, device 2 min 46 s, simulator 2 min 34 s, godot-cpp 2 min 27 s.
- Size of each slice:

  | Slice | This build | The reference third-party build |
  |---|---|---|
  | Device | 62.8 MB | 64.6 MB |
  | Simulator | 53.1 MB | 55.0 MB |

- **The app runs with this build on the iOS 18.4 simulator** (a host app's engine spike).
- **The device slice has not run on a phone.**
- **Upstream Godot turns Metal off for the iOS Simulator** (`platform/ios/detect.py`), so the simulator slice draws with OpenGL ES (Apple's software renderer) whatever `SIM_METAL` says.

## CI

`.github/workflows/build.yml` runs only when started by hand (macOS minutes on a private repository are billed).
It has not been run.
