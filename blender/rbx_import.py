"""Blender side: build a posable R6 avatar from assets/avatars/<name>/avatar.json.

Roblox space (x right, y up, -z forward, studs) -> Blender (x, -z, y). 1 stud = 1 unit.
The avatar faces Blender +Y.

Returned rig: dict with 'root' (empty at the feet) and 'joints' {part name: empty}.
Rotate a joint empty to pose that limb (R6 parts are rigid, exactly like in Roblox).
"""
import json
import math
import os

import bpy
from mathutils import Vector


def conv(p):
    return Vector((p[0], -p[2], p[1]))


def lin(c):
    """sRGB 0..1 -> linear, for colours typed in as hex."""
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c[:3])


def _image(path):
    img = bpy.data.images.load(path, check_existing=True)
    return img


def _shiro_enabled(explicit=None):
    if explicit is not None:
        return bool(explicit)
    return os.environ.get("SHIRO_STYLE", "0").strip().lower() in ("1", "true", "yes", "on")


def _principled(name, roughness=0.6, specular=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = roughness
    if specular is not None:
        try:
            bsdf.inputs["Specular IOR Level"].default_value = specular
        except Exception:
            pass
    return mat, nt, bsdf


def _apply_shiro_ao_and_boost(nt, bsdf, color_out, ao_fac=0.38, sat_boost=1.0):
    """Multiply built-in ShaderNodeAmbientOcclusion into Base Color for soft R6 joint shading."""
    cur = color_out
    if abs(sat_boost - 1.0) > 1e-3:
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = float(sat_boost)
        nt.links.new(cur, hs.inputs["Color"])
        cur = hs.outputs["Color"]

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 0.45
    nt.links.new(cur, ao.inputs["Color"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.52, 0.46, 0.48, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ramp.inputs["Fac"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = float(ao_fac)
    nt.links.new(cur, mix.inputs[6])
    nt.links.new(ramp.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])


def _tex_node(nt, path, interpolation="Linear"):
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = _image(path)
    node.interpolation = interpolation
    node.extension = "EXTEND"
    return node


def body_material(name, tex_path, shiro=False, sat_boost=1.0, rough_path=None):
    rough = 0.82 if shiro else 0.86
    spec = 0.12 if shiro else 0.08
    mat, nt, bsdf = _principled(name, rough, spec)
    tex = _tex_node(nt, tex_path)
    if rough_path and os.path.isfile(rough_path):
        rtex = _tex_node(nt, rough_path)
        try:
            rtex.image.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
    if shiro:
        _apply_shiro_ao_and_boost(nt, bsdf, tex.outputs["Color"], ao_fac=0.38, sat_boost=sat_boost)
    else:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def head_material(name, face_path, color, shiro=False, sat_boost=1.0):
    """Skin colour with the face decal alpha-blended on top (how Roblox draws faces)."""
    rough = 0.52 if shiro else 0.84
    spec = 0.24 if shiro else 0.10
    mat, nt, bsdf = _principled(name, rough, spec)
    color = lin(color)
    tex = _tex_node(nt, face_path, "Cubic")
    tex.extension = "CLIP"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    # Mix node (RGBA mode): inputs 0=Factor, 6=A colour, 7=B colour; outputs 2=colour result
    mix.inputs[6].default_value = (color[0], color[1], color[2], 1)
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tex.outputs["Color"], mix.inputs[7])
    if shiro:
        _apply_shiro_ao_and_boost(nt, bsdf, mix.outputs[2], ao_fac=0.28, sat_boost=sat_boost)
    else:
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def accessory_material(name, tex_path, tint, shiro=False, sat_boost=1.0):
    rough = 0.78 if shiro else 0.86
    spec = 0.14 if shiro else 0.10
    mat, nt, bsdf = _principled(name, rough, spec)
    tint = lin(tint)
    if tex_path:
        tex = _tex_node(nt, tex_path)
        if tuple(round(t, 3) for t in tint) != (1, 1, 1):
            mul = nt.nodes.new("ShaderNodeMix")
            mul.data_type = "RGBA"
            mul.blend_type = "MULTIPLY"
            mul.inputs[0].default_value = 1
            mul.inputs[7].default_value = (tint[0], tint[1], tint[2], 1)
            nt.links.new(tex.outputs["Color"], mul.inputs[6])
            color_out = mul.outputs[2]
        else:
            color_out = tex.outputs["Color"]
        if shiro:
            _apply_shiro_ao_and_boost(nt, bsdf, color_out, ao_fac=0.34, sat_boost=sat_boost)
        else:
            nt.links.new(color_out, bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint[0], tint[1], tint[2], 1)
    return mat


def make_mesh(name, g, material, collection):
    me = bpy.data.meshes.new(name)
    me.from_pydata([conv(v) for v in g["verts"]], [], g["faces"])
    uv = me.uv_layers.new(name="UVMap")
    uvs = g["uvs"]
    for loop in me.loops:
        u, v = uvs[loop.vertex_index]
        uv.data[loop.index].uv = (u, 1.0 - v)
    for p in me.polygons:
        p.use_smooth = True
    me.validate()
    me.update()
    if len(me.vertices) == len(g["normals"]):
        try:
            me.normals_split_custom_set_from_vertices([conv(n).normalized() for n in g["normals"]])
        except Exception as e:  # keep going with auto normals
            print("custom normals skipped for", name, e)
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    return ob


def _empty(name, collection, size=0.3):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    collection.objects.link(e)
    return e


def _add_r6_bevel_and_weighted_normal(ob, width=0.02, segments=2):
    """Add crisp edge bevel + Weighted Normal to R6 body blocks so rim light catches edges cleanly."""
    try:
        bev = ob.modifiers.new("R6Bevel", "BEVEL")
        bev.width = float(width)
        bev.segments = int(segments)
        bev.limit_method = "ANGLE"
        bev.angle_limit = 0.523599  # 30 deg
        bev.harden_normals = False
    except Exception:
        pass
    try:
        wn = ob.modifiers.new("R6WeightedNormal", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
    except Exception:
        pass


def _hex_lin(h):
    h = str(h).lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in vals)


def _apply_sr_cloth_pbr(nt, bsdf, rough_map_out=None, bump_strength=0.14):
    """Add procedural Noise+Wave fabric bump & soft fabric Sheen (~0.45) for school_romance PBR clothing."""
    for sock, val in (("Sheen Weight", 0.45), ("Sheen Roughness", 0.58), ("Specular IOR Level", 0.22)):
        try:
            bsdf.inputs[sock].default_value = val
        except Exception:
            pass
    try:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "DIAGONAL"
        wave.inputs["Scale"].default_value = 32.0
        wave.inputs["Distortion"].default_value = 2.5
        wave.inputs["Detail"].default_value = 2.0
        nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 110.0
        noise.inputs["Detail"].default_value = 4.0
        nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])

        mix_h = nt.nodes.new("ShaderNodeMath")
        mix_h.operation = "ADD"
        nt.links.new(wave.outputs["Fac"], mix_h.inputs[0])
        nt.links.new(noise.outputs["Fac"], mix_h.inputs[1])

        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = float(bump_strength)
        bmp.inputs["Distance"].default_value = 0.015
        nt.links.new(mix_h.outputs[0], bmp.inputs["Height"])
        if rough_map_out is not None:
            # Keep smooth skin/shoes (rough < 0.65) un-bumped while cloth (rough >= 0.72) gets crisp weave!
            gt = nt.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.65
            nt.links.new(rough_map_out, gt.inputs[0])
            st_mul = nt.nodes.new("ShaderNodeMath")
            st_mul.operation = "MULTIPLY"
            st_mul.inputs[1].default_value = float(bump_strength)
            nt.links.new(gt.outputs[0], st_mul.inputs[0])
            nt.links.new(st_mul.outputs[0], bmp.inputs["Strength"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    except Exception:
        pass


def body_material_sr(name, tex_path, rough_path=None):
    """School-romance PBR fabric + porcelain hand/neck body shader (Noise/Wave Bump + Sheen Weight=0.45)."""
    mat, nt, bsdf = _principled(name, 0.84, 0.20)
    tex = _tex_node(nt, tex_path)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    r_out = None
    if rough_path and os.path.isfile(rough_path):
        rtex = _tex_node(nt, rough_path)
        try:
            rtex.image.colorspace_settings.name = "Non-Color"
        except Exception:
            pass
        nt.links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])
        r_out = rtex.outputs["Color"]
    _apply_sr_cloth_pbr(nt, bsdf, rough_map_out=r_out, bump_strength=0.14)
    return mat


