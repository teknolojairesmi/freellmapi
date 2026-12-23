"""Free 3D drone renders for the 'drone bataryası' pause game (Blender via the `bpy` wheel, Cycles CPU).
Writes into OUT: sky.png (1080x1920 background), drone_empty.png, drone_full.png, battery.png (transparent sprites,
same camera so they line up) and anchors.json (pixel positions of the battery top and the bay).
Usage: python build_scene.py OUT [samples]"""
import json, math, os, sys
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

OUT = sys.argv[1]
SAMPLES = int(sys.argv[2]) if len(sys.argv) > 2 else 96
os.makedirs(OUT, exist_ok=True)
SPR_W, SPR_H = 1080, 1000

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"

def mat(name, col, rough=0.4, metal=0.0, emit=None, estr=0.0, alpha=1.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = estr
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    return m

def bevel_box(name, size, loc, m, bevel=0.01, segs=4):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.object; o.name = name; o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    md = o.modifiers.new("bev", "BEVEL"); md.width = bevel; md.segments = segs
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o

def cyl(name, r, h, loc, m, rot=(0, 0, 0), verts=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object; o.name = name; o.data.materials.append(m)
    md = o.modifiers.new("bev", "BEVEL"); md.width = min(r, h) * 0.15; md.segments = 3
    bpy.ops.object.shade_smooth(); return o

GRAPHITE = mat("graphite", (0.035, 0.037, 0.042), rough=0.32, coat=0.6)
GREY = mat("grey", (0.18, 0.19, 0.21), rough=0.45)
METAL = mat("metal", (0.75, 0.76, 0.78), rough=0.25, metal=1.0)
ORANGE = mat("orange", (0.9, 0.32, 0.03), rough=0.35, coat=0.3)
GLASS = mat("lens", (0.01, 0.01, 0.015), rough=0.05, coat=1.0)
PROP = mat("prop", (0.02, 0.02, 0.025), rough=0.3, alpha=0.05)
BLADE = mat("blade", (0.05, 0.05, 0.06), rough=0.3, alpha=0.55)
LED_RED = mat("led_red", (1, 0.05, 0.03), emit=(1, 0.05, 0.03), estr=30)
LED_GRN = mat("led_grn", (0.05, 1, 0.2), emit=(0.05, 1, 0.2), estr=30)
BATT = mat("batt", (0.06, 0.065, 0.075), rough=0.35, coat=0.5)
BATT_LBL = mat("batt_lbl", (0.95, 0.72, 0.05), rough=0.4)
GOLD = mat("gold", (0.9, 0.7, 0.3), rough=0.2, metal=1.0)

drone = []
# body shell with an open battery bay on top (a dark recess)
drone.append(bevel_box("body", (0.40, 0.24, 0.10), (0, 0, 0), GRAPHITE, 0.03, 6))
drone.append(bevel_box("top_cap", (0.30, 0.19, 0.02), (0, 0, 0.055), GREY, 0.008))
bay = bevel_box("bay", (0.17, 0.11, 0.025), (0, 0, 0.062), mat("bay", (0.004, 0.004, 0.005), rough=0.8), 0.004)
drone.append(bay)
for x in (-0.06, 0.0, 0.06):                     # contacts inside the bay
    drone.append(bevel_box(f"pin{x}", (0.012, 0.03, 0.006), (x, -0.03, 0.072), GOLD, 0.002))
drone.append(bevel_box("nose", (0.06, 0.18, 0.06), (0.20, 0, -0.01), GRAPHITE, 0.025))
drone.append(bevel_box("stripe", (0.405, 0.012, 0.03), (0, 0.121, 0.0), ORANGE, 0.004))
drone.append(bevel_box("stripe2", (0.405, 0.012, 0.03), (0, -0.121, 0.0), ORANGE, 0.004))
# gimbal camera
g = cyl("gimbal", 0.035, 0.05, (0.20, 0, -0.07), GREY, rot=(0, math.radians(90), 0))
drone.append(g)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.045, location=(0.215, 0, -0.08)); s = bpy.context.object; s.data.materials.append(GREY); bpy.ops.object.shade_smooth(); drone.append(s)
drone.append(cyl("lens", 0.025, 0.02, (0.255, 0, -0.08), GLASS, rot=(0, math.radians(90), 0)))
# arms, motors, props, LEDs
leds = []
hubs = []
for sx in (-1, 1):
    for sy in (-1, 1):
        ang = math.atan2(sy * 0.3, sx * 0.3)
        mx, my = sx * 0.30, sy * 0.30
        arm = bevel_box(f"arm{sx}{sy}", (0.36, 0.035, 0.028), (mx / 2, my / 2, 0.0), GRAPHITE, 0.01)
        arm.rotation_euler = (0, 0, ang); drone.append(arm)
        drone.append(cyl(f"motor{sx}{sy}", 0.038, 0.05, (mx, my, 0.025), METAL))
        drone.append(cyl(f"mbase{sx}{sy}", 0.042, 0.025, (mx, my, -0.005), GRAPHITE))
        disc = cyl(f"disc{sx}{sy}", 0.19, 0.002, (mx, my, 0.058), PROP, verts=96); drone.append(disc)
        bpy.ops.object.empty_add(location=(mx, my, 0.06)); hub = bpy.context.object; hub.name = f"hub{sx}{sy}"
        hubs.append((hub, sx * sy)); drone.append(hub)
        for k, a in enumerate((0.3 + sx, 0.3 + sx + math.pi)):
            bl = bevel_box(f"blade{sx}{sy}{k}", (0.17, 0.028, 0.004), (mx + 0.085 * math.cos(a), my + 0.085 * math.sin(a), 0.06), BLADE, 0.002)
            bl.rotation_euler = (0.12, 0, a); drone.append(bl)
            bpy.context.view_layer.update()
            bl.parent = hub; bl.matrix_parent_inverse = hub.matrix_world.inverted()
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.018, location=(mx * 0.82, my * 0.82, -0.022)); led = bpy.context.object
        led.data.materials.append(LED_RED); bpy.ops.object.shade_smooth(); leds.append(led); drone.append(led)
        leg = cyl(f"leg{sx}{sy}", 0.008, 0.09, (sx * 0.10, sy * 0.08, -0.09), GREY); drone.append(leg)

