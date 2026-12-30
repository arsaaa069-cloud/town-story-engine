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
try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    Image = ImageDraw = ImageFilter = None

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
            # Front-centered unmirrored UV on -Z front; back hemisphere maps to transparent corner (0, 0)
            if vz < -0.05:
                u = 0.5 - (vx / (2.0 * radius)) * 0.85
                v = 0.5 - (py / height) * 0.95
                uvs.append([round(max(0.0, min(1.0, u)), 5), round(max(0.0, min(1.0, v)), 5)])
            else:
                uvs.append([0.0, 0.0])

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


def rasterize_r6_atlas(parts, painter_fn, out_path, rough_path=None, seed=11, atlas_size=None):
    """Paint crisp R6 body.png (and optional body_rough.png) via exact 3D->UV mapping."""
    aw, ah = atlas_size if atlas_size is not None else (ATLAS_W, ATLAS_H)
    rng = np.random.default_rng(seed)
    canvas = np.zeros((ah, aw, 4), dtype=np.float32)
    rcanvas = np.full((ah, aw), 0.82, dtype=np.float32)
    grain = rng.normal(0.0, 1.0, (ah, aw)).astype(np.float32)

    for pname in ("Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg"):
        p = parts[pname]
        V = np.asarray(p["verts"], dtype=np.float32)
        N = np.asarray(p["normals"], dtype=np.float32)
        UV = np.asarray(p["uvs"], dtype=np.float32)
        for tri in p["faces"]:
            i0, i1, i2 = tri
            x0, y0 = UV[i0, 0] * aw, UV[i0, 1] * ah
            x1, y1 = UV[i1, 0] * aw, UV[i1, 1] * ah
            x2, y2 = UV[i2, 0] * aw, UV[i2, 1] * ah
            den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(den) < 1e-6:
                continue
            bx0 = max(0, int(math.floor(min(x0, x1, x2))) - 1)
            bx1 = min(aw - 1, int(math.ceil(max(x0, x1, x2))) + 1)
            by0 = max(0, int(math.floor(min(y0, y1, y2))) - 1)
            by1 = min(ah - 1, int(math.ceil(max(y0, y1, y2))) + 1)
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
            nb = p_pad[1 + dy:1 + dy + ah, 1 + dx:1 + dx + aw]
            acc += c_pad[1 + dy:1 + dy + ah, 1 + dx:1 + dx + aw] * nb[:, :, None]
            cnt += nb
        fill = (~painted) & (cnt > 0)
        rgb_work[fill] = acc[fill] / cnt[fill, None]
        painted = painted | fill
    out_arr = np.zeros((ah, aw, 4), dtype=np.uint8)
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
    """Draw large, high-contrast Shiro-style 2D Roblox cartoon face decal (512x512 RGBA via 2x SSAA)."""
    ss = 2
    sz = 512 * ss
    im = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    ink = (18, 14, 16, 255)
    white = (255, 255, 255, 255)

    # Vertical framing inside Roblox Head front UV box (PIL y=128..384 @512 -> 256..768 @1024):
    # Hero wears bucket hat + bangs above ~y=165 (@512); Father wears mustache around y=298..336 (@512).
    if style == "hero":
        ex_off, ey, rx, ry = 66 * ss, 244 * ss, 44 * ss, 54 * ss
        by = 176 * ss
        my = 340 * ss
    elif style == "maya":
        ex_off, ey, rx, ry = 66 * ss, 234 * ss, 46 * ss, 57 * ss
        by = 162 * ss
        my = 334 * ss
    else:  # father
        ex_off, ey, rx, ry = 66 * ss, 224 * ss, 42 * ss, 48 * ss
        by = 158 * ss
        my = 358 * ss

    cx = sz // 2
    ex_l, ex_r = cx - ex_off, cx + ex_off

    if style == "maya":
        bl = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bl)
        bd.ellipse([ex_l - 64 * ss, ey + 42 * ss, ex_l + 26 * ss, ey + 86 * ss], fill=(246, 134, 150, 128))
        bd.ellipse([ex_r - 26 * ss, ey + 42 * ss, ex_r + 64 * ss, ey + 86 * ss], fill=(246, 134, 150, 128))
        bl = bl.filter(ImageFilter.GaussianBlur(radius=14 * ss))
        im = Image.alpha_composite(im, bl)

    dr = ImageDraw.Draw(im)
    eye_outline_w = 8 * ss
    lw_brow = (10 if style != "father" else 13) * ss
    brow_col = (62, 34, 20, 255) if style == "maya" else ((44, 32, 26, 255) if style == "father" else ink)

    for side, ex in ((-1, ex_l), (1, ex_r)):
        if blink:
            # Clean closed-eye lash curve spanning full eye width
            if style == "maya":
                dr.arc([ex - rx + 4 * ss, ey - 10 * ss, ex + rx - 4 * ss, ey + 34 * ss], 12, 168, fill=ink, width=10 * ss)
                dr.line([(ex + side * (rx - 6 * ss), ey + 14 * ss), (ex + side * (rx + 14 * ss), ey + 2 * ss)], fill=ink, width=7 * ss)
            elif style == "father":
                dr.arc([ex - rx + 4 * ss, ey - 6 * ss, ex + rx - 4 * ss, ey + 28 * ss], 14, 166, fill=ink, width=10 * ss)
                dr.arc([ex - rx + 8 * ss, ey + 18 * ss, ex + rx - 8 * ss, ey + 46 * ss], 18, 162, fill=(142, 98, 76, 175), width=5 * ss)
            else:
                dr.arc([ex - rx + 4 * ss, ey - 8 * ss, ex + rx - 4 * ss, ey + 32 * ss], 14, 166, fill=ink, width=10 * ss)
            continue

        # Big bright white cartoon sclera oval with bold black outline (Shiro IMG_1146 style)
        cur_rx = int(rx * (1.06 if expr == "shock" else 1.0))
        cur_ry = int(ry * (1.10 if expr == "shock" else (0.94 if expr in ("angry", "sad", "worried") else 1.0)))
        bbox = [ex - cur_rx, ey - cur_ry, ex + cur_rx, ey + cur_ry]
        dr.ellipse(bbox, fill=white, outline=ink, width=eye_outline_w)

        # Pupil size & placement inside white sclera
        if expr == "shock":
            prx, pry = int(cur_rx * 0.42), int(cur_ry * 0.40)
            px = ex - side * int(4 * ss)
            py = ey + int(4 * ss)
        elif expr == "angry":
            prx, pry = int(cur_rx * 0.50), int(cur_ry * 0.50)
            px = ex - side * int(6 * ss)
            py = ey + int(6 * ss)
        elif expr in ("sad", "worried"):
            prx, pry = int(cur_rx * 0.54), int(cur_ry * 0.54)
            px = ex - side * int(4 * ss)
            py = ey + int(10 * ss)
        else:  # happy / neutral
            prx, pry = int(cur_rx * 0.56), int(cur_ry * 0.56)
            px = ex - side * int(6 * ss)
            py = ey + int(6 * ss)

        dr.ellipse([px - prx, py - pry, px + prx, py + pry], fill=ink)
        # Crisp white specular catchlight (upper-left) + tiny secondary sparkle
        hr1 = max(6 * ss, int(prx * 0.40))
        hx1 = px - int(prx * 0.34)
        hy1 = py - int(pry * 0.36)
        dr.ellipse([hx1 - hr1, hy1 - hr1, hx1 + hr1, hy1 + hr1], fill=white)
        hr2 = max(3 * ss, int(prx * 0.18))
        hx2 = px + int(prx * 0.34)
        hy2 = py + int(pry * 0.32)
        dr.ellipse([hx2 - hr2, hy2 - hr2, hx2 + hr2, hy2 + hr2], fill=(255, 255, 255, 235))

        # Character-specific upper eyelid / lash accent & tears
        if style == "maya":
            dr.arc([ex - cur_rx - 2 * ss, ey - cur_ry - 2 * ss, ex + cur_rx + 2 * ss, ey + cur_ry - 16 * ss],
                   195, 345, fill=ink, width=9 * ss)
            dr.line([(ex + side * (cur_rx - 2 * ss), ey - cur_ry + 22 * ss),
                     (ex + side * (cur_rx + 15 * ss), ey - cur_ry + 10 * ss)], fill=ink, width=7 * ss)
        elif style == "father":
            dr.arc([ex - cur_rx + 6 * ss, ey + cur_ry - 10 * ss, ex + cur_rx - 6 * ss, ey + cur_ry + 18 * ss],
                   20, 160, fill=(142, 98, 76, 175), width=5 * ss)

        if expr == "sad":
            # Subtle watery shine + small tear bead at outer lower eye corner
            tx0, tx1 = sorted((ex + side * (cur_rx - 4 * ss), ex + side * (cur_rx + 14 * ss)))
            dr.ellipse([tx0, ey + cur_ry - 12 * ss, tx1, ey + cur_ry + 12 * ss], fill=(138, 214, 255, 235), outline=(64, 138, 196, 220), width=2 * ss)

    # Expressive Eyebrows cleanly above the big eyes
    bw = 42 * ss
    if expr == "sad":
        dr.line([(ex_l - bw, by + 16 * ss), (ex_l + bw - 4 * ss, by - 14 * ss)], fill=brow_col, width=lw_brow)
        dr.line([(ex_r - bw + 4 * ss, by - 14 * ss), (ex_r + bw, by + 16 * ss)], fill=brow_col, width=lw_brow)
    elif expr == "worried":
        dr.line([(ex_l - bw, by + 12 * ss), (ex_l + bw - 4 * ss, by - 10 * ss)], fill=brow_col, width=lw_brow)
        dr.line([(ex_r - bw + 4 * ss, by - 10 * ss), (ex_r + bw, by + 12 * ss)], fill=brow_col, width=lw_brow)
    elif expr == "angry":
        dr.line([(ex_l - bw, by - 10 * ss), (ex_l + bw + 4 * ss, by + 22 * ss)], fill=brow_col, width=lw_brow + 2 * ss)
        dr.line([(ex_r - bw - 4 * ss, by + 22 * ss), (ex_r + bw, by - 10 * ss)], fill=brow_col, width=lw_brow + 2 * ss)
    elif expr == "shock":
        dr.arc([ex_l - bw, by - 30 * ss, ex_l + bw, by + 14 * ss], 195, 345, fill=brow_col, width=lw_brow)
        dr.arc([ex_r - bw, by - 30 * ss, ex_r + bw, by + 14 * ss], 195, 345, fill=brow_col, width=lw_brow)
    elif expr == "happy":
        dr.arc([ex_l - bw, by - 16 * ss, ex_l + bw, by + 20 * ss], 195, 345, fill=brow_col, width=lw_brow)
        dr.arc([ex_r - bw, by - 16 * ss, ex_r + bw, by + 20 * ss], 195, 345, fill=brow_col, width=lw_brow)
    else:  # neutral
        dr.arc([ex_l - bw, by - 8 * ss, ex_l + bw, by + 18 * ss], 195, 345, fill=brow_col, width=lw_brow)
        dr.arc([ex_r - bw, by - 8 * ss, ex_r + bw, by + 18 * ss], 195, 345, fill=brow_col, width=lw_brow)

    # Expressive Cartoon Mouths
    if expr == "happy":
        dr.pieslice([cx - 54 * ss, my - 26 * ss, cx + 54 * ss, my + 42 * ss], 4, 176, fill=(78, 22, 30, 255), outline=ink, width=7 * ss)
        dr.pieslice([cx - 34 * ss, my + 8 * ss, cx + 34 * ss, my + 38 * ss], 8, 172, fill=(242, 114, 130, 255))
        dr.line([(cx - 46 * ss, my + 8 * ss), (cx + 46 * ss, my + 8 * ss)], fill=white, width=9 * ss)
        dr.arc([cx - 54 * ss, my - 26 * ss, cx + 54 * ss, my + 42 * ss], 4, 176, fill=ink, width=7 * ss)
        dr.line([(cx - 52 * ss, my + 6 * ss), (cx + 52 * ss, my + 6 * ss)], fill=ink, width=6 * ss)
    elif expr == "shock":
        dr.ellipse([cx - 38 * ss, my - 24 * ss, cx + 38 * ss, my + 42 * ss], fill=(82, 22, 30, 255), outline=ink, width=8 * ss)
        dr.pieslice([cx - 26 * ss, my + 8 * ss, cx + 26 * ss, my + 38 * ss], 8, 172, fill=(242, 114, 130, 255))
        dr.ellipse([cx - 38 * ss, my - 24 * ss, cx + 38 * ss, my + 42 * ss], outline=ink, width=8 * ss)
    elif expr == "angry":
        dr.rounded_rectangle([cx - 46 * ss, my - 10 * ss, cx + 46 * ss, my + 24 * ss], radius=10 * ss, fill=white, outline=ink, width=7 * ss)
        dr.line([(cx - 42 * ss, my + 7 * ss), (cx + 42 * ss, my + 7 * ss)], fill=ink, width=5 * ss)
        for tx in (-22, 0, 22):
            dr.line([(cx + tx * ss, my - 7 * ss), (cx + tx * ss, my + 21 * ss)], fill=ink, width=4 * ss)
    elif expr == "sad":
        dr.arc([cx - 46 * ss, my - 4 * ss, cx + 46 * ss, my + 44 * ss], 195, 345, fill=ink, width=9 * ss)
    elif expr == "worried":
        dr.arc([cx - 38 * ss, my - 4 * ss, cx + 38 * ss, my + 32 * ss], 195, 345, fill=ink, width=9 * ss)
    else:  # neutral
        dr.arc([cx - 44 * ss, my - 24 * ss, cx + 44 * ss, my + 28 * ss], 15, 165, fill=ink, width=9 * ss)

    im.resize((512, 512), Image.LANCZOS).save(path)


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
                self.faces.append([a, d, b])
                self.faces.append([b, d, c])
        if cap_ends and n >= 2:
            for end_idx, flip in ((0, False), (n - 1, True)):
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

    # Front forehead bangs peeking out neatly under bucket hat brim (y=0.40 down to 0.24, cleanly above brows)
    bang_specs = [
        (-0.34, 0.40, -0.51, -0.38, 0.25, -0.59, 0.12),
        (-0.14, 0.41, -0.56, -0.17, 0.24, -0.62, 0.13),
        (0.05,  0.41, -0.56,  0.03, 0.25, -0.62, 0.13),
        (0.24,  0.41, -0.54,  0.27, 0.24, -0.61, 0.12),
        (0.41,  0.39, -0.47,  0.46, 0.26, -0.55, 0.10),
    ]
    for x0, y0, z0, x1, y1, z1, r0 in bang_specs:
        xm = 0.5 * (x0 + x1)
        ym = 0.5 * (y0 + y1) + 0.02
        zm = min(z0, z1) - 0.02
        hb.add_tube(
            [(x0, y0, z0), (xm, ym, zm), (x1, y1, z1)],
            [(r0 * 0.9, 0.070), (r0, 0.078), (0.040, 0.036)],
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
            (sgn * 0.02, -0.10, -0.60), (sgn * 0.16, -0.12, -0.59),
            (sgn * 0.31, -0.16, -0.52), (sgn * 0.39, -0.21, -0.44),
        ], [(0.068, 0.048), (0.078, 0.052), (0.065, 0.044), (0.036, 0.028)], seg_c=9)

    return [
        bb.build_dict("father_beanie", "Accessory (Knit Beanie)", "Head", "acc_father_beanie.png"),
        mb.build_dict("father_mustache", "Accessory (Bushy Mustache)", "Head", "acc_father_mustache.png"),
    ]


