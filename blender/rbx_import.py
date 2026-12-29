"""Blender side: build a posable R6 avatar from assets/avatars/<name>/avatar.json.

Roblox space (x right, y up, -z forward, studs) -> Blender (x, -z, y). 1 stud = 1 unit.
The avatar faces Blender +Y.

Returned rig: dict with 'root' (empty at the feet) and 'joints' {part name: empty}.
Rotate a joint empty to pose that limb (R6 parts are rigid, exactly like in Roblox).
"""
import json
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
    """Add crisp edge bevel (0.015-0.025) + Weighted Normal to R6 body blocks so rim light catches edges cleanly."""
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


def import_avatar(avatar_dir, name=None, shiro_style=None):
    data = json.load(open(os.path.join(avatar_dir, "avatar.json")))
    av_name = str(data.get("name") or name or "")
    name = name or av_name
    shiro = _shiro_enabled(shiro_style)
    sat_boost = float(os.environ.get("SHIRO_SAT_BOOST", "1.08" if (shiro and os.environ.get("SHIRO_ACT", "1") == "1") else "1.0"))

    # Enforce RULES.md hygiene (strip Maya 3D brow 78302897503742 over 2D face; Hero hat/hair collision)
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
            rp = os.path.join(avatar_dir, "body_rough.png") if (shiro and tex == "body.png") else None
            body_mats[tex] = body_material("%s_%s" % (name, tex[:-4]), os.path.join(avatar_dir, tex),
                                           shiro=shiro, sat_boost=sat_boost, rough_path=rp)
        return body_mats[tex]

    # Torso first, then everything hanging off it
    order = sorted(data["parts"], key=lambda k: data["parts"][k]["parent"] is not None)
    for pname in order:
        p = data["parts"][pname]
        if p["texture"] == "body.png" or p["texture"].startswith("limb_"):
            mat = body_mat_for(p["texture"])
        else:
            head_col = p["color"]
            _root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            _anime_neutral = os.path.join(_root_dir, "assets", "anime_faces", "neutral.png")
            _av_base = os.path.basename(os.path.normpath(avatar_dir))
            if (_av_base in ("hero_bucket_yu", "maya", "father")) and os.path.isfile(_anime_neutral):
                _face_p = _anime_neutral
            else:
                _cand = os.path.join(avatar_dir, p["texture"])
                _norm_cand = os.path.normpath(_cand).replace("\\", "/")
                if "/clips/" in _norm_cand and os.path.isfile(_anime_neutral):
                    _face_p = _anime_neutral
                else:
                    _face_p = _cand
            mat = head_material(name + "_head", _face_p, head_col,
                                shiro=shiro, sat_boost=sat_boost)
        joint = _empty("%s_%s_joint" % (name, pname), col)
        ob = make_mesh("%s_%s" % (name, pname), p, mat, col)
        if shiro and pname in ("Torso", "Left Arm", "Right Arm", "Left Leg", "Right Leg"):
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

    for a in data["accessories"]:
        tex = os.path.join(avatar_dir, a["texture"]) if a["texture"] else None
        mat = accessory_material("%s_acc_%s" % (name, a["id"]), tex, a["tint"],
                                 shiro=shiro, sat_boost=sat_boost)
        ob = make_mesh("%s_%s" % (name, a["name"]), a, mat, col)
        ob.parent = parts[a["part"]]

    return dict(root=root, joints=joints, parts=parts, collection=col, height=data.get("height", 1.0),
                type=data.get("rig", "R6"), root_part=data.get("root_part", "Torso"), data=data)

