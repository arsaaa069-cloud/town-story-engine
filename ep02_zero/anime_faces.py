"""Generate crisp minimal Roblox-anime 2D face PNGs for EP02 Zero.

Style target: clean SVG-like vector lines, no nose, no painterly noise,
bold black upper eyelashes with outer flicks, pure white sclera,
dark charcoal/black irises with crisp white catchlights.

Characters: sakuta, mai, kiki
Emotions:
  neutral, blush, happy_laugh, shock_blank, deadpan,
  smug_cat, panic, hurt, cool_tryhard
Each emotion also gets an `_open` mouth variant for lip-sync.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

# Render at 4x supersampling then downsample with LANCZOS for razor-sharp vector edges.
OUT_SIZE = 512
SS = 2
S = OUT_SIZE * SS  # 1024 internal canvas

CHARACTERS = ("sakuta", "mai", "kiki")
EMOTIONS = (
    "neutral",
    "blush",
    "happy_laugh",
    "shock_blank",
    "deadpan",
    "smug_cat",
    "panic",
    "hurt",
    "cool_tryhard",
)

# Color palette (clean RGB/RGBA)
INK = (18, 16, 20, 255)
WHITE = (255, 255, 255, 255)
IRIS_DARK = (26, 24, 30, 255)
IRIS_SOFT = (42, 38, 48, 255)
BROW_DARK = (28, 24, 28, 255)
MOUTH_PINK = (232, 138, 152, 255)
MOUTH_INNER = (184, 82, 98, 255)
BLUSH_RED = (224, 62, 74, 235)
BLUSH_WASH = (248, 118, 128, 92)
BLUSH_SOFT = (248, 148, 160, 72)

# Eye placement slightly lower on the head UV so bangs never cover pupils.
EYE_Y_MAP = {
    "sakuta": 0.56,
    "mai": 0.56,
    "kiki": 0.55,
}
EYE_DX_MAP = {
    "sakuta": 0.165,
    "mai": 0.175,
    "kiki": 0.172,
}


def _pt(x: float, y: float) -> tuple[float, float]:
    return (x * S, y * S)


def _cubic(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    steps: int = 24,
) -> list[tuple[float, float]]:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0]
        y = (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1]
        pts.append((x, y))
    return pts


def _stroke_curve(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    color: tuple[int, int, int, int],
    width: int,
) -> None:
    draw.line(pts, fill=color, width=width, joint="curve")
    r = max(1, width // 2)
    for p in (pts[0], pts[-1]):
        draw.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=color)


def _draw_blush_gradient(img: Image.Image, cy: float, strength: float = 1.0, hatches: bool = True) -> None:
    """Clean radial blush glow under eyes + crisp diagonal /// marks."""
    overlay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for side in (-1, 1):
        cx = (0.5 + side * 0.215) * S
        y0 = (cy + 0.088) * S
        rx = 0.095 * S
        ry = 0.044 * S
        for k in range(5, 0, -1):
            frac = k / 5.0
            a = int(38 * strength * (1.0 - frac * 0.65))
            d.ellipse(
                (cx - rx * frac, y0 - ry * frac, cx + rx * frac, y0 + ry * frac),
                fill=(248, 108, 118, a),
            )
        if hatches:
            # 3 crisp diagonal /// lines directly under the eyes
            w = int(0.011 * S)
            for j in (-1, 0, 1):
                hx = cx + j * (0.025 * S)
                hy = y0
                dx = 0.010 * S
                dy = 0.021 * S
                d.line((hx - dx, hy + dy, hx + dx, hy - dy), fill=(214, 48, 62, int(235 * strength)), width=w)
    img.alpha_composite(overlay)


