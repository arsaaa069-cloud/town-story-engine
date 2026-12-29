"""Reusable environment builders (`bounce/render/env_kit.py`) for Town Story Engine.

Modular stylized Roblox / anime-romance neighborhood kit (SyphoDev-inspired):
  - PlacementRegistry: validates zero-floating, road-clear, and camera-sightline-safe placement
  - Facade modules: recessed glowing windows w/ curtains & flower boxes, balconies, A/C units,
    drainpipes, striped shop awnings, framed neon signs, multi-story townhouses & cottages
  - Street modules: procedural wet-puddle asphalt, curbed tiled sidewalks, crosswalks, utility
    poles w/ sagging catenary powerlines, streetlamps w/ soft volumetric halo, benches, trash
    bins, drink vending machines, guardrails, bollards, and road signs
  - Nature & Horizon modules: multi-layered stylized lush & sakura trees, planter boxes, bushes,
    and distant skyline + rolling hills horizon backdrop (zero naked flat plane horizon)
  - Anime atmospheric sky + warm-vs-cool lighting separation
"""
import math
import random

try:
    import bmesh
    import bpy
    from mathutils import Euler, Matrix, Vector
    from sets import _link, _noise_mat, emit_mat, mat
    _HAS_BLENDER = True
except ImportError:  # Allow pure-Python unit tests for PlacementRegistry & geometry helpers
    bmesh = bpy = Euler = Matrix = Vector = None
    _link = _noise_mat = emit_mat = mat = None
    _HAS_BLENDER = False


def srgb_lin(hex_col):
    h = hex_col.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in vals)


def _xform_point(origin, yaw_deg, local_pos):
    ox, oy, oz = origin
    lx, ly, lz = local_pos
    yr = math.radians(float(yaw_deg))
    c, s = math.cos(yr), math.sin(yr)
    return (ox + lx * c - ly * s, oy + lx * s + ly * c, oz + lz)


def _xform_rot(yaw_deg, local_rot=(0.0, 0.0, 0.0)):
    return (float(local_rot[0]), float(local_rot[1]), float(local_rot[2]) + float(yaw_deg))


def _dist_point_to_seg_2d(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    den = vx * vx + vy * vy
    if den < 1e-8:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / den))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


class PlacementRegistry:
    """Automatic spatial & sightline guard preventing floating props, road intrusions, and camera blockages."""

    def __init__(self, ground_z=0.0):
        self.ground_z = float(ground_z)
        self.road_boxes = []
        self.actor_zones = []
        self.camera_corridors = []
        self.placed_boxes = []
        self.report = {"placed": [], "adjusted": [], "rejected": []}

    def add_road_zone(self, x0, y0, x1, y1):
        self.road_boxes.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def add_actor_zone(self, x, y, radius=1.8):
        self.actor_zones.append((float(x), float(y), float(radius)))

    def add_camera_corridor(self, cam_pos, target_pos, radius=1.6):
        self.camera_corridors.append((tuple(float(v) for v in cam_pos), tuple(float(v) for v in target_pos), float(radius)))

    def load_plan_corridors(self, plan_path, set_name="yu_street"):
        import json
        import os
        if not plan_path or not os.path.isfile(plan_path):
            return
        plan = json.load(open(plan_path, encoding="utf-8"))
        for b in plan.get("beats") or []:
            if b.get("set") != set_name:
                continue
            d = b.get("dir") or {}
            for _an, aspec in (d.get("actors") or {}).items():
                loc = aspec.get("loc") or aspec.get("p0")
                if loc:
                    self.add_actor_zone(loc[0], loc[1], radius=1.85)
            for c in (d.get("cams") or []):
                if c.get("pos") and c.get("target"):
                    self.add_camera_corridor(c["pos"], c["target"], radius=1.55)
                if c.get("pos2") and c.get("target2"):
                    self.add_camera_corridor(c["pos2"], c["target2"], radius=1.55)

    def check(self, name, x, y, z, half_x=0.5, half_y=0.5, height=2.0, ground_z=None, allow_elevated=False, check_sightlines=True):
        gz = self.ground_z if ground_z is None else float(ground_z)
        reasons = []
        if (not allow_elevated) and abs(float(z) - gz) > 0.08:
            reasons.append(f"floating(z={z:.2f}!=ground={gz:.2f})")
        for rx0, ry0, rx1, ry1 in self.road_boxes:
            if (x + half_x > rx0) and (x - half_x < rx1) and (y + half_y > ry0) and (y - half_y < ry1):
                reasons.append("road_overlap")
                break
        for ax, ay, ar in self.actor_zones:
            if math.hypot(x - ax, y - ay) < (ar + max(half_x, half_y)):
                reasons.append("actor_overlap")
                break
        if check_sightlines:
            prop_r = max(half_x, half_y)
            for cpos, tpos, cr in self.camera_corridors:
                # Only block if prop reaches up into the camera-to-target ray elevation
                d_seg = _dist_point_to_seg_2d(x, y, cpos[0], cpos[1], tpos[0], tpos[1])
                if d_seg < (cr + prop_r):
                    dx, dy = tpos[0] - cpos[0], tpos[1] - cpos[1]
                    den = dx * dx + dy * dy
                    u = max(0.0, min(1.0, ((x - cpos[0]) * dx + (y - cpos[1]) * dy) / max(1e-6, den)))
                    ray_z = cpos[2] + u * (tpos[2] - cpos[2])
                    # Keep below-frame props (low planters/curbs) safe; block tall props intersecting sightline
                    if (z + height) >= (ray_z - 1.9) and (z <= ray_z + 2.2) and 0.02 < u < 0.96:
                        reasons.append("camera_corridor")
                        break
        for px0, py0, px1, py1, _pn in self.placed_boxes:
            if (x + half_x > px0) and (x - half_x < px1) and (y + half_y > py0) and (y - half_y < py1):
                reasons.append("prop_overlap")
                break
        return (len(reasons) == 0), reasons

    def place(self, name, x, y, z=None, half_x=0.5, half_y=0.5, height=2.0, ground_z=None, allow_elevated=False, check_sightlines=True):
        gz = self.ground_z if ground_z is None else float(ground_z)
        zf = gz if z is None else float(z)
        if not allow_elevated:
            zf = gz  # snap firmly onto ground surface
        ok, reasons = self.check(name, x, y, zf, half_x, half_y, height, ground_z=gz, allow_elevated=allow_elevated, check_sightlines=check_sightlines)
        if ok:
            self.placed_boxes.append((x - half_x, y - half_y, x + half_x, y + half_y, name))
            self.report["placed"].append(name)
            return True, (x, y, zf)
        # Try clean lateral/depth nudge before rejecting
        for dx, dy in ((0.0, -1.2), (1.4, 0.0), (-1.4, 0.0), (0.0, -2.4), (2.6, -0.8), (-2.6, -0.8)):
            nx, ny = x + dx, y + dy
            ok2, _ = self.check(name, nx, ny, zf, half_x, half_y, height, ground_z=gz, allow_elevated=allow_elevated, check_sightlines=check_sightlines)
            if ok2:
                self.placed_boxes.append((nx - half_x, ny - half_y, nx + half_x, ny + half_y, name))
                self.report["adjusted"].append((name, (x, y), (nx, ny), reasons))
                return True, (nx, ny, zf)
        self.report["rejected"].append((name, reasons))
        return False, None


