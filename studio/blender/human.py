"""Build realistic, rigged human characters inside Blender from MakeHuman's CC0 data.

Only DATA files of MakeHuman / MPFB2 are read (base mesh, morph targets, rig and
skin weights; all CC0). No add-on code is executed. Every character is fully
described by a small spec dict, so Kemal and Aylin look exactly the same in every
video (character consistency by construction).

Coordinates: MakeHuman's OBJ is Y-up in decimetres; Blender is Z-up in metres with
the face looking toward -Y. (x, y, z)_obj -> (x, -z, y) * 0.1
"""
from __future__ import annotations

import gzip
import json
import math
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Quaternion, Vector

DATA = Path(os.environ.get("MPFB_DATA", "/tmp/mpfb2/src/mpfb/data"))
_cache: dict = {}


# ------------------------------------------------------------------ raw data
def _obj():
    if "obj" in _cache:
        return _cache["obj"]
    verts, uvs, faces, groups = [], [], [], []
    group = "body"
    with open(DATA / "3dobjs" / "base.obj") as fh:
        for line in fh:
            if line.startswith("v "):
                _, x, y, z = line.split()[:4]
                verts.append((float(x), float(y), float(z)))
            elif line.startswith("vt "):
                _, u, v = line.split()[:3]
                uvs.append((float(u), float(v)))
            elif line.startswith("g "):
                group = line.split()[1]
            elif line.startswith("f "):
                vi, ti = [], []
                for p in line.split()[1:]:
                    a = p.split("/")
                    vi.append(int(a[0]) - 1)
                    ti.append(int(a[1]) - 1 if len(a) > 1 and a[1] else 0)
                faces.append((vi, ti))
                groups.append(group)
    _cache["obj"] = (verts, uvs, faces, groups)
    return _cache["obj"]


def _target(rel: str) -> dict[int, tuple]:
    p = DATA / "targets" / rel
    out = {}
    with gzip.open(p, "rt") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            a = line.split()
            out[int(a[0])] = (float(a[1]), float(a[2]), float(a[3]))
    return out


def _vgroups():
    if "vg" not in _cache:
        _cache["vg"] = json.loads((DATA / "mesh_metadata" / "basemesh_vertex_groups.json").read_text())
    return _cache["vg"]


def group_indices(name: str) -> list[int]:
    out = []
    for a, b in _vgroups()[name]:
        out.extend(range(a, b + 1))
    return out


def _rig():
    if "rig" not in _cache:
        _cache["rig"] = json.loads((DATA / "rigs" / "standard" / "rig.default.json").read_text())
        _cache["weights"] = json.loads((DATA / "rigs" / "standard" / "weights.default.json").read_text())["weights"]
    return _cache["rig"], _cache["weights"]


def lin(c):
    """sRGB (what a designer picks) -> linear (what Blender shaders expect)."""
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def to_bl(v) -> Vector:
    return Vector((v[0], -v[2], v[1])) * 0.1


# ------------------------------------------------------------------ morphing
def morphed_vertices(spec: dict) -> list[Vector]:
    """Base mesh + weighted macro targets (gender/age/weight/muscle/ethnicity/height)."""
    verts, _, _, _ = _obj()
    acc = [list(v) for v in verts]
    for rel, w in spec["targets"].items():
        if not w:
            continue
        for i, (dx, dy, dz) in _target(rel).items():
            a = acc[i]
            a[0] += dx * w
            a[1] += dy * w
            a[2] += dz * w
    return [to_bl(v) for v in acc]


