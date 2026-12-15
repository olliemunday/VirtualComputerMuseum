"""Composite a printed label into the compact-disc texture atlas.

Run from the repository root:

    blender -b --python models/components/cd-1/source/build-label-texture.py -- \
        --label models/components/cd-1/variants/win95-osr21.jpg \
        --name win95-osr2

The disc FBX maps its printed top face to a circle in the top-right quarter of
compact-disc_color.png. This script crops the label photo to the disc, fits it
to that UV circle, and writes a new full atlas so the disc material can simply
swap its base map.

Output:
    RetroPCSimulator/Assets/Models/Media/cd-1/variants/<name>.png
"""

import argparse
import math
import os
import sys

import bpy
import numpy as np

SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.dirname(SOURCE_DIR)
REPO_ROOT = os.path.normpath(os.path.join(MODEL_DIR, "..", "..", ".."))
BASE_ATLAS = os.path.join(MODEL_DIR, "textures", "compact-disc_color.png")
BASE_FBX = os.path.join(MODEL_DIR, "compact-disc_001.fbx")
OUT_DIR = os.path.join(
    REPO_ROOT,
    "RetroPCSimulator",
    "Assets",
    "Models",
    "Media",
    "cd-1",
    "variants",
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True, help="Printed-label photo")
    parser.add_argument("--name", required=True, help="Variant name / output file")
    parser.add_argument(
        "--crop",
        help="Optional square crop as x0,y0,size in source pixels",
    )
    parser.add_argument(
        "--rotate",
        type=float,
        default=0.0,
        help="Rotate the label clockwise by this many degrees before fitting",
    )
    return parser.parse_args(argv)


def load_pixels(path: str) -> np.ndarray:
    image = bpy.data.images.load(path, check_existing=False)
    # Keep the raw sRGB values; Blender would otherwise linearise them and we
    # would have to convert back on save.
    image.colorspace_settings.name = "Non-Color"
    width, height = image.size
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(height, width, 4)
    bpy.data.images.remove(image)
    return pixels[::-1]  # row 0 = top of the image


def save_pixels(path: str, pixels: np.ndarray) -> None:
    height, width = pixels.shape[:2]
    image = bpy.data.images.new(
        os.path.basename(path), width=width, height=height, alpha=True
    )
    image.colorspace_settings.name = "Non-Color"
    image.pixels = pixels[::-1].ravel().tolist()
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def uv_islands(mesh: bpy.types.Mesh) -> list[list[int]]:
    """Group faces into UV shells by shared, coincident UV edges."""
    parent = list(range(len(mesh.polygons)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(a: int, b: int) -> None:
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[root_b] = root_a

    uv_layer = mesh.uv_layers.active.data
    edge_owner: dict[tuple, int] = {}
    for polygon in mesh.polygons:
        loops = list(polygon.loop_indices)
        uvs = [
            (round(uv_layer[i].uv.x, 5), round(uv_layer[i].uv.y, 5))
            for i in loops
        ]
        for i in range(len(loops)):
            key = tuple(sorted((uvs[i], uvs[(i + 1) % len(loops)])))
            if key in edge_owner:
                union(edge_owner[key], polygon.index)
            else:
                edge_owner[key] = polygon.index

    groups: dict[int, list[int]] = {}
    for polygon in mesh.polygons:
        groups.setdefault(find(polygon.index), []).append(polygon.index)
    return list(groups.values())


def top_face_uv_circle() -> tuple[float, float, float]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=BASE_FBX)

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if len(meshes) != 1:
        raise RuntimeError(f"Expected one mesh object, found {len(meshes)}")

    mesh = meshes[0].data
    uv_layer = mesh.uv_layers.active.data

    best = None
    for faces in uv_islands(mesh):
        us, vs, zs = [], [], []
        for face_index in faces:
            polygon = mesh.polygons[face_index]
            for vertex_index in polygon.vertices:
                zs.append(mesh.vertices[vertex_index].co.z)
            for loop_index in polygon.loop_indices:
                uv = uv_layer[loop_index].uv
                us.append(uv.x)
                vs.append(uv.y)

        # The printed face is the largest UV shell on the +Z side of the disc.
        if min(zs) <= 0:
            continue
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or area > best[0]:
            best = (area, min(us), max(us), min(vs), max(vs))

    if best is None:
        raise RuntimeError("Could not find the printed top face UVs")

    _, umin, umax, vmin, vmax = best
    return (umin + umax) * 0.5, (vmin + vmax) * 0.5, (umax - umin) * 0.5


def detect_disc(pixels: np.ndarray) -> tuple[int, int, int]:
    rgb = pixels[:, :, :3]
    patch = 16
    corners = np.concatenate(
        [
            rgb[:patch, :patch].reshape(-1, 3),
            rgb[:patch, -patch:].reshape(-1, 3),
            rgb[-patch:, :patch].reshape(-1, 3),
            rgb[-patch:, -patch:].reshape(-1, 3),
        ]
    )
    background = np.median(corners, axis=0)
    distance = np.max(np.abs(rgb - background), axis=2)
    mask = distance > 0.03

    # Ignore stray specks: only keep rows/columns that carry a decent run of
    # disc pixels.
    rows = np.where(mask.sum(axis=1) > mask.shape[1] * 0.1)[0]
    cols = np.where(mask.sum(axis=0) > mask.shape[0] * 0.1)[0]
    if len(rows) == 0 or len(cols) == 0:
        raise RuntimeError("Could not find the disc in the label image")

    y0, y1 = int(rows.min()), int(rows.max()) + 1
    x0, x1 = int(cols.min()), int(cols.max()) + 1
    size = max(x1 - x0, y1 - y0)
    cx = (x0 + x1) // 2
    cy = (y0 + y1) // 2
    return cx - size // 2, cy - size // 2, size


def crop_square(pixels: np.ndarray, x0: int, y0: int, size: int) -> np.ndarray:
    height, width = pixels.shape[:2]
    out = np.zeros((size, size, 4), dtype=np.float32)
    out[:, :, 3] = 1.0

    sx0, sy0 = max(0, x0), max(0, y0)
    sx1, sy1 = min(width, x0 + size), min(height, y0 + size)
    dx0, dy0 = sx0 - x0, sy0 - y0
    out[dy0 : dy0 + sy1 - sy0, dx0 : dx0 + sx1 - sx0] = pixels[sy0:sy1, sx0:sx1]
    return out


def resize_bilinear(pixels: np.ndarray, size: int) -> np.ndarray:
    height, width = pixels.shape[:2]
    ys = (np.arange(size, dtype=np.float32) + 0.5) * height / size - 0.5
    xs = (np.arange(size, dtype=np.float32) + 0.5) * width / size - 0.5
    ys = np.clip(ys, 0, height - 1)
    xs = np.clip(xs, 0, width - 1)

    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, height - 1)
    x1 = np.minimum(x0 + 1, width - 1)
    wy = (ys - y0)[:, None, None]
    wx = (xs - x0)[None, :, None]

    top = pixels[y0][:, x0] * (1 - wx) + pixels[y0][:, x1] * wx
    bottom = pixels[y1][:, x0] * (1 - wx) + pixels[y1][:, x1] * wx
    return top * (1 - wy) + bottom * wy


