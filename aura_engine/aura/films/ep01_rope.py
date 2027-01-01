"""EP01 — 'Food on a Rope' on Aura Engine (Blender 4.2 + Tsumazi dynamics).

Reads ready VO & word-level timings from Google Drive (override via AURA_AUDIO_PATH / AURA_TIMINGS_PATH):
  - Default audio:   /content/drive/MyDrive/ep01_food_on_a_rope/audio/my_vo.wav
  - Default timings: /content/drive/MyDrive/ep01_food_on_a_rope/timings.json

Uses both BENDY characters (hero_ep01 + girl_ep01) with bendable elbows/knees (bend.py),
full camera repertoire from aura/camera.py + shakes.json, subtle SFX accents from assets/sfx/,
2-4 word karaoke subtitles (#FFB830 active word), lens optics, film_look, and @SakuTtaa watermark.
"""
import json
import os
from base import *
import camera as C

WORLD = "street"

DEFAULT_AUDIO = "/content/drive/MyDrive/ep01_food_on_a_rope/audio/my_vo.wav"
DEFAULT_TIMINGS = "/content/drive/MyDrive/ep01_food_on_a_rope/timings.json"
AUDIO_PATH = os.environ.get("AURA_AUDIO_PATH", DEFAULT_AUDIO)
TIMINGS_PATH = os.environ.get("AURA_TIMINGS_PATH", DEFAULT_TIMINGS)

# Load all 23 lines from timings.json when available, otherwise use clean proportional fallback
_FALLBACK_TEXTS = [
    ("NARRATOR", "The girl upstairs lowered homemade food to my window on a rope every day."),
    ("NARRATOR", "I thought she was an eighty-year-old grandma."),
    ("NARRATOR", "It tapped on my glass during a storm."),
    ("NARRATOR", "I opened the window."),
    ("NARRATOR", "Just a closed curtain. Definitely a savage grandma."),
    ("NARRATOR", "A sticky note read: Victorian ghost? Eat first."),
    ("NARRATOR", "My bank balance was one dollar and forty cents."),
    ("NARRATOR", "Eat the carrots."),
    ("NARRATOR", "Thanks, Grandma."),
    ("NARRATOR", "Sixty days passed like that."),
    ("NARRATOR", "Then I got my first real paycheck."),
    ("HERO", "Time to climb up to 4B."),
    ("NARRATOR", "I knocked with a cake and a bag of groceries."),
    ("NARRATOR", "The door opened."),
    ("GIRL", "Wait. You're the downstairs guy?"),
    ("HERO", "Wait. You're not an eighty-year-old grandma?"),
    ("GIRL", "My shift only gives me one free staff meal a day."),
    ("NARRATOR", "Behind her, the fridge was full of cheap noodles and my sticky notes."),
    ("NARRATOR", "Two whole months of her only real meal."),
    ("HERO", "My turn."),
    ("NARRATOR", "I left a box by her door every morning after that."),
    ("NARRATOR", "She tucked a note into my backpack: Still skinny."),
    ("NARRATOR", "She saved my worst year. And it all started when..."),
]


def _load_line_ranges():
    if os.path.isfile(TIMINGS_PATH):
        try:
            data = json.load(open(TIMINGS_PATH, encoding="utf-8"))
            lrs = data.get("line_ranges") or []
            if lrs:
                return lrs, float(data.get("duration", lrs[-1]["end"]))
        except Exception:
            pass
    out, cur = [], 0.0
    for i, (role, txt) in enumerate(_FALLBACK_TEXTS):
        d = max(2.1, len(txt.split()) / 2.85)
        out.append(dict(id=i, index=i, role=role, text=txt, start=round(cur, 3), end=round(cur + d, 3)))
        cur += d + 0.18
    return out, round(cur, 3)


def _load_role_words(role_name):
    if not os.path.isfile(TIMINGS_PATH):
        return []
    try:
        data = json.load(open(TIMINGS_PATH, encoding="utf-8"))
        return [w for w in (data.get("words") or []) if str(w.get("role", "")).upper() == role_name]
    except Exception:
        return []


LINE_RANGES, TOTAL_DUR = _load_line_ranges()
HERO_WORDS = _load_role_words("HERO")
GIRL_WORDS = _load_role_words("GIRL")