# ==================================================================
# School Romance (`school_romance`) Soft R6 + PBR Cloth + Bezier Hair
# ==================================================================

SR_SKIN_TONES = {
    "sr_ren": "#F2D6C4",
    "sr_hana": "#F6DCCB",
}


def make_ren_school_painter(skin_hex=SR_SKIN_TONES["sr_ren"]):
    """Ren: open dark-navy blazer, cream knit sweater, loose striped tie, charcoal trousers, white sneakers."""
    c_blz = np.array(hex_rgb("#1E2A42"), dtype=np.float32)
    c_blz_dk = np.array(hex_rgb("#141D30"), dtype=np.float32)
    c_lapel = np.array(hex_rgb("#263450"), dtype=np.float32)
    c_sw = np.array(hex_rgb("#F2E8D5"), dtype=np.float32)
    c_sw_rib = np.array(hex_rgb("#DFD1B8"), dtype=np.float32)
    c_sh = np.array(hex_rgb("#F7F6F2"), dtype=np.float32)
    c_tie_a = np.array(hex_rgb("#8C2C3E"), dtype=np.float32)
    c_tie_b = np.array(hex_rgb("#E8DAC2"), dtype=np.float32)
    c_btn = np.array(hex_rgb("#C9B282"), dtype=np.float32)
    c_skin = np.array(hex_rgb(skin_hex), dtype=np.float32)
    c_pants = np.array(hex_rgb("#2E333E"), dtype=np.float32)
    c_pants_dk = np.array(hex_rgb("#20242D"), dtype=np.float32)
    c_shoe = np.array(hex_rgb("#F4F5F8"), dtype=np.float32)
    c_sole = np.array(hex_rgb("#D5DCE6"), dtype=np.float32)
    c_lace = np.array(hex_rgb("#C2C9D4"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        rmap = np.full(lx.shape, 0.85, dtype=np.float32)
        tex = g * 1.3
        front = nz < -0.35
        if pname == "Torso":
            knit = np.sin(lx * 24.0) * 3.5 + np.sin(ly * 18.0) * 2.5
            out[:] = c_blz + tex[:, :, None]
            # Open front V-panel revealing cream knit sweater + white dress shirt + loose striped tie
            v_w = np.clip((ly + 0.55) / 1.55, 0.0, 1.0) * 0.34 + 0.16
            in_open = front & (np.abs(lx) < v_w) & (ly > -0.78)
            out[in_open] = c_sw + knit[in_open, None]
            rmap[in_open] = 0.88
            # Blazer lapels framing the opening
            lapel = front & (np.abs(lx) >= v_w) & (np.abs(lx) < v_w + 0.15) & (ly > -0.15)
            out[lapel] = c_lapel
            # Ribbed sweater bottom band & blazer lower hem
            sw_hem = front & (np.abs(lx) < v_w + 0.02) & (ly <= -0.72) & (ly >= -0.92)
            out[sw_hem] = c_sw_rib
            out[ly < -0.88] = c_blz_dk
            # White shirt collar V + natural porcelain neck skin
            neck_skin = front & (ly > 0.78) & (np.abs(lx) < 0.28)
            out[neck_skin] = c_skin
            rmap[neck_skin] = 0.48
            shirt_v = front & (ly > 0.56) & (np.abs(lx) < 0.24) & (~neck_skin)
            out[shirt_v] = c_sh
            # Loosened striped tie slightly off-center (lived-in anime charm!)
            tie_cx = 0.03 + (0.64 - ly) * 0.04
            tie_hw = np.where(ly > 0.46, 0.068, 0.088 * (1.0 - np.clip((-0.38 - ly) * 2.5, 0.0, 0.8)))
            in_tie = front & (ly > -0.52) & (ly < 0.68) & (np.abs(lx - tie_cx) < tie_hw)
            stripe = ((lx * 22.0 + ly * 22.0) % 1.0) < 0.26
            out[in_tie & (~stripe)] = c_tie_a
            out[in_tie & stripe] = c_tie_b
            # Two subtle brass blazer buttons + chest pocket trim
            for bx, by in ((-0.36, -0.16), (-0.36, -0.52)):
                btn_m = front & (((lx - bx) ** 2 + (ly - by) ** 2) < 0.055 ** 2)
                out[btn_m] = c_btn
                rmap[btn_m] = 0.35
            pkt = front & (np.abs(lx - 0.52) < 0.16) & (np.abs(ly - 0.32) < 0.025)
            out[pkt] = c_lapel
        elif "Arm" in pname:
            out[:] = c_blz + tex[:, :, None]
            # White shirt cuff peeking neatly above hand + blazer sleeve cuff seam
            out[(ly < -0.44) & (ly >= -0.54)] = c_sh
            out[np.abs(ly + 0.44) < 0.025] = c_blz_dk
            hands = ly < -0.54
            out[hands] = c_skin
            rmap[hands] = 0.48
        elif "Leg" in pname:
            out[:] = c_pants + tex[:, :, None] * 0.8
            # Subtle trouser center crease & pocket seam
            out[front & (np.abs(lx) < 0.02)] = c_pants_dk
            out[(ly > 0.78) & front] = c_pants_dk
            # Clean white sneakers + sole + laces
            sneaker = (ly >= -0.84) & (ly < -0.50)
            out[sneaker] = c_shoe
            rmap[sneaker] = 0.56
            sole = ly < -0.84
            out[sole] = c_sole
            rmap[sole] = 0.65
            laces = front & (ly > -0.78) & (ly < -0.56) & (np.abs(lx) < 0.16) & (np.sin(ly * 42.0) > 0.45)
            out[laces] = c_lace
        return out, rmap

    return paint


def make_hana_school_painter(skin_hex=SR_SKIN_TONES["sr_hana"]):
    """Hana: white shirt, dusty-pink knit cardigan, navy plaid skirt, knee socks, brown loafers."""
    c_card = np.array(hex_rgb("#DA8F9D"), dtype=np.float32)
    c_card_dk = np.array(hex_rgb("#BC6E7D"), dtype=np.float32)
    c_sh = np.array(hex_rgb("#F7F5F0"), dtype=np.float32)
    c_rib_tie = np.array(hex_rgb("#9B3348"), dtype=np.float32)
    c_btn = np.array(hex_rgb("#F6EFE8"), dtype=np.float32)
    c_skin = np.array(hex_rgb(skin_hex), dtype=np.float32)
    c_sk_navy = np.array(hex_rgb("#1F2A44"), dtype=np.float32)
    c_sk_stripe = np.array(hex_rgb("#486291"), dtype=np.float32)
    c_sk_pink = np.array(hex_rgb("#DF8D9F"), dtype=np.float32)
    c_sock = np.array(hex_rgb("#1F2534"), dtype=np.float32)
    c_loafer = np.array(hex_rgb("#4B2E22"), dtype=np.float32)
    c_loafer_dk = np.array(hex_rgb("#311D15"), dtype=np.float32)

    def paint(pname, lx, ly, lz, nx, ny, nz, g):
        out = np.zeros(lx.shape + (3,), dtype=np.float32)
        rmap = np.full(lx.shape, 0.86, dtype=np.float32)
        tex = g * 1.3
        front = nz < -0.35
        if pname == "Torso":
            knit = np.sin(lx * 26.0) * 4.0 + np.sin(ly * 20.0) * 3.0
            out[:] = c_card + knit[:, :, None] + tex[:, :, None]
            # Ribbed lower cardigan hem + vertical center placket & pearl buttons
            out[ly < -0.78] = c_card_dk
            placket = front & (np.abs(lx) < 0.085) & (ly < 0.56)
            out[placket] = c_card_dk
            for by in (-0.52, -0.22, 0.08, 0.36):
                bm = front & (((lx) ** 2 + (ly - by) ** 2) < 0.048 ** 2)
                out[bm] = c_btn
                rmap[bm] = 0.42
            # White shirt collar V + tiny ribbon bow + porcelain neck skin
            neck_skin = front & (ly > 0.78) & (np.abs(lx) < 0.28)
            out[neck_skin] = c_skin
            rmap[neck_skin] = 0.48
            v_w = np.clip((ly - 0.38) / 0.62, 0.0, 1.0) * 0.28 + 0.06
            in_shirt = front & (ly >= 0.44) & (np.abs(lx) < v_w) & (~neck_skin)
            out[in_shirt] = c_sh
            rmap[in_shirt] = 0.82
            rib_m = front & (ly > 0.40) & (ly < 0.62) & (np.abs(lx) < 0.16)
            out[rib_m] = c_rib_tie
        elif "Arm" in pname:
            knit = np.sin(lx * 24.0) * 3.5 + np.sin(ly * 22.0) * 3.0
            out[:] = c_card + knit[:, :, None]
            out[(ly < -0.34) & (ly >= -0.49)] = c_card_dk
            out[(ly < -0.49) & (ly >= -0.56)] = c_sh
            hands = ly < -0.56
            out[hands] = c_skin
            rmap[hands] = 0.48
        elif "Leg" in pname:
            # Top skirt band -> natural legs/knees -> dark navy knee-high socks -> warm brown loafers
            in_skirt = ly >= 0.48
            out[in_skirt] = c_sk_navy
            hx_grid = (np.abs(lx * 9.0) % 1.0) < 0.18
            hy_grid = (np.abs(ly * 9.0) % 1.0) < 0.18
            out[in_skirt & (hx_grid | hy_grid)] = c_sk_stripe
            out[in_skirt & (hx_grid & hy_grid)] = c_sk_pink
            # Natural bare knees
            knees = (ly < 0.48) & (ly >= 0.05)
            out[knees] = c_skin
            rmap[knees] = 0.48
            # Knee-high socks
            socks = (ly < 0.05) & (ly >= -0.58)
            out[socks] = c_sock + tex[socks, None] * 0.6
            rmap[socks] = 0.84
            # Warm dark-brown loafers
            loaf = (ly < -0.58) & (ly >= -0.86)
            out[loaf] = c_loafer
            rmap[loaf] = 0.46
            sole = ly < -0.86
            out[sole] = c_loafer_dk
            rmap[sole] = 0.55
            # Classic loafer strap across top of foot
            strap = front & (ly > -0.74) & (ly < -0.64) & (np.abs(lx) < 0.34)
            out[strap] = c_loafer_dk
        return out, rmap

    return paint


def build_ren_3d_details(out_dir):
    """Build Ren's 3D collar trim + white over-ear headphones resting cleanly around his neck/shoulders."""
    collar_tex = os.path.join(out_dir, "acc_ren_collar.png")
    solid_tex(collar_tex, "#1D2840", "#2A3958", stripe="wave")
    cb = MeshBuilder()
    c_pts = []
    for k in range(17):
        a = math.radians(-135 + 270 * k / 16.0)
        c_pts.append((math.sin(a) * 0.54, 0.99 - math.cos(a) * 0.04, math.cos(a) * 0.42))
    cb.add_tube(c_pts, [(0.09, 0.07)] * len(c_pts), seg_c=10, cap_ends=True)

    hp_tex = os.path.join(out_dir, "acc_ren_headphones.png")
    solid_tex(hp_tex, "#FAF7F0", "#EAE3D6")
    hb = MeshBuilder()
    # Thicker warm cream neckband resting visibly above blazer collar + prominent earcups
    band_pts = [
        (-0.66, 1.08, -0.44), (-0.72, 1.15, -0.06), (-0.60, 1.18, 0.34),
        (0.0, 1.20, 0.52),
        (0.60, 1.18, 0.34), (0.72, 1.15, -0.06), (0.66, 1.08, -0.44),
    ]
    hb.add_tube(band_pts, [(0.075, 0.058)] * len(band_pts), seg_c=10, cap_ends=True)
    for sgn in (-1.0, 1.0):
        hb.add_sphere((sgn * 0.66, 1.08, -0.44), (0.20, 0.25, 0.22), seg_u=14, seg_v=10)
        hb.add_sphere((sgn * 0.62, 1.08, -0.44), (0.16, 0.21, 0.14), seg_u=12, seg_v=8)

    return [
        cb.build_dict("ren_collar", "Accessory (Blazer Collar)", "Torso", "acc_ren_collar.png"),
        hb.build_dict("ren_headphones", "Accessory (Neck Headphones)", "Torso", "acc_ren_headphones.png"),
    ]


def build_hana_3d_details(out_dir):
    """Build Hana's plush pastel rose knit scarf + flared skirt hem + pearl-gold hair clip."""
    scarf_tex = os.path.join(out_dir, "acc_hana_scarf.png")
    solid_tex(scarf_tex, "#F2A8B6", "#FCE0E6", stripe="rib")
    sb = MeshBuilder()
    # Plush pastel knit scarf rings hugging base of neck cleanly below chin
    for rz, rx_r, rz_r, rad in ((0.88, 0.64, 0.55, 0.16), (1.03, 0.62, 0.53, 0.14)):
        pts = [
            (math.sin(2.0 * math.pi * k / 24.0) * rx_r, rz + math.sin(4.0 * math.pi * k / 24.0) * 0.02, math.cos(2.0 * math.pi * k / 24.0) * rz_r)
            for k in range(25)
        ]
        sb.add_tube(pts, [(rad, rad * 0.85)] * len(pts), seg_c=12, cap_ends=False)
    # Soft draped scarf ends resting neatly over cardigan front
    sb.add_tube(
        [(0.22, 0.86, -0.56), (0.28, 0.44, -0.61), (0.29, -0.04, -0.59), (0.27, -0.34, -0.56)],
        [(0.18, 0.08), (0.20, 0.08), (0.21, 0.08), (0.18, 0.07)],
        seg_c=10,
    )
    sb.add_tube(
        [(-0.15, 0.86, -0.55), (-0.19, 0.52, -0.58), (-0.21, 0.18, -0.56)],
        [(0.16, 0.08), (0.17, 0.08), (0.15, 0.06)],
        seg_c=10,
    )

    # Subtle flared plaid skirt hem trim around waist
    skirt_tex = os.path.join(out_dir, "acc_hana_skirt.png")
    solid_tex(skirt_tex, "#1F2A44", "#364A75", stripe="wave")
    sk = MeshBuilder()
    ring_pts = [
        (math.sin(2.0 * math.pi * k / 24.0) * 1.03, -0.96, math.cos(2.0 * math.pi * k / 24.0) * 0.55)
        for k in range(25)
    ]
    sk.add_tube(ring_pts, [(0.10, 0.18)] * len(ring_pts), seg_c=10, cap_ends=False)

    # Visible warm pearl-gold side hair clip perched clearly atop chestnut side lock
    clip_tex = os.path.join(out_dir, "acc_hana_clip.png")
    solid_tex(clip_tex, "#FFD470", "#FFF0B8")
    cl = MeshBuilder()
    cl.add_tube([(-0.68, 0.42, -0.56), (-0.48, 0.38, -0.66)], [(0.056, 0.028)] * 2, seg_c=8)
    cl.add_sphere((-0.59, 0.40, -0.62), (0.065, 0.065, 0.044), seg_u=10, seg_v=8)

    return [
        sb.build_dict("hana_scarf", "Accessory (Knit Scarf)", "Torso", "acc_hana_scarf.png"),
        sk.build_dict("hana_skirt", "Accessory (Pleated Skirt Hem)", "Torso", "acc_hana_skirt.png"),
        cl.build_dict("hana_clip", "Accessory (Hair Clip)", "Head", "acc_hana_clip.png"),
    ]


def build_ren_curve_hair_spec():
    """Stylish mid-length fluffy anime Bezier hair for Ren: full crown, layered brow-skimming bangs, temple locks & fluffy nape."""
    strands = [
        # Layered jagged anime bangs down to eyebrow line (y = +0.20..+0.26, zero forehead gap!)
        [(-0.32, 0.84, -0.34), (-0.52, 0.56, -0.66), (-0.62, 0.24, -0.66)],
        [(-0.22, 0.86, -0.38), (-0.38, 0.56, -0.70), (-0.45, 0.21, -0.71)],
        [(-0.12, 0.88, -0.40), (-0.22, 0.56, -0.72), (-0.27, 0.20, -0.73)],
        [(-0.02, 0.88, -0.42), (-0.06, 0.56, -0.73), (-0.09, 0.22, -0.74)],
        [(0.06,  0.88, -0.42), (0.08,  0.56, -0.73), (0.08,  0.20, -0.74)],
        [(0.16,  0.87, -0.40), (0.24,  0.55, -0.71), (0.26,  0.22, -0.72)],
        [(0.28,  0.84, -0.36), (0.42,  0.52, -0.67), (0.48,  0.23, -0.67)],
        [(0.40,  0.78, -0.28), (0.56,  0.48, -0.58), (0.62,  0.20, -0.58)],
        # Fluffy lifted crown sweeps (zero helmet silhouette!)
        [(-0.38, 0.78, 0.20), (-0.46, 0.90, -0.14), (-0.54, 0.62, -0.52)],
        [(-0.16, 0.82, 0.24), (-0.20, 0.94, -0.12), (-0.24, 0.64, -0.56)],
        [(0.06,  0.82, 0.24), (0.10,  0.94, -0.12), (0.14,  0.64, -0.56)],
        [(0.34,  0.78, 0.20), (0.42,  0.90, -0.14), (0.48,  0.60, -0.52)],
        # Longer side temple locks framing cheeks down to jaw level
        [(-0.62, 0.62, -0.24), (-0.78, 0.20, -0.30), (-0.76, -0.20, -0.26), (-0.66, -0.46, -0.18)],
        [(-0.58, 0.56,  0.04), (-0.76, 0.12,  0.06), (-0.74, -0.32,  0.08), (-0.66, -0.54,  0.12)],
        [(0.62,  0.62, -0.24), (0.78,  0.20, -0.30), (0.76,  -0.20, -0.26), (0.66,  -0.46, -0.18)],
        [(0.58,  0.56,  0.04), (0.76,  0.12,  0.06), (0.74,  -0.32,  0.08), (0.66,  -0.54,  0.12)],
        # Voluminous back layers down past nape
        [(-0.50, 0.66, 0.40), (-0.64, 0.18, 0.68), (-0.60, -0.32, 0.72), (-0.48, -0.74, 0.56)],
        [(-0.26, 0.74, 0.46), (-0.34, 0.22, 0.76), (-0.32, -0.34, 0.78), (-0.26, -0.80, 0.62)],
        [(0.0,   0.76, 0.48), (0.0,   0.22, 0.78), (0.0,   -0.36, 0.80), (0.0,   -0.84, 0.64)],
        [(0.26,  0.74, 0.46), (0.34,  0.22, 0.76), (0.32,  -0.34, 0.78), (0.26,  -0.80, 0.62)],
        [(0.50,  0.66, 0.40), (0.64,  0.18, 0.68), (0.60,  -0.32, 0.72), (0.48,  -0.74, 0.56)],
    ]
    return {
        "id": "sr_ren_hair",
        "part": "Head",
        "root_col": "#181C2B",
        "tip_col": "#323B58",
        "bevel_depth": 0.20,
        "ribbon_flat": 0.38,
        "taper": [(0.0, 0.68), (0.28, 1.0), (0.74, 0.88), (1.0, 0.10)],
        "strands": strands,
    }


def build_hana_curve_hair_spec():
    """Long voluminous warm chestnut anime Bezier hair for Hana: full crown, brow bangs, cheek locks over scarf & mid-back waves."""
    strands = [
        # Soft parted anime bangs tapering to delicate pointed tips at eyebrow level (y = +0.20..+0.26)
        [(-0.28, 0.84, -0.36), (-0.48, 0.56, -0.66), (-0.58, 0.24, -0.66)],
        [(-0.18, 0.86, -0.40), (-0.34, 0.56, -0.70), (-0.42, 0.22, -0.72)],
        [(-0.08, 0.88, -0.42), (-0.18, 0.56, -0.72), (-0.23, 0.20, -0.74)],
        [(0.04,  0.88, -0.42), (0.04,  0.56, -0.73), (0.02,  0.22, -0.74)],
        [(0.16,  0.86, -0.40), (0.26,  0.55, -0.71), (0.30,  0.21, -0.72)],
        [(0.28,  0.82, -0.34), (0.44,  0.52, -0.66), (0.52,  0.23, -0.65)],
        [(0.40,  0.76, -0.26), (0.56,  0.46, -0.56), (0.64,  0.20, -0.54)],
        # Fluffy lifted crown sweeps
        [(-0.36, 0.78, 0.18), (-0.44, 0.90, -0.14), (-0.52, 0.62, -0.50)],
        [(-0.12, 0.82, 0.22), (-0.16, 0.93, -0.12), (-0.20, 0.64, -0.54)],
        [(0.12,  0.82, 0.22), (0.18,  0.93, -0.12), (0.24,  0.64, -0.54)],
        [(0.38,  0.78, 0.18), (0.46,  0.89, -0.14), (0.54,  0.60, -0.50)],
        # Long cheek-framing side locks curving forward over shoulders & scarf!
        [(-0.60, 0.62, -0.22), (-0.82, 0.10, -0.28), (-0.86, -0.68, -0.38), (-0.74, -1.55, -0.52), (-0.64, -1.92, -0.56)],
        [(-0.56, 0.56,  0.06), (-0.80, 0.04,  0.04), (-0.86, -0.82, -0.06), (-0.80, -1.68, -0.24), (-0.72, -2.05, -0.30)],
        [(0.60,  0.62, -0.22), (0.82,  0.10, -0.28), (0.86,  -0.68, -0.38), (0.74,  -1.55, -0.52), (0.64,  -1.92, -0.56)],
        [(0.56,  0.56,  0.06), (0.80,  0.04,  0.04), (0.86,  -0.82, -0.06), (0.80,  -1.68, -0.24), (0.72,  -2.05, -0.30)],
        # Long lush layered back locks flowing softly down past shoulders to mid-back!
        [(-0.52, 0.66, 0.36), (-0.74, 0.10, 0.64), (-0.78, -0.78, 0.72), (-0.72, -1.68, 0.68), (-0.62, -2.35, 0.56)],
        [(-0.34, 0.72, 0.44), (-0.48, 0.14, 0.74), (-0.52, -0.82, 0.80), (-0.48, -1.78, 0.74), (-0.40, -2.48, 0.62)],
        [(-0.14, 0.76, 0.48), (-0.20, 0.16, 0.78), (-0.22, -0.84, 0.84), (-0.20, -1.84, 0.78), (-0.16, -2.55, 0.66)],
        [(0.06,  0.76, 0.48), (0.08,  0.16, 0.78), (0.08,  -0.84, 0.84), (0.08,  -1.84, 0.78), (0.06,  -2.56, 0.66)],
        [(0.28,  0.74, 0.46), (0.38,  0.14, 0.76), (0.40,  -0.82, 0.82), (0.38,  -1.80, 0.76), (0.32,  -2.50, 0.64)],
        [(0.52,  0.66, 0.36), (0.74,  0.10, 0.64), (0.78,  -0.78, 0.72), (0.72,  -1.68, 0.68), (0.62,  -2.35, 0.56)],
    ]
    return {
        "id": "sr_hana_hair",
        "part": "Head",
        "root_col": "#3B2219",
        "tip_col": "#694131",
        "bevel_depth": 0.21,
        "ribbon_flat": 0.38,
        "taper": [(0.0, 0.70), (0.22, 1.0), (0.78, 0.90), (1.0, 0.12)],
        "strands": strands,
    }

