"""ny_prison: STRICTLY ENCLOSED ice prison cave.

4 displaced/noisy ice walls + solid icy ceiling with hanging icicles + corner ice boulders + zero outside leak.
Main scratched glass wall displays a crisp 2048x1536 generated texture with:
  - "ONE FOR THE FROST, WARMTH FOR THE REST."
  - 30 crossed-out names with 365 day tally marks next to each name
  - Highlighted bottom entry: "30. LEO" (crossed out) + "Sorry. Nobody survives two winters."
Ceiling crack pours a dramatic volumetric golden beam down into the cave when look["beam"] > 0.1 (Day 365!).
"""
import math
import os
import random
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _ny_common as C  # noqa: E402
from sets import emit_mat  # noqa: E402

NAMES_30 = [
    "1. CLARA", "2. THOMAS", "3. MAYA", "4. OWEN", "5. NORA",
    "6. CALEB", "7. RUBY", "8. HENRY", "9. ELLIE", "10. LUCAS",
    "11. HAZEL", "12. JUDE", "13. IRIS", "14. MILO", "15. SADIE",
    "16. EZRA", "17. WILLA", "18. FINN", "19. CORA", "20. ASHER",
    "21. JUNE", "22. SILAS", "23. VERA", "24. THEO", "25. ALMA",
    "26. FELIX", "27. RUTH", "28. JONAH", "29. ALICE", "30. LEO",
]


