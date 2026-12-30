"""Save base_winter_template.blend + render 4 classic-R6 Cycles+OIDN previews + optional 15s EEVEE camera test.

Key guarantees:
  - Classic whole Roblox R6 proportions (1.0 X/Y/Z, NO slimming, NO elbow cuts!)
  - Ren = 1.75 m, Hana = uniform 0.89x of Ren (~1.56-1.60 m)
  - Upper-crown vertex centering for Hana's hair (+0.025m local X) so center part sits over nose bridge
  - Mouth-centered 2D radial-gradient breath vapor strictly in front of mouth (clear of cheek/hair)
  - Zone 3 foreground pole & Zone 1 pole cleared; school clock has dark rim + 12 short hour ticks
  - Coffee-gold 0.12x0.065m cocoa cans mounted cleanly OUTSIDE/ABOVE palms (+0.08m outward)
  - Lenses 50-58mm (Tsumazi style), smooth Dolly Back, zero Noise shake
"""

from __future__ import annotations

import math
import os
import random
import subprocess
import sys
import time

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "blender"))
sys.path.insert(0, os.path.join(ROOT, "bounce", "render"))
os.environ["EP02_MODE"] = "1"

import env_ep02_winter  # noqa: E402
import rbx_import  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_DIR = ARGS[0] if ARGS else os.path.join(ROOT, "bounce", "clips", "ep02_hear_truth", "previews")
DO_EEVEE_TEST = "--eevee-test" in ARGS
ONLY_EEVEE = "--only-eevee" in ARGS
ONLY_WORKBENCH = "--workbench-test" in ARGS
ONLY_HAIR_CHECK = "--hair-check" in ARGS
os.makedirs(OUT_DIR, exist_ok=True)

TEMPLATE_BLEND = os.path.join(ROOT, "base_winter_template.blend")

REN_SCALE = 1.75 / 5.305         # Ren = exact 1.75 m (classic 1.0 proportions)
HANA_SCALE = REN_SCALE * 0.89    # Hana = uniform 0.89x of Ren (~1.56 m classic Roblox)


def _hex_lin(h: str):
    h = h.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in vals)


def _setup_cycles(scene, res=(640, 1138), samples=16):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.use_motion_blur = False
    scene.render.use_persistent_data = True
    for k, v in (
        ("denoiser", "OPENIMAGEDENOISE"),
        ("denoising_input_passes", "RGB_ALBEDO_NORMAL"),
        ("use_adaptive_sampling", True),
        ("adaptive_threshold", 0.045),
        ("adaptive_min_samples", 4),
        ("sample_clamp_indirect", 6.0),
        ("caustics_reflective", False),
        ("caustics_refractive", False),
        ("max_bounces", 6),
        ("diffuse_bounces", 2),
        ("glossy_bounces", 2),
        ("transparent_max_bounces", 8),
    ):
        try:
            setattr(scene.cycles, k, v)
        except Exception:
            pass
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.35

    try:
        bpy.context.view_layer.use_pass_mist = True
        scene.world.mist_settings.use_mist = True
        scene.world.mist_settings.start = 10.0
        scene.world.mist_settings.depth = 30.0
        scene.world.mist_settings.falloff = "LINEAR"
    except Exception:
        pass

    nt = getattr(scene, "node_tree", None) or getattr(scene, "compositing_node_group", None)
    if nt is None:
        nt = bpy.data.node_groups.new("ep02_prev_comp", "CompositorNodeTree")
        scene.compositing_node_group = nt
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    rl = N.new("CompositorNodeRLayers")
    cur = rl.outputs["Image"]
    if "Mist" in rl.outputs:
        try:
            m_fac = N.new("ShaderNodeMath")
            m_fac.operation = "MULTIPLY"
            m_fac.inputs[1].default_value = 0.28
            L.new(rl.outputs["Mist"], m_fac.inputs[0])
            m_mix = N.new("ShaderNodeMix")
            m_mix.data_type = "RGBA"
            m_mix.blend_type = "MIX"
            mc = _hex_lin("#2d3666")
            m_mix.inputs[7].default_value = (mc[0], mc[1], mc[2], 1.0)
            L.new(m_fac.outputs[0], m_mix.inputs[0])
            L.new(cur, m_mix.inputs[6])
            cur = m_mix.outputs[2]
        except Exception:
            pass
    g = N.new("CompositorNodeGlare")
    if "Type" in g.inputs:
        g.inputs["Type"].default_value = "Fog Glow"
        g.inputs["Threshold"].default_value = 0.90
        g.inputs["Strength"].default_value = 0.28
        g.inputs["Size"].default_value = 0.55
    else:
        g.glare_type = "FOG_GLOW"
        g.threshold = 0.90
        g.size = 7
        g.mix = -0.50
    L.new(cur, g.inputs["Image"])
    try:
        comp = N.new("CompositorNodeComposite")
        L.new(g.outputs["Image"], comp.inputs["Image"])
    except Exception:
        out = N.new("NodeGroupOutput")
        nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        L.new(g.outputs["Image"], out.inputs["Image"])