def accessory_material_sr(name, tex_path, tint):
    """School-romance accessory PBR shader (knit scarf bump + sheen)."""
    is_metal = ("headphones" in name.lower()) or ("clip" in name.lower())
    rough = 0.30 if is_metal else 0.85
    spec = 0.45 if is_metal else 0.18
    mat, nt, bsdf = _principled(name, rough, spec)
    tint = lin(tint)
    if tex_path and os.path.isfile(tex_path):
        tex = _tex_node(nt, tex_path)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint[0], tint[1], tint[2], 1.0)
    if not is_metal:
        _apply_sr_cloth_pbr(nt, bsdf, bump_strength=0.22 if "scarf" in name.lower() else 0.12)
    return mat


def head_material_layered(name, faces_dir, color):
    """Layered anime face shader on porcelain/vinyl skin (Roughness~0.48, Subsurface Weight~0.08):
       Skin -> fx/blush (blush_alpha) -> eyes/<expr> -> pupils (offset X/Y, clipped to sclera) -> mouth/<expr>.
    """
    mat, nt, bsdf = _principled(name, 0.48, 0.26)
    for sock, val in (
        ("Subsurface Weight", 0.08),
        ("Subsurface Scale", 0.04),
        ("Subsurface Radius", (0.85, 0.38, 0.26)),
    ):
        try:
            bsdf.inputs[sock].default_value = val
        except Exception:
            pass
    c = lin(color)
    uv = nt.nodes.new("ShaderNodeTexCoord")

    def _rgba_mix(a_sock_or_val, b_col_sock, fac_sock, label):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.name = label
        mx.data_type = "RGBA"
        mx.blend_type = "MIX"
        if isinstance(a_sock_or_val, tuple):
            mx.inputs[6].default_value = a_sock_or_val
        else:
            nt.links.new(a_sock_or_val, mx.inputs[6])
        nt.links.new(b_col_sock, mx.inputs[7])
        nt.links.new(fac_sock, mx.inputs[0])
        return mx.outputs[2]

    # 1) FX Blush layer weighted by `sr_blush_alpha`
    fx_p = os.path.join(faces_dir, "fx", "blush.png")
    fx_tex = _tex_node(nt, fx_p, "Cubic")
    fx_tex.name = "sr_fx_tex"
    fx_tex.extension = "CLIP"
    nt.links.new(uv.outputs["UV"], fx_tex.inputs["Vector"])

    bl_val = nt.nodes.new("ShaderNodeValue")
    bl_val.name = "sr_blush_alpha"
    bl_val.outputs[0].default_value = 0.35

    bl_mul = nt.nodes.new("ShaderNodeMath")
    bl_mul.operation = "MULTIPLY"
    nt.links.new(fx_tex.outputs["Alpha"], bl_mul.inputs[0])
    nt.links.new(bl_val.outputs[0], bl_mul.inputs[1])
    cur = _rgba_mix((c[0], c[1], c[2], 1.0), fx_tex.outputs["Color"], bl_mul.outputs[0], "sr_mix_fx")

    # 2) Eyes layer (white sclera inside open eyes + crisp lashes + brows)
    ey_p = os.path.join(faces_dir, "eyes", "neutral.png")
    ey_tex = _tex_node(nt, ey_p, "Cubic")
    ey_tex.name = "sr_eyes_tex"
    ey_tex.extension = "CLIP"
    nt.links.new(uv.outputs["UV"], ey_tex.inputs["Vector"])
    cur = _rgba_mix(cur, ey_tex.outputs["Color"], ey_tex.outputs["Alpha"], "sr_mix_eyes")

    # 3) Pupils layer (UV shifted via `sr_pupil_map`, masked strictly to white sclera pixels!)
    pu_map = nt.nodes.new("ShaderNodeMapping")
    pu_map.name = "sr_pupil_map"
    nt.links.new(uv.outputs["UV"], pu_map.inputs["Vector"])

    pu_p = os.path.join(faces_dir, "pupils", "pupils.png")
    pu_tex = _tex_node(nt, pu_p, "Cubic")
    pu_tex.name = "sr_pupils_tex"
    pu_tex.extension = "CLIP"
    nt.links.new(pu_map.outputs["Vector"], pu_tex.inputs["Vector"])

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(ey_tex.outputs["Color"], bw.inputs["Color"])
    scl_mask = nt.nodes.new("ShaderNodeMath")
    scl_mask.operation = "GREATER_THAN"
    scl_mask.inputs[1].default_value = 0.68
    nt.links.new(bw.outputs["Val"], scl_mask.inputs[0])

    # Multiply pupils alpha * eyes alpha * sclera mask so gaze shift never spills over lashes or blink!
    pm1 = nt.nodes.new("ShaderNodeMath")
    pm1.operation = "MULTIPLY"
    nt.links.new(pu_tex.outputs["Alpha"], pm1.inputs[0])
    nt.links.new(ey_tex.outputs["Alpha"], pm1.inputs[1])
    pm2 = nt.nodes.new("ShaderNodeMath")
    pm2.operation = "MULTIPLY"
    nt.links.new(pm1.outputs[0], pm2.inputs[0])
    nt.links.new(scl_mask.outputs[0], pm2.inputs[1])
    cur = _rgba_mix(cur, pu_tex.outputs["Color"], pm2.outputs[0], "sr_mix_pupils")

    # 4) Mouth layer
    mo_p = os.path.join(faces_dir, "mouth", "neutral.png")
    mo_tex = _tex_node(nt, mo_p, "Cubic")
    mo_tex.name = "sr_mouth_tex"
    mo_tex.extension = "CLIP"
    nt.links.new(uv.outputs["UV"], mo_tex.inputs["Vector"])
    cur = _rgba_mix(cur, mo_tex.outputs["Color"], mo_tex.outputs["Alpha"], "sr_mix_mouth")

    nt.links.new(cur, bsdf.inputs["Base Color"])
    return mat