def rotate_square(pixels: np.ndarray, degrees: float) -> np.ndarray:
    if abs(degrees % 360.0) < 0.001:
        return pixels
    size = pixels.shape[0]
    angle = math.radians(-degrees)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    centre = (size - 1) * 0.5

    ys, xs = np.mgrid[0:size, 0:size].astype(np.float32)
    sx = (xs - centre) * cos_a - (ys - centre) * sin_a + centre
    sy = (xs - centre) * sin_a + (ys - centre) * cos_a + centre
    sx = np.clip(np.rint(sx).astype(np.int32), 0, size - 1)
    sy = np.clip(np.rint(sy).astype(np.int32), 0, size - 1)
    return pixels[sy, sx]


def paste_circle(
    atlas: np.ndarray,
    label: np.ndarray,
    centre_u: float,
    centre_v: float,
    radius_uv: float,
) -> None:
    height, width = atlas.shape[:2]
    left = int(round((centre_u - radius_uv) * width))
    right = int(round((centre_u + radius_uv) * width))
    top = int(round((1.0 - (centre_v + radius_uv)) * height))
    bottom = int(round((1.0 - (centre_v - radius_uv)) * height))
    diameter = min(right - left, bottom - top)
    right, bottom = left + diameter, top + diameter

    label = resize_bilinear(label, diameter)
    centre = (diameter - 1) * 0.5
    ys, xs = np.mgrid[0:diameter, 0:diameter].astype(np.float32)
    distance = np.hypot(xs - centre, ys - centre)
    radius = diameter * 0.5
    alpha = np.clip((radius - distance) / 1.5 + 0.5, 0.0, 1.0)

    target = atlas[top:bottom, left:right, :3]
    blended = label[:, :, :3] * alpha[:, :, None] + target * (1 - alpha[:, :, None])
    atlas[top:bottom, left:right, :3] = blended
    atlas[top:bottom, left:right, 3] = 1.0


def main() -> None:
    args = parse_args()
    label_path = os.path.abspath(args.label)
    if not os.path.exists(label_path):
        raise FileNotFoundError(label_path)

    centre_u, centre_v, radius_uv = top_face_uv_circle()

    atlas = load_pixels(BASE_ATLAS)
    label = load_pixels(label_path)

    if args.crop:
        x0, y0, size = (int(value) for value in args.crop.split(","))
    else:
        x0, y0, size = detect_disc(label)
    label = crop_square(label, x0, y0, size)
    label = rotate_square(label, args.rotate)
    paste_circle(atlas, label, centre_u, centre_v, radius_uv)

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, args.name + ".png")
    save_pixels(out_path, atlas)

    print(
        "Wrote %s (label crop %d,%d %dpx, UV circle %.3f,%.3f r%.3f)"
        % (out_path, x0, y0, size, centre_u, centre_v, radius_uv)
    )


if __name__ == "__main__":
    main()
