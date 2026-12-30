"""Generate 1024x1024 RGBA layered anime-chibi face assets for `school_romance`.

Pure Python + Pillow (4x supersampling 4096x4096 -> LANCZOS downsample to 1024x1024,
zero Blender Python dependency). Writes to `assets/faces_school_romance/<char>/`:
  - eyes/{neutral,happy,shy_half,surprised,blink}.png
  - pupils/pupils.png   (iris gradient + pupil + double specular highlight)
  - mouth/{neutral,soft_smile,open_talk,surprised_o}.png
  - fx/blush.png        (soft rose blush glow + delicate '///' hash strokes)

Shader contract in `rbx_import.py` (`head_material_layered`):
  1. Skin base (matte porcelain/vinyl: Roughness=0.48, Subsurface Weight=0.08)
  2. Overlay `fx/blush.png` weighted by `blush_alpha` (0..1)
  3. Overlay `eyes/<expr>.png` (bright sclera inside open eye socket + crisp lashes + brows)
  4. Overlay `pupils/pupils.png` shifted by (`pupil_offset_x`, `pupil_offset_y`)
     masked strictly by sclera brightness * eyes alpha (automatically hidden on blink/happy!)
  5. Overlay `mouth/<expr>.png`
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_ROOT = os.path.join(ROOT, "assets", "faces_school_romance")

OUT_SIZE = 1024
SS = 4
CANVAS = OUT_SIZE * SS  # 4096x4096 supersampled canvas -> crisp anti-aliased 1024x1024

CHAR_PALETTES = {
    "ren": {
        "iris_top": (18, 36, 92, 255),      # Deep sapphire navy
        "iris_mid": (46, 96, 182, 255),     # Rich cobalt blue
        "iris_bot": (232, 178, 86, 255),    # Warm amber-gold lower crescent bounce
        "pupil": (12, 16, 36, 255),
        "lash": (20, 18, 28, 255),
        "brow": (28, 28, 40, 255),
        "brow_thick": 14 * SS,
        "lash_thick": 24 * SS,
        "eye_tall": 0.98,
        "eye_w": 170 * SS,
        "eye_h": 158 * SS,
        "blush": (255, 118, 138),
    },
    "hana": {
        "iris_top": (68, 30, 18, 255),      # Deep espresso chestnut
        "iris_mid": (172, 96, 40, 255),     # Warm honey amber
        "iris_bot": (248, 200, 94, 255),    # Bright golden-honey lower glow
        "pupil": (32, 14, 12, 255),
        "lash": (24, 16, 20, 255),
        "brow": (66, 38, 28, 255),
        "brow_thick": 12 * SS,
        "lash_thick": 26 * SS,
        "eye_tall": 1.08,
        "eye_w": 174 * SS,
        "eye_h": 174 * SS,
        "blush": (255, 120, 148),
    },
}

# Classic anime-chibi face layout on 1024x1024 UV front (large centered eyes, minimal empty cheek space)
EYE_CX_OFF = 186 * SS
EYE_CY = 540 * SS
BROW_CY = 354 * SS
MOUTH_CY = 754 * SS


def _new_canvas():
    return Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))


def _save_ds(im, out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.resize((OUT_SIZE, OUT_SIZE), Image.Resampling.LANCZOS).save(out_path)


def _draw_thick_curve(draw, pts, width, fill):
    if len(pts) < 2:
        return
    draw.line(pts, fill=fill, width=int(width), joint="curve")
    r = width * 0.5
    for p in (pts[0], pts[-1]):
        draw.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=fill)


def _bezier_quad(p0, p1, p2, steps=36):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def _draw_brow(draw, cx, side_sign, kind, pal):
    # side_sign = -1 (viewer left), +1 (viewer right)
    bw = 86 * SS
    th = pal["brow_thick"]
    y0 = BROW_CY
    if kind == "surprised":
        y0 -= 26 * SS
        p0 = (cx - bw * 0.68, y0 + 10 * SS)
        p1 = (cx, y0 - 24 * SS)
        p2 = (cx + bw * 0.68, y0 + 6 * SS)
    elif kind == "shy_half":
        y0 += 10 * SS
        in_x = cx - side_sign * bw * 0.65
        out_x = cx + side_sign * bw * 0.68
        p0 = (in_x, y0 - 16 * SS)
        p1 = (cx, y0 - 8 * SS)
        p2 = (out_x, y0 + 12 * SS)
    elif kind == "happy":
        y0 -= 10 * SS
        p0 = (cx - bw * 0.66, y0 + 8 * SS)
        p1 = (cx, y0 - 18 * SS)
        p2 = (cx + bw * 0.66, y0 + 8 * SS)
    elif kind == "blink":
        y0 += 8 * SS
        p0 = (cx - bw * 0.64, y0 + 4 * SS)
        p1 = (cx, y0 - 6 * SS)
        p2 = (cx + bw * 0.64, y0 + 4 * SS)
    else:  # neutral
        p0 = (cx - bw * 0.66, y0 + 5 * SS)
        p1 = (cx, y0 - 14 * SS)
        p2 = (cx + bw * 0.66, y0 + 4 * SS)
    _draw_thick_curve(draw, _bezier_quad(p0, p1, p2, 28), th, pal["brow"])


def _build_eye_layer(char_name, expr, pal):
    im = _new_canvas()
    draw = ImageDraw.Draw(im)
    ew = pal["eye_w"]
    eh = pal["eye_h"]
    lt = pal["lash_thick"]
    lash = pal["lash"]
    sclera_col = (249, 251, 255, 255)
    lid_shade = (218, 224, 240, 255)

    for side_sign in (-1, 1):
        cx = CANVAS * 0.5 + side_sign * EYE_CX_OFF
        cy = EYE_CY
        _draw_brow(draw, cx, side_sign, expr, pal)

        if expr == "happy":
            p0 = (cx - ew * 0.80, cy + 20 * SS)
            p1 = (cx, cy - 54 * SS)
            p2 = (cx + ew * 0.80, cy + 20 * SS)
            _draw_thick_curve(draw, _bezier_quad(p0, p1, p2, 36), lt * 1.15, lash)
            ox = cx + side_sign * ew * 0.80
            _draw_thick_curve(draw, [(ox, cy + 16 * SS), (ox + side_sign * 20 * SS, cy - 4 * SS)], lt * 0.72, lash)
            continue

        if expr == "blink":
            p0 = (cx - ew * 0.78, cy + 4 * SS)
            p1 = (cx, cy + 36 * SS)
            p2 = (cx + ew * 0.78, cy + 4 * SS)
            _draw_thick_curve(draw, _bezier_quad(p0, p1, p2, 36), lt * 1.08, lash)
            ox = cx + side_sign * ew * 0.76
            _draw_thick_curve(draw, [(ox, cy + 6 * SS), (ox + side_sign * 18 * SS, cy + 16 * SS)], lt * 0.65, lash)
            continue

        scale_h = 1.14 if expr == "surprised" else (0.72 if expr == "shy_half" else 1.0)
        top_drop = 30 * SS if expr == "shy_half" else 0.0
        h_cur = eh * scale_h

        top_p0 = (cx - ew * 0.80, cy + 8 * SS + top_drop * 0.4)
        top_p1 = (cx + side_sign * 8 * SS, cy - h_cur * 1.06 + top_drop)
        top_p2 = (cx + ew * 0.80, cy + 8 * SS + top_drop * 0.4)

        bot_p0 = top_p2
        bot_p1 = (cx, cy + h_cur * 0.86)
        bot_p2 = top_p0

        top_pts = _bezier_quad(top_p0, top_p1, top_p2, 42)
        bot_pts = _bezier_quad(bot_p0, bot_p1, bot_p2, 42)
        poly = top_pts + bot_pts[1:-1]
        draw.polygon(poly, fill=sclera_col)

        # Soft upper-lid inner drop shadow inside eye socket
        lid_poly = top_pts + [(x, y + 18 * SS) for x, y in reversed(top_pts)]
        lid_mask = Image.new("L", (CANVAS, CANVAS), 0)
        ImageDraw.Draw(lid_mask).polygon(poly, fill=255)
        shade_layer = _new_canvas()
        ImageDraw.Draw(shade_layer).polygon(lid_poly, fill=lid_shade)
        shade_layer = Image.composite(shade_layer, _new_canvas(), lid_mask)
        im = Image.alpha_composite(im, shade_layer)
        draw = ImageDraw.Draw(im)

        # Bold expressive tapered upper eyelash arc + sharp winged outer corner
        _draw_thick_curve(draw, top_pts, lt * (1.25 if char_name == "hana" else 1.08), lash)
        # Extra thickness on outer upper half of lash
        outer_arc = top_pts[len(top_pts) // 2:] if side_sign > 0 else top_pts[:len(top_pts) // 2 + 1]
        _draw_thick_curve(draw, outer_arc, lt * (1.42 if char_name == "hana" else 1.22), lash)
        wing_x = cx + side_sign * ew * 0.78
        wing_y = cy + 6 * SS + top_drop * 0.4
        wing_len = (32 if char_name == "hana" else 20) * SS
        wing_up = (16 if char_name == "hana" else 8) * SS
        wing_poly = [
            (wing_x - side_sign * 4 * SS, wing_y - lt * 0.45),
            (wing_x + side_sign * wing_len, wing_y - wing_up),
            (wing_x - side_sign * 4 * SS, wing_y + lt * 0.35),
        ]
        draw.polygon(wing_poly, fill=lash)
        # Delicate lower lash line
        sub_bot = bot_pts[9:-9]
        _draw_thick_curve(draw, sub_bot, lt * 0.42, lash)

    return im


def _build_pupils_layer(char_name, pal):
    """Large rich anime iris gradient + crisp pupil + 3 glossy white specular highlights."""
    im = _new_canvas()
    rw = 104 * SS
    rh = 122 * SS * (1.06 if char_name == "hana" else 0.98)

    for side_sign in (-1, 1):
        cx = CANVAS * 0.5 + side_sign * EYE_CX_OFF
        cy = EYE_CY + 6 * SS

        x0, y0 = int(cx - rw), int(cy - rh)
        x1, y1 = int(cx + rw), int(cy + rh)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        norm_r = ((xx - cx) / max(1.0, rw)) ** 2 + ((yy - cy) / max(1.0, rh)) ** 2
        inside = norm_r <= 1.0
        t = np.clip((yy - y0) / max(1.0, (y1 - y0)), 0.0, 1.0)

        top_c = np.array(pal["iris_top"][:3], dtype=np.float32)
        mid_c = np.array(pal["iris_mid"][:3], dtype=np.float32)
        bot_c = np.array(pal["iris_bot"][:3], dtype=np.float32)
        col = np.where(
            t[:, :, None] < 0.54,
            top_c[None, None, :] + (mid_c - top_c)[None, None, :] * (t[:, :, None] / 0.54),
            mid_c[None, None, :] + (bot_c - mid_c)[None, None, :] * ((t[:, :, None] - 0.54) / 0.46),
        )
        rim_k = np.clip((norm_r - 0.70) / 0.30, 0.0, 1.0)
        col = col * (1.0 - 0.62 * rim_k[:, :, None]) + np.array(pal["lash"][:3], dtype=np.float32)[None, None, :] * (0.62 * rim_k[:, :, None])

        patch = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
        patch[inside, :3] = np.clip(col[inside], 0, 255).astype(np.uint8)
        patch[inside, 3] = 255
        im.alpha_composite(Image.fromarray(patch, "RGBA"), (x0, y0))

        draw = ImageDraw.Draw(im)
        # Deep crisp inner pupil
        prw, prh = rw * 0.44, rh * 0.46
        draw.ellipse((cx - prw, cy - prh + 2 * SS, cx + prw, cy + prh + 2 * SS), fill=pal["pupil"])
        # Luminous lower-crescent rim glow inside iris (amber for Ren, golden honey for Hana)
        draw.arc(
            (cx - rw * 0.66, cy - rh * 0.18, cx + rw * 0.66, cy + rh * 0.80),
            start=22, end=158,
            fill=pal["iris_bot"],
            width=int(12 * SS),
        )
        # 3 sharp glossy white specular highlights
        hx1, hy1 = cx - rw * 0.42, cy - rh * 0.42
        draw.ellipse((hx1 - 28 * SS, hy1 - 24 * SS, hx1 + 28 * SS, hy1 + 24 * SS), fill=(255, 255, 255, 254))
        hx2, hy2 = cx + rw * 0.36, cy + rh * 0.40
        draw.ellipse((hx2 - 13 * SS, hy2 - 13 * SS, hx2 + 13 * SS, hy2 + 13 * SS), fill=(255, 255, 255, 248))
        hx3, hy3 = cx + rw * 0.38, cy - rh * 0.36
        draw.ellipse((hx3 - 8 * SS, hy3 - 8 * SS, hx3 + 8 * SS, hy3 + 8 * SS), fill=(255, 255, 255, 240))

    return im


def _build_mouth_layer(expr, pal):
    im = _new_canvas()
    draw = ImageDraw.Draw(im)
    cx = CANVAS * 0.5
    cy = MOUTH_CY
    ink = (56, 32, 34, 255)
    interior = (162, 64, 76, 255)
    tongue = (228, 118, 130, 255)
    lw = 10 * SS

    # Subtle cute anime nose shadow tick above mouth
    _draw_thick_curve(draw, [(cx - 5 * SS, cy - 86 * SS), (cx + 3 * SS, cy - 72 * SS)], 5.5 * SS, (148, 102, 88, 155))

    if expr == "neutral":
        pts = _bezier_quad((cx - 38 * SS, cy), (cx, cy + 10 * SS), (cx + 38 * SS, cy), 24)
        _draw_thick_curve(draw, pts, lw, ink)
    elif expr == "soft_smile":
        pts = _bezier_quad((cx - 58 * SS, cy - 8 * SS), (cx, cy + 34 * SS), (cx + 58 * SS, cy - 8 * SS), 28)
        _draw_thick_curve(draw, pts, lw, ink)
    elif expr == "open_talk":
        top = _bezier_quad((cx - 54 * SS, cy - 8 * SS), (cx, cy + 2 * SS), (cx + 54 * SS, cy - 8 * SS), 24)
        bot = _bezier_quad((cx + 54 * SS, cy - 8 * SS), (cx, cy + 68 * SS), (cx - 54 * SS, cy - 8 * SS), 28)
        draw.polygon(top + bot[1:-1], fill=interior)
        draw.ellipse((cx - 28 * SS, cy + 20 * SS, cx + 28 * SS, cy + 54 * SS), fill=tongue)
        _draw_thick_curve(draw, top + bot[1:], lw * 0.92, ink)
    elif expr == "surprised_o":
        rw, rh = 28 * SS, 36 * SS
        draw.ellipse((cx - rw, cy - rh + 10 * SS, cx + rw, cy + rh + 10 * SS), fill=interior)
        draw.ellipse((cx - rw * 0.55, cy + 14 * SS, cx + rw * 0.55, cy + rh + 6 * SS), fill=tongue)
        draw.ellipse((cx - rw, cy - rh + 10 * SS, cx + rw, cy + rh + 10 * SS), outline=ink, width=int(lw * 0.9))
    return im


def _build_fx_layer(pal):
    """Wider soft Gaussian-blurred rose cheek blush + fine delicate '///' anime blush strokes."""
    im = _new_canvas()
    r, g, b = pal["blush"]
    glow = _new_canvas()
    gd = ImageDraw.Draw(glow)
    for side_sign in (-1, 1):
        bx = CANVAS * 0.5 + side_sign * (EYE_CX_OFF + 18 * SS)
        by = EYE_CY + 138 * SS
        gd.ellipse((bx - 98 * SS, by - 44 * SS, bx + 98 * SS, by + 44 * SS), fill=(r, g, b, 155))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=36 * SS))
    im = Image.alpha_composite(im, glow)

    sd = ImageDraw.Draw(im)
    stroke_col = (min(255, r), max(70, g - 22), max(85, b - 18), 165)
    for side_sign in (-1, 1):
        bx = CANVAS * 0.5 + side_sign * (EYE_CX_OFF + 18 * SS)
        by = EYE_CY + 136 * SS
        for off_x in (-28 * SS, 0.0, 28 * SS):
            x_mid = bx + off_x
            _draw_thick_curve(
                sd,
                [(x_mid - 8 * SS, by + 13 * SS), (x_mid + 8 * SS, by - 13 * SS)],
                2.6 * SS,
                stroke_col,
            )
    return im


def build_all():
    for char_name, pal in CHAR_PALETTES.items():
        cdir = os.path.join(OUT_ROOT, char_name)
        for expr in ("neutral", "happy", "shy_half", "surprised", "blink"):
            im_e = _build_eye_layer(char_name, expr, pal)
            _save_ds(im_e, os.path.join(cdir, "eyes", f"{expr}.png"))

        im_p = _build_pupils_layer(char_name, pal)
        _save_ds(im_p, os.path.join(cdir, "pupils", "pupils.png"))

        for mexpr in ("neutral", "soft_smile", "open_talk", "surprised_o"):
            im_m = _build_mouth_layer(mexpr, pal)
            _save_ds(im_m, os.path.join(cdir, "mouth", f"{mexpr}.png"))

        im_fx = _build_fx_layer(pal)
        _save_ds(im_fx, os.path.join(cdir, "fx", "blush.png"))

    print(f"Generated layered 1024x1024 school_romance faces in {OUT_ROOT}", flush=True)


if __name__ == "__main__":
    build_all()
