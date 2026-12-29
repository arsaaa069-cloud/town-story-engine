"""Assemble Engine v2 plan.json and bake all 17 segments for revised `yellow_umbrella`."""
import json
import math
import os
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
FPS = 30

CAST = {
    "hero": "hero_bucket_yu",
    "maya": "maya",
    "father": "father",
}

# Exact 6 requested Stage 0 --lookdev shots:
# 1: #1  Morning bus stop (yu_day, NO rain, NO umbrella, Maya happily smiling!)
# 2: #3  Evening porch (yu_sunset, Father clearly visible in doorway, NO umbrella!)
# 3: #4  Bright warm cafe (yu_cafe, both in 2D hoodies w/ fries tray!)
# 4: #9  October overcast rain (yu_overcast, both under open yellow umbrella w/ smiley!)
# 5: #13 After [PAUSE 1.2s]: slim closed yellow umbrella w/ J-handle, Hero SAD!
# 6: #14 Bright overcast memorial (yu_overcast, pale stone, candles, yellow flowers, face-to-face hug!)
LOOKDEV_INDICES = [1, 3, 4, 9, 13, 14]


def _base_beat_frames(t0, t1, set_name, look_name):
    dur = max(0.35, t1 - t0)
    n = max(12, int(round(dur * FPS)) + 1)
    return {
        "fps": FPS,
        "set": set_name,
        "look": look_name,
        "actors": dict(CAST),
        "actor_scales": {"hero": 1.0, "maya": 0.96, "father": 1.18},
        "frames": [
            {
                "cam": {"pos": [0.0, 10.0, 3.4], "target": [0.0, 0.0, 2.8], "fov": 48.0, "roll": 0.0, "sx": 0.0, "sy": 0.0},
                "actors": {},
            }
            for _ in range(n)
        ],
    }


