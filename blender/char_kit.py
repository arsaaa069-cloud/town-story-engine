"""Reusable R6 character kit (`blender/char_kit.py`) for Town Story Engine.

Provides canonical builders following STYLE_NOTES.md:
  - Vertical rounded-cylinder Head validator/builder (never a sharp cube)
  - Unified natural skin tone enforcement across face, neck, and hands
  - Crisp 2D cartoon face decal generator
  - 2048x1024 R6 clothing atlas + matching roughness atlas (matte cloth 0.82, skin/shoes 0.52)
  - Stylized 3D hair & hat accessories (including Hero brown bangs/hair under striped bucket hat)
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ATLAS_W, ATLAS_H = 2048, 1024

# Single source of truth for natural skin tones (identical on Head, Torso neck, and Hands)
SKIN_TONES = {
    "hero_bucket_yu": "#E6B88A",
    "maya": "#E8BA92",
    "father": "#DBA87E",
}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hex_lin_list(h):
    r, g, b = hex_rgb(h)
    return [round(r / 255.0, 5), round(g / 255.0, 5), round(b / 255.0, 5)]


def clamp_u8(arr):
    return np.clip(arr, 0, 255).astype(np.uint8)


def make_rounded_cylinder_head(radius=0.595, height=1.20, segs_u=24, bevel_rings=4, bevel_r=0.14):
    """Build a classic Roblox rounded vertical cylinder Head mesh in Roblox space (y up, -z forward)."""
    verts, normals, uvs, faces = [], [], [], []
    half_h = height * 0.5
    inner_h = max(0.1, half_h - bevel_r)
    inner_r = max(0.1, radius - bevel_r)

    # Profile points from bottom center -> bottom cap -> side -> top cap -> top center
    profile = [(0.0, -half_h, 0.0, -1.0)]
    for i in range(1, bevel_rings + 1):
        a = -math.pi * 0.5 + (math.pi * 0.5) * (i / bevel_rings)
        pr = inner_r + math.cos(a) * bevel_r
        py = -inner_h + math.sin(a) * bevel_r
        profile.append((pr, py, math.cos(a), math.sin(a)))
    for i in range(bevel_rings + 1):
        a = (math.pi * 0.5) * (i / bevel_rings)
        pr = inner_r + math.cos(a) * bevel_r
        py = inner_h + math.sin(a) * bevel_r
        profile.append((pr, py, math.cos(a), math.sin(a)))
    profile.append((0.0, half_h, 0.0, 1.0))

    n_rings = len(profile)
    for ri, (pr, py, nr, ny) in enumerate(profile):
        for iu in range(segs_u + 1):
            # iu=0 at +z back, halfway at -z front
            th = 2.0 * math.pi * (iu / segs_u)
            st, ct = math.sin(th), math.cos(th)
            vx, vz = pr * st, pr * ct
            nx, nz = nr * st, nr * ct
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            verts.append([round(vx, 5), round(py, 5), round(vz, 5)])
            normals.append([round(nx / ln, 4), round(ny / ln, 4), round(nz / ln, 4)])
            # Cylindrical front-centered UV so face decal sits cleanly on -Z front
            u = 0.5 + (vx / (2.0 * radius)) * 0.85
            v = 0.5 - (py / height) * 0.95
            uvs.append([round(max(0.0, min(1.0, u)), 5), round(max(0.0, min(1.0, v)), 5)])

    stride = segs_u + 1
    for ri in range(n_rings - 1):
        for iu in range(segs_u):
            a = ri * stride + iu
            b = a + 1
            c = a + stride + 1
            d = a + stride
            faces.append([a, b, c])
            faces.append([a, c, d])
    return {"verts": verts, "normals": normals, "uvs": uvs, "faces": faces}


def ensure_rounded_head(head_part):
    """Verify Head part has rounded cylinder geometry (>= 100 verts); rebuild if boxy."""
    verts = head_part.get("verts") or []
    if len(verts) >= 100:
        return head_part
    rebuilt = make_rounded_cylinder_head()
    out = dict(head_part)
    out.update(rebuilt)
    return out


def rasterize_r6_atlas(parts, painter_fn, out_path, rough_path=None, seed=11):
    """Paint crisp 2048x1024 R6 body.png (and optional body_rough.png) via exact 3D->UV mapping."""
    rng = np.random.default_rng(seed)
    canvas = np.zeros((ATLAS_H, ATLAS_W, 4), dtype=np.float32)
    rcanvas = np.full((ATLAS_H, ATLAS_W), 0.82, dtype=np.float32)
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
            res = painter_fn(pname, lx, ly, lz, nx, ny, nz, sub_g)
            if isinstance(res, tuple):
                rgb, rmap = res
                rcanvas[by0:by1 + 1, bx0:bx1 + 1][mask] = rmap[mask]
            else:
                rgb = res
            dst = canvas[by0:by1 + 1, bx0:bx1 + 1]
            dst[mask, :3] = rgb[mask, :3]
            dst[mask, 3] = 255.0

    im = Image.fromarray(clamp_u8(canvas), "RGBA")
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
    out_arr[:, :, :3] = clamp_u8(rgb_work)
    out_arr[:, :, 3] = 255
    Image.fromarray(out_arr, "RGBA").save(out_path)

    if rough_path:
        r_u8 = clamp_u8(rcanvas * 255.0)
        Image.fromarray(r_u8, "L").save(rough_path)


def make_hero_hoodie_painter(skin_hex=SKIN_TONES["hero_bucket_yu"]):
    """Hero: green hoodie w/ striped bucket-hat chest patch, dark pants, green-black-white sneakers, unified skin."""
    c_main = np.array(hex_rgb("#246a45"), dtype=np.float32)
    c_dk = np.array(hex_rgb("#18482f"), dtype=np.float32)
    c_line = np.array(hex_rgb("#102c1d"), dtype=np.float32)
    c_draw = np.array(hex_rgb("#f7f8f5"), dtype=np.float32)
    c_aglet = np.array(hex_rgb("#c8cdd3"), dtype=np.float32)
    c_skin = np.array(hex_rgb(skin_hex), dtype=np.float32)
    c_pants = np.array(hex_rgb("#262b35"), dtype=np.float32)
    c_seam = np.array(hex_rgb("#161a21"), dtype=np.float32)
    c_shoe_blk = np.array(hex_rgb("#1e232b"), dtype=np.float32)
    c_shoe_grn = np.array(hex_rgb("#2a804f"), dtype=np.float32)
    c_sole = np.array(hex_rgb("#f0f3f7"), dtype=np.float32)
    c_patch_bg = np.array(hex_rgb("#143925"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        rmap = np.full(lx.shape, 0.84, dtype=np.float32)  # matte fabric default (0.75-0.90)
        tex = g * 1.4
        front = nz < -0.35
        if pname == "Torso":
            out[:] = c_main + tex[:, :, None]
            # Ribbed darker hem band
            out[ly < -0.78] = c_dk + tex[ly < -0.78, None] * 0.5
            out[np.abs(ly + 0.78) < 0.025] = c_line
            # Shallow rounded crew-hoodie neckline showing unified natural skin (never sharp LEGO yellow V!)
            neck_skin = front & (ly > 0.76) & (np.abs(lx) < 0.34)
            out[neck_skin] = c_skin
            rmap[neck_skin] = 0.54
            collar_rim = front & (ly > 0.62) & (~neck_skin) & (np.abs(lx) < 0.44)
            out[collar_rim] = c_dk
            # Crisp white drawstrings
            d_l = front & (np.abs(lx + 0.21) < 0.030) & (ly > 0.16) & (ly < 0.68)
            d_r = front & (np.abs(lx - 0.21) < 0.030) & (ly > 0.24) & (ly < 0.68)
            out[d_l | d_r] = c_draw
            out[front & (np.abs(lx + 0.21) < 0.034) & (ly > 0.09) & (ly <= 0.16)] = c_aglet
            out[front & (np.abs(lx - 0.21) < 0.034) & (ly > 0.17) & (ly <= 0.24)] = c_aglet
            # Small signature striped green-white bucket hat chest patch (upper-left chest, viewer's right)
            px0, py0 = 0.52, 0.36
            in_badge = front & ((lx - px0) ** 2 + (ly - py0) ** 2 < 0.17 ** 2)
            out[in_badge] = c_patch_bg
            # Tiny hat crown + brim inside badge with green/white vertical stripes
            hat_crown = front & (np.abs(lx - px0) < 0.095) & (ly >= py0 - 0.02) & (ly <= py0 + 0.085)
            hat_brim = front & (np.abs(lx - px0) < 0.135) & (ly >= py0 - 0.065) & (ly < py0 - 0.015)
            hat_mask = hat_crown | hat_brim
            stripe_w = np.sin((lx - px0) * 52.0) > 0.0
            out[hat_mask & stripe_w] = c_draw
            out[hat_mask & (~stripe_w)] = c_shoe_grn
            # Clean front kangaroo pocket
            top_w = 0.46 + np.clip((-0.14 - ly), 0.0, 0.58) * 0.36
            in_pkt = front & (ly > -0.72) & (ly < -0.14) & (np.abs(lx) < top_w)
            out[in_pkt] = c_main * 0.93
            edge_top = front & (np.abs(ly + 0.14) < 0.028) & (np.abs(lx) < 0.48)
            edge_bot = front & (np.abs(ly + 0.72) < 0.028) & (np.abs(lx) < 0.68)
            edge_side = front & (ly > -0.72) & (ly < -0.14) & (np.abs(np.abs(lx) - top_w) < 0.028)
            out[edge_top | edge_bot | edge_side] = c_line
        elif "Arm" in pname:
            out[:] = c_main + tex[:, :, None]
            out[(ly < -0.34) & (ly >= -0.52)] = c_dk
            out[np.abs(ly + 0.34) < 0.025] = c_line
            out[np.abs(ly + 0.52) < 0.025] = c_line
            hands = ly < -0.52
            out[hands] = c_skin
            rmap[hands] = 0.54
        else:
            out[:] = c_pants + tex[:, :, None]
            out[front & (np.abs(ly - 0.68) < 0.025)] = c_seam
            # Green-black-white sneakers!
            shoe_zone = ly < -0.42
            out[shoe_zone] = c_shoe_blk
            rmap[shoe_zone] = 0.52
            # Green heel/collar & side accent stripe
            grn_band = (ly < -0.42) & (ly >= -0.58)
            out[grn_band] = c_shoe_grn
            grn_side = (ly < -0.58) & (ly >= -0.76) & (np.abs(lx) > 0.28)
            out[grn_side] = c_shoe_grn
            out[np.abs(ly + 0.42) < 0.025] = c_seam
            lace = front & (ly < -0.52) & (ly > -0.76) & (np.abs(lx) < 0.22) & (np.abs(np.sin(ly * 34.0)) < 0.24)
            out[lace] = c_sole
            sole_m = ly < -0.78
            out[sole_m] = c_sole
            out[np.abs(ly + 0.78) < 0.022] = c_seam
        return np.clip(out, 0, 255), rmap

    return paint


def make_maya_hoodie_painter(skin_hex=SKIN_TONES["maya"]):
    """Maya: plum-burgundy 2D hoodie + cream collar + indigo jeans + cream sneakers, unified skin."""
    c_main = np.array(hex_rgb("#872c4d"), dtype=np.float32)
    c_dk = np.array(hex_rgb("#611d36"), dtype=np.float32)
    c_line = np.array(hex_rgb("#421223"), dtype=np.float32)
    c_cream = np.array(hex_rgb("#f7f1e6"), dtype=np.float32)
    c_draw = np.array(hex_rgb("#faf7f2"), dtype=np.float32)
    c_skin = np.array(hex_rgb(skin_hex), dtype=np.float32)
    c_jean = np.array(hex_rgb("#38507a"), dtype=np.float32)
    c_jean_dk = np.array(hex_rgb("#263857"), dtype=np.float32)
    c_stitch = np.array(hex_rgb("#c8a878"), dtype=np.float32)
    c_sneak = np.array(hex_rgb("#f2ede4"), dtype=np.float32)
    c_trim = np.array(hex_rgb("#cfbcc0"), dtype=np.float32)
    c_sole = np.array(hex_rgb("#dcd6cc"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        rmap = np.full(lx.shape, 0.84, dtype=np.float32)
        tex = g * 1.3
        front = nz < -0.35
        if pname == "Torso":
            out[:] = c_main + tex[:, :, None]
            out[ly < -0.78] = c_dk
            out[np.abs(ly + 0.78) < 0.025] = c_line
            neck_c = front & (ly > 0.62) & (np.abs(lx) < (ly - 0.56) * 1.05)
            out[neck_c] = c_cream
            neck_s = front & (ly > 0.78) & (np.abs(lx) < 0.28)
            out[neck_s] = c_skin
            rmap[neck_s] = 0.54
            d_l = front & (np.abs(lx + 0.20) < 0.028) & (ly > 0.16) & (ly < 0.66)
            d_r = front & (np.abs(lx - 0.20) < 0.028) & (ly > 0.24) & (ly < 0.66)
            out[d_l | d_r] = c_draw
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
            hands = ly < -0.54
            out[hands] = c_skin
            rmap[hands] = 0.54
        else:
            out[:] = c_jean + tex[:, :, None]
            out[front & (np.abs(ly - 0.62) < 0.026)] = c_stitch
            out[front & (np.abs(lx) > 0.44) & (ly > -0.50)] = c_jean_dk
            out[(ly < -0.44) & (ly >= -0.54)] = c_jean * 1.18
            shoes = ly < -0.54
            out[shoes] = c_sneak
            rmap[shoes] = 0.52
            out[front & (ly < -0.60) & (ly > -0.76) & (np.abs(lx) < 0.24) & (np.abs(np.sin(ly * 34.0)) < 0.22)] = c_trim
            out[ly < -0.82] = c_sole
        return np.clip(out, 0, 255), rmap

    return paint


def make_father_jacket_painter(skin_hex=SKIN_TONES["father"]):
    """Father: clean classic R6 slate-gray jacket/shirt + work trousers + boots, unified skin."""
    c_main = np.array(hex_rgb("#596370"), dtype=np.float32)
    c_dk = np.array(hex_rgb("#3e4652"), dtype=np.float32)
    c_line = np.array(hex_rgb("#262b33"), dtype=np.float32)
    c_shirt = np.array(hex_rgb("#d9dce0"), dtype=np.float32)
    c_skin = np.array(hex_rgb(skin_hex), dtype=np.float32)
    c_pants = np.array(hex_rgb("#323842"), dtype=np.float32)
    c_boot = np.array(hex_rgb("#4a372a"), dtype=np.float32)
    c_sole = np.array(hex_rgb("#261d17"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        rmap = np.full(lx.shape, 0.84, dtype=np.float32)
        tex = g * 1.4
        front = nz < -0.35
        if pname == "Torso":
            out[:] = c_main + tex[:, :, None]
            out[ly < -0.78] = c_dk
            out[np.abs(ly + 0.78) < 0.025] = c_line
            sh_v = front & (ly > 0.62) & (np.abs(lx) < 0.30)
            out[sh_v] = c_shirt
            nk_v = front & (ly > 0.80) & (np.abs(lx) < 0.24)
            out[nk_v] = c_skin
            rmap[nk_v] = 0.54
            out[front & (np.abs(lx) < 0.11) & (ly < 0.62)] = c_dk
            out[front & (np.abs(lx) < 0.022) & (ly < 0.62)] = c_line
            for by in (-0.52, -0.14, 0.24, 0.56):
                out[front & ((lx - 0.02) ** 2 + (ly - by) ** 2 < 0.042 ** 2)] = c_shirt
            for px0, px1, py0, py1 in ((-0.78, -0.26, -0.58, -0.24), (0.26, 0.78, -0.58, -0.24),
                                        (-0.74, -0.26, 0.14, 0.42), (0.26, 0.74, 0.14, 0.42)):
                out[front & (lx > px0) & (lx < px1) & (ly > py0) & (ly < py1)] = c_main * 0.90
                out[front & (lx > px0) & (lx < px1) & (np.abs(ly - py1) < 0.030)] = c_line
        elif "Arm" in pname:
            out[:] = c_main + tex[:, :, None]
            out[(ly < -0.38) & (ly >= -0.54)] = c_dk
            out[np.abs(ly + 0.38) < 0.025] = c_line
            hands = ly < -0.54
            out[hands] = c_skin
            rmap[hands] = 0.54
        else:
            out[:] = c_pants + tex[:, :, None]
            boots = ly < -0.36
            out[boots] = c_boot
            rmap[boots] = 0.54
            out[np.abs(ly + 0.36) < 0.026] = c_line
            out[ly < -0.80] = c_sole
        return np.clip(out, 0, 255), rmap

    return paint


def should_blink_2d(actor_name, t_now, fps=24.0, blink_frames=3.5):
    """Return True during a short 3-4 frame natural blink every 2.8-4.5s (staggered per actor)."""
    seed = sum((idx + 1) * ord(ch) for idx, ch in enumerate(str(actor_name or "actor")))
    period = 2.85 + (seed % 16) * 0.105  # 2.85s .. 4.425s (strictly within 2.8-4.5s)
    offset = ((seed * 37) % 41) * 0.09
    u = (float(t_now) + offset) % period
    dur = float(blink_frames) / max(1.0, float(fps))  # ~0.146s = 3-4 frames @ 24fps
    return 0.0 <= u < dur


def draw_cartoon_face(path, style="hero", expr="neutral", blink=False):
    """Draw razor-sharp, high-contrast reference-style 2D Roblox cartoon face decal (512x512 RGBA)."""
    sz = 512
    im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    dy = 46 if style == "hero" else 14
    ink = (22, 16, 16, 255)

    if style == "maya":
        bl = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bl)
        bd.ellipse([96, 246 + dy, 192, 294 + dy], fill=(242, 132, 146, 128))
        bd.ellipse([320, 246 + dy, 416, 294 + dy], fill=(242, 132, 146, 128))
        bl = bl.filter(ImageFilter.GaussianBlur(radius=14))
        im = Image.alpha_composite(im, bl)

    dr = ImageDraw.Draw(im)
    lw_brow = 11 if style != "father" else 17
    brow_col = (56, 32, 20, 255) if style == "maya" else ((48, 36, 30, 255) if style == "father" else ink)

    for side, ex in ((-1, 184), (1, 328)):
        ey = 216 + dy
        if blink:
            # Clean closed-eye lash curve preserving character style & skin tone transparency
            if style == "maya":
                dr.arc([ex - 32, ey - 8, ex + 32, ey + 26], 15, 165, fill=ink, width=10)
                tip_x = ex + side * 38
                dr.line([(ex + side * 26, ey + 10), (tip_x, ey + 4)], fill=ink, width=7)
            elif style == "father":
                dr.arc([ex - 26, ey - 4, ex + 26, ey + 22], 15, 165, fill=ink, width=9)
                dr.arc([ex - 28, ey + 14, ex + 28, ey + 48], 18, 162, fill=(142, 98, 76, 185), width=6)
            else:
                dr.arc([ex - 28, ey - 6, ex + 28, ey + 24], 15, 165, fill=ink, width=9)
            continue
        if style == "maya":
            if expr == "sad":
                dr.pieslice([ex - 32, ey - 18, ex + 32, ey + 38], 10, 170, fill=ink)
                dr.arc([ex - 38, ey - 24, ex + 38, ey + 28], 195, 345, fill=ink, width=9)
                dr.ellipse([ex - 14, ey + 2, ex - 2, ey + 14], fill=(255, 255, 255, 255))
            else:
                dr.ellipse([ex - 30, ey - 32, ex + 30, ey + 34], fill=ink)
                dr.ellipse([ex - 16, ey - 22, ex + 2, ey - 4], fill=(255, 255, 255, 255))
                dr.ellipse([ex + 6, ey + 8, ex + 16, ey + 18], fill=(255, 255, 255, 220))
                dr.arc([ex - 36, ey - 36, ex + 36, ey + 18], 192, 348, fill=ink, width=9)
                tip_x = ex + side * 38
                dr.line([(ex + side * 26, ey - 16), (tip_x, ey - 24)], fill=ink, width=7)
        elif style == "hero":
            if expr == "sad":
                dr.ellipse([ex - 26, ey - 22, ex + 26, ey + 32], fill=ink)
                dr.ellipse([ex - 14, ey - 12, ex + 2, ey + 4], fill=(255, 255, 255, 255))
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
        else:
            dr.ellipse([ex - 22, ey - 22, ex + 22, ey + 26], fill=ink)
            dr.ellipse([ex - 10, ey - 14, ex + 2, ey - 2], fill=(255, 255, 255, 235))
            dr.arc([ex - 28, ey + 14, ex + 28, ey + 48], 18, 162, fill=(142, 98, 76, 185), width=6)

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


class MeshBuilder:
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


def solid_tex(path, c_base, c_hi=None, stripe=None, size=256):
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    rng = np.random.default_rng(7)
    b = np.array(hex_rgb(c_base), dtype=np.float32)
    h = np.array(hex_rgb(c_hi or c_base), dtype=np.float32)
    ys = np.linspace(0.0, 1.0, size)[:, None]
    col = np.broadcast_to(b[None, None, :] * (1.0 - ys[:, :, None] * 0.35) + h[None, None, :] * (ys[:, :, None] * 0.35), (size, size, 3)).copy()
    if stripe == "rib":
        xs = np.linspace(0.0, 1.0, size)[None, :]
        col += np.sin(xs * 2.0 * math.pi * 16.0)[:, :, None] * 10.0
    elif stripe == "wave":
        xs = np.linspace(0.0, 1.0, size)[None, :]
        col += np.sin(xs * 2.0 * math.pi * 10.0 + ys * 5.0)[:, :, None] * 10.0
    col += rng.normal(0.0, 2.0, (size, size, 1))
    arr[:, :, :3] = clamp_u8(col)
    arr[:, :, 3] = 255
    Image.fromarray(arr, "RGBA").save(path)


def build_hero_underhat_bangs(out_dir):
    """Build stylized 3D brown hair & forehead bangs cleanly fitted under Hero's striped bucket hat."""
    hair_tex = os.path.join(out_dir, "acc_hero_hair.png")
    solid_tex(hair_tex, "#4b2c1a", "#6e4228", stripe="wave")
    hb = MeshBuilder()

    # Front forehead bangs peeking out neatly under bucket hat brim (y=0.39 down to 0.16, above brows)
    bang_specs = [
        (-0.34, 0.39, -0.51, -0.38, 0.18, -0.60, 0.13),
        (-0.14, 0.40, -0.56, -0.17, 0.16, -0.63, 0.14),
        (0.05,  0.40, -0.56,  0.03, 0.18, -0.63, 0.14),
        (0.24,  0.40, -0.54,  0.27, 0.17, -0.62, 0.13),
        (0.41,  0.38, -0.47,  0.46, 0.19, -0.56, 0.11),
    ]
    for x0, y0, z0, x1, y1, z1, r0 in bang_specs:
        xm = 0.5 * (x0 + x1)
        ym = 0.5 * (y0 + y1) + 0.02
        zm = min(z0, z1) - 0.02
        hb.add_tube(
            [(x0, y0, z0), (xm, ym, zm), (x1, y1, z1)],
            [(r0 * 0.9, 0.075), (r0, 0.085), (0.045, 0.04)],
            seg_c=9,
        )

    # Side temple locks hugging ears/sides neatly under hat brim (y=0.36 down to -0.16)
    for sgn in (-1.0, 1.0):
        hb.add_tube(
            [(sgn * 0.55, 0.36, -0.26), (sgn * 0.62, 0.14, -0.24), (sgn * 0.61, -0.10, -0.18)],
            [(0.11, 0.11), (0.12, 0.12), (0.06, 0.06)],
            seg_c=8,
        )
        hb.add_tube(
            [(sgn * 0.54, 0.36, 0.04), (sgn * 0.62, 0.10, 0.08), (sgn * 0.59, -0.22, 0.12)],
            [(0.13, 0.13), (0.14, 0.13), (0.07, 0.07)],
            seg_c=8,
        )

    # Back hair volume wrapping cleanly under the back of the bucket hat
    for bx in (-0.36, -0.12, 0.12, 0.36):
        hb.add_tube(
            [(bx, 0.38, 0.46), (bx * 1.04, 0.10, 0.58), (bx * 1.02, -0.22, 0.59), (bx * 0.92, -0.44, 0.50)],
            [(0.18, 0.12), (0.20, 0.13), (0.18, 0.12), (0.09, 0.07)],
            seg_c=9,
        )

    return [hb.build_dict("hero_bangs", "Accessory (Brown Bangs Under Hat)", "Head", "acc_hero_hair.png")]


