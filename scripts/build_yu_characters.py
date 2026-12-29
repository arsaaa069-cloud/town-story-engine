"""Build the 3 clean cartoon R6 characters for `yellow_umbrella` (reference-matched style):
  - hero_bucket_yu : Classic smooth R6 in iconic green-white bucket hat, crisp 2D dark-green hoodie
                     (white drawstrings, kangaroo pocket, cuffs), charcoal pants, sneakers w/ white soles,
                     and crisp high-contrast 2D cartoon faces shifted slightly below hat brim.
  - maya           : Classic smooth R6 (Tsumazi / reference style): vibrant plum-burgundy 2D hoodie
                     (cream neck collar, white drawstrings, kangaroo pocket), indigo jeans, cream sneakers,
                     warm chestnut stylized 3D hair, yellow cross hair clip, light neck headphones,
                     and crisp expressive 2D cartoon faces with rosy blush & lashes.
  - father         : Slightly taller/wider classic R6 (height 1.18): crisp 2D slate-gray jacket/shirt,
                     dark work pants & boots, neat olive knit beanie, thick dark-brown mustache,
                     and clean stern/sad 2D cartoon faces.

All geometry uses Roblox space (x right, y up, -z forward, studs) matching hero_bucket/avatar.json.
Leaves all 33 built-in characters and original `hero_bucket` completely untouched.
"""
import copy
import json
import math
import os
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_AV = os.path.join(ROOT, "assets", "avatars_classic")
SRC_HERO = os.path.join(BASE_AV, "hero_bucket")
ATLAS_W, ATLAS_H = 2048, 1024


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex_f(h):
    r, g, b = _hex(h)
    return [round(r / 255.0, 5), round(g / 255.0, 5), round(b / 255.0, 5)]


def _clamp_u8(arr):
    return np.clip(arr, 0, 255).astype(np.uint8)


