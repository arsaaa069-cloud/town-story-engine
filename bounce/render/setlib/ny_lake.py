"""ny_lake: Glossy reflective frozen lake with ice cracks, wooden pier, bench, lantern, snowy pines & drifts."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _ny_common as C  # noqa: E402
from sets import _noise_mat, emit_mat, mat, plane  # noqa: E402


def build(rng, lk):
    C.build_night_sky(zenith="#020b18", mid="#062036", horizon="#0d3c52", stars=220)
    C.build_aurora_band("ny_lake_aurora_1", y=-56.0, z=9.0, width=100.0, height=22.0, color_a="#1effa2", color_b="#2ec4ff", yaw=0.0)
    C.build_aurora_band("ny_lake_aurora_2", y=-72.0, z=17.0, width=116.0, height=22.0, color_a="#38d8ff", color_b="#64ffae", yaw=0.0)
    C.build_aurora_band("ny_lake_aurora_3", y=-58.0, z=10.5, width=112.0, height=24.0, color_a="#1effa2", color_b="#2ec4ff", yaw=-90.0)
    C.build_aurora_band("ny_lake_aurora_4", y=-78.0, z=21.0, width=128.0, height=24.0, color_a="#38d8ff", color_b="#64ffae", yaw=-90.0)
    # Glossy reflective teal-blue frozen lake surface (SSR reflections stay ON!)
    ice_floor = C.ice_mat("ny_lake_ice", "#2c6e8c", rough=0.08, emit_str=0.14, coat=1.0)
    plane("ny_lake_surface", -220, -220, 220, 220, 0.0, ice_floor)

    # Natural jagged branching glacier fissure cracks (instead of straight laser Xs!)
    crack_m = emit_mat("ny_lake_crack", "#9bf2ff", 1.35)
    crack_paths = [
        [(-8.0, -5.0), (-5.2, -3.4), (-3.5, -3.9), (-1.1, -1.6), (1.4, -0.8), (4.2, -1.9), (7.5, -0.6)],
        [(-1.1, -1.6), (-0.4, 1.3), (1.1, 3.2), (0.6, 5.8), (2.4, 8.2)],
        [(-5.2, -3.4), (-6.8, -0.5), (-9.4, 1.6)],
        [(4.2, -1.9), (5.6, -4.8), (8.4, -7.2)],
        [(1.4, -0.8), (2.8, 1.8), (5.9, 3.6)],
    ]
    for pi, pts in enumerate(crack_paths):
        for si in range(len(pts) - 1):
            x0, y0 = pts[si]
            x1, y1 = pts[si + 1]
            mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            w = 0.075 if pi == 0 else 0.052
            C.bevel_box(f"lk_cr_{pi}_{si}", (mx, my, 0.022), (ln, w, 0.024), crack_m, rot=(0, 0, ang), bevel=0.004, shadow=False)
    C.point_light("ny_lake_moon_fill", (0.0, -18.0, 14.0), 420.0, color="#67e8ff", radius=4.5, shadow=False)
    # Soft warm golden nostalgia fill to subtly separate the Leo flashback from the icy present (zero slowdown!)
    C.point_light("ny_lake_warm_mem", (-4.8, 3.5, 6.2), 260.0, color="#ffd18c", radius=5.5, shadow=False)
    # Crisp sparkling flying ice shards along Hero's skating spray path (low-angle spiked boots beat!)
    shard_m = C.ice_mat("ny_lk_shard", "#b8f2ff", rough=0.06, emit_str=0.95, coat=1.0)
    for si in range(18):
        sx = rng.uniform(-6.2, -3.4)
        sy = rng.uniform(-1.8, 4.4)
        sz = rng.uniform(0.08, 0.72)
        sr = rng.uniform(0.05, 0.14)
        C.cyl(f"lk_shard_{si}", (sx, sy, sz), sr, 0.01, sr * 2.4, shard_m, segs=4,
              rot=(rng.uniform(-1.2, 1.2), rng.uniform(-1.2, 1.2), rng.uniform(0, 3.14)), shadow=False)

    # Snowy shoreline banks & uneven drifts ringing the lake
    snow_m = _noise_mat("ny_lk_snow", "#c6daf2", "#edf5ff", scale=8.0, rough=0.62, bump=0.18, detail=2)
    C.bevel_box("ny_lk_bank_back", (0, -24.0, 0.55), (95.0, 22.0, 1.4), snow_m, bevel=0.55, shadow=False)
    C.build_snow_drifts("ny_lk_drift", 0.0, -4.0, 30.0, 48.0, n_mounds=32, seed=31)

    # Beveled wooden pier extending out onto the frozen lake (behind actors, facing camera +Y)
    wood_m = mat("ny_lk_wood", "#5e3d28", 0.78)
    wood_dk = mat("ny_lk_wood_dk", "#3e281a", 0.85)
    snow_cap = mat("ny_lk_cap", "#e8f2ff", 0.58)
    for k in range(13):
        py = -14.5 + k * 0.82
        C.bevel_box(f"lk_plank_{k}", (0, py, 0.58), (5.8, 0.72, 0.22), wood_m if k % 2 == 0 else wood_dk, bevel=0.04)
    # Corner pilings + snow caps + rope posts
    for sx in (-2.65, 2.65):
        for py in (-14.0, -9.8, -5.4):
            C.cyl(f"lk_pile_{sx}_{py}", (sx, py, 0.85), 0.28, 0.25, 2.2, wood_dk, segs=10)
            C.sphere(f"lk_psnow_{sx}_{py}", (sx, py, 1.98), 0.26, snow_cap, segs=8, rings=5, scale=(1.0, 1.0, 0.42), shadow=False)
    # Side beams + pier bench + warm glowing lantern post reflecting off ice
    for sx in (-2.55, 2.55):
        C.bevel_box(f"lk_beam_{sx}", (sx, -9.6, 0.36), (0.35, 10.6, 0.35), wood_dk, bevel=0.04)
    C.build_bench("ny_lk_bench", (-1.1, -11.5, 0.68), yaw=0.0)
    C.build_lamp("ny_lk_lamp", (2.35, -5.8, 0.68), h=7.8, color="#ffcf70", energy=290.0)
    C.build_lamp("ny_lk_lamp2", (-14.0, -14.2, 0.6), h=8.0, color="#ffcf70", energy=180.0)
    C.build_lamp("ny_lk_lamp3", (14.0, -14.2, 0.6), h=8.0, color="#9ad9ff", energy=180.0)

    # Ring of snowy pines around the far shoreline (completely clear of r<28 camera corridor)
    for i in range(18):
        ang = math.pi * 1.08 + (0.84 * math.pi) * i / 17.0
        dist = rng.uniform(31.0, 44.0)
        px = dist * math.cos(ang)
        py = -4.0 + dist * math.sin(ang)
        if py > -11.0:
            continue
        C.build_pine(f"ny_lk_pine_{i}", (px, py, 0.4), h=rng.uniform(11.5, 17.5), r=rng.uniform(3.2, 4.6), snow=True, seed=100 + i)
