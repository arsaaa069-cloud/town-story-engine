"""Build plan.json, script.txt, storyboard.md, and bake all 6 segments for `ep01_warm_can` (21.0s, 24fps)."""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "bounce", "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import director  # noqa: E402

DEFAULT_CLIP = os.path.join(ROOT, "bounce", "clips", "ep01_warm_can")
FPS = 24
SEG_DUR = 3.5

CAST = {
    "ren": "sr_ren",
    "hana": "sr_hana",
}

LOOKDEV_INDICES = [0, 1, 2, 3, 4, 5]


def _base_beat_frames(t0, t1, set_name="sr_bus_stop", look_name="sr_winter_dusk", fps=FPS):
    dur = max(0.35, t1 - t0)
    n = max(12, int(round(dur * fps)) + 1)
    return {
        "fps": int(fps),
        "set": set_name,
        "look": look_name,
        "actors": dict(CAST),
        "t0": round(t0, 4),
        "frames": [
            {
                "cam": {"pos": [0.0, 6.0, 3.3], "target": [0.0, -2.8, 3.0], "roll": 0.0, "fov": 44.0, "sx": 0.0, "sy": 0.0},
                "actors": {},
                "cut": 0,
            }
            for _ in range(n)
        ],
    }


def _seated_hana_joints(shiver=0.0, head_turn=0.0, head_tilt=0.0, arm_mode="tuck"):
    if arm_mode == "hold_can":
        la = [66.0, -10.0, -18.0]
        ra = [66.0, 10.0, 18.0]
    elif arm_mode == "cheek_react":
        la = [40.0, -6.0, -14.0]
        ra = [68.0, 10.0, 16.0]
    elif arm_mode == "invite":
        la = [56.0, -8.0, -14.0]
        ra = [52.0, 12.0, 16.0]
    else:  # cold bundled tuck inward toward scarf/lap
        la = [40.0, -6.0, -16.0]
        ra = [40.0, 6.0, 16.0]
    return {
        "Torso": [-4.0 + shiver, 0.0, 0.0],
        "Head": [4.0, head_tilt, head_turn],
        "Left Arm": la,
        "Right Arm": ra,
        "Left Leg": [85.0, 0.0, -3.0],
        "Right Leg": [85.0, 0.0, 3.0],
    }


def _seated_ren_joints(head_turn=-10.0, blush_shy=True):
    return {
        "Torso": [-3.0, 0.0, -4.0 if blush_shy else 0.0],
        "Head": [5.0 if blush_shy else 2.0, 3.0, head_turn],
        "Left Arm": [30.0, -6.0, -10.0],
        "Right Arm": [28.0, 6.0, 10.0],
        "Left Leg": [85.0, 0.0, -3.0],
        "Right Leg": [85.0, 0.0, 3.0],
    }