def _rasterize_part_atlas(parts, painter_fn, out_path, seed=11):
    """Paint a razor-crisp 2048x1024 R6 body.png using exact part triangle 3D coords -> UV space."""
    rng = np.random.default_rng(seed)
    canvas = np.zeros((ATLAS_H, ATLAS_W, 4), dtype=np.float32)
    grain = rng.normal(0.0, 1.0, (ATLAS_H, ATLAS_W)).astype(np.float32)

    for pname in ("Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg"):
        p = parts[pname]
        V = np.asarray(p["verts"], dtype=np.float32)
        N = np.asarray(p["normals"], dtype=np.float32)
        UV = np.asarray(p["uvs"], dtype=np.float32)
        for tri in p["faces"]:
            i0, i1, i2 = tri
            x0, y0 = UV[i0, 0] * ATLAS_W, UV[i0, 1] * ATLAS_H
            x1, y1 = UV[i1, 0] * ATLAS_W, UV[i1, 1] * ATLAS_H
            x2, y2 = UV[i2, 0] * ATLAS_W, UV[i2, 1] * ATLAS_H
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-6:
                continue
            bx0 = max(0, int(math.floor(min(x0, x1, x2))) - 1)
            bx1 = min(ATLAS_W - 1, int(math.ceil(max(x0, x1, x2))) + 1)
            by0 = max(0, int(math.floor(min(y0, y1, y2))) - 1)
            by1 = min(ATLAS_H - 1, int(math.ceil(max(y0, y1, y2))) + 1)
            if bx1 < bx0 or by1 < by0:
                continue
            xs = np.arange(bx0, bx1 + 1, dtype=np.float32) + 0.5
            ys = np.arange(by0, by1 + 1, dtype=np.float32) + 0.5
            gx, gy = np.meshgrid(xs, ys)
            w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
            w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
            w2 = 1.0 - w0 - w1
            mask = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
            if not np.any(mask):
                continue
            lx = w0 * V[i0, 0] + w1 * V[i1, 0] + w2 * V[i2, 0]
            ly = w0 * V[i0, 1] + w1 * V[i1, 1] + w2 * V[i2, 1]
            lz = w0 * V[i0, 2] + w1 * V[i1, 2] + w2 * V[i2, 2]
            nx = w0 * N[i0, 0] + w1 * N[i1, 0] + w2 * N[i2, 0]
            ny = w0 * N[i0, 1] + w1 * N[i1, 1] + w2 * N[i2, 1]
            nz = w0 * N[i0, 2] + w1 * N[i1, 2] + w2 * N[i2, 2]
            sub_g = grain[by0:by1 + 1, bx0:bx1 + 1]
            rgb = painter_fn(pname, lx, ly, lz, nx, ny, nz, sub_g)
            dst = canvas[by0:by1 + 1, bx0:bx1 + 1]
            dst[mask, :3] = rgb[mask, :3]
            dst[mask, 3] = 255.0

    im = Image.fromarray(_clamp_u8(canvas), "RGBA")
    arr = np.asarray(im, dtype=np.uint8).copy()
    bg_fill = arr[arr[:, :, 3] > 0]
    mean_rgb = bg_fill[:, :3].mean(axis=0).astype(np.uint8) if len(bg_fill) else np.array([40, 45, 50], np.uint8)
    empty = arr[:, :, 3] == 0
    arr[empty, :3] = mean_rgb
    arr[empty, 3] = 255
    painted = (canvas[:, :, 3] > 0)
    rgb_work = arr[:, :, :3].astype(np.float32)
    for _ in range(4):
        p_pad = np.pad(painted, 1, mode="constant", constant_values=False)
        c_pad = np.pad(rgb_work, ((1, 1), (1, 1), (0, 0)), mode="edge")
        acc = np.zeros_like(rgb_work)
        cnt = np.zeros(painted.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb = p_pad[1 + dy:1 + dy + ATLAS_H, 1 + dx:1 + dx + ATLAS_W]
            acc += c_pad[1 + dy:1 + dy + ATLAS_H, 1 + dx:1 + dx + ATLAS_W] * nb[:, :, None]
            cnt += nb
        fill = (~painted) & (cnt > 0)
        rgb_work[fill] = acc[fill] / cnt[fill, None]
        painted = painted | fill
    out_arr = np.zeros((ATLAS_H, ATLAS_W, 4), dtype=np.uint8)
    out_arr[:, :, :3] = _clamp_u8(rgb_work)
    out_arr[:, :, 3] = 255
    Image.fromarray(out_arr, "RGBA").save(out_path)


def _make_hero_painter():
    """Crisp flat-cartoon dark-green hoodie + drawstrings + kangaroo pocket + dark pants + sneakers."""
    c_main = np.array(_hex("#256644"), dtype=np.float32)
    c_dk = np.array(_hex("#194830"), dtype=np.float32)
    c_line = np.array(_hex("#123020"), dtype=np.float32)
    c_draw = np.array(_hex("#f6f7f4"), dtype=np.float32)
    c_aglet = np.array(_hex("#c8ccd2"), dtype=np.float32)
    c_skin = np.array(_hex("#f5cd46"), dtype=np.float32)
    c_pants = np.array(_hex("#2a2f3a"), dtype=np.float32)
    c_seam = np.array(_hex("#191d24"), dtype=np.float32)
    c_shoe = np.array(_hex("#2c3340"), dtype=np.float32)
    c_sole = np.array(_hex("#ebeef2"), dtype=np.float32)
    c_lace = np.array(_hex("#e6ebf0"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        tex = g * 1.4
        front = nz < -0.35
        if pname == "Torso":
            out[:] = c_main + tex[:, :, None]
            # Ribbed darker hem band
            out[ly < -0.78] = c_dk + tex[ly < -0.78, None] * 0.5
            out[np.abs(ly + 0.78) < 0.025] = c_line
            # Neck collar scoop + yellow skin V
            neck_v = front & (ly > 0.66) & (np.abs(lx) < (ly - 0.62) * 0.95)
            out[neck_v] = c_skin
            collar_rim = front & (ly > 0.58) & (~neck_v) & (np.abs(lx) < (ly - 0.48) * 1.15)
            out[collar_rim] = c_dk
            # Crisp white drawstrings (reference style!)
            d_l = front & (np.abs(lx + 0.22) < 0.030) & (ly > 0.14) & (ly < 0.68)
            d_r = front & (np.abs(lx - 0.22) < 0.030) & (ly > 0.22) & (ly < 0.68)
            out[d_l | d_r] = c_draw
            out[front & (np.abs(lx + 0.22) < 0.034) & (ly > 0.07) & (ly <= 0.14)] = c_aglet
            out[front & (np.abs(lx - 0.22) < 0.034) & (ly > 0.15) & (ly <= 0.22)] = c_aglet
            # Clean front kangaroo pocket outline (trapezoid)
            top_w = 0.46 + np.clip((-0.14 - ly), 0.0, 0.58) * 0.36
            in_pkt = front & (ly > -0.72) & (ly < -0.14) & (np.abs(lx) < top_w)
            out[in_pkt] = c_main * 0.93
            # Crisp pocket seam outline
            edge_top = front & (np.abs(ly + 0.14) < 0.028) & (np.abs(lx) < 0.48)
            edge_bot = front & (np.abs(ly + 0.72) < 0.028) & (np.abs(lx) < 0.68)
            edge_side = front & (ly > -0.72) & (ly < -0.14) & (np.abs(np.abs(lx) - top_w) < 0.028)
            out[edge_top | edge_bot | edge_side] = c_line
        elif "Arm" in pname:
            out[:] = c_main + tex[:, :, None]
            # Crisp vertical cuff & sleeve rib
            out[(ly < -0.34) & (ly >= -0.52)] = c_dk
            out[np.abs(ly + 0.34) < 0.025] = c_line
            out[np.abs(ly + 0.52) < 0.025] = c_line
            out[ly < -0.52] = c_skin
        else:
            out[:] = c_pants + tex[:, :, None]
            # Side & pocket clean seam lines
            out[front & (ly > 0.68) & (np.abs(ly - 0.68) < 0.025)] = c_seam
            # Clean dark sneakers with crisp white soles & laces!
            out[ly < -0.44] = c_shoe
            out[np.abs(ly + 0.44) < 0.026] = c_seam
            lace = front & (ly < -0.50) & (ly > -0.74) & (np.abs(lx) < 0.24) & (np.abs(np.sin(ly * 34.0)) < 0.24)
            out[lace] = c_lace
            out[ly < -0.78] = c_sole
            out[np.abs(ly + 0.78) < 0.022] = c_seam
        return np.clip(out, 0, 255)

    return paint


def _make_maya_painter():
    """Crisp flat-cartoon plum-burgundy hoodie + cream collar + indigo jeans + cream sneakers."""
    c_main = np.array(_hex("#872c4d"), dtype=np.float32)
    c_dk = np.array(_hex("#611d36"), dtype=np.float32)
    c_line = np.array(_hex("#421223"), dtype=np.float32)
    c_cream = np.array(_hex("#f7f1e6"), dtype=np.float32)
    c_draw = np.array(_hex("#faf7f2"), dtype=np.float32)
    c_skin = np.array(_hex("#f7d4bc"), dtype=np.float32)
    c_jean = np.array(_hex("#38507a"), dtype=np.float32)
    c_jean_dk = np.array(_hex("#263857"), dtype=np.float32)
    c_stitch = np.array(_hex("#c8a878"), dtype=np.float32)
    c_sneak = np.array(_hex("#f2ede4"), dtype=np.float32)
    c_trim = np.array(_hex("#cfbcc0"), dtype=np.float32)
    c_sole = np.array(_hex("#dcd6cc"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        tex = g * 1.3
        front = nz < -0.35
        if pname == "Torso":
            out[:] = c_main + tex[:, :, None]
            out[ly < -0.78] = c_dk
            out[np.abs(ly + 0.78) < 0.025] = c_line
            # Cream inner sweater collar triangle peeking cleanly at neck
            neck_c = front & (ly > 0.60) & (np.abs(lx) < (ly - 0.56) * 1.1)
            out[neck_c] = c_cream
            neck_s = front & (ly > 0.78) & (np.abs(lx) < 0.24)
            out[neck_s] = c_skin
            # Crisp white drawstrings
            d_l = front & (np.abs(lx + 0.20) < 0.028) & (ly > 0.16) & (ly < 0.66)
            d_r = front & (np.abs(lx - 0.20) < 0.028) & (ly > 0.24) & (ly < 0.66)
            out[d_l | d_r] = c_draw
            # Tiny cute cream heart/star dot at drawstring center
            star = front & ((lx ** 2 + (ly - 0.06) ** 2) < 0.065 ** 2)
            out[star] = c_cream
            # Clean front kangaroo pocket
            pw = 0.44 + np.clip((-0.16 - ly), 0.0, 0.56) * 0.34
            in_pkt = front & (ly > -0.72) & (ly < -0.16) & (np.abs(lx) < pw)
            out[in_pkt] = c_main * 0.92
            e_t = front & (np.abs(ly + 0.16) < 0.026) & (np.abs(lx) < 0.45)
            e_b = front & (np.abs(ly + 0.72) < 0.026) & (np.abs(lx) < 0.64)
            e_s = front & (ly > -0.72) & (ly < -0.16) & (np.abs(np.abs(lx) - pw) < 0.026)
            out[e_t | e_b | e_s] = c_line
        elif "Arm" in pname:
            out[:] = c_main + tex[:, :, None]
            out[(ly < -0.36) & (ly >= -0.54)] = c_cream
            out[np.abs(ly + 0.36) < 0.025] = c_line
            out[np.abs(ly + 0.54) < 0.025] = c_trim
            out[ly < -0.54] = c_skin
        else:
            out[:] = c_jean + tex[:, :, None]
            out[front & (ly > 0.62) & (np.abs(ly - 0.62) < 0.026)] = c_stitch
            out[front & (np.abs(lx) > 0.44) & (ly > -0.50)] = c_jean_dk
            # Rolled denim cuff
            out[(ly < -0.44) & (ly >= -0.54)] = c_jean * 1.18
            # Clean light cream sneakers
            out[ly < -0.54] = c_sneak
            out[front & (ly < -0.60) & (ly > -0.76) & (np.abs(lx) < 0.24) & (np.abs(np.sin(ly * 34.0)) < 0.22)] = c_trim
            out[ly < -0.82] = c_sole
        return np.clip(out, 0, 255)

    return paint


def _make_father_painter():
    """Clean classic R6 slate-gray zip jacket/shirt + work trousers + dark boots."""
    c_main = np.array(_hex("#596370"), dtype=np.float32)
    c_dk = np.array(_hex("#3e4652"), dtype=np.float32)
    c_line = np.array(_hex("#262b33"), dtype=np.float32)
    c_shirt = np.array(_hex("#d9dce0"), dtype=np.float32)
    c_skin = np.array(_hex("#e8bf9e"), dtype=np.float32)
    c_pants = np.array(_hex("#323842"), dtype=np.float32)
    c_boot = np.array(_hex("#4a372a"), dtype=np.float32)
    c_sole = np.array(_hex("#261d17"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        tex = g * 1.4
        front = nz < -0.35
        if pname == "Torso":
            out[:] = c_main + tex[:, :, None]
            out[ly < -0.78] = c_dk
            out[np.abs(ly + 0.78) < 0.025] = c_line
            # Inner light shirt scoop + jacket collar
            sh_v = front & (ly > 0.62) & (np.abs(lx) < 0.30)
            out[sh_v] = c_shirt
            nk_v = front & (ly > 0.80) & (np.abs(lx) < 0.24)
            out[nk_v] = c_skin
            # Clean front jacket placket & snap buttons
            out[front & (np.abs(lx) < 0.11) & (ly < 0.62)] = c_dk
            out[front & (np.abs(lx) < 0.022) & (ly < 0.62)] = c_line
            for by in (-0.52, -0.14, 0.24, 0.56):
                out[front & ((lx - 0.02) ** 2 + (ly - by) ** 2 < 0.042 ** 2)] = c_shirt
            # Crisp chest & lower pockets
            for px0, px1, py0, py1 in ((-0.78, -0.26, -0.58, -0.24), (0.26, 0.78, -0.58, -0.24),
                                        (-0.74, -0.26, 0.14, 0.42), (0.26, 0.74, 0.14, 0.42)):
                out[front & (lx > px0) & (lx < px1) & (ly > py0) & (ly < py1)] = c_main * 0.90
                out[front & (lx > px0) & (lx < px1) & (np.abs(ly - py1) < 0.030)] = c_line
        elif "Arm" in pname:
            out[:] = c_main + tex[:, :, None]
            out[(ly < -0.38) & (ly >= -0.54)] = c_dk
            out[np.abs(ly + 0.38) < 0.025] = c_line
            out[ly < -0.54] = c_skin
        else:
            out[:] = c_pants + tex[:, :, None]
            out[ly < -0.36] = c_boot
            out[np.abs(ly + 0.36) < 0.026] = c_line
            out[ly < -0.80] = c_sole
        return np.clip(out, 0, 255)

    return paint


def _make_cartoon_face(path, style="hero", expr="neutral"):
    """Draw razor-sharp, high-contrast reference-style 2D Roblox cartoon face decal (512x512 RGBA)."""
    sz = 512
    im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    # Shift hero face down slightly so green-white bucket hat brim never hides brows/eyes!
    dy = 42 if style == "hero" else 14
    ink = (22, 16, 16, 255)

    if style == "maya":
        # Soft warm rosy blush cheeks (matches screen1/screen2/screen3 sweetness!)
        bl = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bl)
        bd.ellipse([96, 246 + dy, 192, 294 + dy], fill=(242, 132, 146, 128))
        bd.ellipse([320, 246 + dy, 416, 294 + dy], fill=(242, 132, 146, 128))
        bl = bl.filter(ImageFilter.GaussianBlur(radius=14))
        im = Image.alpha_composite(im, bl)

    dr = ImageDraw.Draw(im)
    lw_brow = 11 if style != "father" else 17
    brow_col = (56, 32, 20, 255) if style == "maya" else ((48, 36, 30, 255) if style == "father" else ink)

    # Eyes (large, crisp, expressive like reference screenshots!)
    for side, ex in ((-1, 184), (1, 328)):
        ey = 216 + dy
        if style == "maya":
            if expr == "sad":
                # Expressive gently half-closed sad eyes w/ crisp lashes + catchlight
                dr.pieslice([ex - 32, ey - 18, ex + 32, ey + 38], 10, 170, fill=ink)
                dr.arc([ex - 38, ey - 24, ex + 38, ey + 28], 195, 345, fill=ink, width=9)
                dr.ellipse([ex - 14, ey + 2, ex - 2, ey + 14], fill=(255, 255, 255, 255))
            else:
                dr.ellipse([ex - 30, ey - 32, ex + 30, ey + 34], fill=ink)
                dr.ellipse([ex - 16, ey - 22, ex + 2, ey - 4], fill=(255, 255, 255, 255))
                dr.ellipse([ex + 6, ey + 8, ex + 16, ey + 18], fill=(255, 255, 255, 220))
                # Cute winged upper lash
                dr.arc([ex - 36, ey - 36, ex + 36, ey + 18], 192, 348, fill=ink, width=9)
                tip_x = ex + side * 38
                dr.line([(ex + side * 26, ey - 16), (tip_x, ey - 24)], fill=ink, width=7)
        elif style == "hero":
            if expr == "sad":
                dr.ellipse([ex - 26, ey - 22, ex + 26, ey + 32], fill=ink)
                dr.ellipse([ex - 14, ey - 12, ex + 2, ey + 4], fill=(255, 255, 255, 255))
                # Tiny glistening wet tear highlight
                tx0, tx1 = sorted((ex + side * 12, ex + side * 24))
                dr.ellipse([tx0, ey + 24, tx1, ey + 38], fill=(165, 222, 255, 240))
            elif expr == "shock":
                dr.ellipse([ex - 32, ey - 36, ex + 32, ey + 36], fill=(255, 255, 255, 255), outline=ink, width=7)
                dr.ellipse([ex - 13, ey - 16, ex + 13, ey + 14], fill=ink)
                dr.ellipse([ex - 7, ey - 10, ex + 1, ey - 2], fill=(255, 255, 255, 255))
            else:
                dr.ellipse([ex - 26, ey - 30, ex + 26, ey + 30], fill=ink)
                dr.ellipse([ex - 14, ey - 20, ex + 2, ey - 4], fill=(255, 255, 255, 255))
                dr.ellipse([ex + 6, ey + 8, ex + 14, ey + 16], fill=(255, 255, 255, 210))
        else:  # father: warm stern eyes + tired under-eye lines
            dr.ellipse([ex - 22, ey - 22, ex + 22, ey + 26], fill=ink)
            dr.ellipse([ex - 10, ey - 14, ex + 2, ey - 2], fill=(255, 255, 255, 235))
            dr.arc([ex - 28, ey + 14, ex + 28, ey + 48], 18, 162, fill=(142, 98, 76, 185), width=6)

    # Eyebrows (expressive clear silhouettes!)
    by = 160 + dy
    if expr == "sad":
        dr.line([(146, by + 18), (218, by - 14)], fill=brow_col, width=lw_brow)
        dr.line([(294, by - 14), (366, by + 18)], fill=brow_col, width=lw_brow)
    elif expr == "worried":
        dr.line([(148, by + 12), (218, by - 8)], fill=brow_col, width=lw_brow)
        dr.line([(294, by - 8), (364, by + 12)], fill=brow_col, width=lw_brow)
    elif expr == "angry":
        dr.line([(144, by - 12), (222, by + 16)], fill=brow_col, width=lw_brow + 2)
        dr.line([(290, by + 16), (368, by - 12)], fill=brow_col, width=lw_brow + 2)
    elif expr == "shock":
        dr.arc([146, by - 36, 222, by + 12], 195, 345, fill=brow_col, width=lw_brow)
        dr.arc([290, by - 36, 366, by + 12], 195, 345, fill=brow_col, width=lw_brow)
    elif expr == "happy":
        dr.arc([148, by - 18, 220, by + 20], 195, 345, fill=brow_col, width=lw_brow)
        dr.arc([292, by - 18, 364, by + 20], 195, 345, fill=brow_col, width=lw_brow)
    else:
        dr.arc([148, by - 10, 220, by + 18], 195, 345, fill=brow_col, width=lw_brow)
        dr.arc([292, by - 10, 364, by + 18], 195, 345, fill=brow_col, width=lw_brow)

    # Mouths (clean bold shapes matching reference screens!)
    my = 294 + dy
    if style == "father":
        my = 316 + dy
    if expr == "happy":
        dr.pieslice([204, my - 22, 308, my + 48], 5, 175, fill=(78, 24, 30, 255), outline=ink, width=8)
        dr.pieslice([222, my + 12, 290, my + 42], 10, 170, fill=(230, 112, 122, 255))
        dr.line([(212, my + 12), (300, my + 12)], fill=(252, 252, 252, 255), width=10)
    elif expr == "shock":
        dr.ellipse([222, my - 18, 290, my + 44], fill=(82, 24, 30, 255), outline=ink, width=9)
        dr.pieslice([234, my + 12, 278, my + 38], 10, 170, fill=(232, 112, 122, 255))
    elif expr == "angry":
        dr.rectangle([216, my - 4, 296, my + 24], fill=(250, 250, 250, 255), outline=ink, width=8)
        dr.line([(218, my + 10), (294, my + 10)], fill=ink, width=5)
    elif expr == "sad":
        dr.arc([212, my - 2, 300, my + 46], 195, 345, fill=ink, width=10)
    elif expr == "worried":
        dr.arc([220, my - 4, 292, my + 32], 195, 345, fill=ink, width=9)
    else:
        dr.arc([212, my - 22, 300, my + 34], 15, 165, fill=ink, width=10)

    im.save(path)


class _MeshBuilder:
    def __init__(self):
        self.verts, self.normals, self.uvs, self.faces = [], [], [], []

    def add_sphere(self, center, radii, seg_u=16, seg_v=12):
        cx, cy, cz = center
        rx, ry, rz = radii
        base = len(self.verts)
        for iv in range(seg_v + 1):
            phi = math.pi * iv / seg_v
            sp, cp = math.sin(phi), math.cos(phi)
            for iu in range(seg_u + 1):
                th = 2.0 * math.pi * iu / seg_u
                ct, st = math.cos(th), math.sin(th)
                nx, ny, nz = sp * ct, cp, sp * st
                self.verts.append([round(cx + rx * nx, 5), round(cy + ry * ny, 5), round(cz + rz * nz, 5)])
                ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                self.normals.append([round(nx / ln, 4), round(ny / ln, 4), round(nz / ln, 4)])
                self.uvs.append([round(iu / seg_u, 5), round(iv / seg_v, 5)])
        stride = seg_u + 1
        for iv in range(seg_v):
            for iu in range(seg_u):
                a = base + iv * stride + iu
                b = a + 1
                c = a + stride + 1
                d = a + stride
                self.faces.append([a, d, b])
                self.faces.append([b, d, c])

    def add_tube(self, spine_pts, radii_pts, seg_c=10, cap_ends=True):
        base = len(self.verts)
        n = len(spine_pts)
        for i in range(n):
            p = np.asarray(spine_pts[i], dtype=np.float64)
            p_prev = np.asarray(spine_pts[max(0, i - 1)], dtype=np.float64)
            p_next = np.asarray(spine_pts[min(n - 1, i + 1)], dtype=np.float64)
            t = p_next - p_prev
            tn = np.linalg.norm(t)
            t = t / tn if tn > 1e-6 else np.array([0.0, 1.0, 0.0])
            up = np.array([0.0, 0.0, 1.0]) if abs(t[2]) < 0.85 else np.array([1.0, 0.0, 0.0])
            side = np.cross(t, up)
            side /= np.linalg.norm(side) or 1.0
            up2 = np.cross(side, t)
            rr = radii_pts[i]
            rx, ry = (rr, rr) if isinstance(rr, (int, float)) else rr
            for j in range(seg_c + 1):
                a = 2.0 * math.pi * j / seg_c
                ca, sa = math.cos(a), math.sin(a)
                off = side * (rx * ca) + up2 * (ry * sa)
                nv = side * ca + up2 * sa
                nv /= np.linalg.norm(nv) or 1.0
                pt = p + off
                self.verts.append([round(float(pt[0]), 5), round(float(pt[1]), 5), round(float(pt[2]), 5)])
                self.normals.append([round(float(nv[0]), 4), round(float(nv[1]), 4), round(float(nv[2]), 4)])
                self.uvs.append([round(j / seg_c, 5), round(i / max(1, n - 1), 5)])
        stride = seg_c + 1
        for i in range(n - 1):
            for j in range(seg_c):
                a = base + i * stride + j
                b = a + 1
                c = a + stride + 1
                d = a + stride
                self.faces.append([a, b, d])
                self.faces.append([b, c, d])
        if cap_ends and n >= 2:
            for end_idx, flip in ((0, True), (n - 1, False)):
                cp = spine_pts[end_idx]
                ci = len(self.verts)
                self.verts.append([round(cp[0], 5), round(cp[1], 5), round(cp[2], 5)])
                self.normals.append([0.0, 1.0 if not flip else -1.0, 0.0])
                self.uvs.append([0.5, 0.5])
                ring = base + end_idx * stride
                for j in range(seg_c):
                    a, b = ring + j, ring + j + 1
                    self.faces.append([ci, b, a] if flip else [ci, a, b])

    def build_dict(self, acc_id, name, part, texture, tint=(1.0, 1.0, 1.0)):
        return {
            "id": acc_id, "name": name, "part": part, "texture": texture,
            "tint": [float(c) for c in tint],
            "verts": self.verts, "normals": self.normals, "uvs": self.uvs, "faces": self.faces,
        }


def _solid_tex(path, c_base, c_hi=None, stripe=None, size=256):
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    rng = np.random.default_rng(7)
    b = np.array(_hex(c_base), dtype=np.float32)
    h = np.array(_hex(c_hi or c_base), dtype=np.float32)
    ys = np.linspace(0.0, 1.0, size)[:, None]
    col = np.broadcast_to(b[None, None, :] * (1.0 - ys[:, :, None] * 0.35) + h[None, None, :] * (ys[:, :, None] * 0.35), (size, size, 3)).copy()
    if stripe == "rib":
        xs = np.linspace(0.0, 1.0, size)[None, :]
        col += np.sin(xs * 2.0 * math.pi * 16.0)[:, :, None] * 10.0
    elif stripe == "wave":
        xs = np.linspace(0.0, 1.0, size)[None, :]
        col += np.sin(xs * 2.0 * math.pi * 10.0 + ys * 5.0)[:, :, None] * 10.0
    col += rng.normal(0.0, 2.0, (size, size, 1))
    arr[:, :, :3] = _clamp_u8(col)
    arr[:, :, 3] = 255
    Image.fromarray(arr, "RGBA").save(path)


def _build_maya_accessories(out_dir):
    # Warm chestnut-auburn stylized hair matching screen1/screen2!
    hair_tex = os.path.join(out_dir, "acc_maya_hair.png")
    _solid_tex(hair_tex, "#5c2b12", "#8a4822", stripe="wave")
    hb = _MeshBuilder()
    hb.add_sphere((0.0, 0.34, 0.14), (0.76, 0.59, 0.72), seg_u=18, seg_v=12)
    for sgn in (-1.0, 1.0):
        hb.add_tube([
            (sgn * 0.56, 0.56, 0.04), (sgn * 0.72, 0.28, -0.02),
            (sgn * 0.76, -0.08, 0.02), (sgn * 0.70, -0.44, 0.08),
            (sgn * 0.64, -0.78, 0.12), (sgn * 0.54, -1.04, 0.06),
        ], [(0.18, 0.18), (0.20, 0.18), (0.21, 0.20), (0.19, 0.18), (0.16, 0.15), (0.09, 0.08)], seg_c=10)
        # Airy curtain bangs kept cleanly above brows & eyes!
        hb.add_tube([
            (sgn * 0.24, 0.72, -0.42), (sgn * 0.49, 0.62, -0.50),
            (sgn * 0.65, 0.34, -0.40), (sgn * 0.69, 0.02, -0.26),
        ], [(0.12, 0.09), (0.14, 0.09), (0.13, 0.10), (0.08, 0.08)], seg_c=8)
    for bx in (-0.42, -0.14, 0.14, 0.42):
        sway = math.sin(bx * 5.0) * 0.08
        hb.add_tube([
            (bx, 0.44, 0.46), (bx + sway, 0.04, 0.60),
            (bx - sway * 0.6, -0.36, 0.64), (bx + sway * 0.8, -0.78, 0.60), (bx, -1.08, 0.48),
        ], [(0.24, 0.17), (0.26, 0.19), (0.25, 0.20), (0.22, 0.17), (0.12, 0.09)], seg_c=9)

    # Cute bright-yellow 4-arm cross hair clip (inspired by screen1/screen2!)
    clip_tex = os.path.join(out_dir, "acc_maya_clip.png")
    _solid_tex(clip_tex, "#ffd02c", "#ffe875")
    cb = _MeshBuilder()
    cb.add_tube([(-0.62, 0.56, -0.49), (-0.44, 0.56, -0.57)], [(0.055, 0.03)] * 2, seg_c=8)
    cb.add_tube([(-0.53, 0.66, -0.53), (-0.53, 0.46, -0.53)], [(0.055, 0.03)] * 2, seg_c=8)

    # Sleek light cream/rose-gold over-ear headphones resting lightly on neck
    hp_tex = os.path.join(out_dir, "acc_maya_hp.png")
    _solid_tex(hp_tex, "#ebe2db", "#d9b0b6")
    pb = _MeshBuilder()
    band_pts = []
    for k in range(13):
        a = math.radians(-125 + 250 * (k / 12.0))
        band_pts.append((math.sin(a) * 0.72, 1.05 + math.cos(a) * 0.05, math.cos(a) * 0.62))
    pb.add_tube(band_pts, [(0.068, 0.055)] * len(band_pts), seg_c=8)
    pb.add_sphere((-0.58, 0.94, -0.44), (0.21, 0.19, 0.14), seg_u=12, seg_v=9)
    pb.add_sphere((0.58, 0.94, -0.44), (0.21, 0.19, 0.14), seg_u=12, seg_v=9)

    return [
        hb.build_dict("maya_hair", "Accessory (Chestnut Wavy Hair)", "Head", "acc_maya_hair.png"),
        cb.build_dict("maya_clip", "Accessory (Yellow Cross Clip)", "Head", "acc_maya_clip.png"),
        pb.build_dict("maya_hp", "Accessory (Neck Headphones)", "Torso", "acc_maya_hp.png"),
    ]


def _build_father_accessories(out_dir):
    bn_tex = os.path.join(out_dir, "acc_father_beanie.png")
    _solid_tex(bn_tex, "#364038", "#4d594e", stripe="rib")
    bb = _MeshBuilder()
    bb.add_sphere((0.0, 0.50, 0.0), (0.71, 0.56, 0.71), seg_u=18, seg_v=12)
    cuff_pts = [(math.sin(2.0 * math.pi * k / 20.0) * 0.67, 0.36, math.cos(2.0 * math.pi * k / 20.0) * 0.67) for k in range(21)]
    bb.add_tube(cuff_pts, [(0.115, 0.13)] * len(cuff_pts), seg_c=10, cap_ends=False)

    ms_tex = os.path.join(out_dir, "acc_father_mustache.png")
    _solid_tex(ms_tex, "#2d201a", "#47342b", stripe="rib")
    mb = _MeshBuilder()
    for sgn in (-1.0, 1.0):
        mb.add_tube([
            (sgn * 0.02, -0.04, -0.60), (sgn * 0.18, -0.06, -0.59),
            (sgn * 0.34, -0.13, -0.51), (sgn * 0.42, -0.20, -0.43),
        ], [(0.085, 0.06), (0.10, 0.068), (0.08, 0.056), (0.045, 0.036)], seg_c=9)

    return [
        bb.build_dict("father_beanie", "Accessory (Knit Beanie)", "Head", "acc_father_beanie.png"),
        mb.build_dict("father_mustache", "Accessory (Bushy Mustache)", "Head", "acc_father_mustache.png"),
    ]


def build_all():
    src_data = json.load(open(os.path.join(SRC_HERO, "avatar.json"), encoding="utf-8"))
    os.makedirs(os.path.join(ROOT, "avatars_classic"), exist_ok=True)
    exprs = ("neutral", "happy", "angry", "shock", "worried", "sad")

    # 1) hero_bucket_yu
    hb_dir = os.path.join(BASE_AV, "hero_bucket_yu")
    os.makedirs(os.path.join(hb_dir, "faces"), exist_ok=True)
    hb_data = copy.deepcopy(src_data)
    hb_data["name"] = "hero_bucket_yu"
    hb_data["parts"]["Head"]["color"] = _hex_f("#f5cd46")
    _rasterize_part_atlas(hb_data["parts"], _make_hero_painter(), os.path.join(hb_dir, "body.png"), seed=101)
    shutil.copy2(os.path.join(SRC_HERO, "acc_bucket_hat.png"), os.path.join(hb_dir, "acc_bucket_hat.png"))
    _make_cartoon_face(os.path.join(hb_dir, "face.png"), style="hero", expr="neutral")
    for ex in exprs:
        _make_cartoon_face(os.path.join(hb_dir, "faces", f"{ex}.png"), style="hero", expr=ex)
    json.dump(hb_data, open(os.path.join(hb_dir, "avatar.json"), "w", encoding="utf-8"))
    json.dump(
        {"name": "hero_bucket_yu", "role": "Hero in green-white bucket hat (clean cartoon R6 dark-green 2D hoodie, sneakers)", "height": 1.0},
        open(os.path.join(ROOT, "avatars_classic", "hero_bucket_yu.json"), "w", encoding="utf-8"),
        indent=2,
    )
    print("Built clean R6 hero_bucket_yu/")

    # 2) maya
    m_dir = os.path.join(BASE_AV, "maya")
    os.makedirs(os.path.join(m_dir, "faces"), exist_ok=True)
    m_data = copy.deepcopy(src_data)
    m_data["name"] = "maya"
    m_data["height"] = 0.96
    m_data["parts"]["Head"]["color"] = _hex_f("#f7d4bc")
    _rasterize_part_atlas(m_data["parts"], _make_maya_painter(), os.path.join(m_dir, "body.png"), seed=202)
    _make_cartoon_face(os.path.join(m_dir, "face.png"), style="maya", expr="neutral")
    for ex in exprs:
        _make_cartoon_face(os.path.join(m_dir, "faces", f"{ex}.png"), style="maya", expr=ex)
    m_data["accessories"] = _build_maya_accessories(m_dir)
    json.dump(m_data, open(os.path.join(m_dir, "avatar.json"), "w", encoding="utf-8"))
    json.dump(
        {"name": "maya", "role": "Maya — clean cartoon R6, plum 2D hoodie, jeans, cream sneakers, chestnut hair, yellow cross clip, neck headphones", "height": 0.96},
        open(os.path.join(ROOT, "avatars_classic", "maya.json"), "w", encoding="utf-8"),
        indent=2,
    )
    print("Built clean R6 maya/")

    # 3) father
    f_dir = os.path.join(BASE_AV, "father")
    os.makedirs(os.path.join(f_dir, "faces"), exist_ok=True)
    f_data = copy.deepcopy(src_data)
    f_data["name"] = "father"
    f_data["height"] = 1.18
    f_data["parts"]["Head"]["color"] = _hex_f("#e8bf9e")
    _rasterize_part_atlas(f_data["parts"], _make_father_painter(), os.path.join(f_dir, "body.png"), seed=303)
    _make_cartoon_face(os.path.join(f_dir, "face.png"), style="father", expr="neutral")
    for ex in exprs:
        _make_cartoon_face(os.path.join(f_dir, "faces", f"{ex}.png"), style="father", expr=ex)
    f_data["accessories"] = _build_father_accessories(f_dir)
    json.dump(f_data, open(os.path.join(f_dir, "avatar.json"), "w", encoding="utf-8"))
    json.dump(
        {"name": "father", "role": "Maya's father — tall clean cartoon R6, slate-gray 2D jacket, knit beanie, dark mustache", "height": 1.18},
        open(os.path.join(ROOT, "avatars_classic", "father.json"), "w", encoding="utf-8"),
        indent=2,
    )
    print("Built clean R6 father/")


if __name__ == "__main__":
    build_all()
