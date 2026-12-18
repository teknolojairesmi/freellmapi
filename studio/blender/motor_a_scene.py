"""Motor A scene: "Şekerli Çorba" (Kemal & Aylin, kitchen, Turkish dialogue, lip sync).

blender -b -P motor_a_scene.py -- --scene scenes/seker_corba.json --lipsync out/lipsync.json \
        --out frames --res 864x1536 --samples 20 [--start 1 --end 48] [--frames 30,90]

Everything (people, set, props, lights, camera cuts, acting, lip sync) is built from code,
so the same characters and the same kitchen come back in every episode.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import human  # noqa: E402
from human import lin  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--scene", default=str(HERE / "scenes" / "seker_corba.json"))
ap.add_argument("--lipsync", default="")
ap.add_argument("--out", default="/tmp/motor_a")
ap.add_argument("--res", default="864x1536")
ap.add_argument("--samples", type=int, default=20)
ap.add_argument("--start", type=int, default=0)
ap.add_argument("--end", type=int, default=0)
ap.add_argument("--frames", default="")
ap.add_argument("--no-denoise", action="store_true")
args = ap.parse_args(argv)

SCENE = json.loads(Path(args.scene).read_text(encoding="utf-8"))
FPS = SCENE.get("fps", 24)
W, H = (int(v) for v in args.res.split("x"))


def F(t):
    return int(round(t * FPS)) + 1


# ======================================================================= render setup
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, F(SCENE["seconds"]) - 1
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.engine = "CYCLES"
cy = sc.cycles
cy.device = "CPU"
cy.samples = args.samples
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.03
cy.use_denoising = not args.no_denoise
if not args.no_denoise:
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_prefilter = "ACCURATE"
cy.max_bounces = 6
cy.diffuse_bounces = 3
cy.glossy_bounces = 2
cy.transmission_bounces = 2
cy.transparent_max_bounces = 4
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.blur_glossy = 1.0
cy.sample_clamp_indirect = 8
cy.use_light_tree = True
sc.render.use_persistent_data = True  # keep the scene in memory between frames
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [
    i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items] else "None"
sc.view_settings.exposure = -0.6
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "8"
sc.render.image_settings.compression = 15

# ======================================================================= materials
def pbr(name, color, rough=0.5, metal=0.0, bump=None, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if bump:
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = bump[0]
        n.inputs["Detail"].default_value = 6
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump[1]
        nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def planks(name, c1, c2, scale=(1.0, 6.0, 1.0)):
    """Wood floor: brick texture as planks + grain noise."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.38
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (*lin(c1), 1)
    br.inputs["Color2"].default_value = (*lin(c2), 1)
    br.inputs["Mortar"].default_value = (*lin((0.18, 0.12, 0.08)), 1)
    br.inputs["Scale"].default_value = 1.6
    br.inputs["Mortar Size"].default_value = 0.004
    br.inputs["Brick Width"].default_value = 1.6
    br.inputs["Row Height"].default_value = 0.17
    grain = nt.nodes.new("ShaderNodeTexWave")
    grain.inputs["Scale"].default_value = 6
    grain.inputs["Distortion"].default_value = 8
    grain.inputs["Detail"].default_value = 4
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 0.25
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grain.inputs["Vector"])
    nt.links.new(br.outputs["Color"], mx.inputs[6])
    nt.links.new(grain.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.3
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def tiles(name, color, scale=9.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.12
    b.inputs["Coat Weight"].default_value = 0.4
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.5
    br.inputs["Color1"].default_value = (*lin(color), 1)
    br.inputs["Color2"].default_value = (*lin([c * 0.92 for c in color]), 1)
    br.inputs["Mortar"].default_value = (*lin((0.9, 0.88, 0.84)), 1)
    br.inputs["Scale"].default_value = scale
    br.inputs["Mortar Size"].default_value = 0.012
    br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Row Height"].default_value = 0.25
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (math.pi / 2, 0, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.4
    bp.invert = True
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def emit(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(color), 1)
    b.inputs["Emission Color"].default_value = (*lin(color), 1)
    b.inputs["Emission Strength"].default_value = strength
    return m


# ======================================================================= geometry helpers
def box(name, loc, size, mat, bevel=0.01, segs=2):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width, bv.segments = bevel, segs
        bv.limit_method = "ANGLE"
    o.data.materials.append(mat)
    return o


def cyl(name, loc, r, depth, mat, verts=32, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    if bevel:
        bv = o.modifiers.new("bev", "BEVEL")
        bv.width, bv.segments = bevel, 2
        bv.limit_method = "ANGLE"
        o.data.use_auto_smooth = True if hasattr(o.data, "use_auto_smooth") else None
    o.data.materials.append(mat)
    return o


def sphere(name, loc, r, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=32, ring_count=16)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def text(name, body, loc, size, mat, rot=(math.pi / 2, 0, 0)):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.data.body = body
    o.data.size = size
    o.data.align_x = "CENTER"
    o.data.align_y = "CENTER"
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/inter/Inter-Bold.ttf"):
        if os.path.exists(f):
            o.data.font = bpy.data.fonts.load(f)
            break
    o.data.extrude = 0.0005
    o.data.materials.append(mat)
    return o


# ======================================================================= the kitchen
FLOOR = planks("oak", (0.62, 0.45, 0.30), (0.55, 0.38, 0.24))
WALL = pbr("plaster", (0.93, 0.89, 0.82), 0.85, bump=(60, 0.05))
TILE = tiles("tile", (0.42, 0.62, 0.60))
CAB = pbr("cabinet", (0.52, 0.60, 0.50), 0.45, coat=0.2)
CAB_UP = pbr("cabinet_up", (0.92, 0.90, 0.85), 0.4, coat=0.2)
TOP = pbr("counter", (0.86, 0.84, 0.80), 0.18, bump=(18, 0.05), coat=0.4)
STEEL = pbr("steel", (0.8, 0.8, 0.8), 0.25, metal=1.0)
DARK = pbr("darkmetal", (0.08, 0.08, 0.09), 0.35, metal=0.6)
BRASS = pbr("brass", (0.85, 0.65, 0.35), 0.25, metal=1.0)
WOOD = pbr("wood", (0.55, 0.36, 0.22), 0.5, bump=(40, 0.1))
SOUP = pbr("soup", (0.85, 0.42, 0.15), 0.15, coat=0.5)
CERAMIC = pbr("ceramic", (0.96, 0.95, 0.92), 0.2, coat=0.3)
RED = pbr("redpot", (0.75, 0.12, 0.10), 0.3, coat=0.5)
LEAF = pbr("leaf", (0.22, 0.45, 0.18), 0.5)
TERRA = pbr("terracotta", (0.72, 0.38, 0.24), 0.7)
LABEL = pbr("label_ink", (0.15, 0.12, 0.1), 0.6)

box("floor", (0, 0, -0.01), (8, 8, 0.02), FLOOR, 0)
box("wall_back", (0, 1.35, 1.5), (8, 0.1, 3.0), WALL, 0)
box("wall_left", (-2.2, 0, 1.5), (0.1, 8, 3.0), WALL, 0)
box("ceiling", (0, 0, 2.75), (8, 8, 0.05), WALL, 0)
box("skirting", (0, 1.29, 0.05), (8, 0.02, 0.1), CAB_UP, 0.003)
# lower cabinets + counter along the back wall
box("lower_cab", (-0.2, 1.0, 0.44), (3.4, 0.6, 0.86), CAB, 0.006)
for i, x in enumerate((-1.6, -1.05, -0.5, 0.05, 0.6, 1.15)):
    box(f"door{i}", (x + 0.27, 0.695, 0.46), (0.5, 0.015, 0.72), CAB, 0.008)
    cyl(f"knob{i}", (x + 0.47, 0.682, 0.72), 0.008, 0.12, BRASS, 12, rot=(0, 0, 0))
box("counter_top", (-0.2, 0.98, 0.895), (3.45, 0.66, 0.04), TOP, 0.008)
box("backsplash", (-0.2, 1.295, 1.22), (3.45, 0.01, 0.62), TILE, 0)
# upper cabinets
box("upper_cab", (-0.55, 1.12, 1.95), (2.6, 0.35, 0.7), CAB_UP, 0.006)
for i, x in enumerate((-1.8, -1.15, -0.5, 0.15)):
    box(f"udoor{i}", (x + 0.3, 0.94, 1.95), (0.6, 0.012, 0.66), CAB_UP, 0.006)
    cyl(f"uknob{i}", (x + 0.52, 0.93, 1.7), 0.007, 0.1, BRASS, 12, rot=(0, 0, 0))
# window on the right side of the back wall
box("window_frame", (1.05, 1.3, 1.65), (0.95, 0.06, 0.85), CAB_UP, 0.01)
win = box("window_glass", (1.05, 1.28, 1.65), (0.85, 0.02, 0.75), emit("sky", (0.78, 0.88, 1.0), 1.6), 0)
box("mullion_v", (1.05, 1.27, 1.65), (0.025, 0.02, 0.75), CAB_UP, 0.003)
box("mullion_h", (1.05, 1.27, 1.65), (0.85, 0.02, 0.025), CAB_UP, 0.003)
# stove top + pot
box("hob", (-0.45, 0.98, 0.918), (0.6, 0.5, 0.008), DARK, 0.002)
for dx in (-0.14, 0.14):
    for dy in (-0.11, 0.11):
        cyl("burner", (-0.45 + dx, 0.98 + dy, 0.924), 0.06, 0.006, STEEL, 24)
pot = cyl("pot", (-0.31, 0.87, 1.02), 0.13, 0.2, RED, 48)
sol = pot.modifiers.new("solid", "SOLIDIFY")
sol.thickness = 0.008
cyl("pot_rim", (-0.31, 0.87, 1.12), 0.135, 0.012, RED, 48)
cyl("soup", (-0.31, 0.87, 1.09), 0.123, 0.01, SOUP, 48)
cyl("pot_handle_l", (-0.46, 0.87, 1.09), 0.012, 0.06, DARK, 12, rot=(0, math.pi / 2, 0))
cyl("pot_handle_r", (-0.16, 0.87, 1.09), 0.012, 0.06, DARK, 12, rot=(0, math.pi / 2, 0))
# counter props: cutting board, bread, salt, plant, kettle, jars on a shelf
box("board", (0.35, 1.02, 0.925), (0.45, 0.28, 0.025), WOOD, 0.006)
sphere("bread", (0.3, 1.02, 0.97), 0.07, pbr("bread", (0.78, 0.52, 0.25), 0.7, bump=(30, 0.3)), (1.6, 0.8, 0.6))
salt = cyl("salt", (0.62, 1.1, 0.96), 0.025, 0.09, CERAMIC, 24)
text("salt_label", "TUZ", (0.62, 1.073, 0.965), 0.018, LABEL)
cyl("plant_pot", (1.25, 1.1, 0.97), 0.07, 0.12, TERRA, 24)
for i in range(7):
    a = i / 7 * math.tau
    lf = sphere(f"leaf{i}", (1.25 + 0.06 * math.cos(a), 1.1 + 0.06 * math.sin(a), 1.1 + 0.02 * (i % 3)), 0.06, LEAF,
                (0.35, 0.9, 0.12))
    lf.rotation_euler = (0.6 * math.cos(a), 0.6 * math.sin(a), a)
sphere("kettle", (-1.25, 1.02, 1.0), 0.1, STEEL, (1, 1, 0.85))
cyl("kettle_spout", (-1.15, 1.0, 1.02), 0.012, 0.1, STEEL, 12, rot=(0, 1.0, 0))
box("shelf", (-1.3, 1.22, 1.45), (0.8, 0.16, 0.025), WOOD, 0.004)
for i, (x, col) in enumerate(((-1.55, (0.85, 0.55, 0.2)), (-1.35, (0.55, 0.25, 0.15)), (-1.15, (0.9, 0.85, 0.7)))):
    cyl(f"jar{i}", (x, 1.22, 1.53), 0.045, 0.13, pbr(f"jarc{i}", col, 0.4), 24)
    cyl(f"jarlid{i}", (x, 1.22, 1.605), 0.047, 0.02, WOOD, 24)
# fridge at the right edge, dining table in the foreground left
box("fridge", (1.75, 0.95, 0.95), (0.75, 0.7, 1.9), pbr("fridge", (0.93, 0.93, 0.92), 0.25, coat=0.5), 0.02)
cyl("fridge_handle", (1.42, 0.59, 1.1), 0.012, 0.6, STEEL, 12)
# pendant lamp
cyl("cord", (0.0, 0.3, 2.45), 0.004, 0.6, DARK, 8)
shade = cyl("shade", (0.0, 0.3, 2.12), 0.18, 0.16, pbr("shade", (0.15, 0.2, 0.22), 0.4), 32)
sphere("bulb", (0.0, 0.3, 2.04), 0.04, emit("bulb", (1.0, 0.85, 0.6), 20))

# ======================================================================= lights
world = bpy.data.worlds.new("World")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (*lin((0.75, 0.82, 0.92)), 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.12


def area(name, loc, target, energy, size, color=(1, 1, 1), shape="RECTANGLE", size_y=None):
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object
    L.name = name
    L.data.energy = energy
    L.data.shape = shape
    L.data.size = size
    if size_y:
        L.data.size_y = size_y
    L.data.color = lin(color)
    d = Vector(target) - Vector(loc)
    L.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return L


# window light (soft daylight, cool) + warm key from the lamp side + fill + rims
area("window_light", (1.05, 1.2, 1.65), (0.0, 0.2, 1.2), 140, 0.85, (0.85, 0.92, 1.0), size_y=0.75)
area("key", (-1.2, -1.0, 2.2), (0.0, 0.3, 1.4), 200, 1.4, (1.0, 0.9, 0.78))
area("fill", (1.4, -1.6, 1.5), (0.0, 0.3, 1.3), 45, 2.0, (0.9, 0.95, 1.0))
area("rim", (0.2, 1.2, 2.3), (0.0, 0.3, 1.5), 120, 1.0, (1.0, 0.95, 0.88))
bpy.ops.object.light_add(type="POINT", location=(0.0, 0.3, 2.02))
lamp = bpy.context.object
lamp.data.energy = 60
lamp.data.color = lin((1.0, 0.82, 0.6))
lamp.data.shadow_soft_size = 0.05

# ======================================================================= characters
M = "macrodetails/"
KEMAL_SPEC = {
    "targets": {M + "universal-male-young-averagemuscle-averageweight.target.gz": 0.35,
                M + "universal-male-young-averagemuscle-maxweight.target.gz": 0.65,
                M + "caucasian-male-young.target.gz": 1.0,
                M + "height/male-young-averagemuscle-maxweight-minheight.target.gz": 0.25},
    "skin": (0.80, 0.60, 0.48), "hair_color": (0.10, 0.07, 0.05), "iris": (0.35, 0.22, 0.12),
    "stubble": 0.95, "shirt": (0.30, 0.44, 0.64), "pants": (0.30, 0.28, 0.26),
    "shoes": (0.25, 0.16, 0.10), "hair_style": "painted", "balding": True, "hairline": 0.058,
}
AYLIN_SPEC = {
    "targets": {M + "universal-female-young-averagemuscle-averageweight.target.gz": 1.0,
                M + "caucasian-female-young.target.gz": 1.0},
    "skin": (0.86, 0.66, 0.54), "hair_color": (0.22, 0.12, 0.07), "iris": (0.30, 0.35, 0.18),
    "shirt": (0.72, 0.24, 0.26), "pants": (0.20, 0.22, 0.32), "shoes": (0.15, 0.12, 0.12),
    "sleeves": "long", "sleeve_len": 0.8, "hair_style": "long", "hairline": 0.058, "hair_thick": 0.014,
    "hair_offset": 0.003, "bun": True, "lip_color": (0.66, 0.24, 0.26), "nape": 0.04,
    "brow": {"thick": 0.0042, "len": 0.026, "lift": 0.021, "arch": 0.005},
}
K = human.build_character("KEMAL", KEMAL_SPEC)
A = human.build_character("AYLIN", AYLIN_SPEC)

# stage positions (feet on floor; rig z offset already set)
K["rig"].location.x, K["rig"].location.y = 0.42, 0.18
K["rig"].rotation_euler.z = math.radians(-38)  # faces Aylin, 3/4 to camera
A["rig"].location.x, A["rig"].location.y = -0.38, 0.38
A["rig"].rotation_euler.z = math.radians(32)   # faces Kemal / pot
bpy.context.view_layer.update()

PK = human.Poser(K["rig"])
PA = human.Poser(A["rig"])

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


human.Poser.local = lambda self, f, bone, axis, deg: (
    setattr(self.rig.pose.bones[bone], "rotation_quaternion", Quaternion(Vector(axis), math.radians(deg))),
    self.rig.pose.bones[bone].keyframe_insert("rotation_quaternion", frame=f))


def relaxed_fingers(P, f, curl=14):
    for s in ("L", "R"):
        for fi in range(1, 6):
            for seg in (1, 2, 3):
                bone = f"finger{fi}-{seg}.{s}"
                if bone in P.rig.pose.bones:
                    P.local(f, bone, X, curl if fi > 1 else 6)


# arm directions in the character's own space (+x = its left, -y = forward, +z = up)
DOWN_L = {"upperarm01.L": (0.2, 0.04, -1), "lowerarm01.L": (0.1, -0.3, -1)}
DOWN_R = {"upperarm01.R": (-0.2, 0.04, -1), "lowerarm01.R": (-0.1, -0.3, -1)}
T_END = SCENE["seconds"]


def arms(P, t, *poses):
    d = {}
    for p in poses:
        d.update(p)
    P.aim(F(t), d)


def head(P, t, nod, turn, tilt=0.0):
    P.set(F(t), "head", [(X, nod), (Z, turn), (Y, tilt)])
    P.set(F(t), "neck01", [(X, nod * 0.3), (Z, turn * 0.35)])


def breathe(P, t0, t1, amp=1.2, period=3.2, phase=0.0):
    t = t0
    while t <= t1:
        P.set(F(t), "spine03", [(X, amp * math.sin((t / period + phase) * math.tau))])
        t += period / 4


for P in (PK, PA):
    relaxed_fingers(P, 1)

# --- AYLIN: tastes the soup (0.2-1.3), grimace (1.2-2.5), turns to Kemal and speaks (2.7-4.6), listens
TASTE = {"upperarm01.R": (-0.3, -0.55, -0.78), "lowerarm01.R": (0.62, -0.22, 0.75)}
LIFT = {"upperarm01.R": (-0.3, -0.45, -0.85), "lowerarm01.R": (0.35, -0.75, 0.25)}
HOLD = {"upperarm01.R": (-0.22, -0.2, -0.95), "lowerarm01.R": (0.05, -0.85, -0.3)}
HIP_L = {"upperarm01.L": (0.6, 0.25, -0.78), "lowerarm01.L": (-0.6, -0.25, -0.75)}
arms(PA, 0.0, DOWN_L, HOLD)
arms(PA, 0.35, DOWN_L, LIFT)
arms(PA, 0.8, DOWN_L, TASTE)
arms(PA, 1.3, DOWN_L, TASTE)
arms(PA, 1.85, DOWN_L, LIFT)
arms(PA, 2.5, DOWN_L, HOLD)
arms(PA, 2.95, HIP_L, HOLD)
arms(PA, T_END, HIP_L, HOLD)
for t, nod, turn, tilt in ((0.0, 6, 0, 0), (0.8, 12, -4, 0), (1.3, -8, 6, -4), (1.8, -10, 10, -6),
                           (2.6, -2, 24, 4), (3.6, 2, 22, 6), (4.6, -2, 20, 2), (6.2, 4, 18, 0), (T_END, 6, 16, -3)):
    head(PA, t, nod, turn, tilt)
breathe(PA, 0, T_END, 1.0, 3.4)
human.shape(A["body"], F(0), **{"mouth_corner_puller": 0.15, "eye_left_slit": 0, "eye_right_slit": 0,
                                "nose_compression": 0, "eyebrows_left_down": 0, "eyebrows_right_down": 0,
                                "mouth_depression": 0, "eyebrows_left_inner_up": 0, "eyebrows_right_inner_up": 0})
human.shape(A["body"], F(1.15), **{"mouth_corner_puller": 0.15, "eye_left_slit": 0, "eye_right_slit": 0,
                                   "nose_compression": 0, "mouth_depression": 0})
human.shape(A["body"], F(1.45), **{"mouth_corner_puller": 0.0, "eye_left_slit": 0.8, "eye_right_slit": 0.8,
                                   "nose_compression": 0.9, "mouth_depression": 0.8,
                                   "eyebrows_left_down": 0.8, "eyebrows_right_down": 0.8})
human.shape(A["body"], F(2.4), **{"eye_left_slit": 0.5, "eye_right_slit": 0.5, "nose_compression": 0.4,
                                  "mouth_depression": 0.3, "eyebrows_left_down": 0.6, "eyebrows_right_down": 0.6})
human.shape(A["body"], F(5.2), **{"eye_left_slit": 0.1, "eye_right_slit": 0.1, "nose_compression": 0.0,
                                  "mouth_depression": 0.0, "eyebrows_left_down": 0.0, "eyebrows_right_down": 0.0,
                                  "eyebrows_left_inner_up": 0.0, "eyebrows_right_inner_up": 0.0})
human.shape(A["body"], F(7.0), **{"eyebrows_left_inner_up": 0.7, "eyebrows_right_inner_up": 0.7,
                                  "eye_left_slit": 0.3, "eye_right_slit": 0.3})

spoon = cyl("spoon_handle", (0, 0, 0), 0.005, 0.18, STEEL, 12)
bowl = sphere("spoon_bowl", (0, 0, 0.1), 0.022, STEEL, (1, 1.4, 0.3))
bowl.parent = spoon
spoon.parent = A["rig"]
spoon.parent_type = "BONE"
spoon.parent_bone = "wrist.R"
spoon.location = (0.0, 0.0, 0.0)
spoon.rotation_euler = (math.radians(-90), 0, 0)
dt = spoon.constraints.new("DAMPED_TRACK")
dt.target, dt.subtarget, dt.track_axis = A["rig"], "jaw", "TRACK_Z"
for t, v in ((0.0, 0.0), (0.35, 0.0), (0.7, 1.0), (1.5, 1.0), (1.9, 0.0)):
    dt.influence = v
    dt.keyframe_insert("influence", frame=F(t))

# --- KEMAL: proud with the jar (0-2.6), worried (2.7-4.8), explains + shrug (5.0-7.0), guilty grin
JAR_R = {"upperarm01.R": (-0.22, -0.3, -0.92), "lowerarm01.R": (0.45, -0.85, 0.15)}
JAR_UP = {"upperarm01.R": (-0.3, -0.45, -0.85), "lowerarm01.R": (0.2, -0.8, 0.55)}
SHRUG_L = {"upperarm01.L": (0.4, -0.15, -0.9), "lowerarm01.L": (0.6, -0.78, 0.05)}
arms(PK, 0.0, DOWN_L, JAR_R)
arms(PK, 1.2, DOWN_L, JAR_UP)
JAR_LOW = {"upperarm01.R": (-0.18, -0.08, -1), "lowerarm01.R": (0.1, -0.7, -0.7)}
arms(PK, 2.4, DOWN_L, JAR_R)
arms(PK, 2.9, DOWN_L, JAR_LOW)
arms(PK, 5.6, DOWN_L, JAR_LOW)
arms(PK, 6.25, SHRUG_L, JAR_UP)
arms(PK, 6.9, SHRUG_L, JAR_UP)
arms(PK, 7.4, DOWN_L, JAR_R)
arms(PK, T_END, DOWN_L, JAR_R)
for t, v in ((0.0, 0), (6.0, 0), (6.35, 9), (6.9, 9), (7.3, 0), (T_END, 0)):
    PK.set(F(t), "shoulder01.L", [(Y, -v)])
    PK.set(F(t), "shoulder01.R", [(Y, v)])
for t, nod, turn, tilt in ((0.0, -4, -6, 0), (1.0, -6, -2, 3), (2.0, -4, -8, 0), (3.0, 2, -20, -3), (4.6, 4, -22, -4),
                           (5.3, -2, -16, 0), (6.3, -6, -10, 5), (7.2, -2, 16, 2), (T_END, -3, 20, 3)):
    head(PK, t, nod, turn, tilt)
breathe(PK, 0, T_END, 1.4, 3.0, 0.3)
human.shape(K["body"], F(0), **{"mouth_corner_puller": 0.7, "eyebrows_left_up": 0.3, "eyebrows_right_up": 0.3,
                                "eyebrows_left_inner_up": 0.0, "eyebrows_right_inner_up": 0.0})
human.shape(K["body"], F(2.6), **{"mouth_corner_puller": 0.7, "eyebrows_left_up": 0.3, "eyebrows_right_up": 0.3})
human.shape(K["body"], F(3.3), **{"mouth_corner_puller": 0.0, "eyebrows_left_up": 0.0, "eyebrows_right_up": 0.0,
                                  "eyebrows_left_inner_up": 0.8, "eyebrows_right_inner_up": 0.8})
human.shape(K["body"], F(6.2), **{"eyebrows_left_inner_up": 1.0, "eyebrows_right_inner_up": 1.0,
                                  "mouth_corner_puller": 0.1})
human.shape(K["body"], F(7.2), **{"mouth_corner_puller": 0.85, "eyebrows_left_inner_up": 0.6,
                                  "eyebrows_right_inner_up": 0.6})

JAR_GLASS = pbr("jar_ceramic", (0.97, 0.96, 0.93), 0.15, coat=0.6)
jar = cyl("sugar_jar", (0, 0, 0), 0.055, 0.15, JAR_GLASS, 40)
lid = cyl("sugar_lid", (0, 0, 0.082), 0.058, 0.022, WOOD, 40)
lid.parent = jar
lab = text("sugar_label", "ŞEKER", (0, -0.057, 0.0), 0.028, LABEL)
lab.parent = jar
jar.parent = K["rig"]
jar.parent_type = "BONE"
jar.parent_bone = "wrist.R"
jar.location = (0.0, 0.02, 0.0)
# keep the jar upright with its label toward the camera, wherever the hand goes
upright = bpy.data.objects.new("jar_upright", None)
sc.collection.objects.link(upright)
upright.rotation_euler = (0, 0, math.radians(-20))
cr = jar.constraints.new("COPY_ROTATION")
cr.target = upright

# ======================================================================= blinks + lip sync
def blink(body, t):
    for side in ("left", "right"):
        human.shape(body, F(t - 0.06), **{f"eye_{side}_closure": 0.0})
        human.shape(body, F(t), **{f"eye_{side}_closure": 1.0})
        human.shape(body, F(t + 0.1), **{f"eye_{side}_closure": 0.0})


for t in (0.6, 3.6, 6.4):
    blink(A["body"], t)
for t in (1.1, 4.1, 7.5):
    blink(K["body"], t)

VISEME = {
    "a": {"mouth_open": 0.75}, "e": {"mouth_open": 0.45, "mouth_retraction": 0.45},
    "ı": {"mouth_open": 0.3, "mouth_retraction": 0.35}, "i": {"mouth_open": 0.25, "mouth_retraction": 0.6},
    "o": {"mouth_open": 0.5, "mouth_pursing": 0.6}, "ö": {"mouth_open": 0.4, "mouth_pursing": 0.65},
    "u": {"mouth_open": 0.25, "mouth_pursing": 0.9}, "ü": {"mouth_open": 0.2, "mouth_pursing": 0.95},
    "m": {"mouth_compression": 0.7}, "b": {"mouth_compression": 0.7}, "p": {"mouth_compression": 0.75},
    "f": {"mouth_open": 0.1, "mouth_eversion": 0.4}, "v": {"mouth_open": 0.1, "mouth_eversion": 0.4},
}
MOUTH_KEYS = ("mouth_open", "mouth_retraction", "mouth_pursing", "mouth_compression", "mouth_eversion")


def lipsync(body, words):
    rest = {k: 0.0 for k in MOUTH_KEYS}
    human.shape(body, F(max(words[0]["start"] - 0.12, 0)), **rest)
    for w in words:
        letters = [c for c in w["word"].lower() if c.isalpha()]
        if not letters:
            continue
        dur = max(w["end"] - w["start"], 0.05)
        # long pauses (after "...") close the mouth
        speak = min(dur, 0.09 * len(letters) + 0.12)
        step = speak / len(letters)
        last_frame = None
        for i, c in enumerate(letters):
            fr = F(w["start"] + i * step)
            if fr == last_frame:
                continue
            last_frame = fr
            v = dict(rest)
            v.update(VISEME.get(c, {"mouth_open": 0.18}))
            human.shape(body, fr, **v)
        human.shape(body, F(w["start"] + speak + 0.04), **rest)


if args.lipsync and Path(args.lipsync).exists():
    lip = json.loads(Path(args.lipsync).read_text(encoding="utf-8"))
    for line in lip["lines"]:
        lipsync((K if line["who"] == "KEMAL" else A)["body"], line["words"])

# ======================================================================= cameras (three shots)
def camera(name, loc, target, lens, fstop=2.8):
    bpy.ops.object.camera_add(location=loc)
    c = bpy.context.object
    c.name = name
    c.data.lens = lens
    c.data.sensor_width = 36
    c.data.dof.use_dof = True
    c.data.dof.aperture_fstop = fstop
    tg = bpy.data.objects.new(name + "_target", None)
    sc.collection.objects.link(tg)
    tg.location = target
    tc = c.constraints.new("TRACK_TO")
    tc.target = tg
    tc.track_axis, tc.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    c.data.dof.focus_object = tg
    return c, tg


def head_pos(ch):
    rig = ch["rig"]
    return rig.matrix_world @ rig.pose.bones["head"].head


bpy.context.view_layer.update()
ha, hk = head_pos(A), head_pos(K)
# shot 1: two-shot, slow push-in (hook: Aylin's face as she tastes)
c1, t1 = camera("cam_wide", (0.05, -2.2, 1.38), (0.0, 0.3, 1.2), 30, 4.0)
c1.location = (0.05, -2.2, 1.38)
c1.keyframe_insert("location", frame=F(0))
c1.location = (0.0, -1.75, 1.4)
c1.keyframe_insert("location", frame=F(2.7))
t1.location = (0.0, 0.3, 1.2)
t1.keyframe_insert("location", frame=F(0))
t1.location = (-0.1, 0.33, 1.3)
t1.keyframe_insert("location", frame=F(2.7))
# shot 2: Aylin medium close-up over Kemal's shoulder
c2, t2 = camera("cam_aylin", (ha.x + 0.4, ha.y - 1.15, ha.z - 0.06), (ha.x + 0.02, ha.y, ha.z - 0.1), 45, 2.4)
c2.keyframe_insert("location", frame=F(2.7))
c2.location.x -= 0.06
c2.keyframe_insert("location", frame=F(4.95))
# shot 3: Kemal medium close-up, slow push, ends on his guilty grin
c3, t3 = camera("cam_kemal", (hk.x - 0.32, hk.y - 1.2, hk.z - 0.04), (hk.x - 0.1, hk.y, hk.z - 0.12), 42, 2.8)
c3.keyframe_insert("location", frame=F(4.95))
c3.location = (hk.x - 0.26, hk.y - 1.0, hk.z - 0.03)
c3.keyframe_insert("location", frame=F(T_END))
# subtle handheld drift on all cameras
for c in (c1, c2, c3):
    for fc in (c.animation_data.action.fcurves if c.animation_data else []):
        mod = fc.modifiers.new("NOISE")
        mod.scale, mod.strength = 40, 0.006

for t, cam in ((0.0, c1), (2.7, c2), (4.95, c3)):
    m = sc.timeline_markers.new(f"cut_{t}", frame=F(t))
    m.camera = cam
sc.camera = c1

# ======================================================================= render
os.makedirs(args.out, exist_ok=True)
if args.frames:
    for fr in [int(x) for x in args.frames.split(",")]:
        sc.frame_set(fr)
        for m in sorted(sc.timeline_markers, key=lambda m: m.frame):
            if m.frame <= fr:
                sc.camera = m.camera
        sc.render.filepath = f"{args.out}/still_{fr:04d}.png"
        bpy.ops.render.render(write_still=True)
else:
    if args.start:
        sc.frame_start = args.start
    if args.end:
        sc.frame_end = min(args.end, sc.frame_end)
    sc.render.filepath = f"{args.out}/f_"
    bpy.ops.render.render(animation=True)
