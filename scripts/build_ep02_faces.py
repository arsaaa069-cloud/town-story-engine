#!/usr/bin/env python3
"""Generate ep02_hear_truth 2D face expression decals and closed-eye blink decals.

Outputs (1024x1024 RGBA):
  assets/faces_ep02/ren/
    - tired_calm.png  (exact copy of assets/ren_face_tired_116423348407797.png)
    - smirk.png       (tired eyes + subtle wry smirk)
    - smile.png       (softened calm eyes + gentle sincere smile)
    - blink.png       (closed lashes over calm mouth)
  assets/faces_ep02/hana/
    - irritated.png   (tsundere furrowed brows, warm amber eyes, sharp pout/frown)
    - blush.png       (heavy rosy blush + /// lines, shy sparkling amber eyes, small wobbly mouth)
    - sad_down.png    (downcast warm amber eyes, gentle worried brows, quiet mouth)
    - shock.png       (wide-open startled eyes, tiny pupils, surprised O mouth)
    - blink.png       (closed espresso eyelashes + soft blush option)
    - neutral.png     (soft default anime face matching approved Hana aesthetic)
"""

from __future__ import annotations

import os
import shutil
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
OUT_REN = os.path.join(ASSETS, "faces_ep02", "ren")
OUT_HANA = os.path.join(ASSETS, "faces_ep02", "hana")
REN_SRC = os.path.join(ASSETS, "ren_face_tired_116423348407797.png")

SIZE = 1024


def _clear_mouth_band(im: Image.Image) -> Image.Image:
    """Erase the mouth region from Ren's base tired decal without touching eyes."""
    out = im.copy()
    px = out.load()
    for y in range(700, 900):
        for x in range(360, 665):
            r, g, b, a = px[x, y]
            if a > 0:
                px[x, y] = (0, 0, 0, 0)
    return out


def _clear_eyes_band(im: Image.Image) -> Image.Image:
    """Erase Ren's eye region so we can draw clean closed-eye blink lashes."""
    out = im.copy()
    px = out.load()
    for y in range(470, 660):
        for x in range(100, 924):
            r, g, b, a = px[x, y]
            if a > 0:
                px[x, y] = (0, 0, 0, 0)
    return out


def build_ren_faces() -> None:
    os.makedirs(OUT_REN, exist_ok=True)
    if not os.path.isfile(REN_SRC):
        raise FileNotFoundError(f"Missing approved Ren face source: {REN_SRC}")

    base = Image.open(REN_SRC).convert("RGBA")
    if base.size != (SIZE, SIZE):
        base = base.resize((SIZE, SIZE), Image.Resampling.LANCZOS)

    # 1. tired_calm.png (exact approved base)
    base.save(os.path.join(OUT_REN, "tired_calm.png"))

    # 2. smirk.png (same tired eyes, subtle amused one-sided smirk)
    smirk = _clear_mouth_band(base)
    d = ImageDraw.Draw(smirk)
    pts = [(448, 782), (482, 784), (518, 780), (548, 770), (568, 756)]
    d.line(pts, fill=(38, 36, 44, 255), width=8, joint="curve")
    # tiny corner crease
    d.line([(565, 751), (576, 757)], fill=(45, 42, 52, 220), width=5)
    smirk.save(os.path.join(OUT_REN, "smirk.png"))

    # 3. smile.png (soft sincere smile + slight cheek warmth)
    smile = _clear_mouth_band(base)
    blush = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush)
    bd.ellipse((190, 625, 365, 695), fill=(242, 165, 165, 42))
    bd.ellipse((659, 625, 834, 695), fill=(242, 165, 165, 42))
    blush = blush.filter(ImageFilter.GaussianBlur(18))
    smile = Image.alpha_composite(blush, smile)
    d = ImageDraw.Draw(smile)
    # Soft gentle smile curve
    d.arc((442, 725, 582, 795), start=18, end=162, fill=(38, 36, 44, 255), width=8)
    # Slightly lift brows / soften tension by painting faint smile crease
    smile.save(os.path.join(OUT_REN, "smile.png"))

    # 4. blink.png (closed tired eyelashes + calm mouth)
    blink = _clear_eyes_band(base)
    d = ImageDraw.Draw(blink)
    for cx, sign in ((306, -1), (718, 1)):
        # Upper closed lash arc (calm relaxed curve)
        pts = [
            (cx - 122, 578 + (6 if sign == 1 else 0)),
            (cx - 58, 594),
            (cx, 598),
            (cx + 58, 594),
            (cx + 122, 578 + (6 if sign == -1 else 0)),
        ]
        d.line(pts, fill=(14, 14, 18, 255), width=16, joint="curve")
        # Outer lash wing
        if sign == -1:
            d.line([(cx - 122, 578), (cx - 144, 568)], fill=(14, 14, 18, 255), width=11)
        else:
            d.line([(cx + 122, 578), (cx + 144, 568)], fill=(14, 14, 18, 255), width=11)
        # Subtle lower eyelid fold
        d.arc((cx - 82, 608, cx + 82, 626), start=20, end=160, fill=(65, 62, 72, 160), width=4)
    blink.save(os.path.join(OUT_REN, "blink.png"))


