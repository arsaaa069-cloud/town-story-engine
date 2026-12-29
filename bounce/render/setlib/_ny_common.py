"""Shared 100% procedural Blender Python builders for the 6 cinematic Roblox New Year locations.

No external .glb/.blend files are used. Every architectural piece, door, frame, bench, lamp, house,
and gift box uses Bevel so edges catch warm gold and cool blue rim highlights under AgX.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Vector

import sets as S
from sets import mat, emit_mat, _noise_mat

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _col():
    return bpy.context.scene.collection


def _link(ob):
    _col().objects.link(ob)
    return ob


def _hex_lin(h):
    h = h.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in vals)


def bevel_box(name, loc, size, material, yaw=0.0, rot=None, bevel=0.07, segs=2, smooth=False, shadow=True):
    sx, sy, sz = size
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0.0:
        b = min(bevel, min(sx, sy, sz) * 0.38)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=segs, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    if rot is not None:
        ob.rotation_euler = rot
    else:
        ob.rotation_euler = (0.0, 0.0, math.radians(yaw))
    ob.visible_shadow = shadow
    return ob


def cyl(name, loc, r0, r1, h, material, segs=16, rot=(0.0, 0.0, 0.0), smooth=True, shadow=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=h)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = rot
    ob.visible_shadow = shadow
    return ob


def sphere(name, loc, r, material, segs=14, rings=10, scale=(1.0, 1.0, 1.0), smooth=True, shadow=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    if scale != (1.0, 1.0, 1.0):
        bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.visible_shadow = shadow
    return ob


def point_light(name, loc, energy, color="#ffd18a", radius=0.6, shadow=False):
    ld = bpy.data.lights.new(name, type="POINT")
    ld.energy = energy
    ld.color = _hex_lin(color)
    ld.shadow_soft_size = radius
    try:
        ld.use_shadow = shadow
    except Exception:
        pass
    ob = _link(bpy.data.objects.new(name, ld))
    ob.location = loc
    return ob


def metal_mat(name, color, metallic=0.82, rough=0.28):
    m = mat(name, color, rough)
    try:
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Metallic"].default_value = metallic
    except Exception:
        pass
    return m


def ice_mat(name, color="#7ed8ff", rough=0.14, emit_str=0.0, coat=0.7):
    m = mat(name, color, rough)
    try:
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = coat
            b.inputs["Coat Roughness"].default_value = 0.08
        if "Specular IOR Level" in b.inputs:
            b.inputs["Specular IOR Level"].default_value = 0.75
        if emit_str > 0.0:
            b.inputs["Emission Color"].default_value = S.hexcol(color)
            b.inputs["Emission Strength"].default_value = emit_str
    except Exception:
        pass
    return m


def build_night_sky(zenith="#04091a", mid="#091633", horizon="#162b54", stars=170, seed=42):
    """Deep dark-blue rich night sky gradient + crisp starfield."""
    w = bpy.context.scene.world or bpy.data.worlds.new("ny_world")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.85

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = S.hexcol(horizon)
    cr.elements[1].position = 0.36
    cr.elements[1].color = S.hexcol(mid)
    el = cr.elements.new(0.85)
    el.color = S.hexcol(zenith)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    # Procedural crisp stars on sky dome
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 130.0
    nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
    sramp = nt.nodes.new("ShaderNodeValToRGB")
    sramp.color_ramp.elements[0].position = 0.0
    sramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    sramp.color_ramp.elements[1].position = 0.045
    sramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor.outputs["Distance"], sramp.inputs["Fac"])

    mask = nt.nodes.new("ShaderNodeMapRange")
    mask.inputs["From Min"].default_value = 0.05
    mask.inputs["From Max"].default_value = 0.25
    mask.clamp = True
    nt.links.new(sep.outputs["Z"], mask.inputs["Value"])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(sramp.outputs["Color"], mul.inputs[0])
    nt.links.new(mask.outputs["Result"], mul.inputs[1])

    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "ADD"
    mx.inputs[7].default_value = (1.15, 1.25, 1.55, 1.0)
    nt.links.new(mul.outputs["Value"], mx.inputs[0])
    nt.links.new(ramp.outputs["Color"], mx.inputs[6])
    nt.links.new(mx.outputs[2], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return w


def build_volume_box(name, loc=(0, -4, 14), size=(76, 76, 32), density=0.0045, color="#8eb4e8", anisotropy=0.45):
    """Bounded lightweight Volume Scatter box so light shafts glow without washing out the night sky."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()

    m = bpy.data.materials.new(name + "_vol")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vs = nt.nodes.new("ShaderNodeVolumeScatter")
    vs.inputs["Color"].default_value = S.hexcol(color)
    vs.inputs["Density"].default_value = density
    vs.inputs["Anisotropy"].default_value = anisotropy
    nt.links.new(vs.outputs["Volume"], out.inputs["Volume"])
    me.materials.append(m)

    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.visible_shadow = False
    ob["is_volume_box"] = True
    return ob


def build_snow_drifts(name, cx, cy, r_inner, r_outer, n_mounds=26, seed=1):
    """Organic uneven snowdrifts surrounding the playable stage."""
    rng = random.Random(seed)
    snow_m = _noise_mat("ny_snow", "#cbdcf2", "#f2f7ff", scale=8.5, rough=0.62, bump=0.18, detail=2)
    for i in range(n_mounds):
        ang = (2.0 * math.pi * i / n_mounds) + rng.uniform(-0.18, 0.18)
        dist = rng.uniform(r_inner, r_outer)
        mx = cx + dist * math.cos(ang)
        my = cy + dist * math.sin(ang)
        sx = rng.uniform(4.5, 11.0)
        sy = rng.uniform(3.2, 7.5)
        sz = rng.uniform(0.9, 2.7)
        sphere(f"{name}_{i}", (mx, my, -0.3), 1.0, snow_m, segs=12, rings=8, scale=(sx, sy, sz), shadow=False)


def build_cobblestone_plaza(name, x0, y0, x1, y1, z_top=0.05, seed=7):
    """Beveled snowy cobblestone plaza with slight height & cool-blue tone variation."""
    rng = random.Random(seed)
    tones = [
        mat("ny_cob_a", "#4e5d75", 0.72),
        mat("ny_cob_b", "#5c6c84", 0.76),
        mat("ny_cob_c", "#6b7b94", 0.70),
        mat("ny_cob_snow", "#9cb0cc", 0.80),
    ]
    w, h_step = 2.4, 2.4
    nx = max(1, int((x1 - x0) / w))
    ny = max(1, int((y1 - y0) / h_step))
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for ix in range(nx):
        for iy in range(ny):
            px = x0 + (ix + 0.5) * w + (0.45 if iy % 2 else 0.0)
            py = y0 + (iy + 0.5) * h_step
            if px > x1 or py > y1:
                continue
            sx = w * rng.uniform(0.86, 0.93)
            sy = h_step * rng.uniform(0.86, 0.93)
            sz = 0.16
            dz = rng.uniform(-0.025, 0.025)
            mat_idx = rng.choices([0, 1, 2, 3], weights=[34, 34, 20, 12])[0]
            ret = bmesh.ops.create_cube(bm, size=1.0)
            vs = ret["verts"]
            bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=vs)
            bmesh.ops.translate(bm, vec=(px, py, z_top - sz * 0.5 + dz), verts=vs)
            # Assign material index to newly created faces
            fset = set()
            for v in vs:
                for f in v.link_faces:
                    fset.add(f)
            for f in fset:
                f.material_index = mat_idx
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.055, segments=1, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    for m in tones:
        me.materials.append(m)
    ob = _link(bpy.data.objects.new(name, me))
    ob.visible_shadow = False
    return ob


