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
        "iris_top": (32, 54, 118, 255),
        "iris_mid": (64, 108, 184, 255),
        "iris_bot": (132, 190, 242, 255),
        "pupil": (16, 22, 46, 255),
        "lash": (24, 22, 32, 255),
        "brow": (32, 30, 42, 255),
        "brow_thick": 12 * SS,
        "lash_thick": 16 * SS,
        "eye_tall": 0.96,
        "eye_w": 128 * SS,
        "eye_h": 106 * SS,
        "blush": (255, 114, 132),
    },
    "hana": {
        "iris_top": (88, 42, 34, 255),
        "iris_mid": (172, 96, 56, 255),
        "iris_bot": (242, 182, 106, 255),
        "pupil": (40, 18, 16, 255),
        "lash": (30, 20, 22, 255),
        "brow": (74, 44, 32, 255),
        "brow_thick": 10 * SS,
        "lash_thick": 17 * SS,
        "eye_tall": 1.08,
        "eye_w": 130 * SS,
        "eye_h": 118 * SS,
        "blush": (255, 118, 144),
    },
}

# Face layout on 1024x1024 UV front (bangs stay above y~260 -> brows at y=350, eyes at y=495, mouth at y=695)
EYE_CX_OFF = 182 * SS
EYE_CY = 495 * SS
BROW_CY = 350 * SS
MOUTH_CY = 698 * SS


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
    bw = 74 * SS
    th = pal["brow_thick"]
    y0 = BROW_CY
    if kind == "surprised":
        y0 -= 26 * SS
        p0 = (cx - bw * 0.68, y0 + 10 * SS)
        p1 = (cx, y0 - 22 * SS)
        p2 = (cx + bw * 0.68, y0 + 6 * SS)
    elif kind == "shy_half":
        y0 += 12 * SS
        # Soft worried/shy upward inner tilt
        in_x = cx - side_sign * bw * 0.65
        out_x = cx + side_sign * bw * 0.68
        p0 = (in_x, y0 - 14 * SS)
        p1 = (cx, y0 - 8 * SS)
        p2 = (out_x, y0 + 10 * SS)
    elif kind == "happy":
        y0 -= 10 * SS
        p0 = (cx - bw * 0.65, y0 + 6 * SS)
        p1 = (cx, y0 - 16 * SS)
        p2 = (cx + bw * 0.65, y0 + 6 * SS)
    elif kind == "blink":
        y0 += 8 * SS
        p0 = (cx - bw * 0.62, y0 + 4 * SS)
        p1 = (cx, y0 - 6 * SS)
        p2 = (cx + bw * 0.62, y0 + 4 * SS)
    else:  # neutral
        p0 = (cx - bw * 0.65, y0 + 5 * SS)
        p1 = (cx, y0 - 12 * SS)
        p2 = (cx + bw * 0.65, y0 + 4 * SS)
    _draw_thick_curve(draw, _bezier_quad(p0, p1, p2, 28), th, pal["brow"])