def _curve_hair_material(name, root_hex, tip_hex):
    """Smooth hair material with vertical Z gradient (root_col -> tip_col) and soft anime sheen."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.52
    for sock, val in (("Specular IOR Level", 0.28), ("Coat Weight", 0.12), ("Coat Roughness", 0.38)):
        try:
            bsdf.inputs[sock].default_value = val
        except Exception:
            pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    rc = _hex_lin(root_hex)
    tc_lin = _hex_lin(tip_hex)
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (tc_lin[0], tc_lin[1], tc_lin[2], 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (rc[0], rc[1], rc[2], 1.0)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def _build_curve_hair(name, spec, head_part, col):
    """Build sleek tapered Bezier ribbon hair strands + crown curves (zero spheres/cubes)."""
    taper_cu = bpy.data.curves.new(f"{name}_taper", type="CURVE")
    taper_cu.dimensions = "2D"
    tsp = taper_cu.splines.new("POLY")
    t_pts = spec.get("taper") or [(0.0, 0.65), (0.28, 1.0), (0.72, 0.85), (1.0, 0.12)]
    tsp.points.add(len(t_pts) - 1)
    for idx_t, (tx, ty) in enumerate(t_pts):
        tsp.points[idx_t].co = (float(tx) * 2.0 - 1.0, float(ty), 0.0, 1.0)
    taper_ob = bpy.data.objects.new(f"{name}_taper", taper_cu)
    col.objects.link(taper_ob)
    taper_ob.hide_render = True
    taper_ob.hide_viewport = True

    bd = float(spec.get("bevel_depth", 0.17))
    flat = float(spec.get("ribbon_flat", 0.36))
    prof_cu = bpy.data.curves.new(f"{name}_ribbon_prof", type="CURVE")
    prof_cu.dimensions = "2D"
    psp = prof_cu.splines.new("BEZIER")
    n_p = 8
    psp.bezier_points.add(n_p - 1)
    for pi in range(n_p):
        ang = 2.0 * 3.14159265 * pi / n_p
        bp = psp.bezier_points[pi]
        bp.co = (bd * math.cos(ang), bd * flat * math.sin(ang), 0.0)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    psp.use_cyclic_u = True
    prof_ob = bpy.data.objects.new(f"{name}_ribbon_prof", prof_cu)
    col.objects.link(prof_ob)
    prof_ob.hide_render = True
    prof_ob.hide_viewport = True

    cu = bpy.data.curves.new(f"{name}_curve", type="CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 12
    try:
        cu.bevel_mode = "OBJECT"
    except Exception:
        pass
    cu.bevel_object = prof_ob
    cu.use_fill_caps = True
    cu.taper_object = taper_ob

    for pts in spec.get("strands") or []:
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(len(pts) - 1)
        for pi, pt in enumerate(pts):
            bp = sp.bezier_points[pi]
            bp.co = conv(pt)
            bp.handle_left_type = "AUTO"
            bp.handle_right_type = "AUTO"
            bp.radius = 1.0

    # Broad voluminous Bezier crown ribbons across scalp top (full anime loft, zero gaps)
    for cz_rbx in (-0.34, -0.14, 0.08, 0.30, 0.48):
        sp = cu.splines.new("BEZIER")
        crown_pts = [
            (-0.62, 0.44, cz_rbx),
            (-0.36, 0.78, cz_rbx),
            (0.0,   0.86, cz_rbx),
            (0.36,  0.78, cz_rbx),
            (0.62,  0.44, cz_rbx),
        ]
        sp.bezier_points.add(len(crown_pts) - 1)
        for pi, pt in enumerate(crown_pts):
            bp = sp.bezier_points[pi]
            bp.co = conv(pt)
            bp.handle_left_type = "AUTO"
            bp.handle_right_type = "AUTO"
            bp.radius = 0.92

    hair_mat = _curve_hair_material(
        f"{name}_hair_mat",
        spec.get("root_col", "#222638"),
        spec.get("tip_col", "#454e6b"),
    )
    cu.materials.append(hair_mat)
    ob = bpy.data.objects.new(f"{name}_hair", cu)
    col.objects.link(ob)
    ob.parent = head_part
    ob.visible_shadow = True
    return ob


def _make_simple_sr_mat(name, color_hex, rough=0.48, sss=0.0, spec=0.30):
    m, nt, bsdf = _principled(name, rough, spec)
    c = lin(tuple(int(color_hex.lstrip("#")[j:j + 2], 16) / 255.0 for j in (0, 2, 4)))
    bsdf.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1.0)
    if sss > 0.0:
        for sock, val in (("Subsurface Weight", sss), ("Subsurface Scale", 0.04), ("Subsurface Radius", (0.85, 0.38, 0.26))):
            try:
                bsdf.inputs[sock].default_value = val
            except Exception:
                pass
    return m


def _assign_vg_materials_hana_head(ob, name, skin_col_lin):
    """Assign porcelain skin + dark espresso lash/brow + white/amber eye + soft rose lip materials to Hana's 3D rigged head."""
    me = ob.data
    me.materials.clear()

    m_skin, _nt, bsdf = _principled(f"{name}_skin", 0.48, 0.26)
    sc = lin(skin_col_lin)
    bsdf.inputs["Base Color"].default_value = (sc[0], sc[1], sc[2], 1.0)
    for sock, val in (("Subsurface Weight", 0.08), ("Subsurface Scale", 0.04), ("Subsurface Radius", (0.85, 0.38, 0.26))):
        try:
            bsdf.inputs[sock].default_value = val
        except Exception:
            pass

    m_lash = _make_simple_sr_mat(f"{name}_lash", "#231715", rough=0.45, spec=0.25)
    m_brow = _make_simple_sr_mat(f"{name}_brow", "#4A2E22", rough=0.58, spec=0.18)
    m_eye = _make_simple_sr_mat(f"{name}_eye_white", "#F6F8FC", rough=0.16, spec=0.65)
    m_lip = _make_simple_sr_mat(f"{name}_lip", "#D8828E", rough=0.38, spec=0.38)
    for m in (m_skin, m_lash, m_brow, m_eye, m_lip):
        me.materials.append(m)

    vg_names = [vg.name.lower() for vg in ob.vertex_groups]

    def _slot_for_vg(vgn):
        if "lash" in vgn:
            return 1
        if "brow" in vgn:
            return 2
        if "eye" in vgn and "lid" not in vgn:
            return 3
        if "lip" in vgn:
            return 4
        return 0

    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    visited = set()
    vert_island_size = {}
    for v in bm.verts:
        if v.index in visited:
            continue
        comp = []
        stack = [v]
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in visited:
                    visited.add(nb.index)
                    stack.append(nb)
        sz = len(comp)
        for c in comp:
            vert_island_size[c.index] = sz
    bm.free()

    for poly in me.polygons:
        # Large head-shell islands (>= 160 verts) always stay pure porcelain skin
        if max(vert_island_size.get(vi, 999) for vi in poly.vertices) >= 160:
            poly.material_index = 0
            continue
        votes = {}
        for vi in poly.vertices:
            v = me.vertices[vi]
            if not v.groups:
                votes[0] = votes.get(0, 0.0) + 1.0
                continue
            best_g = max(v.groups, key=lambda g: g.weight)
            s_idx = _slot_for_vg(vg_names[best_g.group])
            votes[s_idx] = votes.get(s_idx, 0.0) + best_g.weight
        best_slot = max(votes.items(), key=lambda kv: (kv[1], 1 if kv[0] > 0 else 0))[0]
        poly.material_index = best_slot