def _draw_sakuta_eye(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    side: int,  # -1 left, +1 right
    half_open: float = 1.0,
    pupil_scale: float = 1.0,
    blank: bool = False,
) -> None:
    """Sakuta: half-lidded, horizontally elongated sleepy eyes with bold top lash."""
    w = 0.118 * S
    h = 0.068 * S * half_open
    x0 = cx * S
    y0 = cy * S

    # Sclera shape (flat top lid, gently curved bottom)
    top_l = (x0 - w, y0 - h * 0.18)
    top_r = (x0 + w, y0 - h * 0.18)
    bot_pts = _cubic(
        top_r,
        (x0 + w * 0.85, y0 + h * 1.05),
        (x0 - w * 0.85, y0 + h * 1.05),
        top_l,
        steps=20,
    )
    sclera = [top_l, top_r] + bot_pts[1:-1]
    draw.polygon(sclera, fill=WHITE)

    # Dark charcoal iris, half-clipped by upper lid
    if not blank:
        ir_x = w * 0.56 * pupil_scale
        ir_y = h * 0.88 * pupil_scale
        iy = y0 + h * 0.16
        # Draw iris inside a temp mask clipped by sclera
        bbox = (x0 - ir_x, iy - ir_y * 0.85, x0 + ir_x, iy + ir_y * 0.85)
        draw.ellipse(bbox, fill=IRIS_DARK)
        # Keep top lid flat over iris
        draw.rectangle((x0 - w * 1.2, y0 - h * 1.5, x0 + w * 1.2, y0 - h * 0.16), fill=(0, 0, 0, 0))
        # Crisp white catchlight (top-left inner corner)
        cl_r = max(3, int(0.014 * S * pupil_scale))
        cl_x = x0 - ir_x * 0.42
        cl_y = y0 + h * 0.06
        draw.ellipse((cl_x - cl_r, cl_y - cl_r, cl_x + cl_r, cl_y + cl_r), fill=WHITE)
        # Tiny secondary lower highlight
        cl2_r = max(2, int(0.006 * S * pupil_scale))
        draw.ellipse((x0 + ir_x * 0.35 - cl2_r, y0 + h * 0.46 - cl2_r, x0 + ir_x * 0.35 + cl2_r, y0 + h * 0.46 + cl2_r), fill=WHITE)

    # Subtle lower rim
    lower = _cubic(
        (x0 - w * 0.72, y0 + h * 0.78),
        (x0 - w * 0.25, y0 + h * 0.98),
        (x0 + w * 0.25, y0 + h * 0.98),
        (x0 + w * 0.72, y0 + h * 0.78),
        steps=16,
    )
    _stroke_curve(draw, lower, (40, 36, 44, 150), max(2, int(0.005 * S)))

    # Bold flat-ish upper lash with thin outer flick
    lash_out = x0 + side * (w * 1.18)
    lash_in = x0 - side * (w * 0.96)
    lash_pts = _cubic(
        (lash_in, y0 - h * 0.10),
        (x0 - side * w * 0.25, y0 - h * 0.32),
        (x0 + side * w * 0.45, y0 - h * 0.30),
        (lash_out, y0 - h * 0.20),
        steps=18,
    )
    _stroke_curve(draw, lash_pts, INK, int(0.020 * S))
    # Sharp outer tip
    tip = (lash_out + side * 0.014 * S, y0 - h * 0.36)
    draw.line((lash_out, y0 - h * 0.20, tip[0], tip[1]), fill=INK, width=int(0.010 * S))


