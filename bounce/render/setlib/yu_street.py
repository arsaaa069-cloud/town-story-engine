"""yu_street: Clean pastel cartoon street — morning bus stop, sunset porch, and overcast October rain."""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _yu_common as U  # noqa: E402
from _yu_common import cyl  # noqa: E402
from sets import _link, _noise_mat, box, emit_mat, plane  # noqa: E402


def build(rng, lk):
    lk_name = str(lk.get("name", "day"))
    is_overcast = (lk_name in ("overcast", "night"))
    is_sunset = (lk_name == "sunset")

    if is_overcast:
        U.build_rain_sky(zenith="#8fa4bf", horizon="#d7dfe9", strength=1.18)
        grass = _noise_mat("yu_st_gr", "#6d915c", "#7fa36b", scale=7.0, rough=0.88, bump=0.05, detail=2)
        asph = U.matte_mat("yu_st_asph", "#5b6472", 0.62)
        swalk = U.matte_mat("yu_st_sw", "#a6b0bd", 0.72)
        tree_cols = ("#749e62", "#c89b52", "#6b945a")
        siding_col = "#697e99"
    elif is_sunset:
        U.build_rain_sky(zenith="#8c8eb8", horizon="#f4c7a0", strength=1.22)
        grass = _noise_mat("yu_st_gr", "#80ad54", "#98bf63", scale=7.0, rough=0.88, bump=0.05, detail=2)
        asph = U.matte_mat("yu_st_asph", "#636873", 0.76)
        swalk = U.matte_mat("yu_st_sw", "#ccc2b8", 0.80)
        tree_cols = ("#90bd5e", "#e2ad54", "#86b557")
        siding_col = "#7e94ad"
    else:
        U.build_rain_sky(zenith="#b8d4f2", horizon="#f0e4e8", strength=1.26)
        grass = _noise_mat("yu_st_gr", "#7ec252", "#97d265", scale=7.0, rough=0.88, bump=0.05, detail=2)
        asph = U.matte_mat("yu_st_asph", "#687280", 0.78)
        swalk = U.matte_mat("yu_st_sw", "#d3d8e0", 0.82)
        tree_cols = ("#88c458", "#e3b050", "#7eb852")
        siding_col = "#7c99b8"

    # Soft pastel lawn behind the sidewalk + clean street + light sidewalk
    plane("yu_st_lawn", -85, -85, 85, 85, -0.02, grass)
    U.bevel_box("yu_st_road", (0.0, 6.2, -0.14), (72.0, 12.0, 0.16), asph, bevel=0.02)
    U.bevel_box("yu_st_sidewalk", (0.0, -3.2, -0.06), (72.0, 6.8, 0.18), swalk, bevel=0.03)
    # Crisp clean crosswalk stripes
    st_m = U.matte_mat("yu_st_stripe", "#f0f2f5", 0.84)
    for k in range(4):
        box(f"yu_st_cw_{k}", (-18.5, 2.2 + k * 2.1, -0.055), (3.2, 0.8, 0.02), st_m)

    # ===== ZONE A: Clean pastel bus stop shelter (left: x=-9..-4) =====
    frame_m = U.matte_mat("yu_bs_fr", "#4b5563", 0.65)
    glass_m = emit_mat("yu_bs_glass", "#b8d4ee", 0.25, alpha=0.22)
    try:
        glass_m.surface_render_method = "BLENDED"
    except Exception:
        pass
    sign_m = emit_mat("yu_bs_sign", "#ffe4a3", 1.8)
    wood_m = U.matte_mat("yu_bs_wood", "#b88254", 0.82)

    bx0, by0 = -7.0, -5.6
    for px in (bx0 - 2.6, bx0 + 2.6):
        cyl(f"yu_bs_pf_{px}", (px, by0 + 1.0, 2.8), 0.12, 5.6, frame_m, segs=8)
        cyl(f"yu_bs_pb_{px}", (px, by0 - 1.2, 2.8), 0.12, 5.6, frame_m, segs=8)
    U.bevel_box("yu_bs_roof", (bx0, by0 - 0.1, 5.65), (5.8, 2.8, 0.24), frame_m, bevel=0.05)
    U.bevel_box("yu_bs_back", (bx0, by0 - 1.25, 2.7), (5.1, 0.08, 4.9), glass_m, bevel=0.01)
    U.bevel_box("yu_bs_ad_f", (bx0 + 2.6, by0 - 0.1, 2.8), (0.14, 2.0, 3.4), frame_m, bevel=0.03)
    U.bevel_box("yu_bs_ad_g", (bx0 + 2.51, by0 - 0.1, 2.8), (0.04, 1.65, 2.9), sign_m, bevel=0.01)
    U.bevel_box("yu_bs_bench", (bx0, by0 - 0.55, 1.05), (3.8, 0.95, 0.18), wood_m, bevel=0.03)
    for lx in (bx0 - 1.5, bx0 + 1.5):
        U.bevel_box(f"yu_bs_bl_{lx}", (lx, by0 - 0.55, 0.5), (0.16, 0.85, 1.0), frame_m, bevel=0.02)

    # Subtle streetlamps behind walkway (never blocking central camera corridor!)
    lamp_e = 360.0 if is_overcast else (220.0 if is_sunset else 0.0)
    U.build_streetlamp("yu_st_lamp_l", (-12.5, -5.8, 0.0), h=8.8, color="#ffdea0", energy=lamp_e)
    U.build_streetlamp("yu_st_lamp_m", (0.5, -6.2, 0.0), h=8.8, color="#ffdea0", energy=lamp_e)
    U.build_streetlamp("yu_st_lamp_r", (15.5, -5.2, 0.0), h=8.8, color="#ffdea0", energy=lamp_e * 0.7)

    # ===== ZONE B: Maya's clean pastel front porch (right: x=5..15) =====
    hx, hy = 10.2, -9.8
    siding = U.matte_mat("yu_hs_sid", siding_col, 0.86)
    trim = U.matte_mat("yu_hs_trim", "#f2efe9", 0.82)
    roof_m = U.matte_mat("yu_hs_roof", "#4c5261", 0.85)
    porch_w = U.matte_mat("yu_hs_pw", "#9e7556", 0.84)
    door_m = U.matte_mat("yu_hs_door", "#7c4738", 0.78)
    win_g = emit_mat("yu_hs_win", "#ffe0a3", 2.2 if (is_sunset or is_overcast) else 0.6)

    U.bevel_box("yu_hs_body", (hx, hy, 5.2), (11.5, 6.2, 10.4), siding, bevel=0.08)
    U.bevel_box("yu_hs_roof", (hx, hy + 0.2, 10.7), (12.6, 7.6, 0.9), roof_m, rot=(14.0, 0.0, 0.0), bevel=0.08)
    U.bevel_box("yu_hs_deck", (hx, hy + 4.9, 0.36), (10.4, 3.8, 0.72), porch_w, bevel=0.04)
    U.bevel_box("yu_hs_st1", (hx, hy + 7.1, 0.18), (4.6, 0.75, 0.36), porch_w, bevel=0.03)
    U.bevel_box("yu_hs_eave", (hx, hy + 5.0, 6.55), (10.9, 4.1, 0.32), roof_m, rot=(8.0, 0.0, 0.0), bevel=0.05)
    for px in (hx - 4.8, hx - 2.3, hx + 2.3, hx + 4.8):
        U.bevel_box(f"yu_hs_col_{px}", (px, hy + 6.4, 3.65), (0.34, 0.34, 5.9), trim, bevel=0.04)
    U.bevel_box("yu_hs_rail_l", (hx - 3.55, hy + 6.4, 1.95), (2.5, 0.16, 0.14), trim, bevel=0.02)
    U.bevel_box("yu_hs_rail_r", (hx + 3.55, hy + 6.4, 1.95), (2.5, 0.16, 0.14), trim, bevel=0.02)

    for wx in (hx - 3.5, hx + 3.5):
        U.bevel_box(f"yu_hs_wf_{wx}", (wx, hy + 3.12, 3.65), (2.4, 0.16, 2.7), trim, bevel=0.03)
        U.bevel_box(f"yu_hs_wg_{wx}", (wx, hy + 3.20, 3.65), (1.98, 0.06, 2.25), win_g, bevel=0.01)

    U.bevel_box("yu_hs_dframe", (hx, hy + 3.12, 3.2), (2.9, 0.22, 5.2), trim, bevel=0.04)
    door_gl = emit_mat("yu_hs_dgl", "#ffdfa0", 1.9)
    U.bevel_box("yu_hs_door_gl", (hx, hy + 3.10, 3.15), (2.45, 0.08, 4.75), door_gl, bevel=0.02)
    d_hinge = _link(bpy.data.objects.new("yu_door_hinge", None))
    d_hinge.location = (hx - 1.22, hy + 3.22, 0.72)
    d_hinge["base_yaw"] = 0.0
    dp = U.bevel_box("yu_hs_door", (1.22, 0.0, 2.38), (2.44, 0.16, 4.72), door_m, bevel=0.04)
    dp.parent = d_hinge

    bulb_m = emit_mat("yu_porch_bulb_m", "#ffe29c", 5.5)
    pb = U.bevel_box("yu_porch_bulb", (hx + 1.85, hy + 3.35, 4.95), (0.34, 0.34, 0.40), bulb_m, bevel=0.08)
    pb["dyn_porch_lt"] = True
    pl = U.point_light("yu_porch_light", (hx + 1.65, hy + 4.35, 4.85), 420.0 if (is_sunset or is_overcast) else 0.0, "#ffd894", radius=0.65, shadow=False)
    pl["dyn_porch_lt"] = True
    pl["base_energy"] = 420.0 if (is_sunset or is_overcast) else 0.0

    # Iconic rounded pastel green & autumn-gold low-poly trees blurred gently by DoF (screen1/screen2 vibe!)
    for i, (tx, ty, th, tr) in enumerate([
        (-13.8, -14.5, 11.8, 3.5), (-6.8, -18.5, 12.6, 3.8), (-1.2, -16.0, 11.4, 3.4),
        (2.8, -19.5, 13.0, 3.9), (18.8, -13.5, 12.2, 3.6), (-18.0, -17.5, 10.8, 3.2),
    ]):
        U.build_pastel_tree(f"yu_st_pt_{i}", (tx, ty, 0.0), h=th, r=tr, leaf_col=tree_cols[i % len(tree_cols)], seed=20 + i)

    U.build_rain_streaks("yu_st_rain", center=(1.5, -1.5, 5.5), span=(34.0, 20.0, 12.0), n=140, seed=77)
