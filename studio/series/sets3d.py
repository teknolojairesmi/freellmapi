"""Sets of "Hüseyin ve Mehmet": renders every background (and its foreground layer) with Blender Cycles.

Usage: python sets3d.py <out_dir> [set ...] [--scale 1.0] [--samples 96]
Each set writes <name>.jpg, optional <name>-on.png (what stands in front of the characters)
and adds its pixel anchors (projected 3D points) to sets.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from motor3d import *  # noqa: F403  (imports bpy, which must load before bpy_extras)
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
OUT = Path(sys.argv[1])
SCALE = float(sys.argv[sys.argv.index("--scale") + 1]) if "--scale" in sys.argv else 1.0
SAMPLES = int(sys.argv[sys.argv.index("--samples") + 1]) if "--samples" in sys.argv else 96
W, H = int(1296 * SCALE), int(2304 * SCALE)
ANCHORS: dict = {}


def start(w=W, h=H):
    reset(w, h, SAMPLES)


def shoot(name, points=None, layer=None):
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    cam = sc.camera
    ANCHORS[name] = {k: [round(c.x, 4), round(1 - c.y, 4)] for k, p in (points or {}).items()
                     for c in [world_to_camera_view(sc, cam, Vector(p))]}
    render(OUT / f"{name}.jpg")
    if layer:
        keep = set()
        for o in layer:
            keep.add(o)
            keep.update(o.children_recursive)
        hidden = [o for o in sc.objects if o not in keep and o.type not in ("LIGHT", "CAMERA", "EMPTY") and o.visible_camera]
        for o in hidden:
            o.visible_camera = False
        render(OUT / f"{name}-on.png", True)
        for o in hidden:
            o.visible_camera = True
        sc.render.film_transparent = False


def image_plane(path, loc, w, h, rot=(math.pi / 2, 0, 0), emit=0.0):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = (w, h, 1)
    m = mat("img", (1, 1, 1), 0.6)
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = D.images.load(str(path))
    nt.links.new(t.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    if emit:
        nt.links.new(t.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Emission Color"])
        nt.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = emit
    return link(o, m)


def wood(name, c=(0.33, 0.17, 0.08), rough=0.45):
    m = mat(name, c, rough)
    nt = m.node_tree
    tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.2, 14, 14)
    n, r = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 2.2, 9
    r.color_ramp.elements[0].color = (*[k * 0.55 for k in c], 1)
    r.color_ramp.elements[1].color = (*[min(1, k * 1.25) for k in c], 1)
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.32, 0.68
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nt.links.new(mp.outputs[0], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def books(x0, x1, y, z, h=0.24, seed=1, depth=0.17, palette=None):
    rnd = random.Random(seed)
    pal = palette or [(0.5, 0.08, 0.06), (0.06, 0.16, 0.34), (0.75, 0.62, 0.35), (0.08, 0.28, 0.2), (0.85, 0.83, 0.78), (0.25, 0.1, 0.25), (0.8, 0.35, 0.05)]
    ms = [mat(f"bk{seed}{i}", c, 0.6) for i, c in enumerate(pal)]
    x = x0
    while x < x1 - 0.05:
        w, hh = rnd.uniform(0.022, 0.05), h * rnd.uniform(0.78, 1.0)
        box("book", (x + w / 2, y, z + hh / 2), (w * 0.94, depth, hh), rnd.choice(ms), rot=(0, rnd.choice([0, 0, 0, 0.05]), 0), bevel=0.002)
        x += w


def tea(loc, parent=None):
    glass = mat("glass", (0.9, 0.95, 1), 0.02, alpha=0.25)
    t = mat("tea", (0.45, 0.07, 0.01), 0.05, emit=0.12)
    x, y, z = loc
    for (z0, r0), (z1, r1) in zip([(0.006, 0.021), (0.03, 0.026), (0.05, 0.021), (0.07, 0.023)], [(0.03, 0.026), (0.05, 0.021), (0.07, 0.023), (0.094, 0.029)]):
        cyl((x, y, z + z0), (x, y, z + z1), r0 + 0.002, glass, r2=r1 + 0.002)
        if z1 < 0.09:
            cyl((x, y, z + z0), (x, y, z + z1), r0, t, r2=r1)
    cyl((x, y, z), (x, y, z + 0.006), 0.045, mat("saucer", (0.9, 0.9, 0.9), 0.2), r2=0.055)
    cyl((x + 0.035, y - 0.03, z + 0.01), (x + 0.09, y - 0.05, z + 0.014), 0.003, mat("sp", (0.8, 0.8, 0.8), 0.2, 1))


def monitor(loc, rot, glow=(0.55, 0.75, 1.0), power=14):
    e = D.objects.new("mon", None)
    bpy.context.scene.collection.objects.link(e)
    e.location, e.rotation_euler = loc, (0, 0, rot)
    bk = mat("monb", (0.03, 0.032, 0.036), 0.45)
    box("p", (0, 0, 0.36), (0.62, 0.025, 0.37), bk, bevel=0.008, parent=e)
    box("p2", (0, -0.03, 0.36), (0.30, 0.05, 0.20), bk, bevel=0.02, parent=e)
    box("n", (0, -0.045, 0.16), (0.07, 0.03, 0.30), bk, bevel=0.01, parent=e)
    box("f", (0, -0.03, 0.01), (0.26, 0.2, 0.015), bk, bevel=0.007, parent=e)
    box("scr", (0, 0.0135, 0.36), (0.595, 0.002, 0.345), mat("scr", glow, 0.3, emit=2.2), parent=e)
    l = area((0, 0, 0), (0, 1, 0), 0.5, power, glow)
    l.parent, l.location = e, (0, 0.05, 0.38)
    return e


# ---------- 1. Hüseyin's room, evening ----------
def room(front=False):
    start()
    wall = mat("wall", (0.13, 0.27, 0.30), 0.85, noise=0.10, scale=3, bump=0.05)
    wd = wood("shelf", (0.42, 0.23, 0.11))
    box("wall", (0, 1.75, 1.4), (6, 0.1, 3.2), wall)
    box("side", (-2.0, 0, 1.4), (0.1, 5, 3.2), wall)
    box("side", (1.9, 0, 1.4), (0.1, 5, 3.2), wall)
    box("ceil", (0, 0, 2.85), (6, 6, 0.1), mat("ceil", (0.7, 0.68, 0.64), 0.9))
    box("floor", (0, 0, -0.05), (6, 6, 0.1), wood("fl", (0.30, 0.17, 0.09)))
    # window (right) with night city
    white = mat("wh", (0.78, 0.76, 0.72), 0.5)
    box("sky", (0.62, 1.69, 1.72), (0.86, 0.01, 1.1), mat("sky", (0.018, 0.03, 0.09), 1, emit=1.0))
    rnd = random.Random(3)
    for i in range(9):
        w, h = rnd.uniform(0.08, 0.16), rnd.uniform(0.25, 0.75)
        x = 0.24 + i * 0.095
        box("bld", (x, 1.682, 1.17 + h / 2), (w, 0.004, h), mat(f"bl{i}", (0.02, 0.025, 0.05), 1, emit=0.5))
        for r in range(int(h / 0.055)):
            for c in range(max(2, int(w / 0.035))):
                if rnd.random() < 0.42:
                    box("wl", (x - w / 2 + 0.02 + c * 0.034, 1.679, 1.20 + r * 0.055), (0.014, 0.002, 0.022), D.materials.get("wlm") or mat("wlm", (1.0, 0.66, 0.28), 1, emit=3.5))
    cyl((0.88, 1.681, 2.06), (0.88, 1.678, 2.06), 0.045, mat("moon", (1, 0.95, 0.8), 1, emit=3))
    for dx in (-0.45, 0, 0.45):
        box("fr", (0.62 + dx, 1.66, 1.72), (0.05, 0.06, 1.16), white, bevel=0.006)
    for z in (1.15, 2.29):
        box("fr", (0.62, 1.66, z), (0.95, 0.07, 0.05), white, bevel=0.006)
    box("sill", (0.62, 1.60, 1.12), (1.05, 0.2, 0.03), white, bevel=0.006)
    cur = mat("cur", (0.55, 0.26, 0.10), 0.9, bump=0.1)
    for sx in (-1, 1):
        vs, fs = [], []
        for i in range(41):
            u = i / 40
            for j in (0, 1):
                vs.append((0.62 + sx * (0.44 + 0.30 * u), 1.58 + 0.028 * math.sin(u * 34), 0.95 if j == 0 else 2.42))
        for i in range(40):
            fs.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        me = D.meshes.new("cur")
        me.from_pydata(vs, [], fs)
        link(D.objects.new("cur", me), cur, True)
    cyl((-0.22, 1.58, 2.44), (1.46, 1.58, 2.44), 0.014, mat("rod", (0.4, 0.3, 0.2), 0.3, 1))
    # plant on the sill
    cyl((0.95, 1.58, 1.135), (0.95, 1.58, 1.24), 0.05, mat("pot", (0.55, 0.2, 0.1), 0.7), r2=0.065)
    lf = mat("leaf", (0.06, 0.25, 0.06), 0.5)
    for k in range(16):
        a, r = k * 2.4, 0.05 + 0.08 * (k % 4) / 4
        tube([(0.95, 1.58, 1.24), (0.95 + r * 0.5 * math.cos(a), 1.56 + r * 0.4 * math.sin(a), 1.36), (0.95 + r * 1.5 * math.cos(a), 1.55 + r * 0.6 * math.sin(a), 1.33 + 0.10 * (k % 3) / 2)], 0.007, lf)
    # shelves left
    for z in (1.42, 1.86):
        box("sh", (-0.72, 1.56, z), (0.86, 0.26, 0.03), wd, bevel=0.004)
    books(-1.12, -0.62, 1.58, 1.435, seed=2)
    books(-0.75, -0.36, 1.58, 1.875, seed=5)
    # helmet on the shelf
    hm = loft([(-0.13, 0, 0.03, 0.05, 0.05, 2), (-0.10, 0, 0.10, 0.10, 0.10, 2.1), (0, 0, 0.125, 0.135, 0.12, 2.2), (0.09, 0, 0.11, 0.10, 0.12, 2.3), (0.14, 0, 0.06, 0.05, 0.09, 2.3)], mat("helmet", (0.75, 0.12, 0.02), 0.2, coat=1))
    hm.location, hm.rotation_euler = (-0.95, 1.56, 1.995), (0, 0, -0.9)
    v = loft([(0.05, 0.02, 0.121, 0.05, 0.05, 2.4), (0.10, 0.02, 0.108, 0.05, 0.05, 2.4), (0.148, 0.02, 0.06, 0.035, 0.035, 2.4)], mat("vis", (0.01, 0.01, 0.015), 0.05))
    v.location, v.rotation_euler = hm.location, hm.rotation_euler
    cyl((-0.48, 1.56, 1.435), (-0.48, 1.56, 1.60), 0.035, mat("cup", (0.8, 0.65, 0.1), 0.25, 1), r2=0.055)
    # poster with a healthy bike, framed photos
    poster = OUT / "poster.jpg"
    if poster.exists():
        box("pf", (-0.05 - 0.67, 1.69, 2.36), (0.66, 0.012, 0.50), mat("pfr", (0.02, 0.02, 0.02), 0.4))
        image_plane(poster, (-0.72, 1.682, 2.36), 0.62, 0.465)
    # floor lamp + warm lights
    cyl((-1.38, 1.35, 0), (-1.38, 1.35, 1.62), 0.013, mat("lampst", (0.05, 0.05, 0.05), 0.4))
    cyl((-1.38, 1.35, 1.58), (-1.38, 1.35, 1.86), 0.17, mat("shade", (1.0, 0.70, 0.38), 1, emit=2.2), r2=0.11)
    area((-1.2, 0.9, 1.9), (0, 1.4, 1.2), 0.5, 24, (1, 0.62, 0.32))
    area((0.3, -1.2, 2.7), (0, 0.9, 1.0), 1.4, 46, (1, 0.80, 0.58))
    area((0.62, 1.4, 1.8), (0.3, 0, 1), 0.8, 7, (0.35, 0.5, 1))
    # chair behind Hüseyin (backrest)
    ch = mat("chair", (0.05, 0.05, 0.06), 0.6)
    box("cb", (-0.20, 0.95, 1.00), (0.46, 0.08, 0.62), ch, bevel=0.05)
    # desk + things = foreground layer
    n0 = set(D.objects)
    top = wood("desk", (0.40, 0.21, 0.10), 0.35)
    box("top", (0, 0.05, 0.74), (2.4, 0.72, 0.04), top, bevel=0.006)
    box("fr", (0, -0.27, 0.42), (2.3, 0.03, 0.62), wood("dfr", (0.30, 0.15, 0.07)), bevel=0.004)
    monitor((-0.42, 0.02, 0.76), 0.62)
    tea((0.30, -0.12, 0.76))
    box("nb", (0.08, -0.10, 0.765), (0.17, 0.23, 0.012), mat("nb", (0.8, 0.75, 0.6), 0.7), rot=(0, 0, 0.3), bevel=0.003)
    cyl((0.02, -0.16, 0.776), (0.13, -0.06, 0.776), 0.004, mat("pen", (0.05, 0.1, 0.5), 0.3))
    toy = motorcycle(False, (0.02, 0.12, 0.5), (0.50, 0.02, 0.76), 0.5, 0.0)
    toy.scale = (0.11, 0.11, 0.11)
    fg = [o for o in D.objects if o not in n0]
    world((0.02, 0.03, 0.05), 0.5)
    camera((0.0, -3.05, 1.42), (0.0, 0.6, 1.30), 50, 5.6, (0, 0.55, 1.3))
    shoot("oda", {"h_seat": (-0.15, 0.6, 0.78), "h_top": (-0.15, 0.6, 1.42), "m_foot": (0.36, 0.75, 0.0), "m_top": (0.36, 0.75, 1.78), "desk": (0, 0.1, 0.76)}, fg)


def screen_insert():
    start()
    box("wall", (0, 1.6, 1.4), (6, 0.1, 3.2), mat("wall", (0.13, 0.27, 0.30), 0.85, noise=0.1, scale=3))
    top = wood("desk", (0.40, 0.21, 0.10), 0.35)
    box("top", (0, 0.05, 0.74), (3, 1.0, 0.04), top, bevel=0.006)
    m = monitor((0, 0.30, 0.76), math.pi, power=9)
    m.scale = (1.5, 1.0, 2.35)
    key = mat("kb", (0.05, 0.05, 0.055), 0.5)
    box("kb", (-0.05, -0.12, 0.775), (0.52, 0.17, 0.02), key, bevel=0.006)
    kc = mat("kc", (0.12, 0.12, 0.13), 0.5)
    for r in range(5):
        for c in range(15):
            box("k", (-0.29 + c * 0.0335, -0.185 + r * 0.032, 0.789), (0.028, 0.026, 0.01), kc, bevel=0.003)
    loft([(-0.05, 0.79, 0.015, 0.012, 0.012, 2.4), (0, 0.79, 0.032, 0.022, 0.014, 2.4), (0.05, 0.79, 0.018, 0.012, 0.012, 2.4)], key).location = (0.36, -0.12, 0)
    tea((-0.44, -0.08, 0.76))
    area((-1.2, -0.6, 2.2), (0, 0, 0.8), 0.6, 26, (1, 0.62, 0.32))
    area((0.9, -1.2, 2.0), (0, 0.3, 1.2), 0.8, 8, (0.5, 0.65, 1))
    books(0.55, 0.95, 1.45, 0.76, seed=9)
    world((0.02, 0.03, 0.05), 0.5)
    camera((0, -2.0, 1.36), (0, 0.3, 1.36), 46)
    s = 0.36 * 2.35 + 0.76
    hw, hh = 0.595 / 2 * 1.5, 0.345 / 2 * 2.35
    shoot("ekran", {"tl": (-hw, 0.286, s + hh), "br": (hw, 0.286, s - hh)})


# ---------- street pieces ----------
def window(x, y, z, w=0.9, h=1.2, rot=0.0, curtain=(0.8, 0.78, 0.7), balcony=False, parent=None, seed=0):
    P = dict(parent=parent)
    fr = D.materials.get("winfr") or mat("winfr", (0.82, 0.82, 0.8), 0.5)
    gl = D.materials.get("wingl") or mat("wingl", (0.10, 0.14, 0.18), 0.06, coat=1)
    box("g", (x, y + 0.03, z), (w, 0.02, h), gl, **P)
    box("c", (x - w * 0.27, y + 0.015, z), (w * 0.34, 0.01, h), mat("curt", curtain, 0.9), **P)
    for dx in (-w / 2, 0, w / 2):
        box("f", (x + dx, y - 0.01, z), (0.05, 0.07, h + 0.05), fr, **P)
    for dz in (-h / 2, h / 2):
        box("f", (x, y - 0.015, z + dz), (w + 0.054, 0.072, 0.054), fr, **P)
    box("sill", (x, y - 0.06, z - h / 2 - 0.05), (w + 0.2, 0.18, 0.05), D.materials.get("stone") or mat("stone", (0.6, 0.57, 0.52), 0.8), **P)
    if balcony:
        st = D.materials.get("stone") or mat("stone", (0.6, 0.57, 0.52), 0.8)
        ir = D.materials.get("iron") or mat("iron", (0.05, 0.05, 0.06), 0.5, 0.6)
        zb = z - h / 2 - 0.12
        box("slab", (x, y - 0.4, zb), (w + 0.9, 0.85, 0.12), st, bevel=0.01, **P)
        for k in range(int((w + 0.8) / 0.12) + 1):
            xx = x - (w + 0.8) / 2 + k * 0.12
            cyl((xx, y - 0.78, zb), (xx, y - 0.78, zb + 0.85), 0.010, ir, seg=8, **P)
        cyl((x - (w + 0.85) / 2, y - 0.78, zb + 0.86), (x + (w + 0.85) / 2, y - 0.78, zb + 0.86), 0.02, ir, seg=10, **P)
        rnd = random.Random(seed)
        for k in range(3):  # laundry / flower pots
            xx = x - w / 2 + k * w / 2
            if seed % 2:
                box("cl", (xx, y - 0.82, zb + 0.62), (0.26, 0.015, 0.42), mat("cl", rnd.choice([(0.8, 0.15, 0.1), (0.9, 0.9, 0.9), (0.1, 0.3, 0.6), (0.9, 0.7, 0.1)]), 0.9), rot=(0, rnd.uniform(-0.04, 0.04), 0), **P)
            else:
                cyl((xx, y - 0.62, zb + 0.06), (xx, y - 0.62, zb + 0.24), 0.08, mat("pot", (0.55, 0.2, 0.1), 0.8), r2=0.11, **P)
                bush((xx, y - 0.62, zb + 0.38), 0.17, seed * 7 + k, parent, flowers=(0.85, 0.08, 0.15))


def bush(loc, r, seed=0, parent=None, flowers=None, count=130, green=(0.10, 0.27, 0.05)):
    rnd = random.Random(seed)
    vs, fs = [], []
    fv, ff = [], []
    for k in range(count):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() * r * rnd.uniform(0.55, 1.05)
        c = Vector(loc) + d
        s = r * rnd.uniform(0.16, 0.30) if count < 400 else r * rnd.uniform(0.07, 0.13)
        u = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        w = u.cross(d.normalized())
        w = w.normalized() if w.length > 0.01 else Vector((1, 0, 0))
        tv, tf = (fv, ff) if flowers and rnd.random() < 0.22 else (vs, fs)
        i = len(tv)
        tv += [c - u * s, c + w * s * 0.5, c + u * s, c - w * s * 0.5]
        tf.append((i, i + 1, i + 2, i + 3))
    for v, f, col in ((vs, fs, green), (fv, ff, flowers)):
        if v:
            me = D.meshes.new("bush")
            me.from_pydata([tuple(q) for q in v], [], f)
            link(D.objects.new("bush", me), mat("bushm", col, 0.6, noise=0.5, scale=2.5), parent=parent)


def ground():
    box("road", (0, 60, -0.20), (240, 200, 0.1), mat("asphalt", (0.17, 0.17, 0.18), 0.9, noise=0.35, scale=25, bump=0.5))


def sidewalk(x0, x1, y0, y1, seed=1, parent=None):
    rnd = random.Random(seed)
    ms = [mat(f"pv{i}", c, 0.85, noise=0.18, scale=6) for i, c in enumerate([(0.46, 0.43, 0.40), (0.42, 0.39, 0.37), (0.50, 0.46, 0.42)])]
    s = 0.40
    y = y0
    row = 0
    while y < y1:
        x = x0 - (s / 2 if row % 2 else 0)
        while x < x1:
            box("pav", (x + s / 2, y + s / 2, -0.045 + rnd.uniform(-0.003, 0.003)), (s - 0.012, s - 0.012, 0.09), rnd.choice(ms), bevel=0.008, parent=parent)
            x += s
        y += s
        row += 1
    box("bed", ((x0 + x1) / 2, (y0 + y1) / 2, -0.08), (x1 - x0, y1 - y0, 0.13), mat("bed", (0.2, 0.19, 0.18), 0.95), parent=parent)
    cb = mat("curb", (0.62, 0.6, 0.56), 0.8, noise=0.2, scale=5)
    n = int((x1 - x0) / 0.8)
    for k in range(n):
        box("curb", (x0 + 0.4 + k * 0.8, y0 - 0.08, -0.07), (0.79, 0.16, 0.16), cb, bevel=0.015, parent=parent)


def shutter(x, y, w, h, color, parent=None):
    vs, fs = [], []
    n = int(h / 0.0125)
    for i in range(n + 1):
        z = h * i / n
        yy = y + 0.018 * math.cos(z / 0.1 * 2 * math.pi)
        vs += [(x - w / 2, yy, z), (x + w / 2, yy, z)]
        if i:
            fs.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    me = D.meshes.new("shutter")
    me.from_pydata(vs, [], fs)
    link(D.objects.new("shutter", me), mat("shut", color, 0.5, 0.3, noise=0.3, scale=4), True, parent)
    dk = mat("dk", (0.10, 0.10, 0.11), 0.6)
    for sx in (-1, 1):
        box("j", (x + sx * (w / 2 + 0.05), y - 0.02, h / 2), (0.1, 0.12, h), dk, parent=parent)
    box("j", (x, y - 0.05, h + 0.12), (w + 0.2, 0.22, 0.26), dk, bevel=0.01, parent=parent)
    box("h", (x, y - 0.04, 0.10), (w, 0.04, 0.09), dk, parent=parent)
    cyl((x, y - 0.10, 0.12), (x, y - 0.06, 0.12), 0.03, mat("lk", (0.7, 0.6, 0.3), 0.3, 1), parent=parent)


def plaster(name, c):
    return mat(name, c, 0.9, noise=0.14, scale=1.3, bump=0.12)


def facade(origin, rot, width, floors, color, seed, ground_floor=True):
    """A plain Turkish apartment block; front face at local y=0."""
    e = D.objects.new("fac", None)
    bpy.context.scene.collection.objects.link(e)
    P = dict(parent=e)
    hgt = 3.0 * floors
    box("b", (0, 3, hgt / 2), (width, 6, hgt), plaster(f"pl{seed}", color), **P)
    for f in range(1, floors):
        box("band", (0, -0.03, 3.0 * f), (width + 0.06, 0.12, 0.14), mat("band", (0.75, 0.72, 0.66), 0.8), **P)
        n = int(width / 2.1)
        for k in range(n):
            window(-width / 2 + (k + 0.5) * width / n, -0.01, 3.0 * f + 1.5, balcony=(k + f + seed) % 3 == 0, seed=seed + k + f, **P)
    if ground_floor:
        window(-width / 4, -0.01, 1.5, **P)
        box("door", (width / 5, -0.02, 1.05), (1.0, 0.08, 2.1), wood("door", (0.25, 0.10, 0.05)), bevel=0.01, **P)
    e.location, e.rotation_euler = origin, (0, 0, rot)
    return e


def car(loc, rot, color):
    e = D.objects.new("car", None)
    bpy.context.scene.collection.objects.link(e)
    P = dict(parent=e)
    body = mat("carp", color, 0.25, coat=1)
    gl = mat("carg", (0.03, 0.04, 0.05), 0.05)
    loft([(-2.0, 0.62, 0.70, 0.16, 0.25, 4), (-1.9, 0.62, 0.80, 0.24, 0.34, 4.5), (-0.9, 0.62, 0.85, 0.27, 0.36, 5), (0.9, 0.62, 0.85, 0.25, 0.36, 5), (1.85, 0.60, 0.78, 0.17, 0.32, 4.5), (2.0, 0.58, 0.68, 0.10, 0.22, 4)], body, **P)
    loft([(-1.75, 0.90, 0.66, 0.05, 0.12, 5), (-1.25, 1.02, 0.68, 0.40, 0.25, 6), (0.0, 1.02, 0.69, 0.44, 0.25, 6), (0.35, 1.02, 0.68, 0.41, 0.25, 6), (1.05, 0.88, 0.66, 0.03, 0.12, 5)], body, **P)
    loft([(-1.72, 1.06, 0.60, 0.02, 0.10, 6), (-1.28, 1.13, 0.695, 0.20, 0.20, 7), (0.0, 1.13, 0.705, 0.22, 0.20, 7), (0.40, 1.13, 0.695, 0.20, 0.20, 7), (1.0, 1.00, 0.62, 0.02, 0.10, 6)], gl, **P)
    rb, rm = mat("ct", (0.02, 0.02, 0.02), 0.9), mat("cr", (0.6, 0.6, 0.62), 0.3, 1)
    for x in (-1.25, 1.25):
        for y in (-0.78, 0.78):
            cyl((x, y - 0.1, 0.31), (x, y + 0.1, 0.31), 0.31, rb, bevel=0.03, **P)
            cyl((x, y - 0.11, 0.31), (x, y + 0.11, 0.31), 0.19, rm, bevel=0.01, **P)
    for y in (-0.55, 0.55):
        box("hl", (1.96, y, 0.66), (0.08, 0.26, 0.12), mat("chl", (1, 1, 0.9), 0.1, emit=0.6), bevel=0.02, **P)
        box("tl", (-1.96, y, 0.70), (0.08, 0.26, 0.12), mat("ctl", (0.7, 0.01, 0.01), 0.1, emit=0.5), bevel=0.02, **P)
    box("pl", (2.0, 0, 0.45), (0.02, 0.5, 0.11), mat("cpl", (0.9, 0.9, 0.9), 0.4), **P)
    e.location, e.rotation_euler = loc, (0, 0, rot)


def tree(loc, h=3.2, seed=1, r=1.25):
    x, y, z = loc
    bark = mat("bark", (0.20, 0.13, 0.08), 0.95, noise=0.5, scale=12, bump=0.8)
    tube([(x, y, z - 0.1), (x + 0.05, y, z + h * 0.4), (x - 0.05, y, z + h * 0.8), (x + 0.05, y, z + h)], 0.11, bark)
    rnd = random.Random(seed)
    for k in range(6):
        a = k * 1.05
        c = (x + r * 0.6 * math.cos(a), y + r * 0.6 * math.sin(a), z + h + rnd.uniform(-0.1, 0.9))
        tube([(x, y, z + h * 0.75), (x + 0.3 * math.cos(a), y + 0.3 * math.sin(a), z + h * 0.95), c], 0.035, bark)
        bush(c, r * 0.62, seed * 10 + k, count=900, green=(0.14, 0.30, 0.05))


def street_wall():
    """Kemal's garage front."""
    ground()
    sidewalk(-4.4, 4.4, -1.6, 1.6)
    box("bld", (0, 4.0, 4.5), (12, 4.8, 9), plaster("wallp", (0.72, 0.50, 0.30)))
    box("base", (0, 1.585, 0.30), (12, 0.06, 0.6), mat("basem", (0.36, 0.33, 0.31), 0.85, noise=0.3, scale=5))
    shutter(-0.75, 1.52, 2.3, 2.25, (0.16, 0.30, 0.38))
    sg = mat("sgn", (0.09, 0.17, 0.28), 0.5)
    box("sign", (-0.75, 1.46, 2.86), (2.3, 0.09, 0.46), sg, bevel=0.01)
    text3d("GARAJ", (-0.75, 1.405, 2.86), 0.30, mat("sgt", (0.95, 0.9, 0.75), 0.5), font=FONT)
    box("door", (1.35, 1.57, 1.08), (0.98, 0.10, 2.16), wood("dr", (0.30, 0.12, 0.06)), bevel=0.01)
    box("dg", (1.35, 1.51, 1.62), (0.5, 0.03, 0.62), mat("dgl", (0.12, 0.16, 0.18), 0.08), bevel=0.01)
    cyl((1.72, 1.50, 1.0), (1.72, 1.44, 1.0), 0.03, mat("kn", (0.8, 0.65, 0.3), 0.25, 1))
    text3d("No: 14", (1.35, 1.50, 2.33), 0.13, mat("no", (0.95, 0.95, 0.95), 0.5), font=FONT)
    box("band", (0, 1.56, 3.35), (12, 0.14, 0.16), mat("band", (0.80, 0.74, 0.64), 0.8))
    window(-0.95, 1.58, 4.75, 1.0, 1.35, balcony=True, seed=3)
    window(1.15, 1.58, 4.75, 1.0, 1.35, balcony=False, seed=4)
    # AC unit, cable, pots, crate, tyres
    box("ac", (0.42, 1.44, 3.85), (0.72, 0.26, 0.5), mat("ac", (0.82, 0.82, 0.8), 0.5), bevel=0.02)
    cyl((0.30, 1.31, 3.85), (0.30, 1.30, 3.85), 0.19, mat("acf", (0.12, 0.12, 0.12), 0.6))
    tube([(0.55, 1.5, 3.6), (0.57, 1.52, 2.9), (0.55, 1.52, 2.4)], 0.012, mat("cab", (0.05, 0.05, 0.05), 0.7))
    for i, (x, r) in enumerate(((2.02, 0.15), (0.66, 0.13))):
        cyl((x, 1.35, 0), (x, 1.35, 0.27), r * 0.8, mat("pot", (0.58, 0.22, 0.10), 0.8), r2=r * 1.05)
        bush((x, 1.35, 0.50), 0.27, 30 + i, flowers=(0.9, 0.12, 0.25), count=260)
    for k in range(3):
        torus((-2.12, 1.28, 0.09 + k * 0.165), 0.215, 0.085, mat("tyre", (0.03, 0.03, 0.032), 0.9, bump=0.3, scale=40), rot=(0, 0, 0))


