"""Shared clean cartoon/pastel builders for `yellow_umbrella` (reference-matched style)."""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Vector

from sets import _link, _noise_mat, emit_mat, mat


def cyl(name, loc, radius, height, material, segs=12):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=int(segs), radius1=float(radius), radius2=float(radius), depth=float(height))
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    return ob


def _srgb_lin(hex_col):
    h = hex_col.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in vals)


def matte_mat(name, color, rough=0.86):
    m = mat(name, color, rough)
    try:
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Specular IOR Level"].default_value = 0.08
    except Exception:
        pass
    return m


def point_light(name, loc, energy, color, radius=0.65, shadow=False):
    ld = bpy.data.lights.new(name, type="POINT")
    ld.energy = float(energy)
    ld.color = _srgb_lin(color)
    ld.shadow_soft_size = float(radius)
    try:
        ld.use_shadow = bool(shadow)
    except Exception:
        pass
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    return ob


def spot_light(name, loc, target, energy, color, cone_deg=60.0, blend=0.65, radius=0.6, shadow=True):
    ld = bpy.data.lights.new(name, type="SPOT")
    ld.energy = float(energy)
    ld.color = _srgb_lin(color)
    ld.spot_size = math.radians(cone_deg)
    ld.spot_blend = float(blend)
    ld.shadow_soft_size = float(radius)
    try:
        ld.use_shadow = bool(shadow)
    except Exception:
        pass
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def bevel_box(name, loc, size, material, rot=(0.0, 0.0, 0.0), bevel=0.05):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.35), segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = tuple(math.radians(a) for a in rot)
    return ob


def build_rain_sky(zenith="#c2daf7", horizon="#efe4e8", strength=1.18):
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("yu_world")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*_srgb_lin(horizon), 1.0)
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (*_srgb_lin(zenith), 1.0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = float(strength)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def build_pastel_tree(name, loc, h=11.0, r=3.2, leaf_col="#8bc964", seed=1):
    """Clean rounded low-poly pastel tree matching screen1.jpg / screen2.jpg background trees."""
    rng = random.Random(seed)
    bark = matte_mat(name + "_bk", "#8b6344", 0.90)
    fol = matte_mat(name + "_fl", leaf_col, 0.88)
    x, y, z = loc
    th = h * 0.56
    cyl(name + "_tr", (x, y, z + th * 0.5), max(0.32, r * 0.14), th, bark, segs=10)
    puffs = [
        (0.0, 0.0, h * 0.72, r),
        (-r * 0.45, 0.15, h * 0.64, r * 0.72),
        (r * 0.44, -0.10, h * 0.66, r * 0.70),
    ]
    for k, (ox, oy, oz, pr) in enumerate(puffs):
        me = bpy.data.meshes.new(f"{name}_p{k}")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=pr * rng.uniform(0.94, 1.06))
        bmesh.ops.scale(bm, vec=(1.08, 0.96, 0.86), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(fol)
        ob = _link(bpy.data.objects.new(f"{name}_p{k}", me))
        ob.location = (x + ox, y + oy, z + oz)


def build_streetlamp(name, loc, h=8.8, color="#ffd894", energy=320.0):
    x, y, z = loc
    iron = matte_mat(name + "_iron", "#4b5563", 0.55)
    bulb = emit_mat(name + "_bulb", color, 5.5 if energy > 0 else 0.8)
    cyl(name + "_base", (x, y, z + 0.45), 0.34, 0.9, iron, segs=10)
    cyl(name + "_pole", (x, y, z + h * 0.5), 0.12, h, iron, segs=10)
    bevel_box(name + "_arm", (x + 0.65, y, z + h - 0.15), (1.4, 0.13, 0.15), iron, bevel=0.03)
    bevel_box(name + "_hood", (x + 1.25, y, z + h - 0.35), (0.80, 0.58, 0.22), iron, bevel=0.04)
    bevel_box(name + "_lens", (x + 1.25, y, z + h - 0.49), (0.58, 0.40, 0.09), bulb, bevel=0.02)
    if energy > 0:
        spot_light(name + "_spot", (x + 1.25, y, z + h - 0.62), (x + 1.25, y, 0.0), energy, color, cone_deg=74.0, blend=0.68, radius=0.6, shadow=False)


def build_rain_streaks(name, center=(0.0, 0.0, 6.0), span=(26.0, 22.0, 12.0), n=120, seed=42):
    """Delicate thin slanted rain streaks readable over clean overcast pastel skies."""
    rng = random.Random(seed)
    rm = emit_mat(name + "_m", "#eaf2ff", 1.05, alpha=0.34)
    try:
        rm.surface_render_method = "BLENDED"
    except Exception:
        pass
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    cx, cy, cz = center
    sx, sy, sz = span
    tilt = Euler((math.radians(5.0), math.radians(-9.0), 0.0)).to_matrix().to_4x4()
    for _ in range(n):
        rx = cx + rng.uniform(-sx * 0.5, sx * 0.5)
        ry = cy + rng.uniform(-sy * 0.5, sy * 0.5)
        rz = cz + rng.uniform(-sz * 0.42, sz * 0.5)
        ln = rng.uniform(0.68, 1.35)
        w = rng.uniform(0.010, 0.015)
        res = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(w, w, ln), verts=res["verts"])
        bmesh.ops.rotate(bm, matrix=tilt.to_3x3(), verts=res["verts"])
        bmesh.ops.translate(bm, vec=(rx, ry, rz), verts=res["verts"])
    bm.to_mesh(me)
    bm.free()
    me.materials.append(rm)
    ob = _link(bpy.data.objects.new(name, me))
    ob.visible_shadow = False
    ob["dyn_rain"] = True
    ob["no_outline"] = True
    return ob


def _unused_keep_noise():
    return _noise_mat