def build_beats():
    # Exact 6-segment storyboard (21.0 seconds total, 3.5s per segment @ 24 fps)
    beats = [
        # Seg 00 (0.0-3.5s): Wide winter evening shot w/ soft push-in.
        # Full shelter + Hana bundled on bench + glowing vending machine + Ren glancing sideways at her.
        {
            "idx": 0,
            "t0": 0.0,
            "t1": 3.5,
            "set": "sr_bus_stop",
            "look": "sr_winter_dusk",
            "text": "December 30th. She forgot her gloves again.",
            "dir": {
                "cams": [{
                    "u": 0.0,
                    "pos": [0.15, 12.60, 3.45],
                    "target": [0.15, -2.85, 2.75],
                    "pos2": [0.10, 11.20, 3.30],
                    "target2": [0.05, -2.85, 2.82],
                    "fov": 58.0,
                    "fov2": 54.0,
                    "roll": 0.0,
                    "ease": "smooth",
                    "shot_type": "wide_establishing",
                }],
                "actors": {
                    "hana": {
                        "loc": [-2.20, -3.05, -0.92],
                        "yaw": -8.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "joints_deg_kfs": {
                            k: [(0.0, v), (0.5, v), (1.0, v)]
                            for k, v in _seated_hana_joints(shiver=2.0, head_turn=4.0, head_tilt=-4.0, arm_mode="tuck").items()
                        },
                        "face_kfs": [
                            (0.0, {"eyes": "neutral", "mouth": "neutral", "blush": 0.30, "pupil": [0.0, -0.005]}),
                            (0.55, {"eyes": "shy_half", "mouth": "neutral", "blush": 0.42, "pupil": [-0.012, -0.008]}),
                        ],
                    },
                    "ren": {
                        "loc": [2.25, -2.45, 0.0],
                        "yaw": 26.0,
                        "pose": "idle",
                        "blush_alpha": 0.25,
                        "pupil_offset": [(0.0, [0.018, 0.0]), (0.5, [0.024, 0.0]), (1.0, [0.020, 0.0])],
                        "face": {"eyes": "neutral", "mouth": "neutral"},
                    },
                },
                "cocoa_can": {"vis": False},
                "bus_approach": {"vis": False},
            },
        },

        # Seg 01 (3.5-7.0s): Close-up on Ren by the glowing vending machine!
        {
            "idx": 1,
            "t0": 3.5,
            "t1": 7.0,
            "set": "sr_bus_stop",
            "look": "sr_winter_dusk",
            "text": "I'm terrible at starting conversations...",
            "dir": {
                "cams": [{
                    "u": 0.0,
                    "pos": [1.05, 3.15, 3.72],
                    "target": [2.35, -2.45, 3.65],
                    "pos2": [1.22, 2.75, 3.78],
                    "target2": [2.38, -2.45, 3.70],
                    "fov": 42.0,
                    "fov2": 40.0,
                    "roll": 0.0,
                    "ease": "smooth",
                    "shot_type": "closeup_ren",
                }],
                "actors": {
                    "hana": {
                        "loc": [-2.20, -3.05, -0.92],
                        "yaw": -8.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "joints_deg_kfs": {
                            k: [(0.0, v)] for k, v in _seated_hana_joints(arm_mode="tuck").items()
                        },
                        "face": {"eyes": "neutral", "mouth": "neutral", "blush": 0.30},
                    },
                    "ren": {
                        "loc": [2.35, -2.45, 0.0],
                        "yaw": -28.0,
                        "pose": "custom",
                        "blush_alpha": [(0.0, 0.45), (0.5, 0.60), (1.0, 0.65)],
                        "pupil_offset": [(0.0, [0.020, -0.004]), (0.6, [0.025, -0.006]), (1.0, [0.015, 0.0])],
                        "face": {"eyes": "shy_half", "mouth": "neutral"},
                        "joints_deg_kfs": {
                            "Torso": [(0.0, [-3.0, 0.0, 6.0]), (0.4, [-6.0, 0.0, -4.0]), (1.0, [-3.0, 0.0, 4.0])],
                            "Head": [(0.0, [3.0, 3.0, 14.0]), (0.45, [5.0, -3.0, -8.0]), (1.0, [3.0, 4.0, 12.0])],
                            "Left Arm": [(0.0, [14.0, 8.0, -6.0]), (1.0, [18.0, 9.0, -5.0])],
                            "Right Arm": [(0.0, [16.0, -10.0, 6.0]), (0.36, [88.0, -12.0, 8.0]), (0.65, [62.0, -10.0, 4.0]), (1.0, [68.0, -8.0, 6.0])],
                            "Left Leg": [(0.0, [3.0, 2.0, 0.0])],
                            "Right Leg": [(0.0, [-3.0, -2.0, 0.0])],
                        },
                    },
                },
                "cocoa_can": {"vis_u": [0.54, 1.0], "mode": "hand", "holder": "ren", "steam": True},
                "bus_approach": {"vis": False},
            },
        },

        # Seg 02 (7.0-10.5s): Medium side tracking shot: Ren walks up & touches warm can to Hana's cheek!
        {
            "idx": 2,
            "t0": 7.0,
            "t1": 10.5,
            "set": "sr_bus_stop",
            "look": "sr_winter_dusk",
            "text": "...so I let a warm can do it for me.",
            "dir": {
                "cams": [{
                    "u": 0.0,
                    "pos": [4.95, 5.45, 3.35],
                    "target": [-0.35, -2.75, 2.95],
                    "pos2": [2.95, 4.75, 3.22],
                    "target2": [-1.25, -2.90, 2.95],
                    "fov": 48.0,
                    "fov2": 46.0,
                    "roll": 0.0,
                    "ease": "smooth",
                    "shot_type": "medium_side_track",
                }],
                "actors": {
                    "hana": {
                        "loc": [-2.25, -3.05, -0.92],
                        "yaw": -4.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "joints_deg_kfs": {
                            "Torso": [(0.0, [-4.0, 0.0, 0.0]), (0.78, [-4.0, 0.0, 0.0]), (1.0, [-8.0, -4.0, -8.0])],
                            "Head": [(0.0, [4.0, -2.0, 0.0]), (0.76, [4.0, -2.0, 0.0]), (1.0, [-4.0, 5.0, -18.0])],
                            "Left Arm": [(0.0, [40.0, -6.0, -16.0])],
                            "Right Arm": [(0.0, [40.0, 6.0, 16.0]), (0.80, [52.0, 8.0, 14.0]), (1.0, [64.0, 10.0, 14.0])],
                            "Left Leg": [(0.0, [85.0, 0.0, -3.0])],
                            "Right Leg": [(0.0, [85.0, 0.0, 3.0])],
                        },
                        "face_kfs": [
                            (0.0, {"eyes": "neutral", "mouth": "neutral", "blush": 0.30, "pupil": [0.0, 0.0]}),
                            (0.76, {"eyes": "surprised", "mouth": "surprised_o", "blush": 0.48, "pupil": [-0.018, 0.0]}),
                        ],
                    },
                    "ren": {
                        "p0": [1.55, -1.70, 0.0],
                        "p1": [-0.45, -2.20, 0.0],
                        "yaw0": 68.0,
                        "yaw1": 98.0,
                        "pose": "walk",
                        "blush_alpha": [(0.0, 0.45), (1.0, 0.65)],
                        "pupil_offset": [(-0.014, 0.0)],
                        "face": {"eyes": "neutral", "mouth": "soft_smile"},
                        "joints_deg_kfs": {
                            "Right Arm": [(0.0, [62.0, -8.0, 4.0]), (0.60, [78.0, -10.0, 8.0]), (0.85, [92.0, -8.0, 12.0]), (1.0, [92.0, -8.0, 12.0])],
                        },
                    },
                },
                "cocoa_can": {"vis": True, "mode": "hand", "holder": "ren", "steam": True},
                "bus_approach": {"vis": False},
            },
        },

        # Seg 03 (10.5-14.0s): Close-up portrait of Hana (Portrait DoF, no VO - pure emotion beat!)
        {
            "idx": 3,
            "t0": 10.5,
            "t1": 14.0,
            "set": "sr_bus_stop",
            "look": "sr_winter_dusk",
            "text": "",
            "dir": {
                "cams": [{
                    "u": 0.0,
                    "pos": [-1.25, 2.95, 3.05],
                    "target": [-2.20, -3.05, 3.12],
                    "pos2": [-1.45, 2.45, 3.08],
                    "target2": [-2.20, -3.05, 3.16],
                    "fov": 40.0,
                    "fov2": 38.0,
                    "roll": 0.0,
                    "ease": "smooth",
                    "shot_type": "portrait_closeup_hana",
                }],
                "actors": {
                    "hana": {
                        "loc": [-2.25, -3.05, -0.92],
                        "yaw": -4.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "blush_alpha": [(0.0, 0.42), (0.55, 0.72), (1.0, 0.85)],
                        "pupil_offset": [(0.0, [-0.014, 0.0]), (0.45, [-0.024, 0.0]), (1.0, [-0.020, 0.0])],
                        "face_kfs": [
                            (0.0, {"eyes": "surprised", "mouth": "surprised_o", "blush": 0.45}),
                            (0.38, {"eyes": "neutral", "mouth": "soft_smile", "blush": 0.68}),
                            (0.66, {"eyes": "happy", "mouth": "soft_smile", "blush": 0.82}),
                        ],
                        "joints_deg_kfs": {
                            "Torso": [(0.0, [-8.0, -4.0, -8.0]), (0.5, [-4.0, 0.0, -10.0]), (1.0, [-3.0, 2.0, -12.0])],
                            "Head": [(0.0, [-2.0, 4.0, -14.0]), (0.45, [2.0, 4.0, -24.0]), (1.0, [4.0, -5.0, -22.0])],
                            "Left Arm": [(0.0, [40.0, -6.0, -14.0]), (0.7, [58.0, -10.0, -18.0])],
                            "Right Arm": [(0.0, [64.0, 10.0, 14.0]), (0.7, [72.0, 12.0, 18.0])],
                            "Left Leg": [(0.0, [85.0, 0.0, -3.0])],
                            "Right Leg": [(0.0, [85.0, 0.0, 3.0])],
                        },
                    },
                    "ren": {
                        "loc": [-0.35, -2.20, 0.0],
                        "yaw": 84.0,
                        "pose": "custom",
                        "blush_alpha": 0.65,
                        "face": {"eyes": "shy_half", "mouth": "soft_smile"},
                        "joints_deg_kfs": {
                            "Torso": [(0.0, [-5.0, 0.0, 0.0])],
                            "Head": [(0.0, [4.0, 2.0, 8.0])],
                            "Left Arm": [(0.0, [14.0, 8.0, -6.0])],
                            "Right Arm": [(0.0, [86.0, -8.0, 10.0])],
                            "Left Leg": [(0.0, [3.0, 2.0, 0.0])],
                            "Right Leg": [(0.0, [-3.0, -2.0, 0.0])],
                        },
                    },
                },
                "cocoa_can": {"vis": True, "mode": "cheek", "steam": True},
                "bus_approach": {"vis": False},
            },
        },

        # Seg 04 (14.0-17.5s): Close two-shot on widened 6.4-stud bench (3.30 studs separation = zero torso/arm overlap!)
        {
            "idx": 4,
            "t0": 14.0,
            "t1": 17.5,
            "set": "sr_bus_stop",
            "look": "sr_winter_dusk",
            "text": "Turns out, winter isn't that cold after all.",
            "dir": {
                "cams": [{
                    "u": 0.0,
                    "pos": [-1.80, 6.60, 3.16],
                    "target": [-1.80, -3.05, 2.86],
                    "pos2": [-1.80, 6.00, 3.10],
                    "target2": [-1.80, -3.05, 2.88],
                    "fov": 50.0,
                    "fov2": 48.0,
                    "roll": 0.0,
                    "ease": "smooth",
                    "shot_type": "closeup_two_shot",
                }],
                "actors": {
                    "hana": {
                        "p0": [-2.75, -3.05, -0.92],
                        "p1": [-3.45, -3.05, -0.92],
                        "yaw0": -6.0,
                        "yaw1": -10.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "blush_alpha": 0.85,
                        "face": {"eyes": "happy", "mouth": "soft_smile"},
                        "joints_deg_kfs": {
                            "Torso": [(0.0, [-3.0, 2.0, -8.0]), (1.0, [-4.0, 2.0, -10.0])],
                            "Head": [(0.0, [4.0, -4.0, -14.0]), (0.5, [2.0, -3.0, -18.0]), (1.0, [4.0, 2.0, -12.0])],
                            "Left Arm": [(0.0, [66.0, -10.0, -18.0]), (0.35, [58.0, -10.0, -16.0]), (0.75, [66.0, -10.0, -18.0])],
                            "Right Arm": [(0.0, [66.0, 10.0, 18.0]), (0.45, [56.0, 12.0, 18.0]), (0.85, [66.0, 10.0, 18.0])],
                            "Left Leg": [(0.0, [85.0, 0.0, -3.0])],
                            "Right Leg": [(0.0, [85.0, 0.0, 3.0])],
                        },
                    },
                    "ren": {
                        "p0": [-0.15, -2.55, -0.35],
                        "p1": [-0.15, -3.05, -0.92],
                        "yaw0": 18.0,
                        "yaw1": 10.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "blush_alpha": [(0.0, 0.65), (0.6, 1.0), (1.0, 1.0)],
                        "pupil_offset": [(0.0, [-0.015, 0.0]), (0.5, [0.022, -0.005]), (1.0, [0.024, -0.006])],
                        "face_kfs": [
                            (0.0, {"eyes": "shy_half", "mouth": "soft_smile", "blush": 0.72}),
                            (0.55, {"eyes": "shy_half", "mouth": "soft_smile", "blush": 1.0}),
                        ],
                        "joints_deg_kfs": {
                            "Torso": [(0.0, [-2.0, 0.0, 0.0]), (0.55, [-3.0, 0.0, -4.0]), (1.0, [-3.0, 0.0, -4.0])],
                            "Head": [(0.0, [4.0, 0.0, 12.0]), (0.6, [6.0, 4.0, -12.0]), (1.0, [5.0, 4.0, -14.0])],
                            "Left Arm": [(0.0, [24.0, -6.0, -8.0]), (0.65, [30.0, -6.0, -10.0])],
                            "Right Arm": [(0.0, [24.0, 6.0, 8.0]), (0.65, [28.0, 6.0, 10.0])],
                            "Left Leg": [(0.0, [20.0, 0.0, 0.0]), (0.55, [85.0, 0.0, -3.0]), (1.0, [85.0, 0.0, -3.0])],
                            "Right Leg": [(0.0, [10.0, 0.0, 0.0]), (0.55, [85.0, 0.0, 3.0]), (1.0, [85.0, 0.0, 3.0])],
                        },
                    },
                },
                "cocoa_can": {"vis": True, "mode": "hana_hands", "steam": True},
                "bus_approach": {"vis": False},
            },
        },

        # Seg 05 (17.5-21.0s): Smooth pull-back wide! Shoulder-to-shoulder under warm lamp + approaching bus headlights.
        {
            "idx": 5,
            "t0": 17.5,
            "t1": 21.0,
            "set": "sr_bus_stop",
            "look": "sr_winter_dusk",
            "text": "",
            "dir": {
                "cams": [{
                    "u": 0.0,
                    "pos": [-1.80, 6.10, 3.18],
                    "target": [-1.80, -2.95, 2.86],
                    "pos2": [0.85, 11.40, 3.85],
                    "target2": [-3.60, -1.40, 2.75],
                    "fov": 48.0,
                    "fov2": 52.0,
                    "roll": 0.0,
                    "ease": "smooth",
                    "shot_type": "pullback_ending",
                }],
                "actors": {
                    "hana": {
                        "loc": [-3.45, -3.05, -0.92],
                        "yaw": -8.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "blush_alpha": 0.85,
                        "face": {"eyes": "happy", "mouth": "soft_smile"},
                        "joints_deg_kfs": {
                            k: [(0.0, v)] for k, v in _seated_hana_joints(head_turn=-10.0, head_tilt=4.0, arm_mode="hold_can").items()
                        },
                    },
                    "ren": {
                        "loc": [-0.15, -3.05, -0.92],
                        "yaw": 8.0,
                        "lock_pos": True,
                        "pose": "custom",
                        "blush_alpha": 0.85,
                        "pupil_offset": [0.018, -0.004],
                        "face": {"eyes": "shy_half", "mouth": "soft_smile"},
                        "joints_deg_kfs": {
                            k: [(0.0, v)] for k, v in _seated_ren_joints(head_turn=-8.0, blush_shy=True).items()
                        },
                    },
                },
                "cocoa_can": {"vis": True, "mode": "hana_hands", "steam": True},
                "bus_approach": {
                    "vis": True,
                    "x_kfs": [(0.0, -44.0), (1.0, -23.0)],
                    "y": 4.2,
                    "energy_kfs": [(0.0, 0.45), (0.6, 1.15), (1.0, 1.35)],
                },
            },
        },
    ]
    return beats


