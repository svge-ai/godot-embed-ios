# godot-embed-ios

Builds an embeddable Godot ("LibGodot") for iOS from **official Godot source** plus a pinned patch set, and
packages it as xcframeworks: the device slice (arm64, Metal) and the simulator slice (arm64; OpenGL ES by
default, `SIM_METAL=yes` to try Metal). Made to embed Godot in an iOS app.

## Inputs (all pinned in `VERSIONS`)

- Godot: the official tag (`GODOT_TAG`), cloned from github.com/godotengine/godot.
- The embedding patch set (`patches/`): exported by `scripts/refresh-patches.sh` from a fork commit
  (`PATCH_SOURCE_COMMIT` on svge-ai/godot's `svge-main`: Preeternal's commits, unchanged, MIT). These add mobile embedding to LibGodot (a host-supplied
  native surface, `DisplayServerEmbedded`, lifecycle). LibGodot itself (`libgodot_create_godot_instance`)
  is upstream since 4.6.
- godot-cpp: `GODOT_CPP_COMMIT` (svge-ai/godot-cpp's `svge-main`: migeran/godot-cpp with the lifecycle extensions).
- SCons, in a private virtualenv.

## Build (macOS with Xcode)

    scripts/refresh-patches.sh   # only when VERSIONS changes
    scripts/build.sh             # official source + patches; SKIP_ENGINE=yes reuses a built engine
    scripts/package_framework.sh # dynamic libgodot.framework slices, exporting only the LibGodot entry points

## Keeping it current

Bump `GODOT_TAG` (and the patch source when its maintainer ports the patches, or port them ourselves), run
`refresh-patches.sh`, then `build.sh`. A patch that no longer applies is the main cost of a Godot release.

## Proven so far (29 Nov 2026, an M2 Max Mac)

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
- **The simulator slice draws with OpenGL ES in Apple's software renderer.** A Metal simulator path is required (Mase, 29 Nov 2026).
  - Godot's own Metal renderer cannot run there: the simulator's GPU is Apple2-class, with no cube arrays.
  - The ANGLE-on-Metal route is not finished.
  - See [PATCHES.md](PATCHES.md) for both.

## CI

`.github/workflows/build.yml` runs only when started by hand. It has not been run.

## License

The scripts and documents here are under the MIT license ([LICENSE](LICENSE)). The patches in `patches/` are
exported from Preeternal's commits (kept in svge-ai/godot) and keep Godot's MIT license; see [NOTICE](NOTICE).
