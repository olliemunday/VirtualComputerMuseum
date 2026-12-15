# cd-1 compact disc

Real-world compact disc model and label variants.

## Physical size

The Unity asset is the same file as the source FBX:

```text
models/components/cd-1/compact-disc_001.fbx
RetroPCSimulator/Assets/Models/Media/cd-1/compact-disc_001.fbx
```

It is authored at:

| Measurement | Value |
|---|---|
| Outer diameter | 120.0 mm |
| Centre hole | 15.0 mm |
| Thickness | 1.2 mm |

Unity imports it with `globalScale: 1` and a clean default rotation of
`X=-90, Y=0, Z=0` (disc lying flat). Do not add a compensation scale or
rotation in Unity; rebuild the model instead.

## Held orientation

`MediaCarry` applies an extra `180°` roll around the disc's face normal when a
compact disc is picked up, so the printed label faces the player upright. The
shared hold pose is tuned for floppy media; adjust `compactDiscHoldRoll` on the
player's `MediaCarry` component to change only the disc.

## Rebuild the model

Requires Blender (`blender` on `PATH`):

```bash
blender -b --python models/components/cd-1/source/build-model.py
```

This reads the seed FBX, applies the radial normalisation, saves
`source/compact-disc.blend`, writes the source FBX, and copies it into
`RetroPCSimulator/Assets/Models/Media/cd-1/`.

## Add a label variant

1. Put the label photo in `models/components/cd-1/variants/`.
2. Generate the texture atlas (the label is fitted into the printed-face UV
   circle; UVs and the physical disc are untouched):

```bash
blender -b --python models/components/cd-1/source/build-label-texture.py -- \
    --label models/components/cd-1/variants/my-label.jpg \
    --name my-label
```

The output is `RetroPCSimulator/Assets/Models/Media/cd-1/variants/my-label.png`.

3. In Unity run **Retro PC > Build Compact Disc Variants**.

This creates:

```text
Assets/Models/Media/cd-1/Materials/Compact Disc - <Name>.mat
Assets/Prefabs/Media/Compact Disc - <Name>.prefab
```

Add an optional display name to
`Assets/Models/Media/cd-1/variants/display-names.txt`:

```text
my-label=My Label
```

Otherwise the file name is title-cased automatically.

Variant materials keep the label side non-metallic (printed lacquer) so the
artwork reads under the scene lighting; the base disc material stays metallic
for the reflective data side.

Re-running the menu updates existing materials and prefabs in place. If you
rebuild the base `Compact Disc` prefab, run the variant menu afterwards so the
variants pick up the new base structure.
