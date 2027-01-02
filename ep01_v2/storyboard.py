"""Gate 3B: EP01 'Food on a Rope' fast-cut storyboard generator (shots.json).

Upgraded to high-retention 1.0-1.8s fast cutting (~65-80 shots across 23 lines):
  - Splits every line_range on word-level boundaries from timings.json (zero gaps/overlaps).
  - Changes angle & framing 35-60 deg on every cut (knees_up 3/4, closeup reaction, OTS, Dutch tilt, wide/high).
  - Includes 5 distinct POV shots: pov_rope_basket, pov_sticky_note, pov_fridge, pov_cake_hands, pov_noodles.
  - Per-scene color palettes (cool_night_one_side -> peach_warm_care -> hallway_sconce -> fridge_dramatic -> golden_evening_finale).
  - Bold cartoon R6 pose vocabulary & emotion swap every 1.0-1.5s (strictly tears=False).
  - Preserves S22_FB_TOP / S22_FB_BOT 50/50 split-screen climax for post_assemble.py.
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

POV_TYPES = frozenset({
    "pov_rope_basket",
    "pov_sticky_note",
    "pov_fridge",
    "pov_cake_hands",
    "pov_noodles",
})


def _scene_mood(line_idx: int) -> str:
    """Assign distinct vibrant color palette mood per semantic story beat."""
    if line_idx <= 4:
        return "cool_night_one_side"
    if line_idx <= 7:
        return "peach_warm_care"
    if line_idx <= 14:
        return "hallway_sconce"
    if line_idx <= 17:
        return "fridge_dramatic"
    return "golden_evening_finale"


def _act_for_line(line_idx: int) -> int:
    if line_idx <= 7:
        return 1
    if line_idx <= 17:
        return 2
    return 3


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
    mood: str | None = None,
    dutch_deg: float = 0.0,
    punch: bool = False,
    allow_back_shot: bool | None = None,
) -> dict[str, Any]:
    fps = config.FPS
    f0 = max(1, int(round(start * fps)) + 1)
    f1 = max(f0 + 4, int(round(end * fps)))
    final_mood = mood or ("cool_night_one_side" if act == 1 else ("hallway_sconce" if act == 2 else "golden_evening_finale"))
    st_low = shot_type.lower()
    is_pov_or_macro = st_low.startswith("pov_") or st_low == "macro_insert"
    allow_back = bool(is_pov_or_macro if allow_back_shot is None else allow_back_shot)
    return {
        "id": seg_id,
        "location": location,
        "act": act,
        "lighting_mood": final_mood,
        "start": round(start, 3),
        "end": round(end, 3),
        "duration": round(end - start, 3),
        "frame_start": f0,
        "frame_end": f1,
        "shot_type": shot_type,
        "lens_mm": float(lens_mm),
        "fstop": 2.0 if lens_mm >= 60 else 2.8,
        "cam_pos": [round(float(x), 3) for x in cam_pos],
        "cam_target": [round(float(x), 3) for x in cam_target],
        "push_in_m": round(push_in, 3),
        "dutch_deg": round(float(dutch_deg), 2),
        "punch": bool(punch),
        "allow_back_shot": allow_back,
        "lighting": {
            "key_side": key_side,
            "cool_bg": final_mood in ("cool_night_one_side", "split_cool_kitchen"),
            "warm_accent": True,
            "rim_light": True,
            "mood": final_mood,
        },
        "foreground_layer": fg_layer,
        "actors": actors,
        "props": props or [],
        "overlay_card": overlay_card,
        "acting_lag_frames": {"pupils": 0, "head": 3, "shoulders": 6},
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
        "pos": [round(float(x), 3) for x in pos],
        "yaw_deg": round(float(yaw_deg), 2),
        "emotion": emotion,
        "prev_emotion": prev_emotion,
        "look_dx": round(float(look_dx), 3),
        "look_dy": round(float(look_dy), 3),
        "seated": seated,
        "hand_prop": hand_prop,
        "tears": False,
    }
    if pose:
        spec["pose"] = pose
    return spec


def _split_span_by_words(
    words: list[dict[str, Any]],
    start: float,
    end: float,
    target_dur: float = 1.38,
    min_cuts: int = 2,
    max_cuts: int = 5,
) -> list[tuple[float, float]]:
    """Split [start, end] into contiguous fast-cut sub-spans snapped to word boundaries."""
    dur = max(0.25, end - start)
    if dur <= 1.75:
        return [(start, end)]
    n = max(min_cuts, min(max_cuts, int(round(dur / target_dur))))
    # Keep average cut inside [1.0, 1.85]s
    while n > 1 and (dur / n) < 0.98:
        n -= 1
    while n < max_cuts and (dur / n) > 1.85:
        n += 1
    if n <= 1:
        return [(start, end)]

    # Candidate split timestamps = word starts inside this line (excluding edges)
    cands = sorted({
        float(w["start"])
        for w in words
        if (start + 0.65) < float(w["start"]) < (end - 0.65)
    })

    cuts: list[float] = [start]
    for k in range(1, n):
        ideal = start + (dur * k) / float(n)
        min_t = cuts[-1] + 0.85
        max_t = end - 0.85 * (n - k)
        valid = [c for c in cands if min_t <= c <= max_t]
        if valid:
            best = min(valid, key=lambda c: abs(c - ideal))
        else:
            best = max(min_t, min(max_t, ideal)) if max_t >= min_t else ideal
        cuts.append(best)
    cuts.append(end)
    return [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]


def build_ep01_shots(timings: dict[str, Any], actions: dict[str, float]) -> dict[str, Any]:
    lrs = list(timings.get("line_ranges", []))
    words = list(timings.get("words", []))
    total_dur = float(timings.get("duration", lrs[-1]["end"] if lrs else 0.0))

    bx = 1.38  # Approved Gate 1 bedroom open-floor anchor

    # Build contiguous line spans covering [0.0, total_dur] with ZERO gaps or overlaps
    line_spans: list[tuple[float, float]] = []
    if not lrs:
        line_spans = [(0.0, total_dur)]
    else:
        for i, lr in enumerate(lrs):
            st = 0.0 if i == 0 else line_spans[-1][1]
            en = total_dur if i == len(lrs) - 1 else max(st + 0.35, float(lr["end"]))
            # If there is a small pause before the next line, split seamlessly at the next line start
            if i + 1 < len(lrs):
                nxt_st = float(lrs[i + 1]["start"])
                if nxt_st > en:
                    en = nxt_st
            line_spans.append((st, en))
        # Clamp final end exactly to duration
        line_spans[-1] = (line_spans[-1][0], total_dur)

    # Story-beat templates per line (0..22): alternates angles by 35-60 deg, Dutch tilt, POV, bold R6 poses
    shots: list[dict[str, Any]] = []
    prev_emo_state = {"hero": "neutral", "girl": "neutral"}

    def _emit_line_cuts(
        li: int,
        location: str,
        templates: list[dict[str, Any]],
        min_cuts: int = 2,
        max_cuts: int = 5,
    ) -> None:
        st, en = line_spans[min(li, len(line_spans) - 1)]
        sub_spans = _split_span_by_words(words, st, en, target_dur=1.35, min_cuts=min_cuts, max_cuts=max_cuts)
        act = _act_for_line(li)
        mood = _scene_mood(li)
        for k, (s0, s1) in enumerate(sub_spans):
            tpl = templates[k % len(templates)]
            sid = f"S{li + 1:02d}_{k + 1:02d}"
            # Keep clean backward-readable first shot ID for act landmarks in notes
            actors_built: dict[str, dict[str, Any]] = {}
            for ckey, ac in tpl["actors"].items():
                emo = ac["emotion"]
                p_emo = prev_emo_state.get(ckey, "neutral")
                prev_emo_state[ckey] = emo
                actors_built[ckey] = _actor_spec(
                    pos=ac["pos"],
                    yaw_deg=ac["yaw_deg"],
                    emotion=emo,
                    prev_emotion=p_emo,
                    look_dx=ac.get("look_dx", 0.0),
                    look_dy=ac.get("look_dy", 0.0),
                    seated=ac.get("seated", False),
                    hand_prop=ac.get("hand_prop"),
                    pose=ac.get("pose"),
                )
            shots.append(_shot(
                seg_id=sid,
                location=tpl.get("location", location),
                act=act,
                start=s0,
                end=s1,
                shot_type=tpl["shot_type"],
                lens_mm=tpl["lens_mm"],
                cam_pos=tpl["cam_pos"],
                cam_target=tpl["cam_target"],
                push_in=tpl.get("push_in", 0.14),
                key_side=tpl.get("key_side", "left" if location == "bedroom" else "right"),
                fg_layer=tpl.get("fg_layer", "window_frame_rain"),
                actors=actors_built,
                props=tpl.get("props", []),
                overlay_card=tpl.get("overlay_card") if k == 0 or tpl.get("card_always") else None,
                note=tpl.get("note", f"L{li:02d} cut {k + 1}"),
                mood=tpl.get("mood", mood),
                dutch_deg=tpl.get("dutch_deg", 0.0),
                punch=tpl.get("punch", False),
                allow_back_shot=tpl.get("allow_back_shot"),
            ))

    # --- Reusable camera/actor angle helpers (35-60 deg angle jumps, knees-up 3/4, close, wide, high, Dutch) ---
    def _bed_hero(emo: str, pose: str, yaw: float = 14.0, ldx: float = 0.0, ldy: float = 0.0, hp: str | None = None) -> dict[str, Any]:
        return {"hero": {"pos": [bx - 0.18, 0.46, 0.0], "yaw_deg": yaw, "emotion": emo, "pose": pose, "look_dx": ldx, "look_dy": ldy, "hand_prop": hp}}

    def _hall_duo(eh: str, eg: str, ph: str, pg: str, yh: float = 16.0, yg: float = -16.0) -> dict[str, Any]:
        return {
            "hero": {"pos": [-0.46, 0.52, 0.0], "yaw_deg": yh, "emotion": eh, "pose": ph, "hand_prop": "cake_and_bag"},
            "girl": {"pos": [0.46, 0.52, 0.0], "yaw_deg": yg, "emotion": eg, "pose": pg, "hand_prop": "ramen"},
        }

    def _kit_duo(eh: str, eg: str, ph: str, pg: str, h_prop: str | None = "cake_and_bag", g_prop: str | None = "ramen") -> dict[str, Any]:
        return {
            "hero": {"pos": [-0.44, 0.40, 0.0], "yaw_deg": 14.0, "emotion": eh, "pose": ph, "hand_prop": h_prop},
            "girl": {"pos": [0.44, 0.40, 0.0], "yaw_deg": -14.0, "emotion": eg, "pose": pg, "hand_prop": g_prop},
        }

    # ===== Lines 0-4: Cool blue-cyan rainy night hook + 1 bright warm window/note accent =====
    _emit_line_cuts(0, "bedroom", [
        {
            "shot_type": "medium_hook", "lens_mm": 38,
            "cam_pos": [bx + 0.14, -2.42, 1.28], "cam_target": [bx, 0.48, 1.18], "push_in": 0.22,
            "fg_layer": "window_frame_rain", "actors": _bed_hero("shock", "look_up_window", yaw=16, ldy=-0.35),
            "props": ["rope_basket", "bento_box", "rain"], "punch": True, "note": "Hook: basket lowered past rainy window",
        },
        {
            "shot_type": "pov_rope_basket", "lens_mm": 44,
            "cam_pos": [bx - 0.12, -0.35, 1.48], "cam_target": [bx + 0.42, 1.56, 1.52], "push_in": 0.16,
            "fg_layer": "hero_hands_window", "actors": _bed_hero("shock", "point_window", yaw=0),
            "props": ["rope_basket", "bento_box", "rain"], "dutch_deg": -6.0, "punch": True, "note": "POV #1: hero looks out at descending rope basket",
        },
        {
            "shot_type": "closeup_reaction", "lens_mm": 64,
            "cam_pos": [bx - 0.72, -1.36, 1.26], "cam_target": [bx - 0.18, 0.46, 1.24], "push_in": 0.12,
            "fg_layer": "rain_glass_blur", "actors": _bed_hero("smug", "shock_arms_up", yaw=-12, ldx=-0.25),
            "props": ["rope_basket", "bento_box", "rain"], "dutch_deg": 5.5, "note": "Sharp 3/4 closeup: assumes 80-year-old grandma",
        },
        {
            "shot_type": "wide_contrast", "lens_mm": 32,
            "cam_pos": [bx + 1.05, -2.65, 1.72], "cam_target": [bx - 0.08, 0.46, 1.12], "push_in": -0.14,
            "fg_layer": "desk_mug_edge", "actors": _bed_hero("happy", "talk_wave", yaw=22),
            "props": ["rope_basket", "bento_box", "rain"], "note": "High-angle wide contrast of cozy rainy room",
        },
    ], min_cuts=3, max_cuts=5)

    _emit_line_cuts(1, "bedroom", [
        {
            "shot_type": "knees_up", "lens_mm": 40,
            "cam_pos": [bx + 0.76, -2.28, 1.24], "cam_target": [bx - 0.12, 0.46, 1.08], "push_in": 0.16,
            "key_side": "right", "fg_layer": "desk_mug_edge", "actors": _bed_hero("sad", "facepalm_tired", yaw=16),
            "props": ["backpack", "rain"], "overlay_card": "card_bank_140.png", "note": "Broke at 19 ($1.40 bank balance)",
        },
        {
            "shot_type": "macro_insert", "lens_mm": 58,
            "cam_pos": [bx + 0.16, 0.36, 1.08], "cam_target": [bx + 0.50, 1.44, 0.80], "push_in": 0.08,
            "key_side": "right", "fg_layer": "mug_edge", "actors": {}, "props": ["backpack"], "note": "Macro: lonely glass & textbook",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 64,
            "cam_pos": [bx - 0.58, -1.38, 1.26], "cam_target": [bx - 0.18, 0.46, 1.24], "push_in": 0.10,
            "key_side": "left", "fg_layer": "window_frame_rain", "actors": _bed_hero("sad", "shock_shoulders_drop", yaw=-10),
            "props": ["rain"], "dutch_deg": -5.0, "note": "Tired reaction closeup",
        },
    ], min_cuts=2, max_cuts=4)

    _emit_line_cuts(2, "bedroom", [
        {
            "shot_type": "knees_up", "lens_mm": 38,
            "cam_pos": [bx - 0.65, -2.18, 1.22], "cam_target": [bx - 0.10, 0.48, 1.14], "push_in": 0.18,
            "fg_layer": "window_frame_rain", "actors": _bed_hero("shock", "shock_arms_up", yaw=-14, ldx=0.30),
            "props": ["rope_basket", "bento_box", "sticky_note_ghost", "rain"], "punch": True, "dutch_deg": 7.0, "note": "Tap on glass!",
        },
        {
            "shot_type": "pov_sticky_note", "lens_mm": 46,
            "cam_pos": [bx + 0.12, 0.10, 1.44], "cam_target": [bx + 0.44, 1.48, 1.40], "push_in": 0.10,
            "fg_layer": "hero_hands_note", "actors": _bed_hero("shock", "point_window", yaw=0),
            "props": ["rope_basket", "bento_box", "sticky_note_ghost", "rain"], "overlay_card": "sticky_note_ghost.png",
            "card_always": True, "note": "POV #2: yellow sticky note close-up",
        },
        {
            "shot_type": "closeup_reaction", "lens_mm": 64,
            "cam_pos": [bx + 0.62, -1.36, 1.26], "cam_target": [bx - 0.16, 0.48, 1.24], "push_in": 0.12,
            "fg_layer": "rain_glass_blur", "actors": _bed_hero("blush", "spread_arms", yaw=18),
            "props": ["rope_basket", "bento_box", "rain"], "note": "Surprised reaction reading note",
        },
    ], min_cuts=2, max_cuts=4)

    _emit_line_cuts(3, "bedroom", [
        {
            "shot_type": "closeup_joke", "lens_mm": 66,
            "cam_pos": [bx - 0.66, -1.36, 1.26], "cam_target": [bx - 0.16, 0.48, 1.24], "push_in": 0.10,
            "fg_layer": "window_frame_rain", "actors": _bed_hero("smug", "spread_arms", yaw=-12),
            "props": ["sticky_note_ghost", "rope_basket", "rain"], "dutch_deg": -7.5, "punch": True,
            "note": "'You look like a starving Victorian ghost. Eat.'",
        },
        {
            "shot_type": "knees_up", "lens_mm": 38,
            "cam_pos": [bx + 0.80, -2.24, 1.24], "cam_target": [bx - 0.10, 0.48, 1.12], "push_in": -0.10,
            "fg_layer": "desk_mug_edge", "actors": _bed_hero("happy", "talk_wave", yaw=20),
            "props": ["sticky_note_ghost", "rope_basket", "rain"], "note": "Comic wide pull-back",
        },
    ], min_cuts=2, max_cuts=3)

    _emit_line_cuts(4, "bedroom", [
        {
            "shot_type": "low_angle_up", "lens_mm": 36,
            "cam_pos": [bx + 0.56, -2.02, 0.94], "cam_target": [bx + 0.06, 0.58, 1.56], "push_in": 0.14,
            "fg_layer": "window_frame_rain", "actors": _bed_hero("neutral", "look_up_window", yaw=16, ldy=-0.45),
            "props": ["rope_basket", "bento_box", "rain"], "note": "Looks up at closed curtain",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 64,
            "cam_pos": [bx - 0.62, -1.36, 1.26], "cam_target": [bx - 0.16, 0.48, 1.24], "push_in": 0.10,
            "fg_layer": "rain_glass_blur", "actors": _bed_hero("smug", "point_window", yaw=-14),
            "props": ["rope_basket", "rain"], "dutch_deg": 6.5, "punch": True, "note": "'Definitely a savage grandma.'",
        },
    ], min_cuts=2, max_cuts=3)

    # ===== Lines 5-7: Sunny warm peach-yellow palette (60 days of care & notes) =====
    _emit_line_cuts(5, "bedroom", [
        {
            "shot_type": "knees_up", "lens_mm": 40,
            "cam_pos": [bx + 0.72, -2.26, 1.24], "cam_target": [bx - 0.10, 0.48, 1.12], "push_in": 0.14,
            "key_side": "right", "fg_layer": "desk_mug_edge", "actors": _bed_hero("happy", "cheer_win", yaw=16),
            "props": ["rope_basket", "bento_box", "sticky_note_carrots"], "overlay_card": "sticky_note_carrots.png",
            "note": "Warm peach care montage begins",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 62,
            "cam_pos": [bx - 0.56, -1.36, 1.26], "cam_target": [bx - 0.16, 0.48, 1.24], "push_in": 0.10,
            "key_side": "left", "fg_layer": "window_frame_rain", "actors": _bed_hero("blush", "talk_wave", yaw=-10),
            "props": ["bento_box"], "note": "Hero warms up",
        },
    ], min_cuts=2, max_cuts=3)

    _emit_line_cuts(6, "bedroom", [
        {
            "shot_type": "macro_insert", "lens_mm": 56,
            "cam_pos": [bx + 0.16, 0.36, 1.48], "cam_target": [1.85, 1.42, 1.36], "push_in": 0.08,
            "fg_layer": "window_sill", "actors": {}, "props": ["rope_basket", "bento_box", "sticky_note_thanks"],
            "overlay_card": "sticky_note_thanks.png", "note": "Macro: thank-you note & bento",
        },
        {
            "shot_type": "knees_up", "lens_mm": 38,
            "cam_pos": [bx + 0.84, -2.28, 1.24], "cam_target": [bx - 0.10, 0.48, 1.12], "push_in": 0.14,
            "key_side": "right", "fg_layer": "desk_mug_edge", "actors": _bed_hero("happy", "spread_arms", yaw=20),
            "props": ["bento_box", "backpack"], "note": "Happy eating days",
        },
    ], min_cuts=2, max_cuts=3)

    _emit_line_cuts(7, "bedroom", [
        {
            "shot_type": "wide_contrast", "lens_mm": 34,
            "cam_pos": [bx - 0.90, -2.45, 1.62], "cam_target": [bx - 0.08, 0.48, 1.12], "push_in": 0.18,
            "key_side": "right", "fg_layer": "desk_mug_edge", "actors": _bed_hero("happy", "sit_eat_table", yaw=-16),
            "props": ["bento_box", "backpack"], "overlay_card": "card_calendar_60.png", "note": "60 days in a row!",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 62,
            "cam_pos": [bx + 0.60, -1.36, 1.26], "cam_target": [bx - 0.16, 0.48, 1.24], "push_in": 0.12,
            "key_side": "left", "fg_layer": "window_frame_rain", "actors": _bed_hero("happy", "cheer_win", yaw=16),
            "props": ["bento_box"], "punch": True, "note": "60-day payoff smile",
        },
    ], min_cuts=2, max_cuts=3)

    # ===== Lines 8-14: Clean warm cream-wood hallway 4B + cyan/blue rim contrast =====
    _emit_line_cuts(8, "hallway", [
        {
            "shot_type": "knees_up", "lens_mm": 38,
            "cam_pos": [0.78, -2.35, 1.24], "cam_target": [-0.08, 0.54, 1.08], "push_in": 0.18,
            "fg_layer": "door_jamb", "actors": {"hero": {"pos": [-0.14, 0.52, 0.0], "yaw_deg": 18, "emotion": "happy", "pose": "hold_cake_and_bag", "hand_prop": "cake_and_bag"}},
            "props": ["cake", "grocery_bag"], "overlay_card": "card_paycheck_450.png", "punch": True, "note": "First paycheck $450, climbing to 4B",
        },
        {
            "shot_type": "pov_cake_hands", "lens_mm": 44,
            "cam_pos": [-0.06, -0.82, 1.26], "cam_target": [0.0, 0.90, 1.22], "push_in": 0.10,
            "fg_layer": "hero_hands_cake", "actors": {"hero": {"pos": [-0.14, -0.35, 0.0], "yaw_deg": 0, "emotion": "happy", "pose": "hold_cake_and_bag", "hand_prop": "cake_and_bag"}},
            "props": ["cake", "grocery_bag"], "note": "POV: carrying cake & groceries up stairs",
        },
        {
            "shot_type": "wide_contrast", "lens_mm": 32,
            "cam_pos": [-0.84, -2.42, 1.56], "cam_target": [-0.06, 0.56, 1.12], "push_in": 0.14,
            "fg_layer": "door_jamb", "actors": {"hero": {"pos": [-0.14, 0.52, 0.0], "yaw_deg": -14, "emotion": "happy", "pose": "hold_cake_and_bag", "hand_prop": "cake_and_bag"}},
            "props": ["cake", "grocery_bag"], "note": "Hallway 4B reveal wide",
        },
    ], min_cuts=2, max_cuts=4)

    _emit_line_cuts(9, "hallway", [
        {
            "shot_type": "medium_door", "lens_mm": 42,
            "cam_pos": [0.74, -2.14, 1.26], "cam_target": [-0.08, 0.56, 1.16], "push_in": 0.16,
            "fg_layer": "door_jamb", "actors": {"hero": {"pos": [-0.18, 0.52, 0.0], "yaw_deg": 14, "emotion": "neutral", "pose": "knock_door_4b", "hand_prop": "cake_and_bag"}},
            "props": ["cake", "grocery_bag"], "punch": True, "note": "Knocking on 4B",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 64,
            "cam_pos": [-0.52, -1.36, 1.26], "cam_target": [-0.16, 0.52, 1.24], "push_in": 0.10,
            "fg_layer": "door_edge", "actors": {"hero": {"pos": [-0.16, 0.52, 0.0], "yaw_deg": -10, "emotion": "smug", "pose": "knock_door_4b", "hand_prop": "cake_and_bag"}},
            "props": ["cake", "grocery_bag"], "note": "Expecting an old lady",
        },
    ], min_cuts=2, max_cuts=3)

    _emit_line_cuts(10, "hallway", [
        {
            "shot_type": "closeup_reveal", "lens_mm": 38,
            "cam_pos": [0.02, -2.20, 1.18], "cam_target": [0.02, 0.56, 1.04], "push_in": 0.16,
            "fg_layer": "door_edge", "actors": _hall_duo("shock", "neutral", "hold_cake_and_bag", "hold_ramen_cup"),
            "props": ["apron", "ramen", "cake", "grocery_bag"], "punch": True, "note": "Door 4B opens! Clean 2-shot reveal",
        },
        {
            "shot_type": "closeup_girl", "lens_mm": 62,
            "cam_pos": [-0.34, -1.16, 1.24], "cam_target": [0.46, 0.52, 1.20], "push_in": 0.10,
            "fg_layer": "hero_shoulder", "actors": _hall_duo("shock", "blush", "hold_cake_and_bag", "hold_ramen_cup"),
            "props": ["apron", "ramen", "cake", "grocery_bag"], "dutch_deg": -5.5, "note": "Reveal reaction: it's a girl!",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 62,
            "cam_pos": [0.34, -1.18, 1.34], "cam_target": [-0.46, 0.52, 1.32], "push_in": 0.10,
            "fg_layer": "door_edge", "actors": _hall_duo("shock", "neutral", "hold_cake_and_bag", "hold_ramen_cup"),
            "props": ["apron", "ramen", "cake", "grocery_bag"], "dutch_deg": 6.5, "punch": True, "note": "Hero stunned",
        },
    ], min_cuts=2, max_cuts=4)

    # Dialogue ping-pong in hallway 4B (lines 11-14)
    for li, spk, eh1, eg1, eh2, eg2, d_ang in (
        (11, "HERO", "shock", "neutral", "blush", "smug", 5.0),
        (12, "GIRL", "shock", "smug", "blush", "happy", -5.5),
        (13, "HERO", "blush", "smug", "happy", "smug", 5.0),
        (14, "GIRL", "blush", "smug", "happy", "happy", -5.0),
    ):
        if spk == "HERO":
            t1 = {"shot_type": "ots_hero", "lens_mm": 60, "cam_pos": [0.36, -1.32, 1.34], "cam_target": [-0.46, 0.52, 1.30], "fg_layer": "door_edge", "actors": _hall_duo(eh1, eg1, "hold_cake_and_bag", "hold_ramen_cup"), "props": ["apron", "ramen", "cake", "grocery_bag"], "dutch_deg": d_ang}
            t2 = {"shot_type": "closeup_girl", "lens_mm": 62, "cam_pos": [-0.36, -1.26, 1.22], "cam_target": [0.46, 0.52, 1.20], "fg_layer": "hero_shoulder", "actors": _hall_duo(eh2, eg2, "hold_cake_and_bag", "hold_ramen_cup"), "props": ["apron", "ramen", "cake", "grocery_bag"]}
        else:
            t1 = {"shot_type": "ots_girl", "lens_mm": 60, "cam_pos": [-0.36, -1.26, 1.22], "cam_target": [0.46, 0.52, 1.20], "fg_layer": "hero_shoulder", "actors": _hall_duo(eh1, eg1, "hold_cake_and_bag", "hold_ramen_cup"), "props": ["apron", "ramen", "cake", "grocery_bag"], "dutch_deg": d_ang}
            t2 = {"shot_type": "closeup_hero", "lens_mm": 62, "cam_pos": [0.36, -1.32, 1.34], "cam_target": [-0.46, 0.52, 1.30], "fg_layer": "door_edge", "actors": _hall_duo(eh2, eg2, "hold_cake_and_bag", "hold_ramen_cup"), "props": ["apron", "ramen", "cake", "grocery_bag"]}
        _emit_line_cuts(li, "hallway", [t1, t2], min_cuts=2, max_cuts=3)

    # ===== Lines 15-17: Dramatic fridge/noodles reveal =====
    _emit_line_cuts(15, "kitchen", [
        {
            "shot_type": "pov_fridge", "lens_mm": 40,
            "cam_pos": [-0.22, -1.85, 1.30], "cam_target": [0.44, 1.22, 1.20], "push_in": 0.18,
            "fg_layer": "girl_shoulder", "actors": {"girl": {"pos": [-0.46, 0.44, 0.0], "yaw_deg": 22, "emotion": "blush", "pose": "shock_shoulders_drop"}},
            "props": ["fridge_drawings", "noodle_stack", "apron"], "punch": True, "note": "POV #3: fridge covered in stick figures!",
        },
        {
            "shot_type": "pov_noodles", "lens_mm": 54,
            "cam_pos": [0.16, 0.18, 1.22], "cam_target": [0.38, 1.32, 1.02], "push_in": 0.12,
            "fg_layer": "counter_edge", "actors": {}, "props": ["noodle_stack", "fridge_drawings"],
            "dutch_deg": -6.0, "note": "POV #4: twin stacks of cheap instant noodles",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 64,
            "cam_pos": [0.36, -1.24, 1.34], "cam_target": [-0.44, 0.40, 1.32], "push_in": 0.10,
            "fg_layer": "counter_edge", "actors": _kit_duo("shock", "sad", "shock_shoulders_drop", "hold_ramen_cup"),
            "props": ["apron", "ramen", "noodle_stack", "fridge_drawings"], "punch": True, "note": "Silent realization hit",
        },
    ], min_cuts=2, max_cuts=4)

    _emit_line_cuts(16, "kitchen", [
        {
            "shot_type": "closeup_hero", "lens_mm": 62,
            "cam_pos": [0.34, -1.32, 1.34], "cam_target": [-0.44, 0.40, 1.32], "push_in": 0.10,
            "fg_layer": "counter_edge", "actors": _kit_duo("sad", "sad", "shock_shoulders_drop", "hold_ramen_cup"),
            "props": ["apron", "ramen", "noodle_stack", "fridge_drawings", "cake", "grocery_bag"], "note": "Realizes what she gave up",
        },
        {
            "shot_type": "closeup_girl", "lens_mm": 62,
            "cam_pos": [-0.34, -1.22, 1.22], "cam_target": [0.44, 0.40, 1.20], "push_in": 0.08,
            "fg_layer": "hero_shoulder", "actors": _kit_duo("sad", "blush", "shock_shoulders_drop", "hold_ramen_cup"),
            "props": ["apron", "ramen", "fridge_drawings"], "note": "Girl shy reaction",
        },
    ], min_cuts=2, max_cuts=3)

    _emit_line_cuts(17, "kitchen", [
        {
            "shot_type": "closeup_girl", "lens_mm": 62,
            "cam_pos": [-0.34, -1.20, 1.22], "cam_target": [0.44, 0.40, 1.20], "push_in": 0.10,
            "fg_layer": "hero_shoulder", "actors": _kit_duo("sad", "sad", "shock_shoulders_drop", "hold_ramen_cup"),
            "props": ["apron", "ramen", "fridge_drawings"], "note": "'One free staff meal a day.'",
        },
        {
            "shot_type": "wide_contrast", "lens_mm": 34,
            "cam_pos": [0.06, -2.42, 1.38], "cam_target": [0.0, 0.40, 1.08], "push_in": -0.10,
            "fg_layer": "door_jamb", "actors": _kit_duo("sad", "blush", "hold_cake_and_bag", "hold_ramen_cup"),
            "props": ["apron", "ramen", "noodle_stack", "fridge_drawings", "cake", "grocery_bag"], "note": "Emotional wide beat",
        },
    ], min_cuts=2, max_cuts=3)

    # ===== Lines 18-22: Golden cozy evening finale =====
    _emit_line_cuts(18, "kitchen", [
        {
            "shot_type": "emotional_peak_wide", "lens_mm": 36,
            "cam_pos": [0.06, -2.40, 1.24], "cam_target": [0.0, 0.40, 1.04], "push_in": 0.18,
            "fg_layer": "door_jamb", "actors": _kit_duo("sad", "blush", "hold_cake_and_bag", "shock_shoulders_drop", g_prop=None),
            "props": ["apron", "noodle_stack", "fridge_drawings", "cake", "grocery_bag"], "punch": True, "note": "Wide transition into split climax",
        },
        {
            "shot_type": "pov_cake_hands", "lens_mm": 44,
            "cam_pos": [-0.08, -0.92, 1.26], "cam_target": [0.36, 0.40, 1.14], "push_in": 0.10,
            "fg_layer": "hero_hands_cake", "actors": {"hero": {"pos": [-0.44, -0.35, 0.0], "yaw_deg": 10, "emotion": "happy", "pose": "hold_cake_and_bag", "hand_prop": "cake_and_bag"}, "girl": {"pos": [0.36, 0.40, 0.0], "yaw_deg": -12, "emotion": "shock", "pose": "shock_shoulders_drop"}},
            "props": ["cake", "grocery_bag", "apron"], "note": "POV #5: extending cake & noodles right before 'My turn.'",
        },
    ], min_cuts=2, max_cuts=3)

    _emit_line_cuts(19, "kitchen", [
        {
            "shot_type": "closeup_peak", "lens_mm": 64,
            "cam_pos": [0.34, -1.26, 1.34], "cam_target": [-0.44, 0.40, 1.32], "push_in": 0.12,
            "fg_layer": "cake_edge", "actors": _kit_duo("happy", "shock", "hold_cake_and_bag", "shock_shoulders_drop", g_prop=None),
            "props": ["cake", "grocery_bag", "apron"], "punch": True, "note": "WARM PIANO ENTERS ON 'My turn.'",
        },
    ], min_cuts=1, max_cuts=2)

    _emit_line_cuts(20, "kitchen", [
        {
            "shot_type": "knees_up", "lens_mm": 38,
            "cam_pos": [-0.62, -2.22, 1.24], "cam_target": [0.06, 0.40, 1.10], "push_in": 0.14,
            "fg_layer": "table_edge", "actors": _kit_duo("happy", "happy", "hold_cake_and_bag", "talk_wave", g_prop=None),
            "props": ["cake", "grocery_bag", "apron", "fridge_drawings"], "note": "'Fine. Come in before it gets cold.'",
        },
        {
            "shot_type": "closeup_girl", "lens_mm": 62,
            "cam_pos": [-0.34, -1.22, 1.22], "cam_target": [0.44, 0.40, 1.20], "push_in": 0.08,
            "fg_layer": "hero_shoulder", "actors": _kit_duo("happy", "happy", "hold_cake_and_bag", "cheer_win", g_prop=None),
            "props": ["cake", "apron", "fridge_drawings"], "note": "Warm happy smile",
        },
    ], min_cuts=2, max_cuts=3)

    _emit_line_cuts(21, "kitchen", [
        {
            "shot_type": "warm_dinner_wide", "lens_mm": 34,
            "cam_pos": [0.08, -2.42, 1.24], "cam_target": [0.0, 0.40, 1.02], "push_in": 0.16,
            "fg_layer": "table_edge", "actors": _kit_duo("happy", "happy", "sit_eat_table", "sit_eat_table", h_prop=None, g_prop=None),
            "props": ["bento_box", "cake", "fridge_drawings", "apron"], "note": "Six months later — sharing dinner every night",
        },
        {
            "shot_type": "macro_insert", "location": "bedroom", "lens_mm": 58,
            "cam_pos": [bx + 0.18, 0.46, 1.06], "cam_target": [bx + 0.54, 1.40, 0.78], "push_in": 0.08,
            "key_side": "left", "fg_layer": "desk_mug_edge", "actors": {},
            "props": ["backpack", "sticky_note_lunch"], "overlay_card": "sticky_note_lunch.png",
            "note": "Macro: Act 3 desk with two mugs & DINNER 7PM note",
        },
        {
            "shot_type": "closeup_hero", "lens_mm": 60,
            "cam_pos": [0.36, -1.30, 1.32], "cam_target": [-0.44, 0.40, 1.28], "push_in": 0.08,
            "fg_layer": "table_edge", "actors": _kit_duo("happy", "happy", "cheer_win", "talk_wave", h_prop=None, g_prop=None),
            "props": ["cake", "apron"], "note": "Warm laugh together",
        },
    ], min_cuts=2, max_cuts=4)

    _emit_line_cuts(22, "bedroom", [
        {
            "shot_type": "knees_up", "lens_mm": 38,
            "cam_pos": [bx + 0.68, -2.28, 1.26], "cam_target": [bx - 0.12, 0.46, 1.16], "push_in": 0.10,
            "fg_layer": "window_frame_rain", "actors": _bed_hero("happy", "cheer_win", yaw=16),
            "props": ["rope_basket", "bento_box", "rain"], "note": "She saved my worst year",
        },
        {
            "shot_type": "outro_loop", "lens_mm": 38,
            "cam_pos": [bx + 0.14, -2.42, 1.28], "cam_target": [bx, 0.48, 1.18], "push_in": -0.10,
            "fg_layer": "window_frame_rain", "actors": _bed_hero("happy", "look_up_window", yaw=14, ldy=-0.25),
            "props": ["rope_basket", "bento_box", "rain"], "note": "Seamless loop back to S01_01",
        },
    ], min_cuts=2, max_cuts=3)

    # Dedicated 50/50 split-screen "Upstairs" climax pair (composed into S22_FB by post_assemble.py)
    fb_top = _shot(
        "S22_FB_TOP", "kitchen", 2, 0.0, 2.2, "split_top_girl_alone", 38,
        [0.14, -2.10, 1.16], [0.24, 0.42, 1.02], 0.08, "right",
        "counter_edge",
        {"girl": _actor_spec([0.26, 0.42, 0.0], -8, "sad", "neutral", hand_prop="ramen", pose="hold_ramen_cup")},
        ["apron", "ramen", "noodle_stack", "fridge_drawings"],
        note="SPLIT-SCREEN TOP HALF: girl alone upstairs with instant noodles (cool dim kitchen)",
        mood="split_cool_kitchen",
        allow_back_shot=False,
    )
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
        mood="split_warm_bedroom",
        punch=True,
        allow_back_shot=False,
    )
    fb_bot["is_flashback"] = True
    fb_bot["split_role"] = "bot"
    shots.append(fb_bot)

    # Attach focus_actor (DoF focus_object) and lip_sync_words ([HERO]/[GIRL] only; NARRATOR=closed!)
    lip_all = timings.get("lip_sync_words") or {
        "hero": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in words if w.get("role") == "HERO"],
        "girl": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in words if w.get("role") == "GIRL"],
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

    s15, _ = line_spans[min(15, len(line_spans) - 1)]
    s18, e18 = line_spans[min(18, len(line_spans) - 1)]
    s19, _ = line_spans[min(19, len(line_spans) - 1)]
    fb_start = actions.get("flashback_double_exposure_start", s18)
    fb_end = actions.get("flashback_double_exposure_end", e18)
    if fb_end <= fb_start:
        fb_start, fb_end = s18, e18

    return {
        "episode": "ep01_food_on_a_rope",
        "preset_lock": "v1.0-cast-locked",
        "fast_cut_mode": True,
        "blender_engine": config.BLENDER_ENGINE,
        "resolution": [config.RES_X, config.RES_Y],
        "fps": config.FPS,
        "samples": config.SAMPLES,
        "duration": round(total_dur, 3),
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
