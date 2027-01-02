"""Build EP02 Zero anime face PNGs directly on top of user-supplied base PNGs.

Base assets (1024x1024 RGBA):
  ep02_zero/assets/sakuta_base.png
  ep02_zero/assets/mai_base.png
  ep02_zero/assets/kiki_base.png

Steps:
1. Clean outer white background via flood-fill from image corners with soft
   anti-aliased fringe removal so eye sclera stay 100% opaque white.
2. Generate emotions and `_open` lip-sync variants directly on top of the
   base eyes/brows/mouth using matching bold black stroke widths.
3. Render `ep02_zero/previews/faces_sheet.png` on skin tone for VISUAL_SELF_CHECK.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
FACES_DIR = BASE_DIR / "faces"
PREVIEWS_DIR = BASE_DIR / "previews"

S = 1024
OUT_SIZE = 512

CHARACTERS = ("sakuta", "mai", "kiki")
EMOTIONS = (
    "neutral",
    "blush",
    "hurt",
    "smug",
    "smug_cat",
    "cool_tryhard",
    "shock_blank",
    "panic",
    "happy_laugh",
)

INK = (16, 14, 18, 255)
WHITE = (255, 255, 255, 255)
MOUTH_PINK = (232, 118, 134, 255)
MOUTH_DARK = (176, 62, 78, 255)
SWEAT_BLUE = (118, 198, 255, 235)
SWEAT_LIGHT = (212, 242, 255, 245)


def _cubic(p0, p1, p2, p3, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0]
        y = (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1]
        pts.append((x, y))
    return pts


def _stroke(draw: ImageDraw.ImageDraw, pts, color=INK, width=14):
    draw.line(pts, fill=color, width=width, joint="curve")
    r = max(1, width // 2)
    for p in (pts[0], pts[-1]):
        draw.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=color)


def clean_base_alpha(img: Image.Image) -> Image.Image:
    """Remove outer white background via corner flood-fill with soft anti-aliasing.

    Preserves 100% opaque white sclera inside the eyes.
    """
    rgba = np.array(img.convert("RGBA"), dtype=np.uint8)
    h, w = rgba.shape[:2]
    r = rgba[:, :, 0].astype(np.int16)
    g = rgba[:, :, 1].astype(np.int16)
    b = rgba[:, :, 2].astype(np.int16)
    a = rgba[:, :, 3].astype(np.int16)

    # Background candidate: already transparent OR bright near-white
    lum = (r + g + b) // 3
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    is_bg_cand = (a < 16) | ((lum >= 242) & (sat <= 18))

    visited = np.zeros((h, w), dtype=bool)
    q = deque()
    for sx, sy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if is_bg_cand[sy, sx] and not visited[sy, sx]:
            visited[sy, sx] = True
            q.append((sx, sy))

    while q:
        x, y = q.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((nx, ny))

    # Zero alpha on connected outer background
    out = rgba.copy()
    out[visited, 3] = 0

    # Soft anti-alias: 1px halo cleanup around outer background edge for bright fringe pixels
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        shifted = np.zeros_like(visited)
        sy0 = max(0, -dy)
        sy1 = h - max(0, dy)
        sx0 = max(0, -dx)
        sx1 = w - max(0, dx)
        shifted[sy0 + dy:sy1 + dy, sx0 + dx:sx1 + dx] = visited[sy0:sy1, sx0:sx1]
        fringe = shifted & (~visited) & (lum >= 200) & (sat <= 24) & (out[:, :, 3] > 0)
        # Scale alpha smoothly by darkness so black eyelashes stay crisp without white halo
        darkness = np.clip((255.0 - lum[fringe].astype(np.float32)) / 55.0, 0.0, 1.0)
        out[fringe, 3] = (out[fringe, 3].astype(np.float32) * darkness).astype(np.uint8)

    return Image.fromarray(out, mode="RGBA")


def detect_bands(img: Image.Image) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]]:
    """Return (brow_band, eye_band, mouth_band) as (y0, y1) tuples."""
    arr = np.array(img)
    dark = (arr[:, :, 0] < 120) & (arr[:, :, 1] < 120) & (arr[:, :, 2] < 120) & (arr[:, :, 3] > 20)
    rows = np.where(dark.any(axis=1))[0]
    bands = []
    s = int(rows[0])
    p = int(rows[0])
    for r in rows[1:]:
        ri = int(r)
        if ri - p > 15:
            bands.append((s, p))
            s = ri
        p = ri
    bands.append((s, p))
    if len(bands) >= 3:
        return bands[0], bands[1], bands[-1]
    return (350, 395), (430, 580), (690, 725)


def erase_band(img: Image.Image, y0: int, y1: int, x0: int = 0, x1: int = S) -> Image.Image:
    out = np.array(img).copy()
    out[max(0, y0):min(S, y1), max(0, x0):min(S, x1), 3] = 0
    return Image.fromarray(out, mode="RGBA")


def _draw_blush(img: Image.Image, eye_y1: int, hatches: bool = True, strength: float = 1.0) -> Image.Image:
    out = img.copy()
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for side in (-1, 1):
        cx = int(512 + side * 228)
        cy = int(eye_y1 + 48)
        rx, ry = 104, 46
        for k in range(6, 0, -1):
            frac = k / 6.0
            alpha = int(42 * strength * (1.0 - frac * 0.62))
            d.ellipse((cx - rx * frac, cy - ry * frac, cx + rx * frac, cy + ry * frac), fill=(248, 108, 122, alpha))
        if hatches:
            for j in (-1, 0, 1):
                hx = cx + j * 28
                d.line((hx - 12, cy + 22, hx + 12, cy - 22), fill=(216, 48, 66, int(235 * strength)), width=11)
    out.alpha_composite(ov)
    return out


def _draw_wet_highlights(img: Image.Image, eye_y1: int) -> Image.Image:
    out = img.copy()
    d = ImageDraw.Draw(out)
    for side in (-1, 1):
        cx = 512 + side * 195
        cy = eye_y1 - 24
        d.ellipse((cx - 26, cy - 10, cx + 26, cy + 10), fill=(255, 255, 255, 235))
        d.ellipse((cx - side * 52 - 12, cy + 10 - 12, cx - side * 52 + 12, cy + 10 + 12), fill=(235, 246, 255, 230))
    return out


def _draw_sparkle(img: Image.Image, x: int, y: int, r: int = 34) -> Image.Image:
    out = img.copy()
    d = ImageDraw.Draw(out)
    pts = [
        (x, y - r), (x + r * 0.24, y - r * 0.24),
        (x + r, y), (x + r * 0.24, y + r * 0.24),
        (x, y + r), (x - r * 0.24, y + r * 0.24),
        (x - r, y), (x - r * 0.24, y - r * 0.24),
    ]
    d.polygon(pts, fill=(255, 248, 195, 255), outline=INK)
    return out


def _draw_sweat_drop(img: Image.Image, x: int, y: int) -> Image.Image:
    out = img.copy()
    d = ImageDraw.Draw(out)
    pts = _cubic((x, y - 62), (x + 36, y - 4), (x + 34, y + 48), (x, y + 52), 18)
    pts += _cubic((x, y + 52), (x - 34, y + 48), (x - 36, y - 4), (x, y - 62), 18)
    d.polygon(pts, fill=SWEAT_BLUE, outline=INK)
    _stroke(d, pts, INK, 9)
    d.ellipse((x - 12, y - 6, x + 2, y + 18), fill=SWEAT_LIGHT)
    return out


def _draw_brows(img: Image.Image, brow_cy: int, style: str) -> Image.Image:
    out = img.copy()
    d = ImageDraw.Draw(out)
    for side in (-1, 1):
        cx = 512 + side * 205
        bw = 96
        if style == "hurt":
            pts = [(cx - side * bw, brow_cy - 18), (cx + side * bw, brow_cy + 24)]
        elif style == "cool":
            pts = [(cx - side * bw, brow_cy + 26), (cx + side * bw, brow_cy - 20)]
        elif style == "happy":
            pts = _cubic((cx - bw, brow_cy + 14), (cx - bw * 0.3, brow_cy - 22), (cx + bw * 0.3, brow_cy - 22), (cx + bw, brow_cy + 14), 16)
        elif style == "shock":
            pts = _cubic((cx - bw * 0.9, brow_cy - 24), (cx - bw * 0.2, brow_cy - 44), (cx + bw * 0.2, brow_cy - 44), (cx + bw * 0.9, brow_cy - 24), 16)
        else:  # smug
            pts = [(cx - side * bw, brow_cy + 10), (cx + side * bw, brow_cy - 8)]
        _stroke(d, pts, INK, 11)
    return out


def _draw_mouth_custom(img: Image.Image, my: int, style: str, char: str) -> Image.Image:
    out = img.copy()
    d = ImageDraw.Draw(out)
    mx = 512
    if style == "open":
        rx, ry = 36, 44
        d.ellipse((mx - rx, my - ry * 0.55, mx + rx, my + ry * 0.95), fill=MOUTH_DARK, outline=INK, width=10)
        d.pieslice((mx - rx + 8, my + 4, mx + rx - 8, my + ry * 0.95 - 4), 0, 180, fill=MOUTH_PINK)
    elif style == "hurt":
        pts = _cubic((mx - 48, my + 16), (mx - 18, my - 14), (mx + 18, my - 14), (mx + 48, my + 16), 16)
        _stroke(d, pts, INK, 11)
    elif style == "smug":
        pts = _cubic((mx - 44, my + 2), (mx - 8, my + 16), (mx + 26, my + 14), (mx + 56, my - 18), 16)
        _stroke(d, pts, INK, 11)
    elif style == "smug_cat":
        s = 38
        left = _cubic((mx - s * 1.5, my - 4), (mx - s * 0.9, my + s * 0.65), (mx - s * 0.25, my + s * 0.55), (mx, my - 2), 14)
        right = _cubic((mx, my - 2), (mx + s * 0.25, my + s * 0.55), (mx + s * 0.9, my + s * 0.65), (mx + s * 1.5, my - 4), 14)
        _stroke(d, left, INK, 11)
        _stroke(d, right, INK, 11)
    elif style == "cool":
        pts = _cubic((mx - 42, my + 4), (mx - 10, my + 8), (mx + 24, my + 2), (mx + 52, my - 16), 16)
        _stroke(d, pts, INK, 11)
    elif style == "shock":
        rx, ry = 42, 54
        d.ellipse((mx - rx, my - ry * 0.6, mx + rx, my + ry * 0.95), fill=MOUTH_DARK, outline=INK, width=11)
    elif style == "panic":
        pts = [
            (mx - 54, my + 6), (mx - 36, my - 18), (mx - 18, my + 14),
            (mx, my - 22), (mx + 18, my + 14), (mx + 36, my - 18), (mx + 54, my + 6),
            (mx + 36, my + 34), (mx - 36, my + 34), (mx - 54, my + 6),
        ]
        d.polygon(pts, fill=MOUTH_DARK, outline=INK)
        _stroke(d, pts, INK, 9)
    elif style == "happy_laugh":
        mw, mh = 58, 52
        top_y = my - 18
        bot_pts = _cubic((mx + mw, top_y), (mx + mw * 0.85, top_y + mh * 1.25), (mx - mw * 0.85, top_y + mh * 1.25), (mx - mw, top_y), 18)
        poly = [(mx - mw, top_y), (mx + mw, top_y)] + bot_pts[1:-1]
        d.polygon(poly, fill=MOUTH_PINK)
        _stroke(d, poly + [poly[0]], INK, 11)
        if char == "mai":
            fx = mx + mw * 0.40
            d.polygon([(fx - 12, top_y + 3), (fx + 12, top_y + 3), (fx, top_y + 24)], fill=WHITE)
    return out


def _draw_comic_eyes(img: Image.Image, eye_cy: int, mode: str, char: str) -> Image.Image:
    out = img.copy()
    d = ImageDraw.Draw(out)
    for side in (-1, 1):
        cx = 512 + side * 196
        if mode == "shock_blank":
            rx, ry = 98, 68
            d.ellipse((cx - rx, eye_cy - ry, cx + rx, eye_cy + ry), fill=WHITE, outline=INK, width=16)
        elif mode == "panic":
            rx, ry = 98, 68
            d.ellipse((cx - rx, eye_cy - ry, cx + rx, eye_cy + ry), fill=WHITE, outline=INK, width=16)
            pr = 12
            d.ellipse((cx - pr, eye_cy - pr, cx + pr, eye_cy + pr), fill=INK)
        elif mode == "happy_laugh":
            w, h = 104, 54
            pts = _cubic((cx - w, eye_cy + h * 0.35), (cx - w * 0.35, eye_cy - h * 0.95), (cx + w * 0.35, eye_cy - h * 0.95), (cx + w, eye_cy + h * 0.35), 20)
            _stroke(d, pts, INK, 22)
            ox, oy = pts[-1] if side > 0 else pts[0]
            d.line((ox, oy, ox + side * 34, oy - 22), fill=INK, width=13)
    return out


def build_variant(base: Image.Image, bands, char: str, emotion: str, mouth_open: bool) -> Image.Image:
    (b0, b1), (e0, e1), (m0, m1) = bands
    brow_cy = (b0 + b1) // 2
    eye_cy = (e0 + e1) // 2
    mouth_cy = (m0 + m1) // 2

    img = base.copy()

    if emotion == "neutral":
        if mouth_open:
            img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
            img = _draw_mouth_custom(img, mouth_cy, "open", char)
    elif emotion == "blush":
        img = _draw_blush(img, e1, hatches=True, strength=1.0)
        if mouth_open:
            img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
            img = _draw_mouth_custom(img, mouth_cy, "open", char)
    elif emotion == "hurt":
        img = erase_band(img, b0 - 15, b1 + 15)
        img = _draw_brows(img, brow_cy, "hurt")
        img = _draw_wet_highlights(img, e1)
        img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
        img = _draw_mouth_custom(img, mouth_cy, "open" if mouth_open else "hurt", char)
    elif emotion in ("smug", "smug_cat"):
        img = erase_band(img, b0 - 15, b1 + 15)
        img = _draw_brows(img, brow_cy + 8, "smug")
        img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
        img = _draw_mouth_custom(img, mouth_cy, "open" if mouth_open else emotion, char)
    elif emotion == "cool_tryhard":
        img = erase_band(img, b0 - 15, b1 + 15)
        img = _draw_brows(img, brow_cy + 6, "cool")
        img = _draw_sparkle(img, 790, e0 - 8, 36)
        img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
        img = _draw_mouth_custom(img, mouth_cy, "open" if mouth_open else "cool", char)
    elif emotion == "shock_blank":
        img = erase_band(img, b0 - 18, e1 + 22)
        img = _draw_brows(img, brow_cy, "shock")
        img = _draw_comic_eyes(img, eye_cy, "shock_blank", char)
        img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
        img = _draw_mouth_custom(img, mouth_cy, "shock", char)
    elif emotion == "panic":
        img = erase_band(img, b0 - 18, e1 + 22)
        img = _draw_brows(img, brow_cy, "hurt")
        img = _draw_comic_eyes(img, eye_cy, "panic", char)
        img = _draw_sweat_drop(img, 835, e0 - 30)
        img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
        img = _draw_mouth_custom(img, mouth_cy, "panic", char)
    elif emotion == "happy_laugh":
        img = erase_band(img, b0 - 18, e1 + 22)
        img = _draw_blush(img, e1, hatches=False, strength=0.7)
        img = _draw_brows(img, brow_cy, "happy")
        img = _draw_comic_eyes(img, eye_cy, "happy_laugh", char)
        img = erase_band(img, m0 - 16, m1 + 22, 360, 664)
        img = _draw_mouth_custom(img, mouth_cy, "happy_laugh", char)

    return img.resize((OUT_SIZE, OUT_SIZE), Image.Resampling.LANCZOS)


def generate_all() -> Path:
    FACES_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)

    rendered: dict[tuple[str, str], Image.Image] = {}
    for char in CHARACTERS:
        raw = Image.open(ASSETS_DIR / f"{char}_base.png")
        base = clean_base_alpha(raw)
        bands = detect_bands(base)
        cdir = FACES_DIR / char
        cdir.mkdir(parents=True, exist_ok=True)
        base.resize((OUT_SIZE, OUT_SIZE), Image.Resampling.LANCZOS).save(cdir / "neutral_closed.png")
        for emo in EMOTIONS:
            closed_im = build_variant(base, bands, char, emo, mouth_open=False)
            open_im = build_variant(base, bands, char, emo, mouth_open=True)
            closed_im.save(cdir / f"{emo}.png")
            open_im.save(cdir / f"{emo}_open.png")
            rendered[(char, emo)] = closed_im

    # Contact sheet preview on warm skin tone
    cell = 160
    pad = 12
    header_h = 34
    cols = len(EMOTIONS)
    rows = len(CHARACTERS)
    sheet = Image.new("RGB", (pad + cols * (cell + pad), header_h + pad + rows * (cell + pad + 18)), (26, 28, 34))
    sd = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
    except Exception:
        font = ImageFont.load_default()

    skin = {"sakuta": (244, 212, 190), "mai": (250, 224, 208), "kiki": (248, 218, 198)}
    for ci, emo in enumerate(EMOTIONS):
        sd.text((pad + ci * (cell + pad) + 4, 10), emo, fill=(238, 240, 246), font=font)
    for ri, char in enumerate(CHARACTERS):
        y = header_h + pad + ri * (cell + pad + 18)
        for ci, emo in enumerate(EMOTIONS):
            x = pad + ci * (cell + pad)
            bg = Image.new("RGBA", (cell, cell), (*skin[char], 255))
            bg.alpha_composite(rendered[(char, emo)].resize((cell, cell), Image.Resampling.LANCZOS))
            sheet.paste(bg.convert("RGB"), (x, y))
            sd.text((x + 4, y + cell + 2), char, fill=(170, 178, 192), font=font)

    out_sheet = PREVIEWS_DIR / "faces_sheet.png"
    sheet.save(out_sheet)
    print(f"[ANIME_FACES] Built {len(CHARACTERS) * len(EMOTIONS) * 2} PNGs -> {FACES_DIR}")
    print(f"[ANIME_FACES] Saved {out_sheet}")
    return out_sheet


if __name__ == "__main__":
    generate_all()
