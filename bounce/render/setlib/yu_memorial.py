"""yu_memorial: Reflective rainy night/overcast memorial park with stone lanterns, wet cobblestones, sakura/cypress trees & horizon hills."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _yu_common as U  # noqa: E402
from _yu_common import cyl  # noqa: E402
from sets import _noise_mat, emit_mat, plane  # noqa: E402


def _build_stone_lantern(name, loc, gran_m, paper_m, energy=240.0):
    x, y, z = loc
    U.bevel_box(name + "_base", (x, y, z + 0.25), (1.05, 1.05, 0.50), gran_m, bevel=0.04)
    cyl(name + "_post", (x, y, z + 1.05), 0.24, 1.15, gran_m, segs=8)
    U.bevel_box(name + "_plat", (x, y, z + 1.70), (0.95, 0.95, 0.22), gran_m, bevel=0.03)
    U.bevel_box(name + "_glow", (x, y, z + 2.12), (0.52, 0.52, 0.64), paper_m, bevel=0.02)
    for cx, cy in ((-0.26, -0.26), (0.26, -0.26), (-0.26, 0.26), (0.26, 0.26)):
        U.bevel_box(f"{name}_p_{cx:.2f}_{cy:.2f}", (x + cx, y + cy, z + 2.12), (0.10, 0.10, 0.68), gran_m, bevel=0.01)
    U.bevel_box(name + "_roof", (x, y, z + 2.62), (1.18, 1.18, 0.26), gran_m, bevel=0.06)
    U.bevel_box(name + "_fin", (x, y, z + 2.86), (0.34, 0.34, 0.24), gran_m, bevel=0.05)
    if energy > 0:
        U.point_light(name + "_lt", (x, y, z + 2.15), energy, "#ffca78", radius=0.6, shadow=False)


def build(rng, lk):
    lk_name = str(lk.get("name", "rain"))
    is_night = (lk_name == "night") or bool(lk.get("night"))
    U.build_atmospheric_sky(preset="yu_night" if is_night else "yu_rain")

    grass_m = _noise_mat("yu_mm_gr", "#2a3f29" if is_night else "#4f7a44", "#385436" if is_night else "#628e54", scale=7.5, rough=0.88, bump=0.06, detail=2)
    # Wet reflective stone plaza & cobble walk catching warm candle & lantern reflections
    path_m = U.puddle_asphalt_mat("yu_mm_st", "#3e4654" if is_night else "#667080", "#2f3642" if is_night else "#525b69", "#171c24", puddle_amount=0.48, rough_dry=0.58, rough_wet=0.05, scale=0.32)
    gran_m = U.matte_mat("yu_mm_gn", "#626d7d" if is_night else "#8590a0", 0.68)
    pillar_m = U.matte_mat("yu_mm_pil", "#4b5463", 0.74)

    plane("yu_mm_ground", -105, -105, 105, 105, -0.04, grass_m)
    U.bevel_box("yu_mm_path", (0.0, -1.0, 0.0), (6.6, 22.0, 0.14), path_m, bevel=0.04)
    U.bevel_box("yu_mm_pad", (0.0, -5.2, 0.06), (9.4, 6.2, 0.16), path_m, bevel=0.05)

    # Wrought-iron park fence w/ beveled granite gate pillars & stone lanterns
    U.build_picket_fence("yu_mm_fnc_l", (-16.0, -8.8), (-4.4, -8.8), h=1.85, col="#353d49")
    U.build_picket_fence("yu_mm_fnc_r", (4.4, -8.8), (16.0, -8.8), h=1.85, col="#353d49")
    for px in (-4.4, 4.4, -16.0, 16.0):
        U.bevel_box(f"yu_mm_gp_{px:.1f}", (px, -8.8, 1.35), (0.85, 0.85, 2.7), pillar_m, bevel=0.05)
        U.bevel_box(f"yu_mm_gpc_{px:.1f}", (px, -8.8, 2.78), (0.98, 0.98, 0.22), gran_m, bevel=0.04)

    paper_m = emit_mat("yu_mm_pap", "#ffd27d", 4.6 if is_night else 2.8)
    _build_stone_lantern("yu_mm_lan_l", (-4.4, -4.4, 0.08), gran_m, paper_m, energy=260.0 if is_night else 140.0)
    _build_stone_lantern("yu_mm_lan_r", (4.4, -4.4, 0.08), gran_m, paper_m, energy=260.0 if is_night else 140.0)

    U.build_streetlamp("yu_mm_lamp_l", (-7.6, -6.2, 0.0), h=9.2, color="#ffd88e", energy=480.0 if is_night else 300.0)
    U.build_streetlamp("yu_mm_lamp_r", (7.6, -6.2, 0.0), h=9.2, color="#ffd88e", energy=420.0 if is_night else 260.0)
    U.build_bench("yu_mm_bench", (6.2, -1.8, 0.0), yaw=-90.0)

    # Granite memorial stele & recessed inscribed plaque
    U.bevel_box("yu_mm_base1", (0.0, -5.8, 0.42), (4.8, 2.4, 0.62), gran_m, bevel=0.06)
    U.bevel_box("yu_mm_stone", (0.0, -5.8, 2.48), (3.2, 0.92, 3.65), gran_m, bevel=0.10)
    U.bevel_box("yu_mm_cap", (0.0, -5.8, 4.42), (3.55, 1.10, 0.30), gran_m, bevel=0.06)
    plaque_m = U.matte_mat("yu_mm_plq", "#3a424d" if is_night else "#4c5563", 0.72)
    U.bevel_box("yu_mm_plaque", (0.0, -5.30, 2.68), (2.2, 0.06, 1.65), plaque_m, bevel=0.02)

    # Bright yellow flowers bouquet + warm candles
    stem_m = U.matte_mat("yu_mm_stm", "#3d7a47", 0.84)
    petal_m = emit_mat("yu_mm_yel", "#ffd633", 0.95 if is_night else 0.75)
    wrap_m = U.matte_mat("yu_mm_wrp", "#efe8da", 0.86)
    U.bevel_box("yu_mm_wrap", (-1.35, -2.75, 0.42), (0.94, 0.72, 0.52), wrap_m, rot=(28, 0, -18), bevel=0.07)
    for fi in range(8):
        ang = fi * 0.8
        fx = -1.35 + math.cos(ang) * 0.34
        fy = -2.65 + math.sin(ang) * 0.22
        fz = 0.86 + (fi % 3) * 0.14
        cyl(f"yu_mm_st_{fi}", (fx, fy, fz - 0.24), 0.03, 0.48, stem_m, segs=6)
        U.bevel_box(f"yu_mm_fl_{fi}", (fx, fy, fz), (0.28, 0.28, 0.22), petal_m, rot=(10, 12, fi * 35), bevel=0.06)

    wax_m = U.matte_mat("yu_mm_wax", "#faf4e6", 0.78)
    flame_m = emit_mat("yu_mm_flm", "#ffc65c", 8.5 if is_night else 6.0)
    for ci, (cx, cy, ch) in enumerate([
        (-0.95, -3.15, 0.62), (-0.48, -3.05, 0.44), (1.42, -3.22, 0.72),
        (1.88, -3.12, 0.46), (2.28, -3.20, 0.58),
    ]):
        cyl(f"yu_mm_wx_{ci}", (cx, cy, 0.14 + ch * 0.5), 0.12, ch, wax_m, segs=10)
        U.bevel_box(f"yu_mm_fm_{ci}", (cx, cy, 0.14 + ch + 0.15), (0.11, 0.11, 0.28), flame_m, bevel=0.04)
    U.point_light("yu_mm_candle_lt", (0.55, -2.95, 1.45), 540.0 if is_night else 340.0, "#ffcf82", radius=0.8, shadow=False)

    # Multi-layered dark sakura & pine/cypress trees + horizon hills/skyline
    tree_cols = [("#345233", "#466b43"), ("#82516e", "#9e6688"), ("#2d472e", "#3c5c3d")] if is_night else [("#568548", "#6b9c5a"), ("#b87c96", "#d193ad"), ("#4c7840", "#608f52")]
    for i, (tx, ty, th, tr) in enumerate([
        (-9.8, -12.6, 12.0, 3.2), (-2.8, -16.0, 13.0, 3.6), (5.2, -14.8, 12.4, 3.3),
        (11.0, -11.4, 11.4, 3.0), (-14.5, -6.8, 10.8, 2.9), (14.5, -6.2, 11.2, 3.0),
    ]):
        c1, c2 = tree_cols[i % len(tree_cols)]
        U.build_layered_tree(f"yu_mm_lt_{i}", (tx, ty, 0.0), h=th, r=tr, leaf_col=c1, leaf_col2=c2, seed=60 + i)

    U.build_bush_cluster("yu_mm_bsh_l", (-6.2, -5.8, 0.0), scale=0.95, col="#44693d" if is_night else "#5f8f4e", flowers="#ffd44d", seed=71)
    U.build_bush_cluster("yu_mm_bsh_r", (6.2, -5.8, 0.0), scale=0.95, col="#44693d" if is_night else "#5f8f4e", flowers="#ffd44d", seed=72)
    U.build_horizon_backdrop("yu_mm_hz", is_night=is_night, is_sunset=False, is_rain=(not is_night), radius_hills=70.0)
    U.build_rain_streaks("yu_mm_rain", center=(0.0, -2.0, 5.2), span=(24.0, 18.0, 11.0), n=140, seed=133)
