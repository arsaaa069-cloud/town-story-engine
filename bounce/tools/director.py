"""Deterministic 10/10 cinematic director pass for baked scenes.

Reads explicit `dir` metadata attached to a beat (from plan.json) and overrides
baked frames cleanly so cameras, door states, paired collar grabs, crowds,
wall textures, ceiling cracks, held cocoa mugs, raised scarf, breath puffs,
and impact shakes match the narration 100% frame-for-frame.

Coordinate conventions (matching bounce/core/anim.py):
  - Actor forward vector for yaw (degrees): (-sin(yaw), cos(yaw))
    * yaw = 0   -> facing +Y (toward camera)
    * yaw = 180 -> facing -Y (toward doors at y=-11.4 / -20.5 or prison wall at y=-9.15)
    * yaw = -90 -> facing +X (right)
    * yaw = +90 -> facing -X (left)
  - Strictly BEHIND actor at (x, y, yaw) at distance d:
    (x + sin(yaw) * d, y - cos(yaw) * d)
"""
import math


def _lerp(a, b, u):
    return a + (b - a) * u


def _lerp3(a, b, u):
    return [_lerp(a[0], b[0], u), _lerp(a[1], b[1], u), _lerp(a[2], b[2], u)]


def _bezier3(p0, p1, p2, p3, u):
    """Evaluate cubic Bezier curve in 3D at parameter u in [0, 1]."""
    t = max(0.0, min(1.0, float(u)))
    omt = 1.0 - t
    w0, w1, w2, w3 = omt * omt * omt, 3.0 * omt * omt * t, 3.0 * omt * t * t, t * t * t
    return [
        w0 * p0[0] + w1 * p1[0] + w2 * p2[0] + w3 * p3[0],
        w0 * p0[1] + w1 * p1[1] + w2 * p2[1] + w3 * p3[1],
        w0 * p0[2] + w1 * p1[2] + w2 * p2[2] + w3 * p3[2],
    ]