def street():
    start()
    street_wall()
    b = motorcycle(True, loc=(0.30, -0.35, 0.0), lean=0.10)
    b.rotation_euler = (0.10, 0, -0.16)
    sun((0.85, 0.12, -0.55), 4.2, (1.0, 0.86, 0.66), 0.02)
    world((0.75, 0.82, 0.95), 0.75, (0.35, 0.55, 0.95))
    tree((-2.75, 0.2, 0), 3.4, 4)  # mostly its shadow and a branch
    camera((0.0, -7.2, 1.45), (0.0, 0, 1.62), 38, 8, (0, 0, 1))
    shoot("sokak", {"foot": (0, 0.35, 0), "top": (0, 0.35, 1.78), "ffoot": (0, -0.75, 0), "ftop": (0, -0.75, 1.78), "bike": (0.30, -0.35, 0.6)}, [b])
    # damage close-ups, same light
    sc = bpy.context.scene
    for n, l, t, ln in (("hasar-far", (2.43, -1.75, 1.18), (0.90, -0.40, 0.86), 62), ("hasar-depo", (0.83, -2.35, 1.35), (0.50, -0.42, 0.86), 58), ("hasar-gidon", (1.78, -1.55, 1.75), (0.73, -0.50, 1.02), 58)):
        camera(l, t, ln, 5.6)
        shoot(n)
    b.rotation_euler = (0.10, 0, -0.5)
    b.location = (0.0, -0.35, 0)
    sc.render.resolution_x, sc.render.resolution_y = int(1400 * SCALE), int(1000 * SCALE)
    camera((0.35, -4.0, 1.25), (0.0, -0.35, 0.58), 50, 8)
    shoot("ilan-foto")


