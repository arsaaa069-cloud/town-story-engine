"""yu_memorial: Soft overcast memorial park with cobblestone path, fence, candles, yellow flowers, and layered trees."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _yu_common as U  # noqa: E402
from _yu_common import cyl  # noqa: E402
from sets import _noise_mat, emit_mat, plane  # noqa: E402


def build(rng, lk):
    lk_name = str(lk.get("name", "rain"))
    is_night = (lk_name == "night") or bool(lk.get("night"))
    U.build_atmospheric_sky(preset="yu_night" if is_night else "yu_rain")
    grass_m = _noise_mat("yu_mm_gr", "#385233" if is_night else "#5f8a4f", "#486942" if is_night else "#739e60", scale=7.5, rough=0.88, bump=0.06, detail=2)
    path_m = U.cobble_mat("yu_mm_st", "#6b7482" if is_night else "#a8b0bc", "#565e6b" if is_night else "#9099a6", "#373d47" if is_night else "#606875", scale=0.55, rough=0.74, bump=0.20)
    gran_m = U.matte_mat("yu_mm_gn", "#6d7887" if is_night else "#8e99a8", 0.72)

    plane("yu_mm_ground", -90, -90, 90, 90, -0.04, grass_m)
    U.bevel_box("yu_mm_path", (0.0, -1.0, 0.0), (6.4, 20.0, 0.14), path_m, bevel=0.04)
    U.bevel_box("yu_mm_pad", (0.0, -5.2, 0.06), (8.2, 5.4, 0.16), path_m, bevel=0.05)

    # Wrought-iron low park fence & vintage lamp behind memorial
    U.build_picket_fence("yu_mm_fnc_l", (-14.0, -8.5), (-3.8, -8.5), h=1.8, col="#3b434f")
    U.build_picket_fence("yu_mm_fnc_r", (3.8, -8.5), (14.0, -8.5), h=1.8, col="#3b434f")
    U.build_streetlamp("yu_mm_lamp", (-6.2, -6.2, 0.0), h=9.0, color="#ffe0a6", energy=460.0 if is_night else 280.0)

    # Pale-granite memorial stone
    U.bevel_box("yu_mm_base1", (0.0, -5.6, 0.42), (4.6, 2.2, 0.62), gran_m, bevel=0.06)
    U.bevel_box("yu_mm_stone", (0.0, -5.6, 2.45), (3.1, 0.88, 3.6), gran_m, bevel=0.10)
    U.bevel_box("yu_mm_cap", (0.0, -5.6, 4.35), (3.45, 1.05, 0.28), gran_m, bevel=0.06)
    plaque_m = U.matte_mat("yu_mm_plq", "#454e59" if is_night else "#525b68", 0.75)
    U.bevel_box("yu_mm_plaque", (0.0, -5.12, 2.65), (2.1, 0.06, 1.6), plaque_m, bevel=0.02)

    # Bright yellow flowers bouquet + warm candles
    stem_m = U.matte_mat("yu_mm_stm", "#3d7a47", 0.84)
    petal_m = emit_mat("yu_mm_yel", "#ffd633", 0.90 if is_night else 0.75)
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
    flame_m = emit_mat("yu_mm_flm", "#ffc65c", 8.0 if is_night else 6.0)
    for ci, (cx, cy, ch) in enumerate([
        (-0.95, -3.15, 0.62), (-0.48, -3.05, 0.44), (1.42, -3.22, 0.72),
        (1.88, -3.12, 0.46), (2.28, -3.20, 0.58),
    ]):
        cyl(f"yu_mm_wx_{ci}", (cx, cy, 0.14 + ch * 0.5), 0.12, ch, wax_m, segs=10)
        U.bevel_box(f"yu_mm_fm_{ci}", (cx, cy, 0.14 + ch + 0.15), (0.11, 0.11, 0.28), flame_m, bevel=0.04)
    U.point_light("yu_mm_candle_lt", (0.55, -2.95, 1.45), 520.0 if is_night else 340.0, "#ffcf82", radius=0.8, shadow=False)

    # Multi-layered stylized trees & garden bushes (no single primitive balls!)
    tree_cols = [("#42663b", "#547d4a"), ("#7d6036", "#997745"), ("#3b5936", "#4d7046")] if is_night else [("#5f8f4e", "#74a860"), ("#be8e46", "#d6a456"), ("#568246", "#6b9958")]
    for i, (tx, ty, th, tr) in enumerate([
        (-8.6, -12.0, 11.8, 3.2), (-2.6, -15.2, 12.8, 3.5), (5.0, -14.0, 12.2, 3.3),
        (9.8, -10.8, 11.2, 3.0), (-13.2, -6.5, 10.6, 2.9), (13.4, -5.8, 11.0, 3.0),
    ]):
        c1, c2 = tree_cols[i % len(tree_cols)]
        U.build_layered_tree(f"yu_mm_lt_{i}", (tx, ty, 0.0), h=th, r=tr, leaf_col=c1, leaf_col2=c2, seed=60 + i)

    U.build_bush_cluster("yu_mm_bsh_l", (-5.5, -5.6, 0.0), scale=0.95, col="#5f8f4e", flowers="#ffd44d", seed=71)
    U.build_bush_cluster("yu_mm_bsh_r", (5.5, -5.6, 0.0), scale=0.95, col="#5f8f4e", flowers="#ffd44d", seed=72)
    U.build_rain_streaks("yu_mm_rain", center=(0.0, -2.0, 5.2), span=(22.0, 18.0, 11.0), n=130, seed=133)
