#!/bin/sh
# Install the staged Alto build (../web, from build-alto-wasm.sh aot) into 3d-web:
#   3d-web/public/alto/_framework/   the .NET runtime + AltoWeb (loaded by the worker module at /alto/_framework/dotnet.js)
#   3d-web/src/vm/emulators/alto.js  the worker module (alto.js here)
#   3d-web/src/vm/emulators/alto.wasm  an empty wasm: vms.ts needs a wasmUrl, the .NET runtime fetches its own files
#   3d-web/vms/alto-bravox/files/    the ROMs and the boot disk (ROM/AltoII/*, disk0.dsk)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
WEB="$HERE/../web"
APP="$HERE/../../../3d-web"
[ -d "$WEB/_framework" ] || { echo "run build-alto-wasm.sh aot first"; exit 1; }

rm -rf "$APP/public/alto"
mkdir -p "$APP/public/alto/_framework"
# The server compresses on the fly; the pre-compressed .br/.gz copies would only double the size.
(cd "$WEB/_framework" && for f in *; do case "$f" in *.br|*.gz) ;; *) cp "$f" "$APP/public/alto/_framework/";; esac; done)

cp "$HERE/alto.js" "$APP/src/vm/emulators/alto.js"
printf '\000asm\001\000\000\000' > "$APP/src/vm/emulators/alto.wasm"

FILES="$APP/vms/alto-bravox/files"
rm -rf "$FILES"
mkdir -p "$FILES/ROM"
cp -R "$WEB/roms/AltoII" "$FILES/ROM/AltoII"
cp "$WEB/roms/ACSOURCE.NEW" "$WEB/roms/ACSOURCE.OLD" "$FILES/ROM/"
cp "$WEB/disks/bravox54.dsk" "$FILES/disk0.dsk"
echo "installed into $APP"
