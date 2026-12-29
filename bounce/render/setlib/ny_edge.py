"""ny_edge: Edge of the New Year town square for the finale (lanterns, trees, snowman, hot cocoa stall, garlands, fireworks)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _ny_common as C  # noqa: E402
from sets import _noise_mat, emit_mat, mat, plane  # noqa: E402


def _build_cocoa_stall(loc=(-8.2, -7.2, 0.0), yaw=28.0):
    import math
    x, y, z = loc
    a = math.radians(yaw)
    wood = mat("cc_wood", "#6b4026", 0.72)
    wood_dk = mat("cc_wood_dk", "#472917", 0.78)
    red_st = mat("cc_red", "#c92a2a", 0.62)
    crm_st = mat("cc_cream", "#f4ebd9", 0.65)
    cup_m = mat("cc_cup", "#f8f9fa", 0.35)
    cocoa_m = mat("cc_choco", "#4b2c1a", 0.30)
    snow_m = mat("cc_snow", "#edf4ff", 0.56)
    steam_m = emit_mat("cc_steam", "#eef6ff", 0.65, alpha=0.45)

    def _p(dx, dy, dz):
        return (x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a), z + dz)

    # Wooden counter + base trim + corner posts
    C.bevel_box("cc_base", _p(0, 0, 1.35), (5.8, 2.6, 2.7), wood, yaw=yaw, bevel=0.07)
    C.bevel_box("cc_top", _p(0, 0.1, 2.82), (6.3, 3.0, 0.28), wood_dk, yaw=yaw, bevel=0.05)
    for sx in (-2.65, 2.65):
        for sy in (-1.05, 1.05):
            C.bevel_box(f"cc_post_{sx}_{sy}", _p(sx, sy, 4.9), (0.30, 0.30, 4.4), wood_dk, yaw=yaw, bevel=0.04)
    # Striped red & cream awning + snow lip
    for k in range(7):
        ax = -2.7 + k * 0.90
        C.bevel_box(f"cc_awn_{k}", _p(ax, 0.05, 7.15), (0.90, 3.7, 0.32), red_st if k % 2 == 0 else crm_st,
                    rot=(0.24, 0, a), bevel=0.04)
    C.bevel_box("cc_awnsnow", _p(0, -0.45, 7.55), (6.2, 1.6, 0.24), snow_m, rot=(0.24, 0, a), bevel=0.07, shadow=False)
    # Warm glowing "HOT COCOA" hanging garland & mugs with steam!
    C.build_garland_string("cc_garl", _p(-2.7, 1.45, 6.55), _p(2.7, 1.45, 6.55), sag=0.45, n_bulbs=8, emit_str=4.0)
    for mi, mx in enumerate((-1.4, -0.5, 0.6, 1.5)):
        C.cyl(f"cc_mug_{mi}", _p(mx, 0.45, 3.22), 0.22, 0.20, 0.50, cup_m, segs=12)
        C.cyl(f"cc_liq_{mi}", _p(mx, 0.45, 3.45), 0.18, 0.18, 0.06, cocoa_m, segs=12)
        C.sphere(f"cc_st_{mi}", _p(mx, 0.45, 3.92 + (mi % 2) * 0.25), 0.18, steam_m, segs=8, rings=6, shadow=False)
    C.point_light("cc_glow", _p(0, 1.6, 5.2), 340.0, color="#ffc45e", radius=1.2, shadow=False)


def build(rng, lk):
    C.build_night_sky(zenith="#0c0820", mid="#1f153a", horizon="#46283e", stars=175)
    snow_m = _noise_mat("ny_ed_snow", "#cbdcf2", "#f2f7ff", scale=9.0, rough=0.60, bump=0.18, detail=2)
    plane("ny_ed_ground", -220, -220, 220, 220, 0.0, snow_m)

    C.build_cobblestone_plaza("ny_ed_cobble", -15.0, -13.0, 15.0, 11.0, z_top=0.05, seed=81)
    C.build_snow_drifts("ny_ed_drift", 0.0, -6.0, 30.0, 48.0, n_mounds=26, seed=83)

    # Distant hero doors framed cleanly in background square (openable portals, rope hidden!)
    C.build_gold_door(loc=(-4.3, -20.5, 0.0), yaw=0.0)
    C.build_frost_door(loc=(4.3, -20.5, 0.0), yaw=0.0, with_rope=False)

    # Cozy hot cocoa stall + snowman + benches + wider-spaced decorated trees (clear camera corridor!)
    _build_cocoa_stall(loc=(-12.0, -10.8, 0.0), yaw=34.0)
    C.build_snowman("ny_ed_sm", (12.4, -7.8, 0.0), yaw=-28.0, scale=1.02, hat_col="#233042", scarf_col="#d62828")
    C.build_bench("ny_ed_b1", (11.6, -2.0, 0.0), yaw=-125.0)
    C.build_big_xmas_tree("ny_ed_tree1", (-17.2, -13.5, 0.0), h=14.0, r=4.0, seed=111)
    C.build_big_xmas_tree("ny_ed_tree2", (17.2, -13.2, 0.0), h=14.6, r=4.1, seed=112)

    # Warm festive market lamps & garlands framing outer edges ONLY
    for idx, (lx, ly) in enumerate([(-12.6, 5.8), (12.6, 5.8), (-12.8, -3.2), (12.8, -3.2), (-10.5, -15.5), (10.5, -15.5)]):
        C.build_lamp(f"ny_ed_lamp_{idx}", (lx, ly, 0.0), h=8.6, color="#ffc966", energy=420.0 if idx in (2, 3) else 0.0)
    C.build_garland_string("ny_ed_g1", (-12.8, -3.2, 8.4), (12.8, -3.2, 8.4), sag=1.20, n_bulbs=17, emit_str=3.8)
    C.build_garland_string("ny_ed_g2", (-10.5, -15.5, 8.4), (10.5, -15.5, 8.4), sag=1.05, n_bulbs=14, emit_str=3.8)

    # Surrounding houses & snowy pines
    C.build_house("ny_ed_h1", (-27.5, -21.0, 0.0), yaw=-65, w=13.5, d=10.0, h=11.0, wall_col="#6d4336", roof_col="#23374f", seed=1)
    C.build_house("ny_ed_h2", (27.5, -21.0, 0.0), yaw=65, w=13.5, d=10.0, h=11.0, wall_col="#543b52", roof_col="#2d2b45", seed=2)
    for i, (px, py, ph, pr) in enumerate([(-22.5, -18.5, 13.0, 3.6), (22.5, -18.5, 12.2, 3.4), (-14.5, -29.5, 14.0, 3.8), (14.5, -29.5, 13.5, 3.7)]):
        C.build_pine(f"ny_ed_pine_{i}", (px, py, 0.0), h=ph, r=pr, snow=True, seed=130 + i)

    # Fireworks bursting in the warm finale sky!
    C.build_fireworks_sky(
        "ny_ed_fw",
        [
            (-9.5, -29.0, 22.0, 5.2, 6),
            (10.0, -30.0, 24.0, 5.6, 26),
            (0.0, -32.0, 27.0, 6.2, 46),
        ],
        fps=30,
        total_frames=180,
        seed=2028,
    )