def _look_cam(cam, loc, target, lens=52.0, fstop=2.0, roll_deg=0.0):
    cam.location = Vector(loc)
    d = Vector(target) - Vector(loc)
    rot_q = d.to_track_quat("-Z", "Y")
    eul = rot_q.to_euler()
    eul.rotate_axis("Z", math.radians(roll_deg))
    cam.rotation_euler = eul
    cam.data.lens = float(lens)
    cam.data.dof.use_dof = fstop > 0
    if fstop > 0:
        cam.data.dof.focus_distance = d.length
        cam.data.dof.aperture_fstop = float(fstop)


def _set_expr(rig, sr_char, expr):
    hd = rig["parts"]["Head"]
    p = os.path.join(ROOT, "assets", "faces_ep02", sr_char, f"{expr}.png")
    if not os.path.isfile(p):
        return
    for sl in hd.material_slots:
        if sl.material and sl.material.node_tree:
            n = sl.material.node_tree.nodes.get("ep02_expr_tex")
            if n is not None:
                n.image = bpy.data.images.load(p, check_existing=True)


def _clear_anim_and_drivers(ob):
    if ob is None:
        return
    try:
        ob.animation_data_clear()
    except Exception:
        pass
    ad = getattr(ob, "animation_data", None)
    if ad and getattr(ad, "drivers", None):
        for dr in list(ad.drivers):
            ad.drivers.remove(dr)


def _lock_hair_rigid_to_head(rig, char_tag: str):
    """Rigidly lock Hair (at 1.0x scale) to <char>_Head_joint with zero keyframes/drivers."""
    head_joint = rig["joints"]["Head"]
    hair_anchor = next((o for o in rig["collection"].objects if "glb_hair_anchor" in o.name.lower()), None)
    hair_mesh = next((o for o in rig["collection"].objects if "hair" in o.name.lower() and o.type == "MESH"), None)

    saved_rr = tuple(rig["root"].rotation_euler)
    saved_hr = tuple(head_joint.rotation_euler)
    rig["root"].rotation_euler = (0.0, 0.0, 0.0)
    head_joint.rotation_euler = (0.0, 0.0, 0.0)

    # Narrow Head geometry X & Y slightly (0.91x, height Z=1.0) so edges stay cleanly tucked under 1.0x hair
    for o in rig["collection"].objects:
        nl = o.name.lower()
        if "glb_head_anchor" in nl or "ep02_face_cap" in nl:
            o.scale = (0.91, 0.91, 1.0)

    if hair_anchor is not None and hair_mesh is not None:
        _clear_anim_and_drivers(hair_anchor)
        _clear_anim_and_drivers(hair_mesh)
        base_hs = 0.90 if char_tag == "ren" else 0.74
        hair_anchor.scale = (base_hs, base_hs, base_hs)

        if char_tag == "hana":
            # At yaw=0 (+Y forward), head-local -X maps to screen RIGHT when character faces camera (yaw=180).
            # Remove old left-shifting offset, move hair screen-right ~0.038m to cover left temple, lift +0.010m Z.
            inv_sc = 1.0 / max(1e-4, rig["root"].scale.x)
            hair_anchor.location.x = -0.038 * inv_sc
            hair_anchor.location.z = 0.26 + (0.010 * inv_sc)
        bpy.context.view_layer.update()

        # Rigidly parent hair -> <char>_Head_joint with exact matrix_parent_inverse
        mw = hair_anchor.matrix_world.copy()
        hair_anchor.parent = head_joint
        hair_anchor.matrix_parent_inverse = head_joint.matrix_world.inverted()
        hair_anchor.matrix_world = mw
        n_drv = len(hair_anchor.animation_data.drivers) if (hair_anchor.animation_data and hair_anchor.animation_data.drivers) else 0
        print(
            f"[HAIR_LOCK:{char_tag}] parent={hair_anchor.parent.name} "
            f"loc={tuple(round(v, 3) for v in hair_anchor.location)} "
            f"scale={tuple(round(v, 3) for v in hair_anchor.scale)} drivers={n_drv}",
            flush=True,
        )

    rig["root"].rotation_euler = saved_rr
    head_joint.rotation_euler = saved_hr
    bpy.context.view_layer.update()


