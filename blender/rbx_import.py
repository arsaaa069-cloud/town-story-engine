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


def import_avatar(avatar_dir, name=None, shiro_style=None, school_romance=None, face_source=None):
    data = json.load(open(os.path.join(avatar_dir, "avatar.json")))
    av_name = str(data.get("name") or name or "")
    name = name or av_name
    is_sr = bool(school_romance) or bool(data.get("school_romance")) or av_name.startswith("sr_")
    sr_face_source = str(face_source or os.environ.get("FACE_SOURCE", "svg")).strip().lower()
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
    _sr_faces_dir = None
    for pname in order:
        p = data["parts"][pname]
        if p["texture"] == "body.png" or p["texture"].startswith("limb_"):
            mat = body_mat_for(p["texture"])
        else:
            head_col = p["color"]
            _root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if is_sr and sr_face_source != "soovwrld":
                _sr_char = str(data.get("sr_char") or av_name.replace("sr_", ""))
                _sr_faces_dir = os.path.join(_root_dir, "assets", "faces_school_romance", _sr_char)
                mat = head_material_layered(name + "_head", _sr_faces_dir, head_col)
            else:
                _anime_neutral = os.path.join(_root_dir, "assets", "anime_faces", "neutral.png")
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
        tex = os.path.join(avatar_dir, a["texture"]) if a["texture"] else None
        if is_sr:
            mat = accessory_material_sr("%s_acc_%s" % (name, a["id"]), tex, a["tint"])
        else:
            mat = accessory_material("%s_acc_%s" % (name, a["id"]), tex, a["tint"],
                                     shiro=shiro, sat_boost=sat_boost)
        ob = make_mesh("%s_%s" % (name, a["name"]), a, mat, col)
        ob.parent = parts[a["part"]]

    if is_sr and data.get("curve_hair") and "Head" in parts:
        _build_curve_hair(name, data["curve_hair"], parts["Head"], col)

    return dict(root=root, joints=joints, parts=parts, collection=col, height=data.get("height", 1.0),
                type=data.get("rig", "R6"), root_part=data.get("root_part", "Torso"), data=data,
                sr_faces_dir=_sr_faces_dir, school_romance=is_sr, face_source=sr_face_source)