def build_garland_string(name, p0, p1, sag=1.2, n_bulbs=12, colors=("#ffd266", "#ffb733"), emit_str=3.2):
    """Hanging dark cable with glowing mini bulbs sagging smoothly between p0 and p1."""
    v0, v1 = Vector(p0), Vector(p1)
    wire_m = mat(name + "_wire", "#1a1f29", 0.7)
    bulb_ms = [emit_mat(f"{name}_b{i}", c, emit_str) for i, c in enumerate(colors)]
    for k in range(n_bulbs):
        u = (k + 0.5) / n_bulbs
        p = v0.lerp(v1, u)
        p.z -= sag * 4.0 * u * (1.0 - u)
        sphere(f"{name}_bulb_{k}", (p.x, p.y, p.z - 0.14), 0.16, bulb_ms[k % len(bulb_ms)], segs=8, rings=6, shadow=False)
    # Lightweight cable segments
    segs = max(6, n_bulbs // 2)
    for k in range(segs):
        u0, u1 = k / segs, (k + 1) / segs
        a = v0.lerp(v1, u0)
        b = v0.lerp(v1, u1)
        a.z -= sag * 4.0 * u0 * (1.0 - u0)
        b.z -= sag * 4.0 * u1 * (1.0 - u1)
        mid = (a + b) * 0.5
        diff = b - a
        ln = diff.length
        if ln > 0.05:
            q = diff.normalized().to_track_quat("Z", "Y").to_euler()
            cyl(f"{name}_seg_{k}", mid, 0.035, 0.035, ln * 1.03, wire_m, segs=6, rot=q, shadow=False)


def build_lamp(name, loc, h=8.5, color="#ffd074", energy=220.0, shadow=False):
    x, y, z = loc
    iron = metal_mat("ny_iron", "#242c38", metallic=0.75, rough=0.42)
    brass = metal_mat("ny_brass", "#b88a44", metallic=0.82, rough=0.32)
    glow = emit_mat(name + "_glow", color, 5.0)
    snow_m = mat("ny_cap_snow", "#eaf2ff", 0.55)
    # Stepped beveled base
    bevel_box(name + "_b1", (x, y, z + 0.35), (1.05, 1.05, 0.7), iron, bevel=0.08)
    bevel_box(name + "_b2", (x, y, z + 0.95), (0.68, 0.68, 0.6), iron, bevel=0.06)
    cyl(name + "_pole", (x, y, z + h * 0.5), 0.16, 0.11, h - 1.0, iron, segs=10)
    cyl(name + "_ring", (x, y, z + h - 0.8), 0.34, 0.22, 0.22, brass, segs=10)
    # Lantern cage
    bevel_box(name + "_bulb", (x, y, z + h - 0.15), (0.68, 0.68, 0.92), glow, bevel=0.08, shadow=False)
    bevel_box(name + "_top", (x, y, z + h + 0.45), (1.08, 1.08, 0.24), iron, bevel=0.06)
    cyl(name + "_cap", (x, y, z + h + 0.72), 0.52, 0.08, 0.42, iron, segs=4, rot=(0, 0, math.pi / 4))
    sphere(name + "_snow", (x, y, z + h + 0.62), 0.55, snow_m, segs=8, rings=5, scale=(1.0, 1.0, 0.32), shadow=False)
    if energy > 0:
        point_light(name + "_pt", (x, y, z + h - 0.15), energy, color=color, radius=0.9, shadow=shadow)


def build_pine(name, loc, h=11.0, r=3.2, snow=True, seed=1):
    rng = random.Random(seed)
    x, y, z = loc
    trunk_m = mat("ny_trunk", "#4b3222", 0.85)
    pine_m = mat("ny_pine", "#1c4a36", 0.78)
    snow_m = mat("ny_pine_snow", "#e5effc", 0.60)
    cyl(name + "_tr", (x, y, z + h * 0.16), r * 0.17, r * 0.12, h * 0.34, trunk_m, segs=8)
    tiers = 4
    for t in range(tiers):
        tr = r * (1.0 - 0.21 * t)
        th = h * (0.36 - 0.04 * t)
        tz = z + h * (0.30 + 0.175 * t)
        cyl(f"{name}_t{t}", (x, y, tz), tr, tr * 0.12, th, pine_m, segs=8, rot=(0, 0, rng.uniform(0, 1.2)))
        if snow:
            cyl(f"{name}_s{t}", (x, y, tz + th * 0.16), tr * 0.90, tr * 0.18, th * 0.52, snow_m, segs=8, rot=(0, 0, rng.uniform(0, 1.2)), shadow=False)


def build_big_xmas_tree(name, loc, h=18.5, r=5.4, seed=99):
    """Centerpiece decorated Christmas tree with tiers, ornaments, spiral garland, glowing star & gifts."""
    rng = random.Random(seed)
    x, y, z = loc
    trunk_m = mat("ny_xtrunk", "#4a3020", 0.85)
    pine_m = mat("ny_xpine", "#144732", 0.72)
    snow_m = mat("ny_xsnow", "#e8f2ff", 0.58)
    star_m = emit_mat("ny_xstar", "#ffe066", 7.0)
    orn_cols = [
        metal_mat("orn_red", "#d92b3a", metallic=0.55, rough=0.20),
        metal_mat("orn_gold", "#f2b632", metallic=0.80, rough=0.18),
        metal_mat("orn_ice", "#4fd1ff", metallic=0.45, rough=0.18),
        metal_mat("orn_silver", "#e2ecf8", metallic=0.85, rough=0.16),
    ]
    bulb_gold = emit_mat("xbulb_gold", "#ffd266", 4.5)
    bulb_red = emit_mat("xbulb_red", "#ff5964", 4.0)
    bulb_cyan = emit_mat("xbulb_cyan", "#6ee7ff", 4.0)
    bulbs = [bulb_gold, bulb_red, bulb_cyan]

    # Raised beveled tree base ring
    cyl(name + "_base", (x, y, z + 0.35), r * 0.42, r * 0.40, 0.7, mat("ny_tree_stone", "#526078", 0.7), segs=12)
    cyl(name + "_tr", (x, y, z + 2.4), 0.75, 0.52, 4.2, trunk_m, segs=10)

    tiers = 7
    for t in range(tiers):
        u = t / float(tiers - 1)
        tr = r * (1.02 - 0.80 * u)
        th = (h * 0.30) * (1.0 - 0.42 * u)
        tz = z + 3.1 + u * (h - 5.2)
        cyl(f"{name}_tier_{t}", (x, y, tz), tr, tr * 0.16, th, pine_m, segs=12, rot=(0, 0, t * 0.52))
        cyl(f"{name}_tsnow_{t}", (x, y, tz + th * 0.22), tr * 0.86, tr * 0.20, th * 0.28, snow_m, segs=12, rot=(0, 0, t * 0.52), shadow=False)
        n_orn = max(4, 10 - t)
        for k in range(n_orn):
            a = 2 * math.pi * k / n_orn + t * 0.62
            ox = x + (tr * 0.89) * math.cos(a)
            oy = y + (tr * 0.89) * math.sin(a)
            oz = tz - th * 0.28 + rng.uniform(-0.18, 0.22)
            sphere(f"{name}_orn_{t}_{k}", (ox, oy, oz), max(0.18, 0.32 - 0.02 * t), orn_cols[(k + t) % len(orn_cols)], segs=10, rings=8, shadow=False)

    # Dense spiraling glowing garland bulbs
    n_sp = 46
    for k in range(n_sp):
        u = k / float(n_sp - 1)
        a = u * 5.2 * 2.0 * math.pi
        rr = r * (0.96 - 0.80 * u) + 0.18
        bz = z + 2.0 + u * (h - 3.6)
        sphere(f"{name}_gb_{k}", (x + rr * math.cos(a), y + rr * math.sin(a), bz), 0.16, bulbs[k % len(bulbs)], segs=8, rings=6, shadow=False)

    # Bright 3D multi-point topper star
    top_z = z + h - 0.45
    bevel_box(name + "_star1", (x, y, top_z), (1.55, 0.30, 1.55), star_m, rot=(0, math.pi / 4, 0), bevel=0.05, shadow=False)
    bevel_box(name + "_star2", (x, y, top_z), (1.55, 0.30, 1.55), star_m, bevel=0.05, shadow=False)
    bevel_box(name + "_star3", (x, y, top_z), (1.55, 0.30, 1.55), star_m, rot=(0, math.pi / 4, math.pi / 2), bevel=0.05, shadow=False)
    point_light(name + "_glow", (x, y + 1.8, z + h * 0.55), 380.0, color="#ffd06b", radius=2.6, shadow=False)

    # Mound of beveled gift boxes around base
    gcols = [("#c92a2a", "#ffd43b"), ("#1d4ed8", "#f8fafc"), ("#1b7a4b", "#ff6b6b"), ("#7e22ce", "#fde047"), ("#d97706", "#fff1f2")]
    for k in range(8):
        a = 2 * math.pi * k / 8.0 + 0.3
        dist = rng.uniform(2.5, 4.1)
        gx, gy = x + dist * math.cos(a), y + dist * math.sin(a)
        sz = (rng.uniform(1.0, 1.65), rng.uniform(1.0, 1.55), rng.uniform(0.85, 1.45))
        bc, rc = gcols[k % len(gcols)]
        build_gift_box(f"{name}_gift_{k}", (gx, gy, z), sz, bc, rc, yaw=rng.uniform(0, 75))


def build_gift_box(name, loc, size, box_col, rib_col, yaw=0.0):
    x, y, z = loc
    sx, sy, sz = size
    bm = mat(name + "_bm", box_col, 0.42)
    rm = metal_mat(name + "_rm", rib_col, metallic=0.35, rough=0.28)
    bevel_box(name + "_box", (x, y, z + sz * 0.5), (sx, sy, sz), bm, yaw=yaw, bevel=0.06)
    bevel_box(name + "_lid", (x, y, z + sz * 0.90), (sx * 1.07, sy * 1.07, sz * 0.22), bm, yaw=yaw, bevel=0.05)
    bevel_box(name + "_r1", (x, y, z + sz * 0.52), (sx * 1.09, sy * 0.16, sz * 1.05), rm, yaw=yaw, bevel=0.02, shadow=False)
    bevel_box(name + "_r2", (x, y, z + sz * 0.52), (sx * 0.16, sy * 1.09, sz * 1.05), rm, yaw=yaw, bevel=0.02, shadow=False)
    sphere(name + "_bow", (x, y, z + sz * 1.08), min(sx, sy) * 0.16, rm, segs=8, rings=6, scale=(1.5, 0.85, 0.8), shadow=False)


def build_snowman(name, loc, yaw=0.0, scale=1.0, hat_col="#232c3d", scarf_col="#d62828"):
    x, y, z = loc
    s = scale
    snow_m = mat("ny_sm_snow", "#edf4ff", 0.55)
    coal = mat("ny_coal", "#161a20", 0.65)
    carrot = mat("ny_carrot", "#f97316", 0.48)
    stick = mat("ny_stick", "#5c3d28", 0.85)
    scarf_m = mat(name + "_scarf", scarf_col, 0.78)
    hat_m = mat(name + "_hat", hat_col, 0.65)
    band_m = mat(name + "_band", "#d9480f", 0.55)

    def _p(dx, dy, dz):
        a = math.radians(yaw)
        return (x + s * (dx * math.cos(a) - dy * math.sin(a)), y + s * (dx * math.sin(a) + dy * math.cos(a)), z + s * dz)

    sphere(name + "_b0", _p(0, 0, 1.05), 1.20 * s, snow_m, segs=14, rings=10, scale=(1.0, 1.0, 0.90))
    sphere(name + "_b1", _p(0, 0, 2.55), 0.88 * s, snow_m, segs=14, rings=10, scale=(1.0, 1.0, 0.92))
    sphere(name + "_b2", _p(0, 0, 3.80), 0.64 * s, snow_m, segs=14, rings=10)
    # Scarf + hanging tail
    cyl(name + "_sc_ring", _p(0, 0, 3.22), 0.66 * s, 0.64 * s, 0.30 * s, scarf_m, segs=14)
    bevel_box(name + "_sc_tail", _p(0.32, 0.62, 2.65), (0.28 * s, 0.14 * s, 1.05 * s), scarf_m, yaw=yaw, bevel=0.04 * s)
    # Coal buttons + eyes
    for bz in (2.15, 2.55, 2.90):
        sphere(name + f"_btn_{bz}", _p(0, 0.84, bz), 0.09 * s, coal, segs=8, rings=6, shadow=False)
    for ex in (-0.22, 0.22):
        sphere(name + f"_eye_{ex}", _p(ex, 0.56, 3.92), 0.08 * s, coal, segs=8, rings=6, shadow=False)
    # Carrot nose pointing +Y (front)
    a = math.radians(yaw)
    cyl(name + "_nose", _p(0, 0.82, 3.74), 0.11 * s, 0.02 * s, 0.68 * s, carrot, segs=8,
        rot=(-math.pi / 2, 0.0, a), shadow=False)
    # Bucket hat / top hat
    cyl(name + "_brim", _p(0, 0, 4.30), 0.82 * s, 0.82 * s, 0.10 * s, hat_m, segs=16)
    cyl(name + "_crown", _p(0, 0, 4.78), 0.52 * s, 0.56 * s, 0.90 * s, hat_m, segs=16)
    cyl(name + "_hband", _p(0, 0, 4.44), 0.54 * s, 0.54 * s, 0.16 * s, band_m, segs=16)
    # Stick arms
    for sx in (-1, 1):
        cyl(name + f"_arm_{sx}", _p(sx * 1.32, 0, 2.75), 0.06 * s, 0.04 * s, 1.55 * s, stick, segs=6,
            rot=(0.0, math.radians(-sx * 68), a))


def build_bench(name, loc, yaw=0.0):
    x, y, z = loc
    wood = mat("ny_bwood", "#6b442a", 0.72)
    iron = metal_mat("ny_biron", "#232a36", metallic=0.72, rough=0.45)
    snow_m = mat("ny_bsnow", "#e9f2ff", 0.58)
    a = math.radians(yaw)

    def _p(dx, dy, dz):
        return (x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a), z + dz)

    for lx in (-1.85, 1.85):
        bevel_box(name + f"_leg_{lx}", _p(lx, 0, 0.65), (0.22, 1.25, 1.30), iron, yaw=yaw, bevel=0.03)
        bevel_box(name + f"_back_{lx}", _p(lx, -0.58, 1.72), (0.20, 0.18, 1.35), iron, yaw=yaw, bevel=0.03)
    for sy in (-0.34, 0.0, 0.34):
        bevel_box(name + f"_seat_{sy}", _p(0, sy, 1.24), (4.4, 0.28, 0.14), wood, yaw=yaw, bevel=0.03)
    for sz in (1.72, 2.12):
        bevel_box(name + f"_slat_{sz}", _p(0, -0.54, sz), (4.4, 0.14, 0.28), wood, yaw=yaw, bevel=0.03)
    bevel_box(name + "_snow", _p(0, -0.05, 1.36), (4.1, 0.72, 0.10), snow_m, yaw=yaw, bevel=0.04, shadow=False)


