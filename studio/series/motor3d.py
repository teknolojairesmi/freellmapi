"""3D set pieces shared by the series: helpers, materials and the motorcycle ("kazalı" or sağlam)."""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Euler, Vector

D = bpy.data


# ---------- helpers ----------
def reset(w: int, h: int, samples: int) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.world = D.worlds.new("w")
    sc.world.use_nodes = True


def mat(name, color, rough=0.5, metal=0.0, emit=0.0, noise=0.0, scale=8.0, coat=0.0, bump=0.0, alpha=1.0, color2=None):
    m = D.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Alpha"].default_value = alpha
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if noise or bump:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 8
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        if noise:
            r = nt.nodes.new("ShaderNodeValToRGB")
            dark = color2 or tuple(c * (1 - noise) for c in color)
            r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.35, 0.65
            r.color_ramp.elements[0].color = (*dark, 1)
            r.color_ramp.elements[1].color = (*color, 1)
            nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
            nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
        if bump:
            bp = nt.nodes.new("ShaderNodeBump")
            bp.inputs["Strength"].default_value = bump
            bp.inputs["Distance"].default_value = 0.02
            nt.links.new(n.outputs["Fac"], bp.inputs["Height"])
            nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def link(o, m=None, smooth=False, parent=None):
    if o.name not in bpy.context.scene.collection.all_objects:
        bpy.context.scene.collection.objects.link(o)
    if m:
        o.data.materials.append(m)
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    if parent:
        o.parent = parent
    return o


def box(name, loc, size, m=None, rot=(0, 0, 0), bevel=0.0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name, o.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = bevel, 3
    return link(o, m, parent=parent)


def cyl(a, b, r, m=None, r2=None, seg=32, parent=None, bevel=0.0):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    if bevel:
        k = o.modifiers.new("b", "BEVEL")
        k.width, k.segments = bevel, 2
    return link(o, m, True, parent) if not bevel else link(o, m, False, parent)


def tube(points, r, m=None, parent=None, cyclic=False):
    c = D.curves.new("tube", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = "3D", r, 5, True
    s = c.splines.new("NURBS")
    s.points.add(len(points) - 1)
    for p, q in zip(s.points, points):
        p.co = (*q, 1)
    s.use_endpoint_u, s.order_u, s.use_cyclic_u = True, min(3, len(points)), cyclic
    o = D.objects.new("tube", c)
    bpy.context.scene.collection.objects.link(o)
    if m:
        c.materials.append(m)
    o.parent = parent
    return o


def loft(sections, m=None, seg=28, parent=None, subdiv=2, name="loft"):
    """sections: (x, z, half width, half height up, half height down, exponent)."""
    vs, fs = [], []
    for x, z, w, hu, hd, e in sections:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            c, s = math.cos(a), math.sin(a)
            y = w * math.copysign(abs(c) ** (2 / e), c)
            zz = (hu if s > 0 else hd) * math.copysign(abs(s) ** (2 / e), s)
            vs.append((x, y, z + zz))
    n = len(sections)
    for j in range(n - 1):
        for i in range(seg):
            k = (i + 1) % seg
            fs.append((j * seg + i, j * seg + k, (j + 1) * seg + k, (j + 1) * seg + i))
    fs.append(tuple(range(seg - 1, -1, -1)))
    fs.append(tuple((n - 1) * seg + i for i in range(seg)))
    me = D.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    o = D.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if subdiv:
        s = o.modifiers.new("s", "SUBSURF")
        s.levels = s.render_levels = subdiv
    return link(o, m, True, parent)


def torus(loc, R, r, m=None, rot=(math.pi / 2, 0, 0), parent=None, arc_scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(location=loc, rotation=rot, major_radius=R, minor_radius=r, major_segments=96, minor_segments=20)
    o = bpy.context.object
    o.scale = arc_scale
    return link(o, m, True, parent)


def text3d(body, loc, size, m, rot=(math.pi / 2, 0, 0), extrude=0.01, font=None, parent=None, align="CENTER"):
    c = D.curves.new("t", "FONT")
    c.body, c.size, c.extrude, c.align_x, c.align_y = body, size, extrude, align, "CENTER"
    if font:
        c.font = D.fonts.load(font)
    o = D.objects.new("t", c)
    o.location, o.rotation_euler = loc, rot
    bpy.context.scene.collection.objects.link(o)
    c.materials.append(m)
    o.parent = parent
    return o


def area(loc, target, size, power, color=(1, 1, 1)):
    l = D.lights.new("a", "AREA")
    l.size, l.energy, l.color = size, power, color
    o = D.objects.new("a", l)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def sun(rot, power, color=(1, 1, 1), angle=0.03):
    l = D.lights.new("s", "SUN")
    l.energy, l.color, l.angle = power, color, angle
    o = D.objects.new("s", l)
    o.rotation_euler = rot
    bpy.context.scene.collection.objects.link(o)


def camera(loc, target, lens=35, fstop=None, focus=None, roll=0.0):
    c = D.cameras.new("c")
    c.lens = lens
    o = D.objects.new("c", c)
    o.location = loc
    q = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    o.rotation_euler = q.to_euler()
    if roll:
        o.rotation_euler = (q @ Euler((0, 0, roll)).to_quaternion()).to_euler()
    if fstop:
        c.dof.use_dof = True
        c.dof.aperture_fstop = fstop
        c.dof.focus_distance = (Vector(focus or target) - Vector(loc)).length
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def world(color, strength=1.0, top=None):
    nt = bpy.context.scene.world.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = strength
    if top is None:
        bg.inputs["Color"].default_value = (*color, 1)
        return
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*color, 1), (*top, 1)
    r.color_ramp.elements[1].position = 0.55
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], bg.inputs["Color"])