def _draw_mai_eye(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    side: int,
    open_scale: float = 1.0,
    pupil_scale: float = 1.0,
    blank: bool = False,
) -> None:
    """Mai: larger open almond eyes with curved bold upper lash and sharp wing."""
    w = 0.122 * S
    h = 0.098 * S * open_scale
    x0 = cx * S
    y0 = cy * S

    top_pts = _cubic(
        (x0 - side * w * 0.95, y0 + h * 0.05),
        (x0 - side * w * 0.20, y0 - h * 0.72),
        (x0 + side * w * 0.55, y0 - h * 0.65),
        (x0 + side * w * 1.02, y0 - h * 0.05),
        steps=20,
    )
    bot_pts = _cubic(
        (x0 + side * w * 0.96, y0 + h * 0.10),
        (x0 + side * w * 0.45, y0 + h * 0.78),
        (x0 - side * w * 0.45, y0 + h * 0.76),
        (x0 - side * w * 0.92, y0 + h * 0.12),
        steps=20,
    )
    sclera = top_pts + bot_pts
    draw.polygon(sclera, fill=WHITE)

    if not blank:
        ir_x = w * 0.56 * pupil_scale
        ir_y = h * 0.72 * pupil_scale
        iy = y0 + h * 0.04
        draw.ellipse((x0 - ir_x, iy - ir_y, x0 + ir_x, iy + ir_y), fill=IRIS_DARK)
        # Soft glossy inner highlight
        cl_r = max(4, int(0.019 * S * pupil_scale))
        draw.ellipse(
            (x0 - ir_x * 0.36 - cl_r, iy - ir_y * 0.38 - cl_r, x0 - ir_x * 0.36 + cl_r, iy - ir_y * 0.38 + cl_r),
            fill=WHITE,
        )
        cl2_r = max(2, int(0.008 * S * pupil_scale))
        draw.ellipse(
            (x0 + ir_x * 0.38 - cl2_r, iy + ir_y * 0.36 - cl2_r, x0 + ir_x * 0.38 + cl2_r, iy + ir_y * 0.36 + cl2_r),
            fill=WHITE,
        )

    # Lower subtle rim
    _stroke_curve(draw, bot_pts[3:-3], (36, 32, 40, 175), max(2, int(0.006 * S)))

    # Bold curved upper lash
    _stroke_curve(draw, top_pts, INK, int(0.024 * S))
    # Cute sharp wing at outer corner
    ox, oy = top_pts[-1]
    wing = [
        (ox - side * 0.022 * S, oy - 0.006 * S),
        (ox + side * 0.036 * S, oy - 0.034 * S),
        (ox - side * 0.006 * S, oy + 0.018 * S),
    ]
    draw.polygon(wing, fill=INK)


def _draw_kiki_eye(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    side: int,
    open_scale: float = 1.0,
    pupil_scale: float = 1.0,
    blank: bool = False,
) -> None:
    """Kiki: rounder, wide-open cheerful naive anime eyes."""
    w = 0.112 * S
    h = 0.110 * S * open_scale
    x0 = cx * S
    y0 = cy * S

    draw.ellipse((x0 - w, y0 - h * 0.72, x0 + w, y0 + h * 0.72), fill=WHITE)
    if not blank:
        ir = w * 0.62 * pupil_scale
        iy = y0 + h * 0.02
        draw.ellipse((x0 - ir, iy - ir * 1.04, x0 + ir, iy + ir * 1.04), fill=IRIS_DARK)
        # Bright big catchlight + tiny lower sparkle
        cl_r = max(4, int(0.022 * S * pupil_scale))
        draw.ellipse((x0 - ir * 0.34 - cl_r, iy - ir * 0.38 - cl_r, x0 - ir * 0.34 + cl_r, iy - ir * 0.38 + cl_r), fill=WHITE)
        cl2_r = max(2, int(0.010 * S * pupil_scale))
        draw.ellipse((x0 + ir * 0.36 - cl2_r, iy + ir * 0.36 - cl2_r, x0 + ir * 0.36 + cl2_r, iy + ir * 0.36 + cl2_r), fill=WHITE)

    # Top thick round lash arc
    top_pts = _cubic(
        (x0 - w * 0.96, y0 - h * 0.12),
        (x0 - w * 0.45, y0 - h * 0.82),
        (x0 + w * 0.45, y0 - h * 0.82),
        (x0 + w * 0.96, y0 - h * 0.12),
        steps=20,
    )
    _stroke_curve(draw, top_pts, INK, int(0.021 * S))
    # Tiny lower arc
    bot_pts = _cubic(
        (x0 - w * 0.62, y0 + h * 0.62),
        (x0 - w * 0.20, y0 + h * 0.76),
        (x0 + w * 0.20, y0 + h * 0.76),
        (x0 + w * 0.62, y0 + h * 0.62),
        steps=14,
    )
    _stroke_curve(draw, bot_pts, (36, 32, 40, 150), max(2, int(0.005 * S)))


