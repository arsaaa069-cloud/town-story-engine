"""Reusable environment builders (`bounce/render/env_kit.py`) for Town Story Engine.

Modular stylized Roblox neighborhood generators (houses, cobblestone streets,
picket fences, streetlamps, multi-layered stylized trees/bushes, atmospheric sky):
  - Zero smooth primitive single-sphere trees
  - Never blown-out white sky: LightPath separates visible gradient+cloud skybox from ambient bounce
  - All materials use matte fabrics/stone/wood (Roughness 0.72-0.90) with clean bevels
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Vector

from sets import _link, _noise_mat, emit_mat, mat


def srgb_lin(hex_col):
    h = hex_col.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in vals)


def matte_mat(name, color, rough=0.84, spec=0.10):
    m = mat(name, color, rough)
    try:
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Specular IOR Level"].default_value = float(spec)
    except Exception:
        pass
    return m


def cyl(name, loc, radius, height, material, segs=12, rot=(0.0, 0.0, 0.0)):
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
    ob.rotation_euler = tuple(math.radians(a) for a in rot)
    return ob


def bevel_box(name, loc, size, material, rot=(0.0, 0.0, 0.0), bevel=0.05, parent=None):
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
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = tuple(math.radians(a) for a in rot)
    return ob


def point_light(name, loc, energy, color, radius=0.65, shadow=False):
    ld = bpy.data.lights.new(name, type="POINT")
    ld.energy = float(energy)
    ld.color = srgb_lin(color)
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
    ld.color = srgb_lin(color)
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


def cobble_mat(name, stone_c1="#cfc4b4", stone_c2="#b5a795", grout_c="#7a7066", scale=0.45, rough=0.80, bump=0.22):
    """Stylized procedural cobblestone/paver shader (Voronoi distance-to-edge + gentle stone variation)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links.new
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = float(rough)
    try:
        bsdf.inputs["Specular IOR Level"].default_value = 0.14
    except Exception:
        pass

    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = float(scale)
    vor.inputs["Randomness"].default_value = 0.85
    L(tc.outputs["Object"], vor.inputs["Vector"])

    vor_c = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_c.feature = "F1"
    vor_c.inputs["Scale"].default_value = float(scale)
    vor_c.inputs["Randomness"].default_value = 0.85
    L(tc.outputs["Object"], vor_c.inputs["Vector"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    L(vor_c.outputs["Color"], sep.inputs[0])

    stone_ramp = nt.nodes.new("ShaderNodeValToRGB")
    stone_ramp.color_ramp.elements[0].position = 0.2
    stone_ramp.color_ramp.elements[0].color = (*srgb_lin(stone_c1), 1.0)
    stone_ramp.color_ramp.elements[1].position = 0.8
    stone_ramp.color_ramp.elements[1].color = (*srgb_lin(stone_c2), 1.0)
    L(sep.outputs[0], stone_ramp.inputs[0])

    grout_ramp = nt.nodes.new("ShaderNodeValToRGB")
    grout_ramp.color_ramp.elements[0].position = 0.035
    grout_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    grout_ramp.color_ramp.elements[1].position = 0.095
    grout_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    L(vor.outputs["Distance"], grout_ramp.inputs[0])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L(grout_ramp.outputs[0], mix.inputs[0])
    mix.inputs[6].default_value = (*srgb_lin(grout_c), 1.0)
    L(stone_ramp.outputs[0], mix.inputs[7])
    L(mix.outputs[2], bsdf.inputs["Base Color"])

    if bump > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = float(bump)
        bp.inputs["Distance"].default_value = 0.04
        L(grout_ramp.outputs[0], bp.inputs["Height"])
        L(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def build_atmospheric_sky(preset="yu_day"):
    """Rich gradient + soft cloud skybox separated from ambient bounce via LightPath (never blown-out white)."""
    presets = {
        "yu_day": {
            "sky": [(0.0, "#cbe6fa"), (0.07, "#8fcbf7"), (0.28, "#4795eb"), (0.78, "#2265d6")],
            "clouds": [(0.48, "#c2d4ea"), (0.72, "#ffffff")],
            "cloud_cov": (0.46, 0.62),
            "cloud_amt": 0.90,
            "cam_str": 1.0,
            "amb_col": "#8baee0",
            "amb_str": 0.62,
        },
        "yu_sunset": {
            "sky": [(0.0, "#ffd49c"), (0.08, "#f7a278"), (0.28, "#c46d96"), (0.75, "#424a8f")],
            "clouds": [(0.48, "#d9909d"), (0.74, "#ffe2ba")],
            "cloud_cov": (0.46, 0.63),
            "cloud_amt": 0.88,
            "cam_str": 1.0,
            "amb_col": "#b48ec2",
            "amb_str": 0.56,
        },
        "yu_rain": {
            "sky": [(0.0, "#cad6e4"), (0.08, "#9db1ca"), (0.32, "#6c84a6"), (0.80, "#465b7d")],
            "clouds": [(0.42, "#73869f"), (0.70, "#b8c7d9")],
            "cloud_cov": (0.36, 0.58),
            "cloud_amt": 0.92,
            "cam_str": 0.96,
            "amb_col": "#7f96bd",
            "amb_str": 0.58,
        },
        "yu_overcast": {
            "sky": [(0.0, "#cad6e4"), (0.08, "#9db1ca"), (0.32, "#6c84a6"), (0.80, "#465b7d")],
            "clouds": [(0.42, "#73869f"), (0.70, "#b8c7d9")],
            "cloud_cov": (0.36, 0.58),
            "cloud_amt": 0.92,
            "cam_str": 0.96,
            "amb_col": "#7f96bd",
            "amb_str": 0.58,
        },
        "yu_cafe": {
            "sky": [(0.0, "#e2edf7"), (0.12, "#a5cef4"), (0.40, "#5ca2eb"), (0.85, "#2f74d8")],
            "clouds": [(0.48, "#ccdcf0"), (0.74, "#ffffff")],
            "cloud_cov": (0.48, 0.64),
            "cloud_amt": 0.85,
            "cam_str": 1.0,
            "amb_col": "#d8c4ae",
            "amb_str": 0.54,
        },
        "yu_night": {
            "sky": [(0.0, "#1d3154"), (0.08, "#122240"), (0.34, "#091429"), (0.85, "#040914")],
            "clouds": [(0.46, "#1f355c"), (0.74, "#3b5687")],
            "cloud_cov": (0.44, 0.64),
            "cloud_amt": 0.65,
            "cam_str": 0.95,
            "amb_col": "#4462a8",
            "amb_str": 0.45,
        },
    }
    cfg = presets.get(str(preset), presets["yu_day"])

    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("yu_world")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    L = nt.links.new

    tc = nt.nodes.new("ShaderNodeTexCoord")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    L(tc.outputs["Generated"], nrm.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(nrm.outputs[0], sep.inputs[0])
    z = sep.outputs["Z"]

    def _m(op, a, b=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = float(x)
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    def _ramp(fac, stops):
        r = nt.nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (pos, col) in zip(els, stops):
            e.position = float(pos)
            e.color = (*srgb_lin(col), 1.0)
        L(fac, r.inputs[0])
        return r.outputs[0]

    def _mixc(fac, a, b):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = "MIX"
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = float(fac)
        else:
            L(fac, n.inputs[0])
        if isinstance(a, tuple):
            n.inputs[6].default_value = a
        else:
            L(a, n.inputs[6])
        if isinstance(b, tuple):
            n.inputs[7].default_value = b
        else:
            L(b, n.inputs[7])
        return n.outputs[2]

    sky_col = _ramp(z, cfg["sky"])

    # Dome UV projection for fluffy procedural clouds
    zc = _m("MAXIMUM", _m("ADD", z, 0.14), 0.03)
    px = _m("DIVIDE", sep.outputs["X"], zc)
    py = _m("DIVIDE", sep.outputs["Y"], zc)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    L(px, comb.inputs["X"])
    L(py, comb.inputs["Y"])

    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.noise_dimensions = "3D"
    nz.inputs["Scale"].default_value = 0.72
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.56
    L(comb.outputs[0], nz.inputs["Vector"])

    cov = _ramp(nz.outputs["Fac"], [(cfg["cloud_cov"][0], "#000000"), (cfg["cloud_cov"][1], "#ffffff")])
    cs = nt.nodes.new("ShaderNodeSeparateColor")
    L(cov, cs.inputs[0])
    fade = _m("MINIMUM", _m("MAXIMUM", _m("MULTIPLY", _m("SUBTRACT", z, 0.01), 7.5), 0.0), 1.0)
    cloud_fac = _m("MULTIPLY", _m("MULTIPLY", cs.outputs[0], fade), cfg["cloud_amt"])
    cloud_col = _ramp(nz.outputs["Fac"], cfg["clouds"])
    final_sky = _mixc(cloud_fac, sky_col, cloud_col)

    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Strength"].default_value = float(cfg["cam_str"])
    L(final_sky, cam_bg.inputs["Color"])

    amb_bg = nt.nodes.new("ShaderNodeBackground")
    amb_bg.inputs["Color"].default_value = (*srgb_lin(cfg["amb_col"]), 1.0)
    amb_bg.inputs["Strength"].default_value = float(cfg["amb_str"])

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    L(lp.outputs["Is Camera Ray"], mix_sh.inputs[0])
    L(amb_bg.outputs[0], mix_sh.inputs[1])
    L(cam_bg.outputs[0], mix_sh.inputs[2])

    out = nt.nodes.new("ShaderNodeOutputWorld")
    L(mix_sh.outputs[0], out.inputs["Surface"])
    return w


def build_layered_tree(name, loc, h=11.0, r=3.1, leaf_col="#7ac254", leaf_col2=None, seed=1):
    """Multi-layered stylized Roblox tree with trunk branches + clustered layered canopy (never a single ball)."""
    rng = random.Random(seed)
    bark = matte_mat(name + "_bk", "#7b5338", 0.90)
    c2 = leaf_col2 or leaf_col
    fol1 = matte_mat(name + "_fl1", leaf_col, 0.85)
    fol2 = matte_mat(name + "_fl2", c2, 0.85)
    x, y, z = loc
    th = h * 0.48
    cyl(name + "_tr", (x, y, z + th * 0.5), max(0.30, r * 0.13), th, bark, segs=8)
    # Visible side branches reaching into upper foliage
    for bi, (bx, by, bz, rz, ry) in enumerate((
        (-r * 0.24, 0.08, th * 0.82, 28, -20),
        (r * 0.24, -0.06, th * 0.86, -24, 18),
    )):
        cyl(f"{name}_br{bi}", (x + bx, y + by, z + bz), max(0.14, r * 0.06), r * 0.72, bark, segs=7, rot=(rz, ry, 0.0))

    # Multi-tiered puffy stylized crown (5-6 overlapping organic lobes + top crown)
    puffs = [
        (0.0, 0.0, h * 0.62, r * 0.78, fol1),
        (-r * 0.46, r * 0.16, h * 0.56, r * 0.60, fol2),
        (r * 0.48, -r * 0.12, h * 0.58, r * 0.58, fol1),
        (0.06, -r * 0.42, h * 0.60, r * 0.55, fol2),
        (-0.08, r * 0.40, h * 0.61, r * 0.56, fol1),
        (0.0, 0.0, h * 0.80, r * 0.62, fol2),
        (-r * 0.26, -0.10, h * 0.74, r * 0.46, fol1),
    ]
    for k, (ox, oy, oz, pr, mat_f) in enumerate(puffs):
        me = bpy.data.meshes.new(f"{name}_p{k}")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=pr * rng.uniform(0.92, 1.08))
        bmesh.ops.scale(bm, vec=(1.08, 0.98, 0.74), verts=bm.verts)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=pr * 0.08, segments=1, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(mat_f)
        ob = _link(bpy.data.objects.new(f"{name}_p{k}", me))
        ob.location = (x + ox, y + oy, z + oz)


def build_bush_cluster(name, loc, scale=1.0, col="#6eb84c", flowers="#ffd24d", seed=1):
    """Low stylized garden bush with optional tiny flower pops."""
    rng = random.Random(seed)
    fol = matte_mat(name + "_f", col, 0.86)
    x, y, z = loc
    for k, (ox, oy, r) in enumerate(((0.0, 0.0, 0.92), (-0.72, 0.14, 0.70), (0.70, -0.10, 0.68))):
        me = bpy.data.meshes.new(f"{name}_b{k}")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r * scale)
        bmesh.ops.scale(bm, vec=(1.1, 0.95, 0.72), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(fol)
        ob = _link(bpy.data.objects.new(f"{name}_b{k}", me))
        ob.location = (x + ox * scale, y + oy * scale, z + 0.42 * scale)
    if flowers:
        fl_m = matte_mat(name + "_fl", flowers, 0.78)
        for fi in range(4):
            fx = x + rng.uniform(-0.85, 0.85) * scale
            fy = y + rng.uniform(-0.55, 0.55) * scale
            fz = z + rng.uniform(0.68, 0.96) * scale
            bevel_box(f"{name}_fl_{fi}", (fx, fy, fz), (0.22 * scale, 0.22 * scale, 0.16 * scale), fl_m, bevel=0.05)


def build_streetlamp(name, loc, h=9.2, color="#ffd894", energy=320.0):
    x, y, z = loc
    iron = matte_mat(name + "_iron", "#2e3540", 0.55, spec=0.22)
    bulb = emit_mat(name + "_bulb", color, 4.5 if energy > 0 else 1.1)
    cyl(name + "_base", (x, y, z + 0.45), 0.34, 0.9, iron, segs=10)
    cyl(name + "_pole", (x, y, z + h * 0.5), 0.13, h, iron, segs=10)
    bevel_box(name + "_arm", (x + 0.65, y, z + h - 0.15), (1.45, 0.14, 0.16), iron, bevel=0.03)
    bevel_box(name + "_hood", (x + 1.25, y, z + h - 0.35), (0.84, 0.62, 0.24), iron, bevel=0.04)
    bevel_box(name + "_lens", (x + 1.25, y, z + h - 0.50), (0.58, 0.42, 0.12), bulb, bevel=0.02)
    if energy > 0:
        spot_light(name + "_spot", (x + 1.25, y, z + h - 0.62), (x + 1.25, y, 0.0), energy, color, cone_deg=74.0, blend=0.68, radius=0.6, shadow=False)


def build_picket_fence(name, p0, p1, h=1.85, spacing=1.15, col="#f3efe6"):
    """Beveled white/wood picket fence between p0=(x0,y0) and p1=(x1,y1)."""
    fm = matte_mat(name + "_m", col, 0.80)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = max(0.2, math.hypot(dx, dy))
    yaw = math.degrees(math.atan2(dy, dx))
    cx, cy = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
    for rz in (h * 0.28, h * 0.72):
        bevel_box(f"{name}_rail_{rz:.2f}", (cx, cy, rz), (length, 0.10, 0.16), fm, rot=(0, 0, yaw), bevel=0.02)
    n_p = max(2, int(round(length / spacing)) + 1)
    for k in range(n_p):
        u = k / max(1, n_p - 1)
        px = p0[0] + dx * u
        py = p0[1] + dy * u
        is_post = (k == 0 or k == n_p - 1 or k % 4 == 0)
        w = 0.26 if is_post else 0.18
        ph = h + (0.24 if is_post else 0.0)
        bevel_box(f"{name}_p_{k}", (px, py, ph * 0.5), (w, 0.14, ph), fm, rot=(0, 0, yaw), bevel=0.03)


def build_cozy_house(
    name,
    loc,
    yaw=0.0,
    width=11.0,
    depth=7.4,
    wall_h=8.4,
    wall_col="#e9b5a8",
    roof_col="#b85446",
    trim_col="#f4f0e8",
    door_col="#6d4336",
    lit_strength=1.4,
    has_porch=False,
    with_hinged_door=False,
):
    """Detailed stylized Roblox cottage/house with gable roof, chimney, flower-box windows, and door."""
    root = _link(bpy.data.objects.new(name + "_root", None))
    root.location = loc
    root.rotation_euler = (0.0, 0.0, math.radians(yaw))

    siding = matte_mat(name + "_sid", wall_col, 0.84)
    roof_m = matte_mat(name + "_roof", roof_col, 0.82)
    trim = matte_mat(name + "_trim", trim_col, 0.80)
    door_m = matte_mat(name + "_door", door_col, 0.78)
    win_g = emit_mat(name + "_win", "#ffe2a6", float(lit_strength))
    box_m = matte_mat(name + "_fbox", "#a8543a", 0.84)
    fl_leaf = matte_mat(name + "_flf", "#5fa845", 0.84)
    fl_blm = matte_mat(name + "_fbl", "#ff746c", 0.76)

    # Main wall body + horizontal trim skirt
    bevel_box(name + "_body", (0.0, 0.0, wall_h * 0.5), (width, depth, wall_h), siding, bevel=0.08, parent=root)
    bevel_box(name + "_base", (0.0, 0.0, 0.35), (width + 0.3, depth + 0.3, 0.70), trim, bevel=0.04, parent=root)

    # Gable triangle prisms (front & back +Y / -Y walls or ridge along X)
    gable_h = width * 0.34
    me_g = bpy.data.meshes.new(name + "_gable")
    hw, hd = width * 0.5, depth * 0.5
    gv = [
        (-hw, -hd, wall_h), (hw, -hd, wall_h), (0.0, -hd, wall_h + gable_h),
        (-hw, hd, wall_h), (hw, hd, wall_h), (0.0, hd, wall_h + gable_h),
    ]
    gf = [(0, 1, 2), (3, 5, 4), (0, 2, 5, 3), (1, 4, 5, 2)]
    me_g.from_pydata(gv, [], gf)
    me_g.materials.append(siding)
    gob = _link(bpy.data.objects.new(name + "_gable", me_g))
    gob.parent = root

    # Two pitched roof slopes w/ clean overhang + ridge cap + chimney
    pitch = math.atan2(gable_h, hw)
    slope_len = math.hypot(hw + 0.75, gable_h + 0.45)
    for sgn in (-1.0, 1.0):
        cx = sgn * (hw * 0.5 + 0.25)
        cz = wall_h + gable_h * 0.5 + 0.16
        bevel_box(f"{name}_rf_{int(sgn)}", (cx, 0.0, cz), (slope_len, depth + 1.4, 0.55), roof_m, rot=(0.0, sgn * math.degrees(pitch), 0.0), bevel=0.06, parent=root)
    bevel_box(name + "_ridge", (0.0, 0.0, wall_h + gable_h + 0.36), (0.55, depth + 1.45, 0.42), trim, bevel=0.04, parent=root)
    bevel_box(name + "_chim", (hw * 0.48, -hd * 0.35, wall_h + gable_h * 0.85), (1.3, 1.3, 2.8), roof_m, bevel=0.05, parent=root)

    # Front facade (+Y side): framed 2x2 windows with mullions + flower boxes
    fy = hd + 0.04
    win_xs = [-width * 0.31, width * 0.31]
    win_zs = [3.65, 6.55] if wall_h >= 7.8 else [3.45]
    for wx in win_xs:
        for wz in win_zs:
            bevel_box(f"{name}_wf_{wx:.1f}_{wz:.1f}", (wx, fy, wz), (2.25, 0.22, 2.35), trim, bevel=0.03, parent=root)
            bevel_box(f"{name}_wg_{wx:.1f}_{wz:.1f}", (wx, fy + 0.08, wz), (1.82, 0.08, 1.92), win_g, bevel=0.01, parent=root)
            bevel_box(f"{name}_wmv_{wx:.1f}_{wz:.1f}", (wx, fy + 0.12, wz), (0.14, 0.06, 1.92), trim, bevel=0.01, parent=root)
            bevel_box(f"{name}_wmh_{wx:.1f}_{wz:.1f}", (wx, fy + 0.12, wz), (1.82, 0.06, 0.14), trim, bevel=0.01, parent=root)
            if wz < 4.5:
                bevel_box(f"{name}_fb_{wx:.1f}", (wx, fy + 0.32, wz - 1.32), (2.15, 0.56, 0.42), box_m, bevel=0.03, parent=root)
                bevel_box(f"{name}_fblf_{wx:.1f}", (wx, fy + 0.32, wz - 1.04), (1.85, 0.40, 0.24), fl_leaf, bevel=0.05, parent=root)
                bevel_box(f"{name}_fbfl_{wx:.1f}", (wx, fy + 0.34, wz - 0.88), (1.45, 0.26, 0.16), fl_blm, bevel=0.04, parent=root)

    # Front Door (optionally hinged for Maya's house!)
    bevel_box(name + "_dfr", (0.0, fy, 3.0), (2.85, 0.24, 5.15), trim, bevel=0.04, parent=root)
    if with_hinged_door:
        door_gl = emit_mat(name + "_dgl", "#ffdfa0", 1.8)
        bevel_box(name + "_dgl", (0.0, fy - 0.02, 2.95), (2.35, 0.08, 4.65), door_gl, bevel=0.02, parent=root)
        dh = _link(bpy.data.objects.new("yu_door_hinge", None))
        dh.parent = root
        dh.location = (-1.18, fy + 0.10, 0.68)
        dh["base_yaw"] = 0.0
        bevel_box(name + "_door_leaf", (1.18, 0.0, 2.32), (2.36, 0.16, 4.64), door_m, bevel=0.04, parent=dh)
    else:
        bevel_box(name + "_door_leaf", (0.0, fy + 0.10, 2.95), (2.32, 0.16, 4.65), door_m, bevel=0.04, parent=root)

    if has_porch:
        porch_w = matte_mat(name + "_pw", "#9e7556", 0.84)
        eave_z = max(8.35, wall_h - 1.45)
        col_h = eave_z - 0.72
        bevel_box(name + "_deck", (0.0, hd + 1.85, 0.36), (width * 0.92, 3.8, 0.72), porch_w, bevel=0.04, parent=root)
        bevel_box(name + "_step", (0.0, hd + 4.05, 0.18), (4.6, 0.75, 0.36), porch_w, bevel=0.03, parent=root)
        bevel_box(name + "_eave", (0.0, hd + 1.95, eave_z), (width * 0.98, 4.1, 0.38), roof_m, rot=(8.0, 0.0, 0.0), bevel=0.05, parent=root)
        for px in (-width * 0.43, width * 0.43):
            bevel_box(f"{name}_col_{px:.1f}", (px, hd + 3.35, 0.72 + col_h * 0.5), (0.34, 0.34, col_h), trim, bevel=0.04, parent=root)
        bevel_box(name + "_rail_l", (-width * 0.33, hd + 3.35, 1.95), (width * 0.20, 0.16, 0.14), trim, bevel=0.02, parent=root)
        bevel_box(name + "_rail_r", (width * 0.33, hd + 3.35, 1.95), (width * 0.20, 0.16, 0.14), trim, bevel=0.02, parent=root)
    else:
        bevel_box(name + "_step", (0.0, fy + 0.65, 0.20), (3.4, 1.1, 0.40), trim, bevel=0.04, parent=root)

    return root


def build_rain_streaks(name, center=(0.0, 0.0, 6.0), span=(26.0, 22.0, 12.0), n=120, seed=42):
    """Delicate thin slanted rain streaks readable over overcast skies."""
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


def keep_noise_helper():
    return _noise_mat
