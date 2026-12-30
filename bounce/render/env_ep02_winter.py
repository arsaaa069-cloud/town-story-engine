"""Unified 1-scene 3-zone Japanese winter dusk environment for ep02_hear_truth.

TRUE METERS calibrated to:
  - Ren:  H = 1.75 m
  - Hana: H = 1.60 m (uniform 0.914x scale vs Ren!)

Zones along X (Z up, ground at Z = 0.0):
  - Zone 1 (x ≈ -12.0): Snowy Japanese school gates (pillars 2.72m, 4.9m wide, wrought-iron gates 2.1m,
                         3-story school 15.5m back w/ facade clock & 30-35% lit cross-framed windows).
  - Zone 2 (x ≈ -6.0 .. +6.5): Snowy tree-lined alley w/ multi-tier snowy evergreen pine trees,
                         row of warm streetlamps (4.75m), wooden benches (0.45m), utility poles &
                         5 sagging Bezier Curve overhead wires across the upper twilight sky.
  - Zone 3 (x ≈ +10.5 .. +16.5): Glowing hot-drink vending machine (2.0m), metallic recycling bin,
                         Japanese bus stop sign pole (round blue/white sign + timetable box),
                         konbini mini-market (4.0m, clean non-artifact glass door + shelf silhouettes).
  - Props: 2 coffee-gold hot cocoa cans (H=0.12m, D=0.065m).
  - Snow: 3 depth layers of tiny round snowflakes avoiding character face corridors.
"""

from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Vector


def _hex_lin(h: str):
    h = h.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in vals)


def _mat(name: str, hex_col: str, rough: float = 0.72, spec: float = 0.25, metal: float = 0.0, coat: float = 0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    c = _hex_lin(hex_col)
    bsdf.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1.0)
    bsdf.inputs["Roughness"].default_value = float(rough)
    bsdf.inputs["Metallic"].default_value = float(metal)
    for k, v in (("Specular IOR Level", spec), ("Coat Weight", coat)):
        try:
            bsdf.inputs[k].default_value = float(v)
        except Exception:
            pass
    return m


