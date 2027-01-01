"""Gate 2 asset generator: 3-layer 2048px anime FacePlate layers, Pillow compositor,
detailed R6 cloth textures, and 2D card / sticky-note / stick-figure overlays.

All functions are pure Pillow/NumPy (no Blender, no ML). Master layers in
faces/hero/ and faces/girl/ are auto-generated ONLY if missing, so users can
swap in custom white.png / iris.png / lashes.png later without losing edits.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from ep01_v2 import config

MASTER_SIZE = 2048
COMP_SIZE = 1024

SKIN_COLORS = {
    "hero": (246, 206, 180, 255),
    "girl": (252, 218, 198, 255),
}
FACES_STYLE_VERSION = "v2_grey_anime_refs"

MOUTH_TYPES = ("neutral", "smile", "open_talk", "shock_o", "smug_cat", "sad_wobble")


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in (config.FONT_PATH, Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def _eye_centers(size: int = MASTER_SIZE) -> tuple[tuple[float, float], tuple[float, float]]:
    return (size * 0.285, size * 0.495), (size * 0.715, size * 0.495)


def _draw_iris_orb(draw_img: Image.Image, cx: float, cy: float, rx: float, ry: float, style: str) -> None:
    """Draw cool slate/charcoal-grey anime irises matching Hero_face.webp & girl_face.webp."""
    layer = Image.new("RGBA", draw_img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if style == "hero":
        # Cool slate-grey gradient matching Hero_face.webp
        top_c, mid_c, bot_c = (32, 34, 38, 255), (104, 108, 114, 255), (178, 182, 188, 255)
        ring_c = (18, 20, 24, 255)
    else:
        # Smoky charcoal-grey gradient matching girl_face.webp
        top_c, mid_c, bot_c = (38, 40, 44, 255), (84, 88, 94, 255), (138, 144, 152, 255)
        ring_c = (24, 24, 28, 255)

    # Outer crisp dark limbal ring
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=ring_c)
    mask = Image.new("L", draw_img.size, 0)
    md = ImageDraw.Draw(mask)
    irx, iry = rx * 0.89, ry * 0.89
    md.ellipse((cx - irx, cy - iry, cx + irx, cy + iry), fill=255)

    grad = Image.new("RGBA", draw_img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    y0, y1 = int(cy - iry), int(cy + iry)
    span = max(1, y1 - y0)
    for y in range(y0, y1 + 1):
        u = (y - y0) / span
        if u < 0.52:
            t = u / 0.52
            c = tuple(int(top_c[i] + (mid_c[i] - top_c[i]) * t) for i in range(4))
        else:
            t = (u - 0.52) / 0.48
            c = tuple(int(mid_c[i] + (bot_c[i] - mid_c[i]) * t) for i in range(4))
        gd.line((int(cx - irx), y, int(cx + irx), y), fill=c)

    # Soft bottom crescent glow
    glow = Image.new("RGBA", draw_img.size, (0, 0, 0, 0))
    gld = ImageDraw.Draw(glow)
    gld.ellipse(
        (cx - irx * 0.68, cy + iry * 0.16, cx + irx * 0.68, cy + iry * 0.94),
        fill=(228, 232, 238, 125) if style == "hero" else (200, 206, 214, 110),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(radius=rx * 0.18))
    grad.alpha_composite(glow)
    layer.paste(grad, (0, 0), mask)

    # Vertical sleek dark pupil
    px, py = rx * (0.28 if style == "hero" else 0.24), ry * 0.52
    d.ellipse((cx - px, cy - py * 0.95, cx + px, cy + py * 0.88), fill=(18, 18, 22, 255))

    # Crisp subtle upper lid shadow across top of iris
    lid_sh = Image.new("RGBA", draw_img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lid_sh)
    ld.rectangle((cx - irx, cy - iry, cx + irx, cy - iry * 0.28), fill=(20, 22, 26, 125))
    lid_sh = lid_sh.filter(ImageFilter.GaussianBlur(radius=rx * 0.12))
    layer.paste(lid_sh, (0, 0), ImageChops.multiply(lid_sh.split()[3], mask))

    # Clean minimal white highlights (matching references)
    if style == "hero":
        hx1, hy1, hr1 = cx - rx * 0.34, cy + ry * 0.28, rx * 0.12
        d.ellipse((hx1 - hr1, hy1 - hr1 * 0.78, hx1 + hr1, hy1 + hr1 * 0.78), fill=(248, 250, 252, 220))
    else:
        hx1, hy1, hr1 = cx + rx * 0.56, cy + ry * 0.28, rx * 0.14
        d.ellipse((hx1 - hr1, hy1 - hr1, hx1 + hr1, hy1 + hr1), fill=(255, 255, 255, 248))
        hx2, hy2, hr2 = cx - rx * 0.52, cy + ry * 0.18, rx * 0.09
        d.ellipse((hx2 - hr2, hy2 - hr2, hx2 + hr2, hy2 + hr2), fill=(255, 255, 255, 232))

    draw_img.alpha_composite(layer)


def generate_master_layers(char: str, faces_dir: Path | None = None, force: bool = True) -> dict[str, Path]:
    """Generate 2048px 3-layer RGBA PNGs (white.png, iris.png, lashes.png) matching Hero_face/girl_face refs."""
    base = Path(faces_dir or config.FACES_DIR) / char
    base.mkdir(parents=True, exist_ok=True)
    p_white = base / "white.png"
    p_iris = base / "iris.png"
    p_lashes = base / "lashes.png"
    p_ver = base / "_style_version.txt"
    ver_ok = p_ver.is_file() and p_ver.read_text(encoding="utf-8").strip() == FACES_STYLE_VERSION
    if not force and ver_ok and p_white.is_file() and p_iris.is_file() and p_lashes.is_file():
        return {"white": p_white, "iris": p_iris, "lashes": p_lashes}

    S = MASTER_SIZE
    lc, rc = _eye_centers(S)
    white = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    iris = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    lashes = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    dw = ImageDraw.Draw(white)
    dl = ImageDraw.Draw(lashes)

    if char == "hero":
        # Hero_face.webp: sharp, calm, stern narrow slate-grey anime eyes + double-slit right brow
        rx, ry = S * 0.158, S * 0.068
        for side, (cx, cy) in ((-1, lc), (1, rc)):
            inner_x = cx - side * rx
            outer_x = cx + side * rx
            top_y = cy - ry * 0.85
            bot_y = cy + ry * 0.92
            poly = [
                (inner_x, cy + ry * 0.25),
                (cx - side * rx * 0.48, top_y),
                (cx + side * rx * 0.56, top_y + ry * 0.05),
                (outer_x + side * rx * 0.08, top_y + ry * 0.22),
                (outer_x - side * rx * 0.16, bot_y * 0.995),
                (cx + side * rx * 0.20, bot_y + ry * 0.06),
                (inner_x + side * rx * 0.18, bot_y - ry * 0.06),
            ]
            dw.polygon(poly, fill=(248, 250, 252, 255))
            _draw_iris_orb(iris, cx - side * rx * 0.04, cy - ry * 0.04, rx * 0.46, ry * 1.18, "hero")

            # Crisp winged upper eyeliner
            eyeliner = [
                (inner_x, cy + ry * 0.22),
                (cx - side * rx * 0.48, top_y - ry * 0.08),
                (cx + side * rx * 0.58, top_y - ry * 0.05),
                (outer_x + side * rx * 0.26, top_y - ry * 0.12),
                (outer_x + side * rx * 0.06, top_y + ry * 0.36),
                (cx + side * rx * 0.45, top_y + ry * 0.28),
                (cx - side * rx * 0.45, top_y + ry * 0.24),
            ]
            dl.polygon(eyeliner, fill=(14, 15, 18, 255))
            # Thin lower rim outline
            dl.line(
                [(inner_x + side * rx * 0.18, bot_y - ry * 0.04), (cx, bot_y + ry * 0.06), (outer_x - side * rx * 0.16, bot_y - ry * 0.02)],
                fill=(38, 40, 46, 230), width=int(S * 0.008), joint="curve",
            )
            # Delicate double-lid crease line above eye
            dl.line(
                [(inner_x + side * rx * 0.10, top_y - ry * 0.42), (cx, top_y - ry * 0.52), (outer_x - side * rx * 0.14, top_y - ry * 0.42)],
                fill=(42, 44, 50, 195), width=int(S * 0.006), joint="curve",
            )
            # Sleek tapered straight eyebrow
            by = top_y - ry * 1.65
            brow_poly = [
                (inner_x - side * rx * 0.06, by + ry * 0.22),
                (inner_x + side * rx * 0.08, by - ry * 0.26),
                (cx + side * rx * 0.58, by - ry * 0.42),
                (outer_x + side * rx * 0.14, by + ry * 0.20),
                (cx + side * rx * 0.50, by - ry * 0.04),
                (inner_x + side * rx * 0.06, by + ry * 0.28),
            ]
            dl.polygon(brow_poly, fill=(18, 20, 24, 255))
            # Signature double-slit notch on viewer's right brow (side == 1)
            if side == 1:
                for sx_off in (rx * 0.34, rx * 0.58):
                    dl.line(
                        (cx + sx_off - 10, by - 58, cx + sx_off + 16, by + 58),
                        fill=(0, 0, 0, 0),
                        width=int(S * 0.015),
                    )
    else:
        # girl_face.webp: smoky charcoal-grey eyes + thick fluffy winged spiky outer lashes
        rx, ry = S * 0.146, S * 0.098
        for side, (cx, cy) in ((-1, lc), (1, rc)):
            inner_x = cx - side * rx
            outer_x = cx + side * rx
            top_y = cy - ry * 0.84
            bot_y = cy + ry * 0.88
            poly = [
                (inner_x, cy + ry * 0.06),
                (cx - side * rx * 0.42, top_y),
                (cx + side * rx * 0.46, top_y - ry * 0.06),
                (outer_x + side * rx * 0.12, top_y - ry * 0.14),
                (outer_x - side * rx * 0.24, bot_y - ry * 0.04),
                (cx + side * rx * 0.08, bot_y + ry * 0.10),
                (inner_x + side * rx * 0.26, bot_y - ry * 0.08),
            ]
            dw.polygon(poly, fill=(246, 246, 248, 255))
            _draw_iris_orb(iris, cx + side * rx * 0.02, cy + ry * 0.02, rx * 0.58, ry * 0.92, "girl")

            # Thick smoky upper lash band + dramatic winged spiky flicks
            band = [
                (inner_x - side * rx * 0.04, cy + ry * 0.08),
                (cx - side * rx * 0.45, top_y - ry * 0.20),
                (cx + side * rx * 0.45, top_y - ry * 0.24),
                (outer_x + side * rx * 0.38, top_y - ry * 0.48),
                (outer_x + side * rx * 0.16, top_y + ry * 0.14),
                (cx + side * rx * 0.38, top_y + ry * 0.18),
                (cx - side * rx * 0.38, top_y + ry * 0.14),
            ]
            dl.polygon(band, fill=(32, 26, 28, 255))
            # Fluffy spiky outer lash tufts
            spikes = [
                ((cx + side * rx * 0.02, top_y - ry * 0.18), (cx + side * rx * 0.18, top_y - ry * 0.54)),
                ((cx + side * rx * 0.32, top_y - ry * 0.22), (cx + side * rx * 0.58, top_y - ry * 0.56)),
                ((outer_x + side * rx * 0.02, top_y - ry * 0.28), (outer_x + side * rx * 0.52, top_y - ry * 0.54)),
                ((outer_x + side * rx * 0.08, top_y - ry * 0.02), (outer_x + side * rx * 0.42, top_y - ry * 0.14)),
            ]
            for p0, p1 in spikes:
                dl.polygon([
                    (p0[0], p0[1] - int(S * 0.011)),
                    p1,
                    (p0[0], p0[1] + int(S * 0.011)),
                ], fill=(32, 26, 28, 255))
            # Short lower wispy lashes
            dl.arc(
                (cx - rx * 0.72, cy + ry * 0.20, cx + rx * 0.72, bot_y + ry * 0.08),
                start=20, end=160, fill=(58, 48, 50, 210), width=int(S * 0.008),
            )
            for lx_off in (-0.30, 0.05, 0.38):
                lx = cx + side * rx * lx_off
                dl.line((lx, bot_y + ry * 0.02, lx + side * rx * 0.06, bot_y + ry * 0.26), fill=(48, 40, 42, 210), width=int(S * 0.007))
            # Double-lid crease
            dl.arc(
                (cx - rx * 0.65, top_y - ry * 0.72, cx + rx * 0.65, top_y + ry * 0.10),
                start=205, end=335, fill=(78, 62, 64, 175), width=int(S * 0.006),
            )
            # Thin soft slightly-tilted brows matching girl_face.webp
            by = top_y - ry * 1.48
            dl.line(
                [(inner_x + side * rx * 0.08, by - ry * 0.18), (outer_x - side * rx * 0.14, by + ry * 0.12)],
                fill=(46, 38, 38, 240), width=int(S * 0.009),
            )

    white.save(p_white)
    iris.save(p_iris)
    lashes.save(p_lashes)
    p_ver.write_text(FACES_STYLE_VERSION + "\n", encoding="utf-8")
    print(f"[FACE_MASTER:{char}] Saved 2048px {FACES_STYLE_VERSION} -> {base}")
    return {"white": p_white, "iris": p_iris, "lashes": p_lashes}


def _draw_mouth(draw: ImageDraw.ImageDraw, mouth: str, S: int, char: str) -> None:
    cx, cy = S * 0.50, S * 0.742
    ink = (42, 32, 34, 255)
    lw = max(4, int(S * 0.009))
    if mouth == "neutral":
        if char == "hero":
            # Minimal flat/slightly-downturned mouth from Hero_face.webp
            draw.arc((cx - S * 0.058, cy - S * 0.004, cx + S * 0.058, cy + S * 0.042), 198, 342, fill=ink, width=lw)
        else:
            # Tiny cute ^ mouth from girl_face.webp
            draw.line(
                [(cx - S * 0.032, cy + S * 0.008), (cx, cy - S * 0.010), (cx + S * 0.032, cy + S * 0.008)],
                fill=ink, width=lw, joint="curve",
            )
    elif mouth == "smile":
        draw.arc((cx - S * 0.070, cy - S * 0.038, cx + S * 0.070, cy + S * 0.038), 15, 165, fill=ink, width=lw)
    elif mouth == "open_talk":
        w, h = S * 0.050, S * 0.044
        draw.rounded_rectangle((cx - w, cy - h * 0.65, cx + w, cy + h), radius=h * 0.6, fill=(168, 72, 78, 255), outline=ink, width=lw)
        draw.chord((cx - w * 0.75, cy + h * 0.08, cx + w * 0.75, cy + h * 1.15), 180, 360, fill=(238, 128, 134, 255))
    elif mouth == "shock_o":
        w, h = S * 0.038, S * 0.050
        draw.ellipse((cx - w, cy - h * 0.55, cx + w, cy + h * 0.85), fill=(154, 62, 72, 255), outline=ink, width=lw)
    elif mouth == "smug_cat":
        r = S * 0.032
        draw.arc((cx - r * 1.9, cy - r * 0.7, cx + r * 0.05, cy + r * 0.9), 15, 168, fill=ink, width=lw)
        draw.arc((cx - r * 0.05, cy - r * 0.7, cx + r * 1.9, cy + r * 0.9), 12, 165, fill=ink, width=lw)
    elif mouth == "sad_wobble":
        pts = [
            (cx - S * 0.058, cy + S * 0.018),
            (cx - S * 0.028, cy - S * 0.008),
            (cx, cy + S * 0.016),
            (cx + S * 0.028, cy - S * 0.008),
            (cx + S * 0.058, cy + S * 0.018),
        ]
        draw.line(pts, fill=ink, width=lw, joint="curve")


def _draw_blush(img: Image.Image, S: int, strength: float) -> None:
    if strength <= 0.01:
        return
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(175 * max(0.0, min(1.0, strength)))
    for cx in (S * 0.255, S * 0.745):
        cy = S * 0.605
        rx, ry = S * 0.095, S * 0.048
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 118, 134, a))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=S * 0.028))
    # Subtle anime blush hatch lines
    hd = ImageDraw.Draw(layer)
    ha = int(130 * max(0.0, min(1.0, strength)))
    for cx in (S * 0.255, S * 0.745):
        cy = S * 0.605
        for dx in (-S * 0.036, 0.0, S * 0.036):
            hd.line((cx + dx - 8, cy + 16, cx + dx + 8, cy - 16), fill=(235, 86, 108, ha), width=max(3, int(S * 0.005)))
    img.alpha_composite(layer)


def _draw_tears(img: Image.Image, S: int, strength: float) -> None:
    if strength <= 0.01:
        return
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    a = int(185 * max(0.0, min(1.0, strength)))
    for cx in (S * 0.29, S * 0.71):
        d.rounded_rectangle(
            (cx - S * 0.018, S * 0.54, cx + S * 0.018, S * 0.69),
            radius=S * 0.014,
            fill=(176, 224, 255, a),
        )
        d.ellipse((cx - S * 0.009, S * 0.56, cx + S * 0.003, S * 0.63), fill=(255, 255, 255, min(255, a + 40)))
    layer = layer.filter(ImageFilter.GaussianBlur(radius=S * 0.004))
    img.alpha_composite(layer)


def _preset_params(preset: str) -> dict[str, Any]:
    return {
        "neutral": {"blink": 0.0, "squint": 0.0, "brow_tilt": 0.0, "mouth": "neutral", "blush": 0.0, "tears": 0.0, "happy_arcs": False},
        "happy":   {"blink": 0.0, "squint": 0.0, "brow_tilt": -0.2, "mouth": "smile", "blush": 0.35, "tears": 0.0, "happy_arcs": True},
        "shock":   {"blink": 0.0, "squint": -0.35, "brow_tilt": -0.5, "mouth": "shock_o", "blush": 0.0, "tears": 0.0, "happy_arcs": False},
        "smug":    {"blink": 0.0, "squint": 0.42, "brow_tilt": 0.35, "mouth": "smug_cat", "blush": 0.15, "tears": 0.0, "happy_arcs": False},
        "sad":     {"blink": 0.0, "squint": 0.25, "brow_tilt": -0.65, "mouth": "sad_wobble", "blush": 0.0, "tears": 0.9, "happy_arcs": False},
        "blush":   {"blink": 0.0, "squint": 0.12, "brow_tilt": -0.25, "mouth": "open_talk", "blush": 1.0, "tears": 0.0, "happy_arcs": False},
    }.get(preset, {"blink": 0.0, "squint": 0.0, "brow_tilt": 0.0, "mouth": "neutral", "blush": 0.0, "tears": 0.0, "happy_arcs": False})


def compose_face_frame(
    char: str,
    preset: str = "neutral",
    pupil_dx: float = 0.0,
    pupil_dy: float = 0.0,
    blink: float | None = None,
    mouth: str | None = None,
    blush: float | None = None,
    tears: float | None = None,
    faces_dir: Path | None = None,
    out_size: int = COMP_SIZE,
) -> Image.Image:
    """Composite a FacePlate RGBA PNG strictly clipping iris inside the white sclera mask."""
    layers = generate_master_layers(char, faces_dir=faces_dir, force=False)
    white = Image.open(layers["white"]).convert("RGBA")
    iris = Image.open(layers["iris"]).convert("RGBA")
    lashes = Image.open(layers["lashes"]).convert("RGBA")
    S = white.size[0]
    skin = SKIN_COLORS.get(char, SKIN_COLORS["hero"])
    params = _preset_params(preset)

    b_val = params["blink"] if blink is None else float(blink)
    m_val = params["mouth"] if mouth is None else mouth
    bl_val = params["blush"] if blush is None else float(blush)
    if char == "girl" and blush is None and preset in ("neutral", "smug", "happy"):
        bl_val = max(bl_val, 0.55)
    tr_val = params["tears"] if tears is None else float(tears)
    sq_val = float(params["squint"])

    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    if params["happy_arcs"] and b_val < 0.9:
        # Happy closed ^ ^ arcs
        d = ImageDraw.Draw(canvas)
        lw = max(8, int(S * 0.022))
        for cx, cy in _eye_centers(S):
            rx, ry = S * 0.11, S * 0.075
            d.arc((cx - rx, cy - ry * 0.4, cx + rx, cy + ry * 1.4), start=195, end=345, fill=(32, 24, 28, 255), width=lw)
    else:
        # Base sclera + iris shifted strictly INSIDE the sclera alpha mask
        dx_px = int(pupil_dx * S * 0.042)
        dy_px = int(pupil_dy * S * 0.032)
        shifted_iris = ImageChops.offset(iris, dx_px, dy_px)
        eye_comp = white.copy()
        eye_mask = white.split()[3]
        eye_comp.paste(shifted_iris, (0, 0), ImageChops.multiply(shifted_iris.split()[3], eye_mask))

        # Skin-colored eyelids (blink / squint / angry \ / or sad / \)
        lid_drop = max(0.0, min(1.0, max(b_val, sq_val * 0.65)))
        if lid_drop > 0.01 or abs(params["brow_tilt"]) > 0.01:
            lid_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lid_layer)
            lc, rc = _eye_centers(S)
            rx, ry = S * 0.145, S * 0.145
            for side, (cx, cy) in ((-1, lc), (1, rc)):
                top = cy - ry
                close_y = top + (2.0 * ry) * lid_drop
                tilt_px = params["brow_tilt"] * S * 0.022 * side
                if lid_drop > 0.01:
                    poly = [
                        (cx - rx, top - S * 0.04),
                        (cx + rx, top - S * 0.04),
                        (cx + rx, close_y - tilt_px),
                        (cx - rx, close_y + tilt_px),
                    ]
                    ld.polygon(poly, fill=skin)
                    ld.line((cx - rx * 0.85, close_y + tilt_px, cx + rx * 0.85, close_y - tilt_px), fill=(32, 24, 28, 255), width=max(6, int(S * 0.018)))
            eye_comp.paste(lid_layer, (0, 0), ImageChops.multiply(lid_layer.split()[3], eye_mask))

        canvas.alpha_composite(eye_comp)
        if b_val < 0.82:
            canvas.alpha_composite(lashes)

    _draw_blush(canvas, S, bl_val)
    _draw_tears(canvas, S, tr_val)
    _draw_mouth(ImageDraw.Draw(canvas), m_val, S, char)

    if out_size != S:
        canvas = canvas.resize((out_size, out_size), Image.Resampling.LANCZOS)
    return canvas


def _detect_feature_boxes(alpha_img: Image.Image) -> dict[str, tuple[int, int, int, int]]:
    """Auto-detect overall face artwork bbox, eye band, and mouth box from a transparent RGBA PNG."""
    W, H = alpha_img.size
    bbox = alpha_img.getbbox()
    if bbox is None:
        return {
            "all": (int(W * 0.2), int(H * 0.25), int(W * 0.8), int(H * 0.8)),
            "left_eye": (int(W * 0.22), int(H * 0.36), int(W * 0.45), int(H * 0.56)),
            "right_eye": (int(W * 0.55), int(H * 0.36), int(W * 0.78), int(H * 0.56)),
            "mouth": (int(W * 0.42), int(H * 0.65), int(W * 0.58), int(H * 0.76)),
        }
    x0, y0, x1, y1 = bbox
    fw = max(1, x1 - x0)
    fh = max(1, y1 - y0)
    # Find row gap separating upper eyes/brows from lower mouth.
    # Scan strictly in the LOWER band (68%..92% height) so inter-eye/brow gaps never fool split_y!
    px = alpha_img.load()
    min_density = 10**9
    split_y = int(y0 + fh * 0.78)
    y_lo = int(y0 + fh * 0.68)
    y_hi = min(y1 - 1, int(y0 + fh * 0.92))
    gap_rows: list[int] = []
    for y in range(y_lo, max(y_lo + 1, y_hi)):
        d = sum(1 for x in range(x0, x1, max(1, fw // 64)) if px[x, y] > 30)
        if d == 0:
            gap_rows.append(y)
        if d < min_density:
            min_density = d
            split_y = y
    if gap_rows:
        split_y = gap_rows[len(gap_rows) // 2]

    # Refine mouth bbox strictly inside the CENTRAL 46% width below split_y
    # so _erase_rect(mb) can MATHEMATICALLY NEVER touch either eye!
    mid_x = (x0 + x1) // 2
    mx_lo = max(x0, int(mid_x - fw * 0.23))
    mx_hi = min(x1, int(mid_x + fw * 0.23))
    lower = alpha_img.crop((mx_lo, split_y, mx_hi, y1))
    lb = lower.getbbox()
    if lb is not None and (lb[3] - lb[1]) < fh * 0.24:
        mouth_box = (mx_lo + lb[0], split_y + lb[1], mx_lo + lb[2], split_y + lb[3])
    else:
        mouth_box = (int(mid_x - fw * 0.08), int(y0 + fh * 0.84), int(mid_x + fw * 0.08), int(y0 + fh * 0.92))

    # Eye band strictly above split_y
    eye_top = y0
    eye_bot = max(y0 + 10, split_y - int(fh * 0.02))
    left_crop = alpha_img.crop((x0, eye_top, mid_x, eye_bot)).getbbox()
    right_crop = alpha_img.crop((mid_x, eye_top, x1, eye_bot)).getbbox()
    l_eye = (x0 + left_crop[0], eye_top + left_crop[1], x0 + left_crop[2], eye_top + left_crop[3]) if left_crop else (x0, eye_top, mid_x, eye_bot)
    r_eye = (mid_x + right_crop[0], eye_top + right_crop[1], mid_x + right_crop[2], eye_top + right_crop[3]) if right_crop else (mid_x, eye_top, x1, eye_bot)
    return {"all": bbox, "left_eye": l_eye, "right_eye": r_eye, "mouth": mouth_box}


def build_custom_face_variants(char: str, src_png: Path, faces_dir: Path | None = None) -> list[Path]:
    """Generate all 6 emotions + blink + talk strictly on top of the user's real hero_face/girl_face PNG."""
    root = Path(faces_dir or config.FACES_DIR)
    sdir = root / char / "states"
    sdir.mkdir(parents=True, exist_ok=True)

    base = Image.open(src_png).convert("RGBA")
    W, H = base.size
    boxes = _detect_feature_boxes(base.split()[3])
    ax0, ay0, ax1, ay1 = boxes["all"]
    fw = max(1, ax1 - ax0)
    fh = max(1, ay1 - ay0)
    le = boxes["left_eye"]
    re_ = boxes["right_eye"]
    mb = boxes["mouth"]
    mcx = (mb[0] + mb[2]) * 0.5
    mcy = (mb[1] + mb[3]) * 0.5
    mw = max(fw * 0.14, mb[2] - mb[0])
    lw = max(2, int(round(fw * 0.011)))  # matches original thin anime line weight!
    ink = (48, 36, 36, 240)
    skin = SKIN_COLORS.get(char, (246, 206, 180, 255))

    def _erase_rect(img: Image.Image, box: tuple[int, int, int, int], pad_x: float = 0.25, pad_y: float = 0.35) -> None:
        x0, y0, x1, y1 = box
        px = int((x1 - x0) * pad_x)
        py = int((y1 - y0) * pad_y)
        r = (max(0, x0 - px), max(0, y0 - py), min(W, x1 + px), min(H, y1 + py))
        # Clear alpha strictly inside the mouth/eye area so underlying R6 skin color shows cleanly!
        clear_m = Image.new("L", (r[2] - r[0], r[3] - r[1]), 0)
        a_ch = img.split()[3]
        a_ch.paste(clear_m, (r[0], r[1]))
        img.putalpha(a_ch)

    def _add_soft_blush(img: Image.Image, strength: float = 0.55, hatches: bool = True) -> None:
        bl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(bl)
        for eb in (le, re_):
            ecx = (eb[0] + eb[2]) * 0.5
            ecy = eb[3] + fh * 0.085
            rx = max(12, (eb[2] - eb[0]) * 0.56)
            ry = max(8, fh * 0.068)
            d.ellipse((ecx - rx, ecy - ry, ecx + rx, ecy + ry), fill=(244, 128, 146, int(135 * strength)))
        bl = bl.filter(ImageFilter.GaussianBlur(radius=max(6.0, fw * 0.032)))
        if hatches:
            hd = ImageDraw.Draw(bl)
            hlw = max(1, int(round(fw * 0.0055)))
            for eb in (le, re_):
                ecx = (eb[0] + eb[2]) * 0.5
                ecy = eb[3] + fh * 0.085
                for off in (-0.18, 0.0, 0.18):
                    hx = ecx + (eb[2] - eb[0]) * off
                    hd.line((hx - fw * 0.012, ecy + fh * 0.025, hx + fw * 0.012, ecy - fh * 0.025),
                            fill=(226, 98, 118, int(165 * strength)), width=hlw)
        img.alpha_composite(bl)

    def _add_delicate_tears(img: Image.Image) -> None:
        tl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        td = ImageDraw.Draw(tl)
        for eb in (le, re_):
            ecx = (eb[0] + eb[2]) * 0.5
            ew = max(10, eb[2] - eb[0])
            # Soft pale moisture gleam along lower iris
            gy = eb[3] - (eb[3] - eb[1]) * 0.24
            td.ellipse((ecx - ew * 0.22, gy - fh * 0.018, ecx + ew * 0.22, gy + fh * 0.016),
                       fill=(230, 244, 255, 160))
            # Thin translucent vertical tear streak running softly down cheek
            sx = ecx + (ew * 0.16 if eb == le else -ew * 0.16)
            sy0 = eb[3] - fh * 0.01
            sy1 = eb[3] + fh * 0.24
            td.line((sx, sy0, sx, sy1), fill=(195, 228, 255, 130), width=max(3, int(round(fw * 0.018))))
            td.line((sx, sy0, sx, sy1 - fh * 0.03), fill=(255, 255, 255, 175), width=max(1, int(round(fw * 0.006))))
        tl = tl.filter(ImageFilter.GaussianBlur(radius=max(1.5, fw * 0.006)))
        img.alpha_composite(tl)

    written: list[Path] = []

    def _save(name: str, im: Image.Image) -> None:
        p = sdir / f"{name}.png"
        im.save(p)
        written.append(p)

    # 1) neutral: EXACT untouched hero_face.png / girl_face.png
    _save("neutral", base.copy())

    # 2) blush: original eyes & mouth + soft rosy gradient blush + 3 delicate hatches
    im_blush = base.copy()
    _add_soft_blush(im_blush, strength=0.82, hatches=True)
    _save("blush", im_blush)

    def _eye_only_box(img_alpha: Image.Image, eb: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        """Return eye bbox strictly BELOW the native eyebrow (preserves hero's double-slit brow!)."""
        ex0, ey0, ex1, ey1 = eb
        eh = max(1, ey1 - ey0)
        ew = max(1, ex1 - ex0)
        px = img_alpha.load()
        # Look for a transparent horizontal gap separating brow (top) from eye (below)
        scan_lo = ey0 + int(eh * 0.14)
        scan_hi = ey0 + int(eh * 0.56)
        gap_rows: list[int] = []
        for y in range(scan_lo, max(scan_lo + 1, scan_hi)):
            cnt = sum(1 for x in range(ex0, ex1, max(1, ew // 32)) if px[x, y] > 30)
            if cnt == 0:
                gap_rows.append(y)
        if gap_rows:
            # Start right after the gap so native brow is 100% untouched
            return (ex0, gap_rows[-1] + 1, ex1, ey1)
        # Fallback if brow/lash are close without a blank row
        if eh > fw * 0.22:
            return (ex0, ey0 + int(eh * 0.30), ex1, ey1)
        return eb

    def _erase_alpha_rect(img: Image.Image, r: tuple[int, int, int, int]) -> None:
        rx0, ry0, rx1, ry1 = max(0, r[0]), max(0, r[1]), min(W, r[2]), min(H, r[3])
        if rx1 <= rx0 or ry1 <= ry0:
            return
        clear_m = Image.new("L", (rx1 - rx0, ry1 - ry0), 0)
        a_ch = img.split()[3]
        a_ch.paste(clear_m, (rx0, ry0))
        img.putalpha(a_ch)

    base_alpha = base.split()[3]
    le_eye = _eye_only_box(base_alpha, le)
    re_eye = _eye_only_box(base_alpha, re_)

    # 3) smug: erase upper eye slice (strictly below brow!) to PURE alpha=0 (NO beige patch!) + thin dark eyelid line
    im_smug = base.copy()
    smug_cuts: list[tuple[tuple[int, int, int, int], int]] = []
    for eob in (le_eye, re_eye):
        ew = max(1, eob[2] - eob[0])
        eh = max(1, eob[3] - eob[1])
        y_cut = int(eob[1] + eh * 0.42)
        _erase_alpha_rect(im_smug, (eob[0] - int(ew * 0.06), eob[1] - 1, eob[2] + int(ew * 0.06), y_cut))
        smug_cuts.append((eob, y_cut))
    sd = ImageDraw.Draw(im_smug)
    # Level both upper eyelid lines slightly for clean symmetry
    common_cut = int(round(sum(c[1] for c in smug_cuts) * 0.5))
    for (eob, _yc) in smug_cuts:
        ew = max(1, eob[2] - eob[0])
        sd.line((eob[0] + int(ew * 0.04), common_cut, eob[2] - int(ew * 0.04), common_cut),
                fill=ink, width=max(2, int(round(lw * 1.15))))
    _erase_rect(im_smug, mb, pad_x=0.35, pad_y=0.55)
    md = ImageDraw.Draw(im_smug)
    md.arc((mcx - mw * 0.55, mcy - fh * 0.055, mcx + mw * 0.65, mcy + fh * 0.032), start=12, end=152, fill=ink, width=lw)
    _save("smug", im_smug)

    # 4) sad: original eyes + subtle moisture gleam + delicate translucent tear streaks + gentle thin frown (NO www!)
    im_sad = base.copy()
    _add_delicate_tears(im_sad)
    _erase_rect(im_sad, mb, pad_x=0.35, pad_y=0.55)
    md = ImageDraw.Draw(im_sad)
    md.arc((mcx - mw * 0.48, mcy - fh * 0.012, mcx + mw * 0.48, mcy + fh * 0.068), start=205, end=335, fill=ink, width=lw)
    _save("sad", im_sad)

    # 5) shock: original eyes with crisp subtle inner pinpoint gleam + small muted dusty-rose open mouth (NO neon-red pill!)
    im_shock = base.copy()
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    for eb in (le_eye, re_eye):
        ecx = (eb[0] + eb[2]) * 0.5
        ecy = (eb[1] + eb[3]) * 0.54
        hr = max(2, int(round(fw * 0.011)))
        hd.ellipse((ecx - hr, ecy - hr, ecx + hr, ecy + hr), fill=(255, 255, 255, 240))
    im_shock.alpha_composite(hl)
    _erase_rect(im_shock, mb, pad_x=0.35, pad_y=0.55)
    md = ImageDraw.Draw(im_shock)
    rx = max(5, mw * 0.24)
    ry = max(6, fh * 0.044)
    md.ellipse((mcx - rx, mcy - ry * 0.7, mcx + rx, mcy + ry * 0.9),
               fill=(186, 114, 118, 225), outline=(62, 42, 42, 235), width=max(1, int(round(lw * 0.85))))
    _save("shock", im_shock)

    # 6) happy: erase ONLY eyes below native brows to PURE alpha=0 (brows 100% preserved!),
    #    and draw BOTH smiling arcs strictly at ONE shared horizontal Y (girl placed lower so both show under bang!)
    im_happy = base.copy()
    for eob in (le_eye, re_eye):
        _erase_rect(im_happy, eob, pad_x=0.10, pad_y=0.06)
    _erase_rect(im_happy, mb, pad_x=0.35, pad_y=0.55)
    _add_soft_blush(im_happy, strength=0.42, hatches=False)
    hd = ImageDraw.Draw(im_happy)
    alw = max(3, int(round(lw * 1.55)))
    arc_t = 0.67 if char == "girl" else 0.54
    common_ecy = sum(eob[1] + (eob[3] - eob[1]) * arc_t for eob in (le_eye, re_eye)) * 0.5
    common_erx = max(12.0, sum((eob[2] - eob[0]) * 0.42 for eob in (le_eye, re_eye)) * 0.5)
    common_ery = max(7.0, sum((eob[3] - eob[1]) * 0.34 for eob in (le_eye, re_eye)) * 0.5)
    for eob in (le_eye, re_eye):
        ecx = (eob[0] + eob[2]) * 0.5
        hd.arc((ecx - common_erx, common_ecy - common_ery, ecx + common_erx, common_ecy + common_ery),
               start=200, end=340, fill=ink, width=alw)
    hd.arc((mcx - mw * 0.54, mcy - fh * 0.050, mcx + mw * 0.54, mcy + fh * 0.036), start=20, end=160, fill=ink, width=lw)
    _save("happy", im_happy)

    # 7) blink: relaxed closed thin arcs (keeps native brows & mouth intact, pure alpha=0 erasure!)
    im_blink = base.copy()
    for eob in (le_eye, re_eye):
        _erase_rect(im_blink, eob, pad_x=0.10, pad_y=0.06)
    bd = ImageDraw.Draw(im_blink)
    common_bcy = sum(eob[1] + (eob[3] - eob[1]) * 0.62 for eob in (le_eye, re_eye)) * 0.5
    common_bery = max(6.0, sum((eob[3] - eob[1]) * 0.22 for eob in (le_eye, re_eye)) * 0.5)
    for eob in (le_eye, re_eye):
        ecx = (eob[0] + eob[2]) * 0.5
        bd.arc((ecx - common_erx, common_bcy - common_bery, ecx + common_erx, common_bcy + common_bery),
               start=18, end=162, fill=ink, width=max(3, int(round(lw * 1.4))))
    _save("blink", im_blink)

    # 8) talk: untouched original eyes & brows + alpha=0 mouth erase + thin delicate natural speaking mouth
    im_talk = base.copy()
    _erase_rect(im_talk, mb, pad_x=0.35, pad_y=0.55)
    td = ImageDraw.Draw(im_talk)
    rx = max(4, mw * 0.28)
    ry = max(3, fh * 0.026)
    td.ellipse((mcx - rx, mcy - ry * 0.45, mcx + rx, mcy + ry * 0.85),
               fill=(152, 98, 104, 190), outline=ink, width=max(1, int(round(lw * 0.85))))
    _save("talk", im_talk)

    # Extra animation aliases so storyboard/handler never falls back to missing files
    for alias, src_name in (
        ("half_blink", "blink"),
        ("look_left", "neutral"),
        ("look_right", "neutral"),
        ("look_up", "neutral"),
        ("shock_step1", "neutral"),
        ("shock_step2", "shock"),
    ):
        p_dst = sdir / f"{alias}.png"
        p_dst.write_bytes((sdir / f"{src_name}.png").read_bytes())
        written.append(p_dst)

    # Mark this directory as derived from custom Drive face PNG
    (root / char / "_style_version.txt").write_text(f"custom:{src_png.name}\n", encoding="utf-8")
    print(f"[FACE_CUSTOM:{char}] Built {len(written)} variants from {src_png} (size={W}x{H}) -> {sdir}")
    return written


def _find_custom_face_from_manifest(char: str) -> Path | None:
    """Resolve hero_face.png / girl_face.png from asset_manifest.json if present."""
    import json

    key = f"{char}_face"
    if config.MANIFEST_PATH.is_file():
        try:
            mf = json.loads(config.MANIFEST_PATH.read_text(encoding="utf-8"))
            info = mf.get("assets", {}).get(key, {})
            if info.get("found") and info.get("path"):
                p = Path(info["path"])
                if p.is_file():
                    return p
        except Exception:
            pass
    # Direct fallback check inside ASSET_ROOT/faces/
    cand = config.ASSET_ROOT / "faces" / f"{char}_face.png"
    return cand if cand.is_file() else None


def generate_all_face_states(faces_dir: Path | None = None, force: bool = False) -> dict[str, list[Path]]:
    """Generate 6 preset PNGs + blink/talk/intermediate states for hero & girl.

    ALWAYS prefers the user's real hero_face.png / girl_face.png from Google Drive!
    """
    root = Path(faces_dir or config.FACES_DIR)
    out: dict[str, list[Path]] = {}
    for char in ("hero", "girl"):
        custom_src = _find_custom_face_from_manifest(char)
        if custom_src is not None:
            out[char] = build_custom_face_variants(char, custom_src, faces_dir=root)
            continue
        generate_master_layers(char, faces_dir=root, force=force)
        sdir = root / char / "states"
        sdir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for preset in config.FACE_PRESETS:
            p = sdir / f"{preset}.png"
            compose_face_frame(char, preset=preset, faces_dir=root).save(p)
            written.append(p)
        extras = {
            "blink": {"preset": "neutral", "blink": 1.0},
            "half_blink": {"preset": "neutral", "blink": 0.55},
            "talk": {"preset": "neutral", "mouth": "open_talk"},
            "look_left": {"preset": "neutral", "pupil_dx": -0.75},
            "look_right": {"preset": "neutral", "pupil_dx": 0.75},
            "look_up": {"preset": "neutral", "pupil_dy": -0.65},
            "shock_step1": {"preset": "neutral", "squint": 0.0, "mouth": "neutral"},
            "shock_step2": {"preset": "neutral", "mouth": "open_talk", "pupil_dy": -0.25},
        }
        for name, kw in extras.items():
            p = sdir / f"{name}.png"
            compose_face_frame(char, faces_dir=root, **{k: v for k, v in kw.items() if k != "squint"}).save(p)
            written.append(p)
        out[char] = written
    return out


def generate_cloth_textures(out_dir: Path | None = None) -> dict[str, Path]:
    """Generate detailed 1024px R6 clothing textures (hoodie folds / cafe cardigan)."""
    dest = Path(out_dir or config.TEXTURES_DIR)
    dest.mkdir(parents=True, exist_ok=True)
    S = 1024

    # 1) Hero dark slate-navy hoodie with subtle fabric weave, folds, drawstring & kangaroo pocket
    hoodie = Image.new("RGBA", (S, S), (38, 46, 62, 255))
    hd = ImageDraw.Draw(hoodie)
    # Soft vertical fold shading
    for i in range(0, S, 18):
        tone = int(8 * math.sin(i * 0.055))
        c = (max(0, 38 + tone), max(0, 46 + tone), max(0, 62 + tone), 255)
        hd.line((i, 0, i + 12, S), fill=c, width=10)
    # Fine woven noise lines
    for y in range(0, S, 6):
        hd.line((0, y, S, y), fill=(28, 34, 48, 38), width=1)
    # Center collar shadow + drawstrings
    hd.rounded_rectangle((S * 0.30, 0, S * 0.70, S * 0.14), radius=48, fill=(24, 30, 42, 255))
    hd.line((S * 0.42, S * 0.09, S * 0.40, S * 0.36), fill=(224, 224, 228, 255), width=10)
    hd.line((S * 0.58, S * 0.09, S * 0.60, S * 0.36), fill=(224, 224, 228, 255), width=10)
    # Kangaroo pocket with stitched edges
    hd.polygon(
        [(S * 0.22, S * 0.56), (S * 0.78, S * 0.56), (S * 0.84, S * 0.86), (S * 0.16, S * 0.86)],
        fill=(32, 39, 54, 255),
        outline=(20, 25, 36, 255),
        width=6,
    )
    hd.line((S * 0.19, S * 0.60, S * 0.81, S * 0.60), fill=(72, 84, 108, 120), width=3)
    # Ribbed hem
    for x in range(0, S, 16):
        hd.rectangle((x, S * 0.90, x + 8, S), fill=(28, 34, 46, 255))
    p_hero = dest / "hero_hoodie.png"
    hoodie.save(p_hero)

    # 2) Girl cream/sage knit cardigan over shirt (pairs cleanly with apron.glb)
    girl = Image.new("RGBA", (S, S), (228, 214, 200, 255))
    gd = ImageDraw.Draw(girl)
    for x in range(0, S, 14):
        shade = int(10 * math.sin(x * 0.08))
        gd.line((x, 0, x, S), fill=(228 + shade, 214 + shade, 200 + shade, 255), width=7)
    for y in range(0, S, 12):
        gd.line((0, y, S, y), fill=(198, 182, 166, 52), width=2)
    # Inner white blouse collar
    gd.polygon([(S * 0.34, 0), (S * 0.66, 0), (S * 0.50, S * 0.22)], fill=(252, 250, 246, 255), outline=(182, 174, 166, 255), width=4)
    # Ribbed buttons
    for by in (S * 0.30, S * 0.44, S * 0.58, S * 0.72):
        gd.ellipse((S * 0.485, by - 11, S * 0.515, by + 11), fill=(116, 82, 62, 255))
    # Subtle warm hem
    gd.rectangle((0, S * 0.91, S, S), fill=(208, 192, 176, 255))
    p_girl = dest / "girl_outfit.png"
    girl.save(p_girl)

    return {"hero_hoodie": p_hero, "girl_outfit": p_girl}


def generate_2d_cards(out_dir: Path | None = None) -> dict[str, Path]:
    """Generate Pillow 2D sticky notes, terrible stick-figure drawings, and $1.40 bank card."""
    dest = Path(out_dir or config.CARDS_DIR)
    dest.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}

    # Yellow sticky notes
    notes = {
        "sticky_note_ghost.png": "You look like a\nstarving Victorian\nghost. Eat.",
        "sticky_note_carrots.png": "Still too skinny.\nEat the carrots too.",
        "sticky_note_thanks.png": "Thanks, Grandma!\nBest chef in\nthe building.",
        "sticky_note_lunch.png": "Still skinny.\nEat your lunch.",
    }
    f_note = _load_font(54)
    for fname, text in notes.items():
        img = Image.new("RGBA", (768, 768), (255, 232, 112, 255))
        d = ImageDraw.Draw(img)
        # Tape strip at top
        d.rectangle((260, 0, 508, 62), fill=(240, 235, 210, 195))
        # Subtle shadow bottom bar
        d.rectangle((0, 742, 768, 768), fill=(224, 196, 78, 255))
        d.multiline_text((64, 160), text, font=f_note, fill=(44, 34, 24, 255), spacing=22)
        if "thanks" in fname:
            # Terrible stick-figure drawing
            cx, cy = 540, 560
            d.ellipse((cx - 32, cy - 110, cx + 32, cy - 46), outline=(44, 34, 24, 255), width=8)
            d.line((cx, cy - 46, cx, cy + 56), fill=(44, 34, 24, 255), width=8)
            d.line((cx - 56, cy - 12, cx + 56, cy - 18), fill=(44, 34, 24, 255), width=8)
            d.line((cx, cy + 56, cx - 44, cy + 128), fill=(44, 34, 24, 255), width=8)
            d.line((cx, cy + 56, cx + 44, cy + 128), fill=(44, 34, 24, 255), width=8)
        p = dest / fname
        img.save(p)
        out[fname] = p

    def _add_card_shadow(base_img: Image.Image, box: tuple[int, int, int, int], radius: int = 38) -> Image.Image:
        sh = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        x0, y0, x1, y1 = box
        sd.rounded_rectangle((x0 + 12, y0 + 18, x1 + 12, y1 + 18), radius=radius, fill=(0, 0, 0, 135))
        sh = sh.filter(ImageFilter.GaussianBlur(radius=18))
        sh.alpha_composite(base_img)
        return sh

    # All 2D full-frame cards placed strictly inside YouTube Shorts Safe Zone:
    # X: 10%-82% (108..885 px), Y: 15%-52% (288..998 px) — clears buttons & ~63% Y subtitles!
    # Bank account card: $1.40
    card = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    b_box = (132, 390, 864, 830)
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle(b_box, radius=42, fill=(22, 26, 38, 240), outline=(120, 152, 198, 235), width=6)
    cd.text((190, 445), "CHECKING BALANCE", font=_load_font(36), fill=(158, 176, 204, 255))
    cd.text((190, 525), "$1.40", font=_load_font(148), fill=(255, 112, 112, 255))
    cd.text((190, 725), "Tap water & sleep early.", font=_load_font(32), fill=(214, 222, 235, 225))
    p_bank = dest / "card_bank_140.png"
    _add_card_shadow(card, b_box, radius=42).save(p_bank)
    out["card_bank_140.png"] = p_bank

    # Calendar card: Day 1 -> Day 60
    cal = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    c_box = (128, 308, 868, 968)
    cld = ImageDraw.Draw(cal)
    cld.rounded_rectangle(c_box, radius=40, fill=(248, 246, 240, 245), outline=(44, 52, 68, 255), width=7)
    cld.rounded_rectangle((128, 308, 868, 438), radius=40, fill=(214, 68, 72, 255))
    cld.rectangle((128, 390, 868, 438), fill=(214, 68, 72, 255))
    cld.text((200, 344), "DAY 1  ->  DAY 60", font=_load_font(56), fill=(255, 255, 255, 255))
    gx0, gy0, cw, ch = 178, 476, 108, 78
    for r in range(5):
        for c in range(6):
            cx0, cy0 = gx0 + c * cw, gy0 + r * ch
            cld.rectangle((cx0, cy0, cx0 + cw - 12, cy0 + ch - 12), fill=(255, 255, 255, 255), outline=(186, 182, 174, 255), width=2)
            cld.line((cx0 + 16, cy0 + 12, cx0 + cw - 28, cy0 + ch - 24), fill=(224, 68, 68, 240), width=6)
            cld.line((cx0 + cw - 28, cy0 + 12, cx0 + 16, cy0 + ch - 24), fill=(224, 68, 68, 240), width=6)
    cld.text((186, 892), "60 days in a row. Never missed once.", font=_load_font(31), fill=(44, 48, 58, 255))
    p_cal = dest / "card_calendar_60.png"
    _add_card_shadow(cal, c_box, radius=40).save(p_cal)
    out["card_calendar_60.png"] = p_cal

    # First real paycheck stub: $450.00
    pay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    p_box = (118, 408, 876, 858)
    pd = ImageDraw.Draw(pay)
    pd.rounded_rectangle(p_box, radius=26, fill=(236, 244, 232, 245), outline=(64, 118, 78, 255), width=6)
    pd.line((150, 492, 844, 492), fill=(64, 118, 78, 180), width=3)
    pd.text((162, 434), "PAYCHECK  #001", font=_load_font(38), fill=(42, 86, 56, 255))
    pd.text((162, 522), "PAY TO:  HERO", font=_load_font(32), fill=(44, 52, 48, 235))
    pd.text((162, 590), "$450.00", font=_load_font(142), fill=(36, 138, 68, 255))
    pd.text((162, 772), "Memo: Cake + Groceries for 4B", font=_load_font(32), fill=(58, 72, 62, 235))
    p_pay = dest / "card_paycheck_450.png"
    _add_card_shadow(pay, p_box, radius=26).save(p_pay)
    out["card_paycheck_450.png"] = p_pay

    return out


def generate_all(faces_dir: Path | None = None, tex_dir: Path | None = None, cards_dir: Path | None = None, force: bool = True) -> None:
    states = generate_all_face_states(faces_dir=faces_dir, force=force)
    cloth = generate_cloth_textures(out_dir=tex_dir)
    cards = generate_2d_cards(out_dir=cards_dir)
    print(f"[FACES] hero={len(states['hero'])} states, girl={len(states['girl'])} states -> {faces_dir or config.FACES_DIR}")
    print(f"[CLOTH] {list(cloth.keys())} -> {tex_dir or config.TEXTURES_DIR}")
    print(f"[CARDS] {list(cards.keys())} -> {cards_dir or config.CARDS_DIR}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate 3-layer anime FacePlate layers, cloth textures, and 2D cards")
    ap.add_argument("--faces-dir", default=str(config.FACES_DIR))
    ap.add_argument("--textures-dir", default=str(config.TEXTURES_DIR))
    ap.add_argument("--cards-dir", default=str(config.CARDS_DIR))
    ap.add_argument("--force", action="store_true", default=True, help="Regenerate master white/iris/lashes PNGs even if present")
    args = ap.parse_args()
    generate_all(Path(args.faces_dir), Path(args.textures_dir), Path(args.cards_dir), force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
