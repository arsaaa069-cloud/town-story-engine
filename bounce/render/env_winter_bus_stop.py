"""Ultra-detailed Japanese winter bus stop diorama (`env_winter_bus_stop.py`) for `school_romance`.

Zero naked cubes, zero empty corners:
  - Wet/snow-dusted asphalt road w/ curb, tactile yellow tenji blocks, tiled sidewalk & soft snowbanks
  - Tempered-glass Japanese bus stop shelter w/ cedar bench, warm ceiling lamp, backlit bus schedule & sign
  - Illuminated Japanese hot-drink vending machine w/ 3 rows of 3D cans & warm showcase Area light
  - Corner Japanese house & neighboring shops w/ recessed glowing windows, Kawara roof + snow, A/C, drainpipe
  - Utility poles w/ sagging powerlines, warm streetlamps, snowy trees, distant skyline + bokeh orbs in Mist
  - Dynamic 3D snow particles & distant approaching bus silhouette w/ glowing headlights (Seg 05)
  - Spatial validation via `env_kit.PlacementRegistry`
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import env_kit as E  # noqa: E402
from sets import _link, box, emit_mat, mat, plane  # noqa: E402


def _glass_mat(name, tint="#d8ecff", rough=0.05, transmission=0.88):
    """Architectural thin glass (crisp sky/lamp reflections with zero thick-prism refraction distortion)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    c = E.srgb_lin(tint)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (min(1.0, c[0] * 0.95 + 0.05), min(1.0, c[1] * 0.95 + 0.05), min(1.0, c[2] * 0.95 + 0.05), 1.0)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Color"].default_value = (c[0], c[1], c[2], 1.0)
    gl.inputs["Roughness"].default_value = float(rough)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.16
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Fresnel"], mx.inputs["Fac"])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def _snow_mat(name="sr_snow_m"):
    m = mat(name, "#edf3fc", 0.56, spec=0.22)
    try:
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Subsurface Weight"].default_value = 0.28
        bsdf.inputs["Subsurface Scale"].default_value = 0.08
    except Exception:
        pass
    return m