def _import_glb_into_collection(glb_path, col):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_path)
    added = [o for o in bpy.data.objects if o not in before]
    kept = []
    for o in added:
        # Remove helper Icosphere bone-display mesh generated by glTF importer
        if o.type == "MESH" and o.name.startswith("Icosphere") and len(o.data.materials) == 0:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        kept.append(o)
    return kept


def _sr_glb_alignment(sr_char):
    """Per-character glTF head & hair alignment relative to R6 Head joint (facing Blender +Y)."""
    if sr_char == "ren":
        return {
            "head_rot_z": math.pi,
            "head_scale": 1.0,
            "hair_rot_z": math.pi,
            "hair_scale": 0.90,
            "hair_offset": (0.0, -0.04, 0.72),
        }
    return {
        "head_rot_z": math.pi,
        "head_scale": 1.0,
        "hair_rot_z": math.pi * 0.5,
        "hair_scale": 0.74,
        "hair_offset": (0.06, 0.08, 0.34),
    }


def head_material_ep02_decal(name, faces_dir, skin_col, default_expr="tired_calm", uv_layer_name=None):
    """Porcelain skin + 2D expression decal + Mix Color blink decal (CONSTANT keyframe target: ep02_blink_fac)."""
    mat, nt, bsdf = _principled(name, 0.48, 0.26)
    for sock, val in (
        ("Subsurface Weight", 0.08),
        ("Subsurface Scale", 0.04),
        ("Subsurface Radius", (0.85, 0.38, 0.26)),
    ):
        try:
            bsdf.inputs[sock].default_value = val
        except Exception:
            pass
    c = lin(skin_col)

    if uv_layer_name:
        uv_node = nt.nodes.new("ShaderNodeUVMap")
        uv_node.uv_map = uv_layer_name
        uv_out = uv_node.outputs["UV"]
    else:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        uv_out = tc.outputs["UV"]

    def _rgba_mix(a_sock_or_val, b_col_sock, fac_sock, label):
        mx = nt.nodes.new("ShaderNodeMix")
        mx.name = label
        mx.data_type = "RGBA"
        mx.blend_type = "MIX"
        if isinstance(a_sock_or_val, tuple):
            mx.inputs[6].default_value = a_sock_or_val
        else:
            nt.links.new(a_sock_or_val, mx.inputs[6])
        nt.links.new(b_col_sock, mx.inputs[7])
        nt.links.new(fac_sock, mx.inputs[0])
        return mx

    expr_p = os.path.join(faces_dir, f"{default_expr}.png")
    if not os.path.isfile(expr_p):
        expr_p = os.path.join(faces_dir, "neutral.png")
    blink_p = os.path.join(faces_dir, "blink.png")
    if not os.path.isfile(blink_p):
        blink_p = expr_p

    expr_tex = _tex_node(nt, expr_p, "Cubic")
    expr_tex.name = "ep02_expr_tex"
    expr_tex.extension = "CLIP"
    nt.links.new(uv_out, expr_tex.inputs["Vector"])

    blink_tex = _tex_node(nt, blink_p, "Cubic")
    blink_tex.name = "ep02_blink_tex"
    blink_tex.extension = "CLIP"
    nt.links.new(uv_out, blink_tex.inputs["Vector"])

    # Fac node animated with CONSTANT interpolation (0.0 = expression, 1.0 = closed blink)
    bl_fac = nt.nodes.new("ShaderNodeValue")
    bl_fac.name = "ep02_blink_fac"
    bl_fac.outputs[0].default_value = 0.0

    # Mix Color node blending active expression decal -> blink decal
    mx_col = _rgba_mix(expr_tex.outputs["Color"], blink_tex.outputs["Color"], bl_fac.outputs[0], "ep02_blink_mix")
    mx_alpha = nt.nodes.new("ShaderNodeMix")
    mx_alpha.name = "ep02_blink_alpha_mix"
    mx_alpha.data_type = "FLOAT"
    nt.links.new(bl_fac.outputs[0], mx_alpha.inputs[0])
    nt.links.new(expr_tex.outputs["Alpha"], mx_alpha.inputs[2])
    nt.links.new(blink_tex.outputs["Alpha"], mx_alpha.inputs[3])

    # Composite active decal over porcelain skin color
    mx_skin = _rgba_mix((c[0], c[1], c[2], 1.0), mx_col.outputs[2], mx_alpha.outputs[0], "ep02_skin_mix")
    nt.links.new(mx_skin.outputs[2], bsdf.inputs["Base Color"])
    return mat


