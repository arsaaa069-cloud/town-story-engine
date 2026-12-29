"""Shared wrappers delegating to reusable `bounce/render/env_kit.py`."""
import os
import sys

RENDER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RENDER_DIR not in sys.path:
    sys.path.insert(0, RENDER_DIR)

import env_kit  # noqa: E402
from env_kit import (  # noqa: F401, E402
    PlacementRegistry,
    bevel_box,
    build_ac_unit,
    build_atmospheric_sky,
    build_balcony,
    build_bench,
    build_bush_cluster,
    build_cozy_house,
    build_drainpipe,
    build_guardrail,
    build_horizon_backdrop,
    build_layered_tree,
    build_neon_sign,
    build_overhead_wires,
    build_picket_fence,
    build_planter_box,
    build_rain_streaks,
    build_recessed_window,
    build_road_sign,
    build_shop_awning,
    build_streetlamp,
    build_trash_bin,
    build_utility_pole,
    build_vending_machine,
    cobble_mat,
    cyl,
    matte_mat,
    neon_glow_mat,
    point_light,
    puddle_asphalt_mat,
    spot_light,
    srgb_lin,
)


def build_rain_sky(zenith="#c2daf7", horizon="#efe4e8", strength=1.18, preset="yu_day"):
    return build_atmospheric_sky(preset=preset)


def build_pastel_tree(name, loc, h=11.0, r=3.2, leaf_col="#8bc964", seed=1):
    return build_layered_tree(name, loc, h=h, r=r, leaf_col=leaf_col, seed=seed)
