"""ELONEX late-1990s CRT, modeled from the supplied five photographs.
Blender 5.2.1 LTS / Python 3.13. All mesh creation uses bpy.data or bmesh.
Coordinates: X right, Y rear, Z up. Front faces negative Y. Units are metres.
"""
import bpy
import bmesh
import math
import json
import sys
from pathlib import Path
from mathutils import Euler, Vector

MM = 0.001

# Cabinet and ergonomic envelope (dimensions inferred from the photographs).
MONITOR_WIDTH = 400 * MM
MONITOR_HEIGHT = 323.25 * MM
MONITOR_DEPTH = 400 * MM
CABINET_BOTTOM_Z = 100 * MM
CABINET_TOP_Z = CABINET_BOTTOM_Z + MONITOR_HEIGHT
CABINET_CENTER_Z = (CABINET_BOTTOM_Z + CABINET_TOP_Z) / 2
FRONT_Y = -200 * MM
REAR_Y = 200 * MM
CABINET_SEAM_Y = -130 * MM
CABINET_SEAM_WIDTH = 1.0 * MM
BEZEL_CORNER_RADIUS = 11 * MM
BEZEL_EDGE_RADIUS = 4 * MM
REAR_SHELL_WIDTH = 370 * MM
REAR_SHELL_RADIUS = 15 * MM
SHELL_TOP_SHOULDER_Y = -6 * MM
SHELL_TOP_SHOULDER_Z = 371 * MM
SHELL_LOWER_SHOULDER_Z = 126 * MM
SHELL_REAR_WIDTH = 326 * MM
SHELL_REAR_TOP_Z = 350 * MM
SHELL_REAR_BOTTOM_Z = 138 * MM
SHELL_REAR_RADIUS = 18 * MM
LOWER_TRAY_WIDTH = 337 * MM
LOWER_TRAY_DEPTH = 364 * MM
LOWER_TRAY_FRONT_Y = -197.5 * MM
LOWER_TRAY_BOTTOM_Z = 78 * MM
TRAY_REAR_LIFT = 24 * MM
TRAY_REAR_SWEEP_START_Y = 16 * MM
TRAY_REAR_Y = 196 * MM
REAR_BAY_FLOOR_LIFT = 18 * MM
SHELL_WALL_THICKNESS = 3.0 * MM
SHELL_EDGE_RADIUS = 0.45 * MM
SHELL_REAR_EDGE_RADIUS = 9 * MM
SHELL_REAR_ROLL_SEGMENTS = 12
SHELL_BOOLEAN_WELD_TOLERANCE = 0.001 * MM
LOFT_SAMPLES_PER_SPAN = 28
LOFT_CORNER_SEGMENTS = 10

# Screen, recessed surround, single-surface glass, and separate display.
SCREEN_OPENING_WIDTH = 330 * MM
SCREEN_INNER_WIDTH = 309 * MM
SCREEN_INNER_HEIGHT = SCREEN_INNER_WIDTH * 3 / 4
SCREEN_OPENING_HEIGHT = SCREEN_INNER_HEIGHT + (SCREEN_OPENING_WIDTH-SCREEN_INNER_WIDTH)
SCREEN_OPENING_CENTER_Z = CABINET_CENTER_Z
SCREEN_RECESS_DEPTH = 17 * MM
SCREEN_INNER_RADIUS = 8 * MM
SCREEN_OUTER_RADIUS = 12 * MM
SCREEN_BEZEL_OVERLAP = 4 * MM
SCREEN_FACE_WIDTH = SCREEN_INNER_WIDTH + 2*SCREEN_BEZEL_OVERLAP
SCREEN_FACE_HEIGHT = SCREEN_INNER_HEIGHT + 2*SCREEN_BEZEL_OVERLAP
SCREEN_CENTER_Y = FRONT_Y + 9 * MM
SCREEN_HORIZONTAL_RADIUS = 1030 * MM
SCREEN_VERTICAL_RADIUS = 1200 * MM
SCREEN_GRID_X = 48
SCREEN_GRID_Z = 40
DISPLAY_GLASS_GAP = 2 * MM
DISPLAY_OFFSET_TOLERANCE = 0.0001 * MM

# Side and rear ventilation, including actual cut-through slots.
SIDE_VENT_LENGTH = 160 * MM
SIDE_VENT_HEIGHT = 2.7 * MM
SIDE_VENT_COUNT = 6
SIDE_VENT_ROW_PITCH = 6.2 * MM
SIDE_VENT_COLUMNS = 8
SIDE_VENT_COLUMN_PITCH = SIDE_VENT_LENGTH / SIDE_VENT_COLUMNS
SIDE_VENT_BRIDGE = 1.4 * MM
SIDE_VENT_SLOT_LENGTH = SIDE_VENT_COLUMN_PITCH - SIDE_VENT_BRIDGE
SIDE_VENT_START_Y = 5 * MM
SIDE_VENT_CENTER_Z = 171 * MM
SIDE_VENT_BACKING_DEPTH = 28 * MM
SIDE_VENT_SLOPE_DEGREES = 5.0
SIDE_VENT_ANGLE = math.radians(SIDE_VENT_SLOPE_DEGREES)
SIDE_VENT_CUT_DEPTH = 42 * MM
SIDE_VENT_BACKING_HEIGHT = (SIDE_VENT_COUNT - 1) * SIDE_VENT_ROW_PITCH + SIDE_VENT_HEIGHT
REAR_VENT_AREA_WIDTH = 245 * MM
REAR_VENT_COLUMNS = 28
REAR_VENT_COLUMN_PITCH = REAR_VENT_AREA_WIDTH / REAR_VENT_COLUMNS
REAR_VENT_WIDTH = 4.0 * MM
REAR_VENT_UPPER_Z = 302 * MM
REAR_VENT_LOWER_Z = 184 * MM
REAR_VENT_ROWS = 5
REAR_VENT_ROW_PITCH = 13 * MM
REAR_LOWER_ROW_PITCH = 10.5 * MM
REAR_VENT_SLOT_HEIGHT = 8.4 * MM
REAR_VENT_BANK_HEIGHT = (REAR_VENT_ROWS - 1) * REAR_VENT_ROW_PITCH + REAR_VENT_SLOT_HEIGHT + 2 * MM
REAR_TOP_ROWS = 5
REAR_TOP_SLOT_LENGTH = 3.0 * MM
REAR_TOP_SLOT_WIDTH = 5.0 * MM
REAR_TOP_Y = 185 * MM
REAR_TOP_ROW_PITCH = 8.5 * MM
VENT_CUTTER_BEVEL = 0.28 * MM
VENT_DARK_DEPTH = 23 * MM

# Base, tilt bearing, swivel, and controls.
BASE_WIDTH = 257 * MM
BASE_DEPTH = 229 * MM
BASE_THICKNESS = 10 * MM
BASE_CORNER_RADIUS = 7 * MM
BASE_EDGE_RADIUS = 1.3 * MM
BASE_CENTER_Y = -10 * MM
BASE_TOP_Z = BASE_THICKNESS
BASE_UNDERSIDE_Z = 1.2 * MM
FOOT_HEIGHT = 1.8 * MM
TILT_CENTER_Y = -12 * MM
BALL_RADIUS = 100 * MM
BALL_CENTER_Z = LOWER_TRAY_BOTTOM_Z
BALL_BOTTOM_Z = 18 * MM
BALL_TOP_Z = LOWER_TRAY_BOTTOM_Z + 1 * MM
SOCKET_INNER_RADIUS = 101 * MM
SOCKET_TOP_Z = 43 * MM
JOINT_HEIGHT_SCALE = 0.5
SWIVEL_DIAMETER = 194 * MM
SOCKET_OUTER_RADIUS = SWIVEL_DIAMETER / 2
SWIVEL_BOTTOM_Z = BASE_TOP_Z - 0.8 * MM
SWIVEL_TOP_Z = SOCKET_TOP_Z
SWIVEL_HEIGHT = SWIVEL_TOP_Z - SWIVEL_BOTTOM_Z
SOCKET_BOTTOM_Z = SWIVEL_BOTTOM_Z
MONITOR_LOWERED_Z = (BALL_TOP_Z - SOCKET_TOP_Z) * (1 - JOINT_HEIGHT_SCALE)
SOCKET_EDGE_RADIUS = 0.55 * MM
FRICTION_SEAM_Z = SOCKET_TOP_Z + 0.3 * MM
FRICTION_SEAM_RADIUS = 0.38 * MM
FRICTION_SEAM_PROUD = 0.12 * MM
BALL_PROFILE_SEGMENTS = 48
SOCKET_PROFILE_SEGMENTS = 32
REVOLVED_SEGMENTS = 160
REVOLVED_WELD_TOLERANCE = 0.000001 * MM
FRICTION_SEAM_SEGMENTS = 192
FRICTION_SEAM_CROSS_SEGMENTS = 24
CONTROL_PANEL_WIDTH = 302 * MM
CONTROL_PANEL_HEIGHT = 21 * MM
CONTROL_PANEL_DEPTH = 9.0 * MM
CONTROL_PANEL_Z = 91.5 * MM
CONTROL_FACE_Y = LOWER_TRAY_FRONT_Y + 1.4 * MM
CONTROL_PANEL_Y = CONTROL_FACE_Y + CONTROL_PANEL_DEPTH / 2
CONTROL_BUTTON_RADIUS = 5.2 * MM
CONTROL_BUTTON_DEPTH = 2.3 * MM
CONTROL_POWER_WIDTH = 27 * MM
CONTROL_POWER_HEIGHT = 13 * MM
CONTROL_POWER_DEPTH = 6.2 * MM
CONTROL_POWER_TRAVEL_MM = 2.4
CONTROL_LED_RADIUS = 1.05 * MM
CONTROL_LABEL_SIZE = 2.8 * MM
BUTTON_POSITIONS = (-67 * MM, -31 * MM)

# Front badge and printed legends.
BADGE_WIDTH = 38 * MM
BADGE_ASPECT_RATIO = 1266 / 508
BADGE_HEIGHT = BADGE_WIDTH / BADGE_ASPECT_RATIO
BADGE_Z = CABINET_BOTTOM_Z + 18.5 * MM
BADGE_THICKNESS = 0.65 * MM
BADGE_PLATE_BORDER = 0.7 * MM
LABEL_WIDTH = 103 * MM
LABEL_HEIGHT = 49 * MM
LABEL_Y = 200.8 * MM
LABEL_Z = 240 * MM
LABEL_THICKNESS = 0.16 * MM
TEXT_RELIEF = 0.06 * MM

# Rear connector panel.
REAR_PANEL_WIDTH = 296 * MM
REAR_PANEL_HEIGHT = 69 * MM
REAR_PANEL_Z = 120 * MM
REAR_PANEL_FACE_Y = 185 * MM
IEC_WIDTH = 38 * MM
IEC_HEIGHT = 28 * MM
IEC_X = 85 * MM
IEC_Z = 125 * MM
IEC_HOUSING_DEPTH = 13.2 * MM
IEC_HOUSING_FACE_Y = REAR_PANEL_FACE_Y + 1.55 * MM
IEC_HOUSING_BACK_Y = IEC_HOUSING_FACE_Y - IEC_HOUSING_DEPTH
IEC_RECESS_DEPTH = 8 * MM
IEC_WALL = 3.2 * MM
IEC_PIN_WIDTH = 2.0 * MM
IEC_PIN_HEIGHT = 7.0 * MM
IEC_PIN_DEPTH = 6.0 * MM
DE9_X = -31 * MM
DB25_X = -88 * MM
DSUB_Z = 125 * MM
DSUB_PANEL_WIDTH = 51 * MM
DSUB_PANEL_HEIGHT = 41 * MM
DSUB_WIDTH = 31 * MM
DSUB_HEIGHT = 12 * MM
DSUB_SHELL_DEPTH = 7 * MM
DSUB_PIN_RADIUS = 0.72 * MM
DSUB_PIN_PITCH = 2.75 * MM
DSUB_ROW_PITCH = 3.0 * MM
DB25_SCALE_X = 1.48
CONNECTOR_SCREW_RADIUS = 2.15 * MM
CONNECTOR_SCREW_OFFSET = 20 * MM
PANEL_SCREW_RADIUS = 2.5 * MM
SCREW_HEAD_DEPTH = 1.3 * MM
SCREW_SLOT_WIDTH = 0.65 * MM
CABLE_EXIT_RADIUS = 5.8 * MM
CABLE_EXIT_X = -134 * MM
CABLE_EXIT_Z = 123 * MM

