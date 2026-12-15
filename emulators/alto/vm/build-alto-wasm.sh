#!/bin/sh
# Build Contralto (Xerox Alto) to .NET WASM and stage it into ../web.
# Usage: build-alto-wasm.sh [aot]   (aot = slower build, much faster emulation)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$HERE/../../../external-sources/Contralto2"
WEB="$HERE/../web"
export DOTNET_ROOT="${DOTNET_ROOT:-/opt/homebrew/opt/dotnet/libexec}"
AOT=0; [ "$1" = "aot" ] && AOT=1
cd "$HERE"
dotnet publish AltoWeb.csproj -c Release -p:AOT=$AOT -o "$HERE/build/publish"
rm -rf "$WEB/_framework"
cp -R "$HERE/build/publish/wwwroot/_framework" "$WEB/_framework"
mkdir -p "$WEB/roms" "$WEB/disks"
cp -R "$SRC/ContraltoLib/ROM/AltoII" "$SRC/ContraltoLib/ROM/AltoI" "$SRC/ContraltoLib/ROM/ACSOURCE.NEW" "$SRC/ContraltoLib/ROM/ACSOURCE.OLD" "$WEB/roms/"
for d in bcpl games bravox54 diag music animation nonprog xmsmall; do cp "$SRC/Contralto/Disks/$d.dsk" "$WEB/disks/"; done
echo "staged into $WEB"
