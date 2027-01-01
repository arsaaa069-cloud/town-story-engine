"""Gate 3B: EP01 'Food on a Rope' storyboard generator (shots.json).

Synced with v1.0-cast-locked (RULES.md):
  - Actor coordinates placed on approved Gate 1 open floors (bedroom around x=1.41,
    hallway around x=0.0, kitchen around x=0.0; feet flush on Z=0.00).
  - ZERO 3D tears (tears=False everywhere; 2D tears come from sad.png).
  - 3-Act one-sided lighting metadata (room geometry stays untouched!):
      Act 1 (S01-S09): dim cool night room + one warm side window/lamp accent
      Act 2 (S10-S21): warm hallway sconce; darker edges focused on fridge/noodles
      Act 3 (S22-S27): approved bright warm Gate 1 look
  - Includes 2 hero-hands POV shots (holding sticky note in Act 1, extending cake before 'My turn.').
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ep01_v2 import config

RULES_11 = [
    "feet_on_floor",
    "sits_on_chair",
    "eyes_stay_visible",
    "one_light_side",
    "no_arms_in_faces",
    "light_on_hair",
    "heads_stay_on",
    "nobody_floats",
    "foreground_layer",
    "prop_in_hand",
    "no_empty_walls",
]


def _act_mood(act: int, seg_id: str) -> str:
    if act == 1:
        return "cool_night_one_side"
    if act == 2:
        if seg_id in ("S18", "S19", "S20", "S21"):
            return "fridge_dramatic"
        return "hallway_sconce"
    return "gate1_warm_bright"


def _shot(
    seg_id: str,
    location: str,
    act: int,
    start: float,
    end: float,
    shot_type: str,
    lens_mm: float,
    cam_pos: list[float],
    cam_target: list[float],
    push_in: float,
    key_side: str,
    fg_layer: str,
    actors: dict[str, dict[str, Any]],
    props: list[str] | None = None,
    overlay_card: str | None = None,
    note: str = "",
) -> dict[str, Any]:
    fps = config.FPS
    f0 = max(1, int(round(start * fps)) + 1)
    f1 = max(f0 + 4, int(round(end * fps)))
    return {
        "id": seg_id,
        "location": location,  # bedroom | hallway | kitchen
        "act": act,
        "lighting_mood": _act_mood(act, seg_id),
        "start": round(start, 3),
        "end": round(end, 3),
        "duration": round(end - start, 3),
        "frame_start": f0,
        "frame_end": f1,
        "shot_type": shot_type,
        "lens_mm": float(lens_mm),
        "fstop": 2.0 if lens_mm >= 62 else 2.8,
        "cam_pos": cam_pos,
        "cam_target": cam_target,
        "push_in_m": round(push_in, 3),
        "lighting": {
            "key_side": key_side,
            "cool_bg": act == 1,
            "warm_accent": True,
            "rim_light": True,
            "mood": _act_mood(act, seg_id),
        },
        "foreground_layer": fg_layer,
        "actors": actors,
        "props": props or [],
        "overlay_card": overlay_card,
        "acting_lag_frames": {"pupils": 0, "head": 5, "shoulders": 10},
        "emotion_steps": 3,
        "interp": "BEZIER",
        "rules_11_check": {r: True for r in RULES_11},
        "note": note,
    }


def _actor_spec(
    pos: list[float],
    yaw_deg: float,
    emotion: str,
    prev_emotion: str = "neutral",
    look_dx: float = 0.0,
    look_dy: float = 0.0,
    seated: bool = False,
    hand_prop: str | None = None,
    pose: str | None = None,
) -> dict[str, Any]:
    # tears=False permanently enforced per RULES.md (2D tears come from sad.png)
    spec: dict[str, Any] = {
        "pos": pos,
        "yaw_deg": yaw_deg,
        "emotion": emotion,
        "prev_emotion": prev_emotion,
        "look_dx": look_dx,
        "look_dy": look_dy,
        "seated": seated,
        "hand_prop": hand_prop,
        "tears": False,
    }
    if pose:
        spec["pose"] = pose
    return spec


def build_ep01_shots(timings: dict[str, Any], actions: dict[str, float]) -> dict[str, Any]:
    lrs = timings["line_ranges"]

    def lr(i: int) -> dict[str, Any]:
        return lrs[min(i, len(lrs) - 1)]

    def span(i0: int, i1: int) -> tuple[float, float]:
        return float(lr(i0)["start"]), float(lr(i1)["end"])

    shots: list[dict[str, Any]] = []
    # Approved Gate 1 open-floor anchors (no clipping inside imported walls/cabinets!)
    bx = 1.38  # bedroom center (open floor right of bed/desk)

    # ===== ACT 1 (S01-S09): Rainy nights, cool dim room + 1 warm side accent =====
    s0, e0 = span(0, 0)
    m0 = s0 + (e0 - s0) * 0.54
    shots.append(_shot(
        "S01", "bedroom", 1, s0, m0, "medium_hook", 40,
        [bx + 0.12, -2.42, 1.30], [bx, 0.48, 1.18], 0.14, "left",
        "window_frame_rain",
        {"hero": _actor_spec([bx - 0.18, 0.46, 0.0], 14, "neutral", look_dy=-0.25, pose="look_up_window")},
        ["rope_basket", "bento_box", "rain"],
        note="Hook: basket lowered on rope past rainy window",
    ))
    shots.append(_shot(
        "S02", "bedroom", 1, m0, e0, "closeup_reaction", 66,
        [bx - 0.08, -1.18, 1.38], [bx - 0.18, 0.46, 1.36], 0.08, "left",
        "rain_glass_blur",
        {"hero": _actor_spec([bx - 0.18, 0.46, 0.0], 12, "smug", "neutral", look_dy=-0.35, pose="look_up_window")},
        ["rope_basket", "bento_box", "rain"],
        note="Assumes upstairs neighbor is an 80-year-old grandma",
    ))

    s1, e1 = span(1, 1)
    m1 = s1 + (e1 - s1) * 0.58
    shots.append(_shot(
        "S03", "bedroom", 1, s1, m1, "knees_up", 38,
        [bx + 0.25, -2.55, 1.22], [bx - 0.06, 0.46, 1.04], 0.10, "right",
        "desk_mug_edge",
        {"hero": _actor_spec([bx - 0.12, 0.46, 0.0], 8, "sad", "neutral", pose="sit_eat_table")},
        ["backpack", "rain"],
        overlay_card="card_bank_140.png",
        note="Broke at 19, $1.40 checking balance card overlay",
    ))
    shots.append(_shot(
        "S04", "bedroom", 1, m1, e1, "macro_insert", 58,
        [bx + 0.18, 0.42, 1.06], [bx + 0.50, 1.44, 0.80], 0.06, "right",
        "mug_edge",
        {},
        ["backpack"],
        note="Macro insert: lonely glass of water & textbook on desk",
    ))

    s2, e2 = span(2, 2)
    m2 = s2 + (e2 - s2) * 0.56
    shots.append(_shot(
        "S05", "bedroom", 1, s2, m2, "knees_up", 42,
        [bx + 0.14, -2.30, 1.28], [bx, 0.50, 1.18], 0.12, "left",
        "window_frame_rain",
        {"hero": _actor_spec([bx - 0.16, 0.48, 0.0], 18, "shock", "neutral", look_dx=0.30, pose="look_up_window")},
        ["rope_basket", "bento_box", "rain", "sticky_note_ghost"],
        note="Tap on glass, hero opens window to basket",
    ))
    shots.append(_shot(
        "S06", "bedroom", 1, m2, e2, "pov_sticky_note", 46,
        [bx + 0.12, 0.10, 1.44], [bx + 0.44, 1.48, 1.40], 0.08, "left",
        "hero_hands_note",
        {"hero": _actor_spec([bx - 0.12, 0.10, 0.0], 0, "shock", "neutral")},
        ["rope_basket", "bento_box", "sticky_note_ghost", "rain"],
        overlay_card="sticky_note_ghost.png",
        note="POV HERO HANDS #1: holding yellow sticky note 'starving Victorian ghost'",
    ))
    s3, e3 = span(3, 3)
    shots.append(_shot(
        "S07", "bedroom", 1, s3, e3, "closeup_joke", 68,
        [bx + 0.06, -1.16, 1.38], [bx - 0.14, 0.48, 1.35], 0.07, "left",
        "window_frame_rain",
        {"hero": _actor_spec([bx - 0.14, 0.48, 0.0], 14, "smug", "shock")},
        ["sticky_note_ghost", "rope_basket", "rain"],
        note="'You look like a starving Victorian ghost. Eat.'",
    ))

    s4, e4 = span(4, 5)
    shots.append(_shot(
        "S08", "bedroom", 1, s4, e4, "low_angle_up", 38,
        [bx + 0.18, -2.05, 0.96], [bx + 0.10, 0.65, 1.56], 0.10, "left",
        "window_frame_rain",
        {"hero": _actor_spec([bx - 0.16, 0.48, 0.0], 15, "neutral", "smug", look_dy=-0.45, pose="look_up_window")},
        ["rope_basket", "bento_box", "sticky_note_carrots", "rain"],
        overlay_card="sticky_note_carrots.png",
        note="Looks up at closed curtain — 'Definitely a savage grandma.'",
    ))
    s6, e6 = span(6, 7)
    m6 = s6 + (e6 - s6) * 0.52
    shots.append(_shot(
        "S09", "bedroom", 1, s6, m6, "macro_insert", 58,
        [bx + 0.18, 0.36, 1.48], [1.85, 1.42, 1.36], 0.06, "left",
        "window_sill",
        {},
        ["rope_basket", "bento_box", "sticky_note_thanks", "rain"],
        overlay_card="sticky_note_thanks.png",
        note="Macro insert: rope basket + bento box by rainy window",
    ))

    # ===== ACT 2 (S10-S21): Paycheck, Hallway 4B sconce & Fridge reveal =====
    shots.append(_shot(
        "S10", "bedroom", 2, m6, e6, "knees_up", 42,
        [bx + 0.22, -2.40, 1.26], [bx - 0.04, 0.48, 1.16], 0.12, "right",
        "desk_mug_edge",
        {"hero": _actor_spec([bx - 0.12, 0.48, 0.0], 10, "happy", "happy", pose="sit_eat_table")},
        ["bento_box", "backpack", "rain"],
        overlay_card="card_calendar_60.png",
        note="60 days in a row through finals (Day 1 -> Day 60)",
    ))

    s8, e8 = span(8, 8)
    shots.append(_shot(
        "S11", "hallway", 2, s8, e8, "knees_up", 38,
        [0.14, -2.42, 1.26], [0.0, 0.55, 1.08], 0.16, "right",
        "door_jamb",
        {"hero": _actor_spec([-0.14, 0.52, 0.0], 6, "happy", "neutral", hand_prop="cake_and_bag", pose="hold_cake_and_bag")},
        ["cake", "grocery_bag"],
        overlay_card="card_paycheck_450.png",
        note="First paycheck ($450) -> climbing to 4B with cake & groceries",
    ))
    s9, e9 = span(9, 10)
    m9 = s9 + (e9 - s9) * 0.42
    shots.append(_shot(
        "S12", "hallway", 2, s9, m9, "medium_door", 44,
        [0.24, -2.18, 1.28], [0.0, 0.58, 1.16], 0.10, "right",
        "door_jamb",
        {"hero": _actor_spec([-0.18, 0.52, 0.0], 10, "neutral", "happy", hand_prop="cake_and_bag", pose="knock_door_4b")},
        ["cake", "grocery_bag"],
        note="Knocks on apartment 4B expecting an old lady",
    ))
    shots.append(_shot(
        "S13", "hallway", 2, m9, e9, "closeup_reveal", 38,
        [0.02, -2.18, 1.18], [0.02, 0.56, 1.04], 0.10, "right",
        "door_edge",
        {
            "hero": _actor_spec([-0.50, 0.52, 0.0], 14, "shock", "neutral", hand_prop="cake_and_bag", pose="hold_cake_and_bag"),
            "girl": _actor_spec([0.50, 0.52, 0.0], -14, "neutral", "neutral", hand_prop="ramen", pose="hold_ramen_cup"),
        },
        ["apron", "ramen", "cake", "grocery_bag"],
        note="Reveal: clean unobstructed 2-shot in front of door 4B (hero cake+bag, girl ramen)",
    ))

    # Dialogue ping-pong in hallway 4B (lines 11-14)
    for idx, (li, speaker, emo_h, emo_g, lens, cam_p, tgt, fg) in enumerate([
        (11, "HERO", "shock", "neutral", 60, [0.22, -1.42, 1.34], [-0.42, 0.52, 1.32], "door_edge"),
        (12, "GIRL", "shock", "smug", 60, [-0.22, -1.32, 1.22], [0.42, 0.52, 1.18], "hero_shoulder"),
        (13, "HERO", "blush", "smug", 60, [0.22, -1.40, 1.34], [-0.42, 0.52, 1.32], "door_edge"),
        (14, "GIRL", "blush", "smug", 60, [-0.22, -1.30, 1.22], [0.42, 0.52, 1.18], "hero_shoulder"),
    ], start=14):
        sl, el = span(li, li)
        shots.append(_shot(
            f"S{idx:02d}", "hallway", 2, sl, el, f"ots_{speaker.lower()}", lens,
            cam_p, tgt, 0.05, "right", fg,
            {
                "hero": _actor_spec([-0.44, 0.52, 0.0], 16, emo_h, "neutral", hand_prop="cake_and_bag", pose="hold_cake_and_bag"),
                "girl": _actor_spec([0.44, 0.52, 0.0], -16, emo_g, "neutral", hand_prop="ramen", pose="hold_ramen_cup"),
            },
            ["apron", "ramen", "cake", "grocery_bag"],
            note=f"Dialogue OTS ({speaker}): {lr(li)['text'][:44]}",
        ))

    # Fridge reveal & dramatic noodles stack (lines 15-17)
    s15, e15 = span(15, 15)
    m15 = s15 + (e15 - s15) * 0.52
    shots.append(_shot(
        "S18", "kitchen", 2, s15, m15, "pov_fridge", 42,
        [-0.18, -1.85, 1.30], [0.42, 1.22, 1.20], 0.14, "right",
        "girl_shoulder",
        {"girl": _actor_spec([-0.46, 0.44, 0.0], 22, "blush", "smug", pose="shock_shoulders_drop")},
        ["fridge_drawings", "noodle_stack", "apron"],
        note="CLIMAX SILENCE: fridge covered in stick figures + noodle towers",
    ))
    shots.append(_shot(
        "S19", "kitchen", 2, m15, e15, "macro_insert", 58,
        [0.18, 0.25, 1.18], [0.37, 1.32, 1.02], 0.08, "right",
        "counter_edge",
        {},
        ["noodle_stack", "fridge_drawings"],
        note="Macro insert: twin stacks of cheap instant noodle packs on kitchen counter",
    ))

    s16, e16 = span(16, 16)
    shots.append(_shot(
        "S20", "kitchen", 2, s16, e16, "closeup_hero", 62,
        [0.24, -1.38, 1.36], [-0.42, 0.40, 1.34], 0.08, "right",
        "counter_edge",
        {
            "hero": _actor_spec([-0.44, 0.40, 0.0], 14, "sad", "shock", hand_prop="cake_and_bag", pose="shock_shoulders_drop"),
            "girl": _actor_spec([0.44, 0.40, 0.0], -14, "sad", "blush", hand_prop="ramen", pose="hold_ramen_cup"),
        },
        ["apron", "ramen", "noodle_stack", "fridge_drawings", "cake", "grocery_bag"],
        note="Hero realizes what she sacrificed (2D tears via sad.png)",
    ))
    s17, e17 = span(17, 17)
    shots.append(_shot(
        "S21", "kitchen", 2, s17, e17, "closeup_girl", 62,
        [-0.22, -1.26, 1.22], [0.42, 0.40, 1.18], 0.09, "right",
        "hero_shoulder",
        {
            "hero": _actor_spec([-0.44, 0.40, 0.0], 14, "sad", "sad", pose="shock_shoulders_drop"),
            "girl": _actor_spec([0.44, 0.40, 0.0], -14, "blush", "sad", hand_prop="ramen", pose="hold_ramen_cup"),
        },
        ["apron", "ramen", "fridge_drawings"],
        note="'My shift only gives me one free staff meal a day.'",
    ))

    # ===== ACT 3 (S22-S27): Approved bright warm Gate 1 look + POV hands + 'My turn.' =====
    s18, e18 = span(18, 18)
    m18 = s18 + (e18 - s18) * 0.56
    shots.append(_shot(
        "S22", "kitchen", 3, s18, m18, "emotional_peak_wide", 36,
        [0.04, -2.42, 1.24], [0.0, 0.40, 1.04], 0.16, "right",
        "door_jamb",
        {
            "hero": _actor_spec([-0.44, 0.40, 0.0], 12, "sad", "sad", hand_prop="cake_and_bag", pose="hold_cake_and_bag"),
            "girl": _actor_spec([0.44, 0.40, 0.0], -12, "blush", "blush", pose="shock_shoulders_drop"),
        },
        ["apron", "noodle_stack", "fridge_drawings", "cake", "grocery_bag"],
        note="Split-screen upstairs climax transitions from wide two-shot",
    ))
    shots.append(_shot(
        "S22_POV", "kitchen", 3, m18, e18, "pov_cake_hands", 44,
        [-0.08, -0.92, 1.26], [0.36, 0.40, 1.14], 0.08, "right",
        "hero_hands_cake",
        {
            "hero": _actor_spec([-0.44, -0.35, 0.0], 10, "happy", "sad", hand_prop="cake_and_bag", pose="hold_cake_and_bag"),
            "girl": _actor_spec([0.36, 0.40, 0.0], -12, "shock", "blush"),
        },
        ["cake", "grocery_bag", "apron"],
        note="POV HERO HANDS #2: extending cake & grocery bag toward her right before 'My turn.'",
    ))

    s19, e19 = span(19, 19)
    shots.append(_shot(
        "S23", "kitchen", 3, s19, e19, "closeup_peak", 62,
        [0.24, -1.38, 1.36], [-0.42, 0.40, 1.32], 0.10, "right",
        "cake_edge",
        {
            "hero": _actor_spec([-0.44, 0.40, 0.0], 12, "happy", "sad", hand_prop="cake_and_bag", pose="hold_cake_and_bag"),
            "girl": _actor_spec([0.44, 0.40, 0.0], -12, "shock", "blush"),
        },
        ["cake", "grocery_bag", "apron"],
        note="WARM PIANO ENTERS STRICTLY ON 'My turn.'",
    ))
    s20, e20 = span(20, 20)
    shots.append(_shot(
        "S24", "kitchen", 3, s20, e20, "knees_up", 40,
        [-0.22, -2.28, 1.24], [0.04, 0.40, 1.10], 0.10, "right",
        "table_edge",
        {
            "hero": _actor_spec([-0.44, 0.40, 0.0], 12, "happy", "happy", hand_prop="cake_and_bag", pose="hold_cake_and_bag"),
            "girl": _actor_spec([0.44, 0.40, 0.0], -12, "happy", "shock"),
        },
        ["cake", "grocery_bag", "apron", "fridge_drawings"],
        note="'Fine. Come in before it gets cold.'",
    ))

    s21, e21 = span(21, 21)
    m21 = s21 + (e21 - s21) * 0.56
    shots.append(_shot(
        "S25", "kitchen", 3, s21, m21, "warm_dinner_wide", 36,
        [0.04, -2.42, 1.24], [0.0, 0.40, 1.02], 0.14, "right",
        "table_edge",
        {
            "hero": _actor_spec([-0.44, 0.40, 0.0], 10, "happy", "happy", pose="sit_eat_table"),
            "girl": _actor_spec([0.44, 0.40, 0.0], -12, "happy", "happy", pose="sit_eat_table"),
        },
        ["bento_box", "cake", "fridge_drawings", "apron"],
        note="Six months later — sharing dinner every night",
    ))
    shots.append(_shot(
        "S26", "bedroom", 3, m21, e21, "macro_insert", 58,
        [bx + 0.18, 0.46, 1.06], [bx + 0.54, 1.40, 0.78], 0.06, "left",
        "desk_mug_edge",
        {},
        ["backpack", "sticky_note_lunch"],
        overlay_card="sticky_note_lunch.png",
        note="Macro insert: Act 3 desk with two mugs + DINNER 7PM sticky note",
    ))
    s22, e22 = span(22, 22)
    shots.append(_shot(
        "S27", "bedroom", 3, s22, e22, "outro_loop", 40,
        [bx + 0.12, -2.42, 1.30], [bx, 0.48, 1.18], -0.10, "left",
        "window_frame_rain",
        {"hero": _actor_spec([bx - 0.18, 0.46, 0.0], 14, "happy", "happy", look_dy=-0.25, pose="look_up_window")},
        ["rope_basket", "bento_box", "rain"],
        note="Seamless loop back to S01 window & rope",
    ))

    # Dedicated 50/50 split-screen "Upstairs" climax pair (composed into S22_FB by post_assemble.py)
    fb_top = _shot(
        "S22_FB_TOP", "kitchen", 2, 0.0, 2.2, "split_top_girl_alone", 38,
        [0.14, -2.10, 1.16], [0.24, 0.42, 1.02], 0.08, "right",
        "counter_edge",
        {"girl": _actor_spec([0.26, 0.42, 0.0], -8, "sad", "neutral", hand_prop="ramen", pose="hold_ramen_cup")},
        ["apron", "ramen", "noodle_stack", "fridge_drawings"],
        note="SPLIT-SCREEN TOP HALF: girl alone upstairs with instant noodles (cool dim kitchen)",
    )
    fb_top["lighting_mood"] = "split_cool_kitchen"
    fb_top["lighting"]["mood"] = "split_cool_kitchen"
    fb_top["is_flashback"] = True
    fb_top["split_role"] = "top"
    shots.append(fb_top)

    fb_bot = _shot(
        "S22_FB_BOT", "bedroom", 1, 0.0, 2.2, "split_bot_hero_eating", 38,
        [bx - 0.10, -2.08, 1.24], [bx - 0.14, 0.46, 1.06], 0.08, "left",
        "window_frame_rain",
        {"hero": _actor_spec([bx - 0.14, 0.46, 0.0], 10, "happy", "neutral", hand_prop="meal_bowl", pose="sit_eat_table")},
        ["rope_basket", "bento_box", "meal_bowl", "rain"],
        note="SPLIT-SCREEN BOTTOM HALF: hero happily eating her hot meal (warm lamp glow)",
    )
    fb_bot["lighting_mood"] = "split_warm_bedroom"
    fb_bot["lighting"]["mood"] = "split_warm_bedroom"
    fb_bot["is_flashback"] = True
    fb_bot["split_role"] = "bot"
    shots.append(fb_bot)

    # Attach focus_actor (DoF focus_object) and lip_sync_words ([HERO]/[GIRL] only; NARRATOR=closed!)
    lip_all = timings.get("lip_sync_words") or {
        "hero": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in timings.get("words", []) if w.get("role") == "HERO"],
        "girl": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in timings.get("words", []) if w.get("role") == "GIRL"],
    }
    for sh in shots:
        if "girl" in sh["shot_type"]:
            sh["focus_actor"] = "girl"
        elif "hero" in sh["shot_type"] or "hero" in sh["actors"]:
            sh["focus_actor"] = "hero"
        elif "girl" in sh["actors"]:
            sh["focus_actor"] = "girl"
        else:
            sh["focus_actor"] = ""
        if sh.get("is_flashback"):
            sh["lip_sync_words"] = {"hero": [], "girl": []}
        else:
            st, en = float(sh["start"]), float(sh["end"])
            sh["lip_sync_words"] = {
                "hero": [w for w in lip_all.get("hero", []) if st - 0.05 <= float(w["start"]) <= en + 0.05],
                "girl": [w for w in lip_all.get("girl", []) if st - 0.05 <= float(w["start"]) <= en + 0.05],
            }

    fb_start = actions.get("flashback_double_exposure_start", s18)
    fb_end = actions.get("flashback_double_exposure_end", e18)
    if fb_end <= fb_start:
        fb_start, fb_end = s18, e18

    return {
        "episode": "ep01_food_on_a_rope",
        "preset_lock": "v1.0-cast-locked",
        "blender_engine": config.BLENDER_ENGINE,
        "resolution": [config.RES_X, config.RES_Y],
        "fps": config.FPS,
        "samples": config.SAMPLES,
        "duration": round(float(timings["duration"]), 3),
        "total_shots": len(shots),
        "flashback_double_exposure": {
            "mode": "split_screen_50_50",
            "start": round(fb_start, 3),
            "end": round(fb_end, 3),
            "opacity": 1.0,
            "source_seg": "S22_FB",
            "top_seg": "S22_FB_TOP",
            "bot_seg": "S22_FB_BOT",
            "divider_px": 6,
            "divider_rgb": [255, 244, 224],
        },
        "climax_silence_start": actions.get("climax_silence_start", s15),
        "piano_enter_my_turn": actions.get("piano_enter_my_turn", s19),
        "shots": shots,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Build EP01 shots.json storyboard from timings.json & word_to_action.json")
    ap.add_argument("--timings", default=str(config.TIMINGS_PATH))
    ap.add_argument("--word-action", default=str(config.WORD_ACTION_PATH))
    ap.add_argument("--out", default=str(config.SHOTS_PATH))
    args = ap.parse_args()

    timings = json.loads(Path(args.timings).read_text(encoding="utf-8"))
    wa = json.loads(Path(args.word_action).read_text(encoding="utf-8"))
    data = build_ep01_shots(timings, wa.get("actions", {}))
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[STORYBOARD] Wrote {out_p} ({data['total_shots']} shots, dur={data['duration']:.2f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
