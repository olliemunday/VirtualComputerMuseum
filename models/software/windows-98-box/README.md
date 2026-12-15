# Microsoft Windows 98 retail box (North America, 1998)

First Edition, full retail CD, **for PCs without Windows**. The box, guide, paper CD sleeve and media are separate meshes. The art is redrawn from references; no reference photos or photographed product keys are used as textures. See [reference notes](reference/README.md).

Virtual Computer Museum lists it under **Library > Objects > Windows 98**. It uses the same shared carton script as the earlier boxes: open the lid and dust flaps, take out the guide or sleeve, slide the CD out of its sleeve, take either disk into the hand, and use **Pack away** to return loose contents and close the carton. The installation CD and startup floppy are real images, not decorative placeholders; no product key is supplied.

## Source and outputs

- `windows-98-box.blend`: editable, packed Blender project, closed at rest.
- `windows-98-box.glb`: embedded textures, Y up, +Z front, bottom centre at origin, metres. The model is copied to `3d-web/public/` for packaging.
- `renders/`: closed front, rear, three-quarter, and open contents views. These poses do not change the packed model.
- `3d-web/packages/windows-98-box/`: manifest, behavior and local media. Built output: `3d-web/public/packages/windows-98-box.cpkg`.

## Rebuild

From this folder, with Cairo installed and Blender 5.2 available:

```sh
uv run --no-project --with pillow --with cairosvg --with numpy python scripts/artwork.py
blender -b --factory-startup --python-exit-code 1 -P scripts/build.py
python3 ../../../3d-web/packages/build.py
../../../3d-web/build.sh
```

On Homebrew macOS, set `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` for the artwork command if Cairo cannot be found. Artwork generation reuses the Windows 95 project's bundled typefaces and 1987 Microsoft SVG. The package build expects `cd.iso` and `boot-floppy.img` in its package source directory; provenance is in the reference notes.

The carton is approximately **203 × 254 × 51 mm** (width × height × depth). The top has a back hinge, tuck tongue and two side dust flaps. The folded-cardboard riser/stiffener is static. The CD is a child of the sleeve and slides along its local +Y axis in the GLB; the floppy has separate label and shutter nodes. No shrinkwrap, full manual page reproduction, or unverified loose inserts are included.