def _draw_happy_arc_eye(draw: ImageDraw.ImageDraw, cx: float, cy: float, side: int, flick: bool = True) -> None:
    """Closed joyful ^ ^ black arc eye with optional outer winged flick."""
    w = 0.108 * S
    h = 0.056 * S
    x0 = cx * S
    y0 = cy * S
    pts = _cubic(
        (x0 - w, y0 + h * 0.35),
        (x0 - w * 0.35, y0 - h * 0.95),
        (x0 + w * 0.35, y0 - h * 0.95),
        (x0 + w, y0 + h * 0.35),
        steps=20,
    )
    _stroke_curve(draw, pts, INK, int(0.024 * S))
    if flick:
        ox, oy = pts[-1] if side > 0 else pts[0]
        tip = (ox + side * 0.026 * S, oy - 0.018 * S)
        draw.line((ox, oy, tip[0], tip[1]), fill=INK, width=int(0.013 * S))


def _draw_brow(draw: ImageDraw.ImageDraw, cx: float, cy: float, side: int, style: str, char: str) -> None:
    x0 = cx * S
    y0 = cy * S
    bw = 0.068 * S if char == "sakuta" else 0.072 * S
    width = int(0.011 * S if char == "sakuta" else 0.010 * S)
    if style == "calm":
        pts = _cubic(
            (x0 - bw, y0 + 0.002 * S),
            (x0 - bw * 0.3, y0 - 0.008 * S),
            (x0 + bw * 0.3, y0 - 0.008 * S),
            (x0 + bw, y0 + 0.002 * S),
            steps=12,
        )
    elif style == "happy":
        pts = _cubic(
            (x0 - bw, y0 + 0.008 * S),
            (x0 - bw * 0.3, y0 - 0.020 * S),
            (x0 + bw * 0.3, y0 - 0.020 * S),
            (x0 + bw, y0 + 0.008 * S),
            steps=12,
        )
    elif style == "angry":
        pts = [
            (x0 - side * bw, y0 + 0.020 * S),
            (x0 + side * bw, y0 - 0.018 * S),
        ]
    elif style == "worried":
        pts = [
            (x0 - side * bw, y0 - 0.018 * S),
            (x0 + side * bw, y0 + 0.020 * S),
        ]
    else:  # flat / deadpan
        pts = [(x0 - bw, y0), (x0 + bw, y0)]
    _stroke_curve(draw, pts, BROW_DARK, width)


