"""Motor A pilot: a short Kemal & Aylin kitchen gag rendered with Blender (free, open source).

Run:  blender -b -P motor_a_pilot.py -- --out /tmp/frames --seconds 8 --res 1080x1920 --samples 24
Characters are built from code, so they look exactly the same in every video
(character consistency by construction, no AI drift).
"""
import argparse
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default="/tmp/motor_a_frames")
ap.add_argument("--seconds", type=float, default=8.0)
ap.add_argument("--res", default="1080x1920")
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--engine", default="CYCLES")
ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--frames", default="")
ap.add_argument("--no-denoise", action="store_true")
ap.add_argument("--start", type=int, default=0)  # chunked rendering across parallel jobs
ap.add_argument("--end", type=int, default=0)  # e.g. "1,60,120" for stills only
args = ap.parse_args(argv)

FPS = args.fps
W, H = (int(v) for v in args.res.split("x"))


def f(t):  # seconds -> frame
    return int(round(t * FPS)) + 1


# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, f(args.seconds)
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = 100
scene.render.engine = "CYCLES" if args.engine == "CYCLES" else ("BLENDER_EEVEE_NEXT" if bpy.app.version >= (4, 2, 0) else "BLENDER_EEVEE")
if scene.render.engine == "CYCLES":
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    # Official blender.org builds ship OpenImageDenoise; some distro builds don't.
    scene.cycles.use_denoising = not args.no_denoise
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 1
    scene.cycles.use_adaptive_sampling = True