def build_house(name, loc, yaw=0.0, w=13.0, d=10.5, h=10.5, wall_col="#5d4037", roof_col="#23384f", seed=1, garlands=True):
    """Detailed winter town house: beveled walls, pitched snow-capped roof, glowing warm windows & garlands."""
    x, y, z = loc
    a = math.radians(yaw)
    wall_m = mat(name + "_wall", wall_col, 0.78)
    trim_m = mat("ny_htrim", "#dfe6f0", 0.58)
    roof_m = mat(name + "_roof", roof_col, 0.72)
    snow_m = mat("ny_hsnow", "#edf4ff", 0.58)
    win_m = emit_mat(name + "_win", "#ffc86b", 2.8)
    frame_m = mat("ny_hframe", "#2c3442", 0.6)
    door_m = mat(name + "_door", "#4a2e1d", 0.62)

    def _p(dx, dy, dz):
        return (x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a), z + dz)

    # Plinth + walls + corner pilasters
    bevel_box(name + "_plinth", _p(0, 0, 0.45), (w + 0.5, d + 0.5, 0.9), mat("ny_hplinth", "#455269", 0.8), yaw=yaw, bevel=0.08)
    bevel_box(name + "_body", _p(0, 0, 0.9 + h * 0.5), (w, d, h), wall_m, yaw=yaw, bevel=0.14)
    for sx in (-1, 1):
        for sy in (-1, 1):
            bevel_box(name + f"_pil_{sx}_{sy}", _p(sx * (w * 0.5), sy * (d * 0.5), 0.9 + h * 0.5), (0.65, 0.65, h + 0.1), trim_m, yaw=yaw, bevel=0.07)
    bevel_box(name + "_cornice", _p(0, 0, 0.9 + h + 0.25), (w + 0.9, d + 0.9, 0.55), trim_m, yaw=yaw, bevel=0.08)

    # Pitched roof + snow layer
    rz = 0.9 + h + 2.4
    bevel_box(name + "_r1", _p(0, -d * 0.24, rz), (w + 1.4, d * 0.68, 0.65), roof_m, rot=(math.radians(32), 0, a), bevel=0.08)
    bevel_box(name + "_r2", _p(0, d * 0.24, rz), (w + 1.4, d * 0.68, 0.65), roof_m, rot=(math.radians(-32), 0, a), bevel=0.08)
    bevel_box(name + "_rs1", _p(0, -d * 0.24, rz + 0.36), (w + 1.3, d * 0.64, 0.38), snow_m, rot=(math.radians(32), 0, a), bevel=0.10, shadow=False)
    bevel_box(name + "_rs2", _p(0, d * 0.24, rz + 0.36), (w + 1.3, d * 0.64, 0.38), snow_m, rot=(math.radians(-32), 0, a), bevel=0.10, shadow=False)
    bevel_box(name + "_ridge", _p(0, 0, rz + 1.85), (w + 1.2, 0.95, 0.85), snow_m, yaw=yaw, bevel=0.12, shadow=False)
    # Chimney
    bevel_box(name + "_chim", _p(w * 0.28, -d * 0.15, rz + 1.8), (1.7, 1.7, 3.8), mat("ny_brick", "#6b3430", 0.85), yaw=yaw, bevel=0.08)
    bevel_box(name + "_chims", _p(w * 0.28, -d * 0.15, rz + 3.8), (2.0, 2.0, 0.45), snow_m, yaw=yaw, bevel=0.10, shadow=False)

    # Warm glowing recessed windows + frames + snow sills (front face +Y)
    for wz in (3.6, 7.8):
        for wx in (-w * 0.28, 0.0, w * 0.28):
            if wz < 5.0 and abs(wx) < 0.5:
                # Front door
                bevel_box(name + "_dframe", _p(0, d * 0.5 + 0.08, 2.6), (2.5, 0.34, 4.2), trim_m, yaw=yaw, bevel=0.06)
                bevel_box(name + "_door", _p(0, d * 0.5 + 0.16, 2.55), (2.05, 0.22, 3.9), door_m, yaw=yaw, bevel=0.05)
                continue
            bevel_box(name + f"_wf_{wx}_{wz}", _p(wx, d * 0.5 + 0.08, wz), (2.35, 0.28, 2.65), frame_m, yaw=yaw, bevel=0.05)
            bevel_box(name + f"_wg_{wx}_{wz}", _p(wx, d * 0.5 + 0.16, wz), (1.92, 0.14, 2.22), win_m, yaw=yaw, bevel=0.02, shadow=False)
            bevel_box(name + f"_wm1_{wx}_{wz}", _p(wx, d * 0.5 + 0.24, wz), (1.96, 0.10, 0.14), frame_m, yaw=yaw, bevel=0.02, shadow=False)
            bevel_box(name + f"_wm2_{wx}_{wz}", _p(wx, d * 0.5 + 0.24, wz), (0.14, 0.10, 2.26), frame_m, yaw=yaw, bevel=0.02, shadow=False)
            bevel_box(name + f"_ws_{wx}_{wz}", _p(wx, d * 0.5 + 0.28, wz - 1.38), (2.65, 0.55, 0.28), snow_m, yaw=yaw, bevel=0.06, shadow=False)

    if garlands:
        build_garland_string(name + "_garl", _p(-w * 0.46, d * 0.5 + 0.55, 0.9 + h - 0.3), _p(w * 0.46, d * 0.5 + 0.55, 0.9 + h - 0.3),
                             sag=0.85, n_bulbs=10, emit_str=3.0)