def street_long():
    """Looking down the neighbourhood street."""
    start()
    ground()
    sidewalk(-2.6, 2.6, -2.2, 0.0, 3)
    for o in list(D.objects):
        pass
    cols = [(0.78, 0.62, 0.42), (0.62, 0.70, 0.66), (0.80, 0.48, 0.36), (0.75, 0.73, 0.62), (0.55, 0.62, 0.74)]
    for i in range(4):
        facade((-4.6, 5.5 + i * 7.2, 0), math.pi / 2, 7, 4 + (i % 2), cols[i], i)
        facade((4.4, 4.0 + i * 7.2, 0), -math.pi / 2, 7, 3 + (i % 3), cols[(i + 2) % 5], i + 7)
    for y in range(2, 34, 1):
        for sx in (-1, 1):
            box("sw", (sx * 3.7, y + 0.0, -0.07), (1.5, 0.98, 0.14), D.materials.get("swm") or mat("swm", (0.5, 0.47, 0.43), 0.9, noise=0.2, scale=4), bevel=0.01)
    car((-2.45, 9.5, -0.15), -math.pi / 2, (0.75, 0.75, 0.76))
    car((2.4, 13.5, -0.15), math.pi / 2, (0.05, 0.14, 0.30))
    car((-2.45, 15.5, -0.15), -math.pi / 2, (0.35, 0.04, 0.04))
    tree((3.35, 4.2, 0), 3.0, 2, 1.2)
    tree((-3.4, 10.0, 0), 3.4, 6, 1.3)
    tree((3.35, 15.0, 0), 3.4, 8, 1.4)
    # mosque far away, power lines
    st = mat("mos", (0.40, 0.36, 0.31), 0.9, noise=0.1, scale=0.6)
    cyl((1.0, 46, 0), (1.0, 46, 17), 0.75, st)
    cyl((1.0, 46, 12), (1.0, 46, 12.6), 1.25, st)
    cyl((1.0, 46, 17), (1.0, 46, 21), 0.8, mat("lead", (0.28, 0.33, 0.38), 0.5), r2=0.02)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=4.2, location=(-3.2, 50, 8.5))
    link(bpy.context.object, D.materials["lead"], True)
    box("mb", (-3.2, 50, 4), (9, 9, 9), st)
    for k in range(3):
        tube([(-4.5, 6 + k * 6, 7), (0, 7 + k * 6, 6.2), (4.4, 8 + k * 6, 7.2)], 0.012, mat("line", (0.02, 0.02, 0.02), 0.8))
    sun((0.95, 0.0, 0.62), 4.0, (1.0, 0.84, 0.62), 0.02)
    world((0.95, 0.86, 0.75), 0.8, (0.30, 0.52, 0.95))
    camera((0.0, -5.6, 1.5), (0.0, 4, 1.95), 45, 4.0, (0, -0.6, 1.4))
    shoot("mahalle", {"foot": (0, -0.8, 0), "top": (0, -0.8, 1.78)})