scene.view_settings.view_transform = "Filmic" if "Filmic" in [
    i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "AgX"
scene.view_settings.look = "None"
scene.view_settings.exposure = -0.4
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = args.out.rstrip("/") + "/f_"

world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.75, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.15


# ---------------------------------------------------------------- helpers
def attach(o, parent):
    """Parent while keeping the world position (everything is modelled in world space)."""
    bpy.context.view_layer.update()
    o.parent = parent
    o.matrix_parent_inverse = parent.matrix_world.inverted()


def mat(name, rgb, rough=0.55, sss=0.0, emit=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if sss and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.3, 0.12, 0.08)
    if emit and "Emission Strength" in b.inputs:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def smooth(obj, levels=1):
    for p in obj.data.polygons:
        p.use_smooth = True
    if levels:
        mod = obj.modifiers.new("sub", "SUBSURF")
        mod.levels = levels
        mod.render_levels = levels
    return obj


def sphere(name, loc, scale, material, parent=None, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    o.data.materials.append(material)
    smooth(o, 0)
    if parent:
        attach(o, parent)
    return o


def cyl(name, loc, radius, depth, material, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    smooth(o, 0)
    if parent:
        attach(o, parent)
    return o


def box(name, loc, size, material, bevel=0.03):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    o.data.materials.append(material)
    if bevel:
        b = o.modifiers.new("bev", "BEVEL")
        b.width = bevel
        b.segments = 3
    return o


def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.location = loc
    if parent:
        attach(o, parent)
    return o


def key(obj, frame, **props):
    for k, v in props.items():
        setattr(obj, k, v)
        obj.keyframe_insert(data_path=k, frame=frame)


# ---------------------------------------------------------------- characters
SKIN = mat("skin", (0.93, 0.68, 0.52), 0.5, sss=0.15)
WHITE = mat("eye_white", (0.97, 0.97, 0.97), 0.2)
PUPIL = mat("pupil", (0.03, 0.03, 0.04), 0.15)
MOUTH = mat("mouth", (0.35, 0.05, 0.06), 0.4)


def make_character(name, *, height, belly, shirt, pants, hair, hair_style, mustache):
    """One rigged-by-hierarchy cartoon character. Same inputs -> same look, every video."""
    root = empty(f"{name}_root", (0, 0, 0))
    hips = empty(f"{name}_hips", (0, 0, 0.55 * height), root)
    # legs
    for side in (-1, 1):
        leg = empty(f"{name}_leg{side}", (0.13 * side, 0, 0.55 * height), root)
        cyl(f"{name}_thigh{side}", (0.13 * side, 0, 0.30 * height), 0.085, 0.5 * height, pants, leg)
        shoe = sphere(f"{name}_shoe{side}", (0.13 * side, -0.06, 0.04), (0.1, 0.16, 0.06), mat("shoe", (0.12, 0.1, 0.1)), leg)
    # torso
    torso = sphere(f"{name}_torso", (0, 0, 0.82 * height), (0.30 * belly, 0.26 * belly, 0.36 * height), shirt, hips)
    chest = empty(f"{name}_chest", (0, 0, 1.0 * height), hips)
    # arms (pivot at shoulder)
    arms = {}
    for side in (-1, 1):
        sh = empty(f"{name}_shoulder{side}", (0.30 * belly * side + 0.03 * side, 0, 1.05 * height), chest)
        cyl(f"{name}_arm{side}", (sh.location.x + 0.02 * side, 0, 1.05 * height - 0.22 * height), 0.06,
            0.42 * height, shirt, sh)
        sphere(f"{name}_hand{side}", (sh.location.x + 0.02 * side, 0, 1.05 * height - 0.45 * height),
               (0.07, 0.07, 0.08), SKIN, sh)
        arms[side] = sh
    # head (pivot at neck)
    neck = empty(f"{name}_neck", (0, 0, 1.12 * height), chest)
    hz = 1.12 * height + 0.24
    head = sphere(f"{name}_head", (0, 0, hz), (0.25, 0.24, 0.27), SKIN, neck, seg=32)
    sphere(f"{name}_nose", (0, -0.24, hz - 0.02), (0.06, 0.06, 0.055), SKIN, neck)
    eyes = []
    for side in (-1, 1):
        e = sphere(f"{name}_eye{side}", (0.09 * side, -0.2, hz + 0.06), (0.065, 0.04, 0.08), WHITE, neck)
        p = sphere(f"{name}_pupil{side}", (0.09 * side, -0.235, hz + 0.055), (0.03, 0.02, 0.04), PUPIL, neck)
        eyes += [e, p]
        brow = box(f"{name}_brow{side}", (0.09 * side, -0.215, hz + 0.16), (0.11, 0.02, 0.022),
                   mat(f"hair_{name}", hair), bevel=0.008)
        attach(brow, neck)
    mouth = sphere(f"{name}_mouth", (0, -0.215, hz - 0.12), (0.07, 0.02, 0.02), MOUTH, neck)
    hm = mat(f"hair_{name}", hair, 0.6)
    if hair_style == "short":
        sphere(f"{name}_hair", (0, 0.03, hz + 0.1), (0.26, 0.25, 0.2), hm, neck)
        sphere(f"{name}_bald", (0, -0.02, hz + 0.2), (0.16, 0.16, 0.08), SKIN, neck)  # thinning top, comic
    else:
        sphere(f"{name}_hair", (0, 0.04, hz + 0.08), (0.27, 0.26, 0.24), hm, neck)
        sphere(f"{name}_bun", (0, 0.2, hz + 0.24), (0.12, 0.12, 0.12), hm, neck)
    if mustache:
        sphere(f"{name}_mustache", (0, -0.235, hz - 0.07), (0.11, 0.03, 0.03), hm, neck)
    return {"root": root, "hips": hips, "chest": chest, "neck": neck, "arms": arms, "mouth": mouth,
            "torso": torso}


KEMAL = make_character("KEMAL", height=1.0, belly=1.25, shirt=mat("kemal_shirt", (0.16, 0.36, 0.72)),
                       pants=mat("kemal_pants", (0.25, 0.22, 0.2)), hair=(0.12, 0.08, 0.06),
                       hair_style="short", mustache=True)
AYLIN = make_character("AYLIN", height=0.95, belly=0.95, shirt=mat("aylin_shirt", (0.78, 0.16, 0.2)),
                       pants=mat("aylin_pants", (0.15, 0.15, 0.22)), hair=(0.22, 0.1, 0.05),
                       hair_style="bun", mustache=False)

# ---------------------------------------------------------------- set (kitchen)
FLOOR = mat("floor", (0.32, 0.2, 0.12), 0.35)
WALL = mat("wall", (0.85, 0.62, 0.38), 0.8)
TILE = mat("tile", (0.2, 0.55, 0.55), 0.3)
WOOD = mat("wood", (0.5, 0.32, 0.18), 0.5)
box("floor", (0, 0, -0.05), (12, 12, 0.1), FLOOR, 0)
box("wall_back", (0, 2.6, 3.0), (12, 0.1, 6.0), WALL, 0)
box("wall_left", (-3.2, 0, 3.0), (0.1, 12, 6.0), WALL, 0)
box("counter", (-1.6, 2.1, 0.45), (2.6, 0.8, 0.9), WOOD)
box("counter_top", (-1.6, 2.1, 0.93), (2.7, 0.85, 0.06), mat("stone", (0.85, 0.85, 0.82), 0.25))
box("backsplash", (-1.6, 2.53, 1.3), (2.7, 0.04, 0.7), TILE, 0)
box("fridge", (0.6, 2.15, 0.95), (0.85, 0.75, 1.9), mat("fridge", (0.9, 0.92, 0.95), 0.2))
box("table", (1.3, 0.3, 0.72), (1.2, 0.8, 0.06), WOOD)
for x in (0.8, 1.8):
    for y in (0.0, 0.6):
        cyl("tleg", (x, y, 0.36), 0.035, 0.72, WOOD)
box("window", (-1.6, 2.54, 2.2), (1.2, 0.02, 0.8), mat("sky", (0.7, 0.85, 1.0), 0.2, emit=1.5), 0)

# plates stack carried by Kemal
PLATE = mat("plate", (0.96, 0.96, 0.94), 0.15)
plates = []
for i in range(5):
    p = cyl(f"plate{i}", (0, 0, 0), 0.16, 0.025, PLATE)
    plates.append(p)

# ---------------------------------------------------------------- lights
bpy.ops.object.light_add(type="AREA", location=(-2.0, -3.0, 3.2))
k = bpy.context.object
k.data.energy, k.data.size = 900, 3
k.rotation_euler = (math.radians(55), 0, math.radians(-30))
bpy.ops.object.light_add(type="AREA", location=(3.0, -2.0, 2.2))
fl = bpy.context.object
fl.data.energy, fl.data.size, fl.data.color = 300, 4, (1.0, 0.9, 0.8)
fl.rotation_euler = (math.radians(65), 0, math.radians(50))
bpy.ops.object.light_add(type="SPOT", location=(0.5, 2.0, 3.0))
rim = bpy.context.object
rim.data.energy, rim.data.color = 500, (0.8, 0.9, 1.0)
rim.rotation_euler = (math.radians(-35), 0, math.radians(180))

# ---------------------------------------------------------------- animation
# 0-2 s   hook: Kemal walks in proudly with a tall stack of plates (camera dollies in)
# 2-3.2 s trips on nothing, plates fly
# 3.2-5 s plates land / Aylin catches ONE plate; Kemal frozen
# 5-8 s   Aylin facepalm; Kemal slowly turns to camera with a guilty grin (punch-in)
kr, ar = KEMAL["root"], AYLIN["root"]
key(kr, f(0), location=(-2.3, -0.2, 0), rotation_euler=(0, 0, math.radians(90)))
key(kr, f(1.9), location=(-0.4, -0.3, 0), rotation_euler=(0, 0, math.radians(90)))
# walking bob
for i in range(0, 8):
    t = i * 0.25
    key(KEMAL["hips"], f(t), location=(0, 0, 0.55 + (0.04 if i % 2 else 0)))
key(KEMAL["hips"], f(2.0), location=(0, 0, 0.55))
# trip
key(KEMAL["hips"], f(2.0), rotation_euler=(0, 0, 0))
key(KEMAL["hips"], f(2.35), rotation_euler=(math.radians(-28), 0, 0))
key(KEMAL["hips"], f(3.0), rotation_euler=(math.radians(-22), 0, 0))
key(KEMAL["hips"], f(3.6), rotation_euler=(0, 0, 0))
key(kr, f(2.35), location=(-0.25, -0.3, 0), rotation_euler=(0, 0, math.radians(90)))
key(kr, f(4.8), location=(-0.2, -0.3, 0), rotation_euler=(0, 0, math.radians(90)))
key(kr, f(6.2), location=(-0.2, -0.3, 0), rotation_euler=(0, 0, math.radians(-5)))  # turns to camera
# arms forward carrying plates, then flail up
for side in (-1, 1):
    a = KEMAL["arms"][side]
    key(a, f(0), rotation_euler=(math.radians(-80), 0, 0))
    key(a, f(2.0), rotation_euler=(math.radians(-80), 0, 0))
    key(a, f(2.4), rotation_euler=(math.radians(-170), 0, math.radians(25 * side)))
    key(a, f(3.4), rotation_euler=(math.radians(-150), 0, math.radians(35 * side)))
    key(a, f(4.6), rotation_euler=(math.radians(-10), 0, math.radians(8 * side)))
# Kemal mouth: proud closed -> "O" shock -> guilty grin
m = KEMAL["mouth"]
key(m, f(0), scale=(0.07, 0.02, 0.02))
key(m, f(2.2), scale=(0.07, 0.02, 0.02))
key(m, f(2.45), scale=(0.05, 0.025, 0.07))
key(m, f(5.0), scale=(0.05, 0.025, 0.07))
key(m, f(6.0), scale=(0.11, 0.02, 0.025))
key(KEMAL["neck"], f(6.0), rotation_euler=(0, 0, 0))
key(KEMAL["neck"], f(6.6), rotation_euler=(math.radians(-8), math.radians(10), 0))

# plates: follow hands until 2.2 s, then fly in arcs
def plate_pos_carry(i, t):
    x = -2.3 + (min(t, 1.9) / 1.9) * 1.9 + 0.45
    return Vector((x, -0.3, 1.0 + i * 0.03))

for i, p in enumerate(plates):
    for t in (0, 0.5, 1.0, 1.5, 1.9, 2.2):
        key(p, f(t), location=plate_pos_carry(i, t), rotation_euler=(0, 0, 0))
    peak = Vector((0.2 + i * 0.25, -0.5 - 0.15 * i, 2.4 + 0.15 * i))
    land = Vector((0.0 + i * 0.35, -0.9 + 0.1 * i, 0.02))
    if i == 2:  # Aylin catches this one
        land = Vector((1.55, -0.35, 1.05))
    key(p, f(2.7), location=peak, rotation_euler=(math.radians(200 + 60 * i), math.radians(90 * i), 0))
    key(p, f(3.5 + 0.08 * i), location=land, rotation_euler=(math.radians(360), 0, 0) if i != 2 else (0, 0, 0))
    key(p, f(8.0), location=land, rotation_euler=(math.radians(360), 0, 0) if i != 2 else (0, 0, 0))

# Aylin: standing by the table, reaches to catch, then facepalm
key(ar, f(0), location=(1.9, -0.3, 0), rotation_euler=(0, 0, math.radians(-60)))
key(ar, f(2.6), location=(1.9, -0.3, 0), rotation_euler=(0, 0, math.radians(-60)))
key(ar, f(3.4), location=(1.75, -0.35, 0), rotation_euler=(0, 0, math.radians(-75)))
aR = AYLIN["arms"][-1]
key(aR, f(2.6), rotation_euler=(0, 0, 0))
key(aR, f(3.4), rotation_euler=(math.radians(-95), 0, 0))
key(aR, f(4.4), rotation_euler=(math.radians(-95), 0, 0))
aL = AYLIN["arms"][1]
key(aL, f(4.4), rotation_euler=(0, 0, 0))
key(aL, f(5.2), rotation_euler=(math.radians(-150), 0, math.radians(-40)))  # facepalm
key(AYLIN["neck"], f(4.4), rotation_euler=(0, 0, 0))
key(AYLIN["neck"], f(5.2), rotation_euler=(math.radians(18), 0, 0))
key(AYLIN["mouth"], f(4.4), scale=(0.07, 0.02, 0.02))
key(AYLIN["mouth"], f(5.2), scale=(0.08, 0.015, 0.012))

# ---------------------------------------------------------------- camera
bpy.ops.object.camera_add()
cam = bpy.context.object
scene.camera = cam
cam.data.lens = 30
cam.data.dof.use_dof = True
cam.data.dof.aperture_fstop = 4.0
target = empty("cam_target", (0, 0, 1.0))
c = cam.constraints.new("TRACK_TO")
c.target = target
c.track_axis, c.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
cam.data.dof.focus_object = target
key(cam, f(0), location=(0.2, -5.6, 1.6))
key(target, f(0), location=(-1.0, 0, 1.0))
key(cam, f(2.0), location=(0.0, -4.3, 1.5))           # dolly in
key(target, f(2.0), location=(-0.3, -0.2, 1.1))
key(cam, f(3.0), location=(0.3, -4.6, 1.7))           # pull back to see the chaos
key(target, f(3.0), location=(0.4, -0.3, 1.3))
key(cam, f(4.8), location=(0.8, -4.2, 1.5))
key(target, f(4.8), location=(1.0, -0.3, 1.1))        # pan to Aylin
key(cam, f(5.6), location=(0.8, -4.2, 1.5))
key(target, f(5.6), location=(1.1, -0.3, 1.25))
key(cam, f(6.4), location=(-0.1, -2.6, 1.55))         # punch-in on Kemal's guilty grin
key(target, f(6.4), location=(-0.2, -0.3, 1.45))
key(cam, f(8.0), location=(-0.15, -2.3, 1.55))
key(target, f(8.0), location=(-0.2, -0.3, 1.5))

# easing on all keys
for ob in bpy.data.objects:
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "AUTO"

if args.frames:
    for fr in [int(x) for x in args.frames.split(",")]:
        scene.frame_set(fr)
        scene.render.filepath = f"{args.out.rstrip('/')}/still_{fr:04d}.png"
        bpy.ops.render.render(write_still=True)
else:
    if args.start:
        scene.frame_start = args.start
    if args.end:
        scene.frame_end = min(args.end, scene.frame_end)
    bpy.ops.render.render(animation=True)