def matte_mat(name, color, rough=0.84, spec=0.10):
    m = mat(name, color, rough)
    try:
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Specular IOR Level"].default_value = float(spec)
    except Exception:
        pass
    return m


def neon_glow_mat(name, color, strength=3.6):
    return emit_mat(name, color, float(strength))


def cyl(name, loc, radius, height, material, segs=12, rot=(0.0, 0.0, 0.0), parent=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=int(segs), radius1=float(radius), radius2=float(radius), depth=float(height))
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
        bsdf.inputs["Specular IOR Level"].default_value = 0.16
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


def puddle_asphalt_mat(
    name,
    dry_c1="#464e5c",
    dry_c2="#353c48",
    wet_c="#1e242e",
    puddle_amount=0.40,
    rough_dry=0.72,
    rough_wet=0.05,
    scale=0.22,
):
    """Realistic stylized asphalt with smooth low-roughness puddles reflecting lamps and glowing windows."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links.new
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    try:
        bsdf.inputs["Specular IOR Level"].default_value = 0.65 if puddle_amount > 0.05 else 0.22
    except Exception:
        pass

    tc = nt.nodes.new("ShaderNodeTexCoord")
    grain = nt.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 2.8
    grain.inputs["Detail"].default_value = 6.0
    grain.inputs["Roughness"].default_value = 0.65
    L(tc.outputs["Object"], grain.inputs["Vector"])

    dry_ramp = nt.nodes.new("ShaderNodeValToRGB")
    dry_ramp.color_ramp.elements[0].position = 0.30
    dry_ramp.color_ramp.elements[0].color = (*srgb_lin(dry_c1), 1.0)
    dry_ramp.color_ramp.elements[1].position = 0.72
    dry_ramp.color_ramp.elements[1].color = (*srgb_lin(dry_c2), 1.0)
    L(grain.outputs["Fac"], dry_ramp.inputs[0])

    if float(puddle_amount) <= 0.01:
        L(dry_ramp.outputs[0], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = float(rough_dry)
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.09
        bp.inputs["Distance"].default_value = 0.03
        L(grain.outputs["Fac"], bp.inputs["Height"])
        L(bp.outputs["Normal"], bsdf.inputs["Normal"])
        return m

    puddle_nz = nt.nodes.new("ShaderNodeTexNoise")
    puddle_nz.inputs["Scale"].default_value = float(scale)
    puddle_nz.inputs["Detail"].default_value = 3.5
    puddle_nz.inputs["Roughness"].default_value = 0.45
    L(tc.outputs["Object"], puddle_nz.inputs["Vector"])

    thr = max(0.32, min(0.76, 0.72 - float(puddle_amount) * 0.42))
    pmask = nt.nodes.new("ShaderNodeValToRGB")
    pmask.color_ramp.elements[0].position = thr - 0.05
    pmask.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pmask.color_ramp.elements[1].position = thr + 0.05
    pmask.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    L(puddle_nz.outputs["Fac"], pmask.inputs[0])

    cmix = nt.nodes.new("ShaderNodeMix")
    cmix.data_type = "RGBA"
    L(pmask.outputs[0], cmix.inputs[0])
    L(dry_ramp.outputs[0], cmix.inputs[6])
    cmix.inputs[7].default_value = (*srgb_lin(wet_c), 1.0)
    L(cmix.outputs[2], bsdf.inputs["Base Color"])

    rmix = nt.nodes.new("ShaderNodeMix")
    rmix.data_type = "FLOAT"
    L(pmask.outputs[0], rmix.inputs[0])
    rmix.inputs[2].default_value = float(rough_dry)
    rmix.inputs[3].default_value = float(rough_wet)
    L(rmix.outputs[0], bsdf.inputs["Roughness"])

    inv_p = nt.nodes.new("ShaderNodeMath")
    inv_p.operation = "SUBTRACT"
    inv_p.inputs[0].default_value = 1.0
    L(pmask.outputs[0], inv_p.inputs[1])

    bp_str = nt.nodes.new("ShaderNodeMath")
    bp_str.operation = "MULTIPLY"
    bp_str.inputs[1].default_value = 0.08
    L(inv_p.outputs[0], bp_str.inputs[0])

    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Distance"].default_value = 0.03
    L(bp_str.outputs[0], bp.inputs["Strength"])
    L(grain.outputs["Fac"], bp.inputs["Height"])
    L(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def build_atmospheric_sky(preset="yu_day"):
    """Rich anime gradient + layered soft clouds skybox separated from ambient bounce via LightPath."""
    presets = {
        "yu_day": {
            "sky": [(0.0, "#dff2ff"), (0.06, "#9ad4fc"), (0.26, "#4694ed"), (0.76, "#1f5cd1")],
            "clouds": [(0.45, "#b9d3ee"), (0.72, "#ffffff")],
            "cloud_cov": (0.45, 0.62),
            "cloud_amt": 0.94,
            "cam_str": 1.05,
            "amb_col": "#85aee6",
            "amb_str": 0.60,
        },
        "yu_sunset": {
            "sky": [(0.0, "#ffd89e"), (0.08, "#f79d74"), (0.26, "#b8649b"), (0.74, "#353e87")],
            "clouds": [(0.46, "#d4859d"), (0.74, "#ffe2ba")],
            "cloud_cov": (0.45, 0.63),
            "cloud_amt": 0.90,
            "cam_str": 1.02,
            "amb_col": "#9f87c4",
            "amb_str": 0.56,
        },
        "yu_rain": {
            "sky": [(0.0, "#cedae8"), (0.08, "#98afc9"), (0.32, "#617b9e"), (0.80, "#3b4f73")],
            "clouds": [(0.40, "#6b7f99"), (0.70, "#b8c7d9")],
            "cloud_cov": (0.34, 0.56),
            "cloud_amt": 0.94,
            "cam_str": 0.96,
            "amb_col": "#7894bd",
            "amb_str": 0.58,
        },
        "yu_overcast": {
            "sky": [(0.0, "#cedae8"), (0.08, "#98afc9"), (0.32, "#617b9e"), (0.80, "#3b4f73")],
            "clouds": [(0.40, "#6b7f99"), (0.70, "#b8c7d9")],
            "cloud_cov": (0.34, 0.56),
            "cloud_amt": 0.94,
            "cam_str": 0.96,
            "amb_col": "#7894bd",
            "amb_str": 0.58,
        },
        "yu_cafe": {
            "sky": [(0.0, "#e2effa"), (0.10, "#9ecdf5"), (0.38, "#529be8"), (0.85, "#286bd1")],
            "clouds": [(0.46, "#c4d8f0"), (0.74, "#ffffff")],
            "cloud_cov": (0.47, 0.64),
            "cloud_amt": 0.88,
            "cam_str": 1.0,
            "amb_col": "#9bb7db",
            "amb_str": 0.50,
        },
        "yu_night": {
            "sky": [(0.0, "#233963"), (0.08, "#16274a"), (0.34, "#0b162e"), (0.85, "#050914")],
            "clouds": [(0.46, "#233c69"), (0.74, "#405f96")],
            "cloud_cov": (0.44, 0.64),
            "cloud_amt": 0.68,
            "cam_str": 0.98,
            "amb_col": "#3d5ca6",
            "amb_str": 0.44,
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

    # Dome UV projection for fluffy stylized clouds
    zc = _m("MAXIMUM", _m("ADD", z, 0.14), 0.03)
    px = _m("DIVIDE", sep.outputs["X"], zc)
    py = _m("DIVIDE", sep.outputs["Y"], zc)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    L(px, comb.inputs["X"])
    L(py, comb.inputs["Y"])

    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.noise_dimensions = "3D"
    nz.inputs["Scale"].default_value = 0.68
    nz.inputs["Detail"].default_value = 6.5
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


# ==============================================================================
# MODULAR FACADE KIT (world-space primitives -> auto-merged by _optimize_static_scene)
# ==============================================================================

def build_recessed_window(
    name,
    origin,
    yaw_deg,
    local_pos,
    w=2.3,
    h=2.4,
    trim_mat=None,
    glow_mat=None,
    curtain_mat=None,
    box_mat=None,
    leaf_mat=None,
    blm_mat=None,
    with_flowerbox=True,
    parent=None,
):
    """Deep multi-layered window w/ outer beveled frame, recessed warm glass, curtains, mullions & flowerbox."""
    def _place(suf, lp, sz, m, bevel=0.025, lrot=(0.0, 0.0, 0.0)):
        pos = _xform_point(origin, yaw_deg, (local_pos[0] + lp[0], local_pos[1] + lp[1], local_pos[2] + lp[2]))
        return bevel_box(f"{name}_{suf}", pos, sz, m, rot=_xform_rot(yaw_deg, lrot), bevel=bevel, parent=parent)

    dark_rec = matte_mat(name + "_rec", "#32221a", 0.90)
    # Recessed interior reveal + warm glowing backdrop
    _place("rec", (0.0, -0.04, 0.0), (w - 0.14, 0.14, h - 0.14), dark_rec, bevel=0.01)
    _place("gl", (0.0, 0.01, 0.0), (w - 0.24, 0.06, h - 0.24), glow_mat, bevel=0.01)
    # Subtle side curtains inside the window frame
    if curtain_mat is not None:
        cw = w * 0.17
        _place("cl", (-w * 0.34, 0.05, 0.0), (cw, 0.05, h - 0.26), curtain_mat, bevel=0.01)
        _place("cr", (w * 0.34, 0.05, 0.0), (cw, 0.05, h - 0.26), curtain_mat, bevel=0.01)
    # Deep projecting outer perimeter casing (top header, sill, left & right stiles)
    _place("top", (0.0, 0.08, h * 0.5), (w + 0.26, 0.28, 0.22), trim_mat, bevel=0.03)
    _place("sill", (0.0, 0.12, -h * 0.5), (w + 0.32, 0.36, 0.22), trim_mat, bevel=0.03)
    _place("sl", (-w * 0.5, 0.07, 0.0), (0.20, 0.24, h), trim_mat, bevel=0.025)
    _place("sr", (w * 0.5, 0.07, 0.0), (0.20, 0.24, h), trim_mat, bevel=0.025)
    # Cross mullions
    _place("mv", (0.0, 0.09, 0.0), (0.11, 0.10, h - 0.22), trim_mat, bevel=0.01)
    _place("mh", (0.0, 0.09, 0.08), (w - 0.22, 0.10, 0.11), trim_mat, bevel=0.01)
    if with_flowerbox and box_mat and leaf_mat and blm_mat:
        _place("fb", (0.0, 0.34, -h * 0.5 - 0.24), (w * 0.96, 0.54, 0.38), box_mat, bevel=0.03)
        _place("fbl", (0.0, 0.34, -h * 0.5 + 0.02), (w * 0.84, 0.38, 0.24), leaf_mat, bevel=0.05)
        for bi, bx in enumerate((-w * 0.26, 0.0, w * 0.26)):
            _place(f"fbb_{bi}", (bx, 0.36, -h * 0.5 + 0.18), (0.34, 0.26, 0.18), blm_mat, bevel=0.04)


def build_balcony(name, origin, yaw_deg, local_pos, w=3.8, d=1.25, metal_mat=None, slab_mat=None, parent=None):
    """Upper-floor balcony module with slab, iron balusters, top rail, and small plant."""
    mm = metal_mat or matte_mat(name + "_met", "#2d3542", 0.54, spec=0.25)
    sm = slab_mat or matte_mat(name + "_slab", "#d8d1c5", 0.82)
    def _p(suf, lp, sz, m, bv=0.02):
        pos = _xform_point(origin, yaw_deg, (local_pos[0] + lp[0], local_pos[1] + lp[1], local_pos[2] + lp[2]))
        return bevel_box(f"{name}_{suf}", pos, sz, m, rot=_xform_rot(yaw_deg), bevel=bv, parent=parent)

    _p("slab", (0.0, d * 0.5, 0.0), (w, d, 0.22), sm, bv=0.04)
    _p("tr", (0.0, d - 0.06, 1.05), (w, 0.10, 0.10), mm, bv=0.02)
    _p("sl", (-w * 0.48, d * 0.5, 1.05), (0.10, d, 0.10), mm, bv=0.02)
    _p("sr", (w * 0.48, d * 0.5, 1.05), (0.10, d, 0.10), mm, bv=0.02)
    n_bars = max(4, int(w / 0.48))
    for k in range(n_bars + 1):
        bx = -w * 0.46 + (w * 0.92) * (k / n_bars)
        _p(f"b_{k}", (bx, d - 0.06, 0.55), (0.07, 0.07, 0.96), mm, bv=0.01)


def build_ac_unit(name, origin, yaw_deg, local_pos, parent=None):
    """Anime neighborhood outdoor A/C condenser unit w/ fan grille, louvers & refrigerant pipe."""
    body_m = matte_mat(name + "_b", "#d8dce2", 0.72)
    dark_m = matte_mat(name + "_d", "#29303b", 0.60, spec=0.22)
    pipe_m = matte_mat(name + "_p", "#9ca4b0", 0.65)
    def _p(suf, lp, sz, m, bv=0.02):
        pos = _xform_point(origin, yaw_deg, (local_pos[0] + lp[0], local_pos[1] + lp[1], local_pos[2] + lp[2]))
        return bevel_box(f"{name}_{suf}", pos, sz, m, rot=_xform_rot(yaw_deg), bevel=bv, parent=parent)

    _p("box", (0.0, 0.24, 0.0), (1.18, 0.48, 0.84), body_m, bv=0.04)
    _p("fan", (-0.18, 0.49, 0.0), (0.58, 0.04, 0.58), dark_m, bv=0.08)
    _p("v1", (0.34, 0.49, 0.16), (0.28, 0.03, 0.07), dark_m, bv=0.01)
    _p("v2", (0.34, 0.49, -0.02), (0.28, 0.03, 0.07), dark_m, bv=0.01)
    _p("br_l", (-0.42, 0.22, -0.48), (0.10, 0.46, 0.12), dark_m, bv=0.01)
    _p("br_r", (0.42, 0.22, -0.48), (0.10, 0.46, 0.12), dark_m, bv=0.01)
    _p("pipe", (0.64, 0.10, -0.45), (0.09, 0.09, 1.35), pipe_m, bv=0.02)


def build_drainpipe(name, origin, yaw_deg, local_x, local_y, height, col="#4f5866", parent=None):
    """Vertical exterior downspout pipe with mounting brackets."""
    dm = matte_mat(name + "_m", col, 0.62, spec=0.20)
    px, py, pz = _xform_point(origin, yaw_deg, (local_x, local_y, height * 0.5))
    cyl(name + "_pipe", (px, py, pz), 0.11, height, dm, segs=8, parent=parent)
    for frac in (0.18, 0.52, 0.86):
        bx, by, bz = _xform_point(origin, yaw_deg, (local_x, local_y, height * frac))
        bevel_box(f"{name}_cl_{frac:.2f}", (bx, by, bz), (0.28, 0.28, 0.10), dm, rot=_xform_rot(yaw_deg), bevel=0.02, parent=parent)


def build_shop_awning(name, origin, yaw_deg, local_pos, width=6.2, col_a="#d95248", col_b="#f7efe2", parent=None):
    """Striped beveled storefront canopy awning with side brackets."""
    ma = matte_mat(name + "_a", col_a, 0.78)
    mb = matte_mat(name + "_b", col_b, 0.78)
    bm = matte_mat(name + "_br", "#2b323d", 0.55)
    n_stripes = 7
    sw = width / n_stripes
    for k in range(n_stripes):
        sx = -width * 0.5 + sw * (k + 0.5)
        pos = _xform_point(origin, yaw_deg, (local_pos[0] + sx, local_pos[1] + 0.75, local_pos[2]))
        bevel_box(f"{name}_s{k}", pos, (sw * 0.98, 1.65, 0.18), ma if (k % 2 == 0) else mb, rot=_xform_rot(yaw_deg, (16.0, 0.0, 0.0)), bevel=0.025, parent=parent)
    for sgn in (-1.0, 1.0):
        pos = _xform_point(origin, yaw_deg, (local_pos[0] + sgn * width * 0.46, local_pos[1] + 0.55, local_pos[2] - 0.36))
        bevel_box(f"{name}_b{int(sgn)}", pos, (0.10, 1.15, 0.10), bm, rot=_xform_rot(yaw_deg, (-24.0, 0.0, 0.0)), bevel=0.015, parent=parent)


def build_neon_sign(name, origin, yaw_deg, local_pos, w=1.4, h=2.6, col="#ff8e5e", vertical=True, parent=None):
    """Anime storefront protruding neon signboard with warm/cool emissive glow."""
    fm = matte_mat(name + "_fr", "#222933", 0.50, spec=0.25)
    bg = matte_mat(name + "_bg", "#181d26", 0.65)
    nm = neon_glow_mat(name + "_gl", col, strength=4.2)
    def _p(suf, lp, sz, m, bv=0.02):
        pos = _xform_point(origin, yaw_deg, (local_pos[0] + lp[0], local_pos[1] + lp[1], local_pos[2] + lp[2]))
        return bevel_box(f"{name}_{suf}", pos, sz, m, rot=_xform_rot(yaw_deg), bevel=bv, parent=parent)

    off_y = 0.75 if vertical else 0.25
    _p("brk1", (0.0, off_y * 0.45, h * 0.30), (0.10, off_y, 0.10), fm, bv=0.01)
    _p("brk2", (0.0, off_y * 0.45, -h * 0.30), (0.10, off_y, 0.10), fm, bv=0.01)
    _p("box", (0.0, off_y, 0.0), (0.28, w if vertical else 0.26, h) if vertical else (w, 0.26, h), bg, bv=0.03)
    if vertical:
        _p("rim1", (0.0, off_y, 0.0), (0.34, w * 0.80, h * 0.86), nm, bv=0.02)
    else:
        _p("rim1", (0.0, off_y + 0.08, 0.0), (w * 0.86, 0.14, h * 0.76), nm, bv=0.02)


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
    lit_strength=1.6,
    has_porch=False,
    with_hinged_door=False,
    with_balcony=False,
    with_awning=False,
    with_sign=None,
):
    """Detailed stylized anime/Roblox townhouse/cottage with recessed glowing windows, balconies, A/C, drainpipes & porch."""
    parent = None
    origin = loc
    if with_hinged_door:
        root = _link(bpy.data.objects.new(name + "_root", None))
        root.location = loc
        root.rotation_euler = (0.0, 0.0, math.radians(yaw))
        parent = root
        origin = (0.0, 0.0, 0.0)
        eff_yaw = 0.0
    else:
        eff_yaw = yaw

    def _p(suf, lp, sz, m, bv=0.05, lrot=(0.0, 0.0, 0.0)):
        pos = _xform_point(origin, eff_yaw, lp)
        return bevel_box(f"{name}_{suf}", pos, sz, m, rot=_xform_rot(eff_yaw, lrot), bevel=bv, parent=parent)

    siding = matte_mat(name + "_sid", wall_col, 0.84)
    roof_m = matte_mat(name + "_roof", roof_col, 0.80)
    trim = matte_mat(name + "_trim", trim_col, 0.80)
    plinth_m = matte_mat(name + "_pln", "#6b7380", 0.86)
    door_m = matte_mat(name + "_door", door_col, 0.78)
    win_g = emit_mat(name + "_win", "#ffcf82", float(lit_strength))
    curt_m = matte_mat(name + "_curt", "#e8b482", 0.85)
    box_m = matte_mat(name + "_fbox", "#a8543a", 0.84)
    fl_leaf = matte_mat(name + "_flf", "#5fa845", 0.84)
    fl_blm = matte_mat(name + "_fbl", "#ff7c94", 0.76)

    # Plinth + Main facade + horizontal mid-story belt trim + vertical corner pilasters
    _p("body", (0.0, 0.0, wall_h * 0.5), (width, depth, wall_h), siding, bv=0.08)
    _p("base", (0.0, 0.0, 0.45), (width + 0.34, depth + 0.34, 0.90), plinth_m, bv=0.04)
    _p("belt", (0.0, 0.0, 5.25), (width + 0.24, depth + 0.24, 0.26), trim, bv=0.03)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _p(f"pil_{int(sx)}_{int(sy)}", (sx * (width * 0.5 - 0.14), sy * (depth * 0.5 - 0.14), wall_h * 0.5), (0.34, 0.34, wall_h), trim, bv=0.03)

    # Gable triangles (converted to world space when static so _optimize_static_scene merges them!)
    gable_h = width * 0.34
    me_g = bpy.data.meshes.new(name + "_gable")
    hw, hd = width * 0.5, depth * 0.5
    local_gv = [
        (-hw, -hd, wall_h), (hw, -hd, wall_h), (0.0, -hd, wall_h + gable_h),
        (-hw, hd, wall_h), (hw, hd, wall_h), (0.0, hd, wall_h + gable_h),
    ]
    gv = [_xform_point(origin, eff_yaw, v) for v in local_gv]
    gf = [(0, 1, 2), (3, 5, 4), (0, 2, 5, 3), (1, 4, 5, 2)]
    me_g.from_pydata(gv, [], gf)
    me_g.materials.append(siding)
    gob = _link(bpy.data.objects.new(name + "_gable", me_g))
    if parent is not None:
        gob.parent = parent

    # Pitched roofs + fascia overhang + ridge + chimney + corner drainpipe
    pitch = math.atan2(gable_h, hw)
    slope_len = math.hypot(hw + 0.85, gable_h + 0.45)
    for sgn in (-1.0, 1.0):
        cx = sgn * (hw * 0.5 + 0.28)
        cz = wall_h + gable_h * 0.5 + 0.16
        _p(f"rf_{int(sgn)}", (cx, 0.0, cz), (slope_len, depth + 1.5, 0.55), roof_m, bv=0.06, lrot=(0.0, sgn * math.degrees(pitch), 0.0))
    _p("ridge", (0.0, 0.0, wall_h + gable_h + 0.36), (0.58, depth + 1.55, 0.44), trim, bv=0.04)
    _p("chim", (hw * 0.48, -hd * 0.35, wall_h + gable_h * 0.85), (1.35, 1.35, 2.8), roof_m, bv=0.05)
    build_drainpipe(name + "_dp", origin, eff_yaw, hw - 0.15, hd + 0.14, wall_h - 0.2, parent=parent)

    # Recessed layered windows w/ curtains & flower boxes on front (+Y) facade
    fy = hd + 0.02
    win_xs = [-width * 0.31, width * 0.31]
    win_zs = [3.45, 7.15] if wall_h >= 8.2 else [3.45]
    for wx in win_xs:
        for wz in win_zs:
            build_recessed_window(
                f"{name}_w_{wx:.1f}_{wz:.1f}",
                origin,
                eff_yaw,
                (wx, fy, wz),
                w=2.15,
                h=2.30,
                trim_mat=trim,
                glow_mat=win_g,
                curtain_mat=curt_m,
                box_mat=box_m,
                leaf_mat=fl_leaf,
                blm_mat=fl_blm,
                with_flowerbox=(wz < 4.5 and not with_awning),
                parent=parent,
            )

    if with_balcony and wall_h >= 8.2:
        build_balcony(name + "_balc", origin, eff_yaw, (0.0, fy, 5.55), w=width * 0.46, d=1.25, slab_mat=trim, parent=parent)
        build_recessed_window(
            f"{name}_w_bal",
            origin,
            eff_yaw,
            (0.0, fy, 7.20),
            w=2.2,
            h=2.7,
            trim_mat=trim,
            glow_mat=win_g,
            curtain_mat=curt_m,
            with_flowerbox=False,
            parent=parent,
        )
    elif wall_h >= 8.2:
        # Outdoor A/C condenser unit tucked beneath right upper window
        build_ac_unit(name + "_ac", origin, eff_yaw, (width * 0.31, fy, 5.75), parent=parent)

    if with_awning:
        build_shop_awning(name + "_awn", origin, eff_yaw, (0.0, fy, 4.90), width=width * 0.84, parent=parent)

    if with_sign:
        scol = with_sign if isinstance(with_sign, str) else "#ff945c"
        build_neon_sign(name + "_sgn", origin, eff_yaw, (-hw - 0.10, fy - 0.4, 5.8), w=1.05, h=2.45, col=scol, vertical=True, parent=parent)

    # Front Door + Porch / Steps + Warm Wall Sconce
    _p("dfr", (0.0, fy, 2.95), (2.90, 0.28, 5.15), trim, bv=0.04)
    if with_hinged_door:
        door_gl = emit_mat(name + "_dgl", "#ffdfa0", 2.0)
        _p("dgl", (0.0, fy - 0.02, 2.95), (2.35, 0.08, 4.65), door_gl, bv=0.02)
        dh = _link(bpy.data.objects.new("yu_door_hinge", None))
        dh.parent = parent
        dh.location = (-1.18, fy + 0.10, 0.68)
        dh["base_yaw"] = 0.0
        bevel_box(name + "_door_leaf", (1.18, 0.0, 2.32), (2.36, 0.16, 4.64), door_m, bevel=0.04, parent=dh)
    else:
        _p("door_leaf", (0.0, fy + 0.08, 2.95), (2.34, 0.18, 4.65), door_m, bv=0.04)
        _p("sconce", (1.85, fy + 0.16, 4.55), (0.28, 0.24, 0.42), win_g, bv=0.05)

    if has_porch:
        porch_w = matte_mat(name + "_pw", "#8f694b", 0.84)
        eave_z = max(8.35, wall_h - 1.45)
        col_h = eave_z - 0.72
        _p("deck", (0.0, hd + 1.85, 0.36), (width * 0.92, 3.8, 0.72), porch_w, bv=0.04)
        _p("step", (0.0, hd + 4.05, 0.18), (4.6, 0.75, 0.36), porch_w, bv=0.03)
        _p("eave", (0.0, hd + 1.95, eave_z), (width * 0.98, 4.1, 0.38), roof_m, bv=0.05, lrot=(8.0, 0.0, 0.0))
        for px in (-width * 0.43, width * 0.43):
            _p(f"col_{px:.1f}", (px, hd + 3.35, 0.72 + col_h * 0.5), (0.34, 0.34, col_h), trim, bv=0.04)
        _p("rail_l", (-width * 0.33, hd + 3.35, 1.95), (width * 0.20, 0.16, 0.14), trim, bv=0.02)
        _p("rail_r", (width * 0.33, hd + 3.35, 1.95), (width * 0.20, 0.16, 0.14), trim, bv=0.02)
    else:
        _p("step", (0.0, fy + 0.65, 0.20), (3.4, 1.1, 0.40), trim, bv=0.04)

    return parent


# ==============================================================================
# MODULAR STREET INFRASTRUCTURE (Utility Poles/Wires, Lamps, Benches, Vending, Guardrails)
# ==============================================================================

def build_utility_pole(name, loc, h=11.4, yaw_deg=0.0):
    """Anime neighborhood utility pole with crossarms, ceramic insulators & drum transformer."""
    pole_m = matte_mat(name + "_p", "#5b4a3e", 0.86)
    arm_m = matte_mat(name + "_a", "#3f4752", 0.64, spec=0.20)
    ins_m = matte_mat(name + "_i", "#dce6ee", 0.48)
    x, y, z = loc
    cyl(name + "_pole", (x, y, z + h * 0.5), 0.20, h, pole_m, segs=10)
    cyl(name + "_trf", (x - 0.36, y, z + h * 0.72), 0.32, 1.15, arm_m, segs=10)
    arms = []
    for az in (h - 0.55, h - 1.75):
        pos = _xform_point((x, y, z), yaw_deg, (0.0, 0.0, az))
        bevel_box(f"{name}_arm_{az:.1f}", pos, (2.6, 0.14, 0.14), arm_m, rot=(0.0, 0.0, yaw_deg), bevel=0.02)
        for ix in (-1.05, 0.0, 1.05):
            ip = _xform_point((x, y, z), yaw_deg, (ix, 0.0, az + 0.14))
            cyl(f"{name}_ins_{az:.1f}_{ix:.1f}", ip, 0.08, 0.18, ins_m, segs=8)
            arms.append(ip)
    return arms


def build_overhead_wires(name, pole_tips_list, sag=0.85, thickness=0.032):
    """Build sagging catenary powerline meshes between consecutive utility poles."""
    if len(pole_tips_list) < 2:
        return None
    wm = matte_mat(name + "_m", "#1d222b", 0.55, spec=0.20)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    segs = 10
    for i in range(len(pole_tips_list) - 1):
        tips_a = pole_tips_list[i]
        tips_b = pole_tips_list[i + 1]
        for k in range(min(len(tips_a), len(tips_b))):
            p0 = Vector(tips_a[k])
            p1 = Vector(tips_b[k])
            pts = []
            for s in range(segs + 1):
                u = s / segs
                pt = p0.lerp(p1, u)
                pt.z -= sag * 4.0 * u * (1.0 - u)
                pts.append(pt)
            prev_ring = None
            for idx_p, pt in enumerate(pts):
                tang = (pts[min(segs, idx_p + 1)] - pts[max(0, idx_p - 1)]).normalized()
                up = Vector((0, 0, 1)) if abs(tang.z) < 0.9 else Vector((1, 0, 0))
                side1 = tang.cross(up).normalized() * thickness
                side2 = tang.cross(side1).normalized() * thickness
                ring = [
                    bm.verts.new(pt + side1),
                    bm.verts.new(pt + side2),
                    bm.verts.new(pt - side1),
                    bm.verts.new(pt - side2),
                ]
                if prev_ring is not None:
                    for j in range(4):
                        bm.faces.new((prev_ring[j], prev_ring[(j + 1) % 4], ring[(j + 1) % 4], ring[j]))
                prev_ring = ring
    bm.to_mesh(me)
    bm.free()
    me.materials.append(wm)
    ob = _link(bpy.data.objects.new(name, me))
    ob.visible_shadow = False
    return ob


def build_streetlamp(name, loc, h=9.2, color="#ffd588", energy=340.0):
    """Detailed vintage streetlamp with fluted base, arm, glass diffuser & warm pool light."""
    x, y, z = loc
    iron = matte_mat(name + "_iron", "#282e38", 0.50, spec=0.25)
    bulb = emit_mat(name + "_bulb", color, 7.2 if energy > 0 else 1.2)
    cyl(name + "_plinth", (x, y, z + 0.35), 0.38, 0.70, iron, segs=10)
    cyl(name + "_collar", (x, y, z + 0.85), 0.25, 0.35, iron, segs=10)
    cyl(name + "_pole", (x, y, z + h * 0.5), 0.12, h, iron, segs=10)
    bevel_box(name + "_arm", (x + 0.65, y, z + h - 0.12), (1.48, 0.14, 0.16), iron, bevel=0.03)
    bevel_box(name + "_hood", (x + 1.25, y, z + h - 0.32), (0.88, 0.66, 0.24), iron, bevel=0.05)
    bevel_box(name + "_lens", (x + 1.25, y, z + h - 0.48), (0.62, 0.46, 0.16), bulb, bevel=0.03)
    if energy > 0:
        spot_light(name + "_spot", (x + 1.25, y, z + h - 0.62), (x + 1.25, y, 0.0), energy, color, cone_deg=76.0, blend=0.72, radius=0.75, shadow=False)


def build_bench(name, loc, yaw=0.0):
    """Slatted cedar-wood & cast-iron street bench."""
    wood = matte_mat(name + "_w", "#9e6b43", 0.78)
    iron = matte_mat(name + "_i", "#2a303a", 0.52, spec=0.22)
    for sx in (-1.35, 1.35):
        p = _xform_point(loc, yaw, (sx, 0.0, 0.45))
        bevel_box(f"{name}_leg_{sx:.1f}", p, (0.14, 0.88, 0.90), iron, rot=(0.0, 0.0, yaw), bevel=0.02)
        p_arm = _xform_point(loc, yaw, (sx, 0.06, 1.05))
        bevel_box(f"{name}_arm_{sx:.1f}", p_arm, (0.16, 0.74, 0.14), iron, rot=(0.0, 0.0, yaw), bevel=0.02)
    for sy in (-0.24, 0.02, 0.28):
        p = _xform_point(loc, yaw, (0.0, sy, 0.86))
        bevel_box(f"{name}_st_{sy:.2f}", p, (3.1, 0.22, 0.12), wood, rot=(0.0, 0.0, yaw), bevel=0.02)
    for bz in (1.28, 1.56):
        p = _xform_point(loc, yaw, (0.0, -0.36, bz))
        bevel_box(f"{name}_bk_{bz:.2f}", p, (3.1, 0.12, 0.22), wood, rot=(8.0, 0.0, yaw), bevel=0.02)


def build_trash_bin(name, loc, yaw=0.0):
    """Compact sidewalk recycling/trash bin with hooded top."""
    body = matte_mat(name + "_b", "#3a5772", 0.66)
    dark = matte_mat(name + "_d", "#1e232c", 0.60)
    p = _xform_point(loc, yaw, (0.0, 0.0, 0.68))
    bevel_box(name + "_body", p, (0.85, 0.75, 1.36), body, rot=(0.0, 0.0, yaw), bevel=0.04)
    pt = _xform_point(loc, yaw, (0.0, 0.0, 1.52))
    bevel_box(name + "_top", pt, (0.90, 0.80, 0.34), body, rot=(0.0, 0.0, yaw), bevel=0.04)
    ps = _xform_point(loc, yaw, (0.0, 0.36, 1.38))
    bevel_box(name + "_slot", ps, (0.58, 0.10, 0.22), dark, rot=(0.0, 0.0, yaw), bevel=0.01)


def build_vending_machine(name, loc, yaw=0.0, body_col="#e6534b", light_energy=140.0):
    """Iconic anime street drink vending machine with glowing display showcase."""
    bm = matte_mat(name + "_b", body_col, 0.56, spec=0.25)
    trim = matte_mat(name + "_t", "#edf1f7", 0.60)
    dark = matte_mat(name + "_d", "#1c222b", 0.58)
    disp = emit_mat(name + "_disp", "#d8f2ff", 3.4)
    warm = emit_mat(name + "_wrm", "#ffcf7d", 2.8)
    def _p(suf, lp, sz, m, bv=0.03):
        pos = _xform_point(loc, yaw, lp)
        return bevel_box(f"{name}_{suf}", pos, sz, m, rot=(0.0, 0.0, yaw), bevel=bv)

    _p("cab", (0.0, 0.0, 1.75), (1.75, 1.15, 3.5), bm, bv=0.05)
    _p("face", (0.0, 0.55, 2.35), (1.42, 0.10, 1.75), disp, bv=0.02)
    for rz in (1.78, 2.30, 2.82):
        _p(f"sh_{rz:.2f}", (0.0, 0.61, rz), (1.36, 0.06, 0.07), dark, bv=0.01)
    _p("btn", (0.0, 0.60, 1.34), (1.36, 0.06, 0.22), warm, bv=0.01)
    _p("slot", (0.0, 0.56, 0.58), (1.26, 0.12, 0.54), dark, bv=0.02)
    _p("base", (0.0, 0.0, 0.10), (1.80, 1.20, 0.20), trim, bv=0.02)
    if light_energy > 0:
        lp = _xform_point(loc, yaw, (0.0, 1.05, 2.25))
        point_light(name + "_pt", lp, float(light_energy), "#bfe8ff", radius=0.8, shadow=False)


def build_guardrail(name, p0, p1, h=1.05, col="#e8edf2"):
    """Japanese-street tubular white/silver pedestrian curb guardrail."""
    gm = matte_mat(name + "_m", col, 0.55, spec=0.25)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = max(0.3, math.hypot(dx, dy))
    yaw = math.degrees(math.atan2(dy, dx))
    cx, cy = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
    for rz in (h * 0.42, h * 0.88):
        bevel_box(f"{name}_bar_{rz:.2f}", (cx, cy, rz), (length, 0.11, 0.11), gm, rot=(0.0, 0.0, yaw), bevel=0.03)
    n_p = max(2, int(round(length / 2.2)) + 1)
    for k in range(n_p):
        u = k / max(1, n_p - 1)
        cyl(f"{name}_st_{k}", (p0[0] + dx * u, p0[1] + dy * u, h * 0.5), 0.075, h, gm, segs=8)


def build_road_sign(name, loc, yaw=0.0, col="#f5b832", h=5.0):
    """Beveled diamond street warning/crosswalk sign on galvanized post."""
    post = matte_mat(name + "_p", "#8b94a0", 0.52, spec=0.24)
    face = matte_mat(name + "_f", col, 0.72)
    rim = matte_mat(name + "_r", "#1e232c", 0.65)
    x, y, z = loc
    cyl(name + "_pole", (x, y, z + h * 0.5), 0.08, h, post, segs=8)
    p = _xform_point(loc, yaw, (0.0, 0.09, h - 0.55))
    bevel_box(name + "_rim", p, (1.15, 0.08, 1.15), rim, rot=(0.0, 45.0, yaw), bevel=0.03)
    p2 = _xform_point(loc, yaw, (0.0, 0.12, h - 0.55))
    bevel_box(name + "_face", p2, (0.98, 0.06, 0.98), face, rot=(0.0, 45.0, yaw), bevel=0.02)


# ==============================================================================
# NATURE & HORIZON MODULES (Layered trees, Sakura, Bushes, Planters, Skyline)
# ==============================================================================

def build_layered_tree(name, loc, h=11.0, r=3.1, leaf_col="#7ac254", leaf_col2=None, seed=1):
    """Multi-layered stylized Roblox/anime tree with forked trunk & clustered organic canopy (never 1 sphere)."""
    rng = random.Random(seed)
    bark = matte_mat(name + "_bk", "#704b33", 0.90)
    c2 = leaf_col2 or leaf_col
    fol1 = matte_mat(name + "_fl1", leaf_col, 0.85)
    fol2 = matte_mat(name + "_fl2", c2, 0.85)
    x, y, z = loc
    th = h * 0.48
    cyl(name + "_tr", (x, y, z + th * 0.5), max(0.30, r * 0.13), th, bark, segs=8)
    cyl(name + "_rt", (x, y, z + 0.35), max(0.45, r * 0.20), 0.70, bark, segs=8)
    for bi, (bx, by, bz, rz, ry) in enumerate((
        (-r * 0.24, 0.08, th * 0.82, 28, -20),
        (r * 0.24, -0.06, th * 0.86, -24, 18),
        (0.05, r * 0.22, th * 0.84, 18, 22),
    )):
        cyl(f"{name}_br{bi}", (x + bx, y + by, z + bz), max(0.13, r * 0.06), r * 0.72, bark, segs=7, rot=(rz, ry, 0.0))

    puffs = [
        (0.0, 0.0, h * 0.62, r * 0.78, fol1),
        (-r * 0.48, r * 0.16, h * 0.56, r * 0.60, fol2),
        (r * 0.48, -r * 0.14, h * 0.58, r * 0.58, fol1),
        (0.08, -r * 0.44, h * 0.60, r * 0.56, fol2),
        (-0.08, r * 0.42, h * 0.61, r * 0.56, fol1),
        (0.0, 0.0, h * 0.82, r * 0.64, fol2),
        (-r * 0.28, -0.10, h * 0.75, r * 0.48, fol1),
        (r * 0.26, 0.18, h * 0.74, r * 0.45, fol2),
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
    """Low stylized garden bush with optional flower pops."""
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


def build_planter_box(name, loc, yaw=0.0, w=2.2, d=1.0, flower_col="#ff98b8", seed=1):
    """Sidewalk timber/brick planter box with multi-cluster shrubs & blossoms."""
    box_m = matte_mat(name + "_bx", "#855a3c", 0.84)
    soil_m = matte_mat(name + "_sl", "#3e2d22", 0.92)
    p = _xform_point(loc, yaw, (0.0, 0.0, 0.38))
    bevel_box(name + "_box", p, (w, d, 0.76), box_m, rot=(0.0, 0.0, yaw), bevel=0.03)
    ps = _xform_point(loc, yaw, (0.0, 0.0, 0.72))
    bevel_box(name + "_soil", ps, (w - 0.18, d - 0.18, 0.10), soil_m, rot=(0.0, 0.0, yaw), bevel=0.01)
    build_bush_cluster(name + "_sh", (loc[0], loc[1], loc[2] + 0.62), scale=0.72, col="#5da649", flowers=flower_col, seed=seed)


def build_horizon_backdrop(name, is_night=False, is_sunset=False, is_rain=False, radius_hills=72.0):
    """Distant anime skyline buildings & layered atmospheric hills closing off the horizon."""
    if is_night:
        hill_c1, hill_c2, bld_c, win_c = "#172745", "#111c33", "#1d2c4a", "#ffd178"
        win_e = 1.8
    elif is_sunset:
        hill_c1, hill_c2, bld_c, win_c = "#7b6c94", "#625a85", "#7a668a", "#ffd28a"
        win_e = 1.4
    elif is_rain:
        hill_c1, hill_c2, bld_c, win_c = "#556a87", "#485b75", "#5a6b82", "#ffe0a3"
        win_e = 1.3
    else:
        hill_c1, hill_c2, bld_c, win_c = "#6ca67a", "#5f9387", "#8ca6bf", "#fff0c2"
        win_e = 0.6

    hm1 = matte_mat(name + "_h1", hill_c1, 0.94, spec=0.02)
    hm2 = matte_mat(name + "_h2", hill_c2, 0.94, spec=0.02)
    bm_mat = matte_mat(name + "_bd", bld_c, 0.88, spec=0.04)
    wm_mat = emit_mat(name + "_wn", win_c, win_e)

    # Ring of gentle distant stylized hills around -Y, +Y, -X, +X
    rng = random.Random(303)
    for hi in range(18):
        ang = (2.0 * math.pi * hi) / 18.0
        r = radius_hills + rng.uniform(-6.0, 12.0)
        hx, hy = math.cos(ang) * r, math.sin(ang) * r
        hr = rng.uniform(16.0, 26.0)
        hz = rng.uniform(7.0, 14.5)
        me = bpy.data.meshes.new(f"{name}_hill_{hi}")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        bmesh.ops.scale(bm, vec=(hr, hr * 0.85, hz), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(hm1 if hi % 2 == 0 else hm2)
        ob = _link(bpy.data.objects.new(f"{name}_hill_{hi}", me))
        ob.location = (hx, hy, -1.5)
        ob.visible_shadow = False

    # Distant background town skyline silhouettes behind the South and North house rows
    for si in range(22):
        ang = math.radians(-165.0 + si * (330.0 / 21.0))
        r = rng.uniform(44.0, 56.0)
        bx, by = math.cos(ang) * r, math.sin(ang) * r
        bw = rng.uniform(6.0, 11.0)
        bd = rng.uniform(5.5, 9.0)
        bh = rng.uniform(9.5, 22.0)
        bevel_box(f"{name}_skyb_{si}", (bx, by, bh * 0.5 - 0.1), (bw, bd, bh), bm_mat, rot=(0.0, 0.0, rng.uniform(-15, 15)), bevel=0.06)
        if si % 2 == 0:
            # Tiny warm distant window strip
            bevel_box(f"{name}_skyw_{si}", (bx, by, bh * 0.62), (bw * 0.62, bd + 0.14, 1.2), wm_mat, bevel=0.01)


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


def build_rain_streaks(name, center=(0.0, 0.0, 6.0), span=(26.0, 22.0, 12.0), n=120, seed=42):
    """Delicate thin slanted rain streaks readable over overcast/night skies."""
    rng = random.Random(seed)
    rm = emit_mat(name + "_m", "#eaf2ff", 1.15, alpha=0.36)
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