def _area_light(name, loc, target, energy, color, size_x=1.6, size_y=0.9, shadow=True):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = float(energy)
    c = E.srgb_lin(color)
    ld.color = (c[0], c[1], c[2])
    ld.shape = "RECTANGLE"
    ld.size = float(size_x)
    ld.size_y = float(size_y)
    try:
        ld.use_shadow = bool(shadow)
    except Exception:
        pass
    ob = _link(bpy.data.objects.new(name, ld))
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def _build_sky_twilight():
    """Cool winter dusk anime sky gradient + crisp soft moonlight/sky light."""
    sc = bpy.context.scene
    if sc.world is None:
        sc.world = bpy.data.worlds.new("sr_twilight_world")
    w = sc.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.95

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Vertical twilight ramp: cool slate-blue zenith -> periwinkle mid -> soft dusty rose-blue horizon
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elts = ramp.color_ramp.elements
    elts[0].position = 0.02
    elts[0].color = (*E.srgb_lin("#3a4b73"), 1.0)
    elts[1].position = 0.50
    elts[1].color = (*E.srgb_lin("#243359"), 1.0)
    e_h = ramp.color_ramp.elements.new(0.22)
    e_h.color = (*E.srgb_lin("#586894"), 1.0)
    e_top = ramp.color_ramp.elements.new(0.85)
    e_top.color = (*E.srgb_lin("#131c36"), 1.0)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _build_vending_machine(x, y, z, yaw_deg=-16.0):
    """Detailed Japanese hot-drink vending machine with glowing showcase cans & warm spill light."""
    def _p(suf, lp, sz, m, bv=0.04, rot=(0, 0, 0)):
        pos = E._xform_point((x, y, z), yaw_deg, lp)
        return E.bevel_box(f"sr_vm_{suf}", pos, sz, m, rot=E._xform_rot(yaw_deg, rot), bevel=bv)

    body_m = E.matte_mat("sr_vm_body", "#f0f2f6", 0.34, spec=0.45)
    teal_m = E.matte_mat("sr_vm_teal", "#266e80", 0.38, spec=0.38)
    dark_m = E.matte_mat("sr_vm_dark", "#1d222b", 0.45, spec=0.35)
    glass_m = _glass_mat("sr_vm_glass", "#eef6ff", rough=0.04, transmission=0.82)
    back_glow = emit_mat("sr_vm_backglow", "#ffe6bd", 4.6)
    hot_m = emit_mat("sr_vm_hot", "#ef4e42", 2.8)
    cold_m = emit_mat("sr_vm_cold", "#3f93e8", 2.2)
    snow_m = _snow_mat("sr_vm_snow")

    # Main beveled cabinet + teal top header + recessed display bay + snow cap
    _p("cab", (0.0, 0.0, 2.65), (2.75, 1.85, 5.25), body_m, bv=0.07)
    _p("hdr", (0.0, 0.04, 5.05), (2.82, 1.92, 0.56), teal_m, bv=0.05)
    _p("base", (0.0, 0.0, 0.14), (2.82, 1.92, 0.28), dark_m, bv=0.03)
    _p("snow", (0.0, -0.05, 5.40), (2.72, 1.80, 0.20), snow_m, bv=0.08)

    # Recessed showcase interior backplate + 3 shelf trays + colorful 3D drink cans
    _p("win_bg", (0.0, 0.80, 3.60), (2.28, 0.14, 2.05), back_glow, bv=0.01)
    can_cols = ("#7a3e26", "#f2dfb8", "#4d8a52", "#eab446", "#c94942", "#5d8fc9")
    can_mats = [E.matte_mat(f"sr_vm_cm_{ci}", c, 0.30, spec=0.55) for ci, c in enumerate(can_cols)]
    for ri, sz_shelf in enumerate((2.92, 3.55, 4.18)):
        _p(f"sh_{ri}", (0.0, 0.85, sz_shelf - 0.18), (2.22, 0.24, 0.06), dark_m, bv=0.01)
        # Hot/Cold indicator strip + push button row
        _p(f"ind_{ri}", (0.0, 0.94, sz_shelf - 0.25), (2.18, 0.04, 0.08), hot_m if ri < 2 else cold_m, bv=0.005)
        for ci in range(6):
            cx = -0.88 + ci * 0.35
            cp = E._xform_point((x, y, z), yaw_deg, (cx, 0.84, sz_shelf + 0.05))
            E.cyl(f"sr_vm_can_{ri}_{ci}", cp, 0.085, 0.34, can_mats[(ri * 3 + ci) % len(can_mats)], segs=10)
            _p(f"btn_{ri}_{ci}", (cx, 0.95, sz_shelf - 0.25), (0.14, 0.05, 0.06), body_m, bv=0.01)

    # Front showcase glass pane + chrome frame + pickup dispenser flap + glowing coin slot
    _p("glass", (0.0, 0.93, 3.60), (2.30, 0.05, 2.08), glass_m, bv=0.01)
    _p("pickup_frame", (-0.18, 0.90, 0.98), (1.62, 0.14, 0.72), dark_m, bv=0.03)
    _p("pickup_flap", (-0.18, 0.94, 0.98), (1.42, 0.08, 0.50), teal_m, bv=0.02)
    _p("coin", (0.88, 0.94, 2.15), (0.38, 0.08, 0.52), dark_m, bv=0.02)
    _p("coin_led", (0.88, 0.97, 2.28), (0.18, 0.03, 0.10), hot_m, bv=0.005)

    # Warm Cycles Area light illuminating snow, sidewalk & Ren's face!
    l_pos = E._xform_point((x, y, z), yaw_deg, (0.0, 1.35, 3.55))
    l_tgt = E._xform_point((x, y, z), yaw_deg, (0.0, 4.5, 1.4))
    _area_light("sr_vm_key_area", l_pos, l_tgt, 310.0, "#ffd8a6", size_x=2.1, size_y=1.8, shadow=True)

    # Adjacent Japanese can recycling bin (x + 2.25 locally)
    bp = E._xform_point((x, y, z), yaw_deg, (2.05, 0.10, 0.0))
    bin_m = E.matte_mat("sr_vm_bin", "#325c80", 0.45, spec=0.30)
    E.bevel_box("sr_vm_bin_b", (bp[0], bp[1], 1.10), (1.10, 1.05, 2.20), bin_m, rot=(0, 0, yaw_deg), bevel=0.06)
    E.bevel_box("sr_vm_bin_top", (bp[0], bp[1], 2.24), (1.16, 1.10, 0.18), body_m, rot=(0, 0, yaw_deg), bevel=0.04)