def _make_hinge(name, loc, yaw_rad):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type = "PLAIN_AXES"
    ob.empty_display_size = 0.25
    ob.location = loc
    ob.rotation_euler = (0.0, 0.0, yaw_rad)
    ob["dyn_door"] = True
    _link(ob)
    return ob


def _parent_keep_local(child, parent, local_loc, local_rot=(0.0, 0.0, 0.0)):
    child.parent = parent
    child.location = local_loc
    child.rotation_euler = local_rot
    child["dyn_door"] = True
    return child


def build_gold_door(loc=(-4.2, -11.2, 0.0), yaw=0.0):
    """Iconic Gold Door: tiered dais, double hinged royal doors, glowing recessed golden portal chamber & sunburst crest."""
    x, y, z = loc
    a = math.radians(yaw)
    gold = metal_mat("gd_gold", "#f5be3b", metallic=0.92, rough=0.20)
    gold_hi = metal_mat("gd_gold_hi", "#ffd96a", metallic=0.90, rough=0.16)
    gold_dk = metal_mat("gd_gold_dk", "#8a5a10", metallic=0.84, rough=0.34)
    leaf_m = metal_mat("gd_leaf", "#b87a1c", metallic=0.68, rough=0.28)
    panel_m = metal_mat("gd_panel", "#7a490c", metallic=0.58, rough=0.38)
    stone = mat("gd_stone", "#cfc3ab", 0.65)
    halo = emit_mat("gd_halo", "#ffaa1c", 4.6)
    portal_core = emit_mat("gd_portal_core", "#ffcf58", 6.2)
    portal_edge = emit_mat("gd_portal_edge", "#ff9618", 3.8)
    jewel = emit_mat("gd_jewel", "#fff0a8", 7.0)
    snow_m = mat("gd_snow", "#f0f5ff", 0.56)

    def _p(dx, dy, dz):
        return (x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a), z + dz)

    # Stepped beveled royal plinth
    bevel_box("gd_step1", _p(0, 0.25, 0.18), (6.8, 3.2, 0.36), stone, yaw=yaw, bevel=0.08)
    bevel_box("gd_step2", _p(0, 0.0, 0.48), (5.8, 2.3, 0.36), gold_dk, yaw=yaw, bevel=0.07)

    # Deep recessed GOLDEN PORTAL CHAMBER behind the double doors (revealed when leaves swing open inward!)
    bevel_box("gd_portal_bg", _p(0, -1.85, 3.65), (3.82, 0.28, 6.25), portal_core, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("gd_portal_l", _p(-1.90, -0.95, 3.65), (0.28, 1.90, 6.25), portal_edge, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("gd_portal_r", _p(1.90, -0.95, 3.65), (0.28, 1.90, 6.25), portal_edge, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("gd_portal_top", _p(0, -0.95, 6.68), (4.05, 1.90, 0.28), portal_edge, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("gd_portal_flr", _p(0, -0.95, 0.62), (3.95, 1.90, 0.16), portal_core, yaw=yaw, bevel=0.03, shadow=False)
    # Dark outer masonry shell hiding back side of portal
    bevel_box("gd_shell_bg", _p(0, -2.08, 3.65), (4.55, 0.26, 6.8), gold_dk, yaw=yaw, bevel=0.05)

    # Warm glowing halo arch frame framing the doorway
    bevel_box("gd_halo_l", _p(-1.92, 0.02, 3.55), (0.26, 0.42, 5.8), halo, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("gd_halo_r", _p(1.92, 0.02, 3.55), (0.26, 0.42, 5.8), halo, yaw=yaw, bevel=0.04, shadow=False)
    for k in range(9):
        ang = math.pi * (k + 0.5) / 9.0
        hx = 1.92 * math.cos(ang)
        hz = 6.30 + 1.92 * math.sin(ang) * 0.92
        bevel_box(f"gd_ha_{k}", _p(hx, 0.02, hz), (0.72, 0.42, 0.28), halo,
                  rot=(0, ang - math.pi / 2, a), bevel=0.04, shadow=False)

    # Fluted double pillars with sculpted bases & capitals
    for sx in (-1, 1):
        bevel_box(f"gd_pbase_{sx}", _p(sx * 2.45, 0, 1.05), (1.35, 1.48, 0.85), gold_dk, yaw=yaw, bevel=0.08)
        bevel_box(f"gd_pil_{sx}", _p(sx * 2.45, 0, 3.85), (1.02, 1.16, 4.9), gold, yaw=yaw, bevel=0.09)
        bevel_box(f"gd_flute_{sx}", _p(sx * 2.45, 0.52, 3.85), (0.40, 0.18, 4.4), gold_hi, yaw=yaw, bevel=0.04)
        bevel_box(f"gd_pcap_{sx}", _p(sx * 2.45, 0, 6.45), (1.42, 1.56, 0.62), gold_dk, yaw=yaw, bevel=0.09)

    # Grand semicircular carved gold arch (11 radial beveled voussoirs)
    for k in range(11):
        ang = math.pi * (k + 0.5) / 11.0
        ax = 2.42 * math.cos(ang)
        az = 6.55 + 2.42 * math.sin(ang) * 0.95
        bevel_box(f"gd_arch_{k}", _p(ax, 0.08, az), (0.98, 1.24, 0.82), gold_hi if k % 2 == 0 else gold,
                  rot=(0, ang - math.pi / 2, a), bevel=0.08)
    # Ornate keystone & sunburst crown crest with glowing gem
    bevel_box("gd_keystone", _p(0, 0.25, 9.05), (1.28, 1.32, 1.28), gold_hi, rot=(0, math.pi / 4, a), bevel=0.08)
    sphere("gd_gem", _p(0, 0.95, 9.05), 0.34, jewel, segs=12, rings=8, shadow=False)
    for ang_d in (-52, -26, 26, 52):
        ar = math.radians(ang_d)
        bevel_box(f"gd_ray_{ang_d}", _p(math.sin(ar) * 1.15, 0.20, 9.05 + math.cos(ar) * 0.95),
                  (0.22, 0.28, 1.15), gold_hi, rot=(0, ar, a), bevel=0.03, shadow=False)
    bevel_box("gd_snow_l", _p(-2.45, 0.1, 6.84), (1.2, 1.35, 0.22), snow_m, yaw=yaw, bevel=0.08, shadow=False)
    bevel_box("gd_snow_r", _p(2.45, 0.1, 6.84), (1.2, 1.35, 0.22), snow_m, yaw=yaw, bevel=0.08, shadow=False)

    # HINGED DOUBLE GOLD DOORS (swing cleanly inward revealing the blazing golden portal!)
    for sx, hname in ((-1, "gd_hinge_l"), (1, "gd_hinge_r")):
        hinge = _make_hinge(hname, _p(sx * 1.78, -0.05, 0.62), a)
        hinge["base_yaw"] = a
        # Leaf offset relative to outer hinge edge at x = sx * 1.78 -> leaf center at -sx * 0.88
        lx = -sx * 0.88
        _parent_keep_local(bevel_box(f"gd_leaf_{sx}", (0, 0, 0), (1.76, 0.34, 6.02), leaf_m, bevel=0.05), hinge, (lx, 0.0, 3.01))
        _parent_keep_local(bevel_box(f"gd_seam_{sx}", (0, 0, 0), (0.09, 0.42, 6.00), halo, bevel=0.01, shadow=False), hinge, (-sx * 1.74, 0.04, 3.01))
        for pz, ph in ((1.48, 2.02), (4.22, 2.02)):
            _parent_keep_local(bevel_box(f"gd_pan_{sx}_{pz}", (0, 0, 0), (1.18, 0.16, ph), panel_m, bevel=0.05), hinge, (lx, 0.20, pz))
            _parent_keep_local(bevel_box(f"gd_trim_{sx}_{pz}", (0, 0, 0), (0.76, 0.09, ph * 0.62), gold, bevel=0.04), hinge, (lx, 0.27, pz))
        _parent_keep_local(sphere(f"gd_kn_{sx}", (0, 0, 0), 0.20, gold_hi, segs=10, rings=8, shadow=False), hinge, (-sx * 1.44, 0.32, 2.86))
        _parent_keep_local(cyl(f"gd_kr_{sx}", (0, 0, 0), 0.16, 0.16, 0.08, jewel, segs=12, shadow=False), hinge, (-sx * 1.44, 0.36, 2.58), (math.pi / 2, 0.0, 0.0))

    # Warm semicircular transom tympanum glowing above the double doors
    bevel_box("gd_tym_bar", _p(0, 0.12, 6.65), (3.85, 0.62, 0.34), gold, yaw=yaw, bevel=0.06)
    bevel_box("gd_tym_glow", _p(0, -0.06, 7.45), (3.20, 0.32, 1.45), halo, yaw=yaw, bevel=0.08, shadow=False)
    for k in (-35, 0, 35):
        ar = math.radians(k)
        bevel_box(f"gd_tym_r_{k}", _p(math.sin(ar) * 0.55, 0.14, 7.35 + math.cos(ar) * 0.25),
                  (0.16, 0.24, 1.55), gold_hi, rot=(0, ar, a), bevel=0.03, shadow=False)

    point_light("gd_spill", _p(0, 2.8, 3.8), 960.0, color="#ffb12e", radius=2.2, shadow=False)
    point_light("gd_portal_lt", _p(0, -0.4, 3.6), 420.0, color="#ffcf54", radius=2.0, shadow=False)


def build_frost_door(loc=(4.2, -11.2, 0.0), yaw=0.0, with_rope=True):
    """Iconic Frost Door: crystalline sapphire arch, deep abyssal portal chamber, hinged frost leaf & toggleable low red rope."""
    x, y, z = loc
    a = math.radians(yaw)
    ice_frame = ice_mat("fd_frame", "#2f9be6", rough=0.14, emit_str=0.35, coat=1.0)
    ice_dark = ice_mat("fd_dark", "#0d3560", rough=0.20, emit_str=0.16, coat=0.90)
    leaf_m = ice_mat("fd_leaf", "#165fa6", rough=0.18, emit_str=0.45, coat=0.95)
    crystal = ice_mat("fd_crystal", "#84e8ff", rough=0.08, emit_str=0.95, coat=1.0)
    portal = emit_mat("fd_portal", "#34d2ff", 3.8)
    abyss_bg = emit_mat("fd_abyss_bg", "#01030b", 0.08)
    abyss_rim = emit_mat("fd_abyss_rim", "#0f63b8", 1.8)
    snow_m = mat("fd_snow", "#dceeff", 0.55)

    def _p(dx, dy, dz):
        return (x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a), z + dz)

    # Tiered beveled frost dais
    bevel_box("fd_step1", _p(0, 0.25, 0.18), (6.8, 3.2, 0.36), ice_dark, yaw=yaw, bevel=0.08)
    bevel_box("fd_step2", _p(0, 0.0, 0.48), (5.8, 2.3, 0.36), ice_frame, yaw=yaw, bevel=0.07)

    # Deep midnight black-blue ABYSSAL FROST PORTAL CHAMBER + creeping low ground mist!
    bevel_box("fd_portal_bg", _p(0, -4.15, 3.65), (3.85, 0.28, 6.25), abyss_bg, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("fd_portal_glow", _p(0, -3.96, 3.45), (2.75, 0.14, 4.90), emit_mat("fd_ab_glow", "#041d45", 0.72), yaw=yaw, bevel=0.03, shadow=False)
    bevel_box("fd_portal_l", _p(-1.90, -2.08, 3.65), (0.28, 4.20, 6.25), abyss_rim, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("fd_portal_r", _p(1.90, -2.08, 3.65), (0.28, 4.20, 6.25), abyss_rim, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("fd_portal_top", _p(0, -2.08, 6.68), (4.05, 4.20, 0.28), abyss_rim, yaw=yaw, bevel=0.04, shadow=False)
    mist_m = emit_mat("fd_mist_m", "#8ed6ff", 0.22, alpha=0.14)
    try:
        mist_m.surface_render_method = "BLENDED"
    except Exception:
        pass
    for mi, (mdx, mdy, mdz, msz) in enumerate((
        (0.0, 1.35, 0.42, (3.8, 2.2, 0.46)),
        (-1.1, 2.35, 0.28, (2.6, 1.8, 0.34)),
        (1.0, 2.15, 0.32, (2.8, 1.9, 0.36)),
    )):
        mo = sphere(f"fd_ab_mist_{mi}", _p(mdx, mdy, mdz), 0.5, mist_m, segs=10, rings=6, scale=msz, shadow=False)
        mo["dyn_mist"] = True
        mo.hide_render = True
    bevel_box("fd_portal_flr", _p(0, -1.98, 0.62), (3.95, 4.00, 0.16), abyss_bg, yaw=yaw, bevel=0.03, shadow=False)
    bevel_box("fd_shell_bg", _p(0, -4.18, 3.65), (4.55, 0.26, 6.8), ice_dark, yaw=yaw, bevel=0.05)

    # Glowing electric-cyan aura rim framing the doorway
    bevel_box("fd_halo_l", _p(-1.92, 0.02, 3.55), (0.26, 0.42, 5.8), portal, yaw=yaw, bevel=0.04, shadow=False)
    bevel_box("fd_halo_r", _p(1.92, 0.02, 3.55), (0.26, 0.42, 5.8), portal, yaw=yaw, bevel=0.04, shadow=False)
    for k in range(9):
        ang = math.pi * (k + 0.5) / 9.0
        hx = 1.92 * math.cos(ang)
        hz = 6.30 + 1.92 * math.sin(ang) * 0.92
        bevel_box(f"fd_ha_{k}", _p(hx, 0.02, hz), (0.70, 0.42, 0.26), portal,
                  rot=(0, ang - math.pi / 2, a), bevel=0.04, shadow=False)

    # Faceted sapphire pillars wrapped with anchored crystalline spikes
    for sx in (-1, 1):
        bevel_box(f"fd_pbase_{sx}", _p(sx * 2.45, 0, 1.05), (1.35, 1.48, 0.85), ice_dark, yaw=yaw, bevel=0.08)
        bevel_box(f"fd_pil_{sx}", _p(sx * 2.45, 0, 3.85), (1.02, 1.16, 4.9), ice_frame, yaw=yaw, bevel=0.09)
        bevel_box(f"fd_pcap_{sx}", _p(sx * 2.45, 0, 6.45), (1.42, 1.56, 0.62), ice_dark, yaw=yaw, bevel=0.09)
        for j, (dx, dy, hh, tilt) in enumerate([
            (3.05, 0.35, 3.0, -14), (3.42, -0.22, 2.1, -26), (2.78, 0.80, 1.7, 10),
            (2.65, 0.45, 2.4, -10),
        ]):
            z_base = hh * 0.48
            cyl(f"fd_crys_{sx}_{j}", _p(sx * dx, dy, z_base), 0.42 if j == 0 else 0.32, 0.05, hh, crystal, segs=5,
                rot=(math.radians(tilt * 0.20), math.radians(sx * tilt), 0), shadow=False)

    # Sculpted jagged ice arch + towering crown spires
    for k in range(11):
        ang = math.pi * (k + 0.5) / 11.0
        ax = 2.42 * math.cos(ang)
        az = 6.55 + 2.42 * math.sin(ang) * 0.95
        bevel_box(f"fd_arch_{k}", _p(ax, 0.08, az), (0.98, 1.24, 0.82), ice_frame if k % 2 == 0 else ice_dark,
                  rot=(0, ang - math.pi / 2, a), bevel=0.08)
        if k in (2, 4, 5, 6, 8):
            sh = 2.5 if k == 5 else (1.75 if k in (4, 6) else 1.25)
            cyl(f"fd_spire_{k}", _p(ax * 1.08, 0.14, az + sh * 0.46), 0.34 if k == 5 else 0.24, 0.04, sh, crystal, segs=5,
                rot=(0, ang - math.pi / 2, 0), shadow=False)

    bevel_box("fd_snow_l", _p(-2.45, 0.1, 6.84), (1.2, 1.35, 0.22), snow_m, yaw=yaw, bevel=0.08, shadow=False)
    bevel_box("fd_snow_r", _p(2.45, 0.1, 6.84), (1.2, 1.35, 0.22), snow_m, yaw=yaw, bevel=0.08, shadow=False)

    # HINGED FROST DOOR LEAF (pivots inward from right jamb revealing the glowing abyssal portal!)
    fd_hinge = _make_hinge("fd_hinge", _p(1.78, -0.05, 0.62), a)
    fd_hinge["base_yaw"] = a
    _parent_keep_local(bevel_box("fd_leaf", (0, 0, 0), (3.56, 0.42, 6.02), leaf_m, bevel=0.07), fd_hinge, (-1.78, 0.0, 3.01))
    _parent_keep_local(bevel_box("fd_seam", (0, 0, 0), (0.14, 0.18, 6.00), portal, bevel=0.02, shadow=False), fd_hinge, (-1.78, 0.22, 3.01))
    for bx in (-1.38, 1.38):
        _parent_keep_local(bevel_box(f"fd_bfv_{bx}", (0, 0, 0), (0.20, 0.18, 5.45), ice_dark, bevel=0.04), fd_hinge, (-1.78 + bx, 0.22, 3.01))
    for bz in (0.38, 5.64):
        _parent_keep_local(bevel_box(f"fd_bfh_{bz}", (0, 0, 0), (2.96, 0.18, 0.22), ice_dark, bevel=0.04), fd_hinge, (-1.78, 0.22, bz))
    _parent_keep_local(bevel_box("fd_star_d1", (0, 0, 0), (1.45, 0.14, 1.45), crystal, bevel=0.04, shadow=False), fd_hinge, (-1.78, 0.26, 3.31), (0.0, math.pi / 4, 0.0))
    _parent_keep_local(bevel_box("fd_star_d2", (0, 0, 0), (0.95, 0.14, 0.95), ice_dark, bevel=0.03, shadow=False), fd_hinge, (-1.78, 0.30, 3.31), (0.0, math.pi / 4, 0.0))
    for ang_d in (0, 60, 120):
        _parent_keep_local(bevel_box(f"fd_flake_{ang_d}", (0, 0, 0), (0.14, 0.12, 2.55), portal, bevel=0.02, shadow=False),
                           fd_hinge, (-1.78, 0.32, 3.31), (0.0, math.radians(ang_d), 0.0))

    # Full row of hanging icicles under the curved arch
    for k in range(9):
        ang = math.pi * (k + 1.0) / 10.0
        ix = 1.78 * math.cos(ang)
        iz = 6.20 + 1.78 * math.sin(ang) * 0.85
        il = 0.65 + 0.55 * ((k * 5 + 1) % 3) * 0.5
        cyl(f"fd_ic_{k}", _p(ix, 0.42, iz - il * 0.48), 0.13, 0.02, il, crystal, segs=6, rot=(math.pi, 0, 0), shadow=False)

    # Glowing icy transom above door
    bevel_box("fd_tym_bar", _p(0, 0.12, 6.65), (3.85, 0.62, 0.34), ice_frame, yaw=yaw, bevel=0.06)
    bevel_box("fd_tym_glow", _p(0, -0.06, 7.45), (3.20, 0.32, 1.45), portal, yaw=yaw, bevel=0.08, shadow=False)

    # Clean LOW red velvet perimeter rope strictly around Frost Door (waist/knee height, toggled via doors.rope!)
    if with_rope:
        post_m = metal_mat("fd_rpost", "#c99b38", metallic=0.88, rough=0.25)
        rope_m = mat("fd_rvelvet", "#c91e28", 0.55)
        pts = [(-3.5, 2.05), (-1.55, 2.55), (1.55, 2.55), (3.5, 2.05)]
        for pi, (rx, ry) in enumerate(pts):
            po = cyl(f"fd_rope_post_{pi}", _p(rx, ry, 0.65), 0.09, 0.09, 1.25, post_m, segs=10)
            pb = cyl(f"fd_rope_base_{pi}", _p(rx, ry, 0.08), 0.24, 0.22, 0.14, post_m, segs=12)
            pk = sphere(f"fd_rope_cap_{pi}", _p(rx, ry, 1.32), 0.13, post_m, segs=10, rings=6, shadow=False)
            for _ro in (po, pb, pk):
                _ro["dyn_rope"] = True
                _ro.hide_render = True
        for si in range(len(pts) - 1):
            x0, y0 = pts[si]
            x1, y1 = pts[si + 1]
            for j in range(6):
                u0 = j / 6.0
                u1 = (j + 1) / 6.0
                um = (u0 + u1) * 0.5
                mx = x0 + (x1 - x0) * um
                my = y0 + (y1 - y0) * um
                mz = 1.15 - 0.24 * math.sin(um * math.pi)
                dx = (x1 - x0) / 6.0
                dy = (y1 - y0) / 6.0
                dz = -0.24 * (math.sin(u1 * math.pi) - math.sin(u0 * math.pi))
                seg_len = math.sqrt(dx * dx + dy * dy + dz * dz) + 0.02
                ang_z = math.atan2(dy, dx) + a
                ang_y = -math.atan2(dz, math.hypot(dx, dy))
                rp = bevel_box(f"fd_rope_s_{si}_{j}", _p(mx, my, mz), (seg_len, 0.11, 0.11), rope_m,
                               rot=(0.0, ang_y, ang_z), bevel=0.04, shadow=False)
                rp["dyn_rope"] = True
                rp.hide_render = True

    point_light("fd_spill", _p(0, 2.8, 3.8), 860.0, color="#39c8ff", radius=2.2, shadow=False)
    point_light("fd_portal_lt", _p(0, -0.4, 3.6), 460.0, color="#1ca4ff", radius=2.0, shadow=False)


def build_aurora_band(name, y=-75.0, z=26.0, width=110.0, height=18.0, color_a="#22f5a8", color_b="#2eb8ff", yaw=0.0):
    """Subtle glowing northern-lights ribbon across the frozen lake night sky (distinct teal-emerald palette!)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    segs = 18
    cols = []
    for i in range(segs + 1):
        u = i / float(segs)
        x = (u - 0.5) * width
        yy = y + math.sin(u * math.pi * 2.2) * 14.0
        zz_lo = z + math.sin(u * math.pi * 1.4) * 5.0
        zz_hi = zz_lo + height * (0.65 + 0.35 * math.sin(u * math.pi))
        v0 = bm.verts.new((x, yy, zz_lo))
        v1 = bm.verts.new((x, yy - 2.0, zz_hi))
        cols.append((v0, v1))
    for i in range(segs):
        f = bm.faces.new((cols[i][0], cols[i + 1][0], cols[i + 1][1], cols[i][1]))
        f.smooth = True
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for i, f in enumerate(bm.faces):
        u0 = i / float(segs)
        u1 = (i + 1) / float(segs)
        uvs = ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv
    bm.to_mesh(me)
    bm.free()

    m = bpy.data.materials.new(name + "_mat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 3.6
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.08
    ramp.color_ramp.elements[0].color = S.hexcol(color_a)
    ramp.color_ramp.elements[1].position = 0.92
    ramp.color_ramp.elements[1].color = S.hexcol(color_b)
    nt.links.new(sep.outputs["X"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    # Soft vertical fade at both bottom and top edges (eliminates hard cardboard ribbon edges)
    aramp = nt.nodes.new("ShaderNodeValToRGB")
    aramp.color_ramp.interpolation = "EASE"
    ae0 = aramp.color_ramp.elements[0]
    ae0.position = 0.0
    ae0.color = (0.0, 0.0, 0.0, 1.0)
    ae1 = aramp.color_ramp.elements[1]
    ae1.position = 1.0
    ae1.color = (0.0, 0.0, 0.0, 1.0)
    ae_lo = aramp.color_ramp.elements.new(0.24)
    ae_lo.color = (0.58, 0.58, 0.58, 1.0)
    ae_hi = aramp.color_ramp.elements.new(0.65)
    ae_hi.color = (0.28, 0.28, 0.28, 1.0)
    nt.links.new(sep.outputs["Y"], aramp.inputs["Fac"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(aramp.outputs["Color"], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    me.materials.append(m)
    ob = _link(bpy.data.objects.new(name, me))
    if yaw:
        ob.rotation_euler = (0.0, 0.0, math.radians(yaw))
    ob.visible_shadow = False
    return ob


def build_fireworks_sky(name, centers, fps=24, total_frames=120, seed=123):
    """Animated fireworks bursts in the night sky (expand + twinkle + fade cyclically)."""
    rng = random.Random(seed)
    palette = ["#ffd452", "#ff5c8a", "#5ce1ff", "#7cff8b", "#ff9e44", "#c78dff"]
    for bi, (cx, cy, cz, rad, phase) in enumerate(centers):
        col = palette[bi % len(palette)]
        em = emit_mat(f"{name}_fw_{bi}", col, 6.5)
        core_em = emit_mat(f"{name}_fwc_{bi}", "#fff8dc", 9.0)
        root = _link(bpy.data.objects.new(f"{name}_fwroot_{bi}", None))
        root.location = (cx, cy, cz)
        sphere(f"{name}_core_{bi}", (0, 0, 0), 0.35, core_em, segs=8, rings=6, shadow=False).parent = root
        n_sparks = 22
        for k in range(n_sparks):
            th = math.acos(1.0 - 2.0 * (k + 0.5) / n_sparks)
            ph = math.pi * (1.0 + 5.0 ** 0.5) * k + rng.uniform(-0.2, 0.2)
            dx = math.sin(th) * math.cos(ph)
            dy = math.sin(th) * math.sin(ph)
            dz = math.cos(th)
            dist = rad * rng.uniform(0.75, 1.15)
            sp = sphere(f"{name}_sp_{bi}_{k}", (dx * dist, dy * dist, dz * dist), 0.24, em, segs=6, rings=4, shadow=False)
            sp.parent = root
        # Keyframe looping burst expansion every 64 frames
        cycle = 64
        for f in range(1, max(total_frames, 72) + 1):
            u = ((f + phase) % cycle) / float(cycle)
            if u < 0.72:
                sc = 0.08 + 1.15 * (1.0 - (1.0 - u / 0.72) ** 2.4)
                drop = -2.2 * (u ** 2)
                vis = True
            else:
                sc = 0.001
                drop = 0.0
                vis = False
            root.scale = (sc, sc, sc)
            root.location = (cx, cy, cz + drop)
            root.hide_render = not vis
            root.keyframe_insert("scale", frame=f)
            root.keyframe_insert("location", frame=f)
            root.keyframe_insert("hide_render", frame=f)