def _build_eye_layer(char_name, expr, pal):
    im = _new_canvas()
    draw = ImageDraw.Draw(im)
    ew = pal["eye_w"]
    eh = pal["eye_h"]
    lt = pal["lash_thick"]
    lash = pal["lash"]
    sclera_col = (248, 250, 255, 255)
    lid_shade = (224, 229, 242, 255)

    for side_sign in (-1, 1):
        cx = CANVAS * 0.5 + side_sign * EYE_CX_OFF
        cy = EYE_CY
        _draw_brow(draw, cx, side_sign, expr, pal)

        if expr == "happy":
            # Cute curved anime smile arc '^ ^' (no sclera -> pupil auto hidden)
            p0 = (cx - ew * 0.78, cy + 16 * SS)
            p1 = (cx, cy - 38 * SS)
            p2 = (cx + ew * 0.78, cy + 16 * SS)
            _draw_thick_curve(draw, _bezier_quad(p0, p1, p2, 32), lt * 1.15, lash)
            # Tiny cute outer lash tick
            ox = cx + side_sign * ew * 0.78
            _draw_thick_curve(draw, [(ox, cy + 14 * SS), (ox + side_sign * 14 * SS, cy + 2 * SS)], lt * 0.72, lash)
            continue

        if expr == "blink":
            # Soft downward closed lash arc
            p0 = (cx - ew * 0.76, cy + 4 * SS)
            p1 = (cx, cy + 28 * SS)
            p2 = (cx + ew * 0.76, cy + 4 * SS)
            _draw_thick_curve(draw, _bezier_quad(p0, p1, p2, 32), lt * 1.1, lash)
            ox = cx + side_sign * ew * 0.74
            _draw_thick_curve(draw, [(ox, cy + 6 * SS), (ox + side_sign * 14 * SS, cy + 14 * SS)], lt * 0.65, lash)
            continue

        # Open eye shape: polygon/curve enclosed sclera + crisp upper & subtle lower eyelashes
        scale_h = 1.16 if expr == "surprised" else (0.72 if expr == "shy_half" else 1.0)
        top_drop = 22 * SS if expr == "shy_half" else 0.0
        h_cur = eh * scale_h

        top_p0 = (cx - ew * 0.80, cy + 6 * SS + top_drop * 0.4)
        top_p1 = (cx + side_sign * 6 * SS, cy - h_cur * 1.05 + top_drop)
        top_p2 = (cx + ew * 0.80, cy + 6 * SS + top_drop * 0.4)

        bot_p0 = top_p2
        bot_p1 = (cx, cy + h_cur * 0.88)
        bot_p2 = top_p0

        top_pts = _bezier_quad(top_p0, top_p1, top_p2, 36)
        bot_pts = _bezier_quad(bot_p0, bot_p1, bot_p2, 36)
        poly = top_pts + bot_pts[1:-1]
        draw.polygon(poly, fill=sclera_col)

        # Subtle cool upper-lid shadow strip right below upper lash inside socket
        lid_poly = top_pts + [(x, y + 12 * SS) for x, y in reversed(top_pts)]
        lid_mask = Image.new("L", (CANVAS, CANVAS), 0)
        ImageDraw.Draw(lid_mask).polygon(poly, fill=255)
        shade_layer = _new_canvas()
        ImageDraw.Draw(shade_layer).polygon(lid_poly, fill=lid_shade)
        shade_layer = Image.composite(shade_layer, _new_canvas(), lid_mask)
        im = Image.alpha_composite(im, shade_layer)
        draw = ImageDraw.Draw(im)

        # Crisp thick upper lash + outer cute flare (stronger on Hana)
        _draw_thick_curve(draw, top_pts, lt * (1.22 if char_name == "hana" else 1.08), lash)
        wing_x = cx + side_sign * ew * 0.78
        wing_y = cy + 4 * SS + top_drop * 0.4
        wing_len = (22 if char_name == "hana" else 12) * SS
        _draw_thick_curve(
            draw,
            [(wing_x, wing_y), (wing_x + side_sign * wing_len, wing_y - (10 if char_name == "hana" else 4) * SS)],
            lt * 0.78,
            lash,
        )
        # Delicate lower lash accent
        sub_bot = bot_pts[8:-8]
        _draw_thick_curve(draw, sub_bot, lt * 0.44, lash)

    return im


def _build_pupils_layer(char_name, pal):
    """Draw centered iris gradient + pupil + double highlight (rendered strictly inside sclera by shader)."""
    im = _new_canvas()
    rw = 72 * SS
    rh = 86 * SS * (1.06 if char_name == "hana" else 0.96)

    for side_sign in (-1, 1):
        cx = CANVAS * 0.5 + side_sign * EYE_CX_OFF
        cy = EYE_CY + 6 * SS

        # Vertical iris gradient inside rounded oval mask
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
            t[:, :, None] < 0.52,
            top_c[None, None, :] + (mid_c - top_c)[None, None, :] * (t[:, :, None] / 0.52),
            mid_c[None, None, :] + (bot_c - mid_c)[None, None, :] * ((t[:, :, None] - 0.52) / 0.48),
        )
        # Soft dark rim around iris edge
        rim_k = np.clip((norm_r - 0.72) / 0.28, 0.0, 1.0)
        col = col * (1.0 - 0.55 * rim_k[:, :, None]) + np.array(pal["lash"][:3], dtype=np.float32)[None, None, :] * (0.55 * rim_k[:, :, None])

        patch = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
        patch[inside, :3] = np.clip(col[inside], 0, 255).astype(np.uint8)
        patch[inside, 3] = 255
        im.alpha_composite(Image.fromarray(patch, "RGBA"), (x0, y0))

        draw = ImageDraw.Draw(im)
        # Dark crisp inner pupil
        prw, prh = rw * 0.44, rh * 0.46
        draw.ellipse((cx - prw, cy - prh + 4 * SS, cx + prw, cy + prh + 4 * SS), fill=pal["pupil"])
        # Cute bright lower crescent bounce inside iris
        draw.arc(
            (cx - rw * 0.62, cy - rh * 0.25, cx + rw * 0.62, cy + rh * 0.78),
            start=25, end=155,
            fill=pal["iris_bot"],
            width=int(8 * SS),
        )
        # Double white highlight (classic anime top-left big oval + bottom-right crisp dot)
        hx1, hy1 = cx - rw * 0.40, cy - rh * 0.40
        draw.ellipse((hx1 - 21 * SS, hy1 - 18 * SS, hx1 + 21 * SS, hy1 + 18 * SS), fill=(255, 255, 255, 252))
        hx2, hy2 = cx + rw * 0.36, cy + rh * 0.38
        draw.ellipse((hx2 - 9 * SS, hy2 - 9 * SS, hx2 + 9 * SS, hy2 + 9 * SS), fill=(255, 255, 255, 245))

    return im