# ------------------------------------------------------------------ materials
def _principled(name, color, rough=0.5):
    m = bpy.data.materials.get(name)
    if m:
        return m
    color = lin(color)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def skin_material(name, spec):
    """Skin with subtle subsurface, pore bump, and painted brows/lips/stubble from a vertex mask."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.48
    b.inputs["Subsurface Weight"].default_value = 0.12
    b.inputs["Subsurface Radius"].default_value = (0.9, 0.35, 0.2)
    b.inputs["Subsurface Scale"].default_value = 0.006
    b.subsurface_method = "BURLEY"
    base = nt.nodes.new("ShaderNodeRGB")
    base.outputs[0].default_value = (*lin(spec["skin"]), 1)
    # slight color variation (redder cheeks/nose come from the "flush" mask)
    attr = {}
    for key in ("brow", "lips", "stubble", "flush"):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_type = "GEOMETRY"
        a.attribute_name = key
        attr[key] = a
    col = base.outputs[0]

    def mix(color_socket, rgba, fac_socket, factor=1.0):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MIX"
        if factor != 1.0:
            mm = nt.nodes.new("ShaderNodeMath")
            mm.operation = "MULTIPLY"
            mm.inputs[1].default_value = factor
            nt.links.new(fac_socket, mm.inputs[0])
            fac_socket = mm.outputs[0]
        nt.links.new(fac_socket, mx.inputs[0])
        nt.links.new(color_socket, mx.inputs[6])
        mx.inputs[7].default_value = (*lin(rgba), 1)
        return mx.outputs[2]

    col = mix(col, spec.get("flush_color", (0.75, 0.38, 0.32)), attr["flush"].outputs["Fac"], 0.35)
    col = mix(col, spec.get("lip_color", (0.55, 0.22, 0.2)), attr["lips"].outputs["Fac"], 0.85)
    if spec.get("stubble"):
        col = mix(col, spec["hair_color"], attr["stubble"].outputs["Fac"], spec["stubble"])
    col = mix(col, spec["hair_color"], attr["brow"].outputs["Fac"], 0.95)
    hp = nt.nodes.new("ShaderNodeAttribute")
    hp.attribute_type = "GEOMETRY"
    hp.attribute_name = "hairpaint"
    # strand-like breakup of painted short hair
    hn = nt.nodes.new("ShaderNodeTexNoise")
    hn.inputs["Scale"].default_value = 1400
    hn.inputs["Detail"].default_value = 2
    hm = nt.nodes.new("ShaderNodeMath")
    hm.operation = "MULTIPLY"
    nt.links.new(hp.outputs["Fac"], hm.inputs[0])
    hr = nt.nodes.new("ShaderNodeMapRange")
    hr.inputs["From Min"].default_value = 0.3
    hr.inputs["From Max"].default_value = 0.6
    hr.inputs["To Min"].default_value = 0.75
    hr.inputs["To Max"].default_value = 1.0
    nt.links.new(hn.outputs["Fac"], hr.inputs["Value"])
    nt.links.new(hr.outputs["Result"], hm.inputs[1])
    col = mix(col, spec["hair_color"], hm.outputs[0], 1.0)
    nt.links.new(col, b.inputs["Base Color"])
    # pores
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 900
    noise.inputs["Detail"].default_value = 4
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.0006
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def cloth_material(name, color, scale=420, rough=0.85, pattern=None):
    color = lin(color)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    if "Sheen Weight" in b.inputs:
        b.inputs["Sheen Weight"].default_value = 0.3
    col_out = None
    if pattern == "check":
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ch = nt.nodes.new("ShaderNodeTexChecker")
        ch.inputs["Scale"].default_value = 28
        ch.inputs["Color1"].default_value = (*color, 1)
        ch.inputs["Color2"].default_value = (*[c * 0.62 for c in color], 1)
        nt.links.new(tc.outputs["Object"], ch.inputs["Vector"])
        col_out = ch.outputs["Color"]
    if col_out is None:
        b.inputs["Base Color"].default_value = (*color, 1)
    else:
        nt.links.new(col_out, b.inputs["Base Color"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 2
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    bump.inputs["Distance"].default_value = 0.0008
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def hair_material(name, color):
    color = lin(color)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = 0.42
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = 0.15
    if "Anisotropic" in b.inputs:
        b.inputs["Anisotropic"].default_value = 0.6
    # strand-like streaks
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 0.05)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260
    noise.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def eye_material(name, iris):
    """Sclera / iris / pupil from the angle to the eye's forward axis (object space -Y)."""
    iris = lin(iris)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0, -1, 0)
    nt.links.new(tc.outputs["Object"], nrm.inputs[0])
    nt.links.new(nrm.outputs[0], dot.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "EASE"
    cr.elements[0].position = 0.80
    cr.elements[0].color = (0.92, 0.9, 0.88, 1)
    cr.elements[1].position = 0.84
    cr.elements[1].color = (*[c * 0.6 for c in iris], 1)
    e = cr.elements.new(0.93)
    e.color = (*iris, 1)
    e = cr.elements.new(0.955)
    e.color = (0.02, 0.02, 0.02, 1)
    nt.links.new(dot.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


# ------------------------------------------------------------------ helpers
def _mesh_from(name, verts, faces_sel, uvs=None):
    me = bpy.data.meshes.new(name)
    used = sorted({i for f, _ in faces_sel for i in f})
    remap = {old: new for new, old in enumerate(used)}
    me.from_pydata([verts[i] for i in used], [], [[remap[i] for i in f] for f, _ in faces_sel])
    if uvs:
        uvl = me.uv_layers.new(name="UVMap")
        k = 0
        for f, t in faces_sel:
            for ti in t:
                uvl.data[k].uv = uvs[ti]
                k += 1
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, remap


def _smooth_boundary(ob, iterations=10):
    """Relax open borders (collar, sleeves, hairline) so cut edges are smooth curves, not stair steps."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    border = [v for v in bm.verts if v.is_boundary]
    for _ in range(iterations):
        new = {}
        for v in border:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2:
                new[v] = v.co * 0.5 + (nb[0].co + nb[1].co) * 0.25
        for v, co in new.items():
            v.co = co
    bm.to_mesh(ob.data)
    bm.free()


def _add_weights(ob, remap, weights):
    for bone, pairs in weights.items():
        vg = None
        for i, w in pairs:
            j = remap.get(i)
            if j is None:
                continue
            if vg is None:
                vg = ob.vertex_groups.new(name=bone)
            vg.add([j], w, "REPLACE")


def _mask_attr(ob, name, values):
    """Float point attribute used by the skin shader (0..1)."""
    at = ob.data.attributes.new(name, "FLOAT", "POINT")
    at.data.foreach_set("value", values)


def _armature(name, verts, spec):
    rig, _ = _rig()
    arm = bpy.data.armatures.new(name + "_rig")
    ob = bpy.data.objects.new(name + "_rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    cubes = {}

    def pos(d):
        s = d["strategy"]
        if s == "CUBE":
            c = d["cube_name"]
            if c not in cubes:
                idx = group_indices(c)
                cubes[c] = sum((verts[i] for i in idx), Vector()) / len(idx)
            return cubes[c].copy()
        if s == "VERTEX":
            return verts[d["vertex_index"]].copy()
        idx = d["vertex_indices"]
        return sum((verts[i] for i in idx), Vector()) / len(idx)

    for bname, d in rig.items():
        eb = arm.edit_bones.new(bname)
        eb.head = pos(d["head"])
        eb.tail = pos(d["tail"])
        if (eb.tail - eb.head).length < 1e-4:
            eb.tail = eb.head + Vector((0, 0, 0.01))
        eb.roll = d.get("roll", 0.0)
    for bname, d in rig.items():
        if d.get("parent"):
            arm.edit_bones[bname].parent = arm.edit_bones[d["parent"]]
            arm.edit_bones[bname].use_connect = bool(d.get("use_connect"))
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return ob


def _bind(ob, rig_ob):
    ob.parent = rig_ob
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig_ob
    mod.use_deform_preserve_volume = True
    return mod


# ------------------------------------------------------------------ character
def build_character(name: str, spec: dict) -> dict:
    """Return dict of objects for one character. Same spec -> identical character."""
    verts_raw, uvs, faces, fgroups = _obj()
    verts = morphed_vertices(spec)
    _, weights = _rig()
    rig_ob = _armature(name, verts, spec)

    # ---- body (skin) + mouth interior
    keep = {"body", "helper-tongue", "helper-upper-teeth", "helper-lower-teeth"}
    sel = [(f, t) for (f, t), g in zip(faces, fgroups) if g in keep]
    body, remap = _mesh_from(f"{name}_body", verts, sel, uvs)
    _add_weights(body, remap, weights)
    skin = skin_material(f"{name}_skin", spec)
    teeth = _principled(f"{name}_teeth", (0.88, 0.86, 0.8), 0.25)
    tongue = _principled(f"{name}_tongue", (0.6, 0.22, 0.24), 0.4)
    body.data.materials.append(skin)
    body.data.materials.append(teeth)
    body.data.materials.append(tongue)
    k = 0
    for (f, t), g in zip(faces, fgroups):
        if g not in keep:
            continue
        body.data.polygons[k].material_index = {"body": 0, "helper-tongue": 2}.get(g, 1)
        k += 1

    # ---- face masks for the skin shader (brows, lips, stubble, flush)
    eyeL = sum((verts[i] for i in group_indices("joint-l-eye")), Vector()) / 8
    eyeR = sum((verts[i] for i in group_indices("joint-r-eye")), Vector()) / 8
    mo = _target("expression/units/caucasian/mouth-open.target.gz")
    mx_d = max(Vector(d).length for d in mo.values())
    lip_ids = [i for i, d in mo.items() if Vector(d).length > 0.35 * mx_d and i < 13380]
    lip_ids = [i for i in lip_ids if verts[i].y < eyeL.y - 0.005]
    mouth = sum((verts[i] for i in lip_ids), Vector()) / max(len(lip_ids), 1)
    inv = {new: old for old, new in remap.items()}
    n = len(body.data.vertices)
    brow, lips, stub, flush = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n
    bs = spec.get("brow", {"thick": 0.0055, "len": 0.027, "lift": 0.02, "arch": 0.004})
    for j in range(n):
        p = verts[inv[j]]
        if p.y > eyeL.y + 0.035:  # back of the head
            continue
        for e, side in ((eyeL, 1), (eyeR, -1)):
            dx = (p.x - e.x) * side
            if -0.012 < dx < bs["len"]:
                u = (dx + 0.012) / (bs["len"] + 0.012)
                cz = e.z + bs["lift"] + bs["arch"] * math.sin(math.pi * min(u * 1.3, 1)) - 0.003 * u
                d = abs(p.z - cz)
                thick = bs["thick"] * (1.25 - 0.7 * u)
                if d < thick:
                    brow[j] = max(brow[j], min(1, (thick - d) / (thick * 0.25)))
            # cheek flush
            cd = (Vector((p.x, 0, p.z)) - Vector((e.x + 0.02 * side, 0, e.z - 0.045))).length
            flush[j] = max(flush[j], max(0.0, 1 - cd / 0.025) * 0.6)
        mz = p.z - mouth.z
        mx = abs(p.x - mouth.x)
        if p.y < mouth.y + 0.012:
            # lips: thin ellipse band around the mouth line
            ell = (mx / spec.get("lip_w", 0.025)) ** 2 + (mz / spec.get("lip_h", 0.0105)) ** 2
            if ell < 1.0:
                lips[j] = min(1.0, (1.0 - ell) * 3)
            # moustache: band above the upper lip, soft edges, slightly drooping at the corners
            if spec.get("stubble"):
                droop = 0.006 * (mx / 0.03) ** 2
                c = mouth.z + spec.get("moustache_z", 0.015) - droop
                h = spec.get("moustache_h", 0.011)
                wd = spec.get("moustache_w", 0.034)
                if mx < wd and ell > 0.9:
                    v = 1 - abs(mz - (c - mouth.z)) / h
                    v *= min(1, (wd - mx) / 0.006)
                    stub[j] = max(stub[j], min(1, max(0, v) * 2.2))
    _mask_attr(body, "brow", brow)
    _mask_attr(body, "lips", lips)
    _mask_attr(body, "stubble", stub)
    _mask_attr(body, "flush", flush)

    # ---- facial shape keys (expression units, used for lip sync + acting)
    body.shape_key_add(name="Basis")
    unit_dir = DATA / "targets" / "expression" / "units" / "caucasian"
    for fn in sorted(unit_dir.glob("*.target.gz")):
        key = fn.name.replace(".target.gz", "")
        sk = body.shape_key_add(name=key, from_mix=False)
        for i, (dx, dy, dz) in _target(f"expression/units/caucasian/{fn.name}").items():
            j = remap.get(i)
            if j is not None:
                sk.data[j].co = body.data.vertices[j].co + Vector((dx, -dz, dy)) * 0.1
    _bind(body, rig_ob)
    sub = body.modifiers.new("Subsurf", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1

    objs = {"rig": rig_ob, "body": body}

    # ---- eyes: own high-res spheres, parented to the eye bones (gaze control)
    for side, bone, center in (("L", "eye.L", eyeL), ("R", "eye.R", eyeR)):
        idx = group_indices(f"helper-{side.lower()}-eye")
        rad = max((verts[i] - center).length for i in idx) * 0.93
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=rad, location=center)
        e = bpy.context.object
        e.name = f"{name}_eye{side}"
        bpy.ops.object.shade_smooth()
        e.data.materials.append(eye_material(f"{name}_eyemat{side}", spec["iris"]))
        e.parent = rig_ob
        e.parent_type = "BONE"
        e.parent_bone = bone
        e.matrix_world = Matrix.Translation(center)
        objs[f"eye{side}"] = e

    # ---- eyelashes
    lash_groups = [g for g in _vgroups() if "eyelashes" in g]
    sel = [(f, t) for (f, t), g in zip(faces, fgroups) if g in lash_groups]
    if sel:
        lash, rm = _mesh_from(f"{name}_lashes", verts, sel)
        _add_weights(lash, rm, weights)
        lash.data.materials.append(_principled("lash", (0.02, 0.015, 0.01), 0.6))
        _bind(lash, rig_ob)

    # ---- clothes from body regions and helper shells
    def shell(oname, vids_faces, material, offset, thickness, smooth_iter=1, subd=1, blob=0):
        o, rm = _mesh_from(oname, verts, vids_faces, uvs)
        _smooth_boundary(o, 12)
        _add_weights(o, rm, weights)
        o.data.materials.append(material)
        disp = o.modifiers.new("push", "DISPLACE")
        disp.strength = offset
        disp.mid_level = 0
        if smooth_iter:
            sm = o.modifiers.new("smooth", "CORRECTIVE_SMOOTH")
            sm.iterations = smooth_iter * 4
        if blob:
            bl = o.modifiers.new("blob", "SMOOTH")
            bl.factor, bl.iterations = 1.0, blob
        sol = o.modifiers.new("solid", "SOLIDIFY")
        sol.thickness = thickness
        sol.offset = 1
        _bind(o, rig_ob)
        o.modifiers.move(len(o.modifiers) - 1, 0)  # armature first
        if subd:
            s = o.modifiers.new("sub", "SUBSURF")
            s.levels, s.render_levels = 0, subd
        return o

    # weighted body region helper
    def region(bones, thr=0.35, extra=lambda p: True):
        vs = set()
        for b in bones:
            for i, w in weights.get(b, []):
                if w >= thr and i < 13380 and extra(verts[i]):
                    vs.add(i)
        return vs

    torso_bones = ["spine01", "spine02", "spine03", "spine04", "spine05", "clavicle.L", "clavicle.R",
                   "breast.L", "breast.R", "shoulder01.L", "shoulder01.R", "neck01", "pelvis.L", "pelvis.R",
                   "upperarm01.L", "upperarm01.R", "upperarm02.L", "upperarm02.R"]
    if spec.get("sleeves") == "long":
        torso_bones += ["lowerarm01.L", "lowerarm01.R", "lowerarm02.L", "lowerarm02.R"]
    neck_z = sum((verts[i] for i in group_indices("joint-neck")), Vector()) / 8
    hips_z = sum((verts[i] for i in group_indices("joint-pelvis")), Vector()) / 8
    shirt_bottom = hips_z.z - spec.get("shirt_drop", -0.01)
    shoulder = sum((verts[i] for i in group_indices("joint-l-shoulder")), Vector()) / 8
    elbow = sum((verts[i] for i in group_indices("joint-l-elbow")), Vector()) / 8
    wrist = sum((verts[i] for i in group_indices("joint-l-hand")), Vector()) / 8
    wristR = sum((verts[i] for i in group_indices("joint-r-hand")), Vector()) / 8
    sleeve_end = elbow if spec.get("sleeves") != "long" else wrist
    arm_dir = (sleeve_end - shoulder)
    cut = spec.get("sleeve_len", 0.55 if spec.get("sleeves") != "long" else 0.97)

    def in_shirt(p):
        if p.z > neck_z.z - 0.01 or p.z < shirt_bottom:
            return False
        if abs(p.x) > shoulder.x - 0.02:  # arm part: cut along the arm
            q = Vector((abs(p.x), p.y, p.z)) - shoulder
            return q.dot(arm_dir) / arm_dir.length_squared < cut
        return True

    sel = [(f, t) for (f, t), g in zip(faces, fgroups) if g == "helper-tights" and all(in_shirt(verts[i]) for i in f)]
    objs["shirt"] = shell(f"{name}_shirt", sel, cloth_material(f"{name}_shirtmat", spec["shirt"],
                                                               pattern=spec.get("shirt_pattern")),
                          0.009, 0.004)
    # pants / skirt from the tights helper
    waist = hips_z.z + spec.get("waist", 0.09)
    ankle = sum((verts[i] for i in group_indices("joint-l-ankle")), Vector()) / 8
    sel = [(f, t) for (f, t), g in zip(faces, fgroups) if g == "helper-tights"
           and all(verts[i].z < waist and verts[i].z > ankle.z + 0.02
                   and (verts[i] - wrist).length > 0.13 and (verts[i] - wristR).length > 0.13 for i in f)]
    objs["pants"] = shell(f"{name}_pants", sel, cloth_material(f"{name}_pantsmat", spec["pants"], 300),
                          0.005, 0.004)
    # shoes from foot region
    shoe_mat = _principled(f"{name}_shoemat", spec["shoes"], 0.35)
    for side in ("l", "r"):
        a = sum((verts[i] for i in group_indices(f"joint-{side}-ankle")), Vector()) / 8
        fv = [verts[i] for i in range(13380) if verts[i].z < a.z + 0.02 and (verts[i] - a).length < 0.3
              and (verts[i].x > 0) == (a.x > 0)]
        lo = Vector((min(v.x for v in fv), min(v.y for v in fv), min(v.z for v in fv)))
        hi = Vector((max(v.x for v in fv), max(v.y for v in fv), max(v.z for v in fv)))
        c = (lo + hi) / 2
        size = (hi - lo)
        bpy.ops.mesh.primitive_cube_add(location=(c.x, c.y, lo.z + size.z * 0.55))
        sh = bpy.context.object
        sh.name = f"{name}_shoe_{side}"
        sh.scale = (size.x * 0.5, size.y * 0.53, size.z * 0.45)
        bev = sh.modifiers.new("bev", "BEVEL")
        bev.width, bev.segments = 0.6, 4
        bev.limit_method = "NONE"
        sub = sh.modifiers.new("sub", "SUBSURF")
        sub.levels = sub.render_levels = 2
        bpy.ops.object.shade_smooth()
        sh.data.materials.append(shoe_mat)
        mw = sh.matrix_world.copy()
        sh.parent = rig_ob
        sh.parent_type = "BONE"
        sh.parent_bone = f"foot.{side.upper()}"
        sh.matrix_world = mw
        objs[f"shoe_{side}"] = sh
    # hair from the hair helper shell
    head_c = sum((verts[i] for i in group_indices("joint-head")), Vector()) / 8
    hz = eyeL.z + spec.get("hairline", 0.045)

    front_h = spec.get("hairline", 0.06)

    def scalp(p):
        """Natural hairline: high at the forehead centre, lower at the temples, sideburns, nape."""
        ax = abs(p.x)
        dy = p.y - eyeL.y            # 0 at the eyes, grows toward the back of the head
        dz = p.z - eyeL.z
        if dy < 0.03:                # forehead: curved hairline
            return dz > front_h - 0.25 * min(ax, 0.07) ** 1 * 0.3 - (0.012 if ax > 0.045 else 0)
        if dy < 0.075:               # temples + sideburns (in front of the ear)
            if ax > 0.05:
                k = min(1.0, (ax - 0.05) / 0.02)
                return dz > (front_h - 0.02) * (1 - k) + (-0.025) * k
            return dz > front_h - 0.015
        if dy < 0.115 and ax > 0.06:  # the ear itself stays clear
            return dz > 0.035
        return p.z > head_c.z - spec.get("nape", 0.0)

    if spec.get("hair_style") == "painted":
        # short buzz-cut painted on the scalp (reads as real cropped hair; no helmet shell)
        head_top = sum((verts[i] for i in group_indices("joint-head-2")), Vector()) / 8
        vals = [0.0] * len(body.data.vertices)
        for j in range(len(vals)):
            p = verts[inv[j]]
            if p.z < neck_z.z + 0.03:
                continue
            hit = 0.0
            for dz in (0.0, -0.003, -0.006):  # soft edge: sample slightly below
                if scalp(Vector((p.x, p.y, p.z + dz))):
                    hit += 1 / 3
            if spec.get("balding") and abs(p.x) < 0.045 and p.z > head_top.z - 0.035 and p.y < eyeL.y + 0.12:
                hit *= 0.35
            vals[j] = hit
        _mask_attr(body, "hairpaint", vals)
        sel = []
    else:
        sel = [(f, t) for (f, t), g in zip(faces, fgroups)
               if g == "body" and all(scalp(verts[i]) and verts[i].z > neck_z.z + 0.03 for i in f)]
    if sel:
        objs["hair"] = shell(f"{name}_hair", sel, hair_material(f"{name}_hairmat", spec["hair_color"]),
                             spec.get("hair_offset", 0.002), spec.get("hair_thick", 0.012), 1, 2)
    if spec.get("bun"):
        head_top = sum((verts[i] for i in group_indices("joint-head-2")), Vector()) / 8
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, location=head_top + Vector((0, 0.075, -0.035)))
        bun = bpy.context.object
        bun.name = f"{name}_bun"
        bun.scale = (1.0, 0.85, 0.85)
        bpy.ops.object.shade_smooth()
        bun.data.materials.append(objs["hair"].data.materials[0])
        bun.parent = rig_ob
        bun.parent_type = "BONE"
        bun.parent_bone = "head"
        bun.matrix_world = Matrix.Translation(head_top + Vector((0, 0.075, -0.035)))

    # feet on the ground
    min_z = min(v.z for v in verts[:13380])
    rig_ob.location.z = -min_z + 0.012  # shoe sole
    objs["root_offset"] = -min_z
    return objs


# ------------------------------------------------------------------ posing
class Poser:
    """Keyframe helper working in world directions, so poses read like stage directions."""

    def __init__(self, rig_ob):
        self.rig = rig_ob
        self.rest = {pb.name: pb.bone.matrix_local.copy() for pb in rig_ob.pose.bones}

    def _rot(self, bone, axis, deg):
        pb = self.rig.pose.bones[bone]
        q = Quaternion(Vector(axis), math.radians(deg))
        # axis given in armature space -> convert into the bone's local space
        rest = self.rest[bone].to_3x3()
        local_axis = rest.inverted() @ Vector(axis)
        return Quaternion(local_axis.normalized(), math.radians(deg))

    def set(self, frame, bone, rotations, interp="BEZIER"):
        """rotations: list of (axis_xyz_in_armature_space, degrees), applied in order."""
        pb = self.rig.pose.bones[bone]
        q = Quaternion()
        for axis, deg in rotations:
            q = self._rot(bone, axis, deg) @ q
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)

    def aim(self, frame, targets: dict):
        """Point bones at directions given in the character's own space (+x = its left,
        -y = forward, +z = up). Parents are solved before children. Keys every bone given."""
        sc = bpy.context.scene
        sc.frame_set(frame)
        depth = lambda b: len(self.rig.pose.bones[b].parent_recursive)  # noqa: E731
        for bone in sorted(targets, key=depth):
            pb = self.rig.pose.bones[bone]
            pb.rotation_quaternion = Quaternion()
            bpy.context.view_layer.update()
            base = pb.matrix.to_3x3().normalized()
            cur = (base @ Vector((0, 1, 0))).normalized()
            want = Vector(targets[bone]).normalized()
            q = cur.rotation_difference(want).to_matrix()
            local = base.inverted() @ q @ base
            pb.rotation_quaternion = local.to_quaternion()
            bpy.context.view_layer.update()
        for bone in targets:
            self.rig.pose.bones[bone].keyframe_insert("rotation_quaternion", frame=frame)

    def loc(self, frame, bone, offset):
        pb = self.rig.pose.bones[bone]
        rest = self.rest[bone].to_3x3()
        pb.location = rest.inverted() @ Vector(offset)
        pb.keyframe_insert("location", frame=frame)


def shape(body, frame, **values):
    keys = body.data.shape_keys.key_blocks
    for k, v in values.items():
        k = k.replace("_", "-")
        keys[k].value = v
        keys[k].keyframe_insert("value", frame=frame)