def _render_wall_png(out_p, include_v2=False):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 2048, 1536
    rng = random.Random(365)
    im = Image.new("RGB", (W, H), (14, 34, 62))
    d = ImageDraw.Draw(im)

    # Frosted icy gradient + scratches background
    for y in range(H):
        u = y / float(H)
        r = int(12 + 18 * (1 - abs(u - 0.45)))
        g = int(34 + 34 * (1 - abs(u - 0.45)))
        b = int(68 + 48 * (1 - abs(u - 0.45)))
        d.line([(0, y), (W, y)], fill=(r, g, b))
    for _ in range(280):
        x0, y0 = rng.randint(0, W), rng.randint(0, H)
        ln = rng.randint(60, 320)
        ang = rng.uniform(-0.8, 0.8)
        x1, y1 = int(x0 + ln * math.cos(ang)), int(y0 + ln * math.sin(ang))
        d.line([(x0, y0), (x1, y1)], fill=(62, 118, 165), width=rng.choice((1, 2)))

    font_path = os.path.join(C.ROOT, "assets", "fonts", "Montserrat-800.ttf")
    if not os.path.isfile(font_path):
        font_path = os.path.join(C.ROOT, "assets", "fonts", "Fredoka-var.ttf")
    f_hdr = ImageFont.truetype(font_path, 52)
    f_name = ImageFont.truetype(font_path, 34)
    f_leo = ImageFont.truetype(font_path, 52)
    f_note = ImageFont.truetype(font_path, 40)
    f_tiny = ImageFont.truetype(font_path, 19)

    scratch_col = (210, 242, 255)
    dim_col = (142, 206, 238)
    cross_col = (255, 112, 118)
    leo_col = (255, 244, 214)

    # Subtle frosted crust strictly along outer frame edge (never crosses header or name columns)
    for edge in range(0, 38):
        t = 1.0 - (edge / 38.0)
        br = int(14 + 95 * (t ** 2))
        bg = int(34 + 125 * (t ** 2))
        bb_c = int(68 + 145 * (t ** 2))
        d.rectangle([edge, edge, W - 1 - edge, H - 1 - edge], outline=(br, bg, bb_c), width=1)
    for _ in range(110):
        ex = rng.choice([rng.randint(0, 52), rng.randint(W - 52, W)])
        ey = rng.randint(0, H)
        r = rng.randint(5, 16)
        d.ellipse([ex - r, ey - r, ex + r, ey + r], outline=(145, 206, 238), width=1)
    for _ in range(90):
        ex = rng.randint(0, W)
        ey = rng.choice([rng.randint(0, 26), rng.randint(H - 26, H)])
        r = rng.randint(4, 14)
        d.ellipse([ex - r, ey - r, ex + r, ey + r], outline=(145, 206, 238), width=1)

    def _carved(xy, text, font, fill):
        cx, cy = xy
        # Double scratch groove shadow + slightly jittered hand-carved characters
        for ch in text:
            jx = rng.randint(-1, 1)
            jy = rng.randint(-2, 2)
            d.text((cx + jx + 2, cy + jy + 2), ch, font=font, fill=(10, 24, 46))
            d.text((cx + jx, cy + jy), ch, font=font, fill=fill)
            bb = d.textbbox((0, 0), ch, font=font)
            cx += max(8, (bb[2] - bb[0]) + rng.randint(-1, 2))

    # Top carved sentence (FIXED typo: WARM FOR THE REST.)
    hdr = "ONE FOR THE FROST, WARM FOR THE REST."
    hb = d.textbbox((0, 0), hdr, font=f_hdr)
    _carved(((W - (hb[2] - hb[0])) // 2, 42), hdr, f_hdr, (232, 246, 255))
    d.line([(110, 118), (W - 110, 118)], fill=(120, 195, 235), width=4)

    # 3 columns x 10 rows of 30 crossed-out names + 365 compact jagged tally clusters
    cols_x = [92, 728, 1358]
    y_start = 152
    row_h = 88
    for idx, nm in enumerate(NAMES_30):
        col_i = idx // 10
        row_i = idx % 10
        x = cols_x[col_i] + rng.randint(-6, 6)
        y = y_start + row_i * row_h + rng.randint(-5, 5)
        is_leo = (idx == 29)
        if is_leo:
            d.rounded_rectangle([x - 16, y - 8, x + 595, y + 72], radius=12, outline=(145, 225, 255), width=5, fill=(22, 52, 88))
        _carved((x, y), nm, f_leo if is_leo else f_name, leo_col if is_leo else scratch_col)
        tb = d.textbbox((x, y), nm, font=f_leo if is_leo else f_name)
        mid_y = (tb[1] + tb[3]) // 2
        d.line([(tb[0] - 8, mid_y + rng.randint(2, 6)), (tb[2] + 8, mid_y - rng.randint(2, 6))], fill=cross_col, width=6 if is_leo else 4)
        tx0 = x + (268 if is_leo else 215)
        for g in range(18):
            gx = tx0 + g * 18
            for st in range(4):
                sx = gx + st * 3 + rng.randint(-1, 1)
                d.line([(sx, y + 8 + rng.randint(-2, 2)), (sx + rng.randint(-1, 1), y + 30 + rng.randint(-2, 2))], fill=dim_col, width=1)
            d.line([(gx - 1, y + 27), (gx + 11, y + 11)], fill=dim_col, width=1)
        d.text((tx0, y + 38), "||||||||  365 DAYS", font=f_tiny, fill=(132, 200, 232))

    # v2 adds fresh glowing entry "31. SAM" right under "30. LEO" after hero scratches his name!
    if include_v2:
        x = cols_x[2]
        y = y_start + 10 * row_h + 6
        d.rounded_rectangle([x - 16, y - 8, x + 595, y + 74], radius=12, outline=(255, 222, 110), width=6, fill=(16, 62, 92))
        _carved((x, y), "31. SAM", f_leo, (255, 240, 175))
        d.text((x + 286, y + 16), "|   DAY 1  (FRESH)", font=ImageFont.truetype(font_path, 24), fill=(155, 242, 255))
        for k in range(10):
            sx = x - 12 + k * 60
            d.line([(sx, y - 12), (sx + 18, y + 4)], fill=(195, 245, 255), width=2)

    # Bottom bold scratched Leo message
    d.line([(110, 1175), (W - 110, 1175)], fill=(120, 195, 235), width=4)
    msg1 = "LEO — SORRY."
    msg2 = "NOBODY SURVIVES TWO WINTERS."
    b1 = d.textbbox((0, 0), msg1, font=ImageFont.truetype(font_path, 76))
    b2 = d.textbbox((0, 0), msg2, font=f_note)
    _carved(((W - (b1[2] - b1[0])) // 2, 1218), msg1, ImageFont.truetype(font_path, 76), (255, 232, 180))
    _carved(((W - (b2[2] - b2[0])) // 2, 1326), msg2, f_note, (215, 240, 255))

    d.rectangle([18, 18, W - 18, H - 18], outline=(110, 185, 230), width=12)
    im.save(out_p, "PNG")
    return out_p


def _ensure_wall_textures():
    tex_dir = os.path.join(C.ROOT, "assets", "generated", "textures")
    os.makedirs(tex_dir, exist_ok=True)
    v1_p = os.path.join(tex_dir, "ny_prison_wall_v1.png")
    v2_p = os.path.join(tex_dir, "ny_prison_wall_v2.png")
    if not (os.path.isfile(v1_p) and os.path.getsize(v1_p) > 40_000):
        _render_wall_png(v1_p, include_v2=False)
    if not (os.path.isfile(v2_p) and os.path.getsize(v2_p) > 40_000):
        _render_wall_png(v2_p, include_v2=True)
    return v1_p, v2_p


def _noisy_ice_panel(name, loc, size, subdivs=(10, 6), amp=0.55, seed=1, material=None):
    """Create a thick displaced ice wall/ceiling panel with faceted relief so zero flat cubes appear."""
    rng = random.Random(seed)
    sx, sy, sz = size
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=max(subdivs[0], subdivs[1]), use_grid_fill=True)
    for v in bm.verts:
        # Displace along shortest thickness axis for organic cave walls
        n = (math.sin(v.co.x * 0.45 + seed) * math.cos(v.co.y * 0.42 - seed) + math.sin(v.co.z * 0.55)) * 0.5
        if sx < sy and sx < sz:
            v.co.x += n * amp + rng.uniform(-amp * 0.28, amp * 0.28)
        elif sy < sx and sy < sz:
            v.co.y += n * amp + rng.uniform(-amp * 0.28, amp * 0.28)
        else:
            v.co.z += n * amp + rng.uniform(-amp * 0.28, amp * 0.28)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    if material is not None:
        me.materials.append(material)
    ob = C._link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.visible_shadow = True
    return ob


def build(rng, lk):
    # Strictly dark world inside cave (zero sky leak!)
    C.build_night_sky(zenith="#010308", mid="#01030a", horizon="#020612", stars=0)

    ice_wall_m = C.ice_mat("ny_pr_wall", "#1e4b76", rough=0.30, emit_str=0.06, coat=0.75)
    ice_dark_m = C.ice_mat("ny_pr_dark", "#102d4d", rough=0.36, emit_str=0.03, coat=0.65)
    ice_floor_m = C.ice_mat("ny_pr_floor", "#2b5e8d", rough=0.14, emit_str=0.05, coat=0.95)
    crystal_m = C.ice_mat("ny_pr_crys", "#76d5ff", rough=0.10, emit_str=0.55, coat=1.0)

    # Strictly ENCLOSED 4-wall + floor + ceiling chamber (x=-16..16, y=-11..+27, z=0..15)
    # Cutaway lets wide shots placed behind a wall see cleanly inside without ever showing outside sky behind the subject!
    from sets import cutaway
    _noisy_ice_panel("pr_floor", (0.0, 8.0, -0.45), (34.0, 42.0, 0.9), subdivs=(8, 8), amp=0.12, seed=1, material=ice_floor_m)
    _noisy_ice_panel("pr_ceil", (0.0, 8.0, 14.8), (34.0, 42.0, 1.4), subdivs=(8, 8), amp=0.65, seed=2, material=ice_dark_m)
    w_back = _noisy_ice_panel("pr_back", (0.0, -10.8, 7.2), (34.0, 1.8, 16.0), subdivs=(8, 6), amp=0.72, seed=3, material=ice_wall_m)
    w_front = _noisy_ice_panel("pr_front", (0.0, 26.8, 7.2), (34.0, 1.8, 16.0), subdivs=(8, 6), amp=0.65, seed=4, material=ice_dark_m)
    w_left = _noisy_ice_panel("pr_left", (-15.8, 8.0, 7.2), (1.8, 42.0, 16.0), subdivs=(8, 6), amp=0.78, seed=5, material=ice_wall_m)
    w_right = _noisy_ice_panel("pr_right", (15.8, 8.0, 7.2), (1.8, 42.0, 16.0), subdivs=(8, 6), amp=0.78, seed=6, material=ice_wall_m)
    cutaway([w_front], (0.0, 25.8, 7.0), (0.0, -1.0, 0.0))
    cutaway([w_back], (0.0, -9.8, 7.0), (0.0, 1.0, 0.0))
    cutaway([w_left], (-14.8, 8.0, 7.0), (1.0, 0.0, 0.0))
    cutaway([w_right], (14.8, 8.0, 7.0), (-1.0, 0.0, 0.0))

    # Readable scratched glass wall v1 & v2 mounted flush in front of back wall (y = -9.15, facing +Y)
    # Toggled dynamically per frame via bake.json "wall_v" (1 or 2) -> zero extra batch launches!
    v1_path, v2_path = _ensure_wall_textures()
    gw, gh = 15.6, 11.7
    for ver, tpath in ((1, v1_path), (2, v2_path)):
        wm = bpy.data.materials.new(f"ny_pr_names_mat_v{ver}")
        wm.use_nodes = True
        nt = wm.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 0.58
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.15
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(tpath, check_existing=True)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.05
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        me = bpy.data.meshes.new(f"ny_pr_glass_wall_v{ver}")
        verts = [(-gw * 0.5, 0.0, 0.0), (gw * 0.5, 0.0, 0.0), (gw * 0.5, 0.0, gh), (-gw * 0.5, 0.0, gh)]
        me.from_pydata(verts, [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap")
        # Looking from +Y toward -Y: +X is screen-left (U=0), -X is screen-right (U=1)
        for li, co in enumerate([(1.0, 0.0), (0.0, 0.0), (0.0, 1.0), (1.0, 1.0)]):
            uv.data[li].uv = co
        me.materials.append(wm)
        gw_ob = C._link(bpy.data.objects.new(f"ny_pr_glass_wall_v{ver}", me))
        gw_ob.location = (0.0, -9.15, 0.65)
        gw_ob.visible_shadow = False
        gw_ob["dyn_wall"] = ver
        gw_ob.hide_render = (ver != 1)

    # Beveled ice frame molding around the scratched glass wall
    frame_m = C.ice_mat("ny_pr_frame", "#53b8f0", rough=0.16, emit_str=0.22, coat=0.95)
    C.bevel_box("pr_f_top", (0.0, -9.1, 12.55), (gw + 0.9, 0.55, 0.55), frame_m, bevel=0.08)
    C.bevel_box("pr_f_bot", (0.0, -9.1, 0.55), (gw + 0.9, 0.55, 0.55), frame_m, bevel=0.08)
    C.bevel_box("pr_f_l", (-gw * 0.5 - 0.3, -9.1, 6.5), (0.55, 0.55, gh + 0.6), frame_m, bevel=0.08)
    C.bevel_box("pr_f_r", (gw * 0.5 + 0.3, -9.1, 6.5), (0.55, 0.55, gh + 0.6), frame_m, bevel=0.08)

    # Monolithic cloudy cracked-ice wall on RIGHT wall (x = +14.0, y = -0.5, facing -X) — NO prison bars!
    mono_m = C.ice_mat("pr_mono_lf", "#1d5a94", rough=0.34, emit_str=0.28, coat=0.88)
    C.bevel_box("pr_id_frame_l", (14.3, -3.15, 3.8), (0.95, 0.65, 7.8), frame_m, bevel=0.10)
    C.bevel_box("pr_id_frame_r", (14.3, 2.15, 3.8), (0.95, 0.65, 7.8), frame_m, bevel=0.10)
    C.bevel_box("pr_id_frame_t", (14.3, -0.5, 7.75), (0.95, 5.95, 0.68), frame_m, bevel=0.10)
    C.bevel_box("pr_mono_slab", (14.35, -0.5, 3.75), (0.95, 4.85, 7.3), mono_m, bevel=0.08)
    # Organic glowing jagged ice fissure cracks etched into the monolithic slab
    for ci, (cz, cy, clen, rot_x) in enumerate((
        (4.8, -0.9, 1.85, 0.62), (3.8, -0.2, 2.10, -0.48), (2.7, -1.1, 1.55, 0.35),
        (5.4, 0.4, 1.45, -0.72), (3.1, 0.6, 1.65, 0.55), (2.1, 0.1, 1.30, -0.28),
    )):
        C.bevel_box(f"pr_mono_cr_{ci}", (13.84, cy, cz), (0.06, clen, 0.08),
                    emit_mat("pr_id_em", "#9eeeff", 2.0), rot=(rot_x, 0.0, 0.0), bevel=0.01, shadow=False)
    # Cool rim light behind chipping area so hero silhouette & zipper hands pop crisply!
    C.point_light("pr_door_rim", (13.2, -0.5, 4.4), 520.0, color="#8ee2ff", radius=2.2, shadow=False)

    # Hanging icicles across the ceiling (clear around crack opening)
    for k in range(44):
        ix = rng.uniform(-10.8, 10.8)
        iy = rng.uniform(-8.6, 12.2)
        if abs(ix) < 2.6 and abs(iy + 2.2) < 2.6:
            continue
        il = rng.uniform(1.1, 3.4)
        C.cyl(f"pr_ic_{k}", (ix, iy, 13.7 - il * 0.48), rng.uniform(0.16, 0.36), 0.02, il, crystal_m,
              segs=5, rot=(math.pi, 0, rng.uniform(0, 3.14)), shadow=False)

    # Faceted ice boulders clustered in all 4 corners
    for ci, (bx, by) in enumerate([(-10.2, -7.8), (10.2, -7.8), (-10.0, 11.4), (10.0, 11.4)]):
        for j in range(3):
            ox = bx + rng.uniform(-1.5, 1.5)
            oy = by + rng.uniform(-1.5, 1.5)
            C.cyl(f"pr_bould_{ci}_{j}", (ox, oy, rng.uniform(0.7, 1.8)), rng.uniform(1.2, 2.3), rng.uniform(0.2, 0.9),
                  rng.uniform(2.2, 5.2), crystal_m if j == 0 else ice_wall_m, segs=6,
                  rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 3.14)))

    # Floor luminous ice cracks
    cr_m = emit_mat("ny_pr_fcr", "#73d5ff", 0.95)
    for i, ((x0, y0), (x1, y1)) in enumerate([((-6, -5), (0, -1)), ((0, -1), (6, -4)), ((0, -1), (-2, 6)), ((2, 1), (7, 5))]):
        dx, dy = x1 - x0, y1 - y0
        C.bevel_box(f"pr_fcr_{i}", ((x0 + x1) * 0.5, (y0 + y1) * 0.5, 0.04), (math.hypot(dx, dy), 0.11, 0.04),
                    cr_m, rot=(0, 0, math.atan2(dy, dx)), bevel=0.005, shadow=False)

    # Cold blue cave lighting (cooled & dimmed smoothly across Day 1 -> Day 300 via day_prog!)
    C.point_light("pr_cold_key", (0.0, 4.2, 8.2), 720.0, color="#67b8ff", radius=3.5, shadow=False)
    C.point_light("pr_wall_fill", (0.0, -3.5, 6.2), 290.0, color="#8ad8ff", radius=3.8, shadow=False)
    C.point_light("pr_low_bounce", (0.0, 4.5, 1.8), 180.0, color="#4eb8ff", radius=3.2, shadow=False)
    C.point_light("pr_left_rim", (-8.5, -1.0, 4.0), 220.0, color="#409cff", radius=2.2, shadow=False)
    C.point_light("pr_right_rim", (8.5, -1.0, 4.0), 220.0, color="#409cff", radius=2.2, shadow=False)

    # REAL JAGGED CEILING FISSURE + DRAMATIC GOLDEN GOD-RAY CONE (NO 3 flat white bars!)
    # ALWAYS built and toggled per-frame via dyn_beam so ALL ny_prison beats share 1 single batch launch!
    crack_em = emit_mat("pr_crack_gold", "#ffbe3b", 12.0)
    crack_edge_em = emit_mat("pr_crack_amb", "#ff9418", 5.5)
    # Tapered irregular lightning-like fissure across ceiling (x=-3.4..+3.5, y=-2.0)
    fissure_segs = [
        ((-2.9, -2.55, 13.78), (-1.9, -2.05, 13.72), 0.10),
        ((-1.9, -2.05, 13.72), (-0.7, -2.25, 13.70), 0.22),
        ((-0.7, -2.25, 13.70), (0.2,  -1.85, 13.68), 0.34),
        ((0.2,  -1.85, 13.68), (1.3,  -2.20, 13.70), 0.24),
        ((1.3,  -2.20, 13.70), (2.5,  -1.60, 13.74), 0.14),
        ((0.0,  -1.92, 13.72), (0.55, -0.75, 13.76), 0.10),
        ((-0.9, -2.18, 13.74), (-1.55, -3.25, 13.78), 0.09),
    ]
    for si, (p0, p1, thick) in enumerate(fissure_segs):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy) + 0.18
        ang = math.atan2(dy, dx)
        mid = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, (p0[2] + p1[2]) * 0.5)
        co = C.bevel_box(f"pr_ceil_crack_{si}", mid, (ln, thick, 0.20), crack_em, rot=(0.0, 0.0, ang), bevel=0.03, shadow=False)
        co["dyn_beam"] = True
        co.hide_render = True
        ao = C.bevel_box(f"pr_ceil_glow_{si}", (mid[0], mid[1], mid[2] - 0.08), (ln * 1.08, thick * 2.1, 0.12), crack_edge_em, rot=(0.0, 0.0, ang), bevel=0.03, shadow=False)
        ao["dyn_beam"] = True
        ao.hide_render = True

    # Three crossed soft UV-faded golden god-ray curtains pouring straight down onto hero!
    ray_mat = bpy.data.materials.new("pr_soft_ray_mat")
    ray_mat.use_nodes = True
    rnt = ray_mat.node_tree
    rnt.nodes.clear()
    rout = rnt.nodes.new("ShaderNodeOutputMaterial")
    rem = rnt.nodes.new("ShaderNodeEmission")
    rem.inputs["Color"].default_value = (1.0, 0.78, 0.30, 1.0)
    rem.inputs["Strength"].default_value = 3.8
    rtc = rnt.nodes.new("ShaderNodeTexCoord")
    rsep = rnt.nodes.new("ShaderNodeSeparateXYZ")
    rnt.links.new(rtc.outputs["UV"], rsep.inputs["Vector"])
    rx = rnt.nodes.new("ShaderNodeValToRGB")
    rx.color_ramp.interpolation = "EASE"
    rx.color_ramp.elements[0].position = 0.0
    rx.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    rx.color_ramp.elements[1].position = 1.0
    rx.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    rx_mid = rx.color_ramp.elements.new(0.5)
    rx_mid.color = (1.0, 1.0, 1.0, 1.0)
    rnt.links.new(rsep.outputs["X"], rx.inputs["Fac"])
    ry = rnt.nodes.new("ShaderNodeValToRGB")
    ry.color_ramp.interpolation = "EASE"
    ry.color_ramp.elements[0].position = 0.0
    ry.color_ramp.elements[0].color = (0.04, 0.04, 0.04, 1.0)
    ry.color_ramp.elements[1].position = 1.0
    ry.color_ramp.elements[1].color = (0.34, 0.34, 0.34, 1.0)
    ry_mid = ry.color_ramp.elements.new(0.58)
    ry_mid.color = (0.18, 0.18, 0.18, 1.0)
    rnt.links.new(rsep.outputs["Y"], ry.inputs["Fac"])
    rmul = rnt.nodes.new("ShaderNodeMath")
    rmul.operation = "MULTIPLY"
    rnt.links.new(rx.outputs["Color"], rmul.inputs[0])
    rnt.links.new(ry.outputs["Color"], rmul.inputs[1])
    rtr = rnt.nodes.new("ShaderNodeBsdfTransparent")
    rmx = rnt.nodes.new("ShaderNodeMixShader")
    rnt.links.new(rmul.outputs["Value"], rmx.inputs[0])
    rnt.links.new(rtr.outputs[0], rmx.inputs[1])
    rnt.links.new(rem.outputs[0], rmx.inputs[2])
    rnt.links.new(rmx.outputs[0], rout.inputs["Surface"])
    try:
        ray_mat.surface_render_method = "BLENDED"
    except Exception:
        pass
    for r_idx, ryaw in enumerate((0.0, 0.65, -0.65)):
        rme = bpy.data.meshes.new(f"pr_gold_ray_{r_idx}")
        rbm = bmesh.new()
        v0 = rbm.verts.new((-2.2, 0.0, 0.0))
        v1 = rbm.verts.new((2.2, 0.0, 0.0))
        v2 = rbm.verts.new((0.9, 0.0, 12.6))
        v3 = rbm.verts.new((-0.9, 0.0, 12.6))
        f = rbm.faces.new((v0, v1, v2, v3))
        f.smooth = True
        uvl = rbm.loops.layers.uv.new("UVMap")
        for loop, co in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            loop[uvl].uv = co
        rbm.to_mesh(rme)
        rbm.free()
        rme.materials.append(ray_mat)
        rob = C._link(bpy.data.objects.new(f"pr_gold_ray_{r_idx}", rme))
        rob.location = (0.0, -2.0, 1.15)
        rob.rotation_euler = (0.0, 0.0, ryaw)
        rob.visible_shadow = False
        rob["dyn_beam"] = True
        rob.hide_render = True

    gtop = C.point_light("pr_gold_top", (0.0, -2.0, 11.8), 1650.0, color="#ffcf5d", radius=1.8, shadow=False)
    gpool = C.point_light("pr_gold_pool", (0.0, -1.6, 2.2), 1150.0, color="#ffbe44", radius=2.2, shadow=False)
    gtop["dyn_beam"] = True
    gpool["dyn_beam"] = True
    gtop["base_energy"] = 1650.0
    gpool["base_energy"] = 1150.0
    gtop.hide_render = True
    gpool.hide_render = True

    # Lightweight interior volume scatter so blue & gold light shafts glow visibly
    C.build_volume_box("ny_pr_vol", loc=(0.0, 1.5, 6.8), size=(24.5, 25.5, 14.0), density=0.0065, color="#6cb4f0")