def _project_ep02_front_uv(head_mesh, head_joint, uv_name="ep02_face_uv", span=1.12, z_center=0.50):
    """Add a clean front-facing planar UV layer in head_joint coordinates so 2D anime decals align on Hana's GLB head."""
    bpy.context.view_layer.update()
    me = head_mesh.data
    uv_layer = me.uv_layers.get(uv_name) or me.uv_layers.new(name=uv_name)
    m_to_j = head_joint.matrix_world.inverted() @ head_mesh.matrix_world
    n_to_j = m_to_j.to_3x3().normalized()
    for poly in me.polygons:
        nj = (n_to_j @ poly.normal).normalized()
        cj = m_to_j @ poly.center
        is_front = (nj.y > 0.20) and (cj.y > 0.12)
        for li in poly.loop_indices:
            if not is_front:
                uv_layer.data[li].uv = (0.01, 0.01)
                continue
            vj = m_to_j @ me.vertices[me.loops[li].vertex_index].co
            u = 0.5 - (vj.x / span)
            v = 0.5 + ((vj.z - z_center) / span)
            uv_layer.data[li].uv = (u, v)


def _import_sr_glb_head_and_hair(name, sr_char, assets_root, head_joint, head_col, col, sr_faces_dir, sr_face_source):
    """Import <sr_char>_head.glb (with facial Armature) and <sr_char>_hair.glb into the character rig."""
    head_glb = os.path.join(assets_root, f"{sr_char}_head.glb")
    hair_glb = os.path.join(assets_root, f"{sr_char}_hair.glb")
    if not (os.path.isfile(head_glb) and os.path.getsize(head_glb) > 1024):
        return None

    cfg = _sr_glb_alignment(sr_char)
    h_objs = _import_glb_into_collection(head_glb, col)
    h_meshes = [o for o in h_objs if o.type == "MESH"]
    h_arms = [o for o in h_objs if o.type == "ARMATURE"]
    if not h_meshes:
        return None

    head_mesh = max(h_meshes, key=lambda o: len(o.data.vertices))
    head_root = h_arms[0] if h_arms else head_mesh

    # Compute local bounding box Z center so head centers cleanly at R6 Head height (0, 0, 0.5)
    bpy.context.view_layer.update()
    bb_world = [head_mesh.matrix_world @ Vector(c) for c in head_mesh.bound_box]
    bb_center = sum(bb_world, Vector((0.0, 0.0, 0.0))) / 8.0

    h_anchor = _empty(f"{name}_glb_head_anchor", col, 0.2)
    h_anchor.parent = head_joint
    h_anchor.location = Vector((0.0, 0.0, 0.5))
    h_anchor.rotation_euler = (0.0, 0.0, cfg["head_rot_z"])
    sc = cfg["head_scale"]
    h_anchor.scale = (sc, sc, sc)

    for o in h_objs:
        if o.parent is None:
            o.parent = h_anchor
            o.location = o.location - bb_center

    ep02_mode = os.environ.get("EP02_MODE", "0").strip().lower() in ("1", "true", "yes", "on")
    ep02_faces_dir = os.path.join(assets_root, "faces_ep02", sr_char)

    # Materials: ep02 uses clean 2D decal expressions + Mix Color blink; ep01 stays untouched
    _ren_tired_face = os.path.join(assets_root, "ren_face_tired_116423348407797.png")
    if ep02_mode and os.path.isdir(ep02_faces_dir):
        if sr_char == "hana":
            # Keep Hana's full smooth porcelain head shell (no recessed eye-socket notch shadow)
            # and apply 2D anime expression + Mix Color blink decal on a smooth front curved cap.
            hskin = _make_simple_sr_mat(f"{name}_head_skin_clean", "#F6D9CC", rough=0.48, sss=0.08, spec=0.26)
            head_mesh.data.materials.clear()
            head_mesh.data.materials.append(hskin)
            for p in head_mesh.data.polygons:
                p.material_index = 0
            # Build clean smooth rounded-front porcelain decal cap matching head_mesh front silhouette
            bpy.context.view_layer.update()
            import bmesh as _bm
            _dme = bpy.data.meshes.new(f"{name}_ep02_face_cap")
            _b = _bm.new()
            _cols, _rows = 20, 16
            _w, _h = 1.06, 1.06
            _verts = []
            for _ri in range(_rows + 1):
                _v = _ri / _rows
                _z = 0.50 + (_v - 0.5) * _h
                _row_v = []
                for _ci in range(_cols + 1):
                    _u = _ci / _cols
                    _x = (0.5 - _u) * _w
                    # Gently wrap around front (+Y) of head cylinder right past the socket edge
                    _curve = math.sqrt(max(0.0, 1.0 - (min(0.95, abs(_x) / 0.62)) ** 2))
                    _y = 0.14 + 0.495 * _curve
                    _row_v.append(_b.verts.new((_x, _y, _z)))
                _verts.append(_row_v)
            _uv_l = _b.loops.layers.uv.new("ep02_face_uv")
            for _ri in range(_rows):
                for _ci in range(_cols):
                    _f = _b.faces.new((
                        _verts[_ri][_ci],
                        _verts[_ri][_ci + 1],
                        _verts[_ri + 1][_ci + 1],
                        _verts[_ri + 1][_ci],
                    ))
                    _f.smooth = True
                    _uvs = (
                        (_ci / _cols, _ri / _rows),
                        ((_ci + 1) / _cols, _ri / _rows),
                        ((_ci + 1) / _cols, (_ri + 1) / _rows),
                        (_ci / _cols, (_ri + 1) / _rows),
                    )
                    for _lp, _uvc in zip(_f.loops, _uvs):
                        _lp[_uv_l].uv = _uvc
            _b.to_mesh(_dme)
            _b.free()
            hmat = head_material_ep02_decal(
                f"{name}_head", ep02_faces_dir, head_col,
                default_expr="neutral", uv_layer_name="ep02_face_uv",
            )
            _dme.materials.append(hmat)
            _cap_ob = bpy.data.objects.new(f"{name}_ep02_face_cap", _dme)
            col.objects.link(_cap_ob)
            _cap_ob.parent = head_joint
            _cap_ob.visible_shadow = False
            head_mesh = _cap_ob
            h_meshes.append(_cap_ob)
        else:
            hmat = head_material_ep02_decal(
                f"{name}_head", ep02_faces_dir, head_col,
                default_expr="tired_calm", uv_layer_name=None,
            )
            head_mesh.data.materials.clear()
            head_mesh.data.materials.append(hmat)
    elif sr_char == "hana" and len(head_mesh.vertex_groups) > 4:
        _assign_vg_materials_hana_head(head_mesh, f"{name}_glb_head", head_col)
    elif sr_char == "ren" and os.path.isfile(_ren_tired_face):
        hmat = head_material(f"{name}_head", _ren_tired_face, head_col, shiro=True, sat_boost=1.0)
        head_mesh.data.materials.clear()
        head_mesh.data.materials.append(hmat)
    elif sr_face_source != "soovwrld" and sr_faces_dir and os.path.isdir(sr_faces_dir):
        hmat = head_material_layered(f"{name}_head", sr_faces_dir, head_col)
        head_mesh.data.materials.clear()
        head_mesh.data.materials.append(hmat)
    else:
        hmat = _make_simple_sr_mat(f"{name}_head_skin", "#F6D9CC", rough=0.48, sss=0.08, spec=0.26)
        head_mesh.data.materials.clear()
        head_mesh.data.materials.append(hmat)

    for o in h_meshes:
        try:
            for p in o.data.polygons:
                p.use_smooth = True
        except Exception:
            pass
        o.visible_shadow = True

    hair_objs = []
    if os.path.isfile(hair_glb) and os.path.getsize(hair_glb) > 1024:
        hair_objs = _import_glb_into_collection(hair_glb, col)
        hr_anchor = _empty(f"{name}_glb_hair_anchor", col, 0.2)
        hr_anchor.parent = head_joint
        hr_anchor.location = Vector(cfg["hair_offset"])
        hr_anchor.rotation_euler = (0.0, 0.0, cfg["hair_rot_z"])
        hs = cfg["hair_scale"]
        hr_anchor.scale = (hs, hs, hs)
        for ho in hair_objs:
            if ho.parent is None:
                ho.parent = hr_anchor
            if ho.type == "MESH":
                ho.visible_shadow = True
                try:
                    for p in ho.data.polygons:
                        p.use_smooth = True
                except Exception:
                    pass

    return {
        "head_mesh": head_mesh,
        "head_meshes": h_meshes,
        "face_armature": h_arms[0] if h_arms else None,
        "hair_objs": hair_objs,
        "shape_keys": [k.name for o in h_meshes if o.data.shape_keys for k in o.data.shape_keys.key_blocks],
    }