def _build_shelter(x=-1.9, y=-2.7):
    """Glass Japanese bus stop shelter with wide cedar bench, warm overhead lamp & left backlit timetable."""
    steel = E.matte_mat("sr_sh_steel", "#262e3b", 0.36, spec=0.55)
    steel["no_haze"] = False
    try:
        steel.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.65
    except Exception:
        pass
    glass = _glass_mat("sr_sh_glass", "#d8ecff", rough=0.05, transmission=0.90)
    frost = E.matte_mat("sr_sh_frost", "#e6eef8", 0.42)
    wood = E.matte_mat("sr_sh_wood", "#9c6840", 0.68, spec=0.20)
    lamp_em = emit_mat("sr_sh_lamp_em", "#ffd694", 6.5)
    sign_em = emit_mat("sr_sh_sign_em", "#eef6ff", 3.2)
    sign_teal = E.matte_mat("sr_sh_steal", "#246e82", 0.55)
    snow_m = _snow_mat("sr_sh_snow")

    # Rear steel posts + center mullion + cantilevered roof brackets (authentic open Japanese shelter, zero front-pole obstruction!)
    for px in (x - 3.65, x + 3.65):
        E.bevel_box(f"sr_sh_pb_{px:.1f}", (px, y - 1.35, 3.0), (0.20, 0.20, 6.0), steel, bevel=0.03)
        E.bevel_box(f"sr_sh_cant_{px:.1f}", (px, y - 0.15, 5.95), (0.16, 2.55, 0.18), steel, bevel=0.02)
    E.bevel_box("sr_sh_pc", (x, y - 1.35, 3.0), (0.16, 0.18, 6.0), steel, bevel=0.03)
    E.bevel_box("sr_sh_cant_c", (x, y - 0.15, 5.95), (0.14, 2.55, 0.18), steel, bevel=0.02)

    # Tempered glass back wall + left side windscreen + safety frost strip
    E.bevel_box("sr_sh_gb", (x, y - 1.35, 3.05), (7.10, 0.06, 5.20), glass, bevel=0.01)
    E.bevel_box("sr_sh_gl", (x - 3.65, y - 0.10, 3.05), (0.06, 2.35, 5.20), glass, bevel=0.01)
    E.bevel_box("sr_sh_fband_b", (x, y - 1.31, 2.55), (7.08, 0.02, 0.24), frost, bevel=0.005)
    E.bevel_box("sr_sh_fband_l", (x - 3.61, y - 0.10, 2.55), (0.02, 2.30, 0.24), frost, bevel=0.005)

    # Pitched beveled shelter roof + soft snow layer + glowing overhead warm ceiling light bar
    E.bevel_box("sr_sh_roof", (x, y + 0.05, 6.18), (8.05, 3.45, 0.24), steel, rot=(-4.5, 0, 0), bevel=0.05)
    E.bevel_box("sr_sh_rsnow", (x, y + 0.05, 6.38), (7.92, 3.30, 0.18), snow_m, rot=(-4.5, 0, 0), bevel=0.07)
    E.bevel_box("sr_sh_lhouse", (x, y - 0.15, 5.96), (4.40, 0.48, 0.14), steel, bevel=0.02)
    E.bevel_box("sr_sh_lamp", (x, y - 0.15, 5.87), (4.15, 0.34, 0.08), lamp_em, bevel=0.02)
    _area_light("sr_sh_warm_area", (x, y - 0.10, 5.75), (x, y - 0.20, 0.0), 360.0, "#ffcf8a", size_x=3.8, size_y=0.6, shadow=True)

    # Wide cedar wooden bench inside shelter (width=6.4 -> Hana & Ren sit 3.3 studs apart with zero clipping!)
    by = y - 0.35
    for lx in (x - 2.80, x, x + 2.80):
        E.bevel_box(f"sr_bn_leg_{lx:.1f}", (lx, by, 0.50), (0.14, 1.15, 1.00), steel, bevel=0.02)
    for ax in (x - 3.15, x + 3.15):
        E.bevel_box(f"sr_bn_arm_{ax:.1f}", (ax, by, 1.38), (0.12, 1.22, 0.10), steel, bevel=0.03)
        E.bevel_box(f"sr_bn_armp_{ax:.1f}", (ax, by + 0.52, 1.24), (0.12, 0.12, 0.36), steel, bevel=0.02)
    for sy_off in (-0.42, -0.14, 0.14, 0.42):
        E.bevel_box(f"sr_bn_slat_{sy_off:.2f}", (x, by + sy_off, 1.04), (6.40, 0.23, 0.12), wood, bevel=0.03)
    for sz_off in (1.42, 1.74):
        E.bevel_box(f"sr_bn_bk_{sz_off:.2f}", (x, by - 0.56, sz_off), (6.40, 0.11, 0.24), wood, rot=(8.0, 0, 0), bevel=0.03)

    # Japanese Bus Stop Pole & Backlit Schedule Signboard on LEFT side of shelter (clear of Hana/Ren center!)
    sx, sy = x - 4.25, y + 1.05
    E.cyl("sr_sp_base", (sx, sy, 0.16), 0.38, 0.32, steel, segs=12)
    E.cyl("sr_sp_pole", (sx, sy, 2.75), 0.10, 5.30, steel, segs=10)
    disc_ring = E.cyl("sr_sp_ring", (sx, sy, 5.10), 0.62, 0.14, sign_teal, rot=(90, 0, 0), segs=20)
    disc_face = E.cyl("sr_sp_face", (sx, sy + 0.02, 5.10), 0.52, 0.15, sign_em, rot=(90, 0, 0), segs=20)
    E.bevel_box("sr_sp_sched_fr", (sx, sy, 3.05), (0.86, 0.14, 1.24), steel, bevel=0.03)
    E.bevel_box("sr_sp_sched_gl", (sx, sy + 0.02, 3.05), (0.72, 0.15, 1.08), sign_em, bevel=0.01)
    return disc_ring, disc_face


