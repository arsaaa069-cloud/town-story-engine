"""ny_square: Cinematic snowy town square centerpiece (Gold Door + Frost Door + rope, big tree, snowmen, houses, lamps, fireworks)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _ny_common as C  # noqa: E402
from sets import _noise_mat, plane  # noqa: E402


def build(rng, lk):
    C.build_night_sky(zenith="#030818", mid="#081432", horizon="#182f5e", stars=190)
    snow_m = _noise_mat("ny_sq_snow", "#cbdcf2", "#f2f7ff", scale=9.0, rough=0.60, bump=0.18, detail=2)
    plane("ny_sq_ground", -220, -220, 220, 220, 0.0, snow_m)

    # Cobblestone central square & uneven surrounding snowdrifts
    C.build_cobblestone_plaza("ny_sq_cobble", -15.5, -14.0, 15.5, 11.0, z_top=0.05, seed=11)
    C.build_snow_drifts("ny_sq_drift", 0.0, -6.0, 28.0, 44.0, n_mounds=26, seed=17)

    # Hero standalone arched doors side by side (toggleable low red rope strictly around Frost Door!)
    C.build_gold_door(loc=(-4.25, -11.4, 0.0), yaw=0.0)
    C.build_frost_door(loc=(4.25, -11.4, 0.0), yaw=0.0, with_rope=True)

    # Lush 7-tier decorated Christmas tree + gifts (pushed wide left so NEVER blocks cameras!)
    C.build_big_xmas_tree("ny_sq_tree", (-14.8, -8.8, 0.0), h=19.0, r=5.2, seed=99)

    # Snowmen (pushed wide outward so NEVER block doors or actors!)
    C.build_snowman("ny_sq_sm1", (13.2, -7.4, 0.0), yaw=-28.0, scale=1.08, hat_col="#202a3c", scarf_col="#d62828")
    C.build_snowman("ny_sq_sm2", (-13.4, 3.6, 0.0), yaw=35.0, scale=0.92, hat_col="#243a2e", scarf_col="#e09f3e")

    # Festive gift clusters flanking plaza far right
    C.build_gift_box("ny_sq_gf1", (11.2, -10.2, 0.0), (1.35, 1.35, 1.2), "#c92a2a", "#ffd43b", yaw=18)
    C.build_gift_box("ny_sq_gf2", (12.7, -10.4, 0.0), (1.05, 1.05, 0.92), "#1d4ed8", "#ffffff", yaw=-22)
    C.build_gift_box("ny_sq_gf3", (11.8, -11.8, 0.0), (1.15, 1.15, 0.95), "#15803d", "#fde047", yaw=8)

    # Glowing street lamps framing outer edges ONLY (24-stud wide clear central camera corridor!)
    for idx, (lx, ly, col) in enumerate([
        (-12.8, 6.2, "#ffd17a"), (12.8, 6.2, "#9be0ff"),
        (-12.6, -4.6, "#ffd17a"), (12.6, -4.6, "#88d8ff"),
        (-16.2, -12.5, "#ffd17a"), (16.2, -12.5, "#88d8ff"),
    ]):
        C.build_lamp(f"ny_sq_lamp_{idx}", (lx, ly, 0.0), h=8.8, color=col, energy=420.0 if idx in (2, 3) else 0.0)

    # Overhead warm golden string garlands crossing high above the plaza
    C.build_garland_string("ny_sq_g1", (-12.6, -4.6, 8.6), (12.6, -4.6, 8.6), sag=1.15, n_bulbs=17, emit_str=3.8)
    C.build_garland_string("ny_sq_g2", (-12.8, 6.2, 8.6), (-12.6, -4.6, 8.6), sag=0.95, n_bulbs=9, emit_str=3.5)
    C.build_garland_string("ny_sq_g3", (12.8, 6.2, 8.6), (12.6, -4.6, 8.6), sag=0.95, n_bulbs=9, emit_str=3.5)
    C.build_garland_string("ny_sq_g4", (-16.2, -12.5, 8.6), (-12.6, -4.6, 8.6), sag=0.9, n_bulbs=8, emit_str=3.4)
    C.build_garland_string("ny_sq_g5", (16.2, -12.5, 8.6), (12.6, -4.6, 8.6), sag=0.9, n_bulbs=8, emit_str=3.4)

    # Cozy winter houses framing the SIDES ONLY (far back center stays dark sky + pines so doors pop!)
    C.build_house("ny_sq_h1", (-26.5, -13.5, 0.0), yaw=-72, w=13.5, d=10.0, h=11.5, wall_col="#694238", roof_col="#23374f", seed=1)
    C.build_house("ny_sq_h2", (26.5, -13.5, 0.0), yaw=72, w=13.5, d=10.0, h=10.2, wall_col="#3b536b", roof_col="#2d2b45", seed=2)
    C.build_house("ny_sq_h3", (-22.0, -32.0, 0.0), yaw=-28, w=14.0, d=10.5, h=12.8, wall_col="#753a38", roof_col="#1f3a38", seed=3)
    C.build_house("ny_sq_h4", (22.0, -32.0, 0.0), yaw=28, w=14.0, d=10.5, h=11.0, wall_col="#4c3f63", roof_col="#243247", seed=4)

    # Dark snowy pines framing behind the standalone doors (gives high contrast silhouette!)
    for i, (px, py, ph, pr) in enumerate([
        (-21.0, -2.0, 13.0, 3.6), (21.0, -2.0, 12.2, 3.4),
        (-22.5, 8.8, 11.5, 3.3), (22.5, 8.8, 12.0, 3.5),
        (-12.5, -24.5, 14.5, 4.0), (12.5, -24.5, 14.0, 3.9),
        (-5.2, -28.0, 12.5, 3.4), (5.2, -28.0, 12.2, 3.3),
        (0.0, -32.5, 15.5, 4.2),
        (-29.0, -23.0, 15.0, 4.1), (29.0, -23.0, 14.5, 4.0),
    ]):
        C.build_pine(f"ny_sq_pine_{i}", (px, py, 0.0), h=ph, r=pr, snow=True, seed=40 + i)

    # Animated fireworks ALWAYS built (toggled per-frame via bake.json "fw" -> 1 single batch launch for ALL ny_square!)
    C.build_fireworks_sky(
        "ny_sq_fw",
        [
            (-10.5, -26.0, 21.5, 5.2, 0),
            (10.0, -28.0, 23.5, 5.8, 18),
            (0.0, -31.0, 27.0, 6.4, 36),
            (-16.0, -22.0, 18.0, 4.3, 48),
            (15.5, -22.0, 19.5, 4.6, 28),
        ],
        fps=30,
        total_frames=180,
        seed=2027,
    )