# Build lightweight ambient props (food parcel box, streetlight area, bench)
PROPS = [
    dict(prop="city/box_A", at=(-0.4, 5.4, 0.2), yaw=18, scale=0.85, show=(0.0, TOTAL_DUR)),
    dict(prop="city/bench", at=(4.2, 4.8, 0.35), yaw=-90, scale=1.0),
]

# Base hero & girl placements (facing camera & turning toward each other for Act 2 dialogue!)
H_SOLO = one("hero_ep01", at=(-0.4, 5.6, 0.0), yaw=180, scale=0.96, face="hero_ep01_calm", pose=REST, pow=P(rim=0.45))
H_DUO = one("hero_ep01", at=(-1.65, 5.0, 0.0), yaw=138, scale=0.96, face="hero_ep01_calm", pose=REST, pow=P(rim=0.50))
G_DUO = one("girl_ep01", at=(1.65, 4.2, 0.0), yaw=-138, scale=0.88, face="girl_ep01_calm", pose=REST, pow=P(rim=0.45))


def _is_speaking(words_list, t_abs):
    for w in words_list:
        if float(w["start"]) - 0.02 <= t_abs <= float(w["end"]) + 0.04:
            return True
    return False


def _hero_mouth_fn(t_start):
    return lambda q: _is_speaking(HERO_WORDS, t_start + q)


def _girl_mouth_fn(t_start):
    return lambda q: _is_speaking(GIRL_WORDS, t_start + q)