def build_maya_accessories(out_dir):
    """Build Maya's warm chestnut stylized hair + yellow cross clip (ZERO shoulder spheres)."""
    hair_tex = os.path.join(out_dir, "acc_maya_hair.png")
    solid_tex(hair_tex, "#5c2b12", "#8a4822", stripe="wave")
    hb = MeshBuilder()
    hb.add_sphere((0.0, 0.34, 0.14), (0.74, 0.56, 0.70), seg_u=18, seg_v=12)
    for sgn in (-1.0, 1.0):
        hb.add_tube([
            (sgn * 0.56, 0.54, 0.04), (sgn * 0.71, 0.26, -0.02),
            (sgn * 0.75, -0.08, 0.02), (sgn * 0.69, -0.44, 0.08),
            (sgn * 0.63, -0.78, 0.12), (sgn * 0.53, -1.04, 0.06),
        ], [(0.17, 0.17), (0.19, 0.17), (0.20, 0.19), (0.18, 0.17), (0.15, 0.14), (0.08, 0.07)], seg_c=10)
        hb.add_tube([
            (sgn * 0.24, 0.70, -0.42), (sgn * 0.48, 0.60, -0.49),
            (sgn * 0.64, 0.32, -0.39), (sgn * 0.68, 0.02, -0.25),
        ], [(0.11, 0.085), (0.13, 0.085), (0.12, 0.095), (0.075, 0.075)], seg_c=8)
    for bx in (-0.42, -0.14, 0.14, 0.42):
        sway = math.sin(bx * 5.0) * 0.08
        hb.add_tube([
            (bx, 0.44, 0.46), (bx + sway, 0.04, 0.60),
            (bx - sway * 0.6, -0.36, 0.64), (bx + sway * 0.8, -0.78, 0.60), (bx, -1.08, 0.48),
        ], [(0.23, 0.16), (0.25, 0.18), (0.24, 0.19), (0.21, 0.16), (0.11, 0.08)], seg_c=9)

    clip_tex = os.path.join(out_dir, "acc_maya_clip.png")
    solid_tex(clip_tex, "#ffd02c", "#ffe875")
    cb = MeshBuilder()
    cb.add_tube([(-0.62, 0.52, -0.48), (-0.45, 0.52, -0.56)], [(0.052, 0.028)] * 2, seg_c=8)
    cb.add_tube([(-0.535, 0.61, -0.52), (-0.535, 0.43, -0.52)], [(0.052, 0.028)] * 2, seg_c=8)

    return [
        hb.build_dict("maya_hair", "Accessory (Chestnut Wavy Hair)", "Head", "acc_maya_hair.png"),
        cb.build_dict("maya_clip", "Accessory (Yellow Cross Clip)", "Head", "acc_maya_clip.png"),
    ]