def _build_approaching_bus():
    """Distant commuter bus silhouette + twin warm glowing headlights gliding down the fog in Seg 05."""
    root = _link(bpy.data.objects.new("sr_bus_approach", None))
    root.location = (-36.0, 4.2, 0.0)
    root["dyn_sr_bus"] = True

    body_m = E.matte_mat("sr_bus_body", "#24334a", 0.52, spec=0.30)
    win_m = emit_mat("sr_bus_win", "#ffdca6", 1.8)
    hl_m = emit_mat("sr_bus_hl", "#fff0c4", 18.0)

    def _bp(nm, loc, sz, m):
        ob = E.bevel_box(nm, loc, sz, m, bevel=0.08, parent=root)
        ob["dyn_sr_bus"] = True
        return ob

    _bp("sr_bus_hull", (0.0, 0.0, 2.85), (10.5, 4.2, 4.8), body_m)
    _bp("sr_bus_wind", (4.85, 0.0, 3.45), (0.95, 3.7, 1.65), win_m)
    for hy in (-1.35, 1.35):
        _bp(f"sr_bus_hl_{hy:.1f}", (5.32, hy, 1.35), (0.18, 0.65, 0.45), hl_m)
        ld = bpy.data.lights.new(f"sr_bus_spot_{hy:.1f}", type="SPOT")
        ld.energy = 1400.0
        ld.color = E.srgb_lin("#ffe6b0")
        ld.spot_size = math.radians(48.0)
        ld.spot_blend = 0.65
        ld.shadow_soft_size = 0.45
        try:
            ld.use_shadow = False
        except Exception:
            pass
        lob = _link(bpy.data.objects.new(f"sr_bus_spot_{hy:.1f}", ld))
        lob.parent = root
        lob.location = (5.45, hy, 1.35)
        lob.rotation_euler = (Vector((26.0, hy, 0.4)) - Vector((5.45, hy, 1.35))).to_track_quat("-Z", "Y").to_euler()
        lob["dyn_sr_bus"] = True
    return root


