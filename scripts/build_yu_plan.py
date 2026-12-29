"""Assemble Engine v2 plan.json and bake all segments for `yellow_umbrella` / `Yellow_umbrella_v2`.

Camera & pose rules (STYLE_NOTES.md):
  - Minimum 3.9-4.2 studs center separation when R6 actors stand side-by-side (zero arm clipping).
  - 9:16 vertical sensor_fit FOV math: wide/two-shots give >= 10.2 studs horizontal span (no arm cropping)
    and generous sky/house headroom (no canopy beam cutting across Hero's bucket hat).
  - Alternate varied shot types: low_angle establishing, medium two-shot, over-the-shoulder (OTS),
    knees_up single/duo, warm cafe booth, porch wide, and climax POV -> wide.
"""
import argparse
import json
import math
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "bounce", "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import director  # noqa: E402

CLIP = os.path.join(ROOT, "bounce", "clips", "yellow_umbrella")
TIMINGS_P = os.path.join(CLIP, "timings.json")
PLAN_P = os.path.join(CLIP, "plan.json")
SEGS_DIR = os.path.join(CLIP, "segs")
FPS = 24

CAST = {
    "hero": "hero_bucket_yu",
    "maya": "maya",
    "father": "father",
}

LOOKDEV_INDICES = [1, 3, 4, 9, 13, 14]


def normalize_timings(tm):
    """Ensure tm has string `lines`, `line_ranges`, and per-line `[t0, t1]` spans regardless of timings.json origin."""
    words = list(tm.get("words") or [])
    times = list(tm.get("times") or [])
    dur_total = float(tm.get("duration") or (times[-1][1] if times else 60.0))
    raw_lines = tm.get("lines")
    speech_dicts = list(tm.get("speech_lines") or tm.get("segments") or tm.get("units") or [])

    line_texts = []
    explicit_spans = []
    if isinstance(raw_lines, list) and raw_lines and isinstance(raw_lines[0], dict):
        for sp in raw_lines:
            if sp.get("kind", "speech") != "speech":
                continue
            line_texts.append(str(sp.get("text", "")).strip())
            if "t0" in sp and "t1" in sp:
                explicit_spans.append((float(sp["t0"]), float(sp["t1"])))
    elif isinstance(raw_lines, list) and raw_lines:
        line_texts = [str(x).strip() for x in raw_lines if str(x).strip()]
        if speech_dicts:
            for sp in speech_dicts:
                if sp.get("kind", "speech") == "speech" and "t0" in sp and "t1" in sp:
                    explicit_spans.append((float(sp["t0"]), float(sp["t1"])))
    elif speech_dicts:
        for sp in speech_dicts:
            if sp.get("kind", "speech") != "speech":
                continue
            line_texts.append(str(sp.get("text", "")).strip())
            if "t0" in sp and "t1" in sp:
                explicit_spans.append((float(sp["t0"]), float(sp["t1"])))
    elif words:
        cur = []
        s_t0 = float(times[0][0]) if times else 0.0
        for wi, w in enumerate(words):
            cur.append(str(w))
            if str(w).endswith((".", "!", "?")) or wi == len(words) - 1:
                line_texts.append(" ".join(cur))
                e_t1 = float(times[wi][1]) if wi < len(times) else dur_total
                explicit_spans.append((s_t0, e_t1))
                cur = []
                if wi + 1 < len(times):
                    s_t0 = float(times[wi + 1][0])

    if not line_texts:
        line_texts = ["Save me a seat."]
        explicit_spans = [(0.0, dur_total)]

    raw_lr = tm.get("line_ranges")
    n_lines = len(line_texts)
    n_words = len(words)
    if isinstance(raw_lr, list) and len(raw_lr) == n_lines:
        line_ranges = [[int(r[0]), int(r[1])] for r in raw_lr]
    elif explicit_spans and len(explicit_spans) == n_lines and times:
        line_ranges = []
        for t0_l, t1_l in explicit_spans:
            hits = [wi for wi, (ws, we) in enumerate(times) if (t0_l - 0.12) <= 0.5 * (float(ws) + float(we)) <= (t1_l + 0.12)]
            if hits:
                line_ranges.append([hits[0], hits[-1] + 1])
            else:
                best_i = min(range(len(times)), key=lambda wi: abs(float(times[wi][0]) - t0_l))
                line_ranges.append([best_i, min(len(times), best_i + 1)])
    else:
        line_ranges = []
        cursor = 0
        counts = [max(1, len(re.findall(r"\S+", lt))) for lt in line_texts]
        tot_c = max(1, sum(counts))
        for ci, cnt in enumerate(counts):
            if ci == n_lines - 1:
                w0, w1 = min(cursor, max(0, n_words - 1)), n_words
            else:
                span = max(1, int(round(n_words * (cnt / tot_c)))) if n_words else 0
                w0 = min(cursor, max(0, n_words - 1)) if n_words else 0
                w1 = min(n_words, w0 + span)
                cursor = w1
            line_ranges.append([w0, w1])

    line_spans = list(explicit_spans)
    if len(line_spans) != n_lines:
        line_spans = []
        for li, r in enumerate(line_ranges):
            if times and len(times) > 0:
                w0 = min(max(0, int(r[0])), len(times) - 1)
                w1 = min(max(w0 + 1, int(r[1])), len(times))
                line_spans.append((float(times[w0][0]), float(times[w1 - 1][1])))
            else:
                line_spans.append((dur_total * (li / max(1, n_lines)), dur_total * ((li + 1) / max(1, n_lines))))

    act2_raw = tm.get("act2_start")
    act2_val = float(act2_raw) if (act2_raw is not None and float(act2_raw) > 0.1) else 0.0
    if act2_val <= 0.1 and line_spans:
        act2_kws = ("god, i miss", "i miss her", "funeral", "three years", "empty space", "save me a seat, okay", "broke down")
        for li, lt in enumerate(line_texts):
            low_lt = lt.lower()
            if any(kw in low_lt for kw in act2_kws):
                act2_val = float(line_spans[li][0])
                break
        if act2_val <= 0.1:
            for li in range(1, len(line_spans)):
                gap = float(line_spans[li][0]) - float(line_spans[li - 1][1])
                if gap >= 0.90 and float(line_spans[li][0]) >= 40.0:
                    act2_val = float(line_spans[li][0])
                    break
        if act2_val <= 0.1:
            fallback_idx = min(13, len(line_spans) - 1)
            act2_val = float(line_spans[fallback_idx][0])

    norm_tm = dict(tm)
    norm_tm["lines"] = line_texts
    norm_tm["line_ranges"] = line_ranges
    norm_tm["duration"] = dur_total
    norm_tm["act2_start"] = round(act2_val, 3)
    norm_tm["_explicit_spans"] = explicit_spans
    return norm_tm