def _draw_soft_blush(im: Image.Image, alpha: int = 135, strokes: bool = True, wide: bool = False) -> Image.Image:
    layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if wide:
        d.ellipse((120, 560, 415, 700), fill=(255, 118, 142, alpha))
        d.ellipse((609, 560, 904, 700), fill=(255, 118, 142, alpha))
        # subtle nose bridge blush
        d.ellipse((395, 590, 629, 650), fill=(255, 128, 150, int(alpha * 0.45)))
    else:
        d.ellipse((165, 585, 390, 685), fill=(255, 132, 152, alpha))
        d.ellipse((634, 585, 859, 685), fill=(255, 132, 152, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(28))

    if strokes:
        sd = ImageDraw.Draw(layer)
        st_alpha = min(220, int(alpha * 1.15))
        for bx in (215, 252, 289, 326):
            sd.line([(bx, 606), (bx - 22, 660)], fill=(235, 84, 114, st_alpha), width=6)
        for bx in (708, 745, 782, 819):
            sd.line([(bx, 606), (bx - 22, 660)], fill=(235, 84, 114, st_alpha), width=6)
    return Image.alpha_composite(im, layer)


def _draw_hana_eye(
    im: Image.Image,
    cx: int,
    cy: int,
    w: int = 122,
    h: int = 86,
    iris_dy: int = 0,
    iris_dx: int = 0,
    pupil_scale: float = 1.0,
    is_left: bool = True,
    upper_flat: float = 0.0,
    wide_open: bool = False,
) -> None:
    d = ImageDraw.Draw(im)
    # Sclera white
    sclera_box = (cx - w, cy - h, cx + w, cy + h)
    d.ellipse(sclera_box, fill=(248, 250, 254, 255))

    # Warm honey-amber anime iris (matches approved Hana preview)
    ir_w = int(w * (0.62 if wide_open else 0.72))
    ir_h = int(h * (0.72 if wide_open else 0.88))
    ix = cx + iris_dx
    iy = cy + iris_dy
    iris_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(iris_layer)
    # Outer dark espresso rim
    idraw.ellipse((ix - ir_w, iy - ir_h, ix + ir_w, iy + ir_h), fill=(46, 28, 20, 255))
    # Deep amber top
    idraw.ellipse((ix - ir_w + 8, iy - ir_h + 8, ix + ir_w - 8, iy + ir_h - 8), fill=(112, 66, 38, 255))
    # Warm golden-honey lower crescent
    idraw.ellipse((ix - int(ir_w * 0.78), iy - int(ir_h * 0.12), ix + int(ir_w * 0.78), iy + int(ir_h * 0.88)), fill=(214, 148, 86, 255))
    idraw.ellipse((ix - int(ir_w * 0.56), iy + int(ir_h * 0.18), ix + int(ir_w * 0.56), iy + int(ir_h * 0.76)), fill=(248, 202, 134, 255))

    # Pupil
    pw = max(12, int(ir_w * 0.42 * pupil_scale))
    ph = max(14, int(ir_h * 0.48 * pupil_scale))
    idraw.ellipse((ix - pw, iy - ph, ix + pw, iy + ph), fill=(26, 16, 14, 255))

    # Glossy white anime highlights
    hx1 = ix - int(ir_w * 0.38)
    hy1 = iy - int(ir_h * 0.42)
    idraw.ellipse((hx1 - 20, hy1 - 18, hx1 + 20, hy1 + 18), fill=(255, 255, 255, 255))
    hx2 = ix + int(ir_w * 0.40)
    hy2 = iy + int(ir_h * 0.28)
    idraw.ellipse((hx2 - 11, hy2 - 10, hx2 + 11, hy2 + 10), fill=(255, 255, 255, 240))
    idraw.ellipse((ix + int(ir_w * 0.15) - 6, iy - int(ir_h * 0.52) - 5, ix + int(ir_w * 0.15) + 6, iy - int(ir_h * 0.52) + 5), fill=(255, 255, 255, 210))

    # Mask iris strictly to sclera ellipse
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).ellipse(sclera_box, fill=255)
    im.paste(iris_layer, (0, 0), mask)

    # Thick upper espresso eyelash arc
    top_y = cy - h + int(h * upper_flat * 0.55)
    if is_left:
        lash_pts = [
            (cx - w - 18, top_y + 38),
            (cx - int(w * 0.55), top_y + 2),
            (cx, top_y - 6),
            (cx + int(w * 0.65), top_y + 8),
            (cx + w + 8, top_y + 32),
        ]
    else:
        lash_pts = [
            (cx - w - 8, top_y + 32),
            (cx - int(w * 0.65), top_y + 8),
            (cx, top_y - 6),
            (cx + int(w * 0.55), top_y + 2),
            (cx + w + 18, top_y + 38),
        ]
    d.line(lash_pts, fill=(32, 20, 18, 255), width=22 if wide_open else 24, joint="curve")
    # Crisp wing flicks
    if is_left:
        d.line([(cx - w - 14, top_y + 36), (cx - w - 34, top_y + 18)], fill=(32, 20, 18, 255), width=13)
    else:
        d.line([(cx + w + 14, top_y + 36), (cx + w + 34, top_y + 18)], fill=(32, 20, 18, 255), width=13)

    # Delicate lower lash line
    d.arc((cx - int(w * 0.85), cy + int(h * 0.35), cx + int(w * 0.85), cy + h + 4), start=22, end=158, fill=(58, 36, 30, 225), width=7)


