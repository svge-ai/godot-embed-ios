#!/usr/bin/env python3
"""SIM_METAL: let Godot's Metal driver build for the iOS Simulator (Mase: the simulator path must render on Metal).

Why upstream turns Metal off there: MetalFX (Apple's upscaler, used by Godot's Metal renderer for its 'MetalFX spatial'
and 'temporal' 3D scaling modes) does not exist in the iOS Simulator SDK, so a Metal build for the simulator does not
compile. The fork's patch 0001 already guards part of the MetalFX code with !IOS_SIMULATOR (metal_fx.cpp, one include, the
forward renderer; official 4.7.2 has none of these guards), and upstream switches Metal off in platform/ios/detect.py. This script:
  1. removes that switch-off;
  2. guards every remaining MetalFX block with the same !IOS_SIMULATOR condition patch 0001 uses;
  3. reports MetalFX as unsupported in the simulator (the 3D scaling modes then fall back, as on any device without it).
Run from the root of a Godot source tree, after the embedding patches."""
import re, sys
from pathlib import Path
GUARD = "#if defined(METAL_ENABLED) && !defined(IOS_SIMULATOR)"
changed = []

def edit(path, fn):
    p = Path(path); s = p.read_text(); s2 = fn(s)
    if s2 == s: sys.exit(f"patch_sim_metal: nothing changed in {path} (Godot moved: port this script)")
    p.write_text(s2); changed.append(path)

# 1. detect.py: the simulator Metal switch-off (upstream's and the embedding fork's wording)
edit("platform/ios/detect.py", lambda s: re.sub(
    r'\n    if env\["metal"\] and env\["simulator"\]:\n(?:        .*\n|        \)\n)+?        env\["metal"\] = False\n', "\n", s))

# 2. METAL_ENABLED blocks that use MetalFX
MFX = re.compile(r"MFX|mfx|metal_fx|MetalFX")
def guard_mfx_blocks(s):
    lines = s.split("\n")
    for i, l in enumerate(lines):
        if l.strip() in ("#ifdef METAL_ENABLED", "#if METAL_ENABLED", "#if defined(METAL_ENABLED)") and MFX.search("\n".join(lines[i + 1:i + 16])):
            lines[i] = GUARD
    return "\n".join(lines)
for f in ["servers/rendering/renderer_rd/effects/metal_fx.h",
          "servers/rendering/renderer_rd/storage_rd/render_scene_buffers_rd.h",
          "servers/rendering/renderer_rd/storage_rd/render_scene_buffers_rd.cpp",
          "servers/rendering/renderer_rd/renderer_scene_render_rd.h",
          "servers/rendering/renderer_rd/renderer_scene_render_rd.cpp",
          "servers/rendering/renderer_rd/forward_clustered/render_forward_clustered.h"]:
    if f.endswith("metal_fx.h"):
        edit(f, lambda s: guard_mfx_blocks(s).replace("#if defined(METAL_ENABLED) && !defined(VISIONOS_ENABLED)\n#define METAL_MFXTEMPORAL_ENABLED",
                                                     "#if defined(METAL_ENABLED) && !defined(VISIONOS_ENABLED) && !defined(IOS_SIMULATOR)\n#define METAL_MFXTEMPORAL_ENABLED"))
    else:
        edit(f, guard_mfx_blocks)

# 3. the device properties: no MetalFX header in the simulator SDK
edit("drivers/metal/metal_device_properties.cpp", lambda s: s.replace(
    "#include <MetalFX/MetalFX.hpp>\n", "#if !defined(IOS_SIMULATOR)\n#include <MetalFX/MetalFX.hpp>\n#endif\n").replace(
    "\t\tfeatures.metal_fx_spatial = MTLFX::SpatialScalerDescriptor::supportsDevice(p_device);\n",
    "#if !defined(IOS_SIMULATOR)\n\t\tfeatures.metal_fx_spatial = MTLFX::SpatialScalerDescriptor::supportsDevice(p_device);\n#else\n\t\tfeatures.metal_fx_spatial = false; // no MetalFX in the iOS Simulator\n#endif\n"))