# battery (seated position)
batt = [bevel_box("battery", (0.16, 0.10, 0.07), (0, 0, 0.095), BATT, 0.012, 5),
        bevel_box("batt_label", (0.162, 0.07, 0.025), (0, 0, 0.098), BATT_LBL, 0.004),
        bevel_box("batt_btn", (0.03, 0.02, 0.008), (0.05, 0.0, 0.132), GREY, 0.003)]
for i in range(4):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.006, location=(-0.045 + i * 0.018, 0.0, 0.131)); l = bpy.context.object
    l.data.materials.append(LED_GRN); batt.append(l)

# lights
bpy.ops.object.light_add(type="AREA", location=(1.2, -1.0, 1.8)); key = bpy.context.object; key.data.energy = 120; key.data.size = 1.5
key.rotation_euler = (math.radians(40), math.radians(20), math.radians(50))
bpy.ops.object.light_add(type="AREA", location=(-1.4, 1.2, 0.8)); rim = bpy.context.object; rim.data.energy = 90; rim.data.size = 1.0
rim.rotation_euler = (math.radians(60), math.radians(-30), math.radians(-130))
# world: soft sky-coloured ambient light (the sky plate itself is painted separately)
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.6, 0.85, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.5

# camera for the sprites: 3/4 view from above so the bay is visible
bpy.ops.object.camera_add(location=(1.25, -1.25, 1.05)); cam = bpy.context.object; sc.camera = cam
cam.data.lens = 50
d = Vector((0, 0, 0.02)) - cam.location
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

def render(path, w, h, transparent=True):
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.film_transparent = transparent
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

def show(objs, on):
    for o in objs: o.hide_render = not on

# sprites: PHASES rotor positions with motion blur, so the props really spin in the video
PHASES, STEP = 8, math.radians(67.5)            # 8 x 67.5 deg = 3 half turns -> seamless loop (2-blade props)
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 1.0; sc.render.motion_blur_position = "START"
def set_phase(p):
    for hub, dr in hubs:
        hub.animation_data_clear()
        for f, q in ((1, p), (2, p + 1)):
            hub.rotation_euler = (0, 0, dr * q * STEP); hub.keyframe_insert("rotation_euler", index=2, frame=f)
        for fc in hub.animation_data.action.fcurves if hasattr(hub.animation_data.action, "fcurves") else []:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    sc.frame_set(1)
for state, mat_ in (("empty", LED_RED), ("full", LED_GRN)):
    show(batt, state == "full"); [l.data.materials.__setitem__(0, mat_) for l in leds]
    for p in range(PHASES):
        set_phase(p)
        render(f"{OUT}/drone_{state}_{p}.png", SPR_W, SPR_H)
sc.render.use_motion_blur = False
show(drone, False)
render(f"{OUT}/battery.png", SPR_W, SPR_H)
show(drone, True)

def px(p):
    sc.render.resolution_x, sc.render.resolution_y = SPR_W, SPR_H
    v = world_to_camera_view(sc, cam, Vector(p))
    return [v.x * SPR_W, (1 - v.y) * SPR_H]
json.dump({"battery_top": px((0, 0, 0.135)), "bay": px((0, 0, 0.062)), "size": [SPR_W, SPR_H]}, open(f"{OUT}/anchors.json", "w"))

print("done")