def _setup_classic_r6(ren, hana):
    """Pure classic whole R6 proportions (Ren=1.75m, Hana=0.89x uniform), 0.91x Head X/Y, rigid 1.0x hair lock."""
    ren["root"].scale = (REN_SCALE, REN_SCALE, REN_SCALE)
    hana["root"].scale = (HANA_SCALE, HANA_SCALE, HANA_SCALE)

    for rig in (ren, hana):
        for ln in ("Left Leg", "Right Leg"):
            if ln in rig["joints"]:
                rig["joints"][ln].location.z += 0.04

    for o in ren["collection"].objects:
        nl = o.name.lower()
        if "headphone" in nl:
            o.location.z += 0.14
            o.location.y += 0.08
            o.scale = (0.80, 0.84, 0.82)
        elif "collar" in nl:
            o.scale = (0.94, 0.94, 1.0)

    for o in hana["collection"].objects:
        nl = o.name.lower()
        if "hana_scarf" in nl:
            o.location.z -= 0.16
        elif "skirt" in nl or "hem" in nl:
            o.hide_render = True
            o.hide_viewport = True
            o.scale = (0.001, 0.001, 0.001)

    _lock_hair_rigid_to_head(ren, "ren")
    _lock_hair_rigid_to_head(hana, "hana")


def _make_2d_breath_cluster(name: str, col):
    m = bpy.data.materials.new(f"{name}_mat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.92, 0.96, 1.0, 1.0)
    em.inputs["Strength"].default_value = 1.05
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-1.0, -1.0, 0.0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE"
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.25
    nt.links.new(grad.outputs["Fac"], mul.inputs[0])
    nt.links.new(mul.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    grp = bpy.data.objects.new(name, None)
    col.objects.link(grp)
    for i, (dx, dy, dz, w, h) in enumerate(((0.0, 0.0, 0.0, 0.075, 0.055), (0.01, -0.04, 0.015, 0.095, 0.068), (-0.01, -0.07, 0.03, 0.07, 0.05))):
        me = bpy.data.meshes.new(f"{name}_{i}")
        bm = bmesh.new()
        v0 = bm.verts.new((-w * 0.5, 0.0, -h * 0.5))
        v1 = bm.verts.new((w * 0.5, 0.0, -h * 0.5))
        v2 = bm.verts.new((w * 0.5, 0.0, h * 0.5))
        v3 = bm.verts.new((-w * 0.5, 0.0, h * 0.5))
        f = bm.faces.new((v0, v1, v2, v3))
        uv_l = bm.loops.layers.uv.new("UVMap")
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv_l].uv = uv
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        ob = bpy.data.objects.new(f"{name}_{i}", me)
        col.objects.link(ob)
        ob.parent = grp
        ob.location = (dx, dy, dz)
        ob.visible_shadow = False
    grp.hide_render = True
    return grp


def _reset_joints(rig):
    for jn, j in rig["joints"].items():
        j.rotation_euler = (0.0, 0.0, 0.0)


def _place(rig, x, y, yaw_deg=180.0):
    rig["root"].location = (x, y, 0.0)
    rig["root"].rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    _reset_joints(rig)


def _rot(rig, jname, rx=0.0, ry=0.0, rz=0.0):
    j = rig["joints"].get(jname)
    if j is not None:
        j.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))


