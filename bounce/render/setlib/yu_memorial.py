"""yu_memorial: Clean soft overcast memorial park matching screen1.jpg atmosphere (pale granite, yellow flowers, candles)."""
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
    # Clean soft overcast pastel grey-blue sky (readable, calm, emotional — NO pitch black cave!)
    U.build_rain_sky(zenith="#9cb0c9", horizon="#dfe4eb", strength=1.22)
    grass_m = _noise_mat("yu_mm_gr", "#6d945c", "#84ab6d", scale=7.0, rough=0.88, bump=0.06, detail=2)
    stone_m = U.matte_mat("yu_mm_st", "#b4bcc7", 0.78)
    gran_m = U.matte_mat("yu_mm_gn", "#8e99a8", 0.72)

    plane("yu_mm_ground", -85, -85, 85, 85, -0.04, grass_m)
    U.bevel_box("yu_mm_path", (0.0, -1.0, 0.0), (6.4, 18.0, 0.12), stone_m, bevel=0.04)
    U.bevel_box("yu_mm_pad", (0.0, -5.2, 0.06), (7.6, 5.2, 0.16), stone_m, bevel=0.05)

    # Clean pale-granite memorial stone (gets crisp black ToonOutline!)
    U.bevel_box("yu_mm_base1", (0.0, -5.6, 0.42), (4.6, 2.2, 0.62), gran_m, bevel=0.06)
    U.bevel_box("yu_mm_stone", (0.0, -5.6, 2.45), (3.1, 0.88, 3.6), gran_m, bevel=0.10)
    U.bevel_box("yu_mm_cap", (0.0, -5.6, 4.35), (3.45, 1.05, 0.28), gran_m, bevel=0.06)
    plaque_m = U.matte_mat("yu_mm_plq", "#525b68", 0.75)
    U.bevel_box("yu_mm_plaque", (0.0, -5.12, 2.65), (2.1, 0.06, 1.6), plaque_m, bevel=0.02)

    # Bright yellow flowers bouquet + warm flickering candles prominently placed in front!
    stem_m = U.matte_mat("yu_mm_stm", "#3d7a47", 0.84)
    petal_m = emit_mat("yu_mm_yel", "#ffd633", 0.75)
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
    flame_m = emit_mat("yu_mm_flm", "#ffc65c", 6.5)
    for ci, (cx, cy, ch) in enumerate([
        (-0.95, -3.15, 0.62), (-0.48, -3.05, 0.44), (1.42, -3.22, 0.72),
        (1.88, -3.12, 0.46), (2.28, -3.20, 0.58),
    ]):
        cyl(f"yu_mm_wx_{ci}", (cx, cy, 0.14 + ch * 0.5), 0.12, ch, wax_m, segs=10)
        U.bevel_box(f"yu_mm_fm_{ci}", (cx, cy, 0.14 + ch + 0.15), (0.11, 0.11, 0.28), flame_m, bevel=0.04)
    U.point_light("yu_mm_candle_lt", (0.55, -2.95, 1.45), 320.0, "#ffcf82", radius=0.8, shadow=False)

    # Rounded muted green & soft autumn gold pastel trees blurred dreamily by DoF!
    tree_cols = ("#749e62", "#c89b52", "#6c945c")
    for i, (tx, ty, th, tr) in enumerate([
        (-8.2, -11.5, 11.8, 3.4), (-2.8, -14.8, 12.8, 3.8), (4.6, -13.5, 12.2, 3.5),
        (9.5, -10.2, 11.2, 3.2), (-12.5, -6.5, 10.6, 3.0), (13.0, -5.8, 11.0, 3.2),
    ]):
        U.build_pastel_tree(f"yu_mm_pt_{i}", (tx, ty, 0.0), h=th, r=tr, leaf_col=tree_cols[i % len(tree_cols)], seed=60 + i)

    U.build_rain_streaks("yu_mm_rain", center=(0.0, -2.0, 5.2), span=(22.0, 18.0, 11.0), n=130, seed=133)
