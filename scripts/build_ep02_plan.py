#!/usr/bin/env python3
"""Build ep02_hear_truth 24fps bake.json with Tsumazi 1-to-1 camera grammar (true meters, classic R6).

Highlights:
  - Target runtime: ~115-125s (~2880 frames @ 24 fps)
  - Focal length: 50-58 mm (compresses background, zero wide-angle block distortion)
  - Zero chaotic Noise shake; smooth Dolly Back when walking + +3-4% micro push-in on static beats
  - Low camera (Z = 0.98-1.14m), diagonal 30-40 deg along street, strict OTS 180-deg rule
  - Frame 0.0 starts directly on Hana's close-up; final 0.25s scarf/snow Wipe for seamless loop
  - Pattern interrupts: 1s top-down when Ren slows down, 5s unbroken low Slow Push-in on quiet beat
  - Dutch roll (3.5-4.5 deg) + Punch-in + pink vignette metadata on [HANA — TRUTH]
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLIP_DIR = ROOT / "bounce" / "clips" / "ep02_hear_truth"
FPS = 24


def _cam(loc, target, lens=52.0, fstop=2.0, roll_deg=0.0):
    fov_deg = round(math.degrees(2.0 * math.atan(18.0 / float(lens))), 2)
    pt = [round(float(x), 3) for x in loc]
    return {
        "pos": pt,
        "loc": pt,
        "target": [round(float(x), 3) for x in target],
        "fov": fov_deg,
        "lens": float(lens),
        "fstop": float(fstop),
        "roll": round(float(roll_deg), 2),
        "sx": 0.0,
        "sy": 0.0,
    }


def _actor(loc, yaw_deg=180.0, face="neutral", breath_phase=0.0):
    y_rad = round(math.radians(float(yaw_deg)), 4)
    return {
        "loc": [round(float(x), 3) for x in loc],
        "rot": [0.0, 0.0, y_rad],
        "yaw": y_rad,
        "face": face,
        "vis": True,
        "joints": {},
        "idle_breath_z": round(0.008 * math.sin(breath_phase), 4),
    }


def build_bake() -> Path:
    timings = json.loads((CLIP_DIR / "timings.json").read_text(encoding="utf-8"))
    dur = float(timings["duration"])
    line_ranges = timings["line_ranges"]
    n_frames = max(24, int(round(dur * FPS)))

    frames = []
    fx_overlays = []
    for lr in line_ranges:
        if lr["role"] == "hana_truth":
            fx_overlays.append({"type": "pink_vignette", "start": lr["start"], "end": lr["end"]})
            fx_overlays.append({"type": "blush_steam", "start": lr["start"], "end": lr["end"]})
        elif lr["role"] == "hana_out" and lr["id"] in (2, 5, 8, 15):
            fx_overlays.append({"type": "anger_mark", "start": lr["start"], "end": min(lr["start"] + 1.1, lr["end"])})
        if "dropped her cocoa" in lr["text"]:
            fx_overlays.append({"type": "speedlines", "start": lr["start"], "end": lr["end"]})
        if "bus had literally driven" in lr["text"]:
            fx_overlays.append({"type": "bus_pass_bokeh", "start": lr["start"], "end": lr["end"]})

    for fi in range(n_frames):
        t = fi / FPS
        active = line_ranges[-1]
        for lr in line_ranges:
            if lr["start"] <= t <= lr["end"] + 0.09:
                active = lr
                break
        lid = active["id"]
        role = active["role"]
        txt = active["text"]
        u = max(0.0, min(1.0, (t - active["start"]) / max(0.08, active["end"] - active["start"])))

        # Expressions
        ren_face = "tired_calm"
        hana_face = "neutral"
        if lid in (7, 10, 14, 17):
            ren_face = "smirk"
        elif lid >= 28:
            ren_face = "smile"
        if role == "hana_truth":
            hana_face = "blush"
        elif role == "hana_out":
            hana_face = "irritated" if lid < 26 else ("shock" if "Wait" in txt else "blush")
        if "For a second, she went completely quiet" in txt or lid in (20, 21):
            hana_face = "sad_down"
        if "dropped her cocoa" in txt or lid == 29:
            hana_face = "shock"

        # Smooth blush ramp (0.4s) when "Her face turned brighter than her scarf"
        blush_fac = 1.0 if hana_face == "blush" else 0.0
        if "brighter than her scarf" in txt:
            blush_fac = round(min(1.0, (t - active["start"]) / 0.40), 3)
            hana_face = "blush"

        push = u * 0.08
        walk_bob_z = 0.0
        if lid <= 4:
            ren_loc = (-12.72, 1.25, 0.0)
            hana_loc = (-11.28, 1.25, 0.0)
            ren_yaw, hana_yaw = 200, 160
            if fi == 0 or lid == 0:
                cam = _cam((-11.30, -0.35 + push, 1.26), (-11.28, 1.25, 1.32), lens=56, fstop=1.9, roll_deg=4.0)
            elif role == "hana_out":
                cam = _cam((-12.22, -0.65 + push, 1.12), (-11.28, 1.25, 1.30), lens=54, fstop=2.0)
            elif lid == 4 and u > 0.45:
                cam = _cam((-12.0, 0.65, 5.2), (-12.0, 1.25, 1.0), lens=50, fstop=3.5)
            else:
                cam = _cam((-12.25, -5.55 + push, 1.32), (-11.98, 2.05, 1.72), lens=50, fstop=2.4)
        elif lid <= 10:
            walk_x = -4.2 + ((lid - 5) + u) * 0.95
            walk_bob_z = abs(math.sin(t * 2.0 * math.pi * 1.04)) * 0.025
            ren_loc = (walk_x - 0.56, 1.30, walk_bob_z)
            hana_loc = (walk_x + 0.56, 1.30, abs(math.sin(t * 2.0 * math.pi * 1.04 + 0.5)) * 0.025)
            ren_yaw, hana_yaw = 204, 156
            if lid == 7:
                sub = int((t - active["start"]) / 0.7) % 3
                if sub == 0:
                    cam = _cam((walk_x + 0.40, -0.25, 1.36), (walk_x + 0.56, 1.30, 1.44), lens=58, fstop=1.8)
                elif sub == 1:
                    cam = _cam((walk_x - 0.10, -0.35, 1.28), (walk_x + 0.35, 1.30, 1.34), lens=56, fstop=1.8)
                else:
                    cam = _cam((walk_x + 0.55, -0.20, 1.28), (walk_x + 0.56, 1.30, 1.30), lens=58, fstop=1.8)
            elif role == "hana_truth":
                cam = _cam((walk_x + 0.45, -0.25 + push, 1.22), (walk_x + 0.56, 1.30, 1.30), lens=58, fstop=1.9, roll_deg=-4.2)
            else:
                cam = _cam((walk_x - 2.35, -1.65, 1.08), (walk_x + 0.10, 1.35, 1.22), lens=52, fstop=2.2)
        else:
            ren_loc = (10.05, 1.25, 0.0)
            hana_loc = (11.30, 1.25, 0.0)
            ren_yaw, hana_yaw = 200, 160
            if "For a second, she went completely quiet" in txt:
                cam = _cam((11.15, -1.45 + u * 0.95, 1.02), (11.30, 1.25, 1.20), lens=56, fstop=1.8)
            elif "ice cubes" in txt or lid == 19:
                cam = _cam((10.05, 2.75, 1.12), (10.05, 1.25, 0.98), lens=54, fstop=2.0)
            elif "dropped her cocoa" in txt or lid == 29:
                cam = _cam((11.15, -0.15, 0.45), (11.28, 1.25, 0.25), lens=52, fstop=2.0)
            elif role == "hana_truth":
                cam = _cam((11.10, -0.35 + push, 1.22), (11.30, 1.25, 1.30), lens=58, fstop=1.8, roll_deg=4.0)
            elif role == "hana_out":
                cam = _cam((10.45, -0.75 + push, 1.14), (11.30, 1.25, 1.30), lens=54, fstop=2.0)
            else:
                cam = _cam((8.50, -4.95 + push, 1.32), (10.78, 2.15, 1.48), lens=50, fstop=2.4)

        wipe_active = fi >= n_frames - 4
        if wipe_active:
            w_u = (fi - (n_frames - 4)) / 3.0
            cam["pos"][1] += w_u * 0.9
            cam["loc"][1] = cam["pos"][1]

        frames.append({
            "t": round(t, 4),
            "cut": lid,
            "cam": cam,
            "actors": {
                "ren": _actor(ren_loc, ren_yaw, ren_face, t * 2.1),
                "hana": _actor(hana_loc, hana_yaw, hana_face, t * 2.1 + 1.2),
            },
            "faces": {
                "ren": ren_face,
                "hana": hana_face,
            },
            "blush_fac": blush_fac,
            "breath_actors": ["ren", "hana"],
            "wipe_scarf": wipe_active,
        })

    bake = {
        "ep02": True,
        "set": "ep02_winter_street",
        "look": "sr_winter_dusk",
        "fps": FPS,
        "duration": dur,
        "disable_cam_noise": True,
        "interpolation": "CONSTANT",
        "subtitle_safe_zone_pct": [60, 65],
        "fx_overlays": fx_overlays,
        "music_stop_ranges": timings.get("music_stop_ranges", []),
        "actors": {
            "ren": "sr_ren",
            "hana": "sr_hana",
        },
        "actor_scales": {
            "ren": round(1.75 / 5.305, 6),
            "hana": round((1.75 / 5.305) * 0.89, 6),
        },
        "frames": frames,
    }
    out_p = CLIP_DIR / "bake.json"
    out_p.write_text(json.dumps(bake, indent=None), encoding="utf-8")
    print(f"[BAKE] Wrote {out_p} ({len(frames)} frames @ {FPS} fps, {dur:.2f}s, portable sr_ren/sr_hana schema)", flush=True)
    return out_p


if __name__ == "__main__":
    build_bake()