def build_and_bake(clip_dir=DEFAULT_CLIP, fps=FPS):
    os.makedirs(clip_dir, exist_ok=True)
    timings_p = os.path.join(clip_dir, "timings.json")
    timings = json.load(open(timings_p, encoding="utf-8")) if os.path.isfile(timings_p) else {}

    with open(os.path.join(clip_dir, "script.txt"), "w", encoding="utf-8") as f:
        f.write(
            'December 30th. She forgot her gloves again.\n'
            'I\'m terrible at starting conversations...\n'
            '...so I let a warm can do it for me.\n'
            '[BEAT: Hana startled -> warm smile]\n'
            'Turns out, winter isn\'t that cold after all.\n'
            '[BEAT: Shoulder-to-shoulder under warm lamp, approaching bus headlights]\n'
        )

    with open(os.path.join(clip_dir, "storyboard.md"), "w", encoding="utf-8") as f:
        f.write(
            "# ep01_warm_can — School Romance Pilot Storyboard (21.0s, 6 shots)\n\n"
            "- **Seg 00 (0.0–3.5s)**: Wide push-in at snowy Japanese bus stop; Hana bundled in scarf on bench, Ren glancing at her by glowing vending machine.\n"
            "- **Seg 01 (3.5–7.0s)**: Close-up Ren at vending machine; blushes (`blush_alpha=0.6`), presses button, warm cocoa can appears.\n"
            "- **Seg 02 (7.0–10.5s)**: Side tracking shot; Ren walks to bench and gently presses warm cocoa can against Hana's cheek.\n"
            "- **Seg 03 (10.5–14.0s)**: Portrait close-up Hana (shallow DoF); startled -> turns -> warm smile (`happy`, `blush_alpha=0.8`).\n"
            "- **Seg 04 (14.0–17.5s)**: Two-shot close-up; Hana holds warm can with both hands and slides over; Ren sits beside her, blushing (`blush_alpha=1.0`, `shy_half`).\n"
            "- **Seg 05 (17.5–21.0s)**: Smooth pull-back; sitting together under warm lamp, gentle snow, approaching bus headlights glowing in winter fog.\n"
        )

    beats = build_beats()
    plan = {
        "name": "ep01_warm_can",
        "preset": "school_romance",
        "fps": int(fps),
        "actors": dict(CAST),
        "beats": beats,
    }
    json.dump(plan, open(os.path.join(clip_dir, "plan.json"), "w", encoding="utf-8"), indent=2)

    segs_dir = os.path.join(clip_dir, "segs")
    os.makedirs(segs_dir, exist_ok=True)
    for b in beats:
        idx = b["idx"]
        t0, t1 = float(b["t0"]), float(b["t1"])
        bd = _base_beat_frames(t0, t1, b["set"], b["look"], fps=fps)
        director.apply_to_bake(bd, b["dir"], timings=timings, seg_t0=t0)
        sd = os.path.join(segs_dir, f"{idx:03d}")
        os.makedirs(sd, exist_ok=True)
        json.dump(bd, open(os.path.join(sd, "bake.json"), "w", encoding="utf-8"), indent=2)

    print(f"Baked {len(beats)} segments for ep01_warm_can @ {fps} fps -> {segs_dir}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip-dir", default=DEFAULT_CLIP)
    ap.add_argument("--fps", type=int, default=FPS)
    args = ap.parse_args()
    build_and_bake(args.clip_dir, args.fps)
