#!/usr/bin/env python3
"""Derive the API input for godot-cpp from Godot's dump: drop the integer-limit global constants
(UINT8_MAX ... INT64_MAX, macros in Apple's <stdint.h>, so the generated header cannot compile) and any
argument `meta` the pinned generator does not know. The engine's own dump is left unchanged.
Usage: prepare_api.py extension_api.json out.json"""
import json, sys
LIMITS = {f"{s}INT{n}_{m}" for s in ("", "U") for n in (8, 16, 32, 64) for m in ("MIN", "MAX")}
KNOWN = {"int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64", "float", "double", "char16", "char32"}
api = json.load(open(sys.argv[1]))
api["global_constants"] = [c for c in api.get("global_constants", []) if c.get("name") not in LIMITS]
def walk(v):
    if isinstance(v, dict):
        if "meta" in v and v["meta"] not in KNOWN: del v["meta"]
        for c in v.values(): walk(c)
    elif isinstance(v, list):
        for c in v: walk(c)
walk(api)
json.dump(api, open(sys.argv[2], "w"), indent=1)