# Fasteners and assembly details.
SEAM_SHADOW_WIDTH = 0.7 * MM
CABINET_SCREW_RADIUS = 2.8 * MM
CABINET_SCREW_POSITIONS = tuple((x*MM,z*MM) for x in (-145,145) for z in (165,321))
CABINET_SCREW_Y = 201.2 * MM
MICRO_BEVEL = 0.22 * MM
CURVE_RESOLUTION = 12

# Procedural surface finish.
PLASTIC_COLOR = (0.47, 0.435, 0.320, 1.0)
PLASTIC_LIGHT_COLOR = (0.53, 0.500, 0.385, 1.0)
PLASTIC_DARK_COLOR = (0.41, 0.380, 0.280, 1.0)
PLASTIC_ROUGHNESS = 0.38
PLASTIC_GRAIN_SCALE = 2600.0
PLASTIC_GRAIN_STRENGTH = 0.13
PLASTIC_GRAIN_DISTANCE = 0.055 * MM
PLASTIC_COLOR_SCALE = 9.0
GLASS_COLOR = (0.96, 0.985, 1.0, 1.0)
GLASS_TRANSMISSION = 1.0
GLASS_ROUGHNESS = 0.13
GLASS_SPECULAR_IOR_LEVEL = 0.2
SCREEN_IOR = 1.52
SCREEN_COAT_WEIGHT = 0.03
SCREEN_COAT_ROUGHNESS = 0.20
DISPLAY_COLOR = (0.03, 0.037, 0.035, 1.0)
DISPLAY_ROUGHNESS = 0.85
DISPLAY_SPECULAR_IOR_LEVEL = 0.0
RUBBER_COLOR = (0.018, 0.021, 0.019, 1.0)
RUBBER_ROUGHNESS = 0.68
DARK_INTERIOR_COLOR = (0.025, 0.027, 0.023, 1.0)
METAL_COLOR = (0.42, 0.44, 0.43, 1.0)
METAL_ROUGHNESS = 0.28
METAL_METALLIC = 0.85
GOLD_COLOR = (0.56, 0.40, 0.14, 1.0)
LED_COLOR = (0.28, 0.31, 0.14, 1.0)
INK_COLOR = (0.24, 0.25, 0.21, 1.0)

# Presentation settings; the monitor itself contains no backdrop geometry.
RENDER_WIDTH = 1500
RENDER_HEIGHT = 1400
RENDER_SAMPLES = 96
CAMERA_ORTHO_SCALE = 0.650
CAMERA_ORTHO_SCALE_ORTHOGRAPHIC = 0.650
CAMERA_LOCATION = (-0.69, -0.93, 0.67)
CAMERA_TARGET = (0.0, 0.0, 0.225)
CAMERA_ORTHOGRAPHIC_DISTANCE = 1.0
CAMERA_FRONT_HEIGHT = 0.222
CAMERA_REAR_HEIGHT = 0.222
CAMERA_SIDE_HEIGHT = 0.222
CAMERA_VERTICAL_SHIFT = MONITOR_LOWERED_Z
LIGHT_ENERGY_KEY = 18
LIGHT_ENERGY_FILL = 9
LIGHT_ENERGY_RIM = 22
LIGHT_SIZE_KEY = 0.65
LIGHT_SIZE_FILL = 0.50
LIGHT_SIZE_RIM = 0.45
WORLD_STRENGTH = 0.20
GROUND_SIZE = 20000 * MM
GROUND_Z = -0.8 * MM

# Remaining construction dimensions, clearances, and molded detail depths.
ONE_MM = 1 * MM
TWO_MM = 2 * MM
THREE_MM = 3 * MM
FIVE_MM = 5 * MM
SEVEN_MM = 7 * MM
EIGHT_MM = 8 * MM
SCREEN_CUTTER_FRONT_OVERSHOOT = 20 * MM
SCREEN_OUTER_WELL_STEP = 3 * MM
SCREEN_CUTTER_REAR_OVERSHOOT = 26 * MM
REAR_SHELL_REAR_INSET_X = 8 * MM
REAR_SHELL_REAR_INSET_Z = 12 * MM
MINIMUM_INNER_CORNER_RADIUS = 1 * MM
CAVITY_FRONT_EXTENSION = 40 * MM
SIDE_VENT_CUTTER_OFFSET = 6 * MM
SIDE_BRIDGE_DEPTH_OFFSET = 8 * MM
VENT_BACKING_THICKNESS = 1 * MM
REAR_VENT_CUTTER_OFFSET = 5 * MM
REAR_VENT_CUTTER_DEPTH = 32 * MM
TOP_VENT_CUTTER_OFFSET = 2 * MM
TOP_VENT_CUTTER_DEPTH = 18 * MM
REAR_PANEL_SHELL_OVERLAP = 5 * MM
REAR_CLEARANCE_CENTER_INSET = 22 * MM
REAR_CLEARANCE_WIDTH_MARGIN = 8 * MM
REAR_CLEARANCE_DEPTH = 90 * MM
REAR_CLEARANCE_HEIGHT_MARGIN = 3 * MM
CABINET_SEAM_INSET = 1 * MM
SCREW_DRIVER_PROUD = 0.06 * MM
SCREW_DRIVER_DEPTH = 0.15 * MM
SCREW_DRIVER_WIDTH_FACTOR = 1.35
LOWER_TRAY_CORNER_RADIUS = 5 * MM
LOWER_TRAY_EDGE_RADIUS = 2 * MM
BASE_RUBBER_INSET = 3 * MM
BASE_RUBBER_EDGE = 0.4 * MM
SWIVEL_SHADOW_THICKNESS = 2 * MM
SWIVEL_SHADOW_EDGE = 0.6 * MM
SWIVEL_PLATTER_EDGE = 1.4 * MM
CONTROL_PANEL_CORNER_RADIUS = 3 * MM
CONTROL_PANEL_EDGE_RADIUS = 0.8 * MM
CONTROL_BEZEL_RADIUS_MARGIN = 1.1 * MM
CONTROL_BEZEL_DEPTH = 1 * MM
CONTROL_BEZEL_OFFSET = 0.5 * MM
CONTROL_BEZEL_EDGE = 0.4 * MM
CONTROL_BUTTON_OFFSET = 0.7 * MM
CONTROL_BUTTON_EDGE = 0.8 * MM
CONTROL_LEGEND_Z_OFFSET = 8 * MM
CONTROL_LEGEND_FACE_OFFSET = 0.18 * MM
POWER_BUTTON_X = 35 * MM
POWER_BUTTON_OFFSET = 1.1 * MM
POWER_BUTTON_RADIUS = 1.8 * MM
POWER_BUTTON_EDGE = 0.35 * MM
MENU_LABEL_X = -82 * MM
DIAL_CENTER_X = -111 * MM
DIAL_RADIUS = 5.4 * MM
DIAL_TICK_RADIUS = 0.33 * MM
DIAL_TICK_DEPTH = 0.12 * MM
DIAL_TICK_OFFSET = 0.16 * MM
LED_SOCKET_RADIUS_MARGIN = 0.55 * MM
LED_SOCKET_DEPTH = 0.6 * MM
LED_SOCKET_OFFSET = 0.25 * MM
LED_SOCKET_EDGE = 0.15 * MM
LED_LENS_DEPTH = 0.5 * MM
LED_LENS_OFFSET = 0.65 * MM
LED_LENS_EDGE = 0.18 * MM
DSUB_SHELL_EDGE = 0.45 * MM
REAR_PANEL_CORNER_RADIUS = 3 * MM
REAR_PANEL_EDGE_RADIUS = 0.8 * MM
IEC_CUTTER_EXTRA_DEPTH = 8 * MM
IEC_CUTTER_RADIUS = 4 * MM
IEC_CUTTER_EDGE = 0.5 * MM
IEC_BACKING_INSET = 1 * MM
IEC_BACKING_DEPTH = 1.2 * MM
IEC_BACKING_RADIUS = 3.4 * MM
IEC_BACKING_EDGE = 0.3 * MM
IEC_SURROUND_PROUD = 0.6 * MM
IEC_SURROUND_DEPTH = 5 * MM
IEC_SURROUND_RADIUS = 4 * MM
IEC_SURROUND_INNER_RADIUS = 2.5 * MM
IEC_CONTACT_SPACING = 10 * MM
IEC_GROUND_CONTACT_Z = 8 * MM
IEC_CONTACT_DEPTH = 4.5 * MM
IEC_CONTACT_EDGE = 0.3 * MM
IEC_SCREW_MARGIN = 7 * MM
IEC_SCREW_PROUD = 0.9 * MM
DSUB_FLANGE_PROUD = 0.6 * MM
DSUB_FLANGE_DEPTH = 1.3 * MM
DSUB_FLANGE_RADIUS = 1.8 * MM
DSUB_FLANGE_EDGE = 0.35 * MM
DSUB_INSERT_INSET = 1 * MM
DSUB_PIN_FACE_INSET = 0.2 * MM
DSUB_PIN_DEPTH = 1 * MM
DSUB_PIN_EDGE = 0.12 * MM
DSUB_SCREW_PROUD = 2 * MM
DSUB_LABEL_PROUD = 1.35 * MM
DSUB_LABEL_Z_OFFSET = 15.5 * MM
DSUB_LABEL_WIDTH = 34 * MM
DSUB_LABEL_HEIGHT = 8 * MM
CABLE_CUTTER_OFFSET = 3 * MM
CABLE_CUTTER_DEPTH = 18 * MM
CABLE_BACKING_OFFSET = 9 * MM
CABLE_BACKING_DEPTH = 1 * MM
SERVICE_SLOT_Z = 101 * MM
SERVICE_SLOT_WIDTH = 11 * MM
SERVICE_SLOT_DEPTH = 1 * MM
SERVICE_SLOT_HEIGHT = 3 * MM
SERVICE_SLOT_EDGE = 0.5 * MM
BADGE_BACKING_OFFSET = 0.4 * MM
BADGE_BACKING_RADIUS = 0.9 * MM
BADGE_BACKING_EDGE = 0.18 * MM
BADGE_INSET_OFFSET = 0.82 * MM
BADGE_INSET_DEPTH = 0.35 * MM
BADGE_INSET_RADIUS = 0.5 * MM
BADGE_PRINT_OFFSET = 1.02 * MM
BADGE_PRINT_INSET = 0.8 * MM
BADGE_PRINT_HEIGHT_INSET = 0.7 * MM
BADGE_CURVE_SEGMENTS = 16
LABEL_CORNER_RADIUS = 3 * MM
LABEL_EDGE_RADIUS = 0.06 * MM
LABEL_PRINT_OFFSET = 0.04 * MM
LABEL_PRINT_INSET = 1 * MM
GROUND_THICKNESS = 1 * MM