def _build_cocoa_can_prop():
    """Handheld warm cocoa can + 3 subtle translucent rising steam wisps (`sr_cocoa_can`)."""
    root = _link(bpy.data.objects.new("sr_cocoa_can", None))
    root["dyn_sr_can"] = True

    can_m = E.matte_mat("sr_can_body", "#7d3d25", 0.30, spec=0.55)
    band_m = E.matte_mat("sr_can_band", "#e5b869", 0.32, spec=0.65)
    lid_m = E.matte_mat("sr_can_lid", "#cfd6e0", 0.25, spec=0.70)
    try:
        lid_m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.85
    except Exception:
        pass
    # Soft warm-white translucent mist faded smoothly at silhouette edges via LayerWeight (zero grey sphere artifacts!)
    stm_m = bpy.data.materials.new("sr_can_steam_m")
    stm_m.use_nodes = True
    snt = stm_m.node_tree
    snt.nodes.clear()
    sout = snt.nodes.new("ShaderNodeOutputMaterial")
    str_n = snt.nodes.new("ShaderNodeBsdfTransparent")
    sem_n = snt.nodes.new("ShaderNodeEmission")
    sem_n.inputs["Color"].default_value = (*E.srgb_lin("#ffffff"), 1.0)
    sem_n.inputs["Strength"].default_value = 2.4
    slw = snt.nodes.new("ShaderNodeLayerWeight")
    slw.inputs["Blend"].default_value = 0.55
    sinv = snt.nodes.new("ShaderNodeMath")
    sinv.operation = "SUBTRACT"
    sinv.inputs[0].default_value = 1.0
    snt.links.new(slw.outputs["Facing"], sinv.inputs[1])
    smul = snt.nodes.new("ShaderNodeMath")
    smul.operation = "MULTIPLY"
    smul.inputs[1].default_value = 0.16
    snt.links.new(sinv.outputs[0], smul.inputs[0])
    smix = snt.nodes.new("ShaderNodeMixShader")
    snt.links.new(smul.outputs[0], smix.inputs["Fac"])
    snt.links.new(str_n.outputs[0], smix.inputs[1])
    snt.links.new(sem_n.outputs[0], smix.inputs[2])
    snt.links.new(smix.outputs[0], sout.inputs["Surface"])
    stm_m["no_haze"] = True
    try:
        stm_m.surface_render_method = "BLENDED"
    except Exception:
        pass

    for nm, loc, r, h, m in (
        ("sr_can_cyl", (0.0, 0.0, 0.0), 0.14, 0.42, can_m),
        ("sr_can_bnd", (0.0, 0.0, 0.06), 0.144, 0.11, band_m),
        ("sr_can_top", (0.0, 0.0, 0.22), 0.135, 0.03, lid_m),
    ):
        ob = E.cyl(nm, loc, r, h, m, segs=14)
        ob.parent = root
        ob["dyn_sr_can"] = True

    for si in range(3):
        me = bpy.data.meshes.new(f"sr_can_steam_{si}")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.048)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(stm_m)
        sob = _link(bpy.data.objects.new(f"sr_can_steam_{si}", me))
        sob.parent = root
        sob.location = (0.02 * (si - 1), 0.0, 0.34 + si * 0.16)
        sob.visible_shadow = False
        sob["dyn_sr_can"] = True
        sob["steam_idx"] = si

    root.hide_render = True
    root.hide_viewport = True
    return root