def _build_mouth_layer(expr, pal):
    im = _new_canvas()
    draw = ImageDraw.Draw(im)
    cx = CANVAS * 0.5
    cy = MOUTH_CY
    ink = (56, 32, 34, 255)
    interior = (158, 62, 74, 255)
    tongue = (224, 114, 126, 255)
    lw = 10 * SS

    # Subtle cute anime nose shadow tick above mouth
    _draw_thick_curve(draw, [(cx - 6 * SS, cy - 86 * SS), (cx + 3 * SS, cy - 72 * SS)], 6 * SS, (148, 102, 88, 165))

    if expr == "neutral":
        pts = _bezier_quad((cx - 38 * SS, cy), (cx, cy + 10 * SS), (cx + 38 * SS, cy), 24)
        _draw_thick_curve(draw, pts, lw, ink)
    elif expr == "soft_smile":
        pts = _bezier_quad((cx - 56 * SS, cy - 8 * SS), (cx, cy + 32 * SS), (cx + 56 * SS, cy - 8 * SS), 28)
        _draw_thick_curve(draw, pts, lw, ink)
    elif expr == "open_talk":
        # Open happy talking D-mouth with soft tongue inside
        top = _bezier_quad((cx - 52 * SS, cy - 8 * SS), (cx, cy + 2 * SS), (cx + 52 * SS, cy - 8 * SS), 24)
        bot = _bezier_quad((cx + 52 * SS, cy - 8 * SS), (cx, cy + 68 * SS), (cx - 52 * SS, cy - 8 * SS), 28)
        draw.polygon(top + bot[1:-1], fill=interior)
        draw.ellipse((cx - 28 * SS, cy + 20 * SS, cx + 28 * SS, cy + 54 * SS), fill=tongue)
        _draw_thick_curve(draw, top + bot[1:], lw * 0.92, ink)
    elif expr == "surprised_o":
        # Cute anime 'o' surprise mouth
        rw, rh = 28 * SS, 36 * SS
        draw.ellipse((cx - rw, cy - rh + 10 * SS, cx + rw, cy + rh + 10 * SS), fill=interior)
        draw.ellipse((cx - rw * 0.55, cy + 14 * SS, cx + rw * 0.55, cy + rh + 6 * SS), fill=tongue)
        draw.ellipse((cx - rw, cy - rh + 10 * SS, cx + rw, cy + rh + 10 * SS), outline=ink, width=int(lw * 0.9))
    return im


def _build_fx_layer(pal):
    """Soft blurred rose-pink cheek blush + delicate anime diagonal '///' blush hash marks."""
    im = _new_canvas()
    r, g, b = pal["blush"]
    glow = _new_canvas()
    gd = ImageDraw.Draw(glow)
    for side_sign in (-1, 1):
        bx = CANVAS * 0.5 + side_sign * (EYE_CX_OFF + 14 * SS)
        by = EYE_CY + 98 * SS
        gd.ellipse((bx - 76 * SS, by - 36 * SS, bx + 76 * SS, by + 36 * SS), fill=(r, g, b, 175))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=28 * SS))
    im = Image.alpha_composite(im, glow)

    # Thin diagonal '///' anime blush strokes over cheeks
    sd = ImageDraw.Draw(im)
    stroke_col = (min(255, r), max(60, g - 28), max(75, b - 24), 210)
    for side_sign in (-1, 1):
        bx = CANVAS * 0.5 + side_sign * (EYE_CX_OFF + 14 * SS)
        by = EYE_CY + 96 * SS
        for off_x in (-24 * SS, 0.0, 24 * SS):
            x_mid = bx + off_x
            _draw_thick_curve(
                sd,
                [(x_mid - 9 * SS, by + 15 * SS), (x_mid + 9 * SS, by - 15 * SS)],
                4.2 * SS,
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