def _build_beats(tm):
    lines = tm["lines"]
    lr = tm["line_ranges"]
    times = tm["times"]
    dur_total = float(tm["duration"])

    beats = []
    for i, ln in enumerate(lines):
        w0 = lr[i][0]
        t0 = 0.0 if i == 0 else float(times[w0][0])
        t1 = dur_total if i == len(lines) - 1 else float(times[lr[i + 1][0]][0])
        if t1 <= t0 + 0.15:
            t1 = t0 + 0.5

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

        # ===== HALF 1: BRIGHT DAY & WARM SUNSET (NO RAIN!) =====
        if i == 0:
            # Hook at bright morning bus stop — NO umbrella yet!
            set_name, look_name = "yu_street", "yu_day"
            d["actors"] = {
                "hero": {"loc": [-7.9, -4.4, 0.0], "yaw": -20.0, "face": "worried", "pose": "idle"},
                "maya": {
                    "loc": [-5.8, -4.5, 0.0], "yaw": 24.0, "face": "happy", "pose": "point",
                    "react_3step": director.react_3step(0.10, "happy", "angry", (0.35, 0.0), 18.0, 2.0),
                },
            }
            d["cams"] = [{
                "u": 0.0, "pos": [-4.6, 5.2, 4.0], "target": [-6.85, -4.45, 3.3],
                "pos2": [-5.4, 3.6, 3.75], "target2": [-6.85, -4.45, 3.35], "fov": 50.0, "fov2": 46.0, "ease": "out",
            }]

        elif i == 1:
            # LOOKDEV #1: Bright morning bus stop, NO rain, NO umbrella, Maya happily smiling!
            set_name, look_name = "yu_street", "yu_day"
            d["actors"] = {
                "hero": {"loc": [-8.1, -4.5, 0.0], "yaw": -16.0, "face": "happy", "pose": "idle"},
                "maya": {"loc": [-5.7, -4.55, 0.0], "yaw": 18.0, "face": "happy", "pose": "walk"},
            }
            d["cams"] = [{
                "u": 0.0, "pos": [-6.6, 5.6, 3.9], "target": [-6.9, -4.5, 3.1],
                "pos2": [-6.6, 4.8, 3.8], "target2": [-6.9, -4.5, 3.15], "fov": 52.0, "fov2": 48.0,
            }]

        elif i == 2:
            # Warm sunset walk home & porch stand (20 minutes, NO rain, NO umbrella)
            set_name, look_name = "yu_street", "yu_sunset"
            d["porch_door"] = 0.0
            d["actors"] = {
                "hero": {"loc": [8.3, -1.6, 0.0], "yaw": -28.0, "face": "happy", "pose": "idle"},
                "maya": {"loc": [11.6, -4.1, 0.72], "yaw": 26.0, "face": "happy", "pose": "idle"},
            }
            d["cams"] = [director.knees_up_cam([10.0, -2.8, 0.35], yaw_deg=0.0, side_deg=-18.0, dist=8.2, fov=50.0)]

        elif i == 3:
            # LOOKDEV #2: Porch goodbye, warm sunset, NO umbrella blocking Father flicking doorway light!
            set_name, look_name = "yu_street", "yu_sunset"
            d["porch_door"] = 0.88
            d["porch_light"] = "blink_on_trigger"
            d["trigger_word"] = "flicking"
            foley = [{"name": "switch", "at_word": "flicking", "gain": 0.85}]
            d["actors"] = {
                "father": {"loc": [10.2, -5.75, 0.72], "yaw": 0.0, "face": "angry", "pose": "point"},
                "maya": {"loc": [12.1, -4.05, 0.72], "yaw": 34.0, "face": "happy", "pose": "idle"},
                "hero": {"loc": [7.8, -1.35, 0.0], "yaw": -28.0, "face": "shock", "pose": "idle"},
            }
            d["cams"] = [{
                "u": 0.0, "pos": [9.0, 8.6, 4.1], "target": [10.0, -4.1, 3.35],
                "pos2": [9.3, 7.6, 3.95], "target2": [10.0, -4.2, 3.45], "fov": 56.0, "fov2": 52.0,
            }]

        elif i == 4:
            # LOOKDEV #3: Warm evening cafe, smooth puffers, stealing fries + trigger_word drop!
            set_name, look_name = "yu_cafe", "dramatic_warm"
            d["rain_vis"] = False
            d["trigger_word"] = "fries"
            d["fry_drop"] = "drop_on_trigger"
            foley = [{"name": "pop", "at_word": "fries", "gain": 0.7}]
            d["actors"] = {
                "hero": {
                    "loc": [-1.88, -1.9, 0.0], "yaw": -46.0, "face": "shock", "pose": "idle",
                    "react_3step": director.react_3step(0.08, "happy", "shock", (0.4, 0.0), 16.0, 4.0),
                },
                "maya": {
                    "loc": [1.88, -1.9, 0.0], "yaw": 46.0, "face": "happy", "pose": "idle",
                    "joints": {
                        "Right Arm": [math.radians(88), 0.0, math.radians(-16)],
                        "Left Arm": [math.radians(24), 0.0, math.radians(10)],
                    },
                },
            }
            d["cams"] = [{
                "u": 0.0, "pos": [0.0, 8.2, 4.35], "target": [0.0, -1.9, 3.0],
                "pos2": [0.1, 7.4, 4.15], "target2": [0.0, -1.9, 3.05], "fov": 54.0, "fov2": 51.0,
            }]

        elif i == 5:
            # Stealing headphones & doodling angry faces in notebook
            set_name, look_name = "yu_cafe", "dramatic_warm"
            d["rain_vis"] = False
            d["actors"] = {
                "hero": {"loc": [-1.88, -1.9, 0.0], "yaw": -42.0, "face": "happy", "pose": "idle"},
                "maya": {"loc": [1.88, -1.9, 0.0], "yaw": 42.0, "face": "happy", "pose": "point"},
            }
            d["cams"] = [director.knees_up_cam([1.6, -1.9, 0.0], yaw_deg=24.0, side_deg=-22.0, dist=6.8, fov=48.0, scale=0.96)]

        elif i == 6:
            # Birthday gift! Maya gives him the bright yellow umbrella w/ lopsided smiley (warm sunset, NO rain)
            set_name, look_name = "yu_street", "yu_sunset"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.05, 0.25, 3.15], "rot": [5, -5, 0]}
            d["actors"] = {
                "hero": {
                    "loc": [-0.3, -2.2, 0.0], "yaw": -10.0, "face": "happy", "pose": "idle",
                    "joints": {"Right Arm": [math.radians(82), 0.0, math.radians(-10)]},
                },
                "maya": {"loc": [2.05, -2.3, 0.0], "yaw": 14.0, "face": "happy", "pose": "wave"},
            }
            d["cams"] = [{
                "u": 0.0, "pos": [0.95, 7.2, 4.0], "target": [0.90, -2.3, 3.55],
                "pos2": [0.95, 6.2, 3.85], "target2": [0.90, -2.3, 3.6], "fov": 52.0, "fov2": 48.0,
            }]

        elif i == 7:
            # LOOKDEV #4: Carrying that yellow umbrella everywhere even when SUNNY (bright daylight, NO rain!)
            set_name, look_name = "yu_street", "yu_day"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.05, 0.25, 3.15], "rot": [5, -5, 0]}
            d["actors"] = {
                "hero": {
                    "loc": [-0.25, -2.2, 0.0], "yaw": -8.0, "face": "happy", "pose": "walk",
                    "joints": {"Right Arm": [math.radians(82), 0.0, math.radians(-10)]},
                },
                "maya": {"loc": [2.1, -2.3, 0.0], "yaw": 12.0, "face": "happy", "pose": "walk"},
            }
            d["cams"] = [{
                "u": 0.0, "pos": [0.95, 7.4, 4.1], "target": [0.95, -2.3, 3.5],
                "pos2": [0.95, 6.2, 3.9], "target2": [0.95, -2.3, 3.55], "fov": 52.0, "fov2": 48.0,
            }]

        elif i == 8:
            # Warm sunset confession joke
            set_name, look_name = "yu_street", "yu_sunset"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.0, 0.2, 3.15], "rot": [4, -4, 0]}
            d["actors"] = {
                "hero": {"loc": [-0.4, -2.2, 0.0], "yaw": -16.0, "face": "happy", "pose": "idle"},
                "maya": {"loc": [1.95, -2.3, 0.0], "yaw": 22.0, "face": "happy", "pose": "idle"},
            }
            d["cams"] = [director.knees_up_cam([0.75, -2.2, 0.0], yaw_deg=0.0, side_deg=18.0, dist=7.6, fov=48.0)]

        # ===== HALF 2: LAST OCTOBER — NIGHT RAIN BEGINS (LOOKS["dramatic_night"] + SIDE_KEY_LIGHT!) =====
        elif i in (9, 10, 11, 12):
            set_name, look_name = "yu_street", "yu_overcast"
            ambient = "rain"
            d["rain_vis"] = True
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.30, 0.22, 3.15], "rot": [16, -6, 0]}
            d["actors"] = {
                "hero": {
                    "loc": [-0.65 if i < 12 else 8.4, -2.2 if i < 12 else -1.5, 0.0],
                    "yaw": -12.0, "face": "happy", "pose": "walk" if i in (9, 10) else "idle",
                    "joints": {"Right Arm": [math.radians(82), 0.0, math.radians(-10)]},
                },
                "maya": {
                    "loc": [2.05 if i < 12 else 11.4, -2.3 if i < 12 else -3.8, 0.0 if i < 12 else 0.72],
                    "yaw": 18.0, "face": "happy", "pose": "walk" if i in (9, 10) else "idle",
                },
            }
            if i == 12:
                # Hard cut silence right at [PAUSE 1.2s] after "Always."!
                music_mode = "cut_hard"
                d["fx_state"] = "shock"
                d["trigger_word"] = "always"
                foley = [{"name": "heartbeat", "at_word": "always", "gain": 0.85}]
            cx = 0.88 if i < 12 else 9.9
            cy = -2.25 if i < 12 else -2.65
            d["cams"] = [{
                "u": 0.0, "pos": [cx - 0.5, cy + 8.8, 4.1], "target": [cx, cy, 3.3],
                "pos2": [cx - 0.2, cy + 7.6, 3.9], "target2": [cx, cy, 3.35], "fov": 52.0, "fov2": 48.0,
            }]

        elif i == 13:
            # LOOKDEV #5: After [PAUSE 1.2s] -> "God, I miss her."
            # Slim realistic closed yellow umbrella + thin curved J-handle + GENUINELY SAD Hero face!
            set_name, look_name = "yu_street", "yu_overcast"
            ambient = "rain"
            music_mode = "cut_hard"
            d["rain_vis"] = True
            d["porch_door"] = 0.25
            d["porch_light"] = 0.40
            d["fx_state"] = "shock"
            d["trigger_word"] = "miss"
            foley = [{"name": "heartbeat", "at_word": "miss", "gain": 0.80}]
            d["umbrella"] = {"mode": "closed", "holder": "hero", "offset": [0.95, 0.82, 0.82], "rot": [-28, -14, 10]}
            d["actors"] = {
                "hero": {
                    "loc": [10.0, -3.3, 0.72], "yaw": -8.0, "face": "sad", "pose": "idle",
                    "joints": {
                        "Head": [math.radians(10), 0.0, 0.0],
                        "Right Arm": [math.radians(60), 0.0, math.radians(-14)],
                        "Left Arm": [math.radians(8), 0.0, math.radians(6)],
                    },
                    "react_3step": director.react_3step(0.05, "sad", "sad", (0.0, -0.35), 0.0, 10.0),
                },
            }
            d["cams"] = [{
                "u": 0.0, "pos": [11.9, 4.9, 4.15], "target": [10.25, -3.1, 3.25],
                "pos2": [11.5, 4.2, 4.0], "target2": [10.25, -3.1, 3.2], "fov": 48.0, "fov2": 45.0,
            }]

        elif i == 14:
            # LOOKDEV #6: Memorial at night — granite stone, flickering candles, yellow bouquet CLEARLY visible
            # AND Hero + Father in a genuine FACE-TO-FACE hug (arms wrapped forward around each other's shoulders)!
            set_name, look_name = "yu_memorial", "yu_overcast"
            ambient = "rain"
            music_mode = "piano_delay"
            d["rain_vis"] = True
            d["cry"] = True
            d["umbrella"] = {"mode": "closed", "pos": [2.25, -3.75, 0.14], "rot": [78, 12, -28]}
            d["actors"] = {
                "father": {
                    "loc": [-0.62, -2.55, 0.06], "yaw": -84.0, "face": "sad", "pose": "idle",
                    "joints": {
                        "Torso": [math.radians(-10), 0.0, 0.0],
                        "Head": [math.radians(12), 0.0, 0.0],
                        "Left Arm": [math.radians(78), 0.0, math.radians(24)],
                        "Right Arm": [math.radians(78), 0.0, math.radians(-24)],
                    },
                },
                "hero": {
                    "loc": [0.68, -2.55, 0.06], "yaw": 88.0, "face": "sad", "pose": "idle",
                    "joints": {
                        "Torso": [math.radians(-8), 0.0, 0.0],
                        "Head": [math.radians(10), 0.0, 0.0],
                        "Left Arm": [math.radians(82), 0.0, math.radians(26)],
                        "Right Arm": [math.radians(82), 0.0, math.radians(-26)],
                    },
                },
            }
            d["cams"] = [{
                "u": 0.0, "pos": [4.4, 6.4, 3.85], "target": [-0.2, -4.55, 2.35],
                "pos2": [4.0, 5.7, 3.65], "target2": [-0.2, -4.55, 2.40], "fov": 56.0, "fov2": 52.0,
            }]

        elif i == 15:
            # Climax POV -> Extreme wide: Hero alone in pouring rain holding yellow umbrella tilted over empty space beside him!
            set_name, look_name = "yu_street", "yu_overcast"
            ambient = "rain"
            music_mode = "piano_delay"
            d["rain_vis"] = True
            d["trigger_word"] = "umbrella"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.35, 0.15, 3.12], "rot": [5, -14, 0]}
            d["actors"] = {
                "hero": {
                    "loc": [-0.35, -2.2, 0.0], "yaw": -6.0, "face": "sad", "pose": "walk",
                    "joints": {"Right Arm": [math.radians(82), 0.0, math.radians(-16)]},
                },
            }
            d["climax_pov_to_wide"] = {"actor": "hero", "split_u": 0.42, "pov_look_down": 1.65, "wide_dist": 24.0, "wide_elev": 8.5, "wide_fov": 62.0}

        else:
            # Final quiet ending fading cleanly to black
            set_name, look_name = "yu_memorial", "yu_overcast"
            ambient = "rain"
            music_mode = "cut_hard"
            d["rain_vis"] = True
            d["fx_state"] = "cut_to_black"
            d["umbrella"] = {"mode": "open", "holder": "hero", "offset": [1.35, 0.15, 3.12], "rot": [5, -14, 0]}
            d["actors"] = {"hero": {"loc": [0.0, -1.8, 0.06], "yaw": 175.0, "face": "sad", "pose": "idle"}}
            d["cams"] = [{
                "u": 0.0, "pos": [0.2, 6.8, 4.0], "target": [0.0, -4.2, 2.5],
                "pos2": [0.3, 8.2, 4.6], "target2": [0.0, -4.2, 2.4], "fov": 54.0, "fov2": 58.0,
            }]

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
    tm = json.load(open(TIMINGS_P, encoding="utf-8"))
    beats = _build_beats(tm)
    plan = {
        "clip": "yellow_umbrella",
        "fps": FPS,
        "duration": tm["duration"],
        "cast": CAST,
        "lookdev_indices": LOOKDEV_INDICES,
        "beats": beats,
    }
    json.dump(plan, open(PLAN_P, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    if os.path.isdir(SEGS_DIR):
        shutil.rmtree(SEGS_DIR)
    os.makedirs(SEGS_DIR, exist_ok=True)
    for b in beats:
        i = b["idx"]
        bd = _base_beat_frames(b["t0"], b["t1"], b["set"], b["look"])
        director.apply_to_bake(bd, b["dir"], timings=tm, seg_t0=b["t0"])
        sd = os.path.join(SEGS_DIR, str(i))
        os.makedirs(sd, exist_ok=True)
        json.dump(bd, open(os.path.join(sd, "bake.json"), "w", encoding="utf-8"))
    print(f"Wrote plan.json ({len(beats)} beats, {tm['duration']}s) and baked all {len(beats)} segments to segs/*/bake.json!")


if __name__ == "__main__":
    main()
