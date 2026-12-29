"""Mandatory Blender 3D & Visual Director QA Gate for town-story-engine.

Runs a full 100% segment audit inside headless Blender 5.2+ (1 launch per unique set):
  1) CAMERA_BLOCKED      Raycast from active camera to target head/torso/prop (ignores FX/snow/breath/volumes).
  2) BAD_FRAMING         Projects target actor 3D bbox via world_to_camera_view (offscreen / clipped / <6% or >85%).
  3) CROWD_CLUMP         Pairwise 3D distance check (< 0.75 m fails unless explicitly marked grab/hug/pair).
  4) HERO_ABSENT_INTRO   Verifies hero is visible & framed during first-person intro beats (first 10-20s).
  5) TARGET_MISSING      Verifies semantic target_actor mentioned in beat narration is visible & framed.
  6) TEXT_OBSCURED       Raycast check against wall/sign/text planes so actors never block readable text.
  7) BREATH_AFTER_OFF    Flags breath fog lingering on hero after "stopped making fog" beat.
  8) PHYSICS_*           Checks feet grounded on floor, seated contact (sit_hug), and head-to-torso attachment.

With --sheets, renders fast Workbench (or --engine eevee) 4x4 contact sheets covering ALL 100% segments.
Whenever a segment fails at u=0.05 or u=0.95, the sheet renders THAT EXACT failing u (not just u=0.5)!

Usage:
    python3 bounce/tools/qa_director.py bounce/clips/new_year_door --sheets
    python3 bounce/tools/qa_director.py bounce/clips/new_year_door --sheets --out-dir /tmp/qa_out
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def _find_blender():
    cands = [
        os.environ.get("BLENDER", ""),
        shutil.which("blender") or "",
        "/home/antigravity/tools/blender-5.2/blender",
        "/usr/local/bin/blender",
        "/usr/bin/blender",
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def _build_worker_script():
    """Return the Blender-embedded Python QA & Workbench contact-sheet runner."""
    return r'''
import json, math, os, sys, time
import bpy
import bmesh
from mathutils import Vector, Euler
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index("--") + 1:]
mani = json.load(open(argv[0], encoding="utf-8"))
clip_dir = mani["clip_dir"]
set_name = mani["set"]
look_name = mani.get("look", "night")
segs = mani["segments"]
do_sheets = bool(mani.get("sheets", False))
engine_mode = mani.get("engine", "workbench").lower()
res_w, res_h = [int(v) for v in mani.get("res", "360x640").split("x")]
sheet_dir = mani["sheet_dir"]
report_part = mani["report_part"]
breath_off_from = mani.get("breath_off_from")  # beat idx where hero breath must be off

RENDER_DIR = os.path.join(mani["root"], "bounce", "render")
CORE_DIR = os.path.join(mani["root"], "bounce", "core")
BLENDER_DIR = os.path.join(mani["root"], "blender")
for p in (RENDER_DIR, CORE_DIR, BLENDER_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

import sets as bsets
import rbx_import

# Build real geometry for this set ONCE (shared across all segments of this set!)
scene = bpy.context.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.resolution_x = res_w
scene.render.resolution_y = res_h
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

# Fast clear Workbench shading (material colors visible, max CPU speed!)
if engine_mode == "workbench":
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_backface_culling = False
    scene.display.shading.show_cavity = True
    scene.display.shading.show_object_outline = False
    scene.view_settings.view_transform = "Standard"
else:
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 2

if isinstance(look_name, dict):
    look_dict = dict(bsets.LOOKS.get("night", {}))
    look_dict.update(look_name)
    look_dict.setdefault("name", "night")
else:
    key = look_name or "night"
    look_dict = dict(bsets.LOOKS.get(key, bsets.LOOKS.get("night", {})))
    look_dict.setdefault("name", key)
bsets.build(set_name, scene, look_dict)

# Camera setup (matching blender_render.py VERTICAL sensor_fit!)
cam_d = bpy.data.cameras.new("qa_cam")
cam_d.sensor_fit = "VERTICAL"
cam_d.sensor_height = 24.0
cam_d.clip_start = 0.1
cam_d.clip_end = 5000.0
cam = bpy.data.objects.new("qa_cam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
cam.rotation_mode = "QUATERNION"

# Spawn all actors used by ANY segment on this set ONCE (matching cast -> avatars_classic)
all_actors = mani.get("actors") or {}
rigs = {}
av_base = os.path.join(mani["root"], "assets", "avatars_classic")
for aname, av in all_actors.items():
    adir = os.path.join(av_base, av)
    if not os.path.isdir(adir):
        adir = os.path.join(mani["root"], "assets", "avatars", av)
    if not os.path.isdir(adir):
        continue
    rig = rbx_import.import_avatar(adir, aname)
    if rig is not None:
        rigs[aname] = rig

# Match winter jacket outer boxes lightly for realistic WB colors & occlusion
for aname, rig in rigs.items():
    tor = rig["parts"].get("Torso")
    if tor is None:
        continue
    # Only tag actor meshes with actor_name for clean raycast ownership
    for ob in rig["collection"].objects:
        ob["qa_actor"] = aname

# Dynamic prop handles
GD_HINGE_L = bpy.data.objects.get("gd_hinge_l")
GD_HINGE_R = bpy.data.objects.get("gd_hinge_r")
FD_HINGE = bpy.data.objects.get("fd_hinge")
DYN_ROPE_OBJS = [o for o in bpy.data.objects if o.get("dyn_rope")]
DYN_WALL_V1 = [o for o in bpy.data.objects if o.get("dyn_wall") == 1]
DYN_WALL_V2 = [o for o in bpy.data.objects if o.get("dyn_wall") == 2]
DYN_BEAM_OBJS = [o for o in bpy.data.objects if o.get("dyn_beam")]
DYN_FW_OBJS = [o for o in bpy.data.objects if o.get("dyn_fw") or o.name.startswith(("ny_fw_", "ny_sq_fw", "ny_ed_fw"))]

# Mark FX/non-blocking meshes so raycast NEVER produces false CAMERA_BLOCKED
_FX_KEYWORDS = (
    "snow", "breath", "steam", "stm", "fog", "mist", "vol", "ray", "shaft", "beam",
    "spark", "aurora", "star", "sky", "fw_", "glare", "glow", "halo", "flame",
    "ny_pr_vol", "ny_sq_vol", "ny_lake_aurora", "pr_gold_ray", "pr_ceil_crack",
    "fd_mist", "fd_ab_mist", "ny_fw", "ny_sq_fw", "ny_ed_fw",
)

def _is_fx_or_transparent(ob):
    if ob is None or ob.type != "MESH":
        return True
    if ob.hide_viewport or ob.hide_render:
        return True
    nm = ob.name.lower()
    if ob.get("dyn_prop") or ob.get("dyn_beam") or ob.get("dyn_fw"):
        return True
    if any(k in nm for k in _FX_KEYWORDS):
        return True
    for ms in ob.material_slots:
        mat = ms.material
        if mat is None:
            continue
        if getattr(mat, "surface_render_method", "") == "BLENDED":
            return True
        if mat.use_nodes and mat.node_tree:
            for nd in mat.node_tree.nodes:
                if nd.type in ("BSDF_TRANSPARENT", "VOLUME_SCATTER", "VOLUME_PRINCIPLED"):
                    return True
    return False

def _cam_quat(pos, target, roll_deg):
    d = Vector(target) - Vector(pos)
    if d.length < 1e-4:
        d = Vector((0.0, -1.0, 0.0))
    q = d.to_track_quat("-Z", "Y")
    q = q @ Euler((0.0, 0.0, math.radians(roll_deg))).to_quaternion()
    return q

def _apply_actors_and_dyn(fr, data):
    fr_actors = fr.get("actors") or {}
    scales = data.get("actor_scales") or {}
    for aname, rig in rigs.items():
        st = fr_actors.get(aname)
        vis = bool(st is not None and st.get("vis", True))
        root_ob = rig["root"]
        if vis:
            sc = float(st.get("scale", scales.get(aname, 1.0)))
            root_ob.location = st["loc"]
            root_ob.rotation_euler = (0.0, 0.0, float(st["yaw"]))
            root_ob.scale = (sc, sc, sc)
            for part, e in (st.get("joints") or {}).items():
                j = rig["joints"].get(part)
                if j is not None:
                    j.rotation_euler = (float(e[0]), float(e[1]), float(e[2]))
        for ob in rig["collection"].objects:
            ob.hide_render = not vis
            ob.hide_viewport = not vis

    doors = fr.get("doors") or data.get("doors") or {}
    g_open = max(0.0, min(1.0, float(doors.get("gold", 0.0))))
    f_open = max(0.0, min(1.0, float(doors.get("frost", 0.0))))
    rope_on = bool(doors.get("rope", 0))
    if GD_HINGE_L is not None:
        GD_HINGE_L.rotation_euler = (0.0, 0.0, float(GD_HINGE_L.get("base_yaw", 0.0)) - math.radians(96.0 * g_open))
    if GD_HINGE_R is not None:
        GD_HINGE_R.rotation_euler = (0.0, 0.0, float(GD_HINGE_R.get("base_yaw", 0.0)) + math.radians(96.0 * g_open))
    if FD_HINGE is not None:
        FD_HINGE.rotation_euler = (0.0, 0.0, float(FD_HINGE.get("base_yaw", 0.0)) + math.radians(102.0 * f_open))
    for ro in DYN_ROPE_OBJS:
        ro.hide_render = not rope_on
        ro.hide_viewport = not rope_on
    wv = int(fr.get("wall_v", data.get("wall_v", 1)))
    for wo in DYN_WALL_V1:
        wo.hide_render = (wv != 1)
        wo.hide_viewport = (wv != 1)
    for wo in DYN_WALL_V2:
        wo.hide_render = (wv != 2)
        wo.hide_viewport = (wv != 2)
    beam_k = float(fr.get("beam", data.get("beam", 0.0)))
    for bo in DYN_BEAM_OBJS:
        hide_b = (beam_k <= 0.05) or (engine_mode == "workbench" and "gold_ray" in bo.name)
        bo.hide_render = hide_b
        bo.hide_viewport = hide_b
    fw_on = float(fr.get("fw", data.get("fw", 1.0))) > 0.1
    for fo in DYN_FW_OBJS:
        fo.hide_render = not fw_on
        fo.hide_viewport = not fw_on

def _actor_bbox_world(aname, fr_actors, scales):
    st = fr_actors.get(aname)
    if not st or not st.get("vis", True):
        return None
    sc = float(st.get("scale", scales.get(aname, 1.0)))
    lx, ly, lz = st["loc"]
    # Standard R6 world bbox (width 3.2 incl. arms * sc, depth 1.3 * sc, height 5.0 * sc)
    hw = 1.65 * sc
    hd = 0.72 * sc
    hh = 5.0 * sc
    # Account slightly for seated poses (torso low)
    if st.get("pose_tag") == "sit_hug":
        hh = 3.2 * sc
    pts = []
    for dx in (-hw, hw):
        for dy in (-hd, hd):
            for dz in (0.0, hh):
                pts.append(Vector((lx + dx, ly + dy, lz + dz)))
    return pts, Vector((lx, ly, lz + hh * 0.85)), Vector((lx, ly, lz + hh * 0.50))

def _raycast_filtered(depsgraph, origin, target, ignore_actors=(), ignore_objs=()):
    """Cast ray skipping FX/transparent/ignored objects until real solid blocker or target."""
    dvec = target - origin
    total_dist = dvec.length
    if total_dist < 0.05:
        return None, 0.0, None
    direction = dvec.normalized()
    cur = origin.copy()
    traveled = 0.0
    for _ in range(10):
        rem = total_dist - traveled
        if rem <= 0.12:
            return None, total_dist, None
        hit, loc, _norm, _idx, ob, _mat = scene.ray_cast(depsgraph, cur, direction, distance=rem - 0.08)
        if not hit or ob is None:
            return None, total_dist, None
        step = (loc - cur).length
        hit_dist = traveled + step
        skip = False
        if _is_fx_or_transparent(ob):
            skip = True
        if ob.name in ignore_objs:
            skip = True
        oa = ob.get("qa_actor")
        if oa and oa in ignore_actors:
            skip = True
        # Ignore cutaway outer walls behind camera (facing away)
        if "pr_front" in ob.name or "pr_back" in ob.name or "pr_left" in ob.name or "pr_right" in ob.name:
            if hit_dist < 1.2 and set_name == "ny_prison":
                skip = True
        if skip:
            cur = loc + direction * 0.08
            traveled = hit_dist + 0.08
            continue
        return ob.name, hit_dist, oa
    return None, total_dist, None

def _project_bbox_stats(bbox_pts):
    """Return (min_x, max_x, min_y, max_y, in_front_count, frac_area) in NDC [0..1]."""
    xs, ys, front = [], [], 0
    for p in bbox_pts:
        co = world_to_camera_view(scene, cam, p)
        if co.z > 0.05:
            front += 1
        xs.append(co.x)
        ys.append(co.y)
    mnx, mxx = min(xs), max(xs)
    mny, mxy = min(ys), max(ys)
    # Clipped intersection with [0..1]
    ix = max(0.0, min(1.0, mxx) - max(0.0, mnx))
    iy = max(0.0, min(1.0, mxy) - max(0.0, mny))
    area = ix * iy
    return mnx, mxx, mny, mxy, front, area

results = []
os.makedirs(sheet_dir, exist_ok=True)
t_set0 = time.perf_counter()

for seg in segs:
    idx = int(seg["seg_idx"])
    bp = seg["bake_path"]
    qa_meta = seg.get("qa_meta") or {}
    data = json.load(open(bp, encoding="utf-8"))
    frames = data.get("frames") or []
    if not frames:
        continue
    scales = data.get("actor_scales") or {}
    n_f = len(frames)
    check_us = [0.05, 0.50, 0.95]
    issues_all = []
    worst_u = 0.50
    worst_sev = 0

    for u in check_us:
        fi = max(0, min(n_f - 1, int(round(u * (n_f - 1)))))
        fr = frames[fi]
        _apply_actors_and_dyn(fr, data)
        c = fr["cam"]
        cpos = Vector(c["pos"])
        ctgt = Vector(c["target"])
        cam.location = cpos
        cam.rotation_quaternion = _cam_quat(cpos, ctgt, float(c.get("roll", 0.0)))
        cam.data.angle = math.radians(float(c.get("fov", 48.0)))
        cam.data.shift_x = float(c.get("sx", 0.0))
        cam.data.shift_y = float(c.get("sy", 0.0))
        depsgraph = bpy.context.evaluated_depsgraph_get()
        depsgraph.update()

        fr_actors = fr.get("actors") or {}
        vis_names = [an for an, st in fr_actors.items() if st.get("vis", True) and st["loc"][2] > -20]
        u_issues = []

        # Paired interaction exemption (grab_behind / hug / interact_pair)
        exempt_pairs = set()
        for pair in qa_meta.get("allow_close_pairs") or []:
            if len(pair) == 2:
                exempt_pairs.add(tuple(sorted(pair)))

        # 1) ANTI-CLUMPING (pairwise 3D < 0.75 m fails!)
        for ai in range(len(vis_names)):
            for bi in range(ai + 1, len(vis_names)):
                a, b = vis_names[ai], vis_names[bi]
                if tuple(sorted((a, b))) in exempt_pairs:
                    continue
                pa, pb = Vector(fr_actors[a]["loc"]), Vector(fr_actors[b]["loc"])
                dist = (pa - pb).length
                if dist < 0.75:
                    u_issues.append(("CROWD_CLUMP", 2, f"{a}&{b} dist={dist:.2f}m <0.75m"))

        # 2) HERO PRESENCE AUDIT (intro first 10-20s)
        if qa_meta.get("require_hero_intro") and "hero" not in vis_names:
            u_issues.append(("HERO_ABSENT_INTRO", 3, "hero missing in intro beat"))

        # 3) SEMANTIC TARGET ACTOR CHECK
        tgt_actor = qa_meta.get("target_actor")
        if tgt_actor:
            if tgt_actor not in vis_names:
                u_issues.append(("TARGET_MISSING", 3, f"target_actor={tgt_actor} not visible"))

        # 4) BREATH AFTER DAY 100 CHECK
        if breath_off_from is not None and idx >= breath_off_from:
            b_list = fr.get("breath") or []
            if "hero" in b_list:
                u_issues.append(("BREATH_AFTER_OFF", 2, "hero breath still ON after Day 100"))

        # 4b) BASIC 3D PHYSICS CHECKS (feet on floor, seated contact, head-torso attachment)
        if set_name != "ny_abyss":
            for an in vis_names:
                rig_p = rigs.get(an)
                if not rig_p:
                    continue
                st_a = fr_actors[an]
                sc_a = float(st_a.get("scale", scales.get(an, 1.0)))
                ptag = st_a.get("pose_tag", "")
                parts_d = rig_p.get("parts") or {}
                hd_ob = parts_d.get("Head")
                tr_ob = parts_d.get("Torso")
                if hd_ob is not None and tr_ob is not None:
                    hd_w = hd_ob.matrix_world.translation
                    tr_w = tr_ob.matrix_world.translation
                    ht_d = (hd_w - tr_w).length
                    if ht_d > 2.4 * sc_a or ht_d < 0.7 * sc_a:
                        u_issues.append(("PHYSICS_DETACHED", 3, f"{an} head-torso gap={ht_d:.2f} (sc={sc_a:.2f})"))
                # Grounding / seated contact (skip intentional airborne / emerging / falling beats)
                b_txt_l = seg.get("text", "").lower()
                is_aerial = (
                    ptag in ("fall_back", "slip_fall", "climb_out")
                    or "hit a frozen floor" in b_txt_l
                    or "flew backward" in b_txt_l
                    or "slipped straight" in b_txt_l
                    or "practice the countdown" in b_txt_l
                )
                if not is_aerial:
                    leg_zs = []
                    for lnm in ("Left Leg", "Right Leg", "Torso" if ptag == "sit_hug" else ""):
                        if not lnm:
                            continue
                        lob = parts_d.get(lnm)
                        if lob is not None:
                            for corner in lob.bound_box:
                                leg_zs.append((lob.matrix_world @ Vector(corner)).z)
                    if leg_zs:
                        min_z = min(leg_zs)
                        if ptag == "sit_hug":
                            if min_z > 0.55 or min_z < -0.85:
                                u_issues.append(("PHYSICS_SIT_FLOAT", 3, f"{an} sit min_z={min_z:.2f}"))
                        else:
                            if min_z > 0.52:
                                u_issues.append(("PHYSICS_FLOATING", 3, f"{an} feet min_z={min_z:.2f} > 0.52"))
                            elif min_z < -0.60:
                                u_issues.append(("PHYSICS_SUNKEN", 3, f"{an} feet min_z={min_z:.2f} < -0.60"))

        # 5) RAYCAST LINE-OF-SIGHT TO TARGET ACTOR & MAIN OBJECT
        primary_actor = tgt_actor if (tgt_actor and tgt_actor in vis_names) else ("hero" if "hero" in vis_names else (vis_names[0] if vis_names else None))
        is_text_insert = bool(qa_meta.get("text_insert"))
        is_ecu = bool(qa_meta.get("is_ecu"))
        is_empty_ok = bool(qa_meta.get("allow_empty"))

        if primary_actor and not is_text_insert:
            bb = _actor_bbox_world(primary_actor, fr_actors, scales)
            if bb is not None:
                pts, head_pt, torso_pt = bb
                # Allow paired grabber in close-up grab shots? Check hard close blocker (< 0.8m) for EVERYBODY!
                for lbl, tgt_p in (("head", head_pt), ("torso", torso_pt)):
                    hit_nm, hit_d, hit_ac = _raycast_filtered(depsgraph, cpos, tgt_p, ignore_actors=(primary_actor,))
                    if hit_nm is not None:
                        if hit_d < 0.8:
                            u_issues.append(("CAMERA_BLOCKED", 4, f"{lbl} blocked CLOSE by {hit_nm} @ {hit_d:.2f}m"))
                        elif hit_ac is not None and (tuple(sorted((primary_actor, hit_ac))) not in exempt_pairs):
                            u_issues.append(("CAMERA_BLOCKED", 3, f"{lbl} blocked by actor {hit_ac} ({hit_nm}) @ {hit_d:.2f}m"))
                        elif hit_ac is None and hit_d < (tgt_p - cpos).length - 0.6:
                            # Solid prop/wall/tree/lamp between camera and target!
                            is_emerging_ground = (lbl == "torso" and fr_actors[primary_actor].get("pose_tag") == "climb_out" and "cobble" in hit_nm.lower())
                            if not ("ny_pr_glass_wall" in hit_nm) and not is_emerging_ground:
                                u_issues.append(("CAMERA_BLOCKED", 3, f"{lbl} occluded by {hit_nm} @ {hit_d:.2f}m"))

                # 6) FRAMING / SCREEN-SPACE CHECK
                mnx, mxx, mny, mxy, front, area = _project_bbox_stats(pts)
                if front == 0 or area <= 0.01:
                    u_issues.append(("BAD_FRAMING", 3, f"{primary_actor} offscreen (area={area:.3f})"))
                else:
                    if not is_ecu:
                        if area < 0.06 and not is_empty_ok:
                            u_issues.append(("BAD_FRAMING", 2, f"{primary_actor} too small ({area*100:.1f}% < 6%)"))
                        if area > 0.85:
                            u_issues.append(("BAD_FRAMING", 3, f"{primary_actor} too close/inside cam ({area*100:.1f}% > 85%)"))
                        # Head top cropped check on wide/medium
                        hc = world_to_camera_view(scene, cam, head_pt)
                        if (hc.z > 0.1) and (hc.y > 1.03 or hc.y < -0.02 or hc.x < -0.02 or hc.x > 1.02) and (not qa_meta.get("allow_low_feet")):
                            u_issues.append(("BAD_FRAMING", 2, f"{primary_actor} head clipped ({hc.x:.2f},{hc.y:.2f})"))
                        # SUBTITLE_OVER_FACE: lower Shorts/Count subtitle band sits at NDC y in [0.04, 0.26]
                        if (hc.z > 0.1) and (0.12 <= hc.x <= 0.88) and (0.04 <= hc.y <= 0.26) and (not qa_meta.get("allow_low_feet")):
                            u_issues.append(("SUBTITLE_OVER_FACE", 3, f"{primary_actor} face in subtitle zone ({hc.x:.2f},{hc.y:.2f})"))
        else:
            # No primary actor or text insert -> check LOS to camera target (e.g., doors or prison wall text!)
            hit_nm, hit_d, hit_ac = _raycast_filtered(depsgraph, cpos, ctgt, ignore_objs=("ny_pr_glass_wall_v1", "ny_pr_glass_wall_v2"))
            if hit_nm is not None and hit_d < 0.8:
                u_issues.append(("CAMERA_BLOCKED", 4, f"lens blocked by {hit_nm} @ {hit_d:.2f}m"))
            if is_text_insert:
                # Check 3 points along the readable wall text band around camera target
                for ox in (-2.2, 0.0, 2.2):
                    tp = Vector((ctgt.x + ox, ctgt.y, ctgt.z))
                    h2, d2, a2 = _raycast_filtered(depsgraph, cpos, tp, ignore_objs=("ny_pr_glass_wall_v1", "ny_pr_glass_wall_v2"))
                    if h2 is not None and a2 is not None and d2 < (tp - cpos).length - 0.35:
                        u_issues.append(("TEXT_OBSCURED", 3, f"text x={tp.x:.1f} blocked by {a2} ({h2})"))

        # Check near-camera actor fly-through even if NOT primary actor (zero jacket fly-ins!)
        for an in vis_names:
            ap = Vector(fr_actors[an]["loc"])
            # Torso/head sphere distance to camera
            sc = float(fr_actors[an].get("scale", scales.get(an, 1.0)))
            dist_h = (cpos - (ap + Vector((0, 0, 3.8 * sc)))).length
            dist_t = (cpos - (ap + Vector((0, 0, 2.6 * sc)))).length
            if min(dist_h, dist_t) < 1.15 and not is_ecu:
                u_issues.append(("CAMERA_BLOCKED", 4, f"camera inside/grazing {an} ({min(dist_h,dist_t):.2f}m)"))

        if u_issues:
            max_sev = max(sv for _, sv, _ in u_issues)
            if max_sev > worst_sev or (max_sev == worst_sev and abs(u - 0.5) < abs(worst_u - 0.5)):
                worst_sev = max_sev
                worst_u = u
            for code, sev, msg in u_issues:
                issues_all.append({"u": u, "code": code, "msg": msg})

    # Deduplicate same code+msg prefix concisely
    seen = set()
    dedup = []
    for it in issues_all:
        k = (it["code"], it["msg"].split("@")[0].strip())
        if k not in seen:
            seen.add(k)
            dedup.append(it)

    status = "FAIL" if dedup else "PASS"
    tile_path = None
    if do_sheets:
        # Render the WORST FAILING u if FAIL, otherwise u=0.50!
        ru = worst_u if dedup else 0.50
        fi = max(0, min(n_f - 1, int(round(ru * (n_f - 1)))))
        fr = frames[fi]
        _apply_actors_and_dyn(fr, data)
        c = fr["cam"]
        cpos, ctgt = Vector(c["pos"]), Vector(c["target"])
        cam.location = cpos
        cam.rotation_quaternion = _cam_quat(cpos, ctgt, float(c.get("roll", 0.0)))
        cam.data.angle = math.radians(float(c.get("fov", 48.0)))
        cam.data.shift_x = float(c.get("sx", 0.0))
        cam.data.shift_y = float(c.get("sy", 0.0))
        tile_path = os.path.join(sheet_dir, f"seg_{idx:03d}.png")
        scene.render.filepath = tile_path
        bpy.ops.render.render(write_still=True)

    results.append({
        "seg_idx": idx,
        "set": set_name,
        "status": status,
        "render_u": round(worst_u if dedup else 0.50, 2),
        "issues": dedup,
        "tile": tile_path,
        "text": seg.get("text", "")[:46],
    })

json.dump(results, open(report_part, "w", encoding="utf-8"), indent=2)
print(f"QA_SET_DONE set={set_name} segs={len(segs)} fail={sum(1 for r in results if r['status']=='FAIL')} dt={time.perf_counter()-t_set0:.2f}s", flush=True)
'''


def _infer_qa_meta(idx, beat, set_name):
    """Infer semantic QA rules from beat narration & dir spec (works for any clip!)."""
    text = (beat.get("text") or "").lower()
    d = beat.get("dir") or {}
    explicit = dict(d.get("qa") or {})
    meta = {
        "allow_close_pairs": [],
        "require_hero_intro": False,
        "target_actor": explicit.get("target_actor"),
        "text_insert": bool(explicit.get("text_insert", False)),
        "is_ecu": bool(explicit.get("is_ecu", False)),
        "allow_empty": bool(explicit.get("allow_empty", d.get("empty_actors", False))),
        "allow_low_feet": bool(explicit.get("allow_low_feet", False)),
    }
    if d.get("grab_behind"):
        g = d["grab_behind"]
        meta["allow_close_pairs"].append([g["victim"], g["grabber"]])
    for p in d.get("allow_close_pairs") or []:
        meta["allow_close_pairs"].append(list(p))
    # Auto-detect tight FOV shots (<= 40 deg) as intentional ECU/insert
    cams = d.get("cams") or []
    if cams and all(float(c.get("fov", 50)) <= 40.0 for c in cams):
        meta["is_ecu"] = True
    # Auto-flag wall reading text inserts
    if set_name == "ny_prison" and any(k in text for k in (
        "scratches", "names", "thirty names", "crossed out", "tiny lines", "days",
        "three hundred sixty five", "one sentence", "warm for the rest", "last name was leo",
        "sorry", "scratched my name", "scratched one line",
    )) and "hit a frozen" not in text and "day three hundred sixty five" not in text:
        meta["text_insert"] = True
    # Semantic target_actor hints (can be overridden via beat["dir"]["qa"]["target_actor"])
    if meta["target_actor"] is None:
        if "mom" in text and "cocoa" in text:
            meta["target_actor"] = "mom"
        elif "his dad waved" in text or ("dad" in text and "waved" in text):
            meta["target_actor"] = "dad"
        elif "old people" in text:
            meta["target_actor"] = "elder"
        elif "little kid stood" in text:
            meta["target_actor"] = "kid"
        elif "leo stood" in text or "leo slipped" in text or "he slipped straight" in text:
            meta["target_actor"] = "leo"
    return meta


def _build_contact_sheets(all_results, out_dir, cols=4, rows=4, tw=300, th=533):
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(out_dir, exist_ok=True)
    for old_s in glob.glob(os.path.join(out_dir, "qa_sheet_*.png")):
        os.remove(old_s)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except Exception:
        font = ImageFont.load_default()
        font_sm = font

    per_sheet = cols * rows
    pad = 6
    hdr_h = 38
    sheet_paths = []
    ordered = sorted(all_results, key=lambda x: x["seg_idx"])
    for si in range(0, len(ordered), per_sheet):
        chunk = ordered[si: si + per_sheet]
        sheet_no = si // per_sheet + 1
        canvas = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + hdr_h) + (rows + 1) * pad), (14, 18, 28))
        draw = ImageDraw.Draw(canvas)
        for k, item in enumerate(chunk):
            r, c = divmod(k, cols)
            x = pad + c * (tw + pad)
            y = pad + r * (th + hdr_h + pad)
            is_fail = item["status"] == "FAIL"
            bg = (115, 22, 28) if is_fail else (18, 72, 46)
            fg = (255, 210, 210) if is_fail else (180, 255, 210)
            draw.rectangle([x, y, x + tw, y + hdr_h], fill=bg)
            codes = ",".join(sorted({it["code"] for it in item["issues"]})) if is_fail else "OK"
            draw.text((x + 5, y + 3), f"#{item['seg_idx']:02d} [{item['status']}] {item['set']} u={item['render_u']:.2f}", fill=fg, font=font)
            draw.text((x + 5, y + 20), f"{codes[:36]}", fill=(255, 240, 175) if is_fail else (210, 235, 225), font=font_sm)
            tp = item.get("tile")
            if tp and os.path.isfile(tp):
                im = Image.open(tp).convert("RGB").resize((tw, th), Image.Resampling.BILINEAR)
                canvas.paste(im, (x, y + hdr_h))
                if is_fail:
                    draw.rectangle([x, y + hdr_h, x + tw - 1, y + hdr_h + th - 1], outline=(255, 70, 70), width=3)
        sp = os.path.join(out_dir, f"qa_sheet_{sheet_no:02d}.png")
        canvas.save(sp, "PNG")
        sheet_paths.append(sp)
    return sheet_paths


def check_subtitle_over_face(fx, fy, fz, is_ecu=False, y_lo=0.04, y_hi=0.26):
    """Return True if projected face coordinates (NDC, y=0 bottom) fall inside the lower subtitle band."""
    if fz <= 0.1:
        return False
    hi = y_hi + (0.02 if is_ecu else 0.0)
    return (0.12 <= fx <= 0.88) and (y_lo <= fy <= hi)


def detect_camera_sticking(cam_samples, min_run=3, pos_eps=1.8, angle_eps_deg=10.0, fov_eps=5.0):
    """Detect 3+ consecutive segments on the same set holding virtually the same camera angle.

    cam_samples: list of dicts {'seg_idx', 'set', 'pos', 'target', 'fov'} ordered by seg_idx.
    Returns list of warning dicts {'segs': [i0..ik], 'set': set_name, 'run_len': k}.
    """
    import math as _m

    def _dir(s):
        vx = s["target"][0] - s["pos"][0]
        vy = s["target"][1] - s["pos"][1]
        vz = s["target"][2] - s["pos"][2]
        ln = _m.sqrt(vx * vx + vy * vy + vz * vz) or 1.0
        return (vx / ln, vy / ln, vz / ln)

    def _similar(a, b):
        if a["set"] != b["set"]:
            return False
        dp = _m.sqrt(sum((a["pos"][k] - b["pos"][k]) ** 2 for k in range(3)))
        da, db = _dir(a), _dir(b)
        dot = max(-1.0, min(1.0, sum(da[k] * db[k] for k in range(3))))
        ang = _m.degrees(_m.acos(dot))
        df = abs(float(a.get("fov", 48.0)) - float(b.get("fov", 48.0)))
        return dp <= pos_eps and ang <= angle_eps_deg and df <= fov_eps

    warnings = []
    if len(cam_samples) < min_run:
        return warnings
    run = [cam_samples[0]]
    for s in cam_samples[1:]:
        if _similar(run[-1], s):
            run.append(s)
        else:
            if len(run) >= min_run:
                warnings.append({"code": "CAMERA_STUCK", "set": run[0]["set"], "segs": [x["seg_idx"] for x in run], "run_len": len(run)})
            run = [s]
    if len(run) >= min_run:
        warnings.append({"code": "CAMERA_STUCK", "set": run[0]["set"], "segs": [x["seg_idx"] for x in run], "run_len": len(run)})
    return warnings


def pick_lookdev_segments(beats, segs_root, max_shots=6):
    """Pick 4-6 representative baked segments spanning unique sets/moods for Stage 0 --lookdev EEVEE check."""
    chosen = []
    seen_sets = set()
    available = []
    for idx, b in enumerate(beats):
        bp = os.path.join(segs_root, str(idx), "bake.json")
        if not os.path.isfile(bp):
            continue
        sn = b.get("set", "baseplate")
        available.append((idx, sn, bp, b.get("text", "")))
    # Pass 1: one representative per unique set (prefer mid-list shots where actors/props are active)
    by_set = {}
    for item in available:
        by_set.setdefault(item[1], []).append(item)
    for sn, items in by_set.items():
        if len(chosen) >= max_shots:
            break
        pick = items[len(items) // 2]
        chosen.append(pick)
        seen_sets.add(sn)
    # Pass 2: if fewer than 4 shots, fill evenly from remaining beats to hit 4..max_shots
    if len(chosen) < min(4, len(available)):
        chosen_ids = {c[0] for c in chosen}
        rem = [it for it in available if it[0] not in chosen_ids]
        while len(chosen) < min(max_shots, len(available)) and rem:
            pos = len(rem) // 2
            chosen.append(rem.pop(pos))
    chosen.sort(key=lambda x: x[0])
    return chosen


def run_lookdev(clip_dir, blender, beats, out_dir, res="360x640", samples=6, forced_indices=None):
    """Stage 0 --lookdev: render 4-6 static real EEVEE frames into one lookdev_grid.png before full animation."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    os.makedirs(out_dir, exist_ok=True)
    if forced_indices:
        picks = []
        segs_root = os.path.join(clip_dir, "segs")
        for idx in forced_indices[:6]:
            if 0 <= int(idx) < len(beats):
                bp = os.path.join(segs_root, str(idx), "bake.json")
                if os.path.isfile(bp):
                    b = beats[int(idx)]
                    picks.append((int(idx), b.get("set", "baseplate"), bp, b.get("text", "")))
    else:
        picks = pick_lookdev_segments(beats, os.path.join(clip_dir, "segs"), max_shots=6)
    if not picks:
        sys.exit("ERROR: No baked segments found for --lookdev")

    renderer_py = os.path.join(ROOT, "bounce", "render", "blender_render.py")
    tiles = []
    meta = []
    t0_all = time.perf_counter()
    for idx, sn, bp, txt in picks:
        data = json.load(open(bp, encoding="utf-8"))
        n_f = len(data.get("frames") or [])
        fi = max(1, min(n_f, n_f // 2 + 1))
        od = os.path.join(out_dir, f"_ld_{idx:03d}")
        os.makedirs(od, exist_ok=True)
        cmd = [
            blender, "-b", "--python-exit-code", "1",
            "--python", renderer_py, "--",
            bp, od, "--res", res, "--samples", str(samples), "--frames", f"{fi}-{fi}",
        ]
        ts = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True)
        dt = time.perf_counter() - ts
        if r.returncode != 0:
            print(r.stderr[-1200:])
            sys.exit(f"Lookdev EEVEE failed on seg #{idx} [{sn}]")
        pngs = sorted(f for f in os.listdir(od) if f.endswith(".png"))
        im = Image.open(os.path.join(od, pngs[0])).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        sat = float((arr.max(axis=2) - arr.min(axis=2)).mean())
        lbl = f"#{idx:02d} [{sn}] s={sat:.1f} {dt:.1f}s"
        tiles.append((lbl, im))
        meta.append({"seg_idx": idx, "set": sn, "frame": fi, "sat": round(sat, 2), "sec": round(dt, 2), "text": txt[:48]})
        print(f"  [LOOKDEV OK] {lbl}", flush=True)

    tw, th = [int(v) for v in res.lower().split("x")]
    cols = min(3, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    pad, hh = 8, 32
    grid = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + hh) + (rows + 1) * pad), (14, 18, 28))
    dr = ImageDraw.Draw(grid)
    try:
        fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except Exception:
        fnt = ImageFont.load_default()
    for k, (lbl, im) in enumerate(tiles):
        rr, cc = divmod(k, cols)
        x = pad + cc * (tw + pad)
        y = pad + rr * (th + hh + pad)
        dr.rectangle([x, y, x + tw, y + hh], fill=(22, 68, 46))
        dr.text((x + 6, y + 7), lbl, fill=(225, 255, 235), font=fnt)
        grid.paste(im.resize((tw, th), Image.Resampling.BILINEAR), (x, y + hh))

    grid_p = os.path.join(out_dir, "lookdev_grid.png")
    grid.save(grid_p, "PNG")
    rep_p = os.path.join(out_dir, "lookdev_report.json")
    json.dump({"shots": meta, "grid": grid_p, "elapsed_sec": round(time.perf_counter() - t0_all, 2)}, open(rep_p, "w", encoding="utf-8"), indent=2)
    print(f"=== LOOKDEV COMPLETE ({len(tiles)} EEVEE shots, {time.perf_counter() - t0_all:.1f}s) -> {grid_p} ===")
    return grid_p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip_dir", help="Path to bounce/clips/<clip>")
    ap.add_argument("--sheets", action="store_true", help="Render fast contact sheets of ALL segments")
    ap.add_argument("--lookdev", action="store_true", help="Stage 0: render 4-6 static real EEVEE lookdev frames into one grid")
    ap.add_argument("--lookdev-samples", type=int, default=6, help="EEVEE samples for --lookdev mode")
    ap.add_argument("--res", default="360x640", help="Tile resolution for contact sheets / lookdev")
    ap.add_argument("--engine", default="workbench", choices=["workbench", "eevee"])
    ap.add_argument("--out-dir", default=None, help="Override qa_sheets / lookdev output directory")
    ap.add_argument("--only-sets", default="", help="Optional comma-separated set filter")
    args = ap.parse_args()

    clip_dir = os.path.abspath(args.clip_dir)
    blender = _find_blender()
    if not blender:
        sys.exit("ERROR: Blender not found (set BLENDER env or install Blender 5.2+)")

    plan = json.load(open(os.path.join(clip_dir, "plan.json"), encoding="utf-8"))
    beats = plan.get("beats") or []
    cast = plan.get("cast") or {}
    only_sets = {s.strip() for s in args.only_sets.split(",") if s.strip()}

    if args.lookdev:
        ld_dir = os.path.abspath(args.out_dir or os.path.join(clip_dir, "lookdev"))
        run_lookdev(clip_dir, blender, beats, ld_dir, res=args.res, samples=args.lookdev_samples, forced_indices=plan.get("lookdev_indices"))
        sys.exit(0)

    # First-person intro hero check (first ~12s or beat 0..2 when story uses "I " narration)
    intro_req = set()
    if any(" i " in (" " + (b.get("text") or "").lower() + " ") or (b.get("text") or "").lower().startswith(("i'", "i ")) for b in beats[:10]):
        intro_req = {0, 1, 2, 3}

    # Breath-off cutoff detection ("breath stopped making fog")
    breath_off_from = None
    for i, b in enumerate(beats):
        if "breath stopped" in (b.get("text") or "").lower():
            breath_off_from = i
            break

    sheet_dir = os.path.abspath(args.out_dir or os.path.join(clip_dir, "qa_sheets"))
    tile_dir = os.path.join(sheet_dir, "_tiles")
    os.makedirs(tile_dir, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(prefix="qa_dir_")

    by_set = {}
    cam_samples = []
    for idx, b in enumerate(beats):
        bp = os.path.join(clip_dir, "segs", str(idx), "bake.json")
        if not os.path.isfile(bp):
            continue
        d = json.load(open(bp, encoding="utf-8"))
        sname = d.get("set", b.get("set", "baseplate"))
        if only_sets and sname not in only_sets:
            continue
        frs = d.get("frames") or []
        if frs and "cam" in frs[len(frs) // 2]:
            mc = frs[len(frs) // 2]["cam"]
            cam_samples.append({"seg_idx": idx, "set": sname, "pos": mc["pos"], "target": mc["target"], "fov": float(mc.get("fov", 48.0))})
        qa_meta = _infer_qa_meta(idx, b, sname)
        if idx in intro_req:
            qa_meta["require_hero_intro"] = True
        ent = by_set.setdefault(sname, {
            "root": ROOT, "clip_dir": clip_dir, "set": sname,
            "look": d.get("look", "night"), "actors": {},
            "sheets": bool(args.sheets), "engine": args.engine,
            "res": args.res, "sheet_dir": tile_dir,
            "breath_off_from": breath_off_from, "segments": [],
        })
        for aname, av in (d.get("actors") or {}).items():
            ent["actors"][aname] = av
        for aname, av in cast.items():
            if aname not in ent["actors"]:
                ent["actors"][aname] = av
        ent["segments"].append({
            "seg_idx": idx, "bake_path": bp, "text": b.get("text", ""), "qa_meta": qa_meta,
        })

    worker_py = os.path.join(tmp_dir, "qa_worker.py")
    open(worker_py, "w", encoding="utf-8").write(_build_worker_script())

    all_results = []
    t0 = time.perf_counter()
    try:
        for sname, mani in by_set.items():
            mp = os.path.join(tmp_dir, f"mani_{sname}.json")
            rp = os.path.join(tmp_dir, f"rep_{sname}.json")
            mani["report_part"] = rp
            json.dump(mani, open(mp, "w", encoding="utf-8"))
            print(f"[QA] scanning set={sname} ({len(mani['segments'])} segs, engine={args.engine})...", flush=True)
            r = subprocess.run([
                blender, "--background", "--python-exit-code", "1",
                "--python", worker_py, "--", mp,
            ], capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stdout[-2500:])
                print(r.stderr[-2500:])
                sys.exit(f"QA Blender failed on set {sname} (EXIT {r.returncode})")
            for ln in r.stdout.splitlines():
                if ln.startswith("QA_SET_DONE"):
                    print(" ", ln, flush=True)
            all_results.extend(json.load(open(rp, encoding="utf-8")))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    all_results.sort(key=lambda x: x["seg_idx"])
    fails = [r for r in all_results if r["status"] == "FAIL"]
    by_code = {}
    for r in fails:
        for it in r["issues"]:
            by_code[it["code"]] = by_code.get(it["code"], 0) + 1

    cam_samples.sort(key=lambda x: x["seg_idx"])
    cam_warnings = detect_camera_sticking(cam_samples)

    sheet_paths = []
    if args.sheets and all_results:
        sheet_paths = _build_contact_sheets(all_results, sheet_dir)

    report = {
        "clip": os.path.basename(clip_dir),
        "total": len(all_results),
        "pass_count": len(all_results) - len(fails),
        "fail_count": len(fails),
        "all_pass": len(fails) == 0,
        "fail_by_code": by_code,
        "warnings": cam_warnings,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "sheets": sheet_paths,
        "segments": all_results,
    }
    rep_path = os.path.join(clip_dir, "qa_report.json")
    json.dump(report, open(rep_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    print(f"\n=== QA DIRECTOR REPORT ({report['pass_count']}/{report['total']} PASS, {report['fail_count']} FAIL, {report['elapsed_sec']}s) ===")
    if by_code:
        print("  FAIL codes:", by_code)
    for w in cam_warnings:
        print(f"  WARN {w['code']}: [{w['set']}] segs {w['segs']} (run={w['run_len']} consecutive similar angles)")
    for r in fails:
        msgs = "; ".join(f"{it['code']}@{it['u']:.2f}({it['msg']})" for it in r["issues"][:4])
        print(f"  FAIL #{r['seg_idx']:02d} [{r['set']:9s}] {msgs}")
    if sheet_paths:
        print("  Sheets:", sheet_paths)
    print(f"  Report: {rep_path}")
    sys.exit(0 if report["all_pass"] else 1)


if __name__ == "__main__":
    main()
