#!/usr/bin/env python3
"""Links the user's own Dreamcast media (emulators/dreamcast/Dreamcast/, kept local, never copied) into 3d-web/vms/
for the app's Dreamcast VMs (3d-web/src/vms.ts), as symlinks the 3d-web server follows:

  vms/dreamcast-bios/files/dc_boot.bin, dc_flash.bin        the BIOS (DREAMCAST_BIOS: menu with an empty tray)
  vms/dreamcast-sa2/files/dc_boot.bin, dc_flash.bin, <game>.cue
  vms/dreamcast-sa2/disc/<track>.bin + <track>.json          each track as a plain-file disk: a manifest with
                                                             "file" (3d-web/src/vm/disk.ts reads it with Range
                                                             requests), so the 1.2 GB track is never duplicated

    python3 link-media.py            (re-run after moving the media; prints what it linked)
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
MEDIA = os.path.normpath(os.path.join(HERE, "..", "Dreamcast"))
VMS = os.path.normpath(os.path.join(HERE, "..", "..", "..", "3d-web", "vms"))
GAME_DIR = os.path.join(MEDIA, "sonic_adventure_2")
CHUNK = 256 * 1024


def link(target, link_path):
    os.makedirs(os.path.dirname(link_path), exist_ok=True)
    if os.path.lexists(link_path):
        os.remove(link_path)
    os.symlink(os.path.relpath(target, os.path.dirname(link_path)), link_path)
    print(f"  {os.path.relpath(link_path, VMS)} -> {os.path.relpath(target, os.path.dirname(link_path))}")


def main():
    bios = [os.path.join(MEDIA, "dc_boot.bin"), os.path.join(MEDIA, "dc_flash.bin")]
    for b in bios:
        if not os.path.isfile(b):
            raise SystemExit(f"missing {b}")
    for vm in ("dreamcast-bios", "dreamcast-sa2"):
        for b in bios:
            link(b, os.path.join(VMS, vm, "files", os.path.basename(b)))

    cue = [f for f in os.listdir(GAME_DIR) if f.endswith(".cue")][0]
    link(os.path.join(GAME_DIR, cue), os.path.join(VMS, "dreamcast-sa2", "files", cue))
    tracks = re.findall(r'FILE "([^"]+)"', open(os.path.join(GAME_DIR, cue), encoding="utf-8").read())
    for i, t in enumerate(tracks, 1):
        src = os.path.join(GAME_DIR, t)
        link(src, os.path.join(VMS, "dreamcast-sa2", "disc", t))
        manifest = {"name": t, "totalSize": os.path.getsize(src), "chunkSize": CHUNK, "chunks": [], "file": t}
        with open(os.path.join(VMS, "dreamcast-sa2", "disc", f"track{i}.json"), "w") as f:
            json.dump(manifest, f, indent=2)
        print(f"  dreamcast-sa2/disc/track{i}.json: {t} ({manifest['totalSize']} bytes)")


main()
