"""yu_cafe: Warm SyphoDev anime-romance cafe interior overlooking a real glowing street, sakura trees & gradient sky."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _yu_common as U  # noqa: E402
from _yu_common import cyl  # noqa: E402
from sets import _noise_mat, emit_mat, plane  # noqa: E402


def build(rng, lk):
    U.build_atmospheric_sky(preset="yu_cafe")

    floor_m = _noise_mat("yu_cf_fl", "#7d502e", "#94613b", scale=6.5, rough=0.48, bump=0.04, detail=2)
    wall_m = U.matte_mat("yu_cf_wall", "#e6dcc8", 0.86)
    wain_m = U.matte_mat("yu_cf_wain", "#6e462a", 0.72)
    panel_m = U.matte_mat("yu_cf_pan", "#875736", 0.74)
    wood_t = U.matte_mat("yu_cf_tab", "#a86b38", 0.44, spec=0.28)
    booth_m = U.matte_mat("yu_cf_bth", "#962e38", 0.78)
    booth_dk = U.matte_mat("yu_cf_bthd", "#691d25", 0.82)
    metal_m = U.matte_mat("yu_cf_met", "#2d333d", 0.46, spec=0.30)
    brass_m = U.matte_mat("yu_cf_brs", "#c99b49", 0.36, spec=0.40)
    chalk_m = U.matte_mat("yu_cf_chk", "#202826", 0.88)
    chalk_txt = emit_mat("yu_cf_chkt", "#fff2d6", 0.95)
    cream_m = U.matte_mat("yu_cf_crm", "#f5efe2", 0.82)

    plane("yu_cf_floor", -22, -10, 22, 20, 0.0, floor_m)
    # Detailed back wall: wood wainscot below, framed window bay (-4..4) overlooking real street + sky!
    U.bevel_box("yu_cf_w_low", (0.0, -5.6, 1.35), (21.0, 0.5, 2.7), wain_m, bevel=0.04)
    U.bevel_box("yu_cf_w_rail", (0.0, -5.52, 2.72), (21.0, 0.62, 0.18), panel_m, bevel=0.03)
    U.bevel_box("yu_cf_w_top", (0.0, -5.6, 8.2), (21.0, 0.5, 2.0), wall_m, bevel=0.04)
    U.bevel_box("yu_cf_beam_t", (0.0, -5.52, 7.22), (21.0, 0.66, 0.28), wain_m, bevel=0.03)

    # Side wall wings flanking central cafe window bay (visible in seg004 & seg005!)
    for sx in (-7.4, 7.4):
        U.bevel_box(f"yu_cf_wing_{sx:.1f}", (sx, -5.6, 5.0), (6.4, 0.48, 4.5), wall_m, bevel=0.03)
    for px in (-10.0, -4.3, 4.3, 10.0):
        U.bevel_box(f"yu_cf_pil_{px:.1f}", (px, -5.50, 4.6), (0.62, 0.68, 9.2), wain_m, bevel=0.04)
    # Wainscoting vertical panel frames along lower wall
    for wx in range(-9, 10, 2):
        U.bevel_box(f"yu_cf_wp_{wx}", (float(wx), -5.32, 1.35), (1.45, 0.10, 1.85), panel_m, bevel=0.025)

    # Central mullioned cafe storefront window (deep sill + slim dark-bronze mullions + fairy lights + window plants!)
    U.bevel_box("yu_cf_wsill", (0.0, -5.45, 2.82), (8.6, 0.84, 0.18), panel_m, bevel=0.03)
    for mx in (-1.45, 1.45):
        U.bevel_box(f"yu_cf_wmv_{mx}", (mx, -5.56, 5.0), (0.14, 0.18, 4.4), metal_m, bevel=0.02)
    U.bevel_box("yu_cf_wmh", (0.0, -5.56, 5.65), (8.4, 0.18, 0.14), metal_m, bevel=0.02)
    # Warm potted plants sitting on cafe window sill
    pot_m = U.matte_mat("yu_cf_pot", "#b55d42", 0.78)
    for px, pcol in ((-2.8, "#5ba64b"), (0.2, "#6cb858"), (2.9, "#f29ab8")):
        cyl(f"yu_cf_pot_{px:.1f}", (px, -5.28, 3.06), 0.22, 0.34, pot_m, segs=10)
        U.build_bush_cluster(f"yu_cf_pl_{px:.1f}", (px, -5.28, 3.16), scale=0.30, col=pcol, flowers="#ffe57f", seed=int(abs(px) * 10 + 3))

    # Left wall details (visible in seg004 behind Hero): Framed Chalkboard Menu + Espresso shelf + Wall Sconce
    U.bevel_box("yu_cf_menu_fr", (-6.9, -5.30, 5.25), (3.4, 0.14, 2.25), panel_m, bevel=0.03)
    U.bevel_box("yu_cf_menu_bd", (-6.9, -5.22, 5.25), (3.05, 0.08, 1.90), chalk_m, bevel=0.01)
    for ci, cw in enumerate((2.1, 1.6, 2.3, 1.4)):
        U.bevel_box(f"yu_cf_mch_{ci}", (-7.0, -5.17, 5.85 - ci * 0.38), (cw, 0.04, 0.10), chalk_txt, bevel=0.01)

    # Right wall details (visible in seg004 & right behind Maya in seg005!): Neon sign + shelf w/ canisters & posters + Brass Sconce
    U.build_neon_sign("yu_cf_neon", (6.9, -5.30, 5.75), 180.0, (0.0, 0.0, 0.0), w=2.9, h=1.15, col="#ffb35c", vertical=False)
    U.bevel_box("yu_cf_shf", (6.9, -5.12, 4.05), (3.6, 0.56, 0.14), panel_m, bevel=0.03)
    jar_m = U.matte_mat("yu_cf_jar", "#527d73", 0.55)
    for jx, jm in ((5.7, cream_m), (6.5, jar_m), (7.3, pot_m), (8.1, cream_m)):
        cyl(f"yu_cf_jar_{jx:.1f}", (jx, -5.12, 4.38), 0.22, 0.52, jm, segs=10)
    # Warm brass wall sconces flanking window
    sconce_gl = emit_mat("yu_cf_scgl", "#ffda8e", 4.8)
    for scx in (-4.8, 4.8):
        U.bevel_box(f"yu_cf_scb_{scx:.1f}", (scx, -5.20, 5.45), (0.24, 0.22, 0.32), brass_m, bevel=0.03)
        cyl(f"yu_cf_scl_{scx:.1f}", (scx, -5.04, 5.60), 0.16, 0.36, sconce_gl, segs=10)
        U.point_light(f"yu_cf_sclt_{scx:.1f}", (scx, -4.6, 5.55), 95.0, "#ffcf82", radius=0.5, shadow=False)

    # ===== REAL OUTSIDE ANIME STREET SCENE THROUGH WINDOW (NO flat fake sky card!) =====
    out_sw = U.cobble_mat("yu_cf_osw", "#9ea6b3", "#87909e", "#5b626e", scale=0.6, rough=0.68, bump=0.16)
    out_rd = U.puddle_asphalt_mat("yu_cf_ord", "#3a4250", "#2c3340", "#1b212b", puddle_amount=0.22, rough_dry=0.66, rough_wet=0.06)
    U.bevel_box("yu_cf_osw", (0.0, -7.8, -0.05), (44.0, 4.4, 0.16), out_sw, bevel=0.02)
    U.bevel_box("yu_cf_ord", (0.0, -14.2, -0.14), (44.0, 8.6, 0.16), out_rd, bevel=0.02)
    U.build_cozy_house("yu_cf_oh1", (-9.5, -24.5, 0.0), yaw=0.0, width=10.5, depth=7.0, wall_h=9.6, wall_col="#8aa6c4", roof_col="#4a5568", lit_strength=2.4, with_balcony=True)
    U.build_cozy_house("yu_cf_oh2", (4.5, -24.8, 0.0), yaw=0.0, width=11.0, depth=7.2, wall_h=10.0, wall_col="#e6b6a8", roof_col="#a84e42", lit_strength=2.4, with_awning=True, with_sign="#ffad5c")
    U.build_streetlamp("yu_cf_olamp", (-4.8, -8.2, 0.0), h=8.8, color="#ffd894", energy=220.0)
    U.build_layered_tree("yu_cf_tr_l", (-3.4, -9.2, 0.0), h=9.2, r=2.4, leaf_col="#f5a9c4", leaf_col2="#ffd4e3", seed=31)
    U.build_layered_tree("yu_cf_tr_r", (3.6, -9.6, 0.0), h=8.8, r=2.3, leaf_col="#6ab54c", leaf_col2="#86cf63", seed=32)
    U.build_utility_pole("yu_cf_up1", (-11.0, -9.2, 0.0), h=10.6, yaw_deg=90.0)
    U.build_horizon_backdrop("yu_cf_hz", is_night=False, is_sunset=False, is_rain=False, radius_hills=65.0)

    # Side interior walls & coffered ceiling
    U.bevel_box("yu_cf_wl", (-10.4, 3.5, 4.6), (0.5, 19.0, 9.2), wall_m, bevel=0.04)
    U.bevel_box("yu_cf_wr", (10.4, 3.5, 4.6), (0.5, 19.0, 9.2), wall_m, bevel=0.04)
    U.bevel_box("yu_cf_ceil", (0.0, 3.5, 9.1), (21.5, 19.0, 0.4), wain_m, bevel=0.02)
    for cz_y in (-2.0, 2.5, 7.0):
        U.bevel_box(f"yu_cf_cbm_{cz_y:.0f}", (0.0, cz_y, 8.75), (20.8, 0.45, 0.42), panel_m, bevel=0.03)

    # Detailed tufted booths + walnut base & cap trim (spaced cleanly clear of standing/seated legs)
    for sx in (-3.65, 3.65):
        out_dx = 0.58 if sx > 0 else -0.58
        U.bevel_box(f"yu_cf_bbase_{sx}", (sx, -1.9, 0.25), (1.28, 3.82, 0.50), wain_m, bevel=0.04)
        U.bevel_box(f"yu_cf_seat_{sx}", (sx, -1.9, 0.88), (1.32, 3.80, 0.86), booth_m, bevel=0.10)
        U.bevel_box(f"yu_cf_back_{sx}", (sx + out_dx, -1.9, 2.25), (0.40, 3.82, 2.85), booth_dk, bevel=0.08)
        U.bevel_box(f"yu_cf_bcap_{sx}", (sx + out_dx, -1.9, 3.72), (0.48, 3.90, 0.16), panel_m, bevel=0.03)
        for py in (-3.2, -2.35, -1.45, -0.6):
            U.bevel_box(f"yu_cf_plt_{sx}_{py:.1f}", (sx + out_dx * 0.72, py, 2.25), (0.16, 0.76, 2.15), booth_m, bevel=0.06)

    # Table + menu card + napkins + tray + fries + mugs
    U.bevel_box("yu_cf_table", (0.0, -1.9, 2.32), (2.82, 2.25, 0.16), wood_t, bevel=0.04)
    U.bevel_box("yu_cf_tedge", (0.0, -1.9, 2.24), (2.72, 2.15, 0.12), metal_m, bevel=0.02)
    cyl("yu_cf_tleg", (0.0, -1.9, 1.15), 0.16, 2.3, metal_m, segs=10)
    U.bevel_box("yu_cf_tbase", (0.0, -1.9, 0.08), (1.25, 1.25, 0.14), metal_m, bevel=0.03)

    tray_m = U.matte_mat("yu_cf_tray", "#d93c3e", 0.68)
    pap_m = U.matte_mat("yu_cf_pap", "#fbf6ea", 0.86)
    fry_m = U.matte_mat("yu_cf_fry", "#f7c443", 0.72)
    U.bevel_box("yu_cf_tray", (0.0, -1.9, 2.44), (1.28, 0.92, 0.08), tray_m, bevel=0.02)
    U.bevel_box("yu_cf_bask", (0.0, -1.9, 2.60), (0.76, 0.56, 0.28), pap_m, bevel=0.03)
    for fi in range(14):
        fx = -0.26 + (fi % 5) * 0.13 + rng.uniform(-0.02, 0.02)
        fy = -2.06 + (fi // 5) * 0.15 + rng.uniform(-0.02, 0.02)
        U.bevel_box(f"yu_cf_fry_{fi}", (fx, fy, 2.78 + rng.uniform(-0.04, 0.14)), (0.075, 0.075, 0.52), fry_m,
                    rot=(rng.uniform(-22, 22), rng.uniform(-20, 20), rng.uniform(0, 180)), bevel=0.015)

    dfry = U.bevel_box("yu_fry_drop", (0.0, -1.5, 3.35), (0.085, 0.085, 0.58), fry_m, rot=(25, 18, 0), bevel=0.018)
    dfry["dyn_fry_drop"] = True

    mug_a = U.matte_mat("yu_cf_muga", "#f5f1e9", 0.55)
    mug_b = U.matte_mat("yu_cf_mugb", "#2d6949", 0.55)
    cyl("yu_cf_cup1", (-0.88, -1.52, 2.64), 0.20, 0.48, mug_a, segs=12)
    cyl("yu_cf_cup2", (0.86, -2.22, 2.64), 0.20, 0.48, mug_b, segs=12)
    cyl("yu_cf_ketch", (0.95, -1.38, 2.72), 0.14, 0.64, tray_m, segs=10)
    U.bevel_box("yu_cf_napk", (-0.92, -2.35, 2.56), (0.34, 0.22, 0.34), metal_m, bevel=0.02)
    U.bevel_box("yu_cf_napkp", (-0.92, -2.35, 2.66), (0.28, 0.14, 0.32), cream_m, bevel=0.02)

    # Warm brass pendant lamps with soft glow cones
    bulb_m = emit_mat("yu_cf_bulb", "#ffe3a3", 6.2)
    for lx, ly in ((0.0, -1.9), (-4.6, -2.2), (4.6, -2.2)):
        cyl(f"yu_cf_cord_{lx}", (lx, ly, 7.6), 0.03, 3.2, metal_m, segs=6)
        cyl(f"yu_cf_cap_{lx}", (lx, ly, 6.18), 0.14, 0.18, brass_m, segs=10)
        U.bevel_box(f"yu_cf_shd_{lx}", (lx, ly, 5.98), (0.76, 0.76, 0.30), metal_m, bevel=0.06)
        cyl(f"yu_cf_blb_{lx}", (lx, ly, 5.74), 0.17, 0.30, bulb_m, segs=10)

    # Warm-vs-cool cinema lighting: golden pendant key above booth + cool sky-blue rim fill from window!
    U.spot_light("yu_cf_key", (-1.8, 3.4, 6.3), (0.0, -1.9, 2.5), 520.0, "#ffd89e", cone_deg=82.0, blend=0.72, radius=1.0, shadow=True)
    U.point_light("yu_cf_pendant", (0.0, -1.9, 5.3), 180.0, "#ffc878", radius=0.7, shadow=False)
    U.point_light("yu_cf_win_cool", (0.0, -4.4, 4.8), 210.0, "#9cc6ff", radius=1.6, shadow=False)
    U.point_light("yu_cf_fill_l", (-4.4, 2.8, 5.2), 110.0, "#b8d2fa", radius=1.8, shadow=False)
    U.point_light("yu_cf_fill_r", (4.4, 2.8, 5.2), 130.0, "#ffdcb0", radius=1.8, shadow=False)