def _draw_mouth(draw: ImageDraw.ImageDraw, char: str, emotion: str, mouth_open: bool) -> None:
    mx = 0.50 * S
    my = 0.725 * S
    w = int(0.011 * S)

    if emotion == "happy_laugh" or (mouth_open and emotion in ("happy_laugh", "blush", "neutral") and char == "mai"):
        # Small open pink mouth with a tiny cute white fang on the side
        mw = 0.056 * S
        mh = 0.046 * S
        top_y = my - mh * 0.25
        bot_pts = _cubic(
            (mx + mw, top_y),
            (mx + mw * 0.85, top_y + mh * 1.15),
            (mx - mw * 0.85, top_y + mh * 1.15),
            (mx - mw, top_y),
            steps=18,
        )
        poly = [(mx - mw, top_y), (mx + mw, top_y)] + bot_pts[1:-1]
        draw.polygon(poly, fill=MOUTH_PINK)
        _stroke_curve(draw, poly + [poly[0]], INK, int(0.009 * S))
        # Tiny white fang on the right-inner edge
        fx = mx + mw * 0.42
        fang = [(fx - 0.011 * S, top_y + 2), (fx + 0.011 * S, top_y + 2), (fx, top_y + 0.020 * S)]
        draw.polygon(fang, fill=WHITE)
        return

    if emotion == "smug_cat":
        # Cat grin :3
        s = 0.040 * S
        left = _cubic((mx - s * 1.6, my - s * 0.1), (mx - s * 1.0, my + s * 0.65), (mx - s * 0.3, my + s * 0.55), (mx, my - s * 0.05), 14)
        right = _cubic((mx, my - s * 0.05), (mx + s * 0.3, my + s * 0.55), (mx + s * 1.0, my + s * 0.65), (mx + s * 1.6, my - s * 0.1), 14)
        _stroke_curve(draw, left, INK, w)
        _stroke_curve(draw, right, INK, w)
        return

    if emotion in ("shock_blank", "panic"):
        if mouth_open or emotion == "panic":
            rx = 0.036 * S
            ry = 0.042 * S
            draw.ellipse((mx - rx, my - ry * 0.6, mx + rx, my + ry * 0.9), fill=MOUTH_INNER, outline=INK, width=w)
        else:
            r = 0.018 * S
            draw.ellipse((mx - r, my - r, mx + r, my + r), fill=INK)
        return

    if mouth_open:
        rx = 0.038 * S if char == "sakuta" else 0.044 * S
        ry = 0.028 * S if char == "sakuta" else 0.034 * S
        draw.ellipse((mx - rx, my - ry * 0.5, mx + rx, my + ry * 1.1), fill=MOUTH_PINK, outline=INK, width=w)
        return

    if emotion == "hurt":
        pts = _cubic((mx - 0.040 * S, my + 0.014 * S), (mx - 0.015 * S, my - 0.010 * S), (mx + 0.015 * S, my - 0.010 * S), (mx + 0.040 * S, my + 0.014 * S), 14)
        _stroke_curve(draw, pts, INK, w)
        return

    if char == "sakuta":
        # Tiny minimalist horizontal dash
        hw = 0.024 * S if emotion == "neutral" else 0.032 * S
        draw.line((mx - hw, my, mx + hw, my), fill=INK, width=w)
    elif char == "mai":
        # Small calm subtle curved smile
        pts = _cubic(
            (mx - 0.040 * S, my - 0.002 * S),
            (mx - 0.014 * S, my + 0.014 * S),
            (mx + 0.014 * S, my + 0.014 * S),
            (mx + 0.040 * S, my - 0.002 * S),
            14,
        )
        _stroke_curve(draw, pts, INK, max(4, int(0.009 * S)))
    else:  # kiki
        pts = _cubic(
            (mx - 0.052 * S, my - 0.008 * S),
            (mx - 0.018 * S, my + 0.026 * S),
            (mx + 0.018 * S, my + 0.026 * S),
            (mx + 0.052 * S, my - 0.008 * S),
            16,
        )
        _stroke_curve(draw, pts, INK, w)


