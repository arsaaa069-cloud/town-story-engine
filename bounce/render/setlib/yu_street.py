"""yu_street: Multi-layered cozy Roblox neighborhood (cobblestone street, gabled houses w/ warm lit windows,
fences, streetlamps, layered trees, gradient+cloud sky) built via reusable `env_kit`.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _yu_common as U  # noqa: E402
from sets import _noise_mat, box, emit_mat, plane  # noqa: E402


def build(rng, lk):
    lk_name = str(lk.get("name", "day"))
    is_overcast = lk_name in ("overcast", "rain")
    is_night = lk_name == "night" or bool(lk.get("night"))
    is_sunset = lk_name == "sunset"

    if is_night:
        sky_preset = "yu_night"
        grass = _noise_mat("yu_st_gr", "#3c5938", "#4d6e47", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.cobble_mat("yu_st_asph", "#464d59", "#383e48", "#222730", scale=0.45, rough=0.68, bump=0.20)
        swalk = U.cobble_mat("yu_st_sw", "#8b929e", "#767d89", "#4f5560", scale=0.60, rough=0.72, bump=0.18)
        tree_cols = [("#476b44", "#5c8556"), ("#7c6138", "#997745"), ("#3e5e3c", "#50784c")]
        win_lit = 3.2
        lamp_e = 480.0
    elif is_overcast:
        sky_preset = "yu_rain"
        grass = _noise_mat("yu_st_gr", "#648f50", "#77a362", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.cobble_mat("yu_st_asph", "#6d7480", "#5b626e", "#3d424b", scale=0.42, rough=0.62, bump=0.22)
        swalk = U.cobble_mat("yu_st_sw", "#adb4bf", "#99a1ad", "#6d7480", scale=0.58, rough=0.68, bump=0.18)
        tree_cols = [("#5e8f4d", "#74a860"), ("#bf8f46", "#d6a456"), ("#558246", "#6b9958")]
        win_lit = 2.6
        lamp_e = 360.0
    elif is_sunset:
        sky_preset = "yu_sunset"
        grass = _noise_mat("yu_st_gr", "#79ad4c", "#92bf5c", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.cobble_mat("yu_st_asph", "#b5a694", "#9e8e7c", "#6c6156", scale=0.42, rough=0.78, bump=0.22)
        swalk = U.cobble_mat("yu_st_sw", "#d8cab8", "#c4b5a2", "#8b7e70", scale=0.58, rough=0.80, bump=0.18)
        tree_cols = [("#7db54e", "#97cc64"), ("#dfa247", "#f2b85e"), ("#6ea344", "#85ba57")]
        win_lit = 2.4
        lamp_e = 240.0
    else:
        sky_preset = "yu_day"
        grass = _noise_mat("yu_st_gr", "#72be48", "#8cd15c", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.cobble_mat("yu_st_asph", "#c7bba6", "#b2a48f", "#7a7064", scale=0.42, rough=0.80, bump=0.22)
        swalk = U.cobble_mat("yu_st_sw", "#dfd6c7", "#ccc1b0", "#918679", scale=0.58, rough=0.82, bump=0.18)
        tree_cols = [("#6eb846", "#88cf5c"), ("#e2a846", "#f5be5c"), ("#5ea63c", "#77bf50")]
        win_lit = 1.25
        lamp_e = 0.0

    U.build_atmospheric_sky(preset=sky_preset)

    # Lawn, cobblestone road, curbed sidewalk & crosswalk
    plane("yu_st_lawn", -110, -110, 110, 110, -0.02, grass)
    curb_m = U.matte_mat("yu_st_curb", "#c8c2b8" if not is_overcast else "#9da4b0", 0.82)
    U.bevel_box("yu_st_road", (0.0, 7.0, -0.14), (110.0, 12.6, 0.16), road_m, bevel=0.02)
    U.bevel_box("yu_st_sidewalk", (0.0, -3.1, -0.05), (110.0, 7.4, 0.18), swalk, bevel=0.03)
    U.bevel_box("yu_st_curb_s", (0.0, 0.62, 0.01), (110.0, 0.36, 0.18), curb_m, bevel=0.03)
    U.bevel_box("yu_st_curb_n", (0.0, 13.4, 0.01), (110.0, 0.36, 0.18), curb_m, bevel=0.03)
    U.bevel_box("yu_st_sw_n", (0.0, 16.4, -0.05), (110.0, 5.8, 0.18), swalk, bevel=0.03)

    st_m = U.matte_mat("yu_st_stripe", "#f0f2f5", 0.84)
    for k in range(5):
        box(f"yu_st_cw_{k}", (-18.5, 2.0 + k * 2.1, -0.05), (3.2, 0.85, 0.02), st_m)

    # ===== ZONE A: Clean open bus stop bench + tall pole/sign on left sidewalk =====
    frame_m = U.matte_mat("yu_bs_fr", "#4b5563", 0.62)
    roof_bs = U.matte_mat("yu_bs_rf", "#b85446", 0.80)
    glass_m = emit_mat("yu_bs_glass", "#b8d4ee", 0.22, alpha=0.22)
    try:
        glass_m.surface_render_method = "BLENDED"
    except Exception:
        pass
    sign_m = emit_mat("yu_bs_sign", "#ffe59c", 1.8)
    wood_m = U.matte_mat("yu_bs_wood", "#b88254", 0.82)
    pole_col = U.matte_mat("yu_bs_sign_top", "#2a6f97", 0.72)

    bx0, by0 = -16.2, -7.8
    for px in (bx0 - 2.6, bx0 + 2.6):
        U.cyl(f"yu_bs_pf_{px}", (px, by0 + 1.0, 3.8), 0.12, 7.6, frame_m, segs=8)
        U.cyl(f"yu_bs_pb_{px}", (px, by0 - 1.2, 3.8), 0.12, 7.6, frame_m, segs=8)
    U.bevel_box("yu_bs_roof", (bx0, by0 - 0.1, 7.75), (5.8, 2.9, 0.34), roof_bs, rot=(10.0, 0.0, 0.0), bevel=0.05)
    U.bevel_box("yu_bs_back", (bx0, by0 - 1.25, 3.6), (5.0, 0.08, 6.4), glass_m, bevel=0.01)
    U.bevel_box("yu_bs_bench", (bx0, by0 + 0.1, 1.05), (4.0, 1.05, 0.18), wood_m, bevel=0.03)
    for lx in (bx0 - 1.5, bx0 + 1.5):
        U.bevel_box(f"yu_bs_bl_{lx}", (lx, by0 + 0.1, 0.5), (0.16, 0.85, 1.0), frame_m, bevel=0.02)
    # Iconic roadside bus-stop signpost clearly visible beside sidewalk
    U.cyl("yu_bs_pole", (-11.6, -5.8, 3.1), 0.10, 6.2, frame_m, segs=8)
    U.bevel_box("yu_bs_signboard", (-11.6, -5.8, 5.8), (1.3, 0.14, 1.4), pole_col, bevel=0.04)
    U.bevel_box("yu_bs_sign_face", (-11.6, -5.72, 5.8), (1.0, 0.04, 0.9), sign_m, bevel=0.02)

    # ===== ZONE B: Multi-layered cozy neighborhood houses (BOTH sides of street + Maya's porch house!) =====
    U.build_cozy_house(
        "yu_house_maya",
        (10.6, -13.2, 0.0),
        yaw=0.0,
        width=11.4,
        depth=7.4,
        wall_h=10.6,
        wall_col="#7d9ab8",
        roof_col="#4a5364",
        trim_col="#f3efe8",
        door_col="#7c4738",
        lit_strength=win_lit,
        has_porch=True,
        with_hinged_door=True,
    )
    bulb_m = emit_mat("yu_porch_bulb_m", "#ffe29c", 5.0)
    pb = U.bevel_box("yu_porch_bulb", (12.45, -9.25, 6.45), (0.34, 0.34, 0.40), bulb_m, bevel=0.08)
    pb["dyn_porch_lt"] = True
    pl = U.point_light("yu_porch_light", (12.25, -8.25, 6.35), 420.0 if (is_sunset or is_overcast or is_night) else 0.0, "#ffd894", radius=0.65, shadow=False)
    pl["dyn_porch_lt"] = True
    pl["base_energy"] = 420.0 if (is_sunset or is_overcast or is_night) else 0.0

    # Cozy neighboring houses behind & beside sidewalk (varied sizes & slight cozy neighborhood rhythm!)
    south_houses = [
        ("yu_h_s1", (-24.5, -13.8, 0.0), 6.0, 10.6, 7.2, 8.8, "#eba89c", "#b84e42"),
        ("yu_h_s2", (-6.2, -16.8, 0.0), -5.0, 10.2, 7.0, 8.2, "#e6d8a2", "#52789e"),
        ("yu_h_s3", (24.8, -13.6, 0.0), -4.0, 10.6, 7.2, 8.8, "#a6cbb2", "#9e5347"),
        ("yu_h_s4", (-38.5, -13.6, 0.0), 8.0, 10.4, 7.0, 8.4, "#9ec2de", "#4e5c70"),
    ]
    for hnm, hloc, hyaw, hw, hd, hh, wcol, rcol in south_houses:
        U.build_cozy_house(hnm, hloc, yaw=hyaw, width=hw, depth=hd, wall_h=hh, wall_col=wcol, roof_col=rcol, lit_strength=win_lit)

    # Across-the-street row (+Y side, visible in OTS shots & reverse angles!)
    north_houses = [
        ("yu_h_n1", (-24.0, 23.8, 0.0), 180.0, 10.8, 7.2, 8.6, "#e8c49a", "#9c4d44"),
        ("yu_h_n2", (-9.5, 24.2, 0.0), 180.0, 10.6, 7.2, 8.8, "#9ec6db", "#4f5a6d"),
        ("yu_h_n3", (5.5, 23.8, 0.0), 180.0, 11.2, 7.4, 8.5, "#e6a7a8", "#b35548"),
        ("yu_h_n4", (20.5, 24.2, 0.0), 180.0, 10.4, 7.0, 8.4, "#a8cfa6", "#587394"),
    ]
    for hnm, hloc, hyaw, hw, hd, hh, wcol, rcol in north_houses:
        U.build_cozy_house(hnm, hloc, yaw=hyaw, width=hw, depth=hd, wall_h=hh, wall_col=wcol, roof_col=rcol, lit_strength=win_lit)

    # White picket fences framing yards cleanly
    fence_col = "#f2eee4" if not is_overcast else "#cfd4dc"
    U.build_picket_fence("yu_fnc_1", (-28.5, -7.2), (-15.5, -7.2), col=fence_col)
    U.build_picket_fence("yu_fnc_2", (-1.8, -7.2), (4.6, -7.2), col=fence_col)
    U.build_picket_fence("yu_fnc_3", (16.8, -7.2), (28.0, -7.2), col=fence_col)
    U.build_picket_fence("yu_fnc_n1", (-16.0, 19.3), (14.0, 19.3), col=fence_col)

    # Vintage streetlamps along both sidewalks (outside main camera lanes)
    for lnm, lx, ly in (
        ("yu_st_lamp_l", -14.2, -5.8),
        ("yu_st_lamp_m", 1.8, -6.4),
        ("yu_st_lamp_r", 17.5, -5.8),
        ("yu_st_lamp_nl", -11.0, 14.2),
        ("yu_st_lamp_nr", 9.0, 14.2),
    ):
        U.build_streetlamp(lnm, (lx, ly, 0.0), h=9.2, color="#ffdea0", energy=lamp_e)

    # Multi-layered stylized trees & garden bushes (NO primitive smooth single balls!)
    tree_specs = [
        (-16.2, -11.5, 11.4, 3.0),
        (-1.4, -13.2, 12.2, 3.2),
        (18.6, -11.2, 11.6, 3.0),
        (-28.5, -18.5, 13.0, 3.5),
        (31.0, -16.5, 12.6, 3.4),
        (-17.5, 20.5, 11.5, 3.0),
        (-2.0, 21.8, 12.2, 3.2),
        (13.5, 20.5, 11.4, 3.0),
    ]
    for i, (tx, ty, th, tr) in enumerate(tree_specs):
        c1, c2 = tree_cols[i % len(tree_cols)]
        U.build_layered_tree(f"yu_st_lt_{i}", (tx, ty, 0.0), h=th, r=tr, leaf_col=c1, leaf_col2=c2, seed=20 + i)

    for bi, (bx, by, sc, fc) in enumerate([
        (-15.0, -7.8, 1.0, "#ff786e"),
        (-1.2, -7.8, 0.95, "#ffd44d"),
        (4.8, -8.2, 0.9, "#ff9ac2"),
        (16.2, -8.0, 1.05, "#ffd44d"),
        (-12.5, 19.0, 0.95, "#ff786e"),
        (4.0, 19.0, 1.0, "#ffd44d"),
    ]):
        U.build_bush_cluster(f"yu_st_bsh_{bi}", (bx, by, 0.0), scale=sc, col=tree_cols[bi % len(tree_cols)][0], flowers=fc, seed=40 + bi)

    U.build_rain_streaks("yu_st_rain", center=(1.5, -1.5, 5.5), span=(34.0, 20.0, 12.0), n=140, seed=77)