def _build_3d_snowflakes(seed=29):
    """Gentle 3D drifting winter snowflakes kept around scene props/lights (clear of camera lenses)."""
    rng = random.Random(seed)
    snow_em = emit_mat("sr_flake_m", "#eef6ff", 1.25, alpha=0.75)
    try:
        snow_em.surface_render_method = "BLENDED"
    except Exception:
        pass
    grp = _link(bpy.data.objects.new("sr_snow_grp", None))
    grp["dyn_sr_snow"] = True

    # Keep fy within [-7.2, 1.8] so snowflakes fall visibly around shelter/street without touching cameras (y>=2.7)
    for bi in range(2):
        me = bpy.data.meshes.new(f"sr_snow_batch_{bi}")
        bm = bmesh.new()
        for _ in range(55):
            fx = rng.uniform(-16.0, 18.0)
            fy = rng.uniform(-7.2, 1.8)
            fz = rng.uniform(0.8, 9.5)
            rad = rng.uniform(0.016, 0.028)
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad)
            for v in res["verts"]:
                v.co += Vector((fx, fy, fz))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(snow_em)
        ob = _link(bpy.data.objects.new(f"sr_snow_batch_{bi}", me))
        ob.parent = grp
        ob.visible_shadow = False
        ob["dyn_sr_snow"] = True
        ob["snow_batch"] = bi
    return grp