# ---------- notary ----------
def notary(front=True):
    start()
    wl = plaster("nwall", (0.74, 0.72, 0.66))
    box("wall", (0, 2.0, 1.5), (7, 0.1, 3.2), wl)
    box("side", (-2.3, 0, 1.5), (0.1, 6, 3.2), wl)
    box("side", (2.3, 0, 1.5), (0.1, 6, 3.2), wl)
    box("ceil", (0, 0, 3.0), (7, 8, 0.1), mat("ceil", (0.85, 0.85, 0.83), 0.9))
    box("floor", (0, 0, -0.05), (7, 8, 0.1), mat("fl", (0.42, 0.40, 0.37), 0.25, noise=0.15, scale=2))
    pan = wood("pan", (0.36, 0.20, 0.11))
    for k in range(9):
        box("pnl", (-2.0 + k * 0.5, 1.93, 0.55), (0.485, 0.03, 1.1), pan, bevel=0.008)
    box("rail", (0, 1.915, 1.12), (5, 0.06, 0.06), pan, bevel=0.008)
    lp = mat("panel", (1, 0.98, 0.93), 1, emit=3.0)
    for x in (-0.6, 0.6):
        box("lp", (x, 0.6, 2.94), (0.55, 1.1, 0.02), lp)
    area((0, -0.6, 2.85), (0, 0.6, 1.0), 1.8, 85, (1, 0.96, 0.88))
    area((-1.9, -1.5, 2.0), (0, 0.8, 1.2), 1.2, 30, (0.85, 0.93, 1))
    world((0.5, 0.55, 0.6), 0.35)
    fg = None
    if front:
        sh = wood("ns", (0.30, 0.16, 0.08))
        for z in (1.35, 1.80, 2.25):
            box("sh", (0.98, 1.80, z), (1.5, 0.32, 0.03), sh, bevel=0.004)
        for x in (0.24, 1.72):
            box("sh", (x, 1.80, 1.85), (0.03, 0.32, 1.4), sh)
        pal = [(0.05, 0.14, 0.34), (0.35, 0.04, 0.05), (0.04, 0.22, 0.16), (0.08, 0.08, 0.09)]
        for i, z in enumerate((1.37, 1.82)):
            rnd = random.Random(i)
            x = 0.29
            while x < 1.66:
                c = rnd.randrange(4)
                box("bn", (x, 1.76, z + 0.16), (0.066, 0.24, 0.32), D.materials.get(f"bn{c}") or mat(f"bn{c}", pal[c], 0.5), bevel=0.004)
                box("lb", (x, 1.637, z + 0.20), (0.045, 0.003, 0.10), D.materials.get("lbl") or mat("lbl", (0.9, 0.9, 0.86), 0.7))
                x += 0.071
        sg = mat("nsg", (0.45, 0.02, 0.03), 0.4)
        box("sign", (-0.42, 1.93, 2.40), (1.06, 0.05, 0.30), sg, bevel=0.01)
        text3d("NOTERLİK", (-0.42, 1.90, 2.40), 0.175, mat("nst", (0.95, 0.85, 0.55), 0.3, 0.6), font=FONT)
        cyl((-0.72, 1.94, 1.86), (-0.72, 1.90, 1.86), 0.16, mat("ck", (0.05, 0.05, 0.05), 0.4), seg=48)
        cyl((-0.72, 1.90, 1.86), (-0.72, 1.897, 1.86), 0.142, mat("ckf", (0.95, 0.95, 0.92), 0.5), seg=48)
        hd = mat("ckh", (0.02, 0.02, 0.02), 0.5)
        cyl((-0.72, 1.893, 1.86), (-0.72 + 0.05, 1.893, 1.86 + 0.065), 0.006, hd)
        cyl((-0.72, 1.892, 1.86), (-0.72 - 0.09, 1.892, 1.86 + 0.06), 0.004, hd)
        n0 = set(D.objects)
        dk = wood("ndesk", (0.34, 0.17, 0.08), 0.3)
        box("top", (0, 0.0, 0.76), (2.5, 0.85, 0.05), dk, bevel=0.008)
        for k in range(5):
            box("fp", (-1.0 + k * 0.5, -0.36, 0.38), (0.48, 0.03, 0.70), dk, bevel=0.012)
        monitor((0.52, 0.12, 0.785), -0.5, (0.8, 0.9, 1), 4).scale = (0.85, 0.85, 0.85)
        pw = mat("paper", (0.93, 0.93, 0.90), 0.8)
        for k in range(5):
            box("pp", (-0.12 + 0.006 * k, -0.18, 0.788 + k * 0.002), (0.21, 0.297, 0.0015), pw, rot=(0, 0, 0.05 * k - 0.1))
        for k in range(8):
            box("pp", (-0.72, 0.05, 0.79 + k * 0.012), (0.23, 0.31, 0.011), mat("pf", [(0.75, 0.6, 0.3), (0.9, 0.9, 0.87)][k % 2], 0.8), rot=(0, 0, 0.06 * (k % 3)))
        cyl((-0.42, -0.2, 0.785), (-0.42, -0.2, 0.82), 0.032, mat("st", (0.5, 0.03, 0.03), 0.4))
        cyl((-0.42, -0.2, 0.82), (-0.42, -0.2, 0.90), 0.012, mat("st2", (0.15, 0.07, 0.03), 0.3), r2=0.02)
        box("np", (0.10, -0.36, 0.83), (0.36, 0.05, 0.085), mat("np", (0.65, 0.5, 0.2), 0.25, 1), bevel=0.006)
        text3d("NOTER", (0.10, -0.388, 0.832), 0.055, mat("npt", (0.05, 0.03, 0.02), 0.5), font=FONT, extrude=0.002)
        tea((-0.55, -0.24, 0.785))
        fg = [o for o in D.objects if o not in n0]
        camera((0.0, -3.2, 1.5), (0.0, 0.6, 1.38), 50, 5.6, (0, 0.6, 1.3))
        shoot("noter", {"seat": (0, 0.7, 0.78), "top": (0, 0.7, 1.42), "desk": (0, 0, 0.785)}, fg)
    else:
        # customers' side: door, framed notices, chairs, plant
        box("door", (-0.95, 1.93, 1.05), (0.95, 0.12, 2.1), wood("nd", (0.45, 0.27, 0.15)), bevel=0.01)
        box("dg", (-0.95, 1.865, 1.45), (0.55, 0.02, 0.9), mat("dgl", (0.55, 0.65, 0.7), 0.15, emit=0.35), bevel=0.01)
        fr = mat("frm", (0.08, 0.05, 0.03), 0.4)
        for x, z, w, h in ((0.05, 1.85, 0.42, 0.58), (0.62, 1.95, 0.5, 0.36), (0.62, 1.52, 0.5, 0.36), (1.2, 1.85, 0.42, 0.58)):
            box("fr", (x, 1.93, z), (w, 0.03, h), fr, bevel=0.005)
            box("fi", (x, 1.912, z), (w - 0.06, 0.004, h - 0.06), mat("fi", (0.88, 0.86, 0.80), 0.7))
            for k in range(int((h - 0.14) / 0.045)):
                box("ln", (x, 1.909, z + h / 2 - 0.09 - k * 0.045), ((w - 0.14) * (0.6 if k == 0 else 1), 0.002, 0.012), D.materials.get("ink") or mat("ink", (0.15, 0.15, 0.18), 0.8))
        cr = mat("chr", (0.05, 0.12, 0.25), 0.5)
        for x in (0.15, 0.72, 1.29):
            box("cs", (x, 1.55, 0.46), (0.5, 0.48, 0.06), cr, bevel=0.02)
            box("cb", (x, 1.80, 0.78), (0.5, 0.05, 0.45), cr, bevel=0.02)
        cyl((-1.62, 1.6, 0), (-1.62, 1.6, 0.35), 0.15, mat("pot", (0.85, 0.85, 0.83), 0.4), r2=0.19)
        for k in range(14):
            a = k * 2.4
            tube([(-1.62, 1.6, 0.3), (-1.62 + 0.12 * math.cos(a), 1.6 + 0.1 * math.sin(a), 0.9 + 0.05 * (k % 5)), (-1.62 + 0.42 * math.cos(a), 1.6 + 0.3 * math.sin(a), 0.95 + 0.12 * (k % 5))], 0.016, mat("leaf", (0.05, 0.24, 0.07), 0.4))
        camera((0.0, -3.2, 1.5), (0.0, 0.6, 1.42), 46, 4.0, (0, 0.2, 1.4))
        shoot("noter-musteri", {"foot": (0, 0.3, 0), "top": (0, 0.3, 1.78)})