def _build_ep01_shots():
    shots = []
    # 23 dynamic shots synchronized directly to timings.json line_ranges (2-4s pacing)
    for i, lr in enumerate(LINE_RANGES):
        t0 = float(lr["start"])
        nxt_start = float(LINE_RANGES[i + 1]["start"]) if i + 1 < len(LINE_RANGES) else TOTAL_DUR
        dur = max(1.2, nxt_start - t0)
        role = str(lr.get("role", "NARRATOR")).upper()
        name = f"s{i:02d}"

        if i == 0:
            # HOOK: Drone flythrough from city street to Hero looking up toward the window/rope
            h = one("hero_ep01", at=(-0.4, 5.6, 0.0), yaw=180, scale=0.96, face="hero_ep01_look", pose=REST,
                    pow=P(rim=0.55), to=dict(pose=dict(Torso=(-4, 0, 0), Head=(-12, 0, 14)), face="hero_ep01_shocked"), when=0.55, feel="snap")
            cam_cfg = C.fly(H_SOLO, to="chest", az=34, hand=0.20)
            shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h), aura=dict(rain=2, dim=0.35), **cam_cfg))
        elif i in (1, 2, 3, 4):
            # Storm / window / "savage grandma" beat
            h_pose = WIDE if i == 3 else (POINT if i == 4 else REST)
            h_face = "hero_ep01_shocked" if i in (2, 3) else ("hero_ep01_smirk" if i == 4 else "hero_ep01_bored")
            h = one("hero_ep01", at=(-0.4, 5.6, 0.0), yaw=180, scale=0.96, face="hero_ep01_calm", pose=REST,
                    pow=P(rim=0.50), to=dict(pose=h_pose, face=h_face), when=0.22, feel="snap")
            if i == 1:
                cam_cfg = C.push(H_SOLO, size="chest", to="face", az=12, real=("close", 0.55))
            elif i == 2:
                cam_cfg = C.slide(H_SOLO, size="chest", az=-26, to=22, el=2, real=("stand", 0.6))
            elif i == 3:
                cam_cfg = C.low(H_SOLO, size="body", to="chest", az=14, punch=[(0.12, 0.9)])
            else:
                cam_cfg = C.circle(H_SOLO, size="chest", az=-22, turn=64, el=3, real=("close", 0.5))
            shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h), aura=dict(rain=2, dim=0.32), **cam_cfg))
        elif i in (5, 6, 7, 8, 9):
            # 60 days & sticky notes montage: brisk camera rotation + living bend.py gestures
            h_face = "hero_ep01_soft" if i in (8, 9) else ("hero_ep01_sad" if i == 6 else "hero_ep01_smirk")
            h_pose = POINT if i in (5, 7) else REST
            h = one("hero_ep01", at=(-0.4, 5.6, 0.0), yaw=180, scale=0.96, face="hero_ep01_calm", pose=REST,
                    pow=P(rim=0.48), to=dict(pose=h_pose, face=h_face), when=0.25, feel="soft" if i >= 8 else "snap")
            if i == 5:
                cam_cfg = C.push(H_SOLO, size="face", to="chest", az=-10, real=("close", 0.45))
            elif i == 6:
                cam_cfg = C.high(H_SOLO, size="far", to=7.5, az=18, el=34)
            elif i == 7:
                cam_cfg = C.slide(H_SOLO, size="chest", az=26, to=-24, el=3)
            elif i == 8:
                cam_cfg = C.circle(H_SOLO, size="chest", az=18, turn=-58, el=4, real=("stand", 0.45))
            else:
                cam_cfg = C.pull(H_SOLO, size="face", to="body", az=14, el=3)
            shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h), aura=dict(rain=2, dim=0.22), **cam_cfg))
        elif i in (10, 11, 12, 13):
            # Paycheck -> climbing to 4B -> knock -> door opens
            if i in (10, 11):
                h = one("hero_ep01", at=(-0.4, 5.6, 0.0), yaw=180, scale=0.96, face="hero_ep01_grin", pose=REST,
                        pow=P(rim=0.60, eyes=0.25), to=dict(pose=POINT, face="hero_ep01_talk" if role == "HERO" else "hero_ep01_grin"),
                        when=0.18, feel="snap", say=("hero_ep01_talk", "hero_ep01_grin") if role == "HERO" else None)
                cam_cfg = C.low(H_SOLO, size="body", to="chest", az=-14) if i == 10 else C.turn(H_SOLO, size="chest", to="face")
                shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h), mouth=dict(hero_ep01=_hero_mouth_fn(t0)),
                                  aura=dict(rain=2, dim=0.16), **cam_cfg))
            else:
                # Door 4B reveal with both characters facing each other
                h = one("hero_ep01", at=(-1.65, 5.0, 0.0), yaw=138, scale=0.96, face="hero_ep01_calm", pose=POINT if i == 12 else REST,
                        pow=P(rim=0.55), to=dict(pose=REST, face="hero_ep01_shocked" if i == 13 else "hero_ep01_calm"), when=0.25, feel="snap")
                g = one("girl_ep01", at=(1.65, 4.2, 0.0), yaw=-138, scale=0.88, face="girl_ep01_calm", pose=REST,
                        pow=P(rim=0.50), to=dict(face="girl_ep01_shocked" if i == 13 else "girl_ep01_calm"), when=0.35, feel="snap")
                cam_cfg = C.whip(H_DUO, G_DUO, at=0.45, size="face", az=32) if i == 13 else C.two(H_DUO, G_DUO, side=1, el=3, punch=[(0.12, 0.7)])
                shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h, girl_ep01=g), aura=dict(rain=2, dim=0.14), **cam_cfg))
        elif i in (14, 15, 16):
            # Door 4B dialogue: generous over-the-shoulder distance (near=4.8) so shoulders NEVER block frame!
            h = one("hero_ep01", at=(-1.65, 5.0, 0.0), yaw=138, scale=0.96, face="hero_ep01_calm", pose=REST,
                    pow=P(rim=0.55), say=("hero_ep01_talk", "hero_ep01_calm") if role == "HERO" else None,
                    to=dict(pose=WIDE if role == "HERO" else REST, face="hero_ep01_shocked" if i == 15 else "hero_ep01_soft"), when=0.18, feel="snap")
            g = one("girl_ep01", at=(1.65, 4.2, 0.0), yaw=-138, scale=0.88, face="girl_ep01_calm", pose=REST,
                    pow=P(rim=0.55), say=("girl_ep01_talk", "girl_ep01_calm") if role == "GIRL" else None,
                    to=dict(pose=REST, face="girl_ep01_sad" if i == 16 else "girl_ep01_shocked"), when=0.20, feel="soft" if i == 16 else "snap")
            if i == 14:
                cam_cfg = C.over(H_DUO, G_DUO, side=1, near=4.8, real=("close", 0.45))
            elif i == 15:
                cam_cfg = C.over(G_DUO, H_DUO, side=-1, near=4.8, real=("close", 0.45))
            else:
                cam_cfg = C.eyes(H_DUO, G_DUO, real=("close", 0.35))
            shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h, girl_ep01=g),
                              mouth=dict(hero_ep01=_hero_mouth_fn(t0), girl_ep01=_girl_mouth_fn(t0)),
                              aura=dict(rain=2, dim=0.14 if i != 16 else 0.28), **cam_cfg))
        elif i in (17, 18, 19):
            # Climax: fridge reveal / quiet realization / "My turn."
            h = one("hero_ep01", at=(-1.65, 5.0, 0.0), yaw=138, scale=0.96, face="hero_ep01_shocked" if i == 17 else ("hero_ep01_sad" if i == 18 else "hero_ep01_firm"),
                    pose=REST, pow=P(rim=0.65, eyes=0.35 if i == 19 else 0.0),
                    say=("hero_ep01_talk", "hero_ep01_firm") if role == "HERO" else None,
                    to=dict(pose=POINT if i == 19 else REST, face="hero_ep01_firm" if i == 19 else "hero_ep01_soft"), when=0.22, feel="soft" if i == 18 else "snap")
            g = one("girl_ep01", at=(1.65, 4.2, 0.0), yaw=-138, scale=0.88, face="girl_ep01_sad" if i in (17, 18) else "girl_ep01_soft",
                    pose=REST, pow=P(rim=0.50), still=1 if i == 18 else 0)
            if i == 17:
                cam_cfg = C.push(G_DUO, size="chest", to="face", az=-12, punch=[(0.10, 0.85)])
            elif i == 18:
                cam_cfg = C.hold(H_DUO, size="face", az=8)
            else:
                cam_cfg = C.push(H_DUO, size="chest", to="face", az=10, punch=[(0.15, 0.75)])
            shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h, girl_ep01=g),
                              mouth=dict(hero_ep01=_hero_mouth_fn(t0), girl_ep01=_girl_mouth_fn(t0)),
                              aura=dict(rain=2, dim=0.38 if i in (17, 18) else 0.14), **cam_cfg))
        else:
            # Warm finale & loop back to start (lines 20-22)
            h = one("hero_ep01", at=(-1.65, 5.0, 0.0), yaw=138, scale=0.96, face="hero_ep01_soft" if i < 22 else "hero_ep01_grin",
                    pose=REST, pow=P(rim=0.60), to=dict(face="hero_ep01_grin"), when=0.30, feel="soft")
            g = one("girl_ep01", at=(1.65, 4.2, 0.0), yaw=-138, scale=0.88, face="girl_ep01_soft" if i < 22 else "girl_ep01_grin",
                    pose=REST, pow=P(rim=0.60), to=dict(face="girl_ep01_grin"), when=0.35, feel="soft")
            if i == 20:
                cam_cfg = C.two(H_DUO, G_DUO, side=1, el=3)
            elif i == 21:
                cam_cfg = C.circle(G_DUO, size="chest", az=-20, turn=56, el=4, real=("stand", 0.35))
            else:
                cam_cfg = C.pull(H_DUO, size="chest", to="far", az=12, el=5)
            shots.append(dict(name=name, t0=t0, dur=dur, who=dict(hero_ep01=h, girl_ep01=g), aura=dict(rain=2, dim=0.05), **cam_cfg))

    return shots


