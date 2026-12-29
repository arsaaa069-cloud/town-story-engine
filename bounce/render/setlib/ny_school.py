"""ny_school: Winter school facade with golden garlands, small entrance trees, snowman, snowy benches, lamps."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _ny_common as C  # noqa: E402
from sets import _noise_mat, emit_mat, mat, plane  # noqa: E402


def build(rng, lk):
    C.build_night_sky(zenith="#08061c", mid="#16143b", horizon="#3a2852", stars=140)
    snow_m = _noise_mat("ny_sc_snow", "#cbdcf2", "#f2f7ff", scale=9.0, rough=0.60, bump=0.18, detail=2)
    plane("ny_sc_ground", -200, -200, 200, 200, 0.0, snow_m)

    C.build_cobblestone_plaza("ny_sc_walk", -14.0, -10.5, 14.0, 9.5, z_top=0.05, seed=21)
    C.build_snow_drifts("ny_sc_drift", 0.0, -6.0, 28.0, 44.0, n_mounds=22, seed=23)

    # Grand beveled brick/stone school facade at y = -15 facing +Y
    brick = mat("ny_sc_brick", "#6d3b38", 0.80)
    stone = mat("ny_sc_stone", "#d9d2c5", 0.65)
    roof = mat("ny_sc_roof", "#23344a", 0.72)
    snow_cap = mat("ny_sc_cap", "#eef5ff", 0.56)
    win_m = emit_mat("ny_sc_win", "#ffcb6b", 3.1)
    frame_m = mat("ny_sc_frame", "#262e3a", 0.60)
    door_m = mat("ny_sc_door", "#4f311f", 0.58)
    gold_m = C.metal_mat("ny_sc_gold", "#f2bd3f", metallic=0.88, rough=0.22)

    Y0 = -15.0
    C.bevel_box("sc_plinth", (0, Y0, 0.65), (34.0, 11.0, 1.3), stone, bevel=0.10)
    C.bevel_box("sc_body", (0, Y0, 7.2), (33.0, 10.2, 12.2), brick, bevel=0.14)
    C.bevel_box("sc_cornice", (0, Y0 + 0.3, 13.5), (34.4, 11.2, 0.85), stone, bevel=0.10)
    C.bevel_box("sc_roof", (0, Y0, 15.0), (33.6, 10.8, 2.2), roof, bevel=0.12)
    C.bevel_box("sc_rsnow", (0, Y0 + 0.2, 16.25), (33.4, 10.4, 0.5), snow_cap, bevel=0.12, shadow=False)

    # Central portico columns + pediment + school clock
    C.bevel_box("sc_step1", (0, Y0 + 6.2, 0.25), (10.5, 3.0, 0.5), stone, bevel=0.07)
    C.bevel_box("sc_step2", (0, Y0 + 5.7, 0.65), (9.5, 2.0, 0.45), stone, bevel=0.07)
    for cx in (-4.0, -2.2, 2.2, 4.0):
        C.cyl(f"sc_col_{cx}", (cx, Y0 + 5.6, 4.4), 0.42, 0.36, 7.2, stone, segs=12)
    C.bevel_box("sc_porch_top", (0, Y0 + 5.5, 8.2), (9.6, 2.8, 0.85), stone, bevel=0.08)
    C.bevel_box("sc_pediment", (0, Y0 + 5.1, 15.6), (9.8, 1.4, 4.0), brick, bevel=0.10)
    C.bevel_box("sc_ped_trim", (0, Y0 + 5.2, 17.7), (10.6, 1.7, 0.65), stone, bevel=0.09)
    C.cyl("sc_clock_rim", (0, Y0 + 5.85, 15.6), 1.45, 1.45, 0.26, gold_m, segs=20, rot=(1.5708, 0, 0))
    C.cyl("sc_clock_face", (0, Y0 + 5.95, 15.6), 1.24, 1.24, 0.16, emit_mat("sc_cface", "#fff4d4", 2.4), segs=20, rot=(1.5708, 0, 0), shadow=False)
    C.bevel_box("sc_hand1", (0, Y0 + 6.08, 16.0), (0.12, 0.08, 0.82), frame_m, bevel=0.01, shadow=False)
    C.bevel_box("sc_hand2", (0.28, Y0 + 6.08, 15.6), (0.62, 0.08, 0.12), frame_m, bevel=0.01, shadow=False)

    # Double entrance doors
    C.bevel_box("sc_dframe", (0, Y0 + 5.15, 3.0), (4.2, 0.42, 4.9), stone, bevel=0.07)
    C.bevel_box("sc_door", (0, Y0 + 5.22, 2.9), (3.5, 0.28, 4.5), door_m, bevel=0.05)

    # Warm classroom windows
    for wz in (4.6, 9.8):
        for wx in (-12.5, -8.5, 8.5, 12.5):
            C.bevel_box(f"sc_wf_{wx}_{wz}", (wx, Y0 + 5.15, wz), (2.9, 0.32, 3.1), frame_m, bevel=0.05)
            C.bevel_box(f"sc_wg_{wx}_{wz}", (wx, Y0 + 5.24, wz), (2.4, 0.16, 2.6), win_m, bevel=0.02, shadow=False)
            C.bevel_box(f"sc_ws_{wx}_{wz}", (wx, Y0 + 5.36, wz - 1.62), (3.3, 0.56, 0.28), snow_cap, bevel=0.06, shadow=False)

    # Golden garlands draped across the school facade & portico!
    C.build_garland_string("sc_g1", (-15.8, Y0 + 5.7, 13.0), (-5.0, Y0 + 5.7, 13.0), sag=1.2, n_bulbs=12, emit_str=4.2)
    C.build_garland_string("sc_g2", (5.0, Y0 + 5.7, 13.0), (15.8, Y0 + 5.7, 13.0), sag=1.2, n_bulbs=12, emit_str=4.2)
    C.build_garland_string("sc_g3", (-4.5, Y0 + 6.9, 8.1), (4.5, Y0 + 6.9, 8.1), sag=0.8, n_bulbs=11, emit_str=4.5)
    C.build_garland_string("sc_g4", (-15.8, Y0 + 5.7, 7.6), (-4.5, Y0 + 5.7, 7.6), sag=1.1, n_bulbs=11, emit_str=3.8)
    C.build_garland_string("sc_g5", (4.5, Y0 + 5.7, 7.6), (15.8, Y0 + 5.7, 7.6), sag=1.1, n_bulbs=11, emit_str=3.8)

    # Small decorated trees flanking the entrance + snowman + snowy benches + lamps (wide clearing for 5 kids!)
    for sx in (-8.4, 8.4):
        C.build_big_xmas_tree(f"sc_tree_{sx}", (sx, -8.4, 0.0), h=8.2, r=2.3, seed=55 if sx < 0 else 66)
    C.build_snowman("ny_sc_sm", (11.2, -3.5, 0.0), yaw=-25.0, scale=0.98, hat_col="#233044", scarf_col="#e09f3e")
    C.build_bench("ny_sc_b1", (-10.8, -3.2, 0.0), yaw=20.0)
    C.build_bench("ny_sc_b2", (10.8, 1.8, 0.0), yaw=-150.0)
    for idx, (lx, ly) in enumerate([(-11.8, 5.2), (11.8, 5.2), (-14.0, -5.5), (14.0, -5.5)]):
        C.build_lamp(f"ny_sc_lamp_{idx}", (lx, ly, 0.0), h=8.2, color="#ffd17a", energy=340.0 if idx >= 2 else 0.0)
    for i, (px, py, ph, pr) in enumerate([(-20.0, -5.0, 12.5, 3.5), (20.0, -5.0, 13.0, 3.6), (-22.0, 6.0, 11.5, 3.2), (22.0, 6.0, 12.0, 3.4)]):
        C.build_pine(f"ny_sc_pine_{i}", (px, py, 0.0), h=ph, r=pr, snow=True, seed=70 + i)