def render_face(char: str, emotion: str, mouth_open: bool = False) -> Image.Image:
    """Render a transparent RGBA 512x512 crisp vector anime face."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    ey = EYE_Y_MAP[char]
    dx = EYE_DX_MAP[char]
    brow_y = ey - (0.118 if char == "sakuta" else 0.132)

    # Blush layer (under eyes)
    if emotion == "blush":
        _draw_blush_gradient(img, ey, strength=1.0, hatches=True)
    elif emotion == "happy_laugh":
        _draw_blush_gradient(img, ey, strength=0.65, hatches=False)
    elif emotion == "panic":
        _draw_blush_gradient(img, ey, strength=0.55, hatches=True)

    # Re-create draw after alpha_composite
    draw = ImageDraw.Draw(img)

    # Eyes
    eye_fn: Callable = {
        "sakuta": _draw_sakuta_eye,
        "mai": _draw_mai_eye,
        "kiki": _draw_kiki_eye,
    }[char]

    for side in (-1, 1):
        cx = 0.5 + side * dx
        if emotion == "happy_laugh":
            _draw_happy_arc_eye(draw, cx, ey, side, flick=(char != "kiki"))
            _draw_brow(draw, cx, brow_y + 0.010, side, "happy", char)
        elif emotion == "deadpan":
            if char == "sakuta":
                _draw_sakuta_eye(draw, cx, ey, side, half_open=0.62, pupil_scale=0.88)
            else:
                eye_fn(draw, cx, ey, side, pupil_scale=0.85)
                # Flatten top lid for deadpan feel
                draw.rectangle((cx * S - 0.14 * S, ey * S - 0.14 * S, cx * S + 0.14 * S, ey * S - 0.025 * S), fill=(0, 0, 0, 0))
                draw.line((cx * S - 0.115 * S, ey * S - 0.025 * S, cx * S + 0.115 * S, ey * S - 0.025 * S), fill=INK, width=int(0.020 * S))
            _draw_brow(draw, cx, brow_y + 0.015, side, "flat", char)
        elif emotion == "shock_blank":
            eye_fn(draw, cx, ey, side, blank=True)
            _draw_brow(draw, cx, brow_y - 0.020, side, "worried", char)
        elif emotion == "panic":
            eye_fn(draw, cx, ey, side, pupil_scale=0.62)
            _draw_brow(draw, cx, brow_y - 0.015, side, "worried", char)
        elif emotion == "hurt":
            eye_fn(draw, cx, ey, side, pupil_scale=0.92)
            _draw_brow(draw, cx, brow_y, side, "worried", char)
        elif emotion == "cool_tryhard":
            eye_fn(draw, cx, ey, side, pupil_scale=0.95)
            _draw_brow(draw, cx, brow_y + 0.008, side, "angry", char)
        elif emotion == "smug_cat":
            eye_fn(draw, cx, ey, side, pupil_scale=0.95)
            _draw_brow(draw, cx, brow_y, side, "calm", char)
        else:  # neutral, blush
            eye_fn(draw, cx, ey, side)
            _draw_brow(draw, cx, brow_y, side, "calm", char)

    _draw_mouth(draw, char, emotion, mouth_open)
    return img.resize((OUT_SIZE, OUT_SIZE), Image.Resampling.LANCZOS)


def generate_all(out_root: Path | None = None) -> Path:
    root = out_root or (Path(__file__).resolve().parent / "faces")
    root.mkdir(parents=True, exist_ok=True)
    for char in CHARACTERS:
        cdir = root / char
        cdir.mkdir(parents=True, exist_ok=True)
        for emo in EMOTIONS:
            render_face(char, emo, mouth_open=False).save(cdir / f"{emo}.png")
            render_face(char, emo, mouth_open=True).save(cdir / f"{emo}_open.png")

    # Build contact sheet preview on warm skin tone for visual inspection
    cell = 160
    pad = 12
    header_h = 34
    cols = len(EMOTIONS)
    rows = len(CHARACTERS)
    sheet_w = pad + cols * (cell + pad)
    sheet_h = header_h + pad + rows * (cell + pad + 18)
    sheet = Image.new("RGB", (sheet_w, sheet_h), (28, 30, 36))
    sd = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
    except Exception:
        font = ImageFont.load_default()

    skin_colors = {
        "sakuta": (244, 212, 190),
        "mai": (250, 224, 208),
        "kiki": (248, 218, 198),
    }
    for ci, emo in enumerate(EMOTIONS):
        x = pad + ci * (cell + pad)
        sd.text((x + 4, 10), emo, fill=(235, 238, 245), font=font)

    for ri, char in enumerate(CHARACTERS):
        y = header_h + pad + ri * (cell + pad + 18)
        for ci, emo in enumerate(EMOTIONS):
            x = pad + ci * (cell + pad)
            bg = Image.new("RGBA", (cell, cell), (*skin_colors[char], 255))
            face = render_face(char, emo, mouth_open=False).resize((cell, cell), Image.Resampling.LANCZOS)
            bg.alpha_composite(face)
            sheet.paste(bg.convert("RGB"), (x, y))
            sd.text((x + 4, y + cell + 2), f"{char}", fill=(170, 178, 192), font=font)

    sheet_path = root / "faces_sheet.png"
    sheet.save(sheet_path)
    print(f"[ANIME_FACES] Generated {len(CHARACTERS) * len(EMOTIONS) * 2} PNGs + {sheet_path}")
    return sheet_path


if __name__ == "__main__":
    generate_all()