def _base_beat_frames(t0, t1, set_name, look_name, fps=FPS):
    dur = max(0.35, t1 - t0)
    n = max(12, int(round(dur * fps)) + 1)
    return {
        "fps": int(fps),
        "set": set_name,
        "look": look_name,
        "actors": dict(CAST),
        "actor_scales": {"hero": 1.0, "maya": 0.96, "father": 1.18},
        "frames": [
            {
                "cam": {"pos": [0.0, 14.0, 3.2], "target": [0.0, 0.0, 3.4], "fov": 56.0, "roll": 0.0, "sx": 0.0, "sy": 0.0},
                "actors": {},
            }
            for _ in range(n)
        ],
    }


def _build_beats(tm, fps=FPS):
    tm = normalize_timings(tm)
    lines = tm["lines"]
    lr = tm["line_ranges"]
    times = tm.get("times") or []
    explicit_spans = tm.get("_explicit_spans") or []
    dur_total = float(tm["duration"])
    act2_start = float(tm.get("act2_start") or 0.0)

    beats = []
    n_lines = len(lines)
    for i, ln in enumerate(lines):
        if explicit_spans and len(explicit_spans) == n_lines:
            t0 = 0.0 if i == 0 else float(explicit_spans[i][0])
            t1 = dur_total if i == n_lines - 1 else float(explicit_spans[i + 1][0])
        elif times and i < len(lr):
            w0 = min(max(0, lr[i][0]), len(times) - 1)
            t0 = 0.0 if i == 0 else float(times[w0][0])
            if i == n_lines - 1:
                t1 = dur_total
            else:
                w_nxt = min(max(0, lr[i + 1][0]), len(times) - 1)
                t1 = float(times[w_nxt][0])
        else:
            t0 = dur_total * (i / max(1, n_lines))
            t1 = dur_total * ((i + 1) / max(1, n_lines))
        if t1 <= t0 + 0.25:
            t1 = min(dur_total, t0 + 0.5) if t0 + 0.5 <= dur_total else t0 + 0.5

        set_name = "yu_street"
        look_name = "yu_day"
        ambient = None
        music_mode = "normal"
        foley = []
        d = {
            "replace_actors": True,
            "rain_vis": False,
            "umbrella": None,
            "actor_scales": {"hero": 1.0, "maya": 0.96, "father": 1.18},
        }
        in_act2 = (act2_start > 0.1 and t0 >= act2_start - 0.1)
        low_ln = ln.lower()

        if i == 0 and not in_act2:
            # Beat 0: 3/4 diagonal low-angle morning street establishing shot (cobblestone foreground + houses receding + sky!)
            set_name, look_name = "yu_street", "yu_day"
            d["actors"] = {
                "maya": {
                    "loc": [-9.2, -3.2, 0.0], "yaw": -28.0, "face": "happy", "pose": "point",
                    "react_3step": director.react_3step(0.12, "happy", "angry", (0.35, 0.0), 18.0, 2.0, face_first=True),
                },
                "hero": {"loc": [-4.2, -2.7, 0.0], "yaw": 12.0, "face": "worried", "pose": "idle"},
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [0.8, 10.2, 2.25],
                "target": [-6.9, -3.0, 3.65],
                "pos2": [0.0, 9.4, 2.35],
                "target2": [-6.9, -3.0, 3.70],
                "fov": 60.0,
                "fov2": 57.0,
                "ease": "out",
            }]

        elif (not in_act2) and (i == 1) and ("october" not in low_ln):
            # Beat 1 (LOOKDEV #1): Dynamic diagonal low-angle street walk (cobblestone + houses + trees + blue sky)
            set_name, look_name = "yu_street", "yu_day"
            d["actors"] = {
                "maya": {"loc": [-9.1, -3.7, 0.0], "yaw": -20.0, "face": "happy", "pose": "walk"},
                "hero": {"loc": [-4.2, -2.6, 0.0], "yaw": 8.0, "face": "happy", "pose": "walk"},
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [2.0, 10.2, 2.15],
                "target": [-6.8, -3.2, 3.55],
                "pos2": [0.8, 9.4, 2.30],
                "target2": [-6.8, -3.2, 3.60],
                "fov": 60.0,
                "fov2": 57.0,
                "ease": "smooth",
            }]

        elif (not in_act2) and (i == 2 or "twenty minutes" in low_ln):
            # Beat 2: Warm sunset walk & porch chat (Over-the-shoulder angle from Hero side looking toward Maya on porch!)
            set_name, look_name = "yu_street", "yu_sunset"
            d["porch_door"] = 0.0
            d["actors"] = {
                "hero": {"loc": [7.5, -2.4, 0.0], "yaw": -146.0, "face": "happy", "pose": "idle"},
                "maya": {"loc": [12.4, -6.5, 0.72], "yaw": 34.0, "face": "happy", "pose": "idle"},
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [4.2, 4.4, 3.7],
                "target": [11.0, -5.6, 3.5],
                "pos2": [4.8, 3.8, 3.6],
                "target2": [11.0, -5.6, 3.55],
                "fov": 54.0,
                "fov2": 51.0,
                "ease": "smooth",
            }]

        elif (not in_act2) and (i == 3 or "nine o'clock" in low_ln or "porch" in low_ln):
            # Beat 3 (LOOKDEV #2): Porch goodbye — Father clearly visible under high eave (z=8.4), Maya beside doorway, Hero on cobblestone
            set_name, look_name = "yu_street", "yu_sunset"
            d["porch_door"] = 0.88
            d["porch_light"] = "blink_on_trigger"
            d["trigger_word"] = "flicking" if "flicking" in low_ln else "nine"
            foley = [{"name": "switch", "at_word": d["trigger_word"], "gain": 0.85}]
            d["actors"] = {
                "father": {"loc": [10.6, -8.3, 0.72], "yaw": 0.0, "face": "angry", "pose": "point"},
                "maya": {"loc": [13.5, -6.4, 0.72], "yaw": 24.0, "face": "happy", "pose": "idle"},
                "hero": {"loc": [7.5, -2.0, 0.0], "yaw": -18.0, "face": "shock", "pose": "idle"},
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [10.4, 12.6, 2.55],
                "target": [10.5, -5.5, 4.10],
                "pos2": [10.5, 11.4, 2.65],
                "target2": [10.5, -5.5, 4.15],
                "fov": 60.0,
                "fov2": 57.0,
            }]

        elif (not in_act2) and (not any(k in low_ln for k in ("walking home", "walk home", "poured", "october"))) and (i == 4 or ("fries" in low_ln) or ("café" in low_ln) or ("cafe" in low_ln)):
            # Beat 4 (LOOKDEV #3): Warm evening cafe booth — stepped-back camera so BOTH outer arms fit with generous margin!
            set_name, look_name = "yu_cafe", "yu_cafe"
            d["rain_vis"] = False
            d["trigger_word"] = "fries"
            d["fry_drop"] = "drop_on_trigger"
            foley = [{"name": "pop", "at_word": "fries", "gain": 0.7}]
            d["actors"] = {
                "hero": {
                    "loc": [-2.15, -1.9, 0.0], "yaw": -54.0, "face": "shock", "pose": "idle",
                    "react_3step": director.react_3step(0.08, "happy", "shock", (0.4, 0.0), 16.0, 4.0, face_first=True),
                },
                "maya": {
                    "loc": [2.15, -1.9, 0.0], "yaw": 54.0, "face": "happy", "pose": "idle",
                    "joints": {
                        "Torso": [math.radians(-6), math.radians(-2), math.radians(8)],
                        "Right Arm": [math.radians(82), math.radians(-16), math.radians(10)],
                        "Left Arm": [math.radians(22), math.radians(10), math.radians(-6)],
                    },
                },
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [0.0, 12.6, 4.10],
                "target": [0.0, -1.9, 3.25],
                "pos2": [0.1, 11.4, 3.95],
                "target2": [0.0, -1.9, 3.30],
                "fov": 60.0,
                "fov2": 57.0,
            }]

        elif (not in_act2) and (i == 5 or ("headphones" in low_ln) or ("notebook" in low_ln) or ("soaked" in low_ln)):
            # Beat 5: Cozy cafe medium knees-up close-up focused on Maya playfully stealing headphones & doodling
            set_name, look_name = "yu_cafe", "yu_cafe"
            d["rain_vis"] = False
            d["actors"] = {
                "hero": {"loc": [-2.2, -1.9, 0.0], "yaw": -46.0, "face": "worried", "pose": "idle"},
                "maya": {"loc": [2.15, -1.9, 0.0], "yaw": 34.0, "face": "happy", "pose": "point"},
            }
            d["cams"] = [director.knees_up_cam([2.15, -1.9, 0.0], yaw_deg=24.0, side_deg=-22.0, dist=8.2, fov=50.0, scale=0.96)]

        elif (not in_act2) and (i == 6 or ("birthday" in low_ln) or ("painted" in low_ln) or ("three blocks" in low_ln)):
            # Beat 6: Birthday gift! Hero holds intact bright yellow umbrella, spaced 4.2 studs from Maya
            set_name, look_name = "yu_street", "yu_sunset"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.05, 0.25, 3.15], "rot": [5, -5, 0], "crooked": False}
            d["actors"] = {
                "hero": {
                    "loc": [-2.1, -2.4, 0.0], "yaw": -10.0, "face": "happy", "pose": "idle",
                    "joints": {
                        "Right Arm": [math.radians(82), math.radians(-10), math.radians(6)],
                        "Left Arm": [math.radians(16), math.radians(10), math.radians(-6)],
                    },
                },
                "maya": {"loc": [2.1, -2.5, 0.0], "yaw": 14.0, "face": "happy", "pose": "wave"},
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [0.0, 14.2, 2.85],
                "target": [0.0, -2.45, 3.85],
                "pos2": [0.2, 13.0, 3.0],
                "target2": [0.0, -2.45, 3.90],
                "fov": 58.0,
                "fov2": 55.0,
            }]

        elif (not in_act2) and (i == 7 or ("sunny" in low_ln) or ("everywhere" in low_ln)):
            # Beat 7 (LOOKDEV #4): Carrying bright yellow umbrella even in sunny weather (low-angle street walk)
            set_name, look_name = "yu_street", "yu_day"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.05, 0.25, 3.15], "rot": [5, -5, 0], "crooked": False}
            d["actors"] = {
                "hero": {
                    "loc": [-2.05, -2.3, 0.0], "yaw": -8.0, "face": "happy", "pose": "walk",
                    "joints": {"Right Arm": [math.radians(82), math.radians(-10), math.radians(6)]},
                },
                "maya": {"loc": [2.15, -2.6, 0.0], "yaw": 12.0, "face": "happy", "pose": "walk"},
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [1.8, 13.8, 2.15],
                "target": [0.05, -2.45, 3.80],
                "pos2": [0.8, 12.5, 2.35],
                "target2": [0.05, -2.45, 3.85],
                "fov": 58.0,
                "fov2": 55.0,
            }]

        elif (not in_act2) and (i == 8 or ("slowpoke" in low_ln) or ("confess" in low_ln)):
            # Beat 8: Warm sunset confession joke — medium two-shot
            set_name, look_name = "yu_street", "yu_sunset"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.0, 0.2, 3.15], "rot": [4, -4, 0], "crooked": False}
            d["actors"] = {
                "hero": {
                    "loc": [-2.1, -2.3, 0.0], "yaw": -16.0, "face": "happy", "pose": "idle",
                    "joints": {"Right Arm": [math.radians(78), math.radians(-10), math.radians(6)]},
                },
                "maya": {"loc": [2.1, -2.5, 0.0], "yaw": 20.0, "face": "happy", "pose": "point"},
            }
            d["cams"] = [{
                "u": 0.0,
                "pos": [-0.6, 13.6, 3.1],
                "target": [0.0, -2.4, 3.75],
                "pos2": [0.4, 12.4, 3.2],
                "target2": [0.0, -2.4, 3.80],
                "fov": 56.0,
                "fov2": 53.0,
            }]

        # ===== STORM WALK BEFORE PAUSE (Beats 9..12) =====
        elif not in_act2:
            set_name, look_name = "yu_street", "yu_rain"
            ambient = "rain"
            d["rain_vis"] = True
            is_storm = any(k in low_ln for k in ("october", "poured", "storm", "break", "always", "bus stop"))
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.30, 0.22, 3.15], "rot": [16, -6, 0], "crooked": is_storm}
            near_porch = (i >= 12) or ("always" in low_ln) or ("corner" in low_ln) or ("bus stop" in low_ln)
            d["actors"] = {
                "hero": {
                    "loc": [7.5 if near_porch else -2.1, -2.2 if near_porch else -2.4, 0.0],
                    "yaw": -12.0, "face": "happy", "pose": "idle" if near_porch else "walk",
                    "joints": {"Right Arm": [math.radians(82), math.radians(-10), math.radians(6)]},
                },
                "maya": {
                    "loc": [12.4 if near_porch else 2.2, -6.5 if near_porch else -2.7, 0.72 if near_porch else 0.0],
                    "yaw": 18.0, "face": "happy", "pose": "idle" if near_porch else "walk",
                },
            }
            if "always" in low_ln or "bus stop" in low_ln:
                music_mode = "cut_hard"
                d["fx_state"] = "shock"
                d["trigger_word"] = "always" if "always" in low_ln else "stop"
                foley = [{"name": "heartbeat", "at_word": d["trigger_word"], "gain": 0.85}]
            cx = 9.95 if near_porch else 0.05
            cy = -4.35 if near_porch else -2.55
            d["cams"] = [{
                "u": 0.0, "pos": [cx - 1.2, cy + 16.5, 3.0], "target": [cx, cy, 3.65],
                "pos2": [cx - 0.5, cy + 15.0, 3.15], "target2": [cx, cy, 3.70], "fov": 58.0, "fov2": 55.0,
            }]

        # ===== ACT 2: AFTER [PAUSE 1.2s] (yu_memorial + yu_night, sad, father hug, YU_UMB_CLOSED, tears, climax_pov_to_wide) =====
        elif i == n_lines - 1 or ("save me a seat, okay" in low_ln) or ("tell them" in low_ln) or ("remember how" in low_ln):
            # Beat 16: Final memorial frame ("Save me a seat, okay?") -> sad Hero w/ crooked open umbrella + loop
            set_name, look_name = "yu_memorial", "yu_night"
            ambient = "rain"
            music_mode = "cut_hard"
            d["rain_vis"] = True
            d["tears"] = True
            d["cry"] = True
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.35, 0.15, 3.12], "rot": [5, -14, 0], "crooked": True}
            d["actors"] = {
                "hero": {
                    "loc": [0.0, -1.8, 0.06], "yaw": 12.0, "face": "sad", "pose": "idle",
                    "joints": {"Right Arm": [math.radians(80), math.radians(-10), math.radians(6)]},
                }
            }
            d["cams"] = [{
                "u": 0.0, "pos": [0.4, 9.6, 3.2], "target": [0.0, -3.2, 3.0],
                "pos2": [0.8, 11.4, 3.6], "target2": [0.0, -3.2, 2.9], "fov": 56.0, "fov2": 60.0,
            }]

        elif any(k in low_ln for k in ("funeral", "hugged", "grave", "stone", "memorial", "dad", "father", "broke down")):
            # Beat 14: Memorial hug w/ Father + closed crooked yellow umbrella + 3D glowing tears
            set_name, look_name = "yu_memorial", "yu_night"
            ambient = "rain"
            music_mode = "piano_delay"
            d["rain_vis"] = True
            d["cry"] = True
            d["tears"] = True
            d["umbrella"] = {"mode": "closed", "pos": [2.8, -3.75, 0.14], "rot": [78, 12, -28], "crooked": True}
            d["actors"] = {
                "father": {
                    "loc": [-1.25, -2.55, 0.06], "yaw": -84.0, "face": "sad", "pose": "idle",
                    "joints": {
                        "Torso": [math.radians(-10), 0.0, 0.0],
                        "Head": [math.radians(12), math.radians(4), 0.0],
                        "Left Arm": [math.radians(78), math.radians(-14), math.radians(14)],
                        "Right Arm": [math.radians(78), math.radians(14), math.radians(-14)],
                    },
                },
                "hero": {
                    "loc": [1.25, -2.55, 0.06], "yaw": 88.0, "face": "sad", "pose": "idle",
                    "joints": {
                        "Torso": [math.radians(-8), 0.0, 0.0],
                        "Head": [math.radians(10), math.radians(-4), 0.0],
                        "Left Arm": [math.radians(82), math.radians(-14), math.radians(14)],
                        "Right Arm": [math.radians(82), math.radians(14), math.radians(-14)],
                    },
                },
            }
            d["cams"] = [{
                "u": 0.0, "pos": [5.2, 8.8, 3.65], "target": [-0.2, -3.8, 2.75],
                "pos2": [4.8, 7.8, 3.55], "target2": [-0.2, -3.8, 2.80], "fov": 56.0, "fov2": 53.0,
            }]

        elif any(k in low_ln for k in ("miss", "god", "idiot", "quiet")):
            # Beat 13: "God, I miss her..." at night memorial holding closed crooked yellow umbrella + 3D tears
            set_name, look_name = "yu_memorial", "yu_night"
            ambient = "rain"
            music_mode = "cut_hard"
            d["rain_vis"] = True
            d["tears"] = True
            d["cry"] = True
            d["fx_state"] = "shock"
            d["trigger_word"] = "miss" if "miss" in low_ln else "idiot"
            d["umbrella"] = {"mode": "closed", "holder": "hero", "offset": [0.95, 0.82, 0.82], "rot": [-28, -14, 10], "crooked": True}
            d["actors"] = {
                "hero": {
                    "loc": [0.0, -2.1, 0.06], "yaw": -8.0, "face": "sad", "pose": "idle",
                    "joints": {
                        "Head": [math.radians(10), math.radians(4), 0.0],
                        "Right Arm": [math.radians(60), math.radians(-14), math.radians(8)],
                        "Left Arm": [math.radians(14), math.radians(9), math.radians(-6)],
                    },
                    "react_3step": director.react_3step(0.05, "sad", "sad", (0.0, -0.35), 0.0, 10.0, face_first=True),
                },
            }
            d["cams"] = [{
                "u": 0.0, "pos": [1.8, 7.6, 3.45], "target": [0.0, -2.3, 3.15],
                "pos2": [1.4, 6.6, 3.35], "target2": [0.0, -2.3, 3.10], "fov": 52.0, "fov2": 49.0,
            }]

        else:
            # Beat 15: Solitary 3-years-later rain walk w/ crooked open umbrella + climax_pov_to_wide + 3D tears
            set_name, look_name = "yu_memorial", "yu_night"
            ambient = "rain"
            music_mode = "piano_delay"
            d["rain_vis"] = True
            d["tears"] = True
            d["cry"] = True
            d["trigger_word"] = "umbrella"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.35, 0.15, 3.12], "rot": [5, -14, 0], "crooked": True}
            d["actors"] = {
                "hero": {
                    "loc": [-0.35, -2.4, 0.06], "yaw": -6.0, "face": "sad", "pose": "walk",
                    "joints": {"Right Arm": [math.radians(82), math.radians(-12), math.radians(6)]},
                },
            }
            d["climax_pov_to_wide"] = {"actor": "hero", "split_u": 0.42, "pov_look_down": 1.65, "wide_dist": 24.0, "wide_elev": 8.5, "wide_fov": 62.0}

        beats.append({
            "idx": i,
            "t0": round(t0, 3),
            "t1": round(t1, 3),
            "text": ln,
            "set": set_name,
            "look": look_name,
            "ambient": ambient,
            "music_mode": music_mode,
            "foley": foley,
            "dir": d,
        })
    return beats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip-dir", default=CLIP)
    ap.add_argument("--fps", type=int, default=FPS)
    args = ap.parse_args()

    clip_dir = os.path.abspath(args.clip_dir)
    fps = int(args.fps)
    timings_p = os.path.join(clip_dir, "timings.json")
    plan_p = os.path.join(clip_dir, "plan.json")
    segs_dir = os.path.join(clip_dir, "segs")

    raw_tm = json.load(open(timings_p, encoding="utf-8"))
    tm = normalize_timings(raw_tm)
    if (raw_tm.get("act2_start") is None or float(raw_tm.get("act2_start") or 0.0) <= 0.1) and tm.get("act2_start"):
        raw_tm["act2_start"] = tm["act2_start"]
        json.dump(raw_tm, open(timings_p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    beats = _build_beats(tm, fps=fps)
    plan = {
        "clip": os.path.basename(clip_dir),
        "fps": fps,
        "duration": tm["duration"],
        "cast": CAST,
        "lookdev_indices": [idx for idx in LOOKDEV_INDICES if idx < len(beats)],
        "beats": beats,
    }
    json.dump(plan, open(plan_p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    if os.path.isdir(segs_dir):
        shutil.rmtree(segs_dir)
    os.makedirs(segs_dir, exist_ok=True)
    for b in beats:
        i = b["idx"]
        bd = _base_beat_frames(b["t0"], b["t1"], b["set"], b["look"], fps=fps)
        director.apply_to_bake(bd, b["dir"], timings=tm, seg_t0=b["t0"])
        sd = os.path.join(segs_dir, f"{i:03d}")
        os.makedirs(sd, exist_ok=True)
        json.dump(bd, open(os.path.join(sd, "bake.json"), "w", encoding="utf-8"))
    print(f"Wrote plan.json ({len(beats)} beats, {tm['duration']}s @ {fps}fps) and baked {len(beats)} segments -> {segs_dir}")


if __name__ == "__main__":
    main()