def _asphalt_mat(name: str = "ep02_asphalt_wet"):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    c = _hex_lin("#2c3342")
    bsdf.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1.0)
    try:
        bsdf.inputs["Specular IOR Level"].default_value = 0.34
    except Exception:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 8.5
    ns.inputs["Detail"].default_value = 6.0
    ns.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = 0.48
    mr.inputs["To Max"].default_value = 0.66
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.16
    bmp.inputs["Distance"].default_value = 0.015
    nt.links.new(ns.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _emit(name: str, hex_col: str, strength: float = 2.4):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    c = _hex_lin(hex_col)
    em.inputs["Color"].default_value = (c[0], c[1], c[2], 1.0)
    em.inputs["Strength"].default_value = float(strength)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def _clean_glass_mat(name: str = "ep02_clean_glass", hex_col: str = "#9eb8d8"):
    """Clean transparent-tinted glass (zero triangle specular blowout artifacts!)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfPrincipled")
    c = _hex_lin(hex_col)
    gl.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1.0)
    gl.inputs["Roughness"].default_value = 0.18
    mix.inputs["Fac"].default_value = 0.22
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(gl.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


def _box(name, size, loc, mat, col, rot=(0.0, 0.0, 0.0), bevel=0.018, shadow=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.25), segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = bevel > 0
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    ob.visible_shadow = shadow
    return ob


def _cyl(name, radius, depth, loc, mat, col, rot=(0.0, 0.0, 0.0), segs=16, shadow=True, r2=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius if r2 is None else r2, depth=depth,
    )
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    ob.visible_shadow = shadow
    return ob


def _sphere(name, radius, loc, mat, col, scale=(1.0, 1.0, 1.0), segs=12, shadow=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(6, segs // 2), radius=radius)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.location = loc
    ob.visible_shadow = shadow
    return ob


def _point_light(name, loc, color_hex, energy, size=0.20, col=None):
    ld = bpy.data.lights.new(name, "POINT")
    ld.color = _hex_lin(color_hex)
    ld.energy = float(energy)
    ld.shadow_soft_size = float(size)
    lo = bpy.data.objects.new(name, ld)
    col.objects.link(lo)
    lo.location = loc
    return lo


def _area_light(name, loc, rot, color_hex, energy, sx=1.0, sy=1.0, col=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.color = _hex_lin(color_hex)
    ld.energy = float(energy)
    ld.size = float(sx)
    ld.size_y = float(sy)
    ld.shape = "RECTANGLE"
    lo = bpy.data.objects.new(name, ld)
    col.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = rot
    return lo


def _build_world(scene):
    world = scene.world or bpy.data.worlds.new("ep02_winter_world")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.82

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elems = ramp.color_ramp.elements
    elems[0].position = 0.0
    elems[0].color = (*_hex_lin("#3b4478"), 1.0)
    elems[1].position = 0.44
    elems[1].color = (*_hex_lin("#0b1633"), 1.0)
    e_mid = ramp.color_ramp.elements.new(0.18)
    e_mid.color = (*_hex_lin("#263d73"), 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Cool blue dusk moon rim light
    sun_d = bpy.data.lights.new("ep02_dusk_sun", "SUN")
    sun_d.color = _hex_lin("#85aef0")
    sun_d.energy = 0.90
    sun_d.angle = math.radians(15.0)
    sun_o = bpy.data.objects.new("ep02_dusk_sun", sun_d)
    scene.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(56), math.radians(-22), math.radians(142))


def _build_framed_window(name, cx, wy, cz, w, h, lit, col, m_win_warm, m_win_dark, m_frame):
    """Window with ~30% lit warm interior + thin cross-frame mullions (no solid glowing blocks!)."""
    mat = m_win_warm if lit else m_win_dark
    _box(f"{name}_pane", (w, 0.08, h), (cx, wy, cz), mat, col, bevel=0.0, shadow=False)
    # Cross-frame mullions
    _box(f"{name}_mv", (0.06, 0.11, h + 0.06), (cx, wy - 0.02, cz), m_frame, col, bevel=0.0, shadow=False)
    _box(f"{name}_mh", (w + 0.06, 0.11, 0.06), (cx, wy - 0.02, cz), m_frame, col, bevel=0.0, shadow=False)
    _box(f"{name}_top", (w + 0.10, 0.12, 0.07), (cx, wy - 0.02, cz + h * 0.5), m_frame, col, bevel=0.0, shadow=False)
    _box(f"{name}_bot", (w + 0.10, 0.12, 0.07), (cx, wy - 0.02, cz - h * 0.5), m_frame, col, bevel=0.0, shadow=False)


def _build_snowy_pine(name, x, y, h, rng, col, m_bark, m_pine, m_snow):
    """Multi-tiered Japanese winter evergreen pine dusted with crisp snow caps (no UFO pancakes!)."""
    trunk_h = h * 0.42
    _cyl(f"{name}_trunk", 0.14, trunk_h, (x, y, trunk_h * 0.5), m_bark, col, segs=10, r2=0.09)
    n_tiers = 5
    for ti in range(n_tiers):
        u = ti / (n_tiers - 1)
        z_t = h * (0.30 + u * 0.58)
        rad = (1.32 - u * 0.88) * rng.uniform(0.95, 1.06)
        tier_h = h * (0.28 - u * 0.06)
        _cyl(f"{name}_tier_{ti}", rad, tier_h, (x, y, z_t), m_pine, col, segs=14, r2=0.08)
        # Crisp thin snow blanket capping the upper slope of each pine tier
        _cyl(f"{name}_tsnow_{ti}", rad * 0.92, tier_h * 0.36, (x, y, z_t + tier_h * 0.24), m_snow, col, segs=14, r2=0.06, shadow=False)


def _build_sagging_wire(name, p0, p1, sag, radius, col, m_wire):
    """Sagging overhead Japanese utility cable via Bezier Curve."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    mid = (p0 + p1) * 0.5 - Vector((0.0, 0.0, sag))
    cd = bpy.data.curves.new(name, "CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = radius
    cd.bevel_resolution = 2
    sp = cd.splines.new("BEZIER")
    sp.bezier_points.add(2)
    for bp, pt in zip(sp.bezier_points, (p0, mid, p1)):
        bp.co = pt
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, cd)
    ob.data.materials.append(m_wire)
    ob.visible_shadow = False
    col.objects.link(ob)
    return ob


def _build_streetlamp(name, x, y, h, col, m_pole, m_glow):
    _cyl(f"{name}_pole", 0.055, h, (x, y, h * 0.5), m_pole, col, segs=12)
    _cyl(f"{name}_base", 0.10, 0.52, (x, y, 0.26), m_pole, col, segs=12, r2=0.075)
    _box(f"{name}_arm", (0.06, 0.65, 0.06), (x, y - 0.28, h - 0.08), m_pole, col, bevel=0.012)
    _box(f"{name}_hood", (0.32, 0.36, 0.08), (x, y - 0.55, h - 0.02), m_pole, col, bevel=0.015)
    _sphere(f"{name}_bulb", 0.13, (x, y - 0.55, h - 0.17), m_glow, col, scale=(1.0, 1.0, 0.85), segs=12, shadow=False)
    _point_light(f"{name}_pt", (x, y - 0.55, h - 0.32), "#ffbc60", 72.0, size=0.25, col=col)


def _build_bench(name, x, y, col, m_wood, m_iron, m_snow):
    _box(f"{name}_seat", (1.45, 0.44, 0.06), (x, y, 0.45), m_wood, col, bevel=0.012)
    _box(f"{name}_back", (1.45, 0.06, 0.42), (x, y + 0.22, 0.72), m_wood, col, rot=(math.radians(-10), 0, 0), bevel=0.012)
    _box(f"{name}_snow", (1.36, 0.36, 0.05), (x, y - 0.01, 0.50), m_snow, col, bevel=0.02)
    for sx in (-0.56, 0.56):
        _box(f"{name}_leg_{sx}", (0.06, 0.40, 0.45), (x + sx, y, 0.225), m_iron, col, bevel=0.008)


def _build_bus_stop(name, x, y, col, m_pole, m_blue, m_white, m_snow):
    """Japanese round blue-and-white bus stop sign with timetable box (links to bus joke!)."""
    _cyl(f"{name}_base", 0.18, 0.14, (x, y, 0.07), m_pole, col, segs=14)
    _cyl(f"{name}_pole", 0.032, 2.25, (x, y, 1.15), m_pole, col, segs=10)
    # Round blue & white top disc facing front (-Y)
    _cyl(f"{name}_disc_w", 0.22, 0.035, (x, y, 2.26), m_white, col, rot=(math.radians(90), 0, 0), segs=22)
    _cyl(f"{name}_disc_b", 0.17, 0.042, (x, y, 2.26), m_blue, col, rot=(math.radians(90), 0, 0), segs=22)
    _box(f"{name}_disc_bar", (0.30, 0.05, 0.07), (x, y, 2.26), m_white, col, bevel=0.008)
    # Timetable box
    _box(f"{name}_tt", (0.28, 0.08, 0.40), (x, y - 0.03, 1.38), m_white, col, bevel=0.01)
    _box(f"{name}_tt_frame", (0.31, 0.06, 0.44), (x, y - 0.02, 1.38), m_blue, col, bevel=0.01)
    _sphere(f"{name}_snow", 0.10, (x, y, 2.49), m_snow, col, scale=(1.5, 0.6, 0.4), segs=8, shadow=False)


def _build_cocoa_can(name, loc, col, mat_body, mat_band, mat_rim):
    """Coffee-gold hot cocoa can: H = 0.135m, D = 0.075m (radius 0.0375m)."""
    grp = bpy.data.objects.new(name, None)
    col.objects.link(grp)
    grp.location = loc
    body = _cyl(f"{name}_body", 0.0375, 0.133, (0, 0, 0), mat_body, col, segs=18)
    band = _cyl(f"{name}_band", 0.0388, 0.046, (0, 0, 0.008), mat_band, col, segs=18)
    top_r = _cyl(f"{name}_top", 0.0365, 0.011, (0, 0, 0.068), mat_rim, col, segs=18)
    bot_r = _cyl(f"{name}_bot", 0.0365, 0.011, (0, 0, -0.068), mat_rim, col, segs=18)
    for part in (body, band, top_r, bot_r):
        part.parent = grp
    return grp


def build(rng=None, lk=None):
    rng = rng or random.Random(2026)
    scene = bpy.context.scene
    col = bpy.data.collections.new("ep02_winter_street")
    scene.collection.children.link(col)

    _build_world(scene)

    m_snow = _mat("ep02_snow", "#dce5f2", rough=0.80, spec=0.22, coat=0.04)
    m_snow_bank = _mat("ep02_snow_bank", "#cfdced", rough=0.84, spec=0.18)
    m_road = _asphalt_mat("ep02_asphalt_wet")
    m_curb = _mat("ep02_curb", "#727d92", rough=0.78)
    m_brick = _mat("ep02_brick", "#74544c", rough=0.86)
    m_iron = _mat("ep02_iron", "#242c3b", rough=0.45, metal=0.78)
    m_bark = _mat("ep02_bark", "#3f322a", rough=0.88)
    m_pine = _mat("ep02_pine", "#213c36", rough=0.88)
    m_wood = _mat("ep02_wood", "#614635", rough=0.78)
    m_hedge = _mat("ep02_hedge", "#273f38", rough=0.90)
    m_wall = _mat("ep02_wall_bg", "#364156", rough=0.85)
    m_wall_dark = _mat("ep02_wall_skyline", "#232c40", rough=0.90)
    m_pole = _mat("ep02_lamp_pole", "#262f40", rough=0.42, metal=0.72)
    m_wire = _mat("ep02_wire", "#18202e", rough=0.65)
    m_lamp_glow = _emit("ep02_lamp_glow", "#ffbc60", strength=2.8)
    m_win_warm = _emit("ep02_win_warm", "#ffbe6d", strength=1.55)
    m_win_dark = _mat("ep02_win_dark", "#1a2436", rough=0.16, spec=0.65)
    m_clock_face = _emit("ep02_clock_face", "#fff2d8", strength=1.6)
    m_vend_body = _mat("ep02_vend_body", "#ece4d6", rough=0.34, spec=0.42)
    m_vend_red = _mat("ep02_vend_red", "#c4453d", rough=0.36, spec=0.38)
    m_vend_glow = _emit("ep02_vend_glow", "#ffd494", strength=1.9)
    m_bin = _mat("ep02_recycle_bin", "#6d7888", rough=0.38, metal=0.68)
    m_mart_sign = _emit("ep02_mart_sign", "#ffe8c2", strength=1.7)
    m_mart_blue = _emit("ep02_mart_blue", "#4b95e0", strength=1.45)
    m_mart_green = _emit("ep02_mart_green", "#43ad7c", strength=1.45)
    m_mart_glass = _clean_glass_mat("ep02_mart_glass", "#b8d2f0")
    m_bus_blue = _mat("ep02_bus_blue", "#2864b4", rough=0.38)
    m_bus_white = _mat("ep02_bus_white", "#edf0f5", rough=0.42)
    m_cocoa_body = _mat("ep02_cocoa_body", "#7d4528", rough=0.26, spec=0.65, metal=0.42)
    m_cocoa_band = _mat("ep02_cocoa_band", "#f7cf79", rough=0.24, spec=0.68, metal=0.58)
    m_cocoa_rim = _mat("ep02_cocoa_rim", "#e2e5eb", rough=0.18, spec=0.88, metal=0.92)

    # ── Ground: sidewalk top STRICTLY at Z = 0.00 (characters stand cleanly at Z=0.0 without sinking/floating!)
    _box("ep02_road", (74.0, 7.6, 0.20), (0.0, -3.8, -0.22), m_road, col, bevel=0.0)
    _box("ep02_sidewalk", (74.0, 5.8, 0.24), (0.0, 2.9, -0.12), m_snow, col, bevel=0.03)
    _box("ep02_curb", (74.0, 0.26, 0.26), (0.0, 0.0, -0.11), m_curb, col, bevel=0.02)
    _box("ep02_far_snow", (74.0, 32.0, 0.20), (0.0, 21.0, -0.10), m_snow_bank, col, bevel=0.0)
    _box("ep02_near_snow", (74.0, 14.0, 0.20), (0.0, -12.0, -0.22), m_snow_bank, col, bevel=0.0)

    for dx in range(-24, 28, 4):
        _sphere(f"ep02_drift_n_{dx}", 0.52, (dx + rng.uniform(-0.4, 0.4), 0.14, -0.10), m_snow, col, scale=(2.8, 0.72, 0.24), segs=10)

    # Distant skyline silhouettes
    for sx in range(-28, 32, 6):
        sh = rng.uniform(7.0, 11.2)
        _box(f"ep02_skyline_{sx}", (rng.uniform(4.8, 7.0), 4.5, sh), (sx + rng.uniform(-1, 1), 27.5, sh * 0.5), m_wall_dark, col, bevel=0.0)

    # ── ZONE 1: Grand Snowy School Gates (pillars 3.3m, iron leaves 2.48m, 3-story school 24x11.8m at y=20.5m)
    gx, gy = -12.0, 3.0
    for side in (-1, 1):
        px = gx + side * 2.85  # 5.7m wide entrance
        _box(f"ep02_gate_pillar_{side}", (0.86, 0.86, 3.30), (px, gy, 1.65), m_brick, col, bevel=0.04)
        _box(f"ep02_gate_cap_{side}", (1.02, 1.02, 0.16), (px, gy, 3.38), m_curb, col, bevel=0.03)
        _box(f"ep02_gate_snow_{side}", (0.98, 0.98, 0.16), (px, gy, 3.52), m_snow, col, bevel=0.05)
        _box(f"ep02_gate_lframe_{side}", (0.34, 0.34, 0.42), (px, gy, 3.80), m_iron, col, bevel=0.02)
        _box(f"ep02_gate_lglow_{side}", (0.24, 0.24, 0.28), (px, gy, 3.80), m_lamp_glow, col, bevel=0.01, shadow=False)
        _point_light(f"ep02_gate_pt_{side}", (px, gy - 0.42, 3.80), "#ffbe68", 68.0, size=0.26, col=col)
        _box(f"ep02_gate_wall_{side}", (7.5, 0.42, 2.25), (px + side * 4.1, gy + 0.10, 1.125), m_brick, col, bevel=0.03)
        _box(f"ep02_gate_wsnow_{side}", (7.5, 0.48, 0.14), (px + side * 4.1, gy + 0.10, 2.30), m_snow, col, bevel=0.05)
        for hx in (1.6, 3.4, 5.2):
            _sphere(f"ep02_hedge_{side}_{hx}", 0.68, (px + side * hx, gy - 0.42, 0.56), m_hedge, col, scale=(1.2, 0.72, 0.80), segs=9)
            _sphere(f"ep02_hsnow_{side}_{hx}", 0.56, (px + side * hx, gy - 0.42, 0.98), m_snow, col, scale=(1.15, 0.68, 0.26), segs=9)
        hinge_x = gx + side * 2.42
        rot_z = side * math.radians(-58)
        leaf_x = hinge_x - side * 0.68
        leaf_y = gy + 1.08
        _box(f"ep02_iron_top_{side}", (2.25, 0.07, 0.08), (leaf_x, leaf_y, 2.48), m_iron, col, rot=(0, 0, rot_z), bevel=0.01)
        _box(f"ep02_iron_mid_{side}", (2.25, 0.07, 0.07), (leaf_x, leaf_y, 1.38), m_iron, col, rot=(0, 0, rot_z), bevel=0.01)
        _box(f"ep02_iron_bot_{side}", (2.25, 0.07, 0.08), (leaf_x, leaf_y, 0.24), m_iron, col, rot=(0, 0, rot_z), bevel=0.01)
        for bi in range(-6, 7):
            off = bi * 0.17
            bx = leaf_x + off * math.cos(rot_z)
            by = leaf_y + off * math.sin(rot_z)
            _cyl(f"ep02_iron_bar_{side}_{bi}", 0.025, 2.45, (bx, by, 1.32), m_iron, col, segs=8)
    _box("ep02_gate_plaque", (0.34, 0.06, 0.82), (gx + 2.85, gy - 0.44, 2.02), m_curb, col, bevel=0.01)

    # Massive 3-story school building at y=20.5m (24m x 11.8m) w/ full facade clock
    sy = 20.5
    _box("ep02_school_bg", (24.0, 8.2, 11.8), (gx, sy, 5.9), m_wall, col, bevel=0.06)
    _box("ep02_school_roof", (24.8, 8.8, 0.50), (gx, sy, 12.0), m_snow, col, bevel=0.08)
    # Full facade clock with dark outer bezel & 12 short hour ticks
    _cyl("ep02_clock_rim", 0.96, 0.18, (gx, sy - 4.15, 9.6), m_iron, col, rot=(math.radians(90), 0, 0), segs=32)
    _cyl("ep02_clock_face", 0.82, 0.22, (gx, sy - 4.17, 9.6), m_clock_face, col, rot=(math.radians(90), 0, 0), segs=32, shadow=False)
    for _hi in range(12):
        _ang = _hi * (math.tau / 12.0)
        _r_t = 0.66 if _hi % 3 == 0 else 0.69
        _t_len = 0.16 if _hi % 3 == 0 else 0.10
        _box(
            f"ep02_clock_tick_{_hi}", (0.044, 0.25, _t_len),
            (gx + math.sin(_ang) * _r_t, sy - 4.19, 9.6 + math.cos(_ang) * _r_t),
            m_iron, col, rot=(0, _ang, 0), bevel=0.0, shadow=False,
        )
    _box("ep02_clock_h", (0.07, 0.26, 0.44), (gx - 0.10, sy - 4.20, 9.75), m_iron, col, rot=(0, math.radians(22), 0), bevel=0.0)
    _box("ep02_clock_m", (0.06, 0.26, 0.60), (gx + 0.18, sy - 4.20, 9.68), m_iron, col, rot=(0, math.radians(-58), 0), bevel=0.0)
    lit_pattern = {(-8.0, 6.2), (0.0, 2.8), (4.0, 6.2), (8.0, 2.8), (-4.0, 9.0)}
    for wx in (-8.0, -4.0, 0.0, 4.0, 8.0):
        for wz in (2.8, 6.2, 9.0):
            if wx == 0.0 and wz == 9.0:
                continue  # keep space for school clock!
            _build_framed_window(
                f"ep02_swin_{wx}_{wz}", gx + wx, sy - 4.12, wz, 2.05, 1.65,
                (wx, wz) in lit_pattern, col, m_win_warm, m_win_dark, m_iron,
            )

    # ── ZONE 2: Wide Snowy Winter City Alley (streetlamps 5.25m, fence 1.75m, pines 7.0-7.9m, big houses)
    lamp_xs = (-6.2, -0.4, 4.2, 7.0)
    for lx in lamp_xs:
        _build_streetlamp(f"ep02_lamp_{lx}", lx, 0.65, 5.25, col, m_pole, m_lamp_glow)
    pole_xs = (-17.5, -5.6, 1.5, 7.6, 15.6)
    for pxi in pole_xs:
        _cyl(f"ep02_upole_{pxi}", 0.095, 7.2, (pxi, 4.15, 3.6), m_pole, col, segs=10, r2=0.07)
        _box(f"ep02_uarm_{pxi}", (0.09, 1.5, 0.10), (pxi, 3.85, 6.65), m_pole, col, bevel=0.01)
    for i in range(len(pole_xs) - 1):
        x0, x1 = pole_xs[i], pole_xs[i + 1]
        for wi, (wy, wz, sag) in enumerate(((3.28, 6.65, 0.60), (3.65, 6.62, 0.68), (4.02, 6.59, 0.55), (3.44, 6.12, 0.72), (3.85, 6.09, 0.62))):
            _build_sagging_wire(f"ep02_wire_{i}_{wi}", (x0, wy, wz), (x1, wy, wz), sag, 0.012, col, m_wire)

    for bx in (-3.1, 2.1):
        _build_bench(f"ep02_bench_{bx}", bx, 2.85, col, m_wood, m_iron, m_snow)
    _box("ep02_alley_fence", (16.5, 0.16, 1.75), (0.0, 4.35, 0.875), m_wood, col, bevel=0.02)
    _box("ep02_alley_fsnow", (16.5, 0.20, 0.11), (0.0, 4.35, 1.78), m_snow, col, bevel=0.03)

    for tx, th in ((-4.8, 7.0), (-1.2, 7.8), (2.8, 7.3), (6.5, 7.9)):
        _build_snowy_pine(f"ep02_pine_{tx}", tx, 5.25 + rng.uniform(-0.2, 0.35), th, rng, col, m_bark, m_pine, m_snow)

    for hi, hx in enumerate((-3.8, 4.0)):
        _box(f"ep02_house_{hx}", (7.4, 5.6, 7.8), (hx, 13.0, 3.9), m_wall, col, bevel=0.04)
        _box(f"ep02_hroof_{hx}", (8.0, 6.2, 0.44), (hx, 13.0, 7.98), m_snow, col, bevel=0.08)
        for wi, wx in enumerate((-1.9, 1.9)):
            for wz in (2.8, 5.5):
                _build_framed_window(
                    f"ep02_hwin_{hx}_{wx}_{wz}", hx + wx, 10.18, wz, 1.40, 1.25,
                    ((hi + wi + int(wz)) % 3 == 0), col, m_win_warm, m_win_dark, m_iron,
                )

    # ── ZONE 3: Large Vending Machine (2.25x1.25m), Bin (0.95m), Bus Stop (2.45m) & Konbini (4.2m tall, doors 2.45m)
    vx, vy = 10.6, 2.85
    _box("ep02_vend_body", (1.25, 0.80, 2.25), (vx, vy, 1.125), m_vend_body, col, bevel=0.03)
    _box("ep02_vend_side_red", (1.28, 0.20, 2.25), (vx, vy - 0.31, 1.125), m_vend_red, col, bevel=0.02)
    _box("ep02_vend_snow", (1.32, 0.86, 0.12), (vx, vy, 2.30), m_snow, col, bevel=0.04)
    _box("ep02_vend_panel", (1.02, 0.08, 1.12), (vx, vy - 0.39, 1.54), m_vend_glow, col, bevel=0.01, shadow=False)
    for rz, row_col in ((1.84, "#cf5a48"), (1.52, "#7c472c"), (1.20, "#4c8bc7")):
        _mc = _mat(f"ep02_vcan_{rz}", row_col, rough=0.35, metal=0.4)
        for cx in (-0.36, -0.18, 0.0, 0.18, 0.36):
            _cyl(f"ep02_vd_{rz}_{cx}", 0.040, 0.145, (vx + cx, vy - 0.42, rz), _mc, col, segs=10, shadow=False)
    _box("ep02_vend_glass", (1.04, 0.018, 1.14), (vx, vy - 0.45, 1.54), m_mart_glass, col, bevel=0.0, shadow=False)
    _box("ep02_vend_slot", (0.82, 0.09, 0.30), (vx, vy - 0.40, 0.48), m_iron, col, bevel=0.015)

    # Metal recycling bin (0.95m)
    _box("ep02_bin", (0.48, 0.48, 0.95), (vx - 0.98, vy - 0.05, 0.475), m_bin, col, bevel=0.02)
    _box("ep02_bin_slot", (0.34, 0.06, 0.14), (vx - 0.98, vy - 0.29, 0.72), m_iron, col, bevel=0.008)
    _box("ep02_bin_snow", (0.50, 0.50, 0.06), (vx - 0.98, vy - 0.05, 0.97), m_snow, col, bevel=0.02)

    # Japanese bus stop sign (2.45m)
    _build_bus_stop("ep02_bus_stop", 8.85, 1.15, col, m_pole, m_bus_blue, m_bus_white, m_snow)
    _area_light("ep02_vend_spill", (vx, vy - 0.70, 1.55), (math.radians(-82), 0.0, 0.0), "#ffc97e", 48.0, sx=1.1, sy=1.3, col=col)

    # Mini-market / Konbini (4.2m tall, doors 2.45m, glowing awning starts at Z=3.05m!)
    mx, my = 14.8, 4.9
    _box("ep02_mart_shell", (7.2, 4.6, 4.2), (mx, my + 2.0, 2.1), m_wall, col, bevel=0.04)
    _box("ep02_mart_roof_snow", (7.5, 4.9, 0.18), (mx, my + 2.0, 4.27), m_snow, col, bevel=0.05)
    _box("ep02_mart_awning", (7.4, 0.95, 0.68), (mx, my - 0.58, 3.39), m_mart_sign, col, bevel=0.03, shadow=False)
    _box("ep02_mart_stripe_b", (7.42, 0.98, 0.12), (mx, my - 0.58, 3.66), m_mart_blue, col, bevel=0.01, shadow=False)
    _box("ep02_mart_stripe_g", (7.42, 0.98, 0.12), (mx, my - 0.58, 3.10), m_mart_green, col, bevel=0.01, shadow=False)
    _box("ep02_mart_asnow", (7.46, 1.00, 0.10), (mx, my - 0.58, 3.78), m_snow, col, bevel=0.03)
    _box("ep02_mart_back", (6.4, 0.18, 2.45), (mx, my + 0.12, 1.225), m_win_warm, col, bevel=0.0, shadow=False)
    for shx in (-1.9, 0.0, 1.9):
        _box(f"ep02_shelf_{shx}", (1.3, 0.30, 1.45), (mx + shx, my - 0.04, 0.725), m_wall_dark, col, bevel=0.01)
    _box("ep02_mart_glass", (6.6, 0.03, 2.45), (mx, my - 0.28, 1.225), m_mart_glass, col, bevel=0.0, shadow=False)
    for sx in (-3.3, -1.1, 1.1, 3.3):
        _box(f"ep02_mart_mullion_{sx}", (0.09, 0.12, 2.52), (mx + sx, my - 0.30, 1.26), m_iron, col, bevel=0.01)
    _area_light("ep02_mart_spill", (mx - 1.0, my - 1.0, 2.05), (math.radians(-78), 0.0, math.radians(-16)), "#ffdfaa", 66.0, sx=3.4, sy=1.6, col=col)

    # ── 2 coffee-gold Hot Cocoa Cans (H=0.135m, D=0.075m)
    _build_cocoa_can("ep02_cocoa_a", (vx - 0.25, vy - 1.2, 1.05), col, m_cocoa_body, m_cocoa_band, m_cocoa_rim)
    _build_cocoa_can("ep02_cocoa_b", (vx + 0.25, vy - 1.2, 1.05), col, m_cocoa_body, m_cocoa_band, m_cocoa_rim)

    # ── 3 depth layers of tiny round snowflakes
    m_flake = _emit("ep02_snow_flake", "#eef5ff", strength=1.55)
    flake_me = bpy.data.meshes.new("ep02_flake_me")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.012)
    bm.to_mesh(flake_me)
    bm.free()
    for p in flake_me.polygons:
        p.use_smooth = True
    flake_me.materials.append(m_flake)
    for layer_name, y_rng, cnt, sc_rng in (
        ("far", (3.8, 11.5), 180, (0.65, 1.1)),
        ("mid", (0.2, 3.6), 160, (0.55, 0.95)),
        ("near", (-4.4, -1.2), 90, (0.75, 1.35)),
    ):
        for i in range(cnt):
            fx = rng.uniform(-18.0, 20.0)
            fy = rng.uniform(*y_rng)
            fz = rng.uniform(0.35, 6.8)
            if abs(fy - 0.85) < 0.65 and 1.15 < fz < 1.65:
                fz += 0.9
            ob = bpy.data.objects.new(f"ep02_snow_{layer_name}_{i}", flake_me)
            col.objects.link(ob)
            ob.location = (fx, fy, fz)
            sc = rng.uniform(*sc_rng)
            ob.scale = (sc, sc, sc)
            ob.visible_shadow = False

    print("[ENV] Built 1.35x-scaled ep02_winter_street (sidewalk Z=0.00, gates 3.3m, school 24x11.8m, vend 2.25m, konbini 4.2m)", flush=True)
