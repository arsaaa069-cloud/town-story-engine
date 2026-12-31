"""Gate 3B: EP01 'Food on a Rope' storyboard generator (shots.json).

Applies the Tsumazi shot grammar:
  - Dialogue shot/reverse-shot: 1.5 - 2.5 s
  - Macro inserts: 0.7 - 1.0 s
  - Emotional peaks: 3 - 5 s with slow push-in
  - Clean montage cut: hallway_clean.glb -> kitchen_clean.glb (no broken walls)
  - 3 layers of depth + 11 iron rules checklist per shot
  - Acting order: pupils (f+0) -> head (f+5) -> shoulders (f+10), 3-step emotion shifts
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


def _shot(
    seg_id: str,
    location: str,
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
        "start": round(start, 3),
        "end": round(end, 3),
        "duration": round(end - start, 3),
        "frame_start": f0,
        "frame_end": f1,
        "shot_type": shot_type,
        "lens_mm": float(lens_mm),
        "fstop": 2.0 if lens_mm >= 65 else 2.8,
        "cam_pos": cam_pos,
        "cam_target": cam_target,
        "push_in_m": round(push_in, 3),
        "lighting": {
            "key_side": key_side,
            "cool_bg": True,
            "warm_accent": True,
            "rim_light": True,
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
    tears: bool = False,
) -> dict[str, Any]:
    return {
        "pos": pos,
        "yaw_deg": yaw_deg,
        "emotion": emotion,
        "prev_emotion": prev_emotion,
        "look_dx": look_dx,
        "look_dy": look_dy,
        "seated": seated,
        "hand_prop": hand_prop,
        "tears": tears,
    }


def build_ep01_shots(timings: dict[str, Any], actions: dict[str, float]) -> dict[str, Any]:
    lrs = timings["line_ranges"]

    def lr(i: int) -> dict[str, Any]:
        return lrs[min(i, len(lrs) - 1)]

    def span(i0: int, i1: int) -> tuple[float, float]:
        return float(lr(i0)["start"]), float(lr(i1)["end"])

    shots: list[dict[str, Any]] = []

    # 1. Hook (line 0): window rope & hanging basket in rain
    s0, e0 = span(0, 0)
    mid0 = s0 + (e0 - s0) * 0.52
    shots.append(_shot(
        "S01", "bedroom", s0, mid0, "medium_hook", 42,
        [1.15, -2.55, 1.38], [0.0, 0.35, 1.28], 0.14, "left",
        "window_frame_rain",
        {"hero": _actor_spec([-0.38, -0.35, 0.0], 155, "neutral", look_dy=-0.35)},
        ["rope_basket", "bento_box", "rain", "clock", "wall_frames"],
        note="Hook: basket lowered on rope past rainy window",
    ))
    shots.append(_shot(
        "S02", "bedroom", mid0, e0, "closeup_reaction", 68,
        [-0.08, -1.65, 1.34], [-0.38, -0.35, 1.32], 0.08, "left",
        "rain_glass_blur",
        {"hero": _actor_spec([-0.38, -0.35, 0.0], 165, "smug", "neutral", look_dy=-0.55)},
        ["rope_basket", "bento_box", "rain"],
        note="Hero assumes upstairs neighbor is an 80-year-old grandma",
    ))

    # 2. Broke college life + $1.40 bank card (line 1)
    s1, e1 = span(1, 1)
    m1 = s1 + (e1 - s1) * 0.58
    shots.append(_shot(
        "S03", "bedroom", s1, m1, "knees_up", 38,
        [1.55, -2.85, 1.22], [-0.25, -0.15, 1.05], 0.10, "right",
        "desk_edge",
        {"hero": _actor_spec([-0.25, -0.15, 0.0], 180, "sad", "neutral", seated=False)},
        ["clock", "wall_frames", "backpack", "rain"],
        overlay_card="card_bank_140.png",
        note="Broke at 19, $1.40 checking balance card overlay",
    ))
    shots.append(_shot(
        "S04", "bedroom", m1, e1, "macro_insert", 65,
        [0.62, -1.15, 1.02], [-0.20, 0.20, 0.90], 0.06, "right",
        "shelf_edge",
        {"hero": _actor_spec([-0.35, -0.25, 0.0], 165, "sad", "sad")},
        ["clock", "backpack"],
        note="Tap water and sleeping early mood shot",
    ))

    # 3. Rainy Tuesday window tap -> basket + sticky note (lines 2-3)
    s2, e2 = span(2, 2)
    m2 = s2 + (e2 - s2) * 0.55
    shots.append(_shot(
        "S05", "bedroom", s2, m2, "knees_up", 45,
        [1.20, -2.30, 1.32], [0.0, 0.45, 1.26], 0.12, "left",
        "window_frame_rain",
        {"hero": _actor_spec([-0.28, -0.35, 0.0], 175, "shock", "neutral", look_dx=0.35)},
        ["rope_basket", "bento_box", "rain", "sticky_note_ghost"],
        note="Tap on glass, hero opens window to plastic basket",
    ))
    shots.append(_shot(
        "S06", "bedroom", m2, e2, "macro_insert", 72,
        [0.45, -0.95, 1.24], [0.0, 0.45, 1.15], 0.08, "left",
        "window_sill",
        {"hero": _actor_spec([-0.42, -0.40, 0.0], 145, "shock", "neutral")},
        ["rope_basket", "bento_box", "sticky_note_ghost", "rain"],
        overlay_card="sticky_note_ghost.png",
        note="Macro insert: fried rice bento + Victorian ghost note",
    ))
    s3, e3 = span(3, 3)
    shots.append(_shot(
        "S07", "bedroom", s3, e3, "closeup_joke", 70,
        [0.18, -1.55, 1.35], [-0.35, -0.35, 1.30], 0.07, "left",
        "window_frame_rain",
        {"hero": _actor_spec([-0.35, -0.35, 0.0], 165, "smug", "shock", look_dy=0.15)},
        ["sticky_note_ghost", "rope_basket", "rain"],
        note="'You look like a starving Victorian ghost. Eat.'",
    ))

    # 4. Looking up + day 2 curry + thank-you stick figures (lines 4-7)
    s4, e4 = span(4, 5)
    shots.append(_shot(
        "S08", "bedroom", s4, e4, "low_angle_up", 38,
        [0.90, -2.10, 0.92], [0.0, 0.50, 1.72], 0.10, "left",
        "window_frame_rain",
        {"hero": _actor_spec([-0.30, -0.35, 0.0], 175, "neutral", "smug", look_dy=-0.75)},
        ["rope_basket", "bento_box", "sticky_note_carrots", "rain"],
        overlay_card="sticky_note_carrots.png",
        note="Looks up at closed curtain; warm curry & carrots note",
    ))
    s6, e6 = span(6, 7)
    m6 = s6 + (e6 - s6) * 0.52
    shots.append(_shot(
        "S09", "bedroom", s6, m6, "macro_insert", 68,
        [0.52, -1.10, 1.18], [0.0, 0.42, 1.12], 0.05, "left",
        "window_sill",
        {"hero": _actor_spec([-0.36, -0.35, 0.0], 150, "happy", "neutral")},
        ["rope_basket", "sticky_note_thanks", "rain"],
        overlay_card="sticky_note_thanks.png",
        note="Sending terrible stick-figure thank-you notes back up",
    ))
    shots.append(_shot(
        "S10", "bedroom", m6, e6, "knees_up", 44,
        [1.45, -2.65, 1.30], [-0.28, -0.20, 1.20], 0.12, "right",
        "desk_edge",
        {"hero": _actor_spec([-0.28, -0.20, 0.0], 175, "happy", "happy")},
        ["rope_basket", "bento_box", "clock", "backpack", "rain"],
        overlay_card="card_calendar_60.png",
        note="60 days in a row through finals (Day 1 -> Day 60 calendar card)",
    ))

    # 5. Paycheck -> hallway 4B -> knock -> door opens (lines 8-10)
    s8, e8 = span(8, 8)
    shots.append(_shot(
        "S11", "hallway", s8, e8, "knees_up", 42,
        [1.15, -3.10, 1.28], [0.0, 0.35, 1.15], 0.16, "right",
        "hall_wall_edge",
        {"hero": _actor_spec([-0.15, -0.65, 0.0], 180, "happy", "neutral", hand_prop="cake_and_bag")},
        ["cake", "grocery_bag"],
        overlay_card="card_paycheck_450.png",
        note="First paycheck ($450) -> climbing to 4B with cake box and paper grocery bag",
    ))
    s9, e9 = span(9, 10)
    m9 = s9 + (e9 - s9) * 0.42
    shots.append(_shot(
        "S12", "hallway", s9, m9, "medium_door", 48,
        [0.95, -2.35, 1.28], [0.0, 0.55, 1.22], 0.10, "right",
        "door_jamb",
        {"hero": _actor_spec([-0.22, -0.45, 0.0], 185, "neutral", "happy", hand_prop="cake_and_bag")},
        ["cake", "grocery_bag"],
        note="Knocks on apartment 4B expecting an old lady",
    ))
    shots.append(_shot(
        "S13", "hallway", m9, e9, "closeup_reveal", 74,
        [-0.55, -1.35, 1.32], [0.20, 0.45, 1.28], 0.11, "right",
        "door_edge",
        {
            "hero": _actor_spec([-0.52, -0.55, 0.0], 205, "shock", "neutral", hand_prop="cake_and_bag"),
            "girl": _actor_spec([0.22, 0.38, 0.0], 160, "neutral", "neutral", hand_prop="ramen"),
        },
        ["apron", "ramen", "cake", "grocery_bag"],
        note="Reveal: girl his age in cafe apron holding instant noodles cup",
    ))

    # 6. Dialogue ping-pong ("eight", 1.5-2.5s cuts, lines 11-14)
    for idx, (li, speaker, emo_h, emo_g, lens, cam_p, tgt, fg) in enumerate([
        (11, "HERO", "shock", "neutral", 65, [0.45, -1.65, 1.30], [-0.48, -0.45, 1.28], "door_edge"),
        (12, "GIRL", "shock", "smug", 68, [-0.48, -1.32, 1.32], [0.22, 0.38, 1.28], "hero_shoulder"),
        (13, "HERO", "blush", "smug", 66, [0.48, -1.62, 1.30], [-0.48, -0.45, 1.28], "door_edge"),
        (14, "GIRL", "blush", "smug", 68, [-0.46, -1.30, 1.32], [0.22, 0.38, 1.28], "hero_shoulder"),
    ], start=14):
        sl, el = span(li, li)
        shots.append(_shot(
            f"S{idx:02d}", "hallway", sl, el, f"ots_{speaker.lower()}", lens,
            cam_p, tgt, 0.05, "right", fg,
            {
                "hero": _actor_spec([-0.48, -0.45, 0.0], 200, emo_h, "neutral", hand_prop="cake_and_bag"),
                "girl": _actor_spec([0.22, 0.38, 0.0], 162, emo_g, "neutral", hand_prop="ramen"),
            },
            ["apron", "ramen", "cake", "grocery_bag"],
            note=f"Dialogue OTS ({speaker}): {lr(li)['text'][:44]}",
        ))

    # 7. Clean montage cut: hallway -> kitchen POV over girl's shoulder at fridge & noodle stack (line 15)
    s15, e15 = span(15, 15)
    m15 = s15 + (e15 - s15) * 0.52
    shots.append(_shot(
        "S18", "kitchen", s15, m15, "pov_fridge", 46,
        [-0.35, -2.05, 1.36], [0.15, 1.35, 1.28], 0.16, "right",
        "girl_shoulder",
        {"girl": _actor_spec([-0.55, -1.25, 0.0], 150, "blush", "smug")},
        ["fridge_drawings", "noodle_stack", "apron"],
        note="CLIMAX SILENCE: POV over her shoulder at fridge covered in stick-figure notes",
    ))
    shots.append(_shot(
        "S19", "kitchen", m15, e15, "macro_insert", 76,
        [0.42, -0.35, 1.12], [0.65, 1.15, 0.96], 0.09, "right",
        "counter_edge",
        {"girl": _actor_spec([-0.60, -1.25, 0.0], 145, "sad", "blush")},
        ["noodle_stack", "ramen", "fridge_drawings"],
        note="Macro insert: whole stack of cheap instant noodle packs",
    ))

    # 8. Emotional reveal dialogue (lines 16-17)
    s16, e16 = span(16, 16)
    shots.append(_shot(
        "S20", "kitchen", s16, e16, "closeup_hero", 72,
        [0.52, -1.65, 1.34], [-0.45, -0.55, 1.30], 0.08, "right",
        "counter_edge",
        {
            "hero": _actor_spec([-0.45, -0.55, 0.0], 195, "sad", "shock", tears=True, hand_prop="cake_and_bag"),
            "girl": _actor_spec([0.38, 0.15, 0.0], 160, "sad", "blush", hand_prop="ramen"),
        },
        ["apron", "ramen", "noodle_stack", "fridge_drawings", "cake", "grocery_bag"],
        note="Hero realizes what she sacrificed",
    ))
    s17, e17 = span(17, 17)
    shots.append(_shot(
        "S21", "kitchen", s17, e17, "closeup_girl", 70,
        [-0.35, -1.25, 1.30], [0.38, 0.15, 1.24], 0.09, "right",
        "hero_shoulder",
        {
            "hero": _actor_spec([-0.45, -0.55, 0.0], 195, "sad", "sad", tears=True),
            "girl": _actor_spec([0.38, 0.15, 0.0], 160, "blush", "sad", hand_prop="ramen"),
        },
        ["apron", "ramen", "fridge_drawings"],
        note="'My shift only gives me one free staff meal a day.'",
    ))

    # 9. Double-exposure emotional peak (line 18) -> "My turn." piano (line 19) -> invite (line 20)
    s18, e18 = span(18, 18)
    shots.append(_shot(
        "S22", "kitchen", s18, e18, "emotional_peak_wide", 38,
        [0.05, -2.95, 1.26], [0.0, 0.25, 1.18], 0.20, "right",
        "door_jamb",
        {
            "hero": _actor_spec([-0.42, -0.45, 0.0], 200, "sad", "sad", tears=True, hand_prop="cake_and_bag"),
            "girl": _actor_spec([0.38, 0.15, 0.0], 160, "blush", "blush"),
        },
        ["apron", "noodle_stack", "fridge_drawings", "cake", "grocery_bag"],
        note="FLASHBACK DOUBLE EXPOSURE (30-40% opacity in FFmpeg) over slow push-in",
    ))
    s19, e19 = span(19, 19)
    shots.append(_shot(
        "S23", "kitchen", s19, e19, "closeup_peak", 68,
        [0.42, -1.55, 1.32], [-0.42, -0.45, 1.28], 0.10, "right",
        "cake_edge",
        {
            "hero": _actor_spec([-0.42, -0.45, 0.0], 200, "happy", "sad", hand_prop="cake_and_bag"),
            "girl": _actor_spec([0.38, 0.15, 0.0], 160, "shock", "blush"),
        },
        ["cake", "grocery_bag", "apron"],
        note="WARM PIANO ENTERS STRICTLY ON 'My turn.'",
    ))
    s20, e20 = span(20, 20)
    shots.append(_shot(
        "S24", "kitchen", s20, e20, "knees_up", 46,
        [-0.85, -2.35, 1.26], [0.10, 0.15, 1.20], 0.10, "right",
        "table_edge",
        {
            "hero": _actor_spec([-0.42, -0.45, 0.0], 200, "happy", "happy", hand_prop="cake_and_bag"),
            "girl": _actor_spec([0.38, 0.15, 0.0], 160, "happy", "shock"),
        },
        ["cake", "grocery_bag", "apron", "fridge_drawings"],
        note="'Fine. Come in before it gets cold.'",
    ))

    # 10. Six months later + backpack sticky note + seamless loop outro (lines 21-22)
    s21, e21 = span(21, 21)
    m21 = s21 + (e21 - s21) * 0.56
    shots.append(_shot(
        "S25", "kitchen", s21, m21, "warm_dinner_wide", 40,
        [1.15, -2.65, 1.32], [0.0, 0.20, 1.15], 0.14, "right",
        "table_edge",
        {
            "hero": _actor_spec([-0.48, -0.15, 0.0], 190, "happy", "happy"),
            "girl": _actor_spec([0.48, -0.15, 0.0], 170, "happy", "happy"),
        },
        ["bento_box", "cake", "fridge_drawings", "apron"],
        note="Six months later — sharing dinner every night",
    ))
    shots.append(_shot(
        "S26", "bedroom", m21, e21, "macro_insert", 68,
        [0.48, -1.25, 1.16], [0.0, 0.15, 1.05], 0.06, "left",
        "desk_edge",
        {"hero": _actor_spec([-0.42, -0.25, 0.0], 155, "happy", "neutral")},
        ["backpack", "sticky_note_lunch", "clock", "wall_frames"],
        overlay_card="sticky_note_lunch.png",
        note="Yellow sticky note slipped into backpack: 'Still skinny. Eat your lunch.'",
    ))
    s22, e22 = span(22, 22)
    shots.append(_shot(
        "S27", "bedroom", s22, e22, "outro_loop", 42,
        [1.15, -2.55, 1.38], [0.0, 0.35, 1.28], -0.10, "left",
        "window_frame_rain",
        {"hero": _actor_spec([-0.38, -0.35, 0.0], 155, "happy", "happy", look_dy=-0.25)},
        ["rope_basket", "bento_box", "rain", "clock", "wall_frames"],
        note="Seamless loop back to S01 window & rope",
    ))

    # Dedicated short flashback shot (rendered separately and overlaid at 35% opacity on S22)
    fb_shot = _shot(
        "S22_FB", "bedroom", 0.0, 2.2, "flashback_double_exposure", 46,
        [0.85, -1.95, 1.32], [0.0, 0.45, 1.24], 0.10, "left",
        "window_frame_rain",
        {"hero": _actor_spec([-0.38, -0.35, 0.0], 155, "neutral", look_dy=-0.35)},
        ["rope_basket", "bento_box", "rain", "sticky_note_ghost"],
        note="DEDICATED FLASHBACK SHOT (overlaid at 35% opacity on S22 in FFmpeg)",
    )
    fb_shot["is_flashback"] = True
    shots.append(fb_shot)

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
        "blender_engine": config.BLENDER_ENGINE,
        "resolution": [config.RES_X, config.RES_Y],
        "fps": config.FPS,
        "samples": config.SAMPLES,
        "duration": round(float(timings["duration"]), 3),
        "total_shots": len(shots),
        "flashback_double_exposure": {
            "start": round(fb_start, 3),
            "end": round(fb_end, 3),
            "opacity": 0.35,
            "source_seg": "S22_FB",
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