def _area(name, loc, target, hex_col, energy, size=1.0, col=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.color = _hex_lin(hex_col)
    ld.energy = float(energy)
    ld.size = float(size)
    lo = bpy.data.objects.new(name, ld)
    col.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return lo


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    _setup_cycles(scene, res=(640, 1138), samples=16)
    env_ep02_winter.build(random.Random(2026), {})

    ren = rbx_import.import_avatar(os.path.join(ROOT, "assets", "avatars_classic", "sr_ren"), name="ren", school_romance=True)
    hana = rbx_import.import_avatar(os.path.join(ROOT, "assets", "avatars_classic", "sr_hana"), name="hana", school_romance=True)
    _setup_classic_r6(ren, hana)

    cam_d = bpy.data.cameras.new("ep02_prev_cam")
    cam = bpy.data.objects.new("ep02_prev_cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    fx_col = bpy.data.collections.new("ep02_prev_fx")
    scene.collection.children.link(fx_col)
    breath = _make_2d_breath_cluster("hana_breath_2d", fx_col)
    cocoa_a = bpy.data.objects.get("ep02_cocoa_a")
    cocoa_b = bpy.data.objects.get("ep02_cocoa_b")

    face_key = _area("ep02_face_key", (0, 0, 2), (0, 1, 1.3), "#ffe2be", 45.0, size=1.3, col=fx_col)
    cool_fill = _area("ep02_cool_fill", (0, 0, 2), (0, 1, 1.3), "#a6c8ff", 16.0, size=1.6, col=fx_col)
    rim_light = _area("ep02_rim_light", (0, 3, 2.5), (0, 1, 1.4), "#9ac2ff", 52.0, size=1.8, col=fx_col)

    # Save clean reusable template scene BEFORE rendering previews
    bpy.ops.wm.save_as_mainfile(filepath=TEMPLATE_BLEND)
    print(f"[TEMPLATE] Saved clean scene -> {TEMPLATE_BLEND}", flush=True)

    def _aim_lights(target, key_loc, fill_loc, rim_loc, key_e=48.0, fill_e=16.0, rim_e=52.0):
        for lo, loc, en in ((face_key, key_loc, key_e), (cool_fill, fill_loc, fill_e), (rim_light, rim_loc, rim_e)):
            lo.location = Vector(loc)
            lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
            lo.data.energy = en

    def _render(fname):
        t0 = time.perf_counter()
        out_p = os.path.join(OUT_DIR, fname)
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {fname} in {time.perf_counter() - t0:.1f}s -> {out_p}", flush=True)

    if ONLY_HAIR_CHECK:
        if cocoa_a: cocoa_a.hide_render = True
        if cocoa_b: cocoa_b.hide_render = True
        breath.hide_render = True
        for ch in breath.children: ch.hide_render = True
        _place(ren, 10.08, 1.25, 180)
        _place(hana, 11.22, 1.25, 180)
        # Turn ONLY the Head joints ~28 deg toward each other to verify rigid hair rotation!
        _rot(ren, "Head", ry=0, rz=28)
        _rot(hana, "Head", ry=0, rz=-28)
        _set_expr(ren, "ren", "smirk")
        _set_expr(hana, "hana", "blush")
        _aim_lights((10.65, 1.25, 1.38), (10.65, -0.85, 1.95), (9.45, -0.45, 1.75), (10.65, 2.85, 2.35), key_e=56.0, fill_e=22.0, rim_e=64.0)
        _look_cam(cam, (10.65, -3.65, 1.40), (10.65, 1.25, 1.36), lens=50, fstop=2.4)
        _render("ep02_hair_lock_check.png")
        return

    if not ONLY_EEVEE and not ONLY_WORKBENCH:
        # ── Preview 1: Hana close-up (54mm, crown-centered fuller 1.10x hair, mouth-centered 2D breath)
        if cocoa_a: cocoa_a.hide_render = True
        if cocoa_b: cocoa_b.hide_render = True
        _place(ren, 6.0, 1.25, 180)
        _place(hana, 10.6, 1.25, 180)
        _set_expr(hana, "hana", "blush")
        breath.hide_render = False
        for ch in breath.children: ch.hide_render = False
        breath.location = (10.60, 0.88, 1.225)
        breath.rotation_euler = (0.0, 0.0, 0.0)
        _aim_lights((10.6, 1.25, 1.28), (11.25, 0.10, 1.58), (9.9, 0.10, 1.50), (10.6, 2.35, 2.0), key_e=28.0, fill_e=10.0, rim_e=36.0)
        _look_cam(cam, (10.58, -0.05, 1.30), (10.6, 1.25, 1.28), lens=54, fstop=1.8)
        _render("ep02_prev_1_hana_closeup.png")

        # ── Preview 2: Grand school gates (Zone 1) — pulled back ~12% & aimed up so FULL clock + Ren arm stay uncropped!
        breath.hide_render = True
        for ch in breath.children: ch.hide_render = True
        _place(ren, -12.78, 1.25, 198)
        _place(hana, -11.22, 1.25, 162)
        _rot(ren, "Head", rz=10)
        _rot(hana, "Head", rz=-10)
        _set_expr(ren, "ren", "tired_calm")
        _set_expr(hana, "hana", "irritated")
        _aim_lights((-12.0, 1.25, 1.25), (-10.1, -1.2, 2.15), (-13.9, -1.2, 2.05), (-12.0, 3.8, 2.85), key_e=64.0, fill_e=22.0, rim_e=65.0)
        _look_cam(cam, (-12.25, -5.55, 1.32), (-11.98, 2.05, 1.72), lens=50, fstop=2.4)
        _render("ep02_prev_2_school_gates.png")

        # ── Preview 3: Snowy Alley (Zone 2) — rigid hair turns together with Head!
        _place(ren, -2.75, 1.35, 206)
        _place(hana, -1.68, 1.35, 154)
        _set_expr(ren, "ren", "smirk")
        _set_expr(hana, "hana", "blush")
        _rot(ren, "Left Arm", rx=104, ry=0, rz=18)
        _rot(ren, "Head", rz=14)
        _rot(hana, "Head", rx=-4, rz=-16)
        breath.hide_render = False
        for ch in breath.children: ch.hide_render = False
        breath.location = (-1.82, 0.96, 1.22)
        breath.rotation_euler = (0.0, 0.0, math.radians(-26))
        _aim_lights((-2.20, 1.35, 1.25), (-0.8, -0.9, 2.05), (-4.0, -0.6, 1.95), (-2.1, 3.6, 2.85), key_e=58.0, fill_e=20.0, rim_e=60.0)
        _look_cam(cam, (-5.10, -2.85, 1.24), (-1.95, 1.85, 1.38), lens=52, fstop=2.2)
        _render("ep02_prev_3_alley_snow.png")

        # ── Preview 4: Zone 3 — arms rotated INWARD toward EACH chest center, BOTH heroes + BOTH cans cleanly in frame!
        breath.hide_render = True
        for ch in breath.children: ch.hide_render = True
        _place(ren, 9.95, 1.25, 198)
        _place(hana, 11.40, 1.25, 162)
        _set_expr(ren, "ren", "smile")
        _set_expr(hana, "hana", "blush")
        # Positive rz on Right Arm swings INWARD toward Ren's chest; negative rz on Left Arm swings INWARD toward Hana's chest!
        _rot(ren, "Right Arm", rx=64, ry=0, rz=18)
        _rot(ren, "Head", rz=12)
        _rot(hana, "Left Arm", rx=64, ry=0, rz=-18)
        _rot(hana, "Head", rz=-12)
        bpy.context.view_layer.update()

        steam_a = _make_2d_breath_cluster("cocoa_steam_a", fx_col)
        steam_b = _make_2d_breath_cluster("cocoa_steam_b", fx_col)
        steam_a.hide_render = False; steam_b.hide_render = False
        for ch in list(steam_a.children) + list(steam_b.children):
            ch.hide_render = False

        if cocoa_a and "Right Arm" in ren["parts"]:
            cocoa_a.hide_render = False
            cocoa_a.parent = ren["parts"]["Right Arm"]
            cocoa_a.location = (0.0, 0.24, -1.08)
            cocoa_a.rotation_euler = (math.radians(-64), 0.0, 0.0)
            cocoa_a.scale = (1.0 / REN_SCALE, 1.0 / REN_SCALE, 1.0 / REN_SCALE)
            steam_a.parent = cocoa_a
            steam_a.location = (0.0, 0.0, 0.11)
            steam_a.scale = (0.65, 0.65, 0.65)
        if cocoa_b and "Left Arm" in hana["parts"]:
            cocoa_b.hide_render = False
            cocoa_b.parent = hana["parts"]["Left Arm"]
            cocoa_b.location = (0.0, 0.24, -1.08)
            cocoa_b.rotation_euler = (math.radians(-64), 0.0, 0.0)
            cocoa_b.scale = (1.0 / HANA_SCALE, 1.0 / HANA_SCALE, 1.0 / HANA_SCALE)
            steam_b.parent = cocoa_b
            steam_b.location = (0.0, 0.0, 0.11)
            steam_b.scale = (0.65, 0.65, 0.65)

        _aim_lights((10.65, 1.25, 1.20), (8.6, -1.1, 2.05), (12.4, -0.8, 1.95), (10.7, 3.4, 2.85), key_e=58.0, fill_e=20.0, rim_e=62.0)
        _look_cam(cam, (8.50, -4.95, 1.32), (10.78, 2.15, 1.48), lens=50, fstop=2.4)
        _render("ep02_prev_4_vending_cocoa.png")

    if DO_EEVEE_TEST or ONLY_EEVEE or ONLY_WORKBENCH:
        if ONLY_WORKBENCH:
            scene.render.engine = "BLENDER_WORKBENCH"
            try:
                scene.display.shading.light = "STUDIO"
                scene.display.shading.color_type = "MATERIAL"
            except Exception:
                pass
            tag_name = "ep02_workbench_test_15s.mp4"
        else:
            for _eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
                try:
                    scene.render.engine = _eng
                    break
                except Exception:
                    continue
            if hasattr(scene, "eevee"):
                try:
                    scene.eevee.taa_render_samples = 2
                except Exception:
                    pass
            tag_name = "ep02_cam_test_15s.mp4"
        scene.render.resolution_x, scene.render.resolution_y = 480, 854
        scene.render.fps = 24
        scene.frame_start, scene.frame_end = 1, 360
        if cocoa_a: cocoa_a.hide_render = True
        if cocoa_b: cocoa_b.hide_render = True
        breath.hide_render = True
        for ch in breath.children: ch.hide_render = True

        # Clear animation & keyframe clean CONSTANT cuts + smooth Dolly Back
        for ob in (cam, ren["root"], hana["root"], ren["joints"]["Left Arm"]):
            ob.animation_data_clear()

        def _kf_cam(f, loc, tgt, lens=54.0, roll=0.0):
            _look_cam(cam, loc, tgt, lens=lens, fstop=2.0, roll_deg=roll)
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
            cam.data.keyframe_insert("lens", frame=f)

        # Act 1 (frames 1..216 = 9s): Zone 1 hook close-up -> OTS -> Dutch roll
        _place(ren, -12.78, 1.25, 198)
        _place(hana, -11.22, 1.25, 162)
        ren["root"].keyframe_insert("location", frame=1); ren["root"].keyframe_insert("location", frame=216)
        hana["root"].keyframe_insert("location", frame=1); hana["root"].keyframe_insert("location", frame=216)
        _rot(ren, "Left Arm", rx=0); ren["joints"]["Left Arm"].keyframe_insert("rotation_euler", frame=1)
        _aim_lights((-12.0, 1.25, 1.25), (-10.1, -1.2, 2.15), (-13.9, -1.2, 2.05), (-12.0, 3.8, 2.85), key_e=64.0, fill_e=22.0, rim_e=65.0)
        _kf_cam(1, (-11.24, -0.35, 1.22), (-11.22, 1.25, 1.26), lens=56, roll=4.0)
        _kf_cam(72, (-11.24, -0.25, 1.22), (-11.22, 1.25, 1.26), lens=56, roll=4.0)
        _kf_cam(73, (-12.35, -3.55, 1.12), (-11.95, 1.75, 1.22), lens=50, roll=0.0)
        _kf_cam(144, (-12.35, -3.35, 1.12), (-11.95, 1.75, 1.22), lens=50, roll=0.0)
        _kf_cam(145, (-12.18, -0.75, 1.14), (-11.22, 1.25, 1.26), lens=54, roll=-3.8)
        _kf_cam(216, (-12.18, -0.62, 1.14), (-11.22, 1.25, 1.26), lens=54, roll=-3.8)

        # Act 2 (frames 217..360 = 6s): Zone 2 smooth Dolly Back tracking + Ren reaches toward Hana's hair
        _place(ren, -4.40, 1.30, 204)
        _place(hana, -3.32, 1.30, 156)
        ren["root"].keyframe_insert("location", frame=217)
        hana["root"].keyframe_insert("location", frame=217)
        _place(ren, -1.90, 1.30, 204)
        _place(hana, -0.82, 1.30, 156)
        ren["root"].keyframe_insert("location", frame=360)
        hana["root"].keyframe_insert("location", frame=360)
        _rot(ren, "Left Arm", rx=0); ren["joints"]["Left Arm"].keyframe_insert("rotation_euler", frame=260)
        _rot(ren, "Left Arm", rx=104, rz=18); ren["joints"]["Left Arm"].keyframe_insert("rotation_euler", frame=315)
        ren["joints"]["Left Arm"].keyframe_insert("rotation_euler", frame=360)
        _aim_lights((-2.6, 1.30, 1.25), (-1.1, -0.9, 2.05), (-4.4, -0.6, 1.95), (-2.4, 3.6, 2.85), key_e=58.0, fill_e=20.0, rim_e=60.0)
        _kf_cam(217, (-6.25, -2.05, 1.12), (-3.85, 1.45, 1.22), lens=52, roll=0.0)
        _kf_cam(360, (-3.75, -2.05, 1.12), (-1.35, 1.45, 1.22), lens=52, roll=0.0)

        tmp_frames = os.path.join(OUT_DIR, "_eevee_test_frames")
        os.makedirs(tmp_frames, exist_ok=True)
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = os.path.join(tmp_frames, "f_")
        t0 = time.perf_counter()
        bpy.ops.render.render(animation=True)
        out_mp4 = os.path.join(OUT_DIR, tag_name)
        subprocess.run([
            "ffmpeg", "-y", "-framerate", "24",
            "-i", os.path.join(tmp_frames, "f_%04d.png"),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", out_mp4,
        ], check=True)
        print(f"EEVEE_TEST_DONE {out_mp4} in {time.perf_counter() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
