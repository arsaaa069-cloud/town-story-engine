"""yu_street: Detailed SyphoDev + anime-romance town neighborhood built via modular env_kit & PlacementRegistry."""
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
        grass = _noise_mat("yu_st_gr", "#2c4530", "#3a573d", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.puddle_asphalt_mat("yu_st_asph", "#2d3442", "#222833", "#121720", puddle_amount=0.45, rough_dry=0.62, rough_wet=0.05)
        swalk = U.cobble_mat("yu_st_sw", "#7c8594", "#687080", "#424854", scale=0.65, rough=0.58, bump=0.18)
        tree_cols = [("#3c5e3f", "#4f7852"), ("#94637e", "#b57a99"), ("#6e5636", "#8a6c44")]
        win_lit = 3.8
        lamp_e = 520.0
    elif is_overcast:
        sky_preset = "yu_rain"
        grass = _noise_mat("yu_st_gr", "#517845", "#628c54", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.puddle_asphalt_mat("yu_st_asph", "#3f4654", "#323845", "#1c222b", puddle_amount=0.52, rough_dry=0.58, rough_wet=0.04)
        swalk = U.cobble_mat("yu_st_sw", "#9ca4b3", "#8790a0", "#58606e", scale=0.62, rough=0.54, bump=0.18)
        tree_cols = [("#4e7c44", "#649658"), ("#b88842", "#d19f54"), ("#b87c96", "#d498b2")]
        win_lit = 3.2
        lamp_e = 400.0
    elif is_sunset:
        sky_preset = "yu_sunset"
        grass = _noise_mat("yu_st_gr", "#679644", "#7cab54", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.puddle_asphalt_mat("yu_st_asph", "#4d5260", "#3d4250", "#272c38", puddle_amount=0.18, rough_dry=0.68, rough_wet=0.07)
        swalk = U.cobble_mat("yu_st_sw", "#d4c4b2", "#bfae9b", "#86796b", scale=0.62, rough=0.76, bump=0.18)
        tree_cols = [("#6fa848", "#88bf5d"), ("#f2a2bc", "#ffcadc"), ("#d99545", "#eda858")]
        win_lit = 2.8
        lamp_e = 300.0
    else:
        sky_preset = "yu_day"
        grass = _noise_mat("yu_st_gr", "#63ab42", "#78be52", scale=8.0, rough=0.88, bump=0.05, detail=2)
        road_m = U.puddle_asphalt_mat("yu_st_asph", "#48505e", "#3a414e", "#262c36", puddle_amount=0.0, rough_dry=0.72, rough_wet=0.12)
        swalk = U.cobble_mat("yu_st_sw", "#ded5c7", "#ccc1b1", "#8d8276", scale=0.62, rough=0.78, bump=0.18)
        tree_cols = [("#5ea842", "#78bf56"), ("#f5abc4", "#ffd2e2"), ("#dfa446", "#f2ba5c")]
        win_lit = 1.6
        lamp_e = 90.0

    U.build_atmospheric_sky(preset=sky_preset)

    # Spatial validation registry anchored to road, actors & plan.json sightlines
    reg = U.PlacementRegistry(ground_z=0.0)
    reg.add_road_zone(-56.0, 0.7, 56.0, 13.3)
    plan_p = os.path.join(os.path.dirname(os.path.dirname(HERE)), "clips", "yellow_umbrella", "plan.json")
    reg.load_plan_corridors(plan_p, set_name="yu_street")

    # Lawn + dark reflective wet/dry asphalt road + road lane dashes + curbed tiled sidewalks + storm grates
    plane("yu_st_lawn", -125, -125, 125, 125, -0.15, grass)
    curb_m = U.matte_mat("yu_st_curb", "#b8b4ac" if not (is_overcast or is_night) else "#848c99", 0.78)
    U.bevel_box("yu_st_road", (0.0, 7.0, -0.14), (114.0, 12.6, 0.12), road_m, bevel=0.02)
    U.bevel_box("yu_st_sidewalk", (0.0, -3.2, -0.08), (114.0, 7.6, 0.16), swalk, bevel=0.03)
    U.bevel_box("yu_st_curb_s", (0.0, 0.62, -0.03), (114.0, 0.36, 0.12), curb_m, bevel=0.03)
    U.bevel_box("yu_st_curb_n", (0.0, 13.4, -0.03), (114.0, 0.36, 0.12), curb_m, bevel=0.03)
    U.bevel_box("yu_st_sw_n", (0.0, 16.5, -0.08), (114.0, 6.0, 0.16), swalk, bevel=0.03)

    # Crisp road centerline dashes & zebra crosswalk
    st_m = U.matte_mat("yu_st_stripe", "#eceff4", 0.78)
    yl_m = U.matte_mat("yu_st_yl", "#f0b946", 0.76)
    grate_m = U.matte_mat("yu_st_grate", "#242a33", 0.50, spec=0.30)
    for k in range(5):
        box(f"yu_st_cw_{k}", (-18.5, 2.0 + k * 2.1, -0.072), (3.2, 0.85, 0.016), st_m)
    for dx in range(-48, 52, 7):
        if -21 <= dx <= -16:
            continue
        box(f"yu_st_dash_{dx}", (float(dx), 7.0, -0.072), (3.2, 0.22, 0.014), yl_m)
    for gx in (-23.0, -7.5, 7.0, 22.0):
        U.bevel_box(f"yu_st_grate_{gx:.0f}", (gx, 1.15, -0.07), (1.3, 0.65, 0.025), grate_m, bevel=0.01)

    # ===== ZONE A: Detailed bus stop shelter + signpost on left sidewalk =====
    frame_m = U.matte_mat("yu_bs_fr", "#3e4754", 0.58)
    roof_bs = U.matte_mat("yu_bs_rf", "#b84f42", 0.78)
    glass_m = emit_mat("yu_bs_glass", "#b8d8f5", 0.25, alpha=0.22)
    try:
        glass_m.surface_render_method = "BLENDED"
    except Exception:
        pass
    sign_m = emit_mat("yu_bs_sign", "#ffe494", 2.4)
    wood_m = U.matte_mat("yu_bs_wood", "#ab774c", 0.80)
    pole_col = U.matte_mat("yu_bs_sign_top", "#2a6f97", 0.70)

    bx0, by0 = -16.2, -7.8
    for px in (bx0 - 2.6, bx0 + 2.6):
        U.cyl(f"yu_bs_pf_{px}", (px, by0 + 1.0, 3.8), 0.12, 7.6, frame_m, segs=8)
        U.cyl(f"yu_bs_pb_{px}", (px, by0 - 1.2, 3.8), 0.12, 7.6, frame_m, segs=8)
    U.bevel_box("yu_bs_roof", (bx0, by0 - 0.1, 7.75), (5.8, 2.9, 0.34), roof_bs, rot=(10.0, 0.0, 0.0), bevel=0.05)
    U.bevel_box("yu_bs_back", (bx0, by0 - 1.25, 3.6), (5.0, 0.08, 6.4), glass_m, bevel=0.01)
    U.bevel_box("yu_bs_bench", (bx0, by0 + 0.1, 1.05), (4.0, 1.05, 0.18), wood_m, bevel=0.03)
    for lx in (bx0 - 1.5, bx0 + 1.5):
        U.bevel_box(f"yu_bs_bl_{lx}", (lx, by0 + 0.1, 0.5), (0.16, 0.85, 1.0), frame_m, bevel=0.02)
    U.cyl("yu_bs_pole", (-11.6, -6.2, 3.1), 0.10, 6.2, frame_m, segs=8)
    U.bevel_box("yu_bs_signboard", (-11.6, -6.2, 5.8), (1.3, 0.14, 1.4), pole_col, bevel=0.04)
    U.bevel_box("yu_bs_sign_face", (-11.6, -6.12, 5.8), (1.0, 0.04, 0.9), sign_m, bevel=0.02)

    # ===== ZONE B: Dense modular neighborhood houses & anime corner bakery/shops (NO empty horizon gaps!) =====
    U.build_cozy_house(
        "yu_house_maya",
        (10.6, -13.2, 0.0),
        yaw=0.0,
        width=11.4,
        depth=7.4,
        wall_h=10.6,
        wall_col="#7695b5",
        roof_col="#434d5e",
        trim_col="#f3efe8",
        door_col="#7c4738",
        lit_strength=win_lit,
        has_porch=True,
        with_hinged_door=True,
        with_balcony=False,
    )
    bulb_m = emit_mat("yu_porch_bulb_m", "#ffdf96", 5.5)
    pb = U.bevel_box("yu_porch_bulb", (12.45, -9.25, 6.45), (0.34, 0.34, 0.40), bulb_m, bevel=0.08)
    pb["dyn_porch_lt"] = True
    pl = U.point_light("yu_porch_light", (12.25, -8.25, 6.35), 460.0 if (is_sunset or is_overcast or is_night) else 0.0, "#ffd68c", radius=0.65, shadow=False)
    pl["dyn_porch_lt"] = True
    pl["base_energy"] = 460.0 if (is_sunset or is_overcast or is_night) else 0.0

    # Continuous rich South facade row closing gaps behind seg000/001/006/007/008/009/011
    south_houses = [
        ("yu_h_s0", (-38.5, -13.6, 0.0), 6.0, 11.0, 7.2, 9.2, "#9bbdd9", "#4b596e", True, False, None),
        ("yu_h_s1", (-25.0, -13.8, 0.0), 4.0, 11.4, 7.4, 9.8, "#e6a69a", "#b54c40", True, False, "#ff8b66"),
        ("yu_h_s2", (-10.8, -14.6, 0.0), -2.0, 11.6, 7.4, 10.2, "#e8d6a8", "#506e91", True, True, "#ffad5c"),
        ("yu_h_s3", (-0.8, -15.4, 0.0), 3.0, 10.2, 7.0, 9.4, "#c9b3d4", "#5c4d73", True, False, None),
        ("yu_h_s4", (23.8, -13.6, 0.0), -4.0, 11.0, 7.2, 9.6, "#a2c7ae", "#995045", True, True, "#70d6ff"),
        ("yu_h_s5", (36.8, -13.8, 0.0), -6.0, 10.8, 7.2, 9.0, "#e8be96", "#4b596e", False, False, None),
    ]
    for hnm, hloc, hyaw, hw, hd, hh, wcol, rcol, balc, awn, sgn in south_houses:
        U.build_cozy_house(
            hnm, hloc, yaw=hyaw, width=hw, depth=hd, wall_h=hh,
            wall_col=wcol, roof_col=rcol, lit_strength=win_lit,
            with_balcony=balc, with_awning=awn, with_sign=sgn,
        )

    # Second deeper South row filling gaps behind rooflines for dramatic anime depth
    back_row = [
        ("yu_h_b1", (-31.5, -26.5, 0.0), 2.0, 12.2, 7.6, 11.6, "#b7c9d9", "#465263"),
        ("yu_h_b2", (-17.5, -26.2, 0.0), -3.0, 12.0, 7.6, 12.4, "#d9b4a8", "#6d4e5a"),
        ("yu_h_b3", (-3.5, -26.8, 0.0), 1.0, 12.2, 7.6, 11.8, "#c2d4ba", "#4c5f78"),
        ("yu_h_b4", (12.0, -26.5, 0.0), -2.0, 12.4, 7.6, 12.0, "#d9cbb0", "#555f73"),
        ("yu_h_b5", (27.5, -26.2, 0.0), 3.0, 11.8, 7.4, 11.2, "#b5c2db", "#7a4e48"),
    ]
    for hnm, hloc, hyaw, hw, hd, hh, wcol, rcol in back_row:
        U.build_cozy_house(hnm, hloc, yaw=hyaw, width=hw, depth=hd, wall_h=hh, wall_col=wcol, roof_col=rcol, lit_strength=win_lit, with_balcony=True)

    # Across-the-street row (+Y side, visible in OTS & reverse shots)
    north_houses = [
        ("yu_h_n1", (-24.5, 24.0, 0.0), 180.0, 11.2, 7.2, 9.6, "#e8c49a", "#9c4d44", True, False, None),
        ("yu_h_n2", (-9.8, 24.2, 0.0), 180.0, 11.0, 7.2, 9.8, "#9ec6db", "#4f5a6d", True, True, "#72d8ff"),
        ("yu_h_n3", (5.5, 23.8, 0.0), 180.0, 11.4, 7.4, 9.4, "#e6a7a8", "#b35548", True, False, None),
        ("yu_h_n4", (20.8, 24.2, 0.0), 180.0, 10.8, 7.0, 9.4, "#a8cfa6", "#587394", False, False, "#ffb36b"),
    ]
    for hnm, hloc, hyaw, hw, hd, hh, wcol, rcol, balc, awn, sgn in north_houses:
        U.build_cozy_house(
            hnm, hloc, yaw=hyaw, width=hw, depth=hd, wall_h=hh,
            wall_col=wcol, roof_col=rcol, lit_strength=win_lit,
            with_balcony=balc, with_awning=awn, with_sign=sgn,
        )

    # Picket fences & Japanese pedestrian curb guardrails (outside front camera corridors)
    fence_col = "#f0ece2" if not (is_overcast or is_night) else "#b9c2cf"
    U.build_picket_fence("yu_fnc_1", (-30.0, -7.2), (-19.0, -7.2), col=fence_col)
    U.build_picket_fence("yu_fnc_2", (-5.0, -7.4), (3.8, -7.4), col=fence_col)
    U.build_picket_fence("yu_fnc_3", (17.2, -7.2), (30.0, -7.2), col=fence_col)
    U.build_picket_fence("yu_fnc_n1", (-18.0, 19.4), (16.0, 19.4), col=fence_col)

    rail_col = "#edf1f5" if not is_night else "#9aa4b2"
    U.build_guardrail("yu_gr_sw", (-30.0, 0.35), (-14.0, 0.35), col=rail_col)
    U.build_guardrail("yu_gr_se", (16.5, 0.35), (32.0, 0.35), col=rail_col)
    U.build_guardrail("yu_gr_n", (-22.0, 13.75), (22.0, 13.75), col=rail_col)

    # Utility poles + sagging catenary powerlines overhead (dramatic anime sky framing!)
    pole_tips = []
    for pi, (px, py) in enumerate(((-31.5, -7.1), (-17.2, -7.1), (-1.5, -7.3), (15.8, -7.1), (30.5, -7.1))):
        ok, pos = reg.place(f"yu_pole_{pi}", px, py, 0.0, half_x=0.5, half_y=0.5, height=11.4, check_sightlines=True)
        if ok:
            pole_tips.append(U.build_utility_pole(f"yu_st_up_{pi}", pos, h=11.4, yaw_deg=90.0))
    U.build_overhead_wires("yu_st_wires_s", pole_tips, sag=0.95, thickness=0.032)

    # Vintage streetlamps with warm amber light pools
    for lnm, lx, ly in (
        ("yu_st_lamp_l", -14.2, -5.8),
        ("yu_st_lamp_m", 3.4, -6.4),
        ("yu_st_lamp_r", 17.5, -5.8),
        ("yu_st_lamp_nl", -11.0, 14.3),
        ("yu_st_lamp_nr", 9.0, 14.3),
    ):
        ok, pos = reg.place(lnm, lx, ly, 0.0, half_x=0.55, half_y=0.55, height=9.2, check_sightlines=True)
        if ok:
            U.build_streetlamp(lnm, pos, h=9.2, color="#ffd588", energy=lamp_e)

    # Street furniture validated via PlacementRegistry (vending machine, benches, trash bins, road sign, planters)
    ok, vm_pos = reg.place("yu_vend_1", -12.6, -7.3, 0.0, half_x=0.95, half_y=0.65, height=3.5, check_sightlines=True)
    if ok:
        U.build_vending_machine("yu_st_vend", vm_pos, yaw=0.0, body_col="#df514a", light_energy=180.0 if (is_night or is_overcast or is_sunset) else 65.0)

    for bi, (bx, by, byaw) in enumerate(((-6.2, -6.3, 0.0), (19.6, -6.2, 0.0), (-5.5, 18.2, 180.0))):
        ok, bpos = reg.place(f"yu_bench_{bi}", bx, by, 0.0, half_x=1.6, half_y=0.6, height=1.7, check_sightlines=True)
        if ok:
            U.build_bench(f"yu_st_bn_{bi}", bpos, yaw=byaw)

    for ti, (tx, ty) in enumerate(((-10.4, -6.4), (4.6, -6.4), (17.2, -6.3))):
        ok, tpos = reg.place(f"yu_bin_{ti}", tx, ty, 0.0, half_x=0.5, half_y=0.5, height=1.6, check_sightlines=True)
        if ok:
            U.build_trash_bin(f"yu_st_bin_{ti}", tpos)

    ok, rs_pos = reg.place("yu_road_sign", -20.0, -5.8, 0.0, half_x=0.4, half_y=0.4, height=5.0, check_sightlines=True)
    if ok:
        U.build_road_sign("yu_st_sign", rs_pos, yaw=0.0)

    for pli, (px, py, fc) in enumerate(((-14.6, -6.3, "#ff92b6"), (-4.0, -6.4, "#ffd454"), (4.8, -6.8, "#ff92b6"), (16.2, -6.5, "#ffd454"))):
        ok, ppos = reg.place(f"yu_planter_{pli}", px, py, 0.0, half_x=1.15, half_y=0.55, height=1.3, check_sightlines=False)
        if ok:
            U.build_planter_box(f"yu_st_pl_{pli}", ppos, flower_col=fc, seed=90 + pli)

    # Multi-layered stylized lush & sakura trees framing houses & gaps
    tree_specs = [
        (-18.8, -11.4, 11.4, 3.0),
        (-5.6, -12.8, 11.8, 3.1),
        (5.4, -12.6, 11.5, 3.0),
        (18.6, -11.2, 11.6, 3.0),
        (-30.5, -18.5, 13.0, 3.5),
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

    # Distant rolling hills + town skyline backdrop closing the horizon completely
    U.build_horizon_backdrop("yu_st_hz", is_night=is_night, is_sunset=is_sunset, is_rain=is_overcast)
    U.build_rain_streaks("yu_st_rain", center=(1.5, -1.5, 5.5), span=(34.0, 20.0, 12.0), n=150, seed=77)