SHOTS = _build_ep01_shots()
T, DUR = starts(SHOTS)

# Lightweight SFX accents from aura_engine/assets/sfx/ (mixed over my_vo.wav; NO BGM orchestra!)
SFX_ACCENTS = [
    dict(name="whoosh", at=T.get("s00", 0.0) + 0.05, gain=0.22),
    dict(name="wood_knock_0", at=T.get("s02", 4.0) + 0.15, gain=0.24),
    dict(name="whoosh", at=T.get("s10", 30.0), gain=0.20),
    dict(name="wood_knock_1", at=T.get("s12", 38.0) + 0.15, gain=0.26),
    dict(name="door_open_0", at=T.get("s13", 41.0), gain=0.24),
    dict(name="impact", at=T.get("s17", 55.0), gain=0.28),
    dict(name="whoosh", at=T.get("s19", 62.0), gain=0.22),
]

AURA = dict(
    duration=DUR,
    bright=1.18,
    lens=True,
    lines=[],
    sfx_accents=SFX_ACCENTS,
    fx=[
        dict(kind="glint", at=T.get("s13", 41.0) + 0.18, dur=0.28, center=[0.50, 0.38], size=0.075, color="#ffd88a"),
        dict(kind="flash", at=T.get("s17", 55.0), dur=0.14),
        dict(kind="dark", at=T.get("s17", 55.0), dur=max(1.5, T.get("s19", 62.0) - T.get("s17", 55.0)), amount=0.35),
        dict(kind="glint", at=T.get("s19", 62.0) + 0.15, dur=0.30, center=[0.44, 0.38], size=0.08, color="#fff2c8"),
    ],
)
