"""yu_cafe: Bright cozy warm honey-wood cafe interior matching screen3.jpg."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _yu_common as U  # noqa: E402
from _yu_common import cyl  # noqa: E402
from sets import _noise_mat, emit_mat, plane  # noqa: E402


def build(rng, lk):
    U.build_rain_sky(zenith="#d8e3f2", horizon="#f0e8df", strength=1.18)
    floor_m = _noise_mat("yu_cf_fl", "#b87e48", "#c9925a", scale=6.0, rough=0.78, bump=0.04, detail=2)
    wall_m = U.matte_mat("yu_cf_wall", "#ebd2a2", 0.88)
    wain_m = U.matte_mat("yu_cf_wain", "#c99056", 0.84)
    wood_t = U.matte_mat("yu_cf_tab", "#b87b44", 0.72)
    booth_m = U.matte_mat("yu_cf_bth", "#9e3b42", 0.82)
    metal_m = U.matte_mat("yu_cf_met", "#4a525e", 0.58)
    win_bg = emit_mat("yu_cf_out", "#bcd2eb", 1.35)

    # Bright warm cozy room shell (no dark walls anywhere!)
    plane("yu_cf_floor", -20, -20, 20, 20, 0.0, floor_m)
    U.bevel_box("yu_cf_w_low", (0.0, -5.6, 1.35), (20.0, 0.5, 2.7), wain_m, bevel=0.04)
    U.bevel_box("yu_cf_w_top", (0.0, -5.6, 8.2), (20.0, 0.5, 2.0), wall_m, bevel=0.04)
    for px in (-8.5, -4.2, 4.2, 8.5):
        U.bevel_box(f"yu_cf_pil_{px}", (px, -5.55, 5.0), (0.85, 0.62, 6.2), wain_m, bevel=0.04)
    # Bright clean window overlooking soft pastel daylight sky + rounded trees silhouette
    U.bevel_box("yu_cf_sky_p", (0.0, -8.2, 5.1), (18.0, 0.2, 6.8), win_bg, bevel=0.0)
    U.build_pastel_tree("yu_cf_tr_l", (-2.2, -7.2, 0.0), h=8.8, r=2.3, leaf_col="#92ca62", seed=31)
    U.build_pastel_tree("yu_cf_tr_r", (2.8, -7.3, 0.0), h=8.4, r=2.2, leaf_col="#e5b458", seed=32)

    U.bevel_box("yu_cf_wl", (-9.6, -1.0, 4.6), (0.5, 11.0, 9.2), wall_m, bevel=0.04)
    U.bevel_box("yu_cf_wr", (9.6, -1.0, 4.6), (0.5, 11.0, 9.2), wall_m, bevel=0.04)
    U.bevel_box("yu_cf_ceil", (0.0, -1.0, 9.1), (20.0, 11.0, 0.4), wain_m, bevel=0.02)

    # Cozy booth seating + bright oak table centered at (0.0, -1.9)
    for sx in (-3.3, 3.3):
        U.bevel_box(f"yu_cf_seat_{sx}", (sx, -1.9, 0.85), (1.45, 3.8, 1.7), booth_m, bevel=0.08)
        U.bevel_box(f"yu_cf_back_{sx}", (sx + (0.62 if sx > 0 else -0.62), -1.9, 2.25), (0.38, 3.8, 2.8), booth_m, bevel=0.08)
    U.bevel_box("yu_cf_table", (0.0, -1.9, 2.32), (2.75, 2.2, 0.16), wood_t, bevel=0.04)
    cyl("yu_cf_tleg", (0.0, -1.9, 1.15), 0.16, 2.3, metal_m, segs=10)
    U.bevel_box("yu_cf_tbase", (0.0, -1.9, 0.08), (1.2, 1.2, 0.14), metal_m, bevel=0.03)

    # Crisp red tray + basket of golden crispy fries + outlined falling fry
    tray_m = U.matte_mat("yu_cf_tray", "#d93c3e", 0.72)
    pap_m = U.matte_mat("yu_cf_pap", "#fbf6ea", 0.86)
    fry_m = U.matte_mat("yu_cf_fry", "#f7c443", 0.76)
    U.bevel_box("yu_cf_tray", (0.0, -1.9, 2.44), (1.28, 0.92, 0.08), tray_m, bevel=0.02)
    U.bevel_box("yu_cf_bask", (0.0, -1.9, 2.60), (0.76, 0.56, 0.28), pap_m, bevel=0.03)
    for fi in range(14):
        fx = -0.26 + (fi % 5) * 0.13 + rng.uniform(-0.02, 0.02)
        fy = -2.06 + (fi // 5) * 0.15 + rng.uniform(-0.02, 0.02)
        U.bevel_box(f"yu_cf_fry_{fi}", (fx, fy, 2.78 + rng.uniform(-0.04, 0.14)), (0.075, 0.075, 0.52), fry_m,
                    rot=(rng.uniform(-22, 22), rng.uniform(-20, 20), rng.uniform(0, 180)), bevel=0.015)

    dfry = U.bevel_box("yu_fry_drop", (0.0, -1.5, 3.35), (0.085, 0.085, 0.58), fry_m, rot=(25, 18, 0), bevel=0.018)
    dfry["dyn_fry_drop"] = True

    mug_a = U.matte_mat("yu_cf_muga", "#f5f1e9", 0.65)
    mug_b = U.matte_mat("yu_cf_mugb", "#2d6949", 0.65)
    cyl("yu_cf_cup1", (-0.88, -1.52, 2.64), 0.20, 0.48, mug_a, segs=12)
    cyl("yu_cf_cup2", (0.86, -2.22, 2.64), 0.20, 0.48, mug_b, segs=12)
    cyl("yu_cf_ketch", (0.95, -1.38, 2.72), 0.14, 0.64, tray_m, segs=10)

    bulb_m = emit_mat("yu_cf_bulb", "#ffe7b0", 6.5)
    for lx, ly in ((0.0, -1.9), (-4.6, -2.2), (4.6, -2.2)):
        cyl(f"yu_cf_cord_{lx}", (lx, ly, 7.6), 0.03, 3.2, metal_m, segs=6)
        U.bevel_box(f"yu_cf_shd_{lx}", (lx, ly, 6.0), (0.68, 0.68, 0.28), metal_m, bevel=0.05)
        cyl(f"yu_cf_blb_{lx}", (lx, ly, 5.76), 0.16, 0.30, bulb_m, segs=10)

    # Broad even warm lighting so faces & hoodies pop richly with zero blowout (like screen3.jpg!)
    U.spot_light("yu_cf_key", (0.0, 2.4, 6.2), (0.0, -1.9, 2.6), 420.0, "#ffedd2", cone_deg=88.0, blend=0.75, radius=1.2, shadow=True)
    U.point_light("yu_cf_fill_l", (-4.2, 2.8, 5.2), 140.0, "#fff0d6", radius=1.8, shadow=False)
    U.point_light("yu_cf_fill_r", (4.2, 2.8, 5.2), 140.0, "#fff0d6", radius=1.8, shadow=False)