# 4. the GPU family check: Godot's Metal renderer asks for GPU family Apple4 (A11) or newer and refuses to start
#    otherwise. The simulator's Metal device reports an older family (see the README), so in a simulator build the
#    check warns instead of failing. Features a real Apple4 GPU has may be missing; the simulator is for looks, not speed.
edit("drivers/metal/rendering_device_driver_metal.cpp", lambda s: s.replace(
    "\tif (device_properties->features.highestFamily < MTL::GPUFamilyApple4) {\n",
    "#if defined(IOS_SIMULATOR)\n\tif (device_properties->features.highestFamily < MTL::GPUFamilyApple4) {\n\t\tWARN_PRINT(\"iOS Simulator: the Metal device reports a GPU family older than Apple4; going on anyway.\");\n\t}\n\tif (false) {\n#else\n\tif (device_properties->features.highestFamily < MTL::GPUFamilyApple4) {\n#endif\n", 1))
# The simulator's Apple2-class GPU has no cube-array textures, and Metal's validation stops Godot at the
# first one. Forward Mobile samples the sky radiance from an octahedral 2D array (radiance_octmap), not a cube array;
# the only cube arrays made at start-up are three 4x4 default textures (black, white, transparent). In simulator
# builds make them plain cube maps (6 layers), so nothing creates a cube array unless a project asks for one.
edit("servers/rendering/renderer_rd/storage_rd/texture_storage.cpp", lambda s: s.replace(
    "\t\ttformat.texture_type = RD::TEXTURE_TYPE_CUBE_ARRAY;\n",
    "#if defined(IOS_SIMULATOR)\n\t\ttformat.texture_type = RD::TEXTURE_TYPE_CUBE; // No cube arrays on the simulator GPU\n#else\n\t\ttformat.texture_type = RD::TEXTURE_TYPE_CUBE_ARRAY;\n#endif\n"))
# The simulator's command buffer (MTLSimCommandBuffer) has no presentDrawable:afterMinimumDuration: (an
# unrecognized selector: the app dies on its first present). In simulator builds present without the pacing hint.
edit("drivers/metal/rendering_context_driver_metal.cpp", lambda s: s.replace(
    "\t\tif (vsync_mode != DisplayServerEnums::VSYNC_DISABLED) {\n\t\t\tp_cmd_buffer->get_command_buffer()->presentDrawableAfterMinimumDuration(drawable, present_minimum_duration);",
    "#if defined(IOS_SIMULATOR)\n\t\tif (false) { // No presentDrawable:afterMinimumDuration: in the simulator\n#else\n\t\tif (vsync_mode != DisplayServerEnums::VSYNC_DISABLED) {\n#endif\n\t\t\tp_cmd_buffer->get_command_buffer()->presentDrawableAfterMinimumDuration(drawable, present_minimum_duration);", 1))
# Godot puts transient attachments (depth, MSAA) in memoryless storage on any Apple2+ non-Mac GPU; the
# simulator reports Apple2 but runs on the Mac's GPU, where memoryless storage does not exist. Never memoryless there.
edit("drivers/metal/rendering_device_driver_metal.cpp", lambda s: s.replace(
    "\tconst bool supports_memoryless = (*device_properties).features.highestFamily >= MTL::GPUFamilyApple2 && (*device_properties).features.highestFamily < MTL::GPUFamilyMac1;",
    "#if defined(IOS_SIMULATOR)\n\tconst bool supports_memoryless = false; // No memoryless storage in the simulator\n#else\n\tconst bool supports_memoryless = (*device_properties).features.highestFamily >= MTL::GPUFamilyApple2 && (*device_properties).features.highestFamily < MTL::GPUFamilyMac1;\n#endif", 1))
print("patch_sim_metal: changed", len(changed), "files:", ", ".join(changed))
