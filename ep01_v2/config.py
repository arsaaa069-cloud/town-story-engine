"""Central configuration for EP01 'Food on a Rope' (Google Colab v2 + Blender 4.2 EEVEE Next)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Paths (Google Drive defaults; overridable via env vars)
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
LOCKED_PRESET_PATH = REPO_ROOT / "presets" / "cast_style_v1_locked.json"
LOCKED_PRESET: dict[str, Any] = json.loads(LOCKED_PRESET_PATH.read_text(encoding="utf-8"))
SCRIPT_PATH = REPO_ROOT / "docs" / "EP01_SCRIPT.md"
STYLE_GUIDE_PATH = REPO_ROOT / "docs" / "STYLE_GUIDE.md"
FONT_DIR = REPO_ROOT / "assets" / "fonts"
FONT_BLACK_PATH = FONT_DIR / "Montserrat-Black.ttf"
FONT_PATH = FONT_BLACK_PATH if FONT_BLACK_PATH.is_file() else (FONT_DIR / "Montserrat-900.ttf")

ASSET_ROOT = Path(
    os.environ.get(
        "EP01_ASSET_ROOT",
        "/content/drive/MyDrive/town_pack_v1_starter/town_pack_v1",
    )
)
WORK_ROOT = Path(
    os.environ.get(
        "EP01_WORK_ROOT",
        "/content/drive/MyDrive/ep01_food_on_a_rope",
    )
)
AUDIO_REFS_ROOT = Path(
    os.environ.get(
        "EP01_AUDIO_REFS_ROOT",
        str(ASSET_ROOT / "audio_refs"),
    )
)

# Checkpoints stored under WORK_ROOT on Google Drive
MANIFEST_PATH = WORK_ROOT / "asset_manifest.json"
FACES_DIR = WORK_ROOT / "faces"
TEXTURES_DIR = WORK_ROOT / "textures"
CARDS_DIR = WORK_ROOT / "cards"
AUDIO_DIR = WORK_ROOT / "audio"
SHOTS_PATH = WORK_ROOT / "shots.json"
WORD_ACTION_PATH = WORK_ROOT / "word_to_action.json"
TIMINGS_PATH = WORK_ROOT / "timings.json"
GATES_DIR = WORK_ROOT / "gates"
SEGS_DIR = WORK_ROOT / "segs"
FINAL_MP4 = WORK_ROOT / "ep01_food_on_a_rope_final.mp4"

# Selective segment re-render filter, e.g. "S03,S07,S14" (empty = all)
RENDER_ONLY_SEGS = [
    s.strip()
    for s in os.environ.get("RENDER_ONLY_SEGS", "").split(",")
    if s.strip()
]

# ---------------------------------------------------------------------------
# Render standard — strictly Blender 4.2 API (EEVEE Next)
# ---------------------------------------------------------------------------
_RC = LOCKED_PRESET["render_color"]
BLENDER_ENGINE = str(_RC["engine"])
RES_X = int(_RC["res_x"])
RES_Y = int(_RC["res_y"])
FPS = int(_RC["fps"])
SAMPLES = int(_RC["samples"])
VIEW_TRANSFORM = str(_RC["view_transform"])
VIEW_LOOK = str(_RC["look_fallback"])

# Compositor glare (eevee.use_bloom was removed in Blender 4.2)
GLARE_TYPE = str(_RC["compositor"]["glare_type"])
GLARE_THRESHOLD = 0.95
GLARE_MIX = -0.45
GLARE_SIZE = int(_RC["compositor"]["glare_size"])

# ---------------------------------------------------------------------------
# Asset registry (discovered recursively via Path.rglob — no flat hardcoding)
# ---------------------------------------------------------------------------
REQUIRED_ASSETS: dict[str, dict[str, str]] = {
    "bedroom": {"filename": "bedroom_clean.glb", "category": "location"},
    "hallway": {"filename": "hallway_clean.glb", "category": "location"},
    "kitchen": {"filename": "kitchen_clean.glb", "category": "location"},
    "backpack": {"filename": "backpack.glb", "category": "prop"},
    "ramen": {"filename": "ramen.glb", "category": "prop"},
    "bento_box": {"filename": "bento_box_clean.glb", "category": "prop"},
    "hero_hair": {"filename": "hero_hair.glb", "category": "hair"},
    "girl_hair": {"filename": "girl_hair.glb", "category": "hair"},
}

OPTIONAL_ASSETS: dict[str, dict[str, str]] = {
    "hero_face": {
        "filename": "hero_face.png",
        "category": "face",
        "fallback": "faces_gen_hero",
    },
    "girl_face": {
        "filename": "girl_face.png",
        "category": "face",
        "fallback": "faces_gen_girl",
    },
    "hero_shirt": {
        "filename": "hero_shirt.png",
        "category": "clothing",
        "fallback": "procedural_hero_hoodie.png",
    },
    "girl_shirt": {
        "filename": "girl_shirt.png",
        "category": "clothing",
        "fallback": "procedural_girl_outfit.png",
    },
    "cake": {
        "filename": "cake-opt.glb",
        "category": "prop",
        "fallback": "procedural_cake_box_with_ribbon",
    },
    "voice_hero": {
        "filename": "voice_hero.wav",
        "category": "audio_ref",
        "fallback": "edge_tts_male",
    },
    "voice_girl_sassy": {
        "filename": "voice_girl_sassy.wav",
        "category": "audio_ref",
        "fallback": "edge_tts_female",
    },
    "voice_girl_soft": {
        "filename": "voice_girl_soft.wav",
        "category": "audio_ref",
        "fallback": "voice_girl_sassy / Ref_GIRL*",
    },
    "bgm_act1": {
        "filename": "bgm_act1.mp3",
        "category": "audio_ref",
        "fallback": "ambient_rain_bed",
    },
    "bgm_finale": {
        "filename": "bgm_finale.mp3",
        "category": "audio_ref",
        "fallback": "procedural_piano",
    },
}

# Authentic classic Roblox R6 geometry & rig (rounded 517-vert head + real beveled limbs)
R6_BASE_AVATAR_JSON = REPO_ROOT / "assets" / "avatars_classic" / "ben" / "avatar.json"

# ---------------------------------------------------------------------------
# Character scale normalization (in meters, matching 0.28-normalized .glb rooms)
# ~14.7% height gap matching @tsumazi ref (girl's head reaches hero's chin/shoulder)
# ---------------------------------------------------------------------------
_CH = LOCKED_PRESET["characters"]
_HT = LOCKED_PRESET["hair_tuning"]
_FT = LOCKED_PRESET["face_uv_tuning"]

HERO_TARGET_HEIGHT_M = float(_CH["hero"]["target_height_m"])
GIRL_TARGET_HEIGHT_M = float(_CH["girl"]["target_height_m"])
FACEPLATE_OFFSET_M = 0.002  # flush in front of R6 head, visible_shadow = False

# Locked defaults loaded from presets/cast_style_v1_locked.json (env vars still supported for experiments)
HAIR_TUNING: dict[str, dict[str, Any]] = {
    "hero": {
        "offset_x": float(os.environ.get("HERO_HAIR_OFFSET_X", str(_HT["hero"]["offset_x"]))),
        "offset_y": float(os.environ.get("HERO_HAIR_OFFSET_Y", str(_HT["hero"]["offset_y"]))),
        "offset_z": float(os.environ.get("HERO_HAIR_OFFSET_Z", str(_HT["hero"]["offset_z"]))),
        "rot_z_deg": float(os.environ.get("HERO_HAIR_ROT_Z", str(_HT["hero"]["rot_z_deg"]))),
        "scale": float(os.environ.get("HERO_HAIR_SCALE", str(_HT["hero"]["scale"]))),
        "width_mult": float(os.environ.get("HERO_HAIR_WIDTH_MULT", str(_HT["hero"]["width_mult"]))),
        "scale_mode": os.environ.get("HERO_HAIR_SCALE_MODE", str(_HT["hero"]["scale_mode"])),
    },
    "girl": {
        "offset_x": float(os.environ.get("GIRL_HAIR_OFFSET_X", str(_HT["girl"]["offset_x"]))),
        "offset_y": float(os.environ.get("GIRL_HAIR_OFFSET_Y", str(_HT["girl"]["offset_y"]))),
        "offset_z": float(os.environ.get("GIRL_HAIR_OFFSET_Z", str(_HT["girl"]["offset_z"]))),
        "rot_z_deg": float(os.environ.get("GIRL_HAIR_ROT_Z", str(_HT["girl"]["rot_z_deg"]))),
        "scale": float(os.environ.get("GIRL_HAIR_SCALE", str(_HT["girl"]["scale"]))),
        "width_mult": float(os.environ.get("GIRL_HAIR_WIDTH_MULT", str(_HT["girl"]["width_mult"]))),
        "scale_mode": os.environ.get("GIRL_HAIR_SCALE_MODE", str(_HT["girl"]["scale_mode"])),
        "auto_orient": os.environ.get("GIRL_HAIR_AUTO_ORIENT", "1" if _HT["girl"]["auto_orient"] else "0").strip().lower() in ("1", "true", "yes", "on"),
    },
}

# UV zoom/vertical shift for custom Drive transparent PNG faces (crops ~20-30% empty margins)
FACE_UV_TUNING: dict[str, dict[str, float]] = {
    "hero": {
        "zoom": float(os.environ.get("HERO_FACE_ZOOM", str(_FT["hero"]["zoom"]))),
        "shift_down": float(os.environ.get("HERO_FACE_SHIFT_DOWN", str(_FT["hero"]["shift_down"]))),
    },
    "girl": {
        "zoom": float(os.environ.get("GIRL_FACE_ZOOM", str(_FT["girl"]["zoom"]))),
        "shift_down": float(os.environ.get("GIRL_FACE_SHIFT_DOWN", str(_FT["girl"]["shift_down"]))),
    },
}

# Quick manual offsets for Gate 2 apron & hand prop rigid bone attachment
PROP_TUNING: dict[str, dict[str, float]] = {
    "apron": {
        "offset_x": float(os.environ.get("APRON_OFFSET_X", "0.0")),
        "offset_y": float(os.environ.get("APRON_OFFSET_Y", "0.0")),
        "offset_z": float(os.environ.get("APRON_OFFSET_Z", "-0.02")),
        "rot_z_deg": float(os.environ.get("APRON_ROT_Z", "0.0")),
        "depth_scale": float(os.environ.get("APRON_DEPTH_SCALE", "0.38")),
        "scale": float(os.environ.get("APRON_SCALE", "0.86")),
    },
    "ramen": {
        "offset_x": float(os.environ.get("RAMEN_OFFSET_X", "0.0")),
        "offset_y": float(os.environ.get("RAMEN_OFFSET_Y", "0.0")),
        "offset_z": float(os.environ.get("RAMEN_OFFSET_Z", "0.0")),
        "scale": float(os.environ.get("RAMEN_SCALE", "1.0")),
    },
    "cake": {
        "offset_x": float(os.environ.get("CAKE_OFFSET_X", "0.0")),
        "offset_y": float(os.environ.get("CAKE_OFFSET_Y", "0.0")),
        "offset_z": float(os.environ.get("CAKE_OFFSET_Z", "0.0")),
        "scale": float(os.environ.get("CAKE_SCALE", "1.0")),
    },
    "grocery_bag": {
        "offset_x": float(os.environ.get("BAG_OFFSET_X", "0.0")),
        "offset_y": float(os.environ.get("BAG_OFFSET_Y", "0.0")),
        "offset_z": float(os.environ.get("BAG_OFFSET_Z", "0.0")),
        "scale": float(os.environ.get("BAG_SCALE", "1.0")),
    },
}

# YouTube Shorts Safe Zone for all 2D cards (clears right buttons & ~63% Y subtitles)
CARD_SAFE_X_RANGE = (0.10, 0.82)  # 108px .. 885px on 1080w
CARD_SAFE_Y_RANGE = (0.15, 0.52)  # 288px .. 998px on 1920h

# ---------------------------------------------------------------------------
# TTS voices (Colab default: F5-TTS voice cloning + faster-whisper alignment;
# fallback: edge-tts when TTS_ENGINE="edge" or F5-TTS unavailable).
# [NARRATOR] and [HERO] MUST share the exact same male voice (same person).
# ---------------------------------------------------------------------------
TTS_ENGINE = os.environ.get("TTS_ENGINE", "f5").strip().lower()  # "f5" or "edge"
GIRL_SASSY_TRIM_START = float(os.environ.get("GIRL_SASSY_TRIM_START", "0.5"))
BGM_TRIM_START_SEC = 3.0   # Trim first 00:03 noise from bgm_finale.mp3
BGM_DUCK_DB = -20.0        # Duck background music under speech to -20 dB
GIRL_SOFT_PHRASE = "my shift only gives me one free staff meal a day"

VOICE_HERO_MALE = os.environ.get("EP01_VOICE_HERO", "en-US-AndrewNeural")
VOICE_GIRL_FEMALE = os.environ.get("EP01_VOICE_GIRL", "en-US-AvaNeural")

VOICE_MAP: dict[str, str] = {
    "NARRATOR": VOICE_HERO_MALE,
    "HERO": VOICE_HERO_MALE,
    "GIRL": VOICE_GIRL_FEMALE,
}

# Subtitle colors (ASS &HBBGGRR& format — matched to @tsumazi refs)
SUBTITLE_COLORS_ASS: dict[str, str] = {
    "NARRATOR": "&H00FFFFFF&",  # white (SKY, TO, SHE)
    "GIRL": "&H00C69BFF&",      # cute soft pink (#FF9BC6 — ME)
    "HERO": "&H00FFE38F&",      # cool light blue (#8FE3FF)
    "ACCENT": "&H007BFF64&",    # bright mint/lime green (#64FF7B — PROUD)
}
SUBTITLE_Y_PCT = 0.65  # below mouth/chin even on close-ups, above Shorts/Reels bottom UI
WATERMARK_TEXT = os.environ.get("EP01_WATERMARK", "@townstory")
WATERMARK_Y_PCT = 0.70

# Key words highlighted in yellow
ACCENT_WORDS = {
    "eighty", "grandma", "broke", "forty", "ghost", "savage",
    "sixty", "alive", "finals", "paycheck", "cake", "apron",
    "fridge", "noodles", "meal", "turn", "cold", "six", "lunch",
    "saved", "worst",
}

# Face presets required at Gate 2
FACE_PRESETS = ("neutral", "happy", "shock", "smug", "sad", "blush")