def _smoothstep(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _eval_keyframes(kfs, u, default=0.0):
    """Linearly interpolate [(u0, val0), (u1, val1), ...] at fraction u in [0, 1]."""
    if not kfs:
        return default
    if isinstance(kfs, (int, float)):
        return float(kfs)
    if u <= kfs[0][0]:
        return float(kfs[0][1])
    for i in range(len(kfs) - 1):
        u0, v0 = float(kfs[i][0]), float(kfs[i][1])
        u1, v1 = float(kfs[i + 1][0]), float(kfs[i + 1][1])
        if u <= u1:
            t = (u - u0) / max(1e-6, u1 - u0)
            return _lerp(v0, v1, _smoothstep(t))
    return float(kfs[-1][1])


def resolve_trigger_u(trigger_word, seg_t0, seg_dur, words, times, offset_s=0.0, default_u=0.35):
    """Resolve a spoken trigger_word in timings.json directly into normalized beat progress u in [0.0, 1.0]."""
    if not trigger_word or not words or not times or seg_dur <= 1e-4:
        return max(0.0, min(1.0, float(default_u)))
    tgt = str(trigger_word).strip(".,!?;:\"'“”()[]{}").lower()
    if not tgt:
        return max(0.0, min(1.0, float(default_u)))
    t0 = float(seg_t0)
    t1 = t0 + float(seg_dur)
    norm_w = [str(w).strip(".,!?;:\"'“”()[]{}").lower() for w in words]
    hit_t = None
    # Prefer a match strictly inside this beat's window (with tiny tolerance)
    for wi, nw in enumerate(norm_w):
        if wi >= len(times):
            break
        wt = float(times[wi][0])
        if nw == tgt and (t0 - 0.15 <= wt <= t1 + 0.15):
            hit_t = wt
            break
    if hit_t is None:
        return max(0.0, min(1.0, float(default_u)))
    u_val = (hit_t + float(offset_s) - t0) / float(seg_dur)
    return max(0.0, min(1.0, u_val))


def knees_up_cam(actor_loc, yaw_deg=0.0, side_deg=16.0, dist=7.6, fov=48.0, scale=1.0, u=0.0, push=0.55, roll=0.0):
    """Default shot-discipline preset: knees-up medium framing (leaves headroom & lower safe band for subtitles)."""
    ax, ay, az = [float(v) for v in actor_loc]
    ang = math.radians(float(yaw_deg) + float(side_deg))
    fx, fy = -math.sin(ang), math.cos(ang)
    sc = float(scale)
    d0 = float(dist) * sc
    d1 = max(2.2 * sc, d0 - float(push) * sc)
    tgt_z = az + 2.75 * sc
    cam_z = az + 3.05 * sc
    return {
        "u": float(u),
        "pos": [round(ax + fx * d0, 3), round(ay + fy * d0, 3), round(cam_z, 3)],
        "target": [round(ax, 3), round(ay, 3), round(tgt_z, 3)],
        "pos2": [round(ax + fx * d1, 3), round(ay + fy * d1, 3), round(cam_z - 0.08 * sc, 3)],
        "target2": [round(ax, 3), round(ay, 3), round(tgt_z + 0.06 * sc, 3)],
        "fov": float(fov),
        "fov2": max(34.0, float(fov) - 2.0),
        "roll": float(roll),
        "shot_type": "knees_up",
        "ease": "smooth",
    }


def shiro_low_angle_cam(actor_loc, yaw_deg=0.0, side_deg=22.0, dist=9.6, cam_z=1.55, fov=42.0, scale=1.0, u=0.0, sweep_deg=8.0):
    """Shiro Studio wide/low-angle cinematic shot (eye-catching depth, clean Bezier arc, safe headroom)."""
    ax, ay, az = [float(v) for v in actor_loc]
    sc = float(scale)
    a0 = math.radians(float(yaw_deg) + float(side_deg))
    a1 = math.radians(float(yaw_deg) + float(side_deg) + float(sweep_deg))
    am = 0.5 * (a0 + a1)
    p0 = [round(ax - math.sin(a0) * dist * sc, 3), round(ay + math.cos(a0) * dist * sc, 3), round(az + cam_z * sc, 3)]
    p3 = [round(ax - math.sin(a1) * (dist * 0.94) * sc, 3), round(ay + math.cos(a1) * (dist * 0.94) * sc, 3), round(az + (cam_z + 0.18) * sc, 3)]
    ctrl1 = [round(ax - math.sin(am) * (dist * 1.02) * sc, 3), round(ay + math.cos(am) * (dist * 1.02) * sc, 3), round(az + (cam_z + 0.06) * sc, 3)]
    tgt = [round(ax, 3), round(ay, 3), round(az + 3.05 * sc, 3)]
    return {
        "u": float(u),
        "pos": p0,
        "pos2": p3,
        "p1": ctrl1,
        "p2": ctrl1,
        "target": tgt,
        "target2": [tgt[0], tgt[1], round(tgt[2] + 0.08 * sc, 3)],
        "fov": float(fov),
        "fov2": max(34.0, float(fov) - 1.5),
        "roll": 0.0,
        "shot_type": "wide_low",
        "ease": "bezier",
    }


def climax_pov_to_wide(hero_loc, hero_yaw=0.0, split_u=0.45, pov_look_down=1.6, wide_dist=26.0, wide_elev=9.5, wide_fov=62.0):
    """Climax macro: 1-2s first-person POV looking at hands/object -> hard cut to extreme wide (tiny solitary hero)."""
    hx, hy, hz = [float(v) for v in hero_loc]
    yr = math.radians(float(hero_yaw))
    fx, fy = -math.sin(yr), math.cos(yr)
    rx, ry = math.cos(yr), math.sin(yr)
    sp = max(0.20, min(0.75, float(split_u)))
    # Cut 0: Hero's eye level looking down at own hands / held prop right in front
    pov_cam = {
        "u": 0.0,
        "pos": [round(hx + fx * 0.65, 3), round(hy + fy * 0.65, 3), round(hz + 4.35, 3)],
        "target": [round(hx + fx * 2.1, 3), round(hy + fy * 2.1, 3), round(hz + 4.35 - float(pov_look_down), 3)],
        "pos2": [round(hx + fx * 0.65, 3), round(hy + fy * 0.65, 3), round(hz + 4.28, 3)],
        "target2": [round(hx + fx * 2.2, 3), round(hy + fy * 2.2, 3), round(hz + 4.20 - float(pov_look_down), 3)],
        "fov": 64.0,
        "fov2": 60.0,
        "roll": 0.0,
        "shot_type": "pov_hands",
        "ease": "smooth",
    }
    # Cut 1: Hard cut straight to extreme wide shot emphasizing isolation
    wide_cam = {
        "u": round(sp, 3),
        "pos": [round(hx + fx * wide_dist + rx * 4.5, 3), round(hy + fy * wide_dist + ry * 4.5, 3), round(hz + wide_elev, 3)],
        "target": [round(hx, 3), round(hy, 3), round(hz + 2.5, 3)],
        "pos2": [round(hx + fx * (wide_dist + 2.5) + rx * 5.0, 3), round(hy + fy * (wide_dist + 2.5) + ry * 5.0, 3), round(hz + wide_elev + 0.8, 3)],
        "target2": [round(hx, 3), round(hy, 3), round(hz + 2.5, 3)],
        "fov": float(wide_fov),
        "fov2": min(72.0, float(wide_fov) + 2.0),
        "roll": 0.0,
        "shot_type": "extreme_wide",
        "ease": "linear",
    }
    return [pov_cam, wide_cam]


def react_3step(start_u=0.10, base_face="neutral", target_face="shock", eye_shift=(0.35, 0.0), head_turn_deg=26.0, shoulder_drop_deg=11.0, step_dur=0.22, head_tilt_deg=0.0, face_first=False):
    """Build a 3-step nonverbal acting spec for silent characters.
    Standard: eyes -> head -> shoulders/torso + target face.
    Shiro 2D (`face_first=True`): 2D face decal swap -> head tilt/turn -> slight shoulder shift.
    """
    su = max(0.0, min(0.85, float(start_u)))
    sd = max(0.05, min(0.30, float(step_dur)))
    return {
        "start_u": round(su, 3),
        "step_dur": round(sd, 3),
        "base_face": str(base_face),
        "target_face": str(target_face),
        "eye_shift": [float(eye_shift[0]), float(eye_shift[1])],
        "head_turn_deg": float(head_turn_deg),
        "head_tilt_deg": float(head_tilt_deg),
        "shoulder_drop_deg": float(shoulder_drop_deg),
        "face_first": bool(face_first),
    }


def apply_react_3step(actor_dict, spec, u):
    """Apply stepped nonverbal acting at progress u."""
    su = float(spec.get("start_u", 0.10))
    sd = max(0.05, float(spec.get("step_dur", 0.22)))
    face_first = bool(spec.get("face_first", False))

    # Step 1 [su .. su+sd]
    p_eye = _smoothstep((u - su) / sd)
    # Step 2 [su+sd*0.65 .. su+sd*1.65]
    p_head = _smoothstep((u - (su + sd * 0.65)) / sd)
    # Step 3 [su+sd*1.30 .. su+sd*2.30]
    p_body = _smoothstep((u - (su + sd * 1.30)) / sd)

    ex, ey = spec.get("eye_shift", (0.35, 0.0))
    actor_dict["gaze"] = [round(ex * p_eye, 3), round(ey * p_eye, 3)]
    actor_dict["react_stage"] = 0 if u < su else (1 if p_head < 0.05 else (2 if p_body < 0.05 else 3))

    j = actor_dict.setdefault("joints", {})
    hd = list(j.get("Head", [0.0, 0.0, 0.0]))
    hd[2] += math.radians(float(spec.get("head_turn_deg", 26.0)) * p_head)
    hd[1] += math.radians(float(spec.get("head_tilt_deg", 0.0)) * p_head)
    hd[0] += math.radians(5.0 * p_head)
    j["Head"] = hd

    tr = list(j.get("Torso", [0.0, 0.0, 0.0]))
    sh_deg = float(spec.get("shoulder_drop_deg", 11.0)) * p_body
    tr[0] += math.radians(-sh_deg)
    j["Torso"] = tr
    for arm_k, sgn in (("Left Arm", 1.0), ("Right Arm", -1.0)):
        ar = list(j.get(arm_k, [0.0, 0.0, 0.0]))
        ar[2] += math.radians(6.0 * sgn * p_body)
        j[arm_k] = ar

    if face_first:
        # Shiro 2D rule: Step 1 swaps 2D face decal -> Step 2 tilts head -> Step 3 shifts shoulders
        actor_dict["face"] = str(spec.get("target_face", "shock")) if p_eye >= 0.35 else str(spec.get("base_face", "neutral"))
    elif p_body >= 0.5:
        actor_dict["face"] = str(spec.get("target_face", "shock"))
    elif p_eye >= 0.4 and spec.get("base_face", "neutral") == "neutral":
        actor_dict["face"] = "worried" if str(spec.get("target_face")) in ("shock", "sad", "tired") else str(spec.get("base_face", "neutral"))
    else:
        actor_dict["face"] = str(spec.get("base_face", "neutral"))
    return actor_dict


def _pose_actor_dict(loc, yaw_deg, joints=None, face="neutral", vis=True, scale=None, lock_pos=False):
    j = {
        "Torso": [0.0, 0.0, 0.0],
        "Head": [0.0, 0.0, 0.0],
        "Left Arm": [0.0, 0.0, 0.0],
        "Right Arm": [0.0, 0.0, 0.0],
        "Left Leg": [0.0, 0.0, 0.0],
        "Right Leg": [0.0, 0.0, 0.0],
    }
    if joints:
        for k, v in joints.items():
            j[k] = [float(x) for x in v]
    d = {
        "loc": [float(loc[0]), float(loc[1]), float(loc[2])],
        "yaw": math.radians(float(yaw_deg)),
        "joints": j,
        "face": face,
        "vis": bool(vis),
    }
    if scale is not None:
        d["scale"] = float(scale)
    if lock_pos:
        d["lock_pos"] = True
    return d


def _idle_joints(t, phase=0.0):
    """Relaxed, non-stiff idle pose: slight shoulder flare (y=outward raise), bent/forward arm swing, gentle head/torso tilt."""
    b = math.sin(t * 2.1 + phase)
    sw = math.sin(t * 1.45 + phase * 1.3)
    return {
        "Torso": [math.radians(-3.0 + 1.4 * b), math.radians(2.2), math.radians(3.5 * sw)],
        "Head": [math.radians(2.5 + 1.6 * b), math.radians(3.2 * math.cos(t * 1.1 + phase)), math.radians(4.5 * sw)],
        "Left Arm": [math.radians(12.0 + 3.0 * sw), math.radians(9.0 + 1.5 * b), math.radians(-6.0)],
        "Right Arm": [math.radians(14.0 - 3.0 * sw), math.radians(-9.0 - 1.5 * b), math.radians(6.0)],
        "Left Leg": [math.radians(3.5), math.radians(2.5), 0.0],
        "Right Leg": [math.radians(-3.5), math.radians(-2.5), 0.0],
    }


def _point_joints(t, phase=0.0):
    """Expressive conversation / pointing pose: gesturing right arm, relaxed outward left arm, angled torso & head."""
    g = math.sin(t * 3.8 + phase)
    return {
        "Torso": [math.radians(-5.0), math.radians(2.5), math.radians(-9.0)],
        "Head": [math.radians(-3.0 + 2.0 * g), math.radians(4.0), math.radians(7.0)],
        "Left Arm": [math.radians(15.0 + 3.0 * g), math.radians(10.0), math.radians(-7.0)],
        "Right Arm": [math.radians(78.0 + 7.0 * g), math.radians(-14.0), math.radians(10.0)],
        "Left Leg": [math.radians(4.0), math.radians(2.5), 0.0],
        "Right Leg": [math.radians(-4.0), math.radians(-2.5), 0.0],
    }


def _walk_joints(t, speed=1.0, amp=0.55):
    ph = t * 6.5 * speed
    s = math.sin(ph) * amp
    return {
        "Torso": [0.08, math.radians(2.0 * math.cos(ph)), s * 0.14],
        "Head": [-0.04, math.radians(2.0 * math.sin(ph * 0.5)), 0.0],
        "Left Arm": [-s * 0.85, math.radians(8.0), math.radians(-5.0)],
        "Right Arm": [s * 0.85, math.radians(-8.0), math.radians(5.0)],
        "Left Leg": [s, math.radians(1.5), 0.0],
        "Right Leg": [-s, math.radians(-1.5), 0.0],
    }


def _cheer_joints(t, phase=0.0):
    bounce = math.sin(t * 7.0 + phase)
    return {
        "Torso": [-0.05, 0.0, 0.0],
        "Head": [-0.08, 0.0, 0.08 * math.sin(t * 4.0 + phase)],
        "Left Arm": [math.radians(148 + 18 * bounce), math.radians(14), math.radians(-8)],
        "Right Arm": [math.radians(148 - 18 * bounce), math.radians(-14), math.radians(8)],
        "Left Leg": [math.radians(3.0), math.radians(2.5), 0.0],
        "Right Leg": [math.radians(-3.0), math.radians(-2.5), 0.0],
    }


def _wave_joints(t, phase=0.0):
    return {
        "Torso": [math.radians(-4.0), math.radians(-3.0), math.radians(5.0)],
        "Head": [-0.04, math.radians(4.0), 0.06 * math.sin(t * 3.0 + phase)],
        "Left Arm": [math.radians(12.0), math.radians(8.5), math.radians(-6.0)],
        "Right Arm": [math.radians(138.0), math.radians(-22.0 - 16.0 * math.sin(t * 9.0 + phase)), math.radians(10.0)],
        "Left Leg": [math.radians(3.0), math.radians(2.0), 0.0],
        "Right Leg": [math.radians(-3.0), math.radians(-2.0), 0.0],
    }


def _cocoa_hold_joints(t):
    return {
        "Torso": [-0.05, 0.0, 0.0],
        "Head": [0.06, 0.0, 0.04 * math.sin(t * 1.6)],
        "Left Arm": [math.radians(16), math.radians(8), math.radians(-6)],
        "Right Arm": [math.radians(78 + 4 * math.sin(t * 2.0)), math.radians(-10), math.radians(6)],
        "Left Leg": [math.radians(3.0), math.radians(2.0), 0.0],
        "Right Leg": [math.radians(-3.0), math.radians(-2.0), 0.0],
    }


def _skate_joints(t, phase=0.0):
    s = math.sin(t * 3.4 + phase)
    return {
        "Torso": [math.radians(14), math.radians(6 * s), math.radians(-8 * s)],
        "Head": [math.radians(-8), 0.0, math.radians(6 * s)],
        "Left Arm": [math.radians(-30 * s + 18), 0.0, math.radians(-26)],
        "Right Arm": [math.radians(30 * s + 18), 0.0, math.radians(26)],
        "Left Leg": [math.radians(26 * s), 0.0, math.radians(-8)],
        "Right Leg": [math.radians(-26 * s), 0.0, math.radians(8)],
    }


def _apply_grab_behind(fr_actors, spec, u, t, fps_dur, scales):
    """Place grabber STRICTLY BEHIND victim with arms physically resting on victim's collar/shoulders."""
    victim = spec["victim"]
    grabber = spec["grabber"]
    vx, vy, vz = [float(x) for x in spec["victim_loc"]]
    vyaw = float(spec.get("victim_yaw", 180.0))
    dist = float(spec.get("dist", 1.55))
    v_sc = float(scales.get(victim, 1.0))
    g_sc = float(scales.get(grabber, 1.0))
    # Forward vector for yaw is (-sin, cos), so BEHIND is (+sin, -cos)
    yr = math.radians(vyaw)
    bx = vx + math.sin(yr) * dist
    by = vy - math.cos(yr) * dist
    # Grabber approaches slightly closer during first 35% of shot if requested
    if spec.get("approach", False):
        ap_u = _smoothstep(min(1.0, u / 0.35))
        bx = vx + math.sin(yr) * _lerp(dist + 1.85, dist, ap_u)
        by = vy - math.cos(yr) * _lerp(dist + 1.85, dist, ap_u)
        reach = _lerp(0.25, 1.0, ap_u)
    else:
        reach = 1.0
    # Grabber leans forward and extends BOTH arms straight forward onto victim's collar/shoulders
    pitch_arm = math.radians(88.0 * reach - (10.0 if v_sc < 0.88 else 0.0))
    lean_fwd = math.radians(-14.0 * reach)
    g_joints = {
        "Torso": [lean_fwd, 0.0, 0.0],
        "Head": [math.radians(-8.0 if v_sc < 0.88 else -2.0), 0.0, 0.0],
        "Left Arm": [pitch_arm, 0.0, math.radians(12.0 * reach)],
        "Right Arm": [pitch_arm, 0.0, math.radians(-12.0 * reach)],
        "Left Leg": [math.radians(-6.0), 0.0, 0.0],
        "Right Leg": [math.radians(8.0), 0.0, 0.0],
    }
    # Victim freezes, startles, and turns head back sharply in fear (never smiles/waves!)
    flinch = _smoothstep(max(0.0, min(1.0, (u - 0.18) / 0.25))) if spec.get("approach") else 1.0
    v_face = spec.get("victim_face", "shock")
    v_turn = float(spec.get("victim_head_turn", 38.0)) * flinch
    v_joints = {
        "Torso": [math.radians(8.0 * flinch), 0.0, 0.0],
        "Head": [math.radians(-6.0 * flinch), 0.0, math.radians(v_turn)],
        "Left Arm": [math.radians(28.0 * flinch), 0.0, math.radians(-18.0 * flinch)],
        "Right Arm": [math.radians(28.0 * flinch), 0.0, math.radians(18.0 * flinch)],
        "Left Leg": [0.0, 0.0, 0.0],
        "Right Leg": [0.0, 0.0, 0.0],
    }
    fr_actors[victim] = _pose_actor_dict(
        (vx, vy, vz), vyaw, joints=v_joints, face=v_face, vis=True, scale=v_sc, lock_pos=True,
    )
    fr_actors[grabber] = _pose_actor_dict(
        (bx, by, vz), vyaw, joints=g_joints, face=spec.get("grabber_face", "angry"), vis=True, scale=g_sc, lock_pos=True,
    )


def _apply_actor_spec(name, spec, u, t, scales):
    sc = float(spec.get("scale", scales.get(name, 1.0)))
    vis = spec.get("vis", True)
    if spec.get("vis_range"):
        a, b = spec["vis_range"]
        vis = (a <= u <= b)
    if not vis:
        return _pose_actor_dict((0, 0, -50), 0, vis=False, scale=sc)
    p0 = spec.get("p0", spec.get("loc", [0, 0, 0]))
    p1 = spec.get("p1", p0)
    ease = spec.get("ease", "linear")
    uu = _smoothstep(u) if ease == "smooth" else (u * u if ease == "in" else u)
    loc = _lerp3(p0, p1, uu)
    yaw0 = float(spec.get("yaw", 0.0))
    yaw1 = float(spec.get("yaw1", yaw0))
    yaw = _lerp(yaw0, yaw1, uu)
    face = spec.get("face", "neutral")
    pose = spec.get("pose", "idle")
    ph = (sum(ord(c) for c in name) % 13) * 0.45
    joints = None
    lock_pos = bool(spec.get("lock_pos", False))

    if pose == "idle":
        joints = _idle_joints(t, phase=ph)
    elif pose == "point":
        joints = _point_joints(t, phase=ph)
    elif pose == "walk":
        joints = _walk_joints(t + ph, speed=float(spec.get("speed", 1.0)), amp=0.55)
        loc[2] += abs(math.sin((t + ph) * 6.5)) * 0.14
    elif pose == "cheer":
        joints = _cheer_joints(t, phase=ph)
        if spec.get("hop"):
            loc[2] += abs(math.sin(t * 5.2 + ph)) * 0.45
    elif pose == "wave":
        joints = _wave_joints(t, phase=ph)
    elif pose == "cocoa":
        joints = _cocoa_hold_joints(t)
    elif pose == "skate":
        joints = _skate_joints(t, phase=ph)
        loc[0] += math.sin(t * 2.1 + ph) * 0.35
    elif pose == "pull_into_portal":
        # Desperate flailing arms & tilted body getting yanked backward INTO the open Frost Door!
        joints = {
            "Torso": [math.radians(24.0 * uu + 6.0), 0.0, 0.0],
            "Head": [math.radians(-12.0), 0.0, math.radians(14.0 * math.sin(t * 14.0))],
            "Left Arm": [math.radians(132.0 + 25.0 * math.sin(t * 16.0)), 0.0, math.radians(-22.0)],
            "Right Arm": [math.radians(124.0 - 25.0 * math.sin(t * 16.0)), 0.0, math.radians(22.0)],
            "Left Leg": [math.radians(32.0 + 18.0 * math.sin(t * 14.0)), 0.0, 0.0],
            "Right Leg": [math.radians(-24.0 - 18.0 * math.sin(t * 14.0)), 0.0, 0.0],
        }
        face = "shock"
        lock_pos = True
    elif pose == "fall_abyss":
        joints = {
            "Torso": [math.radians(-22.0 + 10.0 * math.sin(t * 9.0)), 0.0, math.radians(8.0 * math.cos(t * 7.0))],
            "Head": [math.radians(-18.0), 0.0, math.radians(12.0 * math.sin(t * 6.0))],
            "Left Arm": [math.radians(145.0 + 22.0 * math.sin(t * 15.0)), 0.0, math.radians(-28.0)],
            "Right Arm": [math.radians(140.0 - 22.0 * math.sin(t * 15.0)), 0.0, math.radians(28.0)],
            "Left Leg": [math.radians(35.0 * math.sin(t * 12.0)), 0.0, math.radians(-10.0)],
            "Right Leg": [math.radians(-35.0 * math.sin(t * 12.0)), 0.0, math.radians(10.0)],
        }
        face = "shock"
        lock_pos = True
    elif pose == "prison_drop":
        # Drops fast from ceiling onto the ice floor (z: 10.5 -> 0.0 in first 36% of beat), then crashes down and steadies!
        if u < 0.36:
            fu = u / 0.36
            loc[2] = 7.8 * (1.0 - fu * fu)
            joints = {
                "Torso": [math.radians(-18.0), 0.0, 0.0],
                "Head": [math.radians(-12.0), 0.0, 0.0],
                "Left Arm": [math.radians(145.0), 0.0, math.radians(-24.0)],
                "Right Arm": [math.radians(145.0), 0.0, math.radians(24.0)],
                "Left Leg": [math.radians(26.0), 0.0, 0.0],
                "Right Leg": [math.radians(-22.0), 0.0, 0.0],
            }
            face = "shock"
        elif u < 0.68:
            cu = (u - 0.36) / 0.32
            loc[2] = 0.0
            crouch = math.sin(cu * math.pi)
            joints = {
                "Torso": [math.radians(-32.0 * crouch - 10.0), 0.0, 0.0],
                "Head": [math.radians(14.0 * crouch), 0.0, 0.0],
                "Left Arm": [math.radians(58.0 * crouch + 15.0), 0.0, math.radians(-18.0)],
                "Right Arm": [math.radians(58.0 * crouch + 15.0), 0.0, math.radians(18.0)],
                "Left Leg": [math.radians(-24.0 * crouch), 0.0, 0.0],
                "Right Leg": [math.radians(18.0 * crouch), 0.0, 0.0],
            }
            face = "shock"
        else:
            loc[2] = 0.0
            joints = {
                "Torso": [math.radians(-10.0), 0.0, 0.0],
                "Head": [math.radians(-10.0), 0.0, math.radians(8.0 * math.sin(t * 2.5))],
                "Left Arm": [math.radians(18.0), 0.0, math.radians(-10.0)],
                "Right Arm": [math.radians(18.0), 0.0, math.radians(10.0)],
                "Left Leg": [0.0, 0.0, 0.0],
                "Right Leg": [0.0, 0.0, 0.0],
            }
            face = "worried"
        lock_pos = True
    elif pose == "scratch":
        sw = math.sin(t * 14.0)
        joints = {
            "Torso": [math.radians(-10.0), 0.0, math.radians(6.0 * sw)],
            "Head": [math.radians(-10.0), 0.0, math.radians(4.0 * sw)],
            "Left Arm": [math.radians(68.0), 0.0, math.radians(-12.0)],
            "Right Arm": [math.radians(102.0 + 18.0 * sw), 0.0, math.radians(-10.0 + 10.0 * sw)],
            "Left Leg": [0.0, 0.0, 0.0],
            "Right Leg": [0.0, 0.0, 0.0],
        }
    elif pose == "chip":
        hit = abs(math.sin(t * 9.0))
        joints = {
            "Torso": [math.radians(-14.0 * hit), 0.0, 0.0],
            "Head": [math.radians(-8.0), 0.0, 0.0],
            "Left Arm": [math.radians(42.0), 0.0, math.radians(-12.0)],
            "Right Arm": [math.radians(122.0 - 48.0 * hit), 0.0, math.radians(8.0)],
            "Left Leg": [math.radians(-8.0), 0.0, 0.0],
            "Right Leg": [math.radians(10.0), 0.0, 0.0],
        }
    elif pose == "shiver":
        sh = math.sin(t * 28.0 + ph)
        joints = {
            "Torso": [math.radians(-10.0), math.radians(2.0 * sh), 0.0],
            "Head": [math.radians(6.0), 0.0, math.radians(3.0 * sh)],
            "Left Arm": [math.radians(48.0), 0.0, math.radians(24.0)],
            "Right Arm": [math.radians(48.0), 0.0, math.radians(-24.0)],
            "Left Leg": [0.0, 0.0, 0.0],
            "Right Leg": [0.0, 0.0, 0.0],
        }
    elif pose == "look_up":
        joints = {
            "Torso": [math.radians(10.0), 0.0, 0.0],
            "Head": [math.radians(-36.0), 0.0, math.radians(5.0 * math.sin(t * 1.8))],
            "Left Arm": [math.radians(16.0), 0.0, math.radians(-14.0)],
            "Right Arm": [math.radians(16.0), 0.0, math.radians(14.0)],
            "Left Leg": [0.0, 0.0, 0.0],
            "Right Leg": [0.0, 0.0, 0.0],
        }
    elif pose == "climb_out":
        cu = _smoothstep(u)
        loc[2] = _lerp(-3.4, 0.0, cu)
        joints = {
            "Torso": [math.radians(-20.0 * (1.0 - cu)), 0.0, 0.0],
            "Head": [math.radians(-10.0), 0.0, 0.0],
            "Left Arm": [math.radians(115.0 * (1.0 - cu) + 18.0 * cu), 0.0, math.radians(-18.0)],
            "Right Arm": [math.radians(100.0 * (1.0 - cu) + 18.0 * cu), 0.0, math.radians(18.0)],
            "Left Leg": [math.radians(30.0 * math.sin(u * math.pi)), 0.0, 0.0],
            "Right Leg": [math.radians(-30.0 * math.sin(u * math.pi)), 0.0, 0.0],
        }
        lock_pos = True
    elif pose == "scarf_pull":
        su = _smoothstep(min(1.0, u / 0.5))
        joints = {
            "Torso": [math.radians(-5.0), 0.0, 0.0],
            "Head": [math.radians(6.0), 0.0, 0.0],
            "Left Arm": [math.radians(108.0 * su + 15.0), 0.0, math.radians(24.0 * su)],
            "Right Arm": [math.radians(108.0 * su + 15.0), 0.0, math.radians(-24.0 * su)],
            "Left Leg": [0.0, 0.0, 0.0],
            "Right Leg": [0.0, 0.0, 0.0],
        }
    elif pose == "wipe":
        sw = math.sin(t * 7.5)
        joints = {
            "Torso": [math.radians(-8.0), 0.0, 0.0],
            "Head": [math.radians(-8.0), 0.0, 0.0],
            "Left Arm": [math.radians(14.0), 0.0, math.radians(-8.0)],
            "Right Arm": [math.radians(104.0), 0.0, math.radians(-22.0 + 26.0 * sw)],
            "Left Leg": [0.0, 0.0, 0.0],
            "Right Leg": [0.0, 0.0, 0.0],
        }
    elif pose == "point_door":
        joints = {
            "Torso": [0.0, 0.0, 0.0],
            "Head": [math.radians(-6.0), 0.0, 0.0],
            "Left Arm": [0.0, 0.0, math.radians(-6.0)],
            "Right Arm": [math.radians(88.0), 0.0, math.radians(10.0)],
            "Left Leg": [0.0, 0.0, 0.0],
            "Right Leg": [0.0, 0.0, 0.0],
        }
    elif pose == "shock_turn":
        joints = {
            "Torso": [math.radians(8.0), 0.0, 0.0],
            "Head": [math.radians(-6.0), 0.0, math.radians(float(spec.get("turn", 28.0)))],
            "Left Arm": [math.radians(38.0), 0.0, math.radians(-24.0)],
            "Right Arm": [math.radians(38.0), 0.0, math.radians(24.0)],
            "Left Leg": [0.0, 0.0, 0.0],
            "Right Leg": [0.0, 0.0, 0.0],
        }
        face = "shock"
    elif pose == "fall_back":
        # Dynamic 38-44° backward tilt straight into the open Frost Door portal (no standing upright!)
        bt = math.radians(36.0 + 10.0 * uu)
        joints = {
            "Torso": [bt, math.radians(6.0 * math.sin(t * 9.0)), 0.0],
            "Head": [math.radians(-14.0), 0.0, math.radians(12.0 * math.sin(t * 11.0))],
            "Left Arm": [math.radians(118.0 + 22.0 * math.sin(t * 15.0)), 0.0, math.radians(-26.0)],
            "Right Arm": [math.radians(108.0 - 22.0 * math.sin(t * 15.0)), 0.0, math.radians(26.0)],
            "Left Leg": [math.radians(48.0 * uu + 12.0), 0.0, 0.0],
            "Right Leg": [math.radians(26.0 * uu - 6.0), 0.0, 0.0],
        }
        loc[2] = _lerp(0.1, -0.35, uu)
        face = "shock"
        lock_pos = True
    elif pose == "slip_fall":
        # Real slip on icy tiles: leading leg shoots out, torso pitches back ~42°, arms fling upward!
        su = _smoothstep(min(1.0, u / 0.72))
        joints = {
            "Torso": [math.radians(42.0 * su), 0.0, math.radians(8.0 * su)],
            "Head": [math.radians(-12.0 * su), 0.0, math.radians(10.0 * su)],
            "Left Arm": [math.radians(122.0 * su + 18.0 * math.sin(t * 12.0)), 0.0, math.radians(-28.0 * su)],
            "Right Arm": [math.radians(106.0 * su - 18.0 * math.sin(t * 12.0)), 0.0, math.radians(28.0 * su)],
            "Left Leg": [math.radians(58.0 * su), 0.0, 0.0],
            "Right Leg": [math.radians(-12.0 * su), 0.0, 0.0],
        }
        loc[2] = _lerp(0.0, -0.95, su * su)
        face = "shock"
        lock_pos = True
    elif pose == "sit_hug":
        # Exhausted Day 300: seated on the frozen cave floor hugging knees tight!
        sh = math.sin(t * 20.0 + ph)
        joints = {
            "Torso": [math.radians(-24.0), math.radians(1.5 * sh), 0.0],
            "Head": [math.radians(18.0), 0.0, math.radians(2.5 * sh)],
            "Left Arm": [math.radians(74.0), 0.0, math.radians(22.0)],
            "Right Arm": [math.radians(74.0), 0.0, math.radians(-22.0)],
            "Left Leg": [math.radians(86.0), 0.0, math.radians(8.0)],
            "Right Leg": [math.radians(86.0), 0.0, math.radians(-8.0)],
        }
        loc[2] = -1.25
        face = spec.get("face", "tired")
        lock_pos = True
    elif pose == "custom" and spec.get("joints"):
        joints = spec["joints"]

    if spec.get("joints") and pose != "custom":
        joints = dict(joints or _idle_joints(t, phase=ph))
        for jk, jv in spec["joints"].items():
            joints[jk] = [float(x) for x in jv]
    if spec.get("joints_deg_kfs"):
        joints = dict(joints or _idle_joints(t, phase=ph))
        for jk, kfs in spec["joints_deg_kfs"].items():
            if not kfs:
                continue
            if u <= kfs[0][0]:
                e_deg = kfs[0][1]
            elif u >= kfs[-1][0]:
                e_deg = kfs[-1][1]
            else:
                e_deg = kfs[-1][1]
                for ki in range(len(kfs) - 1):
                    u0, v0 = float(kfs[ki][0]), kfs[ki][1]
                    u1, v1 = float(kfs[ki + 1][0]), kfs[ki + 1][1]
                    if u <= u1:
                        tt = _smoothstep((u - u0) / max(1e-6, u1 - u0))
                        e_deg = [_lerp(v0[m], v1[m], tt) for m in range(3)]
                        break
            joints[jk] = [math.radians(float(x)) for x in e_deg]
    if spec.get("face_kfs"):
        fkfs = spec["face_kfs"]
        chosen_f = fkfs[0][1]
        for fu, fv in fkfs:
            if u >= float(fu):
                chosen_f = fv
        face = chosen_f

    out_a = _pose_actor_dict(loc, yaw, joints=joints, face=face, vis=True, scale=sc, lock_pos=lock_pos)
    if "blush_alpha" in spec:
        ba = spec["blush_alpha"]
        out_a["blush_alpha"] = round(_eval_keyframes(ba, u, 0.35), 4) if isinstance(ba, list) else float(ba)
    if "pupil_offset" in spec:
        po = spec["pupil_offset"]
        if isinstance(po, list) and po and isinstance(po[0], (list, tuple)) and len(po[0]) == 2 and isinstance(po[0][1], (list, tuple)):
            # [(u0, [ox0, oy0]), (u1, [ox1, oy1]), ...]
            p_out = po[-1][1]
            if u <= po[0][0]:
                p_out = po[0][1]
            else:
                for ki in range(len(po) - 1):
                    u0, v0 = float(po[ki][0]), po[ki][1]
                    u1, v1 = float(po[ki + 1][0]), po[ki + 1][1]
                    if u <= u1:
                        tt = _smoothstep((u - u0) / max(1e-6, u1 - u0))
                        p_out = [_lerp(float(v0[0]), float(v1[0]), tt), _lerp(float(v0[1]), float(v1[1]), tt)]
                        break
            out_a["pupil_offset"] = [round(float(p_out[0]), 5), round(float(p_out[1]), 5)]
        elif isinstance(po, list) and len(po) == 1 and isinstance(po[0], (list, tuple)):
            out_a["pupil_offset"] = [float(po[0][0]), float(po[0][1])]
        else:
            out_a["pupil_offset"] = [float(po[0]), float(po[1])]
    if pose in ("sit_hug", "slip_fall", "fall_back", "climb_out"):
        out_a["pose_tag"] = pose
    return out_a


def apply_to_bake(bake_data, dir_spec, timings=None, seg_t0=0.0):
    """Apply explicit director specification directly onto baked Scene dict."""
    if not dir_spec:
        return bake_data
    frames = bake_data.get("frames") or []
    n = len(frames)
    if n == 0:
        return bake_data
    fps = float(bake_data.get("fps", 30))
    dur = max(0.05, (n - 1) / fps)

    tm = timings or dir_spec.get("timings") or {}
    t_words = tm.get("words") or []
    t_times = tm.get("times") or []
    trig_word = dir_spec.get("trigger_word")
    trig_off = float(dir_spec.get("trigger_offset", 0.0))
    trig_u = resolve_trigger_u(trig_word, seg_t0, dur, t_words, t_times, offset_s=trig_off, default_u=0.35) if trig_word else None
    if trig_u is not None:
        bake_data["trigger_word"] = str(trig_word)
        bake_data["trigger_u"] = round(trig_u, 4)

    scales = dir_spec.get("actor_scales") or {}
    if scales:
        bake_data["actor_scales"] = {k: float(v) for k, v in scales.items()}
    if dir_spec.get("shake"):
        sh_out = []
        for s_ev in dir_spec["shake"]:
            su = float(s_ev[0])
            sa = float(s_ev[1]) if len(s_ev) > 1 else 0.28
            sh_out.append([round(su * dur, 3), sa])
        bake_data["shake"] = sh_out
    elif trig_u is not None and dir_spec.get("trigger_shake"):
        bake_data["shake"] = [[round(trig_u * dur, 3), float(dir_spec["trigger_shake"])]]

    cams = list(dir_spec.get("cams") or [])
    actors_spec = dir_spec.get("actors") or {}
    # Optional macro: climax_pov_to_wide -> 1-2s POV hands + hard cut to extreme wide!
    if not cams and dir_spec.get("climax_pov_to_wide"):
        cm = dir_spec["climax_pov_to_wide"]
        h_name = cm.get("actor", "hero")
        h_sp = actors_spec.get(h_name) or {}
        h_loc = cm.get("loc") or h_sp.get("loc") or h_sp.get("p0") or [0.0, 0.0, 0.0]
        h_yaw = float(cm.get("yaw", h_sp.get("yaw", 0.0)))
        sp_u = trig_u if (trig_u is not None and cm.get("use_trigger", True)) else float(cm.get("split_u", 0.45))
        cams = climax_pov_to_wide(
            h_loc, h_yaw, split_u=sp_u,
            pov_look_down=float(cm.get("pov_look_down", 1.6)),
            wide_dist=float(cm.get("wide_dist", 26.0)),
            wide_elev=float(cm.get("wide_elev", 9.5)),
            wide_fov=float(cm.get("wide_fov", 62.0)),
        )
    # Default shot discipline: knees_up medium framing when cams are omitted and a subject actor is present
    if not cams and actors_spec and bool(dir_spec.get("default_knees_up", True)):
        subj = "hero" if "hero" in actors_spec else next(iter(actors_spec))
        ss = actors_spec[subj]
        s_loc = ss.get("loc") or ss.get("p0") or [0.0, 0.0, 0.0]
        cams = [knees_up_cam(s_loc, yaw_deg=float(ss.get("yaw", 0.0)), scale=float(ss.get("scale", scales.get(subj, 1.0))))]

    grab = dir_spec.get("grab_behind")
    doors_cfg = dir_spec.get("doors") or {}
    wall_v = dir_spec.get("wall_v")
    beam_cfg = dir_spec.get("beam")
    day_prog_cfg = dir_spec.get("day_prog")
    fw_cfg = dir_spec.get("fw")
    mugs = dir_spec.get("mugs")
    scarf_cfg = dir_spec.get("scarf_up")
    breath_cfg = dir_spec.get("breath")
    frost_cfg = dir_spec.get("frost")
    spikes_cfg = dir_spec.get("spikes")
    gold_flash_cfg = dir_spec.get("gold_flash")
    fg_layer_cfg = dir_spec.get("fg_layer")
    fx_state_cfg = dir_spec.get("fx_state")
    key_light_cfg = dir_spec.get("key_light")
    clear_actors = bool(dir_spec.get("replace_actors", True))

    if fg_layer_cfg is not None:
        bake_data["fg_layer"] = fg_layer_cfg
    if fx_state_cfg is not None:
        bake_data["fx_state"] = fx_state_cfg
    if key_light_cfg is not None:
        bake_data["key_light"] = key_light_cfg

    for i, fr in enumerate(frames):
        u = i / float(max(1, n - 1))
        t = i / fps

        # 1) Exact camera cuts (zero auto-azimuth surprises!)
        if cams:
            chosen_idx = 0
            for ci, cdef in enumerate(cams):
                if u >= float(cdef["u"]):
                    chosen_idx = ci
            cdef = cams[chosen_idx]
            u0 = float(cdef["u"])
            u1 = float(cams[chosen_idx + 1]["u"]) if chosen_idx + 1 < len(cams) else 1.0
            raw_lu = max(0.0, min(1.0, (u - u0) / max(1e-5, u1 - u0)))
            cease = cdef.get("ease", "smooth")
            if cease == "bezier" or (cdef.get("p1") is not None):
                lu = _smoothstep(raw_lu)
                p0 = cdef["pos"]
                p3 = cdef.get("pos2", p0)
                p1 = cdef.get("p1", _lerp3(p0, p3, 0.33))
                p2 = cdef.get("p2", _lerp3(p0, p3, 0.67))
                pos = _bezier3(p0, p1, p2, p3, lu)
                t0 = cdef["target"]
                t3 = cdef.get("target2", t0)
                tp1 = cdef.get("tp1", _lerp3(t0, t3, 0.33))
                tp2 = cdef.get("tp2", _lerp3(t0, t3, 0.67))
                tgt = _bezier3(t0, tp1, tp2, t3, lu)
            else:
                if cease == "out":
                    lu = 1.0 - (1.0 - raw_lu) ** 3
                elif cease == "in":
                    lu = raw_lu * raw_lu
                elif cease == "linear":
                    lu = raw_lu
                else:
                    lu = _smoothstep(raw_lu)
                pos = _lerp3(cdef["pos"], cdef.get("pos2", cdef["pos"]), lu)
                tgt = _lerp3(cdef["target"], cdef.get("target2", cdef["target"]), lu)
            fov = _lerp(float(cdef.get("fov", 48.0)), float(cdef.get("fov2", cdef.get("fov", 48.0))), lu)
            roll = _lerp(float(cdef.get("roll", 0.0)), float(cdef.get("roll2", cdef.get("roll", 0.0))), lu)
            fr["cam"] = {
                "pos": pos,
                "target": tgt,
                "roll": roll,
                "fov": fov,
                "sx": 0.0,
                "sy": float(cdef.get("sy", 0.0)),
            }
            if cdef.get("shot_type"):
                fr["cam"]["shot_type"] = str(cdef["shot_type"])
            fr["cut"] = chosen_idx
        else:
            cdef = {}

        # 2) Exact actors (optionally replacing any auto-placed actors)
        if clear_actors and (actors_spec or grab or dir_spec.get("empty_actors")):
            fr_actors = {}
        else:
            fr_actors = dict(fr.get("actors") or {})

        _is_yu_bake = str(bake_data.get("set", "")).startswith("yu_")
        for aname, aspec in actors_spec.items():
            # Optional per-actor trigger_word resolves start_u for react_3step / action beats!
            a_trig_u = trig_u
            if aspec.get("trigger_word"):
                a_trig_u = resolve_trigger_u(
                    aspec["trigger_word"], seg_t0, dur, t_words, t_times,
                    offset_s=float(aspec.get("trigger_offset", 0.0)), default_u=0.25,
                )
            fr_actors[aname] = _apply_actor_spec(aname, aspec, u, t, scales)
            if aspec.get("react_3step"):
                r_spec = dict(aspec["react_3step"])
                if _is_yu_bake and "face_first" not in r_spec:
                    r_spec["face_first"] = True
                if a_trig_u is not None and "start_u" not in aspec["react_3step"]:
                    r_spec["start_u"] = a_trig_u
                apply_react_3step(fr_actors[aname], r_spec, u)

        if grab:
            _apply_grab_behind(fr_actors, grab, u, t, dur, scales)

        # Optional per-cut face override for instant calm -> shock shot-reverse-shot flips
        if cams and cdef.get("faces"):
            for fn_name, fn_expr in cdef["faces"].items():
                if fn_name in fr_actors:
                    fr_actors[fn_name]["face"] = str(fn_expr)

        fr["actors"] = fr_actors

        # 3) Dynamic world states
        if doors_cfg:
            fr["doors"] = {
                "gold": _eval_keyframes(doors_cfg.get("gold", 0.0), u, 0.0),
                "frost": _eval_keyframes(doors_cfg.get("frost", 0.0), u, 0.0),
                "rope": int(_eval_keyframes(doors_cfg.get("rope", 0.0), u, 0.0) > 0.5),
            }
        if wall_v is not None:
            fr["wall_v"] = int(_eval_keyframes(wall_v, u, 1.0)) if isinstance(wall_v, list) else int(wall_v)
        if beam_cfg is not None:
            fr["beam"] = _eval_keyframes(beam_cfg, u, 0.0)
        if day_prog_cfg is not None:
            fr["day_prog"] = _eval_keyframes(day_prog_cfg, u, 0.0)
        if fw_cfg is not None:
            fr["fw"] = _eval_keyframes(fw_cfg, u, 1.0)
        if mugs is not None:
            fr["mugs"] = list(mugs)
        if scarf_cfg is not None:
            fr["scarf_up"] = bool(_eval_keyframes(scarf_cfg, u, 0.0) > 0.5) if isinstance(scarf_cfg, list) else bool(scarf_cfg)
        if breath_cfg is not None:
            fr["breath"] = list(breath_cfg)
        if frost_cfg is not None:
            fr["frost"] = _eval_keyframes(frost_cfg, u, 0.0) if isinstance(frost_cfg, list) else float(frost_cfg)
        if spikes_cfg is not None:
            fr["spikes"] = bool(spikes_cfg)
        if gold_flash_cfg is not None:
            fr["gold_flash"] = _eval_keyframes(gold_flash_cfg, u, 0.0) if isinstance(gold_flash_cfg, list) else float(gold_flash_cfg)
        if fg_layer_cfg is not None:
            fr["fg_layer"] = fg_layer_cfg
        if fx_state_cfg is not None:
            fr["fx_state"] = fx_state_cfg
        if key_light_cfg is not None:
            fr["key_light"] = key_light_cfg
        for _yk in ("umbrella", "porch_door", "rain_vis", "cry", "tears", "act", "cocoa_can", "bus_approach"):
            if _yk in dir_spec:
                _yv = dir_spec[_yk]
                if isinstance(_yv, dict):
                    _out_d = dict(_yv)
                    if _yk == "cocoa_can" and "vis_u" in _out_d:
                        u_lo, u_hi = float(_out_d["vis_u"][0]), float(_out_d["vis_u"][1])
                        _out_d["vis"] = (u_lo <= u <= u_hi)
                    if _yk == "bus_approach" and "x_kfs" in _out_d:
                        _out_d["x"] = _eval_keyframes(_out_d["x_kfs"], u, -36.0)
                    if _yk == "bus_approach" and "energy_kfs" in _out_d:
                        _out_d["energy"] = _eval_keyframes(_out_d["energy_kfs"], u, 1.0)
                    fr[_out_d.get("_k", _yk)] = _out_d
                else:
                    fr[_yk] = _yv
        if "porch_light" in dir_spec:
            _pl = dir_spec["porch_light"]
            if _pl == "blink_on_trigger" and trig_u is not None:
                # Two crisp sharp blinks centered around trigger_word!
                du = u - trig_u
                fr["porch_light"] = 0.05 if ((0.0 <= du < 0.08) or (0.16 <= du < 0.24)) else 1.0
            else:
                fr["porch_light"] = _eval_keyframes(_pl, u, 1.0) if isinstance(_pl, list) else float(_pl)
        if "fry_drop" in dir_spec:
            _fd = dir_spec["fry_drop"]
            if _fd == "drop_on_trigger" and trig_u is not None:
                fr["fry_drop"] = _smoothstep((u - trig_u) / 0.28)
            else:
                fr["fry_drop"] = _eval_keyframes(_fd, u, 0.0) if isinstance(_fd, list) else float(_fd)

    return bake_data
