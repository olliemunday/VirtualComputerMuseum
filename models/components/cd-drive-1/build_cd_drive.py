"""Rebuild the editable CD drive from captured model data using Blender 5.2.

Run from this directory:
    blender -b --factory-startup --python-exit-code 1 --python build_cd_drive.py

The adjacent .json.gz contains the original topology, transforms, and shader
settings. The two original PNGs are packed into the output on each build.
An optional output path can be passed after --. Existing files are not replaced.
"""

import gzip
import json
import sys
from array import array
from itertools import chain
from math import radians
from pathlib import Path

import bpy


HERE = Path(__file__).resolve().parent


def apply(target, settings):
    for key, value in settings.items():
        setattr(target, key, value)


def restore_mesh(name, spec):
    mesh = bpy.data.meshes.new(name)
    # Preserve the exact edge and corner indices, not just the face outlines.
    mesh.vertices.add(len(spec["vertices"]))
    mesh.vertices.foreach_set("co", array("f", chain.from_iterable(spec["vertices"])))
    mesh.edges.add(len(spec["edges"]))
    mesh.edges.foreach_set("vertices", array("i", chain.from_iterable(spec["edges"])))
    mesh.loops.add(len(spec["corners"]))
    for i, key in enumerate(("vertex_index", "edge_index")):
        mesh.loops.foreach_set(key, array("i", (corner[i] for corner in spec["corners"])))
    mesh.polygons.add(len(spec["faces"]))
    mesh.polygons.foreach_set("loop_start", array("i", spec["faces"]))
    mesh.update()

    for name in spec["uv_layers"]:
        mesh.uv_layers.new(name=name, do_init=False)
    for name, (domain, kind, field, values) in spec["attrs"].items():
        attribute = mesh.attributes.get(name)
        if attribute is None:
            attribute = mesh.attributes.new(name, kind, domain)
        attribute.data.foreach_set(field, values)
    if spec["uv_active"]:
        mesh.uv_layers.active = mesh.uv_layers[spec["uv_active"]]
    for name in spec["uv_render"]:
        mesh.uv_layers[name].active_render = True
    if spec["attrs_active"]:
        mesh.attributes.active = mesh.attributes[spec["attrs_active"]]
    apply(mesh, spec["settings"])
    for key, value in spec["custom"].items():
        mesh[key] = value
    for material in spec["mats"]:
        mesh.materials.append(bpy.data.materials[material])
    mesh.update()
    return mesh


def restore_tree(tree, spec):
    tree.nodes.clear()
    nodes = {}
    for name, state in spec["nodes"].items():
        node = tree.nodes.new(state["type"])
        node.name = name
        nodes[name] = node
        apply(node, state["settings"])
        if "image" in state:
            node.image = bpy.data.images[state["image"]]
            apply(node.image_user, state["image_user"])
        if "ramp" in state:
            ramp = node.color_ramp
            ramp_spec = state["ramp"]
            apply(ramp, ramp_spec["settings"])
            for index, entry in enumerate(ramp_spec["elements"]):
                element = ramp.elements[index] if index < 2 else ramp.elements.new(entry["position"])
                apply(element, entry)
        for socket in node.inputs:
            if socket.identifier in state["inputs"]:
                socket.default_value = state["inputs"][socket.identifier]

    for source, output, target, input_ in spec["links"]:
        from_socket = next(s for s in nodes[source].outputs if s.identifier == output)
        to_socket = next(s for s in nodes[target].inputs if s.identifier == input_)
        tree.links.new(from_socket, to_socket)
    if spec["active"]:
        tree.nodes.active = nodes[spec["active"]]
    for name, node in nodes.items():
        node.select = spec["nodes"][name]["settings"]["select"]


def smooth_drive_face(mesh):
    """Smooth curved rims without rounding the panel or moving its vertices."""
    front_y = min(v.co.y for v in mesh.vertices)
    back_y = max(v.co.y for v in mesh.vertices)
    plane_tolerance = 1e-4
    # Blender's angle-based pass also enables smooth shading on every face.
    mesh.set_sharp_from_angle(angle=radians(35))
    for face in mesh.polygons:
        on_panel = abs(face.normal.y) > 0.9999 and any(
            all(abs(mesh.vertices[i].co.y - plane_y) < plane_tolerance for i in face.vertices)
            for plane_y in (front_y, back_y)
        )
        face.use_smooth = not on_panel
    mesh.update()