def build(rng, lk):
    _build_sky_twilight()

    # Spatial guard loaded against ep01_warm_can plan corridors (if generated)
    reg = E.PlacementRegistry(ground_z=0.0)
    reg.add_road_zone(-55.0, 1.0, 55.0, 12.0)
    reg.add_actor_zone(-1.8, -2.6, radius=2.0)  # bench / Hana
    reg.add_actor_zone(2.4, -2.8, radius=1.8)   # vending machine / Ren
    plan_p = os.path.join(os.path.dirname(HERE), "clips", "ep01_warm_can", "plan.json")
    reg.load_plan_corridors(plan_p, set_name="sr_bus_stop")

    # Ground layers: wet/snow-dusted asphalt road, tiled sidewalk, yellow tenji Braille strip, curbs
    snow_m = _snow_mat("sr_bs_snow_base")
    road_m = E.puddle_asphalt_mat("sr_bs_road", "#262e3d", "#1b222e", "#0f141e", puddle_amount=0.44, rough_dry=0.58, rough_wet=0.05)
    swalk_m = E.cobble_mat("sr_bs_sw", "#7a8291", "#687080", "#454c59", scale=0.82, rough=0.64, bump=0.14)
    curb_m = E.matte_mat("sr_bs_curb", "#929aa8", 0.72)
    tenji_m = E.matte_mat("sr_bs_tenji", "#d4a638", 0.66)
    dash_m = E.matte_mat("sr_bs_dash", "#e8edf5", 0.72)

    plane("sr_bs_under", -110, -110, 110, 110, -0.18, snow_m)
    E.bevel_box("sr_bs_road", (0.0, 6.5, -0.16), (114.0, 11.2, 0.12), road_m, bevel=0.02)
    E.bevel_box("sr_bs_sw_s", (0.0, -3.5, -0.08), (114.0, 8.9, 0.16), swalk_m, bevel=0.03)
    E.bevel_box("sr_bs_curb_s", (0.0, 0.96, -0.02), (114.0, 0.34, 0.12), curb_m, bevel=0.03)
    E.bevel_box("sr_bs_curb_n", (0.0, 12.04, -0.02), (114.0, 0.34, 0.12), curb_m, bevel=0.03)
    E.bevel_box("sr_bs_sw_n", (0.0, 15.2, -0.08), (114.0, 6.2, 0.16), swalk_m, bevel=0.03)

    # Tactile yellow Japanese tenji strip near South curb + road markings
    for tx in range(-30, 32, 2):
        E.bevel_box(f"sr_tenji_{tx}", (float(tx), 0.35, 0.005), (1.92, 0.42, 0.02), tenji_m, bevel=0.008)
    for dx in range(-48, 50, 7):
        box(f"sr_bs_dash_{dx}", (float(dx), 6.5, -0.092), (3.1, 0.22, 0.014), dash_m)

    # Subtle snow banks along curb corners & edges (clear of walking/sitting zone!)
    for sx, sy, sw, sd, sh in (
        (-9.5, 0.65, 3.2, 0.9, 0.20), (-5.8, -3.8, 2.2, 1.1, 0.24),
        (7.8, 0.65, 2.8, 0.9, 0.18), (8.6, -4.8, 2.8, 1.6, 0.26),
        (-11.0, 12.4, 4.5, 1.4, 0.28), (10.5, 12.4, 4.8, 1.4, 0.28),
    ):
        E.bevel_box(f"sr_sd_{sx:.1f}_{sy:.1f}", (sx, sy, sh * 0.4), (sw, sd, sh), snow_m, bevel=0.08)

    # ===== MAIN HERO PROPS: Glass Bus Stop Shelter & Glowing Japanese Vending Machine =====
    _build_shelter(x=-1.8, y=-2.7)
    _build_vending_machine(x=4.3, y=-3.25, z=0.0, yaw_deg=-16.0)

    # ===== CORNER JAPANESE HOUSE + FLANKING SHOPS (ZERO empty angles behind heroes!) =====
    E.build_cozy_house(
        "sr_house_main", (2.2, -13.4, 0.0), yaw=0.0,
        width=18.2, depth=8.2, wall_h=9.6,
        wall_col="#dcd5c8", roof_col="#2b3342", trim_col="#4a392f", door_col="#5b3b29",
        lit_strength=3.6, with_balcony=True, with_sign="#ffbe6b",
    )
    E.build_cozy_house(
        "sr_shop_left", (-16.2, -13.8, 0.0), yaw=0.0,
        width=14.4, depth=7.8, wall_h=8.8,
        wall_col="#cbd5e0", roof_col="#3a4558", trim_col="#3a3f4a", door_col="#4d3528",
        lit_strength=3.2, with_awning=True, with_sign="#ff9f5c",
    )
    E.build_cozy_house(
        "sr_shop_right", (19.6, -13.8, 0.0), yaw=0.0,
        width=13.8, depth=7.6, wall_h=9.2,
        wall_col="#e4c6b8", roof_col="#404a5c", trim_col="#4a3a33", door_col="#52372a",
        lit_strength=3.4, with_awning=True, with_balcony=True,
    )
    # Across-street townhouses for reverse/oblique depth
    for hx, wcol, rcol in ((-14.0, "#cad4e2", "#354052"), (2.0, "#d8cebe", "#3b3532"), (18.5, "#cfd9e4", "#313b4b")):
        E.build_cozy_house(f"sr_north_h_{hx:.0f}", (hx, 22.8, 0.0), yaw=180.0, width=13.0, depth=7.4, wall_h=9.0, wall_col=wcol, roof_col=rcol, lit_strength=3.0)

    # Guardrails across street + sidewalk streetlamps + utility poles & sagging powerlines
    for gx in (-18.0, -6.0, 6.0, 18.0):
        E.build_guardrail(f"sr_gr_n_{gx:.0f}", (gx - 4.75, 12.15), (gx + 4.75, 12.15))

    pole_tips = []
    for pidx, (px, py) in enumerate(((-12.5, -6.2), (10.8, -6.2), (28.0, -6.2))):
        ok, pos = reg.place(f"sr_pole_{pidx}", px, py, half_x=0.6, half_y=0.6, height=11.5)
        if ok:
            pole_tips.append(E.build_utility_pole(f"sr_pole_{pidx}", pos, h=11.5))
    E.build_overhead_wires("sr_wires_s", pole_tips, sag=0.82, thickness=0.032)

    for lidx, (lx, ly) in enumerate(((-10.5, -0.4), (11.5, -0.4), (-22.0, 12.4), (0.0, 12.4), (22.0, 12.4))):
        ok, pos = reg.place(f"sr_lamp_{lidx}", lx, ly, half_x=0.5, half_y=0.5, height=9.2)
        if ok:
            E.build_streetlamp(f"sr_lamp_{lidx}", pos, h=9.2, color="#ffd088", energy=380.0)

    # Snowy evergreens & hedges framing corners cleanly
    for tidx, (tx, ty, th, tr) in enumerate((
        (-9.4, -7.8, 9.2, 2.5), (12.8, -8.2, 9.6, 2.6),
        (-24.0, -8.0, 10.0, 2.8), (26.5, -8.0, 10.0, 2.8),
        (-8.2, 14.8, 9.4, 2.5), (11.8, 14.8, 9.2, 2.4),
    )):
        ok, pos = reg.place(f"sr_tree_{tidx}", tx, ty, half_x=1.4, half_y=1.4, height=th)
        if ok:
            E.build_layered_tree(f"sr_tree_{tidx}", pos, h=th, r=tr, leaf_col="#3a5e44", leaf_col2="#dbe8f8", seed=60 + tidx)

    for bx, by in ((-6.8, -7.9), (9.4, -8.0), (-2.0, -8.2)):
        ok, pos = reg.place(f"sr_bush_{bx:.1f}", bx, by, half_x=1.1, half_y=0.7, height=1.2)
        if ok:
            E.build_bush_cluster(f"sr_bush_{bx:.1f}", pos, scale=1.15, col="#3e6248", flowers="#eef4fc", seed=int(abs(bx * 7)))

    # Horizon backdrop (rolling winter hills + city skyline + warm bokeh orbs in Mist)
    E.build_horizon_backdrop("sr_hz", is_night=True, is_sunset=False, is_rain=False, radius_hills=68.0)
    bokeh_a = emit_mat("sr_bokeh_a", "#ffc978", 7.0)
    bokeh_b = emit_mat("sr_bokeh_b", "#8ec5ff", 5.5)
    for bi in range(18):
        ang = math.radians(-165 + bi * 20)
        br = 46.0 + (bi % 3) * 8.0
        bx, by = math.cos(ang) * br, math.sin(ang) * br
        bz = 2.2 + (bi % 4) * 1.4
        me_b = bpy.data.meshes.new(f"sr_bokeh_{bi}")
        bm_b = bmesh.new()
        bmesh.ops.create_icosphere(bm_b, subdivisions=1, radius=0.45)
        bm_b.to_mesh(me_b)
        bm_b.free()
        me_b.materials.append(bokeh_a if bi % 3 != 0 else bokeh_b)
        bob = _link(bpy.data.objects.new(f"sr_bokeh_{bi}", me_b))
        bob.location = (bx, by, bz)
        bob.visible_shadow = False

    # Cool winter moonlight rim sun + soft ambient evening bounce
    sun_ld = bpy.data.lights.new("sr_moon_sun", type="SUN")
    sun_ld.energy = 1.15
    sun_ld.color = E.srgb_lin("#8eb6ff")
    sun_ld.angle = math.radians(10.0)
    sun_ob = _link(bpy.data.objects.new("sr_moon_sun", sun_ld))
    sun_ob.rotation_euler = (-Vector((0.45, 0.55, 0.70)).normalized()).to_track_quat("-Z", "Y").to_euler()

    # Dynamic props for ep01_warm_can: cocoa can + steam, approaching bus + headlights, falling snow
    _build_cocoa_can_prop()
    _build_approaching_bus()
    _build_3d_snowflakes()

    print(
        f"[env_winter_bus_stop] PlacementRegistry: placed={len(reg.report['placed'])} adjusted={len(reg.report['adjusted'])} rejected={len(reg.report['rejected'])}",
        flush=True,
    )
    return reg.report