def build_father_accessories(out_dir):
    bn_tex = os.path.join(out_dir, "acc_father_beanie.png")
    solid_tex(bn_tex, "#364038", "#4d594e", stripe="rib")
    bb = MeshBuilder()
    bb.add_sphere((0.0, 0.50, 0.0), (0.71, 0.56, 0.71), seg_u=18, seg_v=12)
    cuff_pts = [(math.sin(2.0 * math.pi * k / 20.0) * 0.67, 0.36, math.cos(2.0 * math.pi * k / 20.0) * 0.67) for k in range(21)]
    bb.add_tube(cuff_pts, [(0.115, 0.13)] * len(cuff_pts), seg_c=10, cap_ends=False)

    ms_tex = os.path.join(out_dir, "acc_father_mustache.png")
    solid_tex(ms_tex, "#2d201a", "#47342b", stripe="rib")
    mb = MeshBuilder()
    for sgn in (-1.0, 1.0):
        mb.add_tube([
            (sgn * 0.02, -0.04, -0.60), (sgn * 0.18, -0.06, -0.59),
            (sgn * 0.34, -0.13, -0.51), (sgn * 0.42, -0.20, -0.43),
        ], [(0.085, 0.06), (0.10, 0.068), (0.08, 0.056), (0.045, 0.036)], seg_c=9)

    return [
        bb.build_dict("father_beanie", "Accessory (Knit Beanie)", "Head", "acc_father_beanie.png"),
        mb.build_dict("father_mustache", "Accessory (Bushy Mustache)", "Head", "acc_father_mustache.png"),
    ]