def notary_outside():
    start()
    ground()
    sidewalk(-4.4, 4.4, -1.6, 1.6, 5)
    box("bld", (0, 4.0, 4.5), (12, 4.8, 9), plaster("w2", (0.62, 0.66, 0.66)))
    box("base", (0, 1.585, 0.30), (12, 0.06, 0.6), mat("basem", (0.25, 0.25, 0.27), 0.6, noise=0.2, scale=5))
    red = mat("rd", (0.50, 0.02, 0.03), 0.4)
    box("sign", (0, 1.45, 2.95), (3.1, 0.14, 0.62), red, bevel=0.015)
    text3d("12. NOTERLİK", (0, 1.37, 2.95), 0.36, mat("wt", (1, 0.97, 0.9), 0.4, emit=0.6), font=FONT)
    gl = mat("gls", (0.16, 0.20, 0.22), 0.05, coat=1)
    al = mat("al", (0.55, 0.55, 0.57), 0.35, 1)
    for x, w in ((-1.15, 1.0), (1.15, 1.0)):
        box("g", (x, 1.56, 1.45), (w, 0.03, 1.7), gl)
        for k in range(12):
            box("bl", (x, 1.538, 0.72 + k * 0.135), (w - 0.06, 0.006, 0.055), D.materials.get("bld") or mat("bld", (0.75, 0.75, 0.72), 0.7))
        for dx in (-w / 2, w / 2):
            box("f", (x + dx, 1.53, 1.45), (0.06, 0.08, 1.78), al)
        for z in (0.58, 2.32):
            box("f", (x, 1.525, z), (w + 0.066, 0.082, 0.066), al)
    box("d", (0, 1.56, 1.15), (0.98, 0.03, 2.3), mat("dg", (0.55, 0.42, 0.24), 0.1, emit=0.8))
    for dx in (-0.5, 0, 0.5):
        box("f", (dx, 1.52, 1.15), (0.06, 0.08, 2.3), al)
    box("f", (0, 1.52, 2.32), (1.06, 0.08, 0.07), al)
    box("band", (0, 1.56, 3.5), (12, 0.14, 0.16), mat("band", (0.8, 0.78, 0.74), 0.8))
    window(-0.95, 1.58, 4.75, 1.0, 1.35, seed=3)
    window(1.0, 1.58, 4.75, 1.0, 1.35, balcony=True, seed=6)
    for i, x in enumerate((-1.85, 1.9)):
        cyl((x, 1.3, 0), (x, 1.3, 0.42), 0.16, mat("pt", (0.8, 0.8, 0.78), 0.6), r2=0.2)
        bush((x, 1.3, 0.75), 0.36, 50 + i, count=420)
    b = motorcycle(True, loc=(0.12, -0.55, 0.0), lean=0.10, rot=-0.14)
    sun((0.95, 0.10, -0.75), 4.0, (1.0, 0.66, 0.38), 0.02)
    world((0.95, 0.72, 0.55), 0.7, (0.35, 0.45, 0.85))
    camera((0.0, -7.2, 1.45), (0.0, 0, 1.62), 40, 8, (0, 0, 1))
    shoot("noter-dis", {"foot": (0, 0.35, 0), "top": (0, 0.35, 1.78), "ffoot": (0, -1.0, 0), "ftop": (0, -1.0, 1.78)}, [b])


def poster():
    start(1000, 750)
    motorcycle(False, (0.03, 0.16, 0.55), rot=-0.35)
    box("g", (0, 0, -0.05), (30, 30, 0.1), mat("g", (0.75, 0.32, 0.05), 0.35))
    world((0.95, 0.45, 0.12), 0.9)
    area((-1, -4, 4), (0, 0, 0.5), 2.5, 420)
    camera((0.9, -3.6, 0.95), (0.0, 0, 0.62), 46)
    shoot("poster")


SETS = {"poster": poster, "oda": room, "ekran": screen_insert, "sokak": street, "mahalle": street_long,
        "noter": notary, "noter-musteri": lambda: notary(False), "noter-dis": notary_outside}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    names = [a for a in sys.argv[2:] if a in SETS] or list(SETS)
    for n in names:
        SETS[n]()
        f = OUT / "sets.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        f.write_text(json.dumps({**old, **ANCHORS}, indent=1))
