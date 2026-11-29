#!/usr/bin/env python3
"""RENDERER=angle: Godot's Compatibility renderer on iOS through ANGLE on Metal, simulator AND device.

Godot's GLES3 renderer then draws through ANGLE (OpenGL ES -> Metal) instead of Apple's deprecated OpenGL ES, so the
app has one renderer and one look on Android (Compatibility) and on iOS (simulator and device), and the simulator
draws on the Mac's GPU through Metal instead of in software.

The fork's embedding already holds most of the route (GLManagerANGLE_Embedded, the opengl3_angle driver in the
embedded display server, angle_libs in platform/ios/detect.py); this script adds what it lacks:
  1. platform/ios/platform_egl.h (as macOS's): ANGLE's static EGL headers;
  2. platform/ios/platform_gl.h: GL through glad's GLES2 loader under ANGLE (as macOS), not Apple's ES3 headers;
  3. platform/ios/detect.py: EGL_STATIC with angle_libs (the static godot-angle-static libraries, as macOS);
  4. drivers/apple/rendering_native_surface_apple.mm: no EAGL (Apple's OpenGL ES) in an ANGLE build (its ES1
     headers clash with glad), and a CAMetalLayer as the native surface for opengl3_angle (ANGLE's Metal backend
     takes a CAMetalLayer as its EGL window).
Run from the root of a Godot source tree, after the embedding patches."""
import sys
from pathlib import Path

changed = []


def edit(path, fn):
    p = Path(path); s = p.read_text(); s2 = fn(s)
    if s2 == s: sys.exit(f"patch_angle_ios: nothing changed in {path} (Godot moved: port this script)")
    p.write_text(s2); changed.append(path)


def write(path, text):
    Path(path).write_text(text); changed.append(path)


LICENSE = Path("platform/macos/platform_egl.h").read_text().split("#pragma once")[0]

# 1. platform_egl.h
write("platform/ios/platform_egl.h", LICENSE + """#pragma once

// ANGLE's EGL on iOS (static godot-angle-static libraries), as on macOS.
#if defined(ANGLE_ENABLED) && defined(EGL_STATIC)
#define KHRONOS_STATIC 1
// IWYU pragma: begin_exports.
#include <thirdparty/angle/include/EGL/egl.h>
#include <thirdparty/angle/include/EGL/eglext.h>
// IWYU pragma: end_exports.
#undef KHRONOS_STATIC
#endif
""")

# 2. platform_gl.h
edit("platform/ios/platform_gl.h", lambda s: s.replace(
    """#if defined(EGL_STATIC)
#include <thirdparty/angle/include/EGL/egl.h>
#include <thirdparty/angle/include/EGL/eglext.h>
#elif defined(ANGLE_ENABLED)
#include <thirdparty/glad/glad/egl.h>
#include <thirdparty/glad/glad/gl.h>
#endif""",
    """#if defined(ANGLE_ENABLED)
// GL through glad's GLES2 loader, fed by ANGLE's eglGetProcAddress (as macOS with ANGLE).
#ifndef GLAD_GLES2
#define GLAD_GLES2
#endif
#include <thirdparty/glad/glad/gl.h> // IWYU pragma: export.
#endif"""))

# 3. detect.py
edit("platform/ios/detect.py", lambda s: s.replace(
    """            env.Append(CPPDEFINES=["EGL_ENABLED"])
            env.AppendUnique(CPPDEFINES=["ANGLE_ENABLED"])""",
    """            env.Append(CPPDEFINES=["EGL_ENABLED"])
            env.AppendUnique(CPPDEFINES=["ANGLE_ENABLED", "EGL_STATIC", "GLAD_GLES2"])  # Static ANGLE, as macOS"""))

# 4. the native surface
def surface(s):
    s = s.replace("""#if defined(IOS_ENABLED)
#import <OpenGLES/EAGL.h>
#import <OpenGLES/EAGLDrawable.h>
#import <OpenGLES/ES1/gl.h>
#import <OpenGLES/ES1/glext.h>
#endif""", """#if defined(IOS_ENABLED) && !defined(ANGLE_ENABLED) // No EAGL in an ANGLE build (ES1 clashes with glad)
#import <OpenGLES/EAGL.h>
#import <OpenGLES/EAGLDrawable.h>
#import <OpenGLES/ES1/gl.h>
#import <OpenGLES/ES1/glext.h>
#endif""", 1)
    s = s.replace("""			if (rendering_driver == "metal" || rendering_driver == "vulkan") {
				myLayer = [[CAMetalLayer alloc] init];
			}""", """			if (rendering_driver == "metal" || rendering_driver == "vulkan" || rendering_driver == "opengl3_angle") { // ANGLE's EGL window is a CAMetalLayer
				myLayer = [[CAMetalLayer alloc] init];
			}""", 1)
    # The EAGL GL manager (WindowData .. GLManagerApple) is Apple's OpenGL ES: none of it in an iOS ANGLE build.
    s = s.replace("struct WindowData {", "#if !(defined(IOS_ENABLED) && defined(ANGLE_ENABLED)) // No EAGL manager in an ANGLE build\nstruct WindowData {", 1)
    s = s.replace("#endif // GLES3_ENABLED\n\nvoid RenderingNativeSurfaceApple::_bind_methods()",
                  "#endif // !(IOS_ENABLED && ANGLE_ENABLED)\n#endif // GLES3_ENABLED\n\nvoid RenderingNativeSurfaceApple::_bind_methods()", 1)
    s = s.replace("#if defined(ANGLE_ENABLED)\n\tif (p_driver_name == \"opengl3_angle\") {\n#if defined(IOS_ENABLED) && defined(GLAD_ENABLED)",
                  "#if defined(ANGLE_ENABLED) && !defined(EGL_STATIC) // The static ANGLE above returns first\n\tif (p_driver_name == \"opengl3_angle\") {\n#if defined(IOS_ENABLED) && defined(GLAD_ENABLED)", 1)
    s = s.replace("\tif (p_driver_name == \"opengl3\") {\n\t\treturn memnew(GLManagerApple);\n\t}",
                  "#if !(defined(IOS_ENABLED) && defined(ANGLE_ENABLED))\n\tif (p_driver_name == \"opengl3\") {\n\t\treturn memnew(GLManagerApple);\n\t}\n#endif", 1)
    return s


edit("drivers/apple/rendering_native_surface_apple.mm", surface)
print("patch_angle_ios: changed", len(changed), "files:", ", ".join(changed))