def render(path, transparent=False):
    sc = bpy.context.scene
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG" if transparent else "JPEG"
    sc.render.image_settings.quality = 95
    if transparent:
        sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


# ---------- paint with scratches (accident) ----------
def paint(name, color, damaged):
    m = mat(name, color, 0.28, 0.0, coat=0.8)
    if not damaged:
        return m
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (3.2, 30, 46)
    mp.inputs["Rotation"].default_value = (0.0, 0.28, 0.0)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.6, 6
    big = nt.nodes.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 5.5
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.585, 0.60
    r2 = nt.nodes.new("ShaderNodeValToRGB")
    r2.color_ramp.elements[0].position, r2.color_ramp.elements[1].position = 0.46, 0.52
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*color, 1)
    mix.inputs[7].default_value = (0.62, 0.62, 0.6, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], big.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(big.outputs["Fac"], r2.inputs["Fac"])
    nt.links.new(r.outputs["Color"], mul.inputs[0])
    nt.links.new(r2.outputs["Color"], mul.inputs[1])
    nt.links.new(mul.outputs[0], mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m


# ---------- motorcycle ----------
def motorcycle(damaged=True, color=(0.62, 0.02, 0.02), loc=(0, 0, 0), rot=0.0, lean=0.12):
    """Naked road bike along +X (front). Wheel radius 0.30 m, wheelbase 1.32 m."""
    root = D.objects.new("bike", None)
    bpy.context.scene.collection.objects.link(root)
    P = dict(parent=root)
    red = paint("bikepaint", color, damaged)
    black = mat("bblack", (0.018, 0.018, 0.02), 0.42)
    rubber = mat("rubber", (0.022, 0.022, 0.024), 0.85, bump=0.25, scale=60, noise=0.4)
    seatm = mat("seat", (0.03, 0.028, 0.028), 0.65, bump=0.2, scale=90)
    alu = mat("alu", (0.62, 0.62, 0.64), 0.32, 1.0, noise=0.35 if damaged else 0.0, scale=14)
    steel = mat("steel", (0.75, 0.75, 0.77), 0.18, 1.0)
    dark = mat("darkmetal", (0.09, 0.09, 0.1), 0.45, 0.8)
    exh = mat("exh", (0.55, 0.52, 0.5), 0.3, 1.0, noise=0.5 if damaged else 0.0, scale=9, color2=(0.35, 0.16, 0.07))
    lens = mat("lens", (0.85, 0.88, 0.9), 0.08, 0.0, alpha=0.35)
    amber = mat("amber", (0.95, 0.35, 0.02), 0.2, emit=0.25)
    tail = mat("tail", (0.7, 0.01, 0.01), 0.2, emit=0.4)
    F, R = (0.66, 0, 0.30), (-0.66, 0, 0.30)

    for (x, _, z), w in ((F, 0.052), (R, 0.066)):
        torus((x, 0, z), 0.248, w, rubber, arc_scale=(1, 1, 1), **P)
        torus((x, 0, z), 0.205, 0.016, dark, **P)
        cyl((x, -0.022, z), (x, 0.022, z), 0.206, None, **P).hide_render = True
        cyl((x, -0.06, z), (x, 0.06, z), 0.038, alu, bevel=0.006, **P)
        for k in range(5):
            a = 2 * math.pi * k / 5 + 0.3
            for da in (-0.13, 0.13):
                p0 = (x + 0.03 * math.cos(a), 0, z + 0.03 * math.sin(a))
                p1 = (x + 0.205 * math.cos(a + da), 0, z + 0.205 * math.sin(a + da))
                cyl(p0, p1, 0.013, dark, r2=0.010, seg=12, **P)
        for sy in (-1,):
            d = cyl((x, sy * 0.066, z), (x, sy * 0.071, z), 0.125 if x > 0 else 0.10, steel, seg=64, **P)
            cyl((x, sy * 0.073, z), (x, sy * 0.076, z), 0.07, dark, seg=48, **P)
            for k in range(12):
                a = k * math.pi / 6
                rr = 0.10 if x > 0 else 0.083
                cyl((x + rr * math.cos(a), sy * 0.064, z + rr * math.sin(a)), (x + rr * math.cos(a), sy * 0.0735, z + rr * math.sin(a)), 0.007, dark, seg=10, **P)
    box("cal", (F[0] - 0.09, -0.075, F[2] + 0.09), (0.09, 0.05, 0.05), dark, rot=(0, -0.7, 0), bevel=0.012, **P)

    # fork and steering group (bent when damaged)
    steer = D.objects.new("steer", None)
    bpy.context.scene.collection.objects.link(steer)
    steer.parent = root
    steer.location = (0.44, 0, 0.92)
    S = dict(parent=steer)
    bent = 0.0
    rel = lambda p: (p[0] - 0.44, p[1], p[2] - 0.92)
    for sy in (-0.095, 0.095):
        cyl(rel((0.66, sy, 0.30)), rel((0.545, sy, 0.62)), 0.030, dark, **S)
        cyl(rel((0.55, sy, 0.60)), rel((0.43, sy, 0.95)), 0.021, steel, **S)
        cyl(rel((0.63, sy, 0.30)), rel((0.69, sy, 0.30)), 0.032, dark, **S)
    for z, x in ((0.76, 0.495), (0.93, 0.437)):
        box("yoke", rel((x, 0, z)), (0.075, 0.25, 0.03), black, rot=(0, -0.33, 0), bevel=0.01, **S)
    # handlebar
    kink = 0.075 if damaged else 0.0
    bar = [(-0.02, 0, 0.075), (0.0, 0.10, 0.085), (0.01, 0.17, 0.15), (-0.03, 0.26, 0.17), (-0.10, 0.36, 0.165)]
    left = [(x, y, z) for x, y, z in bar]
    right = [(x - kink * (abs(y) / 0.36) ** 2, -y, z - kink * 1.9 * (abs(y) / 0.36) ** 2) for x, y, z in bar]
    tube(list(reversed(right)) + left[1:], 0.0125, steel, **S)
    for pts, sy in ((left, 1), (right, -1)):
        a, b = Vector(pts[-2]), Vector(pts[-1])
        d = (b - a).normalized()
        cyl(b - d * 0.02, b + d * 0.11, 0.019, rubber, **S)
        cyl(b - d * 0.05, b - d * 0.02, 0.025, black, bevel=0.004, **S)
        if not (damaged and sy == -1):
            cyl(b - d * 0.03 + Vector((0.03, 0, 0)), b + d * 0.11 + Vector((0.055, 0, -0.01)), 0.0055, alu, seg=12, **S)
        # mirrors
        if damaged and sy == -1:
            base = b - d * 0.05
            tube([base, base + Vector((0.03, -0.02, -0.02)), base + Vector((0.05, -0.05, -0.13))], 0.005, black, **S)
            mr = loft([(-0.008, 0, 0.01, 0.01, 0.01, 2.6), (0, 0, 0.055, 0.035, 0.035, 2.6), (0.02, 0, 0.045, 0.028, 0.028, 2.6)], black, subdiv=1, **S)
            mr.location, mr.rotation_euler = base + Vector((0.05, -0.055, -0.16)), (0.6, 0.9, 0.2)
        else:
            base = b - d * 0.05
            top = base + Vector((0.02, sy * 0.05, 0.17))
            tube([base, base + Vector((0.03, sy * 0.01, 0.08)), top], 0.0055, black, **S)
            mr = loft([(-0.012, 0, 0.062, 0.037, 0.037, 2.8), (0.0, 0, 0.066, 0.04, 0.04, 2.8), (0.03, 0, 0.04, 0.024, 0.024, 2.6)], black, subdiv=1, **S)
            mr.location = top + Vector((0, 0, 0.03))
            g = cyl((-0.0135, 0, 0), (-0.0145, 0, 0), 0.036, steel, **S)
            g.scale = (1, 1.6, 1)
            g.location = top + Vector((-0.014, 0, 0.03))
    # clocks
    cyl((0.03, 0, 0.09), (0.0, 0, 0.135), 0.05, black, bevel=0.006, **S)
    cyl((-0.0, 0, 0.134), (-0.002, 0, 0.138), 0.043, mat("dial", (0.75, 0.78, 0.8), 0.3), **S)
    # headlight
    hl = D.objects.new("hl", None)
    bpy.context.scene.collection.objects.link(hl)
    hl.parent = steer
    hl.location = (0.155, 0, 0.0)
    if damaged:
        hl.rotation_euler = (0.22, 0.20, -0.10)
    H = dict(parent=hl)
    loft([(-0.10, 0, 0.03, 0.03, 0.03, 2), (-0.075, 0, 0.075, 0.075, 0.075, 2), (-0.02, 0, 0.098, 0.098, 0.098, 2), (0.025, 0, 0.104, 0.104, 0.104, 2)], black, subdiv=1, **H)
    torus((0.026, 0, 0), 0.099, 0.0085, steel, rot=(0, math.pi / 2, 0), **H)
    bowl = mat("bowl", (0.9, 0.9, 0.92), 0.12, 1.0)
    cyl((0.027, 0, 0), (0.0272, 0, 0), 0.094, bowl if not damaged else mat("bowld", (0.35, 0.35, 0.37), 0.3, 1.0, noise=0.6, scale=30), **H)
    if not damaged:
        loft([(0.027, 0, 0.094, 0.094, 0.094, 2), (0.04, 0, 0.08, 0.08, 0.08, 2), (0.048, 0, 0.03, 0.03, 0.03, 2)], lens, subdiv=1, **H)
        cyl((0.028, 0, 0), (0.036, 0, 0), 0.02, bowl, **H)
    else:
        cyl((0.028, 0, 0), (0.0285, 0, 0), 0.034, mat("hole", (0.004, 0.004, 0.004), 0.9), **H)
        cyl((0.029, 0.0, 0), (0.05, 0.004, -0.006), 0.009, steel, seg=16, **H)
        rnd = random.Random(4)
        shard = mat("shard", (0.8, 0.88, 0.92), 0.05, 0.0, alpha=0.55)
        for k in range(17):  # broken glass teeth left on the rim
            a0 = 2 * math.pi * k / 17
            if k in (3, 4, 5, 9):
                continue
            a1 = a0 + 2 * math.pi / 17 * 0.95
            rin = 0.094 * rnd.uniform(0.3, 0.78)
            am = a0 + rnd.uniform(0.1, 0.9) * (a1 - a0)
            v = [(0.031, 0.094 * math.cos(a0), 0.094 * math.sin(a0)), (0.031, 0.094 * math.cos(a1), 0.094 * math.sin(a1)),
                 (0.034 + rnd.uniform(0, 0.006), rin * math.cos(am), rin * math.sin(am))]
            me = D.meshes.new("sh")
            me.from_pydata(v, [], [(0, 1, 2)])
            o = D.objects.new("sh", me)
            so = o.modifiers.new("s", "SOLIDIFY")
            so.thickness = 0.003
            link(o, shard, parent=hl)
    for sy in (-1, 1):  # indicators
        if damaged and sy == -1:
            tube([(-0.02, -0.09, 0), (0.0, -0.13, -0.02), (0.0, -0.14, -0.10)], 0.004, black, **H)
            continue
        cyl((-0.03, sy * 0.09, -0.01), (-0.03, sy * 0.15, -0.01), 0.007, black, **H)
        e = loft([(-0.03, 0, 0.016, 0.016, 0.016, 2), (0, 0, 0.026, 0.02, 0.02, 2), (0.03, 0, 0.018, 0.016, 0.016, 2)], amber, subdiv=1, **H)
        e.location = (-0.03, sy * 0.17, -0.01)
    # front fender
    vs, fs = [], []
    a0, a1, n = (0.35, 2.2, 26) if not damaged else (0.95, 2.2, 20)
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        jag = 0.0
        if damaged and i == 0:
            jag = 1.0
        for j in range(9):
            y = -0.072 + 0.018 * j
            rr = 0.335 - 0.028 * abs(y / 0.072) ** 2.5
            aa = a + (random.Random(j).uniform(-0.12, 0.10) * jag)
            vs.append((0.22 + rr * math.cos(aa), y, -0.62 + rr * math.sin(aa)))
    for i in range(n):
        for j in range(8):
            q = i * 9 + j
            fs.append((q, q + 1, q + 10, q + 9))
    me = D.meshes.new("fender")
    me.from_pydata(vs, [], fs)
    o = D.objects.new("fender", me)
    o.modifiers.new("s", "SOLIDIFY").thickness = 0.005
    link(o, red, True, steer)
    for sy in (-1, 1):
        cyl((0.20, sy * 0.075, -0.33), (0.16, sy * 0.095, -0.45), 0.007, black, seg=10, **S)
    if damaged:
        steer.rotation_euler = (0, 0, 0.16)

    # tank
    tk = loft([(-0.13, 0.86, 0.075, 0.03, 0.05, 2.6), (-0.08, 0.875, 0.115, 0.07, 0.085, 2.7), (0.02, 0.90, 0.145, 0.105, 0.11, 2.7),
               (0.15, 0.915, 0.168, 0.118, 0.135, 2.8), (0.28, 0.91, 0.165, 0.11, 0.14, 2.8), (0.37, 0.895, 0.125, 0.082, 0.10, 2.5), (0.405, 0.885, 0.06, 0.04, 0.05, 2.2)],
              red, subdiv=2, name="tank", **P)
    if damaged:  # dent on the visible side
        c0 = Vector((0.20, -0.17, 0.92))
        for v in tk.data.vertices:
            dd = (v.co - c0).length
            if dd < 0.12:
                v.co.y += 0.05 * (1 - (dd / 0.12) ** 2)
    cyl((0.17, 0, 1.025), (0.17, 0, 1.04), 0.036, steel, bevel=0.004, **P)
    # tank stripe badge
    for sy in (-1, 1):
        text3d("ATMACA 250", (0.19, sy * 0.172, 0.955), 0.05, mat("badge", (0.9, 0.9, 0.9), 0.3), rot=(math.pi / 2 + sy * -0.12 * -1, 0, 0 if sy < 0 else math.pi), extrude=0.004,
               font="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", **P) if not damaged or sy > 0 else None
    # radiator shrouds
    for sy in (-1, 1):
        if damaged and sy == -1:
            continue
        sh = loft([(0.05, 0.76, 0.012, 0.05, 0.05, 3), (0.2, 0.78, 0.016, 0.09, 0.09, 3), (0.36, 0.80, 0.016, 0.08, 0.11, 3), (0.44, 0.80, 0.01, 0.03, 0.05, 3)], red, subdiv=1, **P)
        sh.location.y = sy * 0.155
    # seat and tail
    loft([(0.02 - 0.12, 0.835, 0.075, 0.035, 0.03, 3), (-0.18, 0.825, 0.12, 0.035, 0.04, 3), (-0.32, 0.83, 0.135, 0.035, 0.045, 3), (-0.42, 0.855, 0.12, 0.045, 0.05, 3),
          (-0.52, 0.895, 0.105, 0.04, 0.045, 3), (-0.68, 0.915, 0.09, 0.03, 0.035, 3), (-0.78, 0.915, 0.05, 0.015, 0.02, 3)], seatm, **P)
    loft([(-0.18, 0.76, 0.09, 0.03, 0.05, 3), (-0.35, 0.785, 0.115, 0.045, 0.065, 3), (-0.55, 0.83, 0.105, 0.045, 0.06, 3), (-0.75, 0.875, 0.075, 0.035, 0.04, 3), (-0.88, 0.905, 0.035, 0.015, 0.02, 2.5)], red, **P)
    loft([(-0.86, 0.885, 0.05, 0.02, 0.025, 3), (-0.90, 0.89, 0.045, 0.018, 0.022, 3)], tail, subdiv=1, **P)
    # rear fender, plate
    tube([(-0.80, 0, 0.86), (-0.93, 0, 0.78), (-1.0, 0, 0.66)], 0.016, black, **P)
    box("plate", (-0.995, 0, 0.66), (0.008, 0.21, 0.13), mat("plate", (0.92, 0.92, 0.92), 0.4), rot=(0, 0.35 if not damaged else 0.55, 0), **P)
    # frame
    for sy in (-0.085, 0.085):
        tube([(0.42, sy * 0.3, 0.86), (0.36, sy, 0.62), (0.30, sy * 1.15, 0.36), (0.12, sy * 1.2, 0.235), (-0.16, sy * 1.2, 0.25), (-0.22, sy * 1.2, 0.40)], 0.017, black, **P)
        tube([(0.40, sy * 0.4, 0.80), (0.1, sy, 0.79), (-0.18, sy * 1.1, 0.76), (-0.24, sy * 1.2, 0.42)], 0.018, black, **P)
        tube([(-0.17, sy * 1.1, 0.70), (-0.5, sy * 1.05, 0.79), (-0.78, sy * 0.6, 0.86)], 0.013, black, **P)
        tube([(-0.22, sy * 1.3, 0.38), (-0.45, sy * 1.35, 0.34), (-0.68, sy * 1.25, 0.30)], 0.024, dark, **P)
    # shock spring
    pts = [(-0.30 - 0.05 * t / 60 + 0.03 * math.cos(t * 0.75), 0.03 * math.sin(t * 0.75), 0.42 + 0.30 * t / 60) for t in range(61)]
    tube(pts, 0.006, mat("spring", (0.8, 0.55, 0.03), 0.4), **P)
    # engine
    box("case", (0.02, 0, 0.37), (0.36, 0.23, 0.20), alu, bevel=0.04, **P)
    for sy in (-1, 1):
        cyl((-0.06, sy * 0.10, 0.36), (-0.06, sy * 0.145, 0.36), 0.088, alu, bevel=0.012, **P)
        cyl((0.10, sy * 0.10, 0.385), (0.10, sy * 0.135, 0.385), 0.062, dark, bevel=0.01, **P)
        for k in range(6):
            a = k * math.pi / 3
            cyl((-0.06 + 0.075 * math.cos(a), sy * 0.14, 0.36 + 0.075 * math.sin(a)), (-0.06 + 0.075 * math.cos(a), sy * 0.151, 0.36 + 0.075 * math.sin(a)), 0.007, steel, seg=6, **P)
    for k in range(9):  # cooling fins
        t = k / 8
        box("fin", (0.115 + 0.055 * t, 0, 0.485 + 0.20 * t), (0.175, 0.205 - 0.01 * abs(k - 4), 0.011), alu, rot=(0, 0.27, 0), bevel=0.002, **P)
    box("cylb", (0.14, 0, 0.59), (0.13, 0.15, 0.22), dark, rot=(0, 0.27, 0), **P)
    box("head", (0.185, 0, 0.72), (0.16, 0.18, 0.06), alu, rot=(0, 0.27, 0), bevel=0.015, **P)
    box("carb", (0.0, 0, 0.62), (0.12, 0.09, 0.10), dark, bevel=0.02, **P)
    box("airbox", (-0.12, 0, 0.62), (0.16, 0.17, 0.17), black, bevel=0.03, **P)
    # exhaust
    tube([(0.25, -0.04, 0.70), (0.37, -0.06, 0.62), (0.36, -0.10, 0.36), (0.22, -0.13, 0.225), (-0.05, -0.15, 0.20), (-0.28, -0.165, 0.24), (-0.36, -0.17, 0.28)], 0.022, exh, **P)
    a, b = Vector((-0.34, -0.17, 0.272)), Vector((-0.80, -0.185, 0.46))
    cyl(a, a + (b - a) * 0.12, 0.024, exh, r2=0.05, **P)
    cyl(a + (b - a) * 0.12, a + (b - a) * 0.92, 0.05, alu, **P)
    cyl(a + (b - a) * 0.92, b, 0.05, black, r2=0.036, **P)
    # pegs, stand, chain guard
    for sy in (-1, 1):
        cyl((-0.16, sy * 0.11, 0.30), (-0.17, sy * 0.24, 0.30), 0.011, black, seg=14, **P)
        cyl((-0.42, sy * 0.13, 0.44), (-0.43, sy * 0.23, 0.44), 0.010, black, seg=14, **P)
    tube([(-0.05, 0.12, 0.24), (-0.08, 0.20, 0.10), (-0.12, 0.27, 0.0)], 0.011, black, **P)
    tube([(-0.12, 0.125, 0.40), (-0.4, 0.13, 0.405), (-0.66, 0.13, 0.37)], 0.012, black, **P)
    if damaged:  # hanging wire
        tube([(0.42, -0.08, 0.86), (0.44, -0.14, 0.76), (0.40, -0.15, 0.66), (0.46, -0.13, 0.60)], 0.0045, mat("wire", (0.9, 0.7, 0.02), 0.5), **P)
        tube([(0.42, -0.07, 0.84), (0.46, -0.12, 0.72), (0.47, -0.13, 0.66)], 0.0035, mat("wire2", (0.05, 0.2, 0.8), 0.5), **P)
    root.location = loc
    root.rotation_euler = (lean, 0, rot)
    return root
