#!/bin/sh
# Export the embedding patch set: every commit between the official tag and the pinned fork commit.
set -eu
cd "$(dirname "$0")/.."; . ./VERSIONS
W=${WORK:-$PWD/work}; mkdir -p "$W"
[ -d "$W/godot" ] || git clone --filter=blob:none https://github.com/godotengine/godot.git "$W/godot"
cd "$W/godot"
git fetch -q --filter=blob:none origin "refs/tags/$GODOT_TAG:refs/tags/$GODOT_TAG"
git fetch -q --filter=blob:none "$PATCH_SOURCE_REPO" "$PATCH_SOURCE_COMMIT"
rm -f "$OLDPWD/patches/"*.patch
git format-patch -q -o "$OLDPWD/patches" "$GODOT_TAG..$PATCH_SOURCE_COMMIT"
ls "$OLDPWD/patches" | wc -l