def _draw_hana_brows(d: ImageDraw.ImageDraw, mode: str) -> None:
    col = (72, 46, 34, 255)
    if mode == "irritated":
        d.line([(206, 392), (382, 434)], fill=col, width=12, joint="curve")
        d.line([(642, 434), (818, 392)], fill=col, width=12, joint="curve")
    elif mode == "blush":
        d.line([(212, 424), (376, 400)], fill=col, width=10, joint="curve")
        d.line([(648, 400), (812, 424)], fill=col, width=10, joint="curve")
    elif mode == "sad_down":
        d.line([(214, 432), (378, 398)], fill=col, width=10, joint="curve")
        d.line([(646, 398), (810, 432)], fill=col, width=10, joint="curve")
    elif mode == "shock":
        d.arc((202, 342, 392, 420), start=195, end=345, fill=col, width=10)
        d.arc((632, 342, 822, 420), start=195, end=345, fill=col, width=10)
    else:
        d.line([(212, 412), (378, 404)], fill=col, width=10, joint="curve")
        d.line([(646, 404), (812, 412)], fill=col, width=10, joint="curve")


def build_hana_faces() -> None:
    os.makedirs(OUT_HANA, exist_ok=True)
    # 1. neutral.png
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    im = _draw_soft_blush(im, alpha=68, strokes=False)
    _draw_hana_eye(im, 304, 520, w=116, h=86, is_left=True)
    _draw_hana_eye(im, 720, 520, w=116, h=86, is_left=False)
    d = ImageDraw.Draw(im)
    _draw_hana_brows(d, "neutral")
    d.arc((476, 676, 548, 708), start=15, end=165, fill=(138, 72, 82, 255), width=7)
    im.save(os.path.join(OUT_HANA, "neutral.png"))

    # 2. irritated.png (tsundere glare + pout/frown)
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    im = _draw_soft_blush(im, alpha=88, strokes=False)
    _draw_hana_eye(im, 304, 528, w=116, h=74, iris_dy=2, is_left=True, upper_flat=0.35)
    _draw_hana_eye(im, 720, 528, w=116, h=74, iris_dy=2, is_left=False, upper_flat=0.35)
    d = ImageDraw.Draw(im)
    _draw_hana_brows(d, "irritated")
    # Cute annoyed frown / sharp mouth
    d.line([(468, 704), (506, 690), (556, 702)], fill=(122, 54, 64, 255), width=8, joint="curve")
    im.save(os.path.join(OUT_HANA, "irritated.png"))

    # 3. blush.png (heavy rosy blush + /// lines + shy sparkling eyes + wobbly mouth)
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    im = _draw_soft_blush(im, alpha=170, strokes=True, wide=True)
    _draw_hana_eye(im, 304, 524, w=120, h=88, iris_dx=12, iris_dy=-2, pupil_scale=1.18, is_left=True)
    _draw_hana_eye(im, 720, 524, w=120, h=88, iris_dx=-12, iris_dy=-2, pupil_scale=1.18, is_left=False)
    d = ImageDraw.Draw(im)
    _draw_hana_brows(d, "blush")
    # Flustered wavy mouth
    d.line([(468, 698), (492, 688), (512, 702), (532, 688), (556, 698)], fill=(158, 74, 88, 255), width=8, joint="curve")
    im.save(os.path.join(OUT_HANA, "blush.png"))

    # 4. sad_down.png (quiet downcast eyes at vending machine)
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    im = _draw_soft_blush(im, alpha=52, strokes=False)
    _draw_hana_eye(im, 304, 538, w=114, h=72, iris_dy=16, is_left=True, upper_flat=0.40)
    _draw_hana_eye(im, 720, 538, w=114, h=72, iris_dy=16, is_left=False, upper_flat=0.40)
    d = ImageDraw.Draw(im)
    _draw_hana_brows(d, "sad_down")
    d.arc((482, 692, 542, 720), start=198, end=342, fill=(132, 68, 78, 255), width=7)
    im.save(os.path.join(OUT_HANA, "sad_down.png"))

    # 5. shock.png (wide-open startled eyes + classic anime pinhole pupils + surprised O mouth)
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    im = _draw_soft_blush(im, alpha=145, strokes=True, wide=True)
    _draw_hana_eye(im, 304, 512, w=126, h=106, pupil_scale=0.30, is_left=True, wide_open=True)
    _draw_hana_eye(im, 720, 512, w=126, h=106, pupil_scale=0.30, is_left=False, wide_open=True)
    d = ImageDraw.Draw(im)
    _draw_hana_brows(d, "shock")
    # Small startled O mouth
    d.ellipse((488, 678, 536, 732), fill=(216, 118, 128, 255), outline=(120, 52, 62, 255), width=7)
    im.save(os.path.join(OUT_HANA, "shock.png"))

    # 6. blink.png (closed espresso eyelashes, calm mouth)
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    im = _draw_soft_blush(im, alpha=68, strokes=False)
    d = ImageDraw.Draw(im)
    for cx, is_left in ((304, True), (720, False)):
        pts = [
            (cx - 118, 536),
            (cx - 58, 558),
            (cx, 562),
            (cx + 58, 558),
            (cx + 118, 536),
        ]
        d.line(pts, fill=(32, 20, 18, 255), width=20, joint="curve")
        if is_left:
            d.line([(cx - 116, 536), (cx - 140, 522)], fill=(32, 20, 18, 255), width=11)
        else:
            d.line([(cx + 116, 536), (cx + 140, 522)], fill=(32, 20, 18, 255), width=11)
    _draw_hana_brows(d, "neutral")
    d.arc((476, 676, 548, 708), start=15, end=165, fill=(138, 72, 82, 255), width=7)
    im.save(os.path.join(OUT_HANA, "blink.png"))


def main() -> None:
    build_ren_faces()
    build_hana_faces()
    print("Generated ep02 decals:")
    for d in (OUT_REN, OUT_HANA):
        files = sorted(os.listdir(d))
        print(f"  {d}: {files}")


if __name__ == "__main__":
    main()