def import_avatar(avatar_dir, name=None, shiro_style=None, school_romance=None, face_source=None):
    data = json.load(open(os.path.join(avatar_dir, "avatar.json")))
    av_name = str(data.get("name") or name or "")
    name = name or av_name
    is_sr = bool(school_romance) or bool(data.get("school_romance")) or av_name.startswith("sr_")
    sr_face_source = str(face_source or os.environ.get("FACE_SOURCE", "svg")).strip().lower()
    use_sr_glb = is_sr and (os.environ.get("SR_USE_GLB", "1").strip().lower() not in ("0", "false", "no", "off"))
    shiro = False if is_sr else _shiro_enabled(shiro_style)
    sat_boost = float(os.environ.get("SHIRO_SAT_BOOST", "1.08" if (shiro and os.environ.get("SHIRO_ACT", "1") == "1") else "1.0"))

    if not is_sr:
        # Enforce RULES.md hygiene for yellow_umbrella avatars
        try:
            import sys as _sys
            _root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if _root_dir not in _sys.path:
                _sys.path.insert(0, _root_dir)
            import roblox_assets as _ra
            data, _rnotes = _ra.validate_rules_and_assets(data, av_name, use_2d_face=True)
            for _rn in _rnotes:
                print(f"[RULES:{name}] {_rn}", flush=True)
        except Exception:
            pass

    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)

    root = _empty(name + "_root", col, 1.0)          # at the feet
    parts, joints = {}, {}
    body_mats = {}
    _root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _assets_root = os.path.join(_root_dir, "assets")
    _sr_char = str(data.get("sr_char") or av_name.replace("sr_", "")) if is_sr else ""
    _sr_faces_dir = os.path.join(_assets_root, "faces_school_romance", _sr_char) if is_sr else None
    glb_info = None

    def body_mat_for(tex):
        if tex not in body_mats:          # R6: one atlas (body.png); R15: one texture per limb (limb_*.png)
            rp = os.path.join(avatar_dir, "body_rough.png") if ((shiro or is_sr) and tex == "body.png") else None
            if is_sr:
                body_mats[tex] = body_material_sr("%s_%s" % (name, tex[:-4]), os.path.join(avatar_dir, tex), rough_path=rp)
            else:
                body_mats[tex] = body_material("%s_%s" % (name, tex[:-4]), os.path.join(avatar_dir, tex),
                                               shiro=shiro, sat_boost=sat_boost, rough_path=rp)
        return body_mats[tex]

    # Torso first, then everything hanging off it
    order = sorted(data["parts"], key=lambda k: data["parts"][k]["parent"] is not None)
    for pname in order:
        p = data["parts"][pname]
        if use_sr_glb and pname == "Head":
            joint = _empty("%s_%s_joint" % (name, pname), col)
            joint.parent = parts[p["parent"]]
            joint.location = conv(p["pivot"])
            glb_info = _import_sr_glb_head_and_hair(
                name, _sr_char, _assets_root, joint, p["color"], col, _sr_faces_dir, sr_face_source
            )
            if glb_info is not None:
                parts[pname], joints[pname] = glb_info["head_mesh"], joint
                print(
                    f"[SR_GLB:{name}] loaded {glb_info['head_mesh'].name} "
                    f"(armature={glb_info['face_armature'].name if glb_info['face_armature'] else None}, "
                    f"hair_objs={len(glb_info['hair_objs'])}, shape_keys={len(glb_info['shape_keys'])})",
                    flush=True,
                )
                continue
        if p["texture"] == "body.png" or p["texture"].startswith("limb_"):
            mat = body_mat_for(p["texture"])
        else:
            head_col = p["color"]
            if is_sr and sr_face_source != "soovwrld":
                mat = head_material_layered(name + "_head", _sr_faces_dir, head_col)
            else:
                _anime_neutral = os.path.join(_assets_root, "anime_faces", "neutral.png")
                _av_base = os.path.basename(os.path.normpath(avatar_dir))
                if (_av_base in ("hero_bucket_yu", "maya", "father") or (is_sr and sr_face_source == "soovwrld")) and os.path.isfile(_anime_neutral):
                    _face_p = _anime_neutral
                else:
                    _cand = os.path.join(avatar_dir, p["texture"])
                    _norm_cand = os.path.normpath(_cand).replace("\\", "/")
                    if "/clips/" in _norm_cand and os.path.isfile(_anime_neutral):
                        _face_p = _anime_neutral
                    else:
                        _face_p = _cand
                mat = head_material(name + "_head", _face_p, head_col,
                                    shiro=(shiro or is_sr), sat_boost=sat_boost)
        joint = _empty("%s_%s_joint" % (name, pname), col)
        ob = make_mesh("%s_%s" % (name, pname), p, mat, col)
        if is_sr and pname in ("Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg"):
            _add_r6_bevel_and_weighted_normal(ob, width=0.026, segments=3)
        elif shiro and pname in ("Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg"):
            _add_r6_bevel_and_weighted_normal(ob, width=0.02, segments=2)
        if p["parent"] is None:
            joint.parent = root
            joint.location = conv(p["center"]) + Vector((0, 0, 3.0))   # torso centre is 3 studs above the feet
            ob.parent = joint
        else:
            joint.parent = parts[p["parent"]]
            joint.location = conv(p["pivot"])
            ob.parent = joint
            ob.location = conv(p["center"]) - conv(p["pivot"])
        parts[pname], joints[pname] = ob, joint

    for a in data.get("accessories") or []:
        if glb_info is not None and a.get("id") == "hana_clip":
            continue
        tex = os.path.join(avatar_dir, a["texture"]) if a["texture"] else None
        if is_sr:
            mat = accessory_material_sr("%s_acc_%s" % (name, a["id"]), tex, a["tint"])
        else:
            mat = accessory_material("%s_acc_%s" % (name, a["id"]), tex, a["tint"],
                                     shiro=shiro, sat_boost=sat_boost)
        ob = make_mesh("%s_%s" % (name, a["name"]), a, mat, col)
        if is_sr and ob.type == "MESH":
            import bmesh as _bm_acc
            _bm = _bm_acc.new()
            _bm.from_mesh(ob.data)
            _bm_acc.ops.recalc_face_normals(_bm, faces=_bm.faces)
            _bm.to_mesh(ob.data)
            _bm.free()
        ob.parent = parts[a["part"]]

    if is_sr and glb_info is None and data.get("curve_hair") and "Head" in parts:
        _build_curve_hair(name, data["curve_hair"], parts["Head"], col)

    return dict(root=root, joints=joints, parts=parts, collection=col, height=data.get("height", 1.0),
                type=data.get("rig", "R6"), root_part=data.get("root_part", "Torso"), data=data,
                sr_faces_dir=_sr_faces_dir, school_romance=is_sr, face_source=sr_face_source,
                glb_face_armature=(glb_info["face_armature"] if glb_info else None),
                glb_head_meshes=(glb_info["head_meshes"] if glb_info else []),
                glb_shape_keys=(glb_info["shape_keys"] if glb_info else []))