def restore_scene(spec):
    scene = bpy.context.scene
    scene.name = spec["name"]
    layer = bpy.context.view_layer
    layer.name = spec["layer"]
    apply(scene, spec["settings"])
    apply(scene.unit_settings, spec["units"])
    apply(scene.display_settings, spec["display"])
    apply(scene.view_settings, spec["view"])
    apply(scene.render, spec["render"])
    apply(scene.cursor, spec["cursor"])
    scene.frame_set(spec["frame"])

    for screen in bpy.data.screens:
        state = spec["viewports"].get(screen.name)
        if state is None:
            continue
        for area in screen.areas:
            if area.type == "VIEW_3D" and area.spaces.active.region_3d:
                space = area.spaces.active
                apply(space, state["settings"])
                apply(space.region_3d, state["view"])
                apply(space.shading, state["shading"])
                apply(space.overlay, state["overlay"])
                break
    if spec["active"]:
        layer.objects.active = bpy.data.objects[spec["active"]]


def rebuild(data):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    for name, spec in data["images"].items():
        image = bpy.data.images.load(str(HERE / spec["file"]))
        image.name = name
        image.colorspace_settings.name = spec["colorspace"]
        apply(image, spec["settings"])
        image.pack()
        image.filepath = "//" + spec["file"]

    for name, spec in data["materials"].items():
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        restore_tree(material.node_tree, spec["tree"])
        apply(material, spec["settings"])

    world_spec = data["world"]
    world = bpy.data.worlds.new(world_spec["name"])
    world.use_nodes = True
    apply(world, world_spec["settings"])
    restore_tree(world.node_tree, world_spec["tree"])
    scene.world = world

    meshes = {name: restore_mesh(name, spec) for name, spec in data["meshes"].items()}
    metaballs = {}
    for name, spec in data["metaballs"].items():
        meta = metaballs[name] = bpy.data.metaballs.new(name)
        apply(meta, spec["settings"])
        for settings in spec["elements"]:
            apply(meta.elements.new(type=settings["type"]), settings)
        for material in spec["mats"]:
            meta.materials.append(bpy.data.materials[material])

    collections = {name: bpy.data.collections.new(name) for name in data["collections"]}
    for name in data["root_collections"]:
        scene.collection.children.link(collections[name])
    for name, spec in data["collections"].items():
        apply(collections[name], spec["settings"])
        for child in spec["children"]:
            collections[name].children.link(collections[child])
    collections[data["root_name"]] = scene.collection

    object_data = {"MESH": meshes, "META": metaballs, "EMPTY": {None: None}}
    objects = {}
    for name, spec in data["objects"].items():
        obj = objects[name] = bpy.data.objects.new(name, object_data[spec["type"]][spec["data"]])
        for collection in spec["collections"]:
            collections[collection].objects.link(obj)

    for name, spec in data["objects"].items():
        obj = objects[name]
        if spec["parent"]:
            obj.parent = objects[spec["parent"]]
        obj.matrix_parent_inverse = spec["matrix_parent_inverse"]
        apply(obj, spec["settings"])
        for key, value in spec["custom"].items():
            obj[key] = value
        for modifier, state in spec["mods"].items():
            apply(obj.modifiers.new(modifier, state["type"]), state["settings"])
        obj.hide_set(spec["hidden"])
        obj.select_set(spec["selected"])

    smooth_drive_face(objects["Drive Face"].data)
    restore_scene(data["scene"])
    bpy.context.view_layer.update()


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(args) > 1:
        raise SystemExit("Expected at most one argument: the new .blend path")
    output = Path(args[0]).resolve() if args else HERE / "cd drive - smooth face.blend"
    if output == HERE / "cd drive.blend" or output.exists():
        raise FileExistsError(f"Refusing to replace {output}")
    if output.suffix != ".blend":
        raise ValueError("The output path must end in .blend")
    with gzip.open(HERE / "cd-drive-model.json.gz", "rt", encoding="utf-8") as source:
        rebuild(json.load(source))
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True, relative_remap=False)


if __name__ == "__main__":
    main()