EXPECTED = {
    'front_bezel': 1,
    'rear_shell': 1,
    'glass': 1,
    'display': 1,
    'gasket': 0,
    'base': 1,
    'tilt_ball': 1,
    'friction_socket': 1,
    'front_badge': 1,
    'rear_label': 1,
    'rear_ports': 2,
    'side_vent_banks': 2,
    'rear_vent_banks': 2,
    'required_materials': 10,
    'packed_images': 2,
}

ROOT = Path(__file__).resolve().parent
TEXTURES = ROOT / 'textures'
COLLECTIONS = {}
MATERIALS = {}


def collection(name):
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    COLLECTIONS[name] = coll
    return coll


def link_object(name, data, coll):
    obj = bpy.data.objects.new(name, data)
    coll.objects.link(obj)
    return obj


def material(name, color, roughness, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = color
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    MATERIALS[name] = mat
    return mat


def setup_materials():
    plastic = material('ABS | warm aged beige', PLASTIC_COLOR, PLASTIC_ROUGHNESS)
    nodes = plastic.node_tree.nodes
    links = plastic.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Specular IOR Level'].default_value = 0.28
    coords = nodes.new('ShaderNodeTexCoord')
    coords.location = (-850, 0)
    broad = nodes.new('ShaderNodeTexNoise')
    broad.location = (-640, 160)
    broad.inputs['Scale'].default_value = PLASTIC_COLOR_SCALE
    broad.inputs['Detail'].default_value = 3.0
    broad.inputs['Roughness'].default_value = 0.65
    links.new(coords.outputs['Object'], broad.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-410, 160)
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = PLASTIC_DARK_COLOR
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = PLASTIC_LIGHT_COLOR
    links.new(broad.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    grain = nodes.new('ShaderNodeTexNoise')
    grain.location = (-640, -180)
    grain.inputs['Scale'].default_value = PLASTIC_GRAIN_SCALE
    grain.inputs['Detail'].default_value = 2.0
    links.new(coords.outputs['Object'], grain.inputs['Vector'])
    bump = nodes.new('ShaderNodeBump')
    bump.location = (-170, -100)
    bump.inputs['Strength'].default_value = PLASTIC_GRAIN_STRENGTH
    bump.inputs['Distance'].default_value = PLASTIC_GRAIN_DISTANCE
    links.new(grain.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    material('ABS | shadowed inner plastic', PLASTIC_DARK_COLOR, 0.48)
    material('Glass | CRT optical surface', GLASS_COLOR, GLASS_ROUGHNESS)
    glass = MATERIALS['Glass | CRT optical surface'].node_tree.nodes.get('Principled BSDF')
    glass.inputs['Transmission Weight'].default_value = GLASS_TRANSMISSION
    glass.inputs['IOR'].default_value = SCREEN_IOR
    glass.inputs['Specular IOR Level'].default_value = GLASS_SPECULAR_IOR_LEVEL
    glass.inputs['Coat Weight'].default_value = SCREEN_COAT_WEIGHT
    glass.inputs['Coat Roughness'].default_value = SCREEN_COAT_ROUGHNESS
    display=material('Display | default black', DISPLAY_COLOR, DISPLAY_ROUGHNESS)
    display.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=DISPLAY_SPECULAR_IOR_LEVEL
    material('Rubber | graphite', RUBBER_COLOR, RUBBER_ROUGHNESS)
    material('Interior | dark', DARK_INTERIOR_COLOR, 0.80)
    material('Metal | brushed zinc', METAL_COLOR, METAL_ROUGHNESS, METAL_METALLIC)
    material('Metal | connector gold', GOLD_COLOR, 0.26, 0.78)
    material('Metal | bright nickel', (0.52,0.55,0.58,1), 0.25, 0.88)
    material('Connector | blue nylon', (0.025,0.105,0.33,1), 0.42)
    material('Connector | black nylon', (0.017,0.019,0.021,1), 0.37)
    material('Badge | charcoal enamel', (0.085, 0.084, 0.071, 1), 0.28, 0.25)
    material('Legend | faded grey', INK_COLOR, 0.60)
    material('LED | inactive olive', LED_COLOR, 0.23)


def assign(obj, mat):
    if isinstance(mat, str):
        mat = MATERIALS[mat]
    obj.data.materials.append(mat)
    return obj


def active_only(obj):
    for selected in bpy.context.selected_objects:
        selected.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply_modifier(obj, mod):
    """Bake a modifier without bpy.ops, preserving the object's mesh identity."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    evaluated = obj.evaluated_get(depsgraph)
    baked = bpy.data.meshes.new_from_object(
        evaluated, preserve_all_data_layers=True, depsgraph=depsgraph)
    previous = obj.data
    obj.modifiers.remove(mod)
    obj.data = baked
    if previous.users == 0:
        bpy.data.meshes.remove(previous)


def bevel(obj, width, segments=3, apply=False, angle=0.35):
    mod = obj.modifiers.new('Manufactured edge radii', 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = angle
    if apply:
        apply_modifier(obj, mod)
    return mod


def weighted(obj):
    mod = obj.modifiers.new('Weighted corner normals', 'WEIGHTED_NORMAL')
    mod.keep_sharp = True
    mod.weight = 40


def shade(obj, smooth=True):
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = smooth


def cube(name, location, dimensions, mat, coll, edge=0, apply_edge=False):
    mesh = bpy.data.meshes.new(name + ' mesh')
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= dimensions[0]
        v.co.y *= dimensions[1]
        v.co.z *= dimensions[2]
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = link_object(name, mesh, coll)
    obj.location = location
    assign(obj, mat)
    if edge:
        bevel(obj, edge, apply=apply_edge)
        weighted(obj)
    return obj


def rounded_outline(width, height, radius, segments=LOFT_CORNER_SEGMENTS):
    hw = width / 2
    hh = height / 2
    r = min(radius, hw, hh)
    pts = []
    centers = ((hw-r, hh-r), (-hw+r, hh-r), (-hw+r, -hh+r), (hw-r, -hh+r))
    for c, start in zip(centers, (0, 90, 180, 270)):
        for i in range(segments + 1):
            a = math.radians(start + i * 90 / segments)
            pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    return pts


def sampled_outline(width, height, radius, straight_steps):
    corners = rounded_outline(width, height, radius)
    stride = LOFT_CORNER_SEGMENTS + 1
    points = []
    for i, p in enumerate(corners):
        points.append(p)
        if (i+1) % stride == 0:
            q = corners[(i+1) % len(corners)]
            points.extend((p[0]+(q[0]-p[0])*j/straight_steps,
                           p[1]+(q[1]-p[1])*j/straight_steps)
                          for j in range(1, straight_steps))
    return points


def outline_mesh(name, loops, mat, coll, *, closed=False, caps=(False, False), smooth=True):
    """Connect corresponding X/Y/Z sections without triangulating the perimeter."""
    n = len(loops[0])
    assert all(len(loop) == n for loop in loops)
    faces = []
    for j in range(len(loops) if closed else len(loops)-1):
        k = (j+1) % len(loops)
        faces.extend((j*n+i, j*n+(i+1)%n, k*n+(i+1)%n, k*n+i) for i in range(n))
    if caps[0]:
        faces.append(tuple(reversed(range(n))))
    if caps[1]:
        faces.append(tuple((len(loops)-1)*n+i for i in range(n)))
    mesh = bpy.data.meshes.new(name+' mesh')
    mesh.from_pydata([v for loop in loops for v in loop], [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = link_object(name, mesh, coll)
    assign(obj, mat)
    for poly in mesh.polygons:
        poly.use_smooth = smooth and len(poly.vertices) == 4
    return obj


def ring_loft(name, rings, mat, coll, cap_start=True, cap_end=True, smooth=True):
    # Each ring is (Y, X centre, Z centre, X halfwidth, Z halfheight, corner radius).
    loops = [[(x+cx,y,z+cz) for x,z in rounded_outline(hw*2,hh*2,r)]
             for y,cx,cz,hw,hh,r in rings]
    return outline_mesh(name,loops,mat,coll,caps=(cap_start,cap_end),smooth=smooth)


def rounded_box(name, location, width, height, depth, radius, mat, coll, edge=0):
    obj = ring_loft(name, [(-depth/2, 0, 0, width/2, height/2, radius),
                           (depth/2, 0, 0, width/2, height/2, radius)], mat, coll)
    obj.location = location
    if edge:
        bevel(obj, edge)
        weighted(obj)
    return obj


def boolean(obj, cutter, operation='DIFFERENCE'):
    mod = obj.modifiers.new('EXACT | ' + cutter.name, 'BOOLEAN')
    mod.operation = operation
    mod.solver = 'EXACT'
    mod.object = cutter
    apply_modifier(obj, mod)
    mesh = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def cylinder(name, location, radius, depth, mat, coll, axis='Z', vertices=64, edge=0):
    mesh = bpy.data.meshes.new(name + ' mesh')
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=vertices,
                          radius1=radius, radius2=radius, depth=depth)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = link_object(name, mesh, coll)
    obj.location = location
    if axis == 'Y':
        obj.rotation_euler[0] = math.pi/2
    elif axis == 'X':
        obj.rotation_euler[1] = math.pi/2
    assign(obj, mat)
    shade(obj)
    for poly in mesh.polygons:
        if len(poly.vertices) > 4:
            poly.use_smooth = False
    if edge:
        bevel(obj, edge)
        weighted(obj)
    return obj


def torus(name, location, major_radius, minor_radius, mat, coll, axis='Z'):
    mesh = bpy.data.meshes.new(name + ' mesh')
    bm = bmesh.new()
    # bmesh create_cone discs joined by an explicit tube are more portable than operators.
    verts = []
    faces = []
    major_segments = 72
    minor_segments = 10
    for i in range(major_segments):
        a = 2*math.pi*i/major_segments
        for j in range(minor_segments):
            b = 2*math.pi*j/minor_segments
            r = major_radius + minor_radius*math.cos(b)
            p = (r*math.cos(a), r*math.sin(a), minor_radius*math.sin(b))
            if axis == 'Y':
                p = (p[0], p[2], p[1])
            verts.append(p)
    for i in range(major_segments):
        for j in range(minor_segments):
            faces.append((i*minor_segments+j,
                          ((i+1)%major_segments)*minor_segments+j,
                          ((i+1)%major_segments)*minor_segments+(j+1)%minor_segments,
                          i*minor_segments+(j+1)%minor_segments))
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = link_object(name, mesh, coll)
    obj.location = location
    assign(obj, mat)
    shade(obj)
    return obj


def text(name, body, location, size, mat, coll, facing='FRONT', align='CENTER'):
    curve = bpy.data.curves.new(name + ' lettering', 'FONT')
    curve.body = body
    curve.align_x = align
    curve.align_y = 'CENTER'
    curve.size = size
    curve.extrude = TEXT_RELIEF
    curve.resolution_u = CURVE_RESOLUTION
    obj = link_object(name, curve, coll)
    obj.location = location
    if facing == 'FRONT':
        obj.rotation_euler = (math.pi/2, 0, 0)
    elif facing == 'REAR':
        obj.rotation_euler = (math.pi/2, 0, math.pi)
    elif facing == 'RIGHT':
        obj.rotation_euler = (math.pi/2, 0, math.pi/2)
    assign(obj, mat)
    return obj


def texture_material(name, image_path):
    mat = bpy.data.materials.new(name + ' printed texture')
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = 0.42
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(image_path), check_existing=True)
    tex.image.pack()
    mat.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def textured_plane(name, location, width, height, image_path, coll, facing='FRONT'):
    mat = texture_material(name, image_path)
    mesh = bpy.data.meshes.new(name + ' mesh')
    mesh.from_pydata([(-width/2, -height/2, 0), (width/2, -height/2, 0),
                      (width/2, height/2, 0), (-width/2, height/2, 0)], [], [(0,1,2,3)])
    mesh.update()
    uv = mesh.uv_layers.new(name='Label UV')
    for loop, coord in zip(uv.data, ((0,0), (1,0), (1,1), (0,1))):
        loop.uv = coord
    obj = link_object(name, mesh, coll)
    obj.location = location
    if facing == 'FRONT':
        obj.rotation_euler = (math.pi/2, 0, 0)
    elif facing == 'REAR':
        obj.rotation_euler = (math.pi/2, 0, math.pi)
    assign(obj, mat)
    return obj


def front_curve_y(x,z):
    """The molded face bows gently, much less than the tube itself."""
    return (FRONT_Y + 3.4*MM*(2*x/MONITOR_WIDTH)**2
            + 2.1*MM*(2*(z-CABINET_CENTER_Z)/MONITOR_HEIGHT)**2)


def screen_face_y(x,z):
    dz=z-SCREEN_OPENING_CENTER_Z
    return (SCREEN_CENTER_Y + SCREEN_HORIZONTAL_RADIUS-math.sqrt(SCREEN_HORIZONTAL_RADIUS**2-x**2)
            + SCREEN_VERTICAL_RADIUS-math.sqrt(SCREEN_VERTICAL_RADIUS**2-dz**2))


def build_front():
    coll=COLLECTIONS['01 | Cabinet and bezel']
    loops=[]

    def section(w,h,r,depth,center=CABINET_CENTER_Z):
        loops.append([(x,depth(x,z+center),z+center) for x,z in sampled_outline(w,h,r,36)])

    seam=CABINET_SEAM_Y-CABINET_SEAM_WIDTH/2
    section(MONITOR_WIDTH,MONITOR_HEIGHT,BEZEL_CORNER_RADIUS,lambda x,z: seam)
    section(MONITOR_WIDTH-1*MM,MONITOR_HEIGHT-1*MM,BEZEL_CORNER_RADIUS,lambda x,z: seam-3*MM)
    section(MONITOR_WIDTH-3*MM,MONITOR_HEIGHT-3*MM,BEZEL_CORNER_RADIUS,lambda x,z:(seam+front_curve_y(x,z))/2)
    r=BEZEL_EDGE_RADIUS
    for i in range(9):
        a=i*math.pi/16
        inset=r*(1-math.cos(a))
        section(MONITOR_WIDTH-5*MM-2*inset,MONITOR_HEIGHT-5*MM-2*inset,
                BEZEL_CORNER_RADIUS-inset,lambda x,z: front_curve_y(x,z)+r*(1-math.sin(a)))

    outer=(MONITOR_WIDTH-5*MM-2*r,MONITOR_HEIGHT-5*MM-2*r,BEZEL_CORNER_RADIUS-r)
    mouth=(SCREEN_OPENING_WIDTH+4*MM,SCREEN_OPENING_HEIGHT+4*MM,SCREEN_OUTER_RADIUS+2*MM)
    for i in range(1,13):
        t=i/12
        section(*(a+(b-a)*t for a,b in zip(outer,mouth)),front_curve_y)

    # Small molded roll at the mouth, straight draft into the tube, and a soft throat.
    for t,inset in ((0.01,0.7),(0.04,1.4),(0.09,2),(0.49,6.5),
                    (0.85,11),(0.97,12.25),(1,12.5),(1.8,12.5)):
        w=max(SCREEN_INNER_WIDTH,mouth[0]-2*inset*MM)
        h=max(SCREEN_INNER_HEIGHT,mouth[1]-2*inset*MM)
        radius=mouth[2]+(SCREEN_INNER_RADIUS-mouth[2])*min(inset/12.5,1)
        y_at=lambda x,z: (front_curve_y(x,z)+(screen_face_y(x,z)+1.1*MM-front_curve_y(x,z))*min(t,1)
                         +max(0,t-1)*SCREEN_RECESS_DEPTH)
        section(w,h,radius,y_at,SCREEN_OPENING_CENTER_Z)
    section(SCREEN_INNER_WIDTH+12*MM,SCREEN_INNER_HEIGHT+12*MM,11*MM,lambda x,z: seam-6*MM)
    section(SCREEN_INNER_WIDTH+12*MM,SCREEN_INNER_HEIGHT+12*MM,11*MM,lambda x,z: seam)
    front=outline_mesh('Cabinet | front sculpted bezel',loops,'ABS | warm aged beige',coll,closed=True)
    front['surface']='Continuous quad loft: drafted sidewalls, rolled face, recessed CRT well'
    build_glass()


def build_glass():
    coll=COLLECTIONS['02 | CRT glass']
    verts=[]
    front_normals=[]
    faces=[]
    for j in range(SCREEN_GRID_Z+1):
        v=-1+2*j/SCREEN_GRID_Z
        z=SCREEN_OPENING_CENTER_Z+v*SCREEN_FACE_HEIGHT/2
        z_relative=z-SCREEN_OPENING_CENTER_Z
        for i in range(SCREEN_GRID_X+1):
            u=-1+2*i/SCREEN_GRID_X
            x=u*SCREEN_FACE_WIDTH/2
            # Analytic compound curvature and its exact outward (-Y) normal.
            y=screen_face_y(x,z)
            slope_x=x/math.sqrt(SCREEN_HORIZONTAL_RADIUS**2-x**2)
            slope_z=z_relative/math.sqrt(SCREEN_VERTICAL_RADIUS**2-z_relative**2)
            normal_length=math.sqrt(1+slope_x**2+slope_z**2)
            front_normals.append((slope_x/normal_length,-1/normal_length,slope_z/normal_length))
            verts.append((x,y,z))
    stride=SCREEN_GRID_X+1
    for j in range(SCREEN_GRID_Z):
        for i in range(SCREEN_GRID_X):
            a=j*stride+i
            faces.append((a,a+1,a+stride+1,a+stride))
    mesh=bpy.data.meshes.new('CRT glass | single open optical surface')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    glass=link_object('CRT | glass',mesh,coll)
    assign(glass,'Glass | CRT optical surface')
    shade(glass)
    glass['surface_type']='One open compound-curved surface; no thickness, caps, or Solidify modifier'
    glass['display_aspect_ratio']='4:3'
    glass['bezel_overlap_mm']=SCREEN_BEZEL_OVERLAP/MM
    # Copy only the surface topology, then offset every vertex inward along
    # the glass normal. This is a true constant-distance display backing.
    display_mesh=mesh.copy()
    display_mesh.name='CRT display | constant normal-offset surface'
    display_mesh.materials.clear()
    for vertex,normal in zip(display_mesh.vertices,front_normals):
        vertex.co.x-=DISPLAY_GLASS_GAP*normal[0]
        vertex.co.y-=DISPLAY_GLASS_GAP*normal[1]
        vertex.co.z-=DISPLAY_GLASS_GAP*normal[2]
    display_mesh.update()
    display=link_object('CRT | display',display_mesh,coll)
    assign(display,'Display | default black')
    shade(display)
    display['default_state']='Black / unpowered; material is independently editable'
    display['glass_gap_mm']=DISPLAY_GLASS_GAP/MM
    display['offset_method']='Constant inward offset along the analytic glass surface normals'
    for obj in (glass,display):
        uv=obj.data.uv_layers.new(name='CRT 4:3')
        for loop in obj.data.loops:
            row,col=divmod(loop.vertex_index,stride)
            uv.data[loop.index].uv=(col/SCREEN_GRID_X,row/SCREEN_GRID_Z)


def rear_ring_dimensions(y):
    # The half-widths sweep inward along Y, independently of the rising belly
    # and falling roof. The rear connector face itself remains square to Y.
    keys=[(CABINET_SEAM_Y,CABINET_TOP_Z,CABINET_BOTTOM_Z,MONITOR_WIDTH/2,BEZEL_CORNER_RADIUS),
          (-108*MM,CABINET_TOP_Z-3*MM,CABINET_BOTTOM_Z+1*MM,198.5*MM,15*MM),
          (-36*MM,389*MM,116*MM,191*MM,17*MM),
          (SHELL_TOP_SHOULDER_Y,SHELL_TOP_SHOULDER_Z,SHELL_LOWER_SHOULDER_Z,REAR_SHELL_WIDTH/2,REAR_SHELL_RADIUS),
          (39*MM,366*MM,130*MM,181*MM,16*MM),
          (REAR_Y-SHELL_REAR_EDGE_RADIUS,SHELL_REAR_TOP_Z,SHELL_REAR_BOTTOM_Z,SHELL_REAR_WIDTH/2,SHELL_REAR_RADIUS)]

    def slope(i,k):
        if i==0 or i==len(keys)-1:
            return 0
        a,b,c=keys[i-1:i+2]
        m0=(b[k]-a[k])/(b[0]-a[0])
        m1=(c[k]-b[k])/(c[0]-b[0])
        return 2*m0*m1/(m0+m1) if m0*m1>0 else 0
    if y<=keys[0][0]:
        top,bottom,hw,r=keys[0][1:]
    elif y>=keys[-1][0]:
        top,bottom,hw,r=keys[-1][1:]
    else:
        for i,(a,b) in enumerate(zip(keys,keys[1:])):
            if a[0]<=y<=b[0]:
                span=b[0]-a[0]
                t=(y-a[0])/span
                u=t*t*(3-2*t)
                top,bottom,hw,r=(a[k]+(b[k]-a[k])*u
                                  +span*t*(1-t)*(slope(i,k)*(1-t)-slope(i+1,k)*t)
                                  for k in range(1,5))
                break
    return hw,(top-bottom)/2,(top+bottom)/2,r


def add_rear_roll(rings, roll=SHELL_REAR_EDGE_RADIUS):
    # A broad quarter-round rolls the side/roof/belly into the flat rear wall.
    rear_y,cx,cz,hw,hh,r=rings[-1]
    for i in range(1,SHELL_REAR_ROLL_SEGMENTS+1):
        angle=(math.pi/2)*i/SHELL_REAR_ROLL_SEGMENTS
        inset=roll*(1-math.cos(angle))
        rings.append((rear_y+roll*math.sin(angle),cx,cz,
                       hw-inset,hh-inset,max(MINIMUM_INNER_CORNER_RADIUS,r-inset)))


def side_x(y,z):
    hw,hh,cz,r=rear_ring_dimensions(y)
    q=abs(z-cz)
    if q<=hh-r: return hw
    d=min(r,q-(hh-r))
    return hw-r+math.sqrt(max(0,r*r-d*d))


def rear_z(y,x):
    hw,hh,cz,r=rear_ring_dimensions(y)
    if y>REAR_Y-SHELL_REAR_EDGE_RADIUS:
        roll=SHELL_REAR_EDGE_RADIUS
        inset=roll-math.sqrt(max(0,roll**2-(y-(REAR_Y-roll))**2))
        hw,hh,r=hw-inset,hh-inset,r-inset
    q=abs(x)
    if q<=hw-r: return cz+hh
    d=min(r,q-(hw-r))
    return cz+hh-r+math.sqrt(max(0,r*r-d*d))


def cut_batch(obj, cutters, coll, name):
    bpy.context.view_layer.update()
    vertices,faces=[],[]
    for cutter in cutters:
        start=len(vertices)
        vertices.extend(cutter.matrix_world @ v.co for v in cutter.data.vertices)
        faces.extend(tuple(start+i for i in p.vertices) for p in cutter.data.polygons)
        mesh=cutter.data
        bpy.data.objects.remove(cutter,do_unlink=True)
        bpy.data.meshes.remove(mesh)
    mesh=bpy.data.meshes.new(name+' mesh')
    mesh.from_pydata(vertices,[],faces)
    cutter=link_object(name,mesh,coll)
    boolean(obj,cutter)


def build_rear_shell():
    coll=COLLECTIONS['01 | Cabinet and bezel']
    ys=[]
    y0=CABINET_SEAM_Y+CABINET_SEAM_WIDTH/2
    y1=SHELL_TOP_SHOULDER_Y
    y2=REAR_Y-SHELL_REAR_EDGE_RADIUS
    for a,b in ((y0,y1),(y1,y2)):
        for i in range(LOFT_SAMPLES_PER_SPAN):
            ys.append(a+(b-a)*i/LOFT_SAMPLES_PER_SPAN)
    ys.append(y2)
    rings=[]
    for y in ys:
        hw,hh,cz,r=rear_ring_dimensions(y)
        rings.append((y,0,cz,hw,hh,r))
    add_rear_roll(rings)
    shell=ring_loft('Cabinet | deep rear shell',rings,'ABS | warm aged beige',coll)
    # Hollow out from the hidden front while retaining a physical rear wall.
    inner=[]
    for y in ys:
        hw,hh,cz,r=rear_ring_dimensions(y)
        inner.append((y,0,cz,hw-SHELL_WALL_THICKNESS,hh-SHELL_WALL_THICKNESS,max(MINIMUM_INNER_CORNER_RADIUS,r-SHELL_WALL_THICKNESS)))
    inner[0]=(inner[0][0]-CAVITY_FRONT_EXTENSION,)+inner[0][1:]
    add_rear_roll(inner,SHELL_REAR_EDGE_RADIUS-SHELL_WALL_THICKNESS)
    cutter=ring_loft('Rear shell cavity EXACT cutter',inner,'Interior | dark',coll)
    boolean(shell,cutter)
    # Eight long columns in six rows rising gently toward the rear (+Y).
    vent_center_y=SIDE_VENT_START_Y+SIDE_VENT_LENGTH/2
    cutters=[]
    for sign,label in ((-1,'left'),(1,'right')):
        for row in range(SIDE_VENT_COUNT):
            for col in range(SIDE_VENT_COLUMNS):
                y=SIDE_VENT_START_Y+(col+0.5)*SIDE_VENT_COLUMN_PITCH
                z=SIDE_VENT_CENTER_Z+(row-(SIDE_VENT_COUNT-1)/2)*SIDE_VENT_ROW_PITCH+math.tan(SIDE_VENT_ANGLE)*(y-vent_center_y)
                x=sign*(side_x(y,z)-SIDE_VENT_CUT_DEPTH/2+SIDE_VENT_CUTTER_OFFSET)
                cutter=cube('Side vent EXACT cutter',(x,y,z),
                            (SIDE_VENT_CUT_DEPTH,SIDE_VENT_SLOT_LENGTH,SIDE_VENT_HEIGHT),'Interior | dark',coll)
                cutter.rotation_euler[0]=SIDE_VENT_ANGLE
                cutters.append(cutter)
        backing=cube('Vent darkness | '+label,(sign*(REAR_SHELL_WIDTH/2-SIDE_VENT_BACKING_DEPTH),vent_center_y,SIDE_VENT_CENTER_Z),
                     (VENT_BACKING_THICKNESS,SIDE_VENT_LENGTH,SIDE_VENT_BACKING_HEIGHT),'Interior | dark',COLLECTIONS['03 | Ventilation'])
        backing.rotation_euler[0]=SIDE_VENT_ANGLE
    # Dense square rear perforations, in two large banks.
    for bank,zc in (('upper',REAR_VENT_UPPER_Z),('lower',REAR_VENT_LOWER_Z)):
        pitch=REAR_VENT_ROW_PITCH if bank=='upper' else REAR_LOWER_ROW_PITCH
        for col in range(REAR_VENT_COLUMNS):
            x=(col-(REAR_VENT_COLUMNS-1)/2)*REAR_VENT_COLUMN_PITCH
            for row in range(REAR_VENT_ROWS):
                bow=(x/(REAR_VENT_AREA_WIDTH/2))**2*4*MM
                z=zc+(row-(REAR_VENT_ROWS-1)/2)*pitch+(bow if bank=='lower' else -bow)
                cutter=cube('Rear vent EXACT cutter',(x,REAR_Y-REAR_VENT_CUTTER_OFFSET,z),
                             (REAR_VENT_WIDTH,REAR_VENT_CUTTER_DEPTH,REAR_VENT_SLOT_HEIGHT),'Interior | dark',coll)
                cutters.append(cutter)
        cube('Vent darkness | rear '+bank,(0,REAR_Y-VENT_DARK_DEPTH,zc),
             (REAR_VENT_AREA_WIDTH,VENT_BACKING_THICKNESS,REAR_VENT_BANK_HEIGHT),'Interior | dark',COLLECTIONS['03 | Ventilation'])
    # Matching top slots wrap across the curved roof at the rear.
    for col in range(REAR_VENT_COLUMNS):
        x=(col-(REAR_VENT_COLUMNS-1)/2)*REAR_VENT_COLUMN_PITCH
        for row in range(REAR_TOP_ROWS):
            y=REAR_TOP_Y-row*REAR_TOP_ROW_PITCH
            z=rear_z(y,x)
            cutter=cube('Top vent EXACT cutter',(x,y,z-TOP_VENT_CUTTER_OFFSET),
                         (REAR_TOP_SLOT_LENGTH,REAR_TOP_SLOT_WIDTH,TOP_VENT_CUTTER_DEPTH),'Interior | dark',coll)
            cutters.append(cutter)
    # The three sets of punches do not intersect, so one exact pass suffices.
    cut_batch(shell,cutters,coll,'Cabinet ventilation punches')
    # Keep the backing clear of the rear vent mouths.
    cube('Vent darkness | roof',(0,165*MM,326*MM),(251*MM,53*MM,1*MM),
         'Interior | dark',COLLECTIONS['03 | Ventilation'])
    # Open only below the rear belly; the shell must meet the connector panel's top.
    boolean(shell, rear_bay_cutter(coll))
    for x,z in CABINET_SCREW_POSITIONS:
        boolean(shell,cylinder('Case screw recess cutter',(x,REAR_Y+1.3*MM,z),3.55*MM,6.4*MM,
                               'Interior | dark',coll,'Y',32))
        screw('Rear case screw',(x,REAR_Y-1.25*MM,z),CABINET_SCREW_RADIUS,'REAR',coll)
    bm=bmesh.new()
    bm.from_mesh(shell.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=SHELL_BOOLEAN_WELD_TOLERANCE)
    duplicated=[edge for edge in bm.edges if len(edge.link_faces)>2]
    if duplicated:
        bmesh.ops.split_edges(bm,edges=duplicated)
        bmesh.ops.holes_fill(bm,edges=[edge for edge in bm.edges if edge.is_boundary],sides=0)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(shell.data)
    bm.free()
    bevel(shell,SHELL_EDGE_RADIUS,3)
    weighted(shell)
    shell['wall_thickness_mm']=SHELL_WALL_THICKNESS/MM
    shell['reference']='back.jpeg / left.jpeg / right.jpeg: curved shoulder, tapered rear funnel, rising lower belly, and through-cut vents'
    # The seam is geometric and unbroken around the cabinet sides/top/bottom.
    seam_pts=[]
    for x,z in rounded_outline(MONITOR_WIDTH-CABINET_SEAM_INSET,MONITOR_HEIGHT-CABINET_SEAM_INSET,BEZEL_CORNER_RADIUS):
        seam_pts.append((x,CABINET_SEAM_Y,z+CABINET_CENTER_Z))
    polyline('Cabinet | assembly seam',seam_pts,SEAM_SHADOW_WIDTH/2,'ABS | shadowed inner plastic',coll,True)


def polyline(name,points,radius,mat,coll,cyclic=False):
    data=bpy.data.curves.new(name+' path','CURVE')
    data.dimensions='3D'
    data.resolution_u=CURVE_RESOLUTION
    data.bevel_depth=radius
    data.bevel_resolution=3
    spline=data.splines.new('POLY')
    spline.points.add(len(points)-1)
    for p,co in zip(spline.points,points): p.co=(*co,1)
    spline.use_cyclic_u=cyclic
    obj=link_object(name,data,coll)
    assign(obj,mat)
    return obj


def screw(name,location,radius,facing,coll):
    x,y,z=location
    sign=-1 if facing=='FRONT' else 1
    head=cylinder(name+' | zinc head',(x,y,z),radius,SCREW_HEAD_DEPTH,'Metal | brushed zinc',coll,'Y',32)
    for i,(w,h) in enumerate(((radius*1.25,0.62*MM),(0.62*MM,radius*1.25))):
        cutter=cube('Driver recess',(x,y+sign*0.65*MM,z),(w,0.79*MM,h),'Interior | dark',coll)
        boolean(head,cutter)
    bevel(head,0.13*MM,3)


def rear_bay_cutter(coll):
    return rounded_box('Connector bay cavity cutter',(0,200*MM,REAR_PANEL_Z+REAR_BAY_FLOOR_LIFT/2),
                       REAR_PANEL_WIDTH,REAR_PANEL_HEIGHT-REAR_BAY_FLOOR_LIFT,48*MM,5*MM,'Interior | dark',coll)


def tray_floor_z(y):
    t=max(0,min(1,(y-TRAY_REAR_SWEEP_START_Y)/(TRAY_REAR_Y-TRAY_REAR_SWEEP_START_Y)))
    return LOWER_TRAY_BOTTOM_Z+TRAY_REAR_LIFT*t*t*(3-2*t)


def build_lower_tray():
    coll=COLLECTIONS['01 | Cabinet and bezel']
    profiles=[(LOWER_TRAY_FRONT_Y/MM,79,105,315,4),
              (-197,78.25,106,317,4.5),(-195.5,77.5,107,319,5),
              (-190,77,108,322,5.5),(-177,77,112,329,6),
              (-117,78,122,LOWER_TRAY_WIDTH/MM,6),(-30,78,139,338,6)]
    # Keep the bearing seat flat and lift the outer floor gradually over a
    # longer span so the rear tray is thinner without a sharp upswept tip.
    for i in range(25):
        t=i/24
        y=TRAY_REAR_SWEEP_START_Y+(TRAY_REAR_Y-TRAY_REAR_SWEEP_START_Y)*t
        bottom=tray_floor_z(y)
        top=(150+4*math.sin(t*math.pi/2))*MM
        profiles.append((y/MM,bottom/MM,top/MM,336-28*t,6))
    tray=ring_loft('Cabinet | lower electronics tray',[
        (y*MM,0,(bottom+top)*MM/2,w*MM/2,(top-bottom)*MM/2,r*MM)
        for y,bottom,top,w,r in profiles], 'ABS | warm aged beige',coll)
    fascia_clearance=0.45*MM
    pocket_front=LOWER_TRAY_FRONT_Y-2*MM
    pocket_back=CONTROL_FACE_Y+CONTROL_PANEL_DEPTH+0.5*MM
    boolean(tray,rounded_box('Control fascia seat cutter',(0,(pocket_front+pocket_back)/2,CONTROL_PANEL_Z),
                             CONTROL_PANEL_WIDTH+2*fascia_clearance,CONTROL_PANEL_HEIGHT+2*fascia_clearance,
                             pocket_back-pocket_front,CONTROL_PANEL_CORNER_RADIUS+fascia_clearance,
                             'Interior | dark',coll))
    boolean(tray,rear_bay_cutter(coll))
    # The bay alone stops short of the back of the IEC unit. Relieve the tray
    # locally so the nylon cavity floor, not beige ABS, is visible behind the pins.
    relief_front=IEC_HOUSING_BACK_Y-1.5*MM
    relief_back=REAR_PANEL_FACE_Y
    boolean(tray,rounded_box('IEC housing clearance cutter',(IEC_X,(relief_front+relief_back)/2,IEC_Z),
                             IEC_WIDTH+1.2*MM,IEC_HEIGHT+1.2*MM,relief_back-relief_front,
                             4.9*MM,'Interior | dark',coll))
    bevel(tray,0.65*MM,4)
    weighted(tray)


def build_controls():
    coll=COLLECTIONS['06 | Front controls']
    plastic='ABS | warm aged beige'
    dark='Rubber | graphite'
    x=POWER_BUTTON_X
    z=89.5*MM
    y=CONTROL_FACE_Y
    gap=0.65*MM
    bar=rounded_box('Controls | recessed control strip',(0,CONTROL_PANEL_Y,CONTROL_PANEL_Z),
                    CONTROL_PANEL_WIDTH,CONTROL_PANEL_HEIGHT,CONTROL_PANEL_DEPTH,CONTROL_PANEL_CORNER_RADIUS,
                    plastic,coll)
    boolean(bar,rounded_box('Power switch pocket',(x,y+2*MM,z),CONTROL_POWER_WIDTH+2*gap,
                            CONTROL_POWER_HEIGHT+2*gap,8*MM,POWER_BUTTON_RADIUS+gap,dark,coll))
    for px in BUTTON_POSITIONS:
        boolean(bar,cylinder('Adjustment pocket',(px,y,z),4.75*MM,5*MM,dark,coll,'Y',32))
    led_x=x+24*MM
    boolean(bar,cylinder('Standby lens recess',(led_x,y,z),1.55*MM,3*MM,dark,coll,'Y',24))
    bevel(bar,0.32*MM,4)
    weighted(bar)

    rounded_box('Controls | power switch seat',(x,y+6.15*MM,z),CONTROL_POWER_WIDTH+1.2*MM,
                CONTROL_POWER_HEIGHT+1.2*MM,0.9*MM,POWER_BUTTON_RADIUS+gap,dark,coll,0.2*MM)
    # Period CRT power keys are broad, proud rectangular plungers rather than
    # the small oval caps used by later LCD displays.
    cap_rest_y=y-0.55*MM
    cap=rounded_box('Controls | push power button',(x,cap_rest_y,z),CONTROL_POWER_WIDTH,
                    CONTROL_POWER_HEIGHT,CONTROL_POWER_DEPTH,POWER_BUTTON_RADIUS,plastic,coll,POWER_BUTTON_EDGE)
    cap['press_mm']=0.0
    cap.id_properties_ui('press_mm').update(min=0.0,max=CONTROL_POWER_TRAVEL_MM,
                                          description=f'Push the power button inward (0–{CONTROL_POWER_TRAVEL_MM:g} mm).')
    driver=cap.driver_add('location',1).driver
    driver.type='SCRIPTED'
    press=driver.variables.new()
    press.name='press'
    press.type='SINGLE_PROP'
    press.targets[0].id=cap
    press.targets[0].data_path='["press_mm"]'
    driver.expression=f'{cap_rest_y:.8f} + min(max(press, 0), {CONTROL_POWER_TRAVEL_MM}) * {MM}'

    glyph_y=-CONTROL_POWER_DEPTH/2-0.03*MM
    arc=[(2.15*MM*math.sin(a),glyph_y,2.15*MM*math.cos(a))
          for a in (math.radians(38+284*i/28) for i in range(29))]
    for mark in (polyline('Controls | power glyph arc',arc,0.18*MM,'Legend | faded grey',coll),
                 polyline('Controls | power glyph stem',[(0,glyph_y,0.70*MM),(0,glyph_y,2.65*MM)],
                          0.18*MM,'Legend | faded grey',coll)):
        mark.parent=cap
    for px,legend in zip(BUTTON_POSITIONS,('BRIGHT','CONTRAST')):
        cylinder('Controls | '+legend.lower()+' seat',(px,y+2.2*MM,z),4.7*MM,0.9*MM,dark,coll,'Y',32)
        cylinder('Controls | '+legend.lower()+' dial',(px,y-0.25*MM,z),4.05*MM,3.3*MM,plastic,coll,'Y',40,0.65*MM)
        polyline('Controls | '+legend.lower()+' index',[(px,y-1.93*MM,zz) for zz in (z+1.5*MM,z+2.8*MM)],
                 0.16*MM,'Legend | faded grey',coll)
        text('Controls | '+legend.lower()+' legend',legend,(px,y-0.10*MM,z+7.0*MM),
             2.65*MM,'Legend | faded grey',coll)
    cylinder('Controls | standby lens',(led_x,y+0.6*MM,z),1.25*MM,1.9*MM,'LED | inactive olive',coll,'Y',28,0.26*MM)


def revolved_profile(name, profile, center_y, mat, coll, segments=REVOLVED_SEGMENTS):
    """Create a closed manifold turned part from an (r,z) profile."""
    verts=[]
    faces=[]
    rings=[]
    for radius,z in profile:
        if radius == 0:
            rings.append([len(verts)])
            verts.append((0,center_y,z))
        else:
            ring=[]
            for i in range(segments):
                angle=2*math.pi*i/segments
                ring.append(len(verts))
                verts.append((radius*math.cos(angle),center_y+radius*math.sin(angle),z))
            rings.append(ring)
    for a,b in zip(rings[:-1],rings[1:]):
        if len(a)==1 and len(b)>1:
            for i in range(segments):
                faces.append((a[0],b[(i+1)%segments],b[i]))
        elif len(b)==1 and len(a)>1:
            for i in range(segments):
                faces.append((a[i],a[(i+1)%segments],b[0]))
        elif len(a)>1 and len(b)>1:
            for i in range(segments):
                j=(i+1)%segments
                faces.append((a[i],a[j],b[j],b[i]))
    mesh=bpy.data.meshes.new(name+' mesh')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=link_object(name,mesh,coll)
    assign(obj,mat)
    shade(obj)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=REVOLVED_WELD_TOLERANCE)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    return obj


def sphere_arc(radius, center_z, start_z, end_z, segments):
    """Circular latitude arc, bottom-to-top, with no angular snapping."""
    start_angle=math.asin((start_z-center_z)/radius)
    end_angle=math.asin((end_z-center_z)/radius)
    return [(radius*math.cos(start_angle+(end_angle-start_angle)*i/segments),
             center_z+radius*math.sin(start_angle+(end_angle-start_angle)*i/segments))
            for i in range(segments+1)]


def stand_torus(name, location, major_radius, minor_radius, mat, coll):
    profile=[]
    for i in range(FRICTION_SEAM_CROSS_SEGMENTS+1):
        angle=2*math.pi*i/FRICTION_SEAM_CROSS_SEGMENTS
        profile.append((major_radius+minor_radius*math.cos(angle),
                        location[2]+minor_radius*math.sin(angle)))
    return revolved_profile(name,profile,location[1],mat,coll)


def build_base():
    coll=COLLECTIONS['04 | Stand and controls']
    base=rounded_box('Stand | rounded rectangular base',(0,BASE_CENTER_Y,BASE_THICKNESS/2),
                     BASE_WIDTH,BASE_DEPTH,BASE_THICKNESS,BASE_CORNER_RADIUS,
                     'ABS | warm aged beige',coll,BASE_EDGE_RADIUS)
    # XY footprint; the local Y extrusion becomes world Z.
    base.rotation_euler[0]=math.pi/2
    base['reference']='All photographs: thin rectangular tilt/swivel pedestal'
    # A dark non-slip line is visible under the base in the front photograph.
    underside=rounded_box('Stand | non-slip underside',(0,BASE_CENTER_Y,BASE_UNDERSIDE_Z/2),
                BASE_WIDTH-BASE_RUBBER_INSET,BASE_DEPTH-BASE_RUBBER_INSET,BASE_UNDERSIDE_Z,BASE_CORNER_RADIUS,
                'Rubber | graphite',coll,BASE_RUBBER_EDGE)
    underside.rotation_euler[0]=math.pi/2
    cylinder('Stand | swivel shadow',(0,TILT_CENTER_Y,SWIVEL_BOTTOM_Z),SWIVEL_DIAMETER/2,SWIVEL_SHADOW_THICKNESS,
             'Rubber | graphite',coll,edge=SWIVEL_SHADOW_EDGE)
    # The rotating platter is a cylindrical rim with the spherical socket recessed inside.
    # Its exterior remains straight-sided; only the hidden bearing surface is spherical.
    # The cabinet rests on a broad, shallow spherical cap captured by that socket.
    ball_arc=sphere_arc(BALL_RADIUS,BALL_CENTER_Z,BALL_BOTTOM_Z,BALL_TOP_Z,BALL_PROFILE_SEGMENTS)
    ball_arc=[(radius,SOCKET_TOP_Z+(z-SOCKET_TOP_Z)*JOINT_HEIGHT_SCALE) for radius,z in ball_arc]
    ball_bottom=SOCKET_TOP_Z+(BALL_BOTTOM_Z-SOCKET_TOP_Z)*JOINT_HEIGHT_SCALE
    ball_top=SOCKET_TOP_Z+(BALL_TOP_Z-SOCKET_TOP_Z)*JOINT_HEIGHT_SCALE
    # Continue the bearing cap up to the tray instead of ending at the
    # equator of the compressed sphere and leaving the cabinet floating.
    ball_top=LOWER_TRAY_BOTTOM_Z+0.7*MM
    ball_arc += [(101.0*MM,65*MM),(103.2*MM,72*MM),(105.0*MM,ball_top)]
    ball=revolved_profile('Stand | spherical tilt ball',[(0,ball_bottom)]+ball_arc+[(0,ball_top)],
                          TILT_CENTER_Y,'ABS | warm aged beige',coll)
    ball['joint']='Lower spherical cap fixed to the monitor underside; friction-tilt bearing'
    socket_inner=sphere_arc(SOCKET_INNER_RADIUS,BALL_CENTER_Z,SOCKET_BOTTOM_Z,SOCKET_TOP_Z,SOCKET_PROFILE_SEGMENTS)
    socket_inner=[(radius,SWIVEL_BOTTOM_Z+(z-SOCKET_BOTTOM_Z)*JOINT_HEIGHT_SCALE) for radius,z in socket_inner]
    socket_top=SWIVEL_BOTTOM_Z+(SOCKET_TOP_Z-SOCKET_BOTTOM_Z)*JOINT_HEIGHT_SCALE
    socket_outer=[(SOCKET_OUTER_RADIUS,SWIVEL_BOTTOM_Z),(SOCKET_OUTER_RADIUS,socket_top)]
    socket_profile=socket_inner+list(reversed(socket_outer))+[socket_inner[0]]
    socket=revolved_profile('Stand | spherical friction socket',socket_profile,TILT_CENTER_Y,
                            'ABS | warm aged beige',coll)
    bevel(socket,SOCKET_EDGE_RADIUS,3)
    socket['running_clearance_mm']=(SOCKET_INNER_RADIUS-BALL_RADIUS)/MM
    friction_seam_z=SWIVEL_BOTTOM_Z+(FRICTION_SEAM_Z-SOCKET_BOTTOM_Z)*JOINT_HEIGHT_SCALE
    seam_radius=math.sqrt(SOCKET_INNER_RADIUS**2-(FRICTION_SEAM_Z-BALL_CENTER_Z)**2)
    stand_torus('Stand | tilt friction seam',(0,TILT_CENTER_Y,friction_seam_z),
          seam_radius+FRICTION_SEAM_PROUD,FRICTION_SEAM_RADIUS,'Rubber | graphite',coll)


def place_outline(outline,x,y,z):
    return [(x+px,y,z+pz) for px,pz in outline]


def d_outline(width,height,radius):
    return [(x*(1-0.29*(height/2-z)/width),z)
            for x,z in rounded_outline(width,height,radius,6)]


def build_dsub(name,x,z,width,height,rows,pitch,row_pitch,jack_spacing,insert_mat,coll):
    y=REAR_PANEL_FACE_Y
    nickel='Metal | bright nickel'
    outer=d_outline(width,height,1.75*MM)
    inner=d_outline(width-1.05*MM,height-1.05*MM,1.35*MM)
    flange=rounded_box(name+' | mounting flange',(x,y+0.15*MM,z),jack_spacing+7*MM,height+5.5*MM,
                       1.5*MM,2.3*MM,nickel,coll)
    boolean(flange,outline_mesh(name+' flange opening cutter',[place_outline(inner,x,yy,z) for yy in (y-2*MM,y+2*MM)],
                                nickel,coll,caps=(True,True)))
    bevel(flange,0.21*MM,3)
    shell=outline_mesh(name+' | metal D shell',
                       [place_outline(loop,x,yy,z) for loop,yy in
                        ((outer,y-1.25*MM),(outer,y+4.4*MM),(inner,y+4.4*MM),(inner,y-1.25*MM))],
                       nickel,coll,closed=True)
    bevel(shell,0.16*MM,3); weighted(shell)
    insert=outline_mesh(name+' | socket insert',[place_outline(d_outline(width-1.2*MM,height-1.2*MM,1.2*MM),x,yy,z)
                                                  for yy in (y-1.6*MM,y+2.6*MM)],
                        insert_mat,coll,caps=(True,True))
    cutters=[]
    for row,count in enumerate(rows):
        for i in range(count):
            px=x+(i-(count-1)/2)*pitch+(0.83*MM if row==1 and len(rows)==3 else 0)
            pz=z+((len(rows)-1)/2-row)*row_pitch
            rr=0.56*MM if len(rows)==3 else 0.65*MM
            cutters.append(cylinder('Contact bore cutter',(px,y+1.64*MM,pz),rr,2.68*MM,insert_mat,coll,'Y',20))
    cut_batch(insert,cutters,coll,'Female contact bores')
    bevel(insert,0.11*MM,2); insert['contact_count']=sum(rows)
    for sign in (-1,1):
        px=x+sign*jack_spacing/2
        jack=cylinder(name+' | hex jackpost',(px,y+2.05*MM,z),2.45*MM,2.8*MM,nickel,coll,'Y',6)
        boolean(jack,cylinder('Jackpost screw bore',(px,y+2.7*MM,z),0.95*MM,2.7*MM,nickel,coll,'Y',24))
        bevel(jack,0.13*MM,3)


def iec_outline(w,h,chamfer):
    return [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2-chamfer),(w/2-chamfer,h/2),
            (-w/2+chamfer,h/2),(-w/2,h/2-chamfer)]


def build_iec(coll):
    x,z,y=IEC_X,IEC_Z,REAR_PANEL_FACE_Y
    nylon='Connector | black nylon'
    body=rounded_box('IEC C14 | molded inlet housing',(x,(IEC_HOUSING_FACE_Y+IEC_HOUSING_BACK_Y)/2,z),
                     IEC_WIDTH,IEC_HEIGHT,IEC_HOUSING_DEPTH,4.3*MM,nylon,coll)
    opening=outline_mesh('IEC keyed cavity cutter',
                         [place_outline(iec_outline(w*MM,h*MM,5*MM),x,y+offset*MM,z)
                          for w,h,offset in ((26.8,18.8,-9.5),(28.8,20.3,3))],
                         nylon,coll,caps=(True,True))
    boolean(body,opening); bevel(body,0.62*MM,4); weighted(body)
    body['connector']='IEC 60320 C14 inlet — keyed cavity with three separate contacts'
    for dx,dz,reach,label in ((0,5.4,7.2,'earth'),(-6.8,-3.6,6,'neutral'),(6.8,-3.6,6,'line')):
        cube('IEC C14 | '+label+' blade',(x+dx*MM,y+(-9.8+reach/2)*MM,z+dz*MM),
             (2.0*MM,reach*MM,4*MM),'Metal | bright nickel',coll,0.32*MM)
    for sign in (-1,1):
        screw('IEC C14 | mounting screw',(x+sign*25*MM,y+0.35*MM,z),2.5*MM,'REAR',coll)


def build_rear_panel():
    coll=COLLECTIONS['05 | Rear connections and labels']
    y=REAR_PANEL_FACE_Y
    plastic='ABS | warm aged beige'
    # A molded well, with a recessed face and a visible rolled perimeter lip.
    def frame(w,h,r,yy):
        return place_outline(rounded_outline(REAR_PANEL_WIDTH+w*MM,h*MM-REAR_BAY_FLOOR_LIFT,r*MM),
                             0,yy*MM,REAR_PANEL_Z+REAR_BAY_FLOOR_LIFT/2)
    surround=outline_mesh('Rear | molded connector bay surround',
                          [frame(3,72,5.5,179),frame(3,72,5.5,194.8),
                           frame(0.15,69.15,5,196),frame(-4,65,4.7,195),
                           frame(-14,57,4.5,184),frame(-14,57,4.5,179)],plastic,coll,closed=True)
    bevel(surround,0.55*MM,3); weighted(surround)
    panel=rounded_box('Rear | connector panel',(0,y-2.25*MM,REAR_PANEL_Z+REAR_BAY_FLOOR_LIFT/2),
                       REAR_PANEL_WIDTH-9*MM,62*MM-REAR_BAY_FLOOR_LIFT,4.5*MM,5.5*MM,plastic,coll)
    vga_x,legacy_x,z=-13*MM,-91*MM,122*MM
    for x,z0,w,h,r in ((IEC_X,IEC_Z,IEC_WIDTH+0.25*MM,IEC_HEIGHT+0.25*MM,4.3*MM),
                       (vga_x,z,19*MM,10.8*MM,2.3*MM),(legacy_x,z,36*MM,10.8*MM,2.3*MM)):
        boolean(panel,rounded_box('Connector mounting cutout',(x,y,z0),w,h,13*MM,r,plastic,coll))
    bevel(panel,0.36*MM,3); weighted(panel)
    build_iec(coll)
    build_dsub('VGA | HD-15',vga_x,z,17.9*MM,9.4*MM,(5,5,5),2.29*MM,1.98*MM,
               24.99*MM,'Connector | blue nylon',coll)
    build_dsub('DB-25 | legacy connector',legacy_x,z,36.5*MM,9.4*MM,(13,12),2.77*MM,2.84*MM,
               47.0*MM,'Connector | black nylon',coll)
    for label,x,z0 in (('AC IN',IEC_X,IEC_Z+18*MM),('VGA',vga_x,z+16*MM),('DB-25',legacy_x,z+16*MM)):
        text('Rear | '+label+' legend',label,(x,y+0.10*MM,z0),4.0*MM,'Legend | faded grey',coll,'REAR')


def build_labels():
    coll=COLLECTIONS['05 | Rear connections and labels']
    badge=textured_plane('Badge | ELONEX front logotype',(0,FRONT_Y-BADGE_PRINT_OFFSET,BADGE_Z),BADGE_WIDTH,
                         BADGE_HEIGHT,TEXTURES/'front_elonex.png',coll)
    bm=bmesh.new(); bm.from_mesh(badge.data)
    bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=BADGE_CURVE_SEGMENTS,use_grid_fill=True)
    for vertex in bm.verts:
        local_x=vertex.co.x
        local_z=-vertex.co.y
        vertex.co.z=front_curve_y(local_x,BADGE_Z+local_z)-(FRONT_Y-BADGE_PRINT_OFFSET)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(badge.data); bm.free()
    shade(badge)
    # Flush printed label: the paper edge and border are in the texture, not raised geometry.
    textured_plane('Rear | ELONEX rating and serial label',(0,LABEL_Y,LABEL_Z),
                   LABEL_WIDTH-LABEL_PRINT_INSET,LABEL_HEIGHT-LABEL_PRINT_INSET,
                   TEXTURES/'rear_serial.png',coll,'REAR')


def camera(name,location,target,coll):
    data=bpy.data.cameras.new(name)
    obj=link_object(name,data,coll)
    obj.location=location
    obj.rotation_euler=(__import__('mathutils').Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    data.type='ORTHO'
    data.ortho_scale=CAMERA_ORTHO_SCALE
    data.lens=55
    data.clip_start=0.01
    data.clip_end=100
    return obj


def area_light(name,location,energy,size,target,coll,color=(1,1,1)):
    data=bpy.data.lights.new(name,'AREA')
    data.energy=energy
    data.specular_factor=0.30
    data.shape='DISK'
    data.size=size
    data.color=color
    obj=link_object(name,data,coll)
    obj.location=location
    obj.rotation_euler=(__import__('mathutils').Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj


def presentation():
    coll=COLLECTIONS['90 | Studio']
    cube('Studio | matte floor',(0,0,GROUND_Z),(GROUND_SIZE,GROUND_SIZE,GROUND_THICKNESS),
         material('Studio | neutral warm white',(0.79,0.79,0.765,1),0.82),coll)
    camera('Camera | reference three-quarter',
           (CAMERA_LOCATION[0],CAMERA_LOCATION[1],CAMERA_LOCATION[2]-CAMERA_VERTICAL_SHIFT),
           (CAMERA_TARGET[0],CAMERA_TARGET[1],CAMERA_TARGET[2]-CAMERA_VERTICAL_SHIFT),coll)
    front_height=CAMERA_FRONT_HEIGHT-CAMERA_VERTICAL_SHIFT
    rear_height=CAMERA_REAR_HEIGHT-CAMERA_VERTICAL_SHIFT
    side_height=CAMERA_SIDE_HEIGHT-CAMERA_VERTICAL_SHIFT
    front_cam=camera('Camera | front',(0,-CAMERA_ORTHOGRAPHIC_DISTANCE,front_height),(0,0,front_height),coll)
    rear_cam=camera('Camera | rear',(0,CAMERA_ORTHOGRAPHIC_DISTANCE,rear_height),(0,0,rear_height),coll)
    side_cam=camera('Camera | left',(-CAMERA_ORTHOGRAPHIC_DISTANCE,0,side_height),(0,0,side_height),coll)
    for ortho_cam in (front_cam,rear_cam,side_cam):
        ortho_cam.data.ortho_scale=CAMERA_ORTHO_SCALE_ORTHOGRAPHIC
    area_light('Softbox | key',(-0.45,-0.55,0.90),LIGHT_ENERGY_KEY,LIGHT_SIZE_KEY,CAMERA_TARGET,coll,(1.0,0.96,0.88))
    area_light('Softbox | fill',(0.55,-0.30,0.56),LIGHT_ENERGY_FILL,LIGHT_SIZE_FILL,CAMERA_TARGET,coll,(0.90,0.94,1.0))
    area_light('Softbox | rear rim',(0.15,0.45,0.82),LIGHT_ENERGY_RIM,LIGHT_SIZE_RIM,CAMERA_TARGET,coll,(1.0,0.97,0.91))
    scene=bpy.context.scene
    scene.camera=bpy.data.objects['Camera | reference three-quarter']
    scene.render.engine='CYCLES'
    scene.cycles.samples=RENDER_SAMPLES
    scene.cycles.use_denoising=True
    scene.render.resolution_x=RENDER_WIDTH
    scene.render.resolution_y=RENDER_HEIGHT
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.film_transparent=False
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(0.80,0.82,0.85,1)
    bg.inputs['Strength'].default_value=WORLD_STRENGTH
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.filepath=str(ROOT/'preview.png')
    scene.unit_settings.system='METRIC'
    scene.unit_settings.length_unit='MILLIMETERS'
    scene.unit_settings.scale_length=1.0
    scene['asset']='ELONEX 15-inch late-1990s CRT monitor'
    scene['reference_images']='source/main.jpeg; source/front.jpeg; source/back.jpeg; source/left.jpeg; source/right.jpeg'
    scene['dimensions_note']='400 mm wide, 323.25 mm high cabinet, 400 mm deep; equal 46.5 mm bezel borders around a 4:3 display'
    scene['axis_convention']='Front -Y; rear +Y; Z up; 1 BU = 1 metre'
    scene['build_script']='build_monitor.py'
    # Store reproducible source inside the native project as well.
    textblock=bpy.data.texts.new('BUILD | build_monitor.py')
    textblock.write(Path(__file__).read_text())
    # Start in the useful camera view without relying on object operators.
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.overlay.show_overlays=False


def validate_cabinet_curves():
    scene=bpy.context.scene
    depsgraph=bpy.context.evaluated_depsgraph_get()
    shell=bpy.data.objects['Cabinet | deep rear shell']
    tray=bpy.data.objects['Cabinet | lower electronics tray']
    for obj in (shell,tray):
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        manifold=all(edge.is_manifold for edge in bm.edges)
        bm.free()
        assert manifold, obj.name

    # Check the flat back between the vent banks, clear of the rating label.
    for x in (-144*MM,0,144*MM):
        found,point,_,_,obj,_=scene.ray_cast(depsgraph,Vector((x,REAR_Y+50*MM,266*MM-MONITOR_LOWERED_Z)),
                                            Vector((0,-1,0)))
        assert found and obj==shell and math.isclose(point.y,REAR_Y,abs_tol=0.1*MM)

    # Read the horizontal silhouette directly from the side walls, above the vents.
    widths=[]
    for y in (-100*MM,0,75*MM,160*MM):
        found,point,_,_,obj,_=scene.ray_cast(depsgraph,Vector((0.25,y,252*MM-MONITOR_LOWERED_Z)),
                                            Vector((-1,0,0)))
        assert found and obj==shell
        widths.append(point.x)
    assert all(a>b for a,b in zip(widths,widths[1:])) and widths[0]-widths[-1]>25*MM, widths

    # Measure the tray below the side wall, outside the tilt bearing footprint.
    for t in (0,0.5,0.95):
        y=TRAY_REAR_SWEEP_START_Y+t*(TRAY_REAR_Y-TRAY_REAR_SWEEP_START_Y)
        found,point,_,_,obj,_=scene.ray_cast(depsgraph,Vector((130*MM,y,18*MM)),Vector((0,0,1)))
        floor=tray_floor_z(y)-MONITOR_LOWERED_Z
        assert found and obj==tray and math.isclose(point.z,floor,abs_tol=0.1*MM)


def validate_controls_and_iec():
    scene=bpy.context.scene
    cap=bpy.data.objects['Controls | push power button']
    glyph=bpy.data.objects['Controls | power glyph arc']
    tray=bpy.data.objects['Cabinet | lower electronics tray']
    fascia=bpy.data.objects['Controls | recessed control strip']
    housing=bpy.data.objects['IEC C14 | molded inlet housing']
    assert glyph.parent==cap and glyph.location.length<1e-8
    assert housing.active_material.name=='Connector | black nylon'

    def hit(x,y,z,sign):
        depsgraph=bpy.context.evaluated_depsgraph_get()
        return scene.ray_cast(depsgraph,Vector((x,y,z)),Vector((0,sign,0)))

    rest_y=cap.matrix_world.translation.y
    z=cap.matrix_world.translation.z
    assert hit(CONTROL_PANEL_WIDTH/2+2*MM,-0.25,z,1)[4]==tray
    assert hit(CONTROL_PANEL_WIDTH/2-3*MM,-0.25,z,1)[4]==fascia
    for press in (0.0,CONTROL_POWER_TRAVEL_MM,0.0):
        cap['press_mm']=press
        cap.update_tag(); bpy.context.view_layer.update()
        assert math.isclose(cap.matrix_world.translation.y-rest_y,press*MM,abs_tol=1e-7)
        assert hit(POWER_BUTTON_X+8*MM,-0.25,z,1)[4]==cap

    # Sample the nylon floor between the blades, not just the raised lip.
    z=housing.matrix_world.translation.z
    for dx,dz in ((0,0),(-10,0),(10,0),(0,-7),(5,6)):
        found,point,_,_,obj,_=hit(IEC_X+dx*MM,0.25,z+dz*MM,-1)
        assert found and obj==housing and point.y<REAR_PANEL_FACE_Y-8*MM, (dx,dz,obj,point)


def census():
    MATERIALS.update({mat.name: mat for mat in bpy.data.materials})
    counts={
        'objects':len(bpy.data.objects),
        'mesh_objects':sum(o.type=='MESH' for o in bpy.data.objects),
        'vertices':sum(len(o.data.vertices) for o in bpy.data.objects if o.type=='MESH'),
        'polygons':sum(len(o.data.polygons) for o in bpy.data.objects if o.type=='MESH'),
        'materials':len(bpy.data.materials),
        'images_packed':sum(bool(i.packed_file) for i in bpy.data.images),
        'cameras':sum(o.type=='CAMERA' for o in bpy.data.objects),
        'collections':len(bpy.data.collections),
    }
    # Explicit build census: names are stable and auditable in the outliner.
    assert len([o for o in bpy.data.objects if o.name=='Cabinet | front sculpted bezel'])==EXPECTED['front_bezel']
    assert len([o for o in bpy.data.objects if o.name=='Cabinet | deep rear shell'])==EXPECTED['rear_shell']
    glass=bpy.data.objects.get('CRT | glass')
    display=bpy.data.objects.get('CRT | display')
    assert glass is not None and display is not None
    assert glass.data!=display.data
    assert glass.data.materials[0].name=='Glass | CRT optical surface'
    assert display.data.materials[0].name=='Display | default black'
    assert len(glass.data.materials)==len(display.data.materials)==1
    assert len([o for o in bpy.data.objects if o.name=='CRT | glass'])==EXPECTED['glass']
    assert len([o for o in bpy.data.objects if o.name=='CRT | display'])==EXPECTED['display']
    assert len([o for o in bpy.data.objects if o.name=='CRT | graphite perimeter gasket'])==EXPECTED['gasket']
    assert len(glass.modifiers)==0 and len(display.modifiers)==0
    assert len(glass.data.vertices)==len(display.data.vertices)
    assert len(glass.data.polygons)==SCREEN_GRID_X*SCREEN_GRID_Z
    assert len(display.data.polygons)==len(glass.data.polygons)
    assert SCREEN_INNER_WIDTH/SCREEN_INNER_HEIGHT==4/3
    assert math.isclose(SCREEN_FACE_WIDTH-SCREEN_INNER_WIDTH,2*SCREEN_BEZEL_OVERLAP,abs_tol=1e-9)
    assert math.isclose(SCREEN_FACE_HEIGHT-SCREEN_INNER_HEIGHT,2*SCREEN_BEZEL_OVERLAP,abs_tol=1e-9)
    glass_width=max(v.co.x for v in glass.data.vertices)-min(v.co.x for v in glass.data.vertices)
    glass_height=max(v.co.z for v in glass.data.vertices)-min(v.co.z for v in glass.data.vertices)
    assert math.isclose(glass_width/SCREEN_FACE_WIDTH,1,abs_tol=1e-6)
    assert math.isclose(glass_height/SCREEN_FACE_HEIGHT,1,abs_tol=1e-6)
    assert all(polygon.normal.y<0 for polygon in glass.data.polygons)
    bm=bmesh.new();bm.from_mesh(glass.data)
    assert all(edge.is_manifold or edge.is_boundary for edge in bm.edges)
    assert sum(edge.is_boundary for edge in bm.edges)==2*(SCREEN_GRID_X+SCREEN_GRID_Z)
    assert all(len(edge.link_faces)==1 for edge in bm.edges if edge.is_boundary)
    bm.free()
    for glass_vertex,display_vertex in zip(glass.data.vertices,display.data.vertices):
        assert math.isclose((display_vertex.co-glass_vertex.co).length,DISPLAY_GLASS_GAP,
                            rel_tol=0,abs_tol=DISPLAY_OFFSET_TOLERANCE)
    assert len([o for o in bpy.data.objects if o.name=='Stand | rounded rectangular base'])==EXPECTED['base']
    assert len([o for o in bpy.data.objects if o.name=='Stand | spherical tilt ball'])==EXPECTED['tilt_ball']
    assert len([o for o in bpy.data.objects if o.name=='Stand | spherical friction socket'])==EXPECTED['friction_socket']
    assert SOCKET_INNER_RADIUS > BALL_RADIUS
    assert SOCKET_OUTER_RADIUS == SWIVEL_DIAMETER / 2
    badge=bpy.data.objects.get('Badge | ELONEX front logotype')
    assert badge is not None
    assert len([o for o in bpy.data.objects if o.name=='Badge | ELONEX front logotype'])==EXPECTED['front_badge']
    badge_image=badge.active_material.node_tree.nodes.get('Image Texture').image
    assert badge_image.packed_file is not None
    assert badge_image.size[0]/badge_image.size[1]==BADGE_ASPECT_RATIO
    badge_width=max(vertex.co.x for vertex in badge.data.vertices)-min(vertex.co.x for vertex in badge.data.vertices)
    badge_height=max(vertex.co.y for vertex in badge.data.vertices)-min(vertex.co.y for vertex in badge.data.vertices)
    assert math.isclose(badge_width/badge_height,BADGE_ASPECT_RATIO,rel_tol=0.00001)
    assert len([o for o in bpy.data.objects if o.name=='Rear | ELONEX rating and serial label'])==EXPECTED['rear_label']
    assert len([o for o in bpy.data.objects if 'metal D shell' in o.name])==EXPECTED['rear_ports']
    validate_cabinet_curves()
    validate_controls_and_iec()
    assert len([o for o in bpy.data.objects if o.name.startswith('Vent darkness | ') and ('left' in o.name or 'right' in o.name)])==EXPECTED['side_vent_banks']
    assert len([o for o in bpy.data.objects if o.name.startswith('Vent darkness | rear ')])==EXPECTED['rear_vent_banks']
    assert len(MATERIALS)>=EXPECTED['required_materials']
    assert counts['images_packed']>=EXPECTED['packed_images']
    assert bpy.data.objects['VGA | HD-15 | socket insert']['contact_count']==15
    assert bpy.data.objects['DB-25 | legacy connector | socket insert']['contact_count']==25
    assert bpy.data.objects.get('Rear | serial label substrate') is None
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    assert bpy.context.scene.unit_settings.scale_length==1.0
    assert bpy.context.scene.camera is not None
    print('ASSET_CENSUS '+json.dumps(counts,sort_keys=True))
    print('CENSUS_ASSERTIONS_PASSED')


def main():
    # The connected scene was empty; remove only data belonging to that scene.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for image in list(bpy.data.images):
        if image.source == 'FILE':
            bpy.data.images.remove(image)
    for name in ('01 | Cabinet and bezel','02 | CRT glass','03 | Ventilation',
                 '04 | Stand and controls','05 | Rear connections and labels',
                 '06 | Front controls','90 | Studio'):
        collection(name)
    setup_materials()
    build_front()
    build_rear_shell()
    build_lower_tray()
    build_controls()
    build_base()
    build_rear_panel()
    build_labels()
    for coll_name in ('01 | Cabinet and bezel','02 | CRT glass','03 | Ventilation','05 | Rear connections and labels'):
        for obj in COLLECTIONS[coll_name].objects:
            obj.location.z -= MONITOR_LOWERED_Z
    for obj in COLLECTIONS['04 | Stand and controls'].objects:
        if obj.name=='Stand | spherical tilt ball':
            obj.location.z -= MONITOR_LOWERED_Z
    for obj in COLLECTIONS['06 | Front controls'].objects:
        if obj.parent is None:
            obj.location.z -= MONITOR_LOWERED_Z
    presentation()
    bpy.context.view_layer.update()
    census()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'elonex_crt_improved.blend'))

if __name__=='__main__':
    main()
