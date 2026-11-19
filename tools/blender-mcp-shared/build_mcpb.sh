#!/bin/sh
# Build blender-shared.mcpb (a zip with manifest.json at the root) for Claude's extension installer.
set -e
cd "$(dirname "$0")"
uv lock -q
rm -f blender-shared.mcpb
zip -qr blender-shared.mcpb manifest.json pyproject.toml uv.lock blender_icon.png README.md blmcp blmcp_shared \
    -x '*/__pycache__/*' '*.pyc'
echo "Built $(pwd)/blender-shared.mcpb ($(du -h blender-shared.mcpb | cut -f1))"
