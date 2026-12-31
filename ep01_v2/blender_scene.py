"""EP01 'Food on a Rope' — Blender 4.2 (BLENDER_EEVEE_NEXT) Scene Builder & Gate Renderer.

Run ONLY inside Google Colab (GPU T4, headless via xvfb-run / EGL):
    blender -b --python ep01_v2/blender_scene.py -- --gate 1
    blender -b --python ep01_v2/blender_scene.py -- --gate 2
    blender -b --python ep01_v2/blender_scene.py -- --gate 3
    blender -b --python ep01_v2/blender_scene.py -- --gate 4 [--only-segs S03,S07]

Strict Blender 4.2 API guarantees:
  - Engine: 'BLENDER_EEVEE_NEXT' (never 'BLENDER_EEVEE')
  - ZERO eevee.use_bloom (uses CompositorNodeGlare, glare_type='FOG_GLOW')
  - ZERO material.blend_method / material.shadow_method (Principled BSDF Alpha + obj.visible_shadow = False)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

import bpy
from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ep01_v2 import config


# ---------------------------------------------------------------------------
# Blender 4.2 EEVEE Next setup + Compositor FOG_GLOW
# ---------------------------------------------------------------------------
def setup_render_42(samples: int = config.SAMPLES, res: tuple[int, int] = (config.RES_X, config.RES_Y)) -> None:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = int(res[0])
    scene.render.resolution_y = int(res[1])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(config.FPS)
    scene.render.fps_base = 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_motion_blur = False

    # Color management: AgX (Medium High Contrast)
    scene.view_settings.view_transform = config.VIEW_TRANSFORM
    try:
        scene.view_settings.look = config.VIEW_LOOK
    except Exception:
        pass
    scene.view_settings.exposure = 0.15
    scene.view_settings.gamma = 1.0

    # EEVEE Next settings (NO use_bloom in 4.2!)
    ee = scene.eevee
    ee.taa_render_samples = int(samples)
    ee.taa_samples = min(16, int(samples))
    if hasattr(ee, "use_raytracing"):
        ee.use_raytracing = True
    if hasattr(ee, "use_shadows"):
        ee.use_shadows = True

    # Compositor FOG_GLOW (replaces removed eevee.use_bloom)
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = config.GLARE_TYPE
    glare.quality = "HIGH"
    glare.threshold = config.GLARE_THRESHOLD
    glare.mix = config.GLARE_MIX
    glare.size = config.GLARE_SIZE
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _new_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def _link_only(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


# ---------------------------------------------------------------------------
# Materials (strict Blender 4.2 — NO blend_method / shadow_method)
# ---------------------------------------------------------------------------
def make_bsdf_mat(
    name: str,
    color: tuple[float, float, float, float] = (0.8, 0.8, 0.8, 1.0),
    roughness: float = 0.55,
    metallic: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    image_path: Path | None = None,
    use_alpha_socket: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if image_path is not None and image_path.is_file():
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(image_path), check_existing=True)
        tex.extension = "CLIP" if use_alpha_socket else "REPEAT"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha_socket and "Alpha" in bsdf.inputs:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# GLB importer + bounding box utilities
# ---------------------------------------------------------------------------
def import_glb(path: str | Path, col: bpy.types.Collection, tag: str = "") -> list[bpy.types.Object]:
    p = Path(path)
    if not p.is_file():
        print(f"[WARN] Missing GLB: {p}")
        return []
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(p))
    new_objs = [o for o in bpy.data.objects if o not in before]
    for o in new_objs:
        if tag:
            o.name = f"{tag}_{o.name}"
        _link_only(o, col)
    return new_objs


def world_bbox(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def ground_objects_to_z(objs: list[bpy.types.Object], floor_z: float = 0.0) -> float:
    """Shift top-level objects so the combined mesh minimum Z sits strictly on floor_z."""
    mn, mx = world_bbox(objs)
    dz = floor_z - mn.z
    tops = [o for o in objs if o.parent is None or o.parent not in objs]
    for o in tops:
        o.location.z += dz
    bpy.context.view_layer.update()
    return mx.z - mn.z


# ---------------------------------------------------------------------------
# Beveled R6 character rig + rigid Head-bone hair lock + curved FacePlate
# ---------------------------------------------------------------------------
def _make_beveled_box(
    name: str,
    size: tuple[float, float, float],
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    bevel: float = 0.02,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 3
    mod.limit_method = "ANGLE"
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    _link_only(obj, col)
    return obj


def _make_faceplate(
    name: str,
    head_w: float,
    head_h: float,
    head_d: float,
    image_path: Path | None,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Thin curved plate with clean square UV flush on the front of the R6 head.

    Uses Principled BSDF Alpha + obj.visible_shadow = False (strictly Blender 4.2).
    """
    segs = 8
    verts = []
    faces = []
    uvs = []
    w = head_w * 0.96
    h = head_h * 0.96
    # Curve gently around the front face (-Y forward)
    front_y = -(head_d * 0.5) - config.FACEPLATE_OFFSET_M
    for iy in range(2):
        v = iy
        z = (iy - 0.5) * h
        for ix in range(segs + 1):
            u = ix / segs
            x = (u - 0.5) * w
            bulge = math.cos((u - 0.5) * math.pi) * 0.008
            verts.append((x, front_y - bulge, z))
            uvs.append((u, v))
    for ix in range(segs):
        a = ix
        b = ix + 1
        c = segs + 1 + ix + 1
        d = segs + 1 + ix
        faces.append((a, b, c, d))

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            uv_layer.data[li].uv = uvs[mesh.loops[li].vertex_index]
        poly.use_smooth = True
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.visible_shadow = False  # Blender 4.2 replacement for shadow_method='NONE'
    mat = make_bsdf_mat(
        name + "_mat",
        color=(1, 1, 1, 1),
        roughness=0.82,
        image_path=image_path,
        use_alpha_socket=True,
    )
    obj.data.materials.append(mat)
    _link_only(obj, col)
    return obj


def _lock_hair_to_head_bone(
    hair_objs: list[bpy.types.Object],
    arm_obj: bpy.types.Object,
    head_mesh: bpy.types.Object,
    char_key: str,
) -> list[bpy.types.Object]:
    """Rigid hair lock strictly per spec:
    1) Remove all ARMATURE modifiers, constraints, and animation_data.
    2) Position relative to head bounding box + HAIR_OFFSET_X/Y/Z + HAIR_SCALE.
    3) transform_apply(location=False, rotation=True, scale=True).
    4) Parent to Head bone (parent_type='BONE', parent_bone='Head') preserving world matrix.
    """
    meshes = [o for o in hair_objs if o.type == "MESH"]
    if not meshes:
        return []

    # Step 1: Strip rigging/animation completely
    for o in hair_objs:
        o.animation_data_clear()
        for con in list(o.constraints):
            o.constraints.remove(con)
        for mod in list(o.modifiers):
            if mod.type == "ARMATURE":
                o.modifiers.remove(mod)
        if o.parent is not None and o.parent.type == "ARMATURE":
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw

    # Compute head bbox
    bpy.context.view_layer.update()
    h_mn, h_mx = world_bbox([head_mesh])
    h_center = (h_mn + h_mx) * 0.5
    h_size = h_mx - h_mn

    # Apply manual tuning offsets & scale
    tune = config.HAIR_TUNING.get(char_key, {"offset_x": 0.0, "offset_y": 0.0, "offset_z": 0.0, "scale": 1.0})
    f_mn, f_mx = world_bbox(meshes)
    f_size = f_mx - f_mn
    fit_ratio = (h_size.x * 1.48) / max(1e-4, f_size.x)
    sc = fit_ratio * float(tune["scale"])

    for m in meshes:
        m.scale = (m.scale.x * sc, m.scale.y * sc, m.scale.z * sc)
    bpy.context.view_layer.update()

    # Re-center hair slightly above head top so bangs stay clear of eyes (rule #3)
    s_mn, s_mx = world_bbox(meshes)
    s_center = (s_mn + s_mx) * 0.5
    delta = Vector((
        h_center.x - s_center.x + float(tune["offset_x"]),
        h_center.y - s_center.y + 0.025 + float(tune["offset_y"]),
        (h_mx.z + h_size.z * 0.14) - s_mx.z + float(tune["offset_z"]),
    ))
    for m in meshes:
        m.location += delta
    bpy.context.view_layer.update()

    # Step 3: Apply rotation & scale (location=False)
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Step 4: Parent rigidly to Head bone preserving world transform
    # In Blender, parent_type='BONE' places child origin at bone TAIL along bone-local +Y.
    for m in meshes:
        bpy.context.view_layer.update()
        mw = m.matrix_world.copy()
        m.parent = arm_obj
        m.parent_type = "BONE"
        m.parent_bone = "Head"
        pose_bone = arm_obj.pose.bones["Head"]
        bone_tail_world = arm_obj.matrix_world @ pose_bone.matrix @ Matrix.Translation((0.0, pose_bone.length, 0.0))
        m.matrix_parent_inverse = bone_tail_world.inverted()
        m.matrix_world = mw
    bpy.context.view_layer.update()
    return meshes


def build_r6_character(
    char_key: str,
    target_height_m: float,
    hair_glb: Path | None,
    apron_glb: Path | None,
    col: bpy.types.Collection,
) -> dict[str, Any]:
    """Build beveled R6 rig normalized to ~1.45-1.55m with Head/Hand bones, hair lock & FacePlate."""
    s = target_height_m / 1.50  # base template = 1.50m
    leg_h, torso_h, head_h = 0.58 * s, 0.58 * s, 0.34 * s
    torso_w, torso_d = 0.52 * s, 0.26 * s
    arm_w, leg_w = 0.24 * s, 0.25 * s
    head_w, head_d = 0.36 * s, 0.34 * s

    # Armature with exact bone names used by rigid parenting & props
    arm_data = bpy.data.armatures.new(f"{char_key}_arm_data")
    arm = bpy.data.objects.new(f"{char_key}_rig", arm_data)
    _link_only(arm, col)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def _bone(nm: str, h_pt: tuple[float, float, float], t_pt: tuple[float, float, float], parent_nm: str | None = None):
        b = eb.new(nm)
        b.head = h_pt
        b.tail = t_pt
        if parent_nm:
            b.parent = eb[parent_nm]
        return b

    hips_z = leg_h
    sh_z = leg_h + torso_h
    _bone("Root", (0, 0, 0), (0, 0, 0.15 * s))
    _bone("Torso", (0, 0, hips_z), (0, 0, sh_z), "Root")
    _bone("Head", (0, 0, sh_z), (0, 0, sh_z + head_h), "Torso")
    _bone("LeftArm", (-(torso_w * 0.5 + arm_w * 0.5), 0, sh_z), (-(torso_w * 0.5 + arm_w * 0.5), 0, hips_z), "Torso")
    _bone("RightArm", ((torso_w * 0.5 + arm_w * 0.5), 0, sh_z), ((torso_w * 0.5 + arm_w * 0.5), 0, hips_z), "Torso")
    _bone("LeftHand", (-(torso_w * 0.5 + arm_w * 0.5), 0, hips_z), (-(torso_w * 0.5 + arm_w * 0.5), -0.06 * s, hips_z - 0.08 * s), "LeftArm")
    _bone("RightHand", ((torso_w * 0.5 + arm_w * 0.5), 0, hips_z), ((torso_w * 0.5 + arm_w * 0.5), -0.06 * s, hips_z - 0.08 * s), "RightArm")
    _bone("LeftLeg", (-leg_w * 0.5, 0, hips_z), (-leg_w * 0.5, 0, 0.0), "Root")
    _bone("RightLeg", (leg_w * 0.5, 0, hips_z), (leg_w * 0.5, 0, 0.0), "Root")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Materials (detailed cloth textures — NO plastic flat single-color torsos!)
    skin_rgba = (0.957, 0.839, 0.761, 1.0) if char_key == "hero" else (0.980, 0.878, 0.824, 1.0)
    skin_mat = make_bsdf_mat(f"{char_key}_skin", skin_rgba, roughness=0.62)
    cloth_tex = config.TEXTURES_DIR / ("hero_hoodie.png" if char_key == "hero" else "girl_outfit.png")
    torso_mat = make_bsdf_mat(
        f"{char_key}_torso",
        (0.15, 0.18, 0.25, 1.0) if char_key == "hero" else (0.90, 0.84, 0.78, 1.0),
        roughness=0.78,
        image_path=cloth_tex if cloth_tex.is_file() else None,
    )
    pants_mat = make_bsdf_mat(
        f"{char_key}_pants",
        (0.10, 0.11, 0.14, 1.0) if char_key == "hero" else (0.20, 0.22, 0.30, 1.0),
        roughness=0.82,
    )

    def _attach_to_bone(obj: bpy.types.Object, bone_name: str) -> None:
        bpy.context.view_layer.update()
        mw = obj.matrix_world.copy()
        obj.parent = arm
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        pb = arm.pose.bones[bone_name]
        # Blender places bone-parented children at bone TAIL along bone-local +Y
        bone_tail_world = arm.matrix_world @ pb.matrix @ Matrix.Translation((0.0, pb.length, 0.0))
        obj.matrix_parent_inverse = bone_tail_world.inverted()
        obj.matrix_world = mw
        bpy.context.view_layer.update()

    # Body parts
    torso = _make_beveled_box(f"{char_key}_Torso", (torso_w, torso_d, torso_h), torso_mat, col, bevel=0.022 * s)
    torso.location = (0, 0, hips_z + torso_h * 0.5)
    _attach_to_bone(torso, "Torso")

    head = _make_beveled_box(f"{char_key}_Head", (head_w, head_d, head_h), skin_mat, col, bevel=0.045 * s)
    head.location = (0, 0, sh_z + head_h * 0.5)
    _attach_to_bone(head, "Head")

    for side, bn in ((-1, "LeftArm"), (1, "RightArm")):
        arm_m = _make_beveled_box(f"{char_key}_{bn}", (arm_w, torso_d * 0.92, torso_h * 0.98), torso_mat, col, bevel=0.02 * s)
        arm_m.location = (side * (torso_w * 0.5 + arm_w * 0.5), 0, hips_z + torso_h * 0.5)
        _attach_to_bone(arm_m, bn)

    for side, bn in ((-1, "LeftLeg"), (1, "RightLeg")):
        leg_m = _make_beveled_box(f"{char_key}_{bn}", (leg_w * 0.96, torso_d * 0.94, leg_h), pants_mat, col, bevel=0.018 * s)
        leg_m.location = (side * leg_w * 0.5, 0, leg_h * 0.5)
        _attach_to_bone(leg_m, bn)

    # Curved FacePlate (clean square UV, offset=0.002, visible_shadow=False)
    default_face = config.FACES_DIR / char_key / "states" / "neutral.png"
    faceplate = _make_faceplate(
        f"{char_key}_FacePlate",
        head_w, head_h, head_d,
        default_face if default_face.is_file() else None,
        col,
    )
    faceplate.location = (0, 0, sh_z + head_h * 0.5)
    _attach_to_bone(faceplate, "Head")

    # 3D tear droplets parented to Head bone (hidden until tears=True)
    tear_mat = make_bsdf_mat(f"{char_key}_tear", (0.72, 0.88, 1.0, 0.82), roughness=0.08, alpha=0.82)
    tears_objs = []
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.014 * s, location=(side * 0.085 * s, -(head_d * 0.5 + 0.016 * s), sh_z + head_h * 0.36))
        td = bpy.context.active_object
        td.name = f"{char_key}_Tear_{'L' if side < 0 else 'R'}"
        td.scale = (0.85, 0.75, 1.35)
        td.visible_shadow = False
        td.data.materials.append(tear_mat)
        td.hide_render = True
        _link_only(td, col)
        _attach_to_bone(td, "Head")
        tears_objs.append(td)

    # Rigidly locked GLB hair
    hair_locked: list[bpy.types.Object] = []
    if hair_glb is not None and hair_glb.is_file():
        h_raw = import_glb(hair_glb, col, tag=f"{char_key}_hair")
        hair_locked = _lock_hair_to_head_bone(h_raw, arm, head, char_key)

    # Eye-level DoF focus target parented rigidly to Head bone
    eye_focus = bpy.data.objects.new(f"{char_key}_EyeFocus", None)
    eye_focus.empty_display_type = "PLAIN_AXES"
    eye_focus.empty_display_size = 0.08 * s
    eye_focus.location = (0.0, -(head_d * 0.5), sh_z + head_h * 0.56)
    _link_only(eye_focus, col)
    _attach_to_bone(eye_focus, "Head")

    # Cafe apron GLB for girl (rigidly attached to Torso + PROP_TUNING offsets)
    if apron_glb is not None and apron_glb.is_file():
        ap_raw = import_glb(apron_glb, col, tag=f"{char_key}_apron")
        ap_meshes = [o for o in ap_raw if o.type == "MESH"]
        if ap_meshes:
            ap_tune = config.PROP_TUNING["apron"]
            mn, mx = world_bbox(ap_meshes)
            sz = mx - mn
            ap_sc = ((torso_w * 1.15) / max(1e-4, sz.x)) * float(ap_tune["scale"])
            for m in ap_meshes:
                m.scale = (m.scale.x * ap_sc, m.scale.y * ap_sc, m.scale.z * ap_sc)
            bpy.context.view_layer.update()
            mn2, mx2 = world_bbox(ap_meshes)
            c2 = (mn2 + mx2) * 0.5
            for m in ap_meshes:
                m.location += Vector((
                    -c2.x + float(ap_tune["offset_x"]),
                    -(torso_d * 0.5 + 0.025 * s) - c2.y + float(ap_tune["offset_y"]),
                    (hips_z + torso_h * 0.42) - c2.z + float(ap_tune["offset_z"]),
                ))
                _attach_to_bone(m, "Torso")

    return {
        "key": char_key,
        "arm": arm,
        "head": head,
        "faceplate": faceplate,
        "eye_focus": eye_focus,
        "hair": hair_locked,
        "tears": tears_objs,
        "height_m": target_height_m,
        "attach_to_bone": _attach_to_bone,
    }


# ---------------------------------------------------------------------------
# Simple procedural props ONLY (rope, basket, cake fallback, noodle stack, etc.)
# ---------------------------------------------------------------------------
def build_procedural_props(
    col: bpy.types.Collection,
    manifest: dict[str, Any],
    location_key: str = "bedroom",
) -> dict[str, bpy.types.Object]:
    props: dict[str, bpy.types.Object] = {}
    assets = manifest.get("assets", {})

    if location_key == "bedroom":
        # 1) Rope + plastic basket around bento_box_clean.glb (bedroom window only)
        rope_mat = make_bsdf_mat("rope_mat", (0.64, 0.53, 0.36, 1.0), roughness=0.92)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=2.6, location=(0.0, 0.48, 2.35))
        rope = bpy.context.active_object
        rope.name = "prop_rope"
        rope.data.materials.append(rope_mat)
        _link_only(rope, col)
        props["rope"] = rope

        basket_mat = make_bsdf_mat("basket_mat", (0.78, 0.86, 0.94, 0.92), roughness=0.35, alpha=0.92)
        basket = _make_beveled_box("prop_plastic_basket", (0.34, 0.28, 0.16), basket_mat, col, bevel=0.02)
        basket.location = (0.0, 0.48, 1.08)
        props["rope_basket"] = basket

        # Digital clock + wall frames (rule #11: no empty walls)
        clk_mat = make_bsdf_mat("clock_mat", (0.08, 0.09, 0.12, 1.0), roughness=0.4, emission=(0.25, 0.85, 1.0, 1.0), emission_strength=1.8)
        clk = _make_beveled_box("prop_digital_clock", (0.22, 0.06, 0.09), clk_mat, col, bevel=0.008)
        clk.location = (-0.85, 0.85, 1.48)
        props["clock"] = clk

        frame_mat = make_bsdf_mat("wall_frame_mat", (0.24, 0.20, 0.16, 1.0), roughness=0.7)
        fr = _make_beveled_box("prop_wall_frame", (0.42, 0.03, 0.56), frame_mat, col, bevel=0.008)
        fr.location = (-1.15, 1.45, 1.62)
        props["wall_frames"] = fr

        # Rain streaks (bedroom window foreground atmosphere ONLY)
        rain_mat = make_bsdf_mat("rain_mat", (0.68, 0.82, 1.0, 0.45), roughness=0.1, emission=(0.55, 0.72, 1.0, 1.0), emission_strength=0.9, alpha=0.45)
        for i in range(18):
            x = -0.9 + (i % 6) * 0.36
            y = 0.65 + (i // 6) * 0.22
            z = 0.9 + (i % 5) * 0.28
            bpy.ops.mesh.primitive_cylinder_add(radius=0.003, depth=0.18, location=(x, y, z))
            drop = bpy.context.active_object
            drop.name = f"prop_rain_{i:02d}"
            drop.rotation_euler = (0.08, 0.05, 0.0)
            drop.visible_shadow = False
            drop.data.materials.append(rain_mat)
            _link_only(drop, col)
            if i == 0:
                props["rain"] = drop

    if location_key == "kitchen":
        # Stack of cheap instant noodle packs (kitchen counter only)
        pack_mat = make_bsdf_mat("noodle_pack_mat", (0.92, 0.36, 0.22, 1.0), roughness=0.45)
        for i in range(6):
            pk = _make_beveled_box(f"prop_noodle_pack_{i}", (0.16, 0.13, 0.045), pack_mat, col, bevel=0.008)
            pk.location = (0.66, 1.15, 0.88 + i * 0.046)
            pk.rotation_euler = (0, 0, math.radians((i % 3 - 1) * 6.0))
            if i == 0:
                props["noodle_stack"] = pk

    # Hand props: created hidden so they NEVER float between characters in Gate 1 / Gate 2
    cake_info = assets.get("cake", {})
    if cake_info.get("found") and Path(cake_info["path"]).is_file():
        c_objs = import_glb(cake_info["path"], col, tag="prop_cake")
        props["cake"] = c_objs[0] if c_objs else _make_cake_fallback(col)
    else:
        props["cake"] = _make_cake_fallback(col)
    props["cake"].hide_render = True
    for ch in props["cake"].children_recursive:
        ch.hide_render = True

    bag_mat = make_bsdf_mat("paper_bag_mat", (0.72, 0.56, 0.38, 1.0), roughness=0.90)
    bag = _make_beveled_box("prop_grocery_bag", (0.24, 0.16, 0.32), bag_mat, col, bevel=0.015)
    bag.location = (0.25, -0.35, 0.92)
    bag.hide_render = True
    props["grocery_bag"] = bag

    return props


def _make_cake_fallback(col: bpy.types.Collection) -> bpy.types.Object:
    box_mat = make_bsdf_mat("cake_box_mat", (0.98, 0.96, 0.94, 1.0), roughness=0.55)
    rib_mat = make_bsdf_mat("cake_ribbon_mat", (0.88, 0.24, 0.34, 1.0), roughness=0.35)
    box = _make_beveled_box("prop_cake_fallback_box", (0.26, 0.26, 0.16), box_mat, col, bevel=0.012)
    box.location = (0.0, -0.35, 0.96)
    rib1 = _make_beveled_box("prop_cake_ribbon_x", (0.27, 0.03, 0.17), rib_mat, col, bevel=0.004)
    rib1.location = (0, 0, 0)
    rib1.parent = box
    rib2 = _make_beveled_box("prop_cake_ribbon_y", (0.03, 0.27, 0.17), rib_mat, col, bevel=0.004)
    rib2.location = (0, 0, 0)
    rib2.parent = box
    return box


# ---------------------------------------------------------------------------
# Lighting: cool dark bg + one warm key side + Rim Light on hair (Rules #4 & #6)
# ---------------------------------------------------------------------------
def setup_lighting(col: bpy.types.Collection, key_side: str = "left", warm_kitchen: bool = False) -> None:
    world = bpy.data.worlds.new("ep01_world")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.04, 0.06, 0.12, 1.0) if not warm_kitchen else (0.09, 0.08, 0.11, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    sgn = -1.0 if key_side == "left" else 1.0
    # One warm Key Light from one side (Rule #4)
    kd = bpy.data.lights.new("KeyLight", type="AREA")
    kd.energy = 115.0 if warm_kitchen else 85.0
    kd.color = (1.0, 0.80, 0.56)
    kd.size = 1.4
    key = bpy.data.objects.new("KeyLight", kd)
    key.location = (sgn * 2.1, -1.5, 2.35)
    key.rotation_euler = (math.radians(52), 0.0, math.radians(-sgn * 42))
    _link_only(key, col)

    # Cool blue window / corridor fill (low power so contrast stays dramatic)
    cd = bpy.data.lights.new("CoolFill", type="AREA")
    cd.energy = 26.0
    cd.color = (0.42, 0.62, 1.0)
    cd.size = 2.6
    fill = bpy.data.objects.new("CoolFill", cd)
    fill.location = (-sgn * 2.4, 1.6, 2.1)
    fill.rotation_euler = (math.radians(65), 0.0, math.radians(sgn * 135))
    _link_only(fill, col)

    # Mandatory Rim Light on dark hair & shoulders (Rule #6)
    rd = bpy.data.lights.new("RimLight", type="SPOT")
    rd.energy = 140.0
    rd.color = (0.76, 0.88, 1.0)
    rd.spot_size = math.radians(55)
    rd.spot_blend = 0.45
    rim = bpy.data.objects.new("RimLight", rd)
    rim.location = (-sgn * 1.1, 2.2, 2.45)
    direction = Vector((0.0, 0.0, 1.32)) - rim.location
    rim.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    _link_only(rim, col)


def create_camera(
    pos: list[float],
    target: list[float],
    lens_mm: float,
    fstop: float,
    col: bpy.types.Collection,
    focus_obj: bpy.types.Object | None = None,
) -> bpy.types.Object:
    cd = bpy.data.cameras.new("Cam")
    cd.lens = float(lens_mm)
    cd.sensor_width = 36.0
    cd.dof.use_dof = True
    if focus_obj is not None:
        cd.dof.focus_object = focus_obj
    else:
        cd.dof.focus_distance = max(0.3, (Vector(target) - Vector(pos)).length)
    cd.dof.aperture_fstop = float(fstop)
    cam = bpy.data.objects.new("Cam", cd)
    cam.location = Vector(pos)
    direction = Vector(target) - Vector(pos)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    _link_only(cam, col)
    bpy.context.scene.camera = cam
    return cam


def set_face_image(char: dict[str, Any], state_name: str) -> None:
    p = config.FACES_DIR / char["key"] / "states" / f"{state_name}.png"
    if not p.is_file():
        return
    fp = char["faceplate"]
    if not fp.data.materials:
        return
    nt = fp.data.materials[0].node_tree
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            n.image = bpy.data.images.load(str(p), check_existing=True)
            break


def keyframe_acting(char: dict[str, Any], f0: int, f1: int, spec: dict[str, Any]) -> None:
    """BEZIER idle breath + blink every 3-4s + pupil(f+0)->head(f+5)->shoulders(f+10) lag."""
    arm = char["arm"]
    arm.location = Vector(spec["pos"])
    # FacePlate faces local -Y, so yaw=180 in storyboard maps to rot_z=0 facing -Y camera
    arm.rotation_euler = Euler((0.0, 0.0, math.radians(float(spec["yaw_deg"]) - 180.0)), "XYZ")
    set_face_image(char, spec.get("emotion", "neutral"))
    for td in char["tears"]:
        td.hide_render = not bool(spec.get("tears", False))

    head_pb = arm.pose.bones["Head"]
    torso_pb = arm.pose.bones["Torso"]
    head_pb.rotation_mode = "XYZ"
    torso_pb.rotation_mode = "XYZ"

    # Lag order: pupils (+0) -> head (+5) -> shoulders (+10)
    f_head = min(f1, f0 + 5)
    f_sh = min(f1, f0 + 10)
    head_tilt = math.radians(float(spec.get("look_dx", 0.0)) * 9.0)
    head_nod = math.radians(float(spec.get("look_dy", 0.0)) * 11.0)

    head_pb.rotation_euler = (0.0, 0.0, 0.0)
    head_pb.keyframe_insert("rotation_euler", frame=f0)
    head_pb.rotation_euler = (head_nod, 0.0, head_tilt)
    head_pb.keyframe_insert("rotation_euler", frame=f_head)

    # Idle breathing on torso
    torso_pb.rotation_euler = (0.0, 0.0, 0.0)
    torso_pb.keyframe_insert("rotation_euler", frame=f0)
    torso_pb.rotation_euler = (math.radians(2.2), 0.0, head_tilt * 0.35)
    torso_pb.keyframe_insert("rotation_euler", frame=f_sh)
    torso_pb.rotation_euler = (math.radians(0.6), 0.0, head_tilt * 0.25)
    torso_pb.keyframe_insert("rotation_euler", frame=f1)

    if arm.animation_data and arm.animation_data.action:
        for fc in arm.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"


# ---------------------------------------------------------------------------
# Gates 1, 2, 3, 4
# ---------------------------------------------------------------------------
def _load_manifest() -> dict[str, Any]:
    if not config.MANIFEST_PATH.is_file():
        raise FileNotFoundError(f"Missing {config.MANIFEST_PATH} — run Gate 0 (ep01_v2/preflight.py) first!")
    return json.loads(config.MANIFEST_PATH.read_text(encoding="utf-8"))


def build_fridge_drawings(col: bpy.types.Collection, env_objs: list[bpy.types.Object]) -> list[bpy.types.Object]:
    """Hang crooked stick-figure drawings & sticky notes from faces_gen.py on the fridge."""
    fridge_hits = [
        o for o in env_objs
        if o.type == "MESH" and any(k in o.name.lower() for k in ("fridge", "refrigerator", "icebox"))
    ]
    if fridge_hits:
        mn, mx = world_bbox(fridge_hits)
        base_x = (mn.x + mx.x) * 0.5
        base_y = mn.y - 0.008  # slightly in front of front door face (no z-fighting)
        base_z = mn.z + (mx.z - mn.z) * 0.62
        span_x = max(0.28, (mx.x - mn.x) * 0.58)
    else:
        # Clean fallback facing POV camera S18/S19 inside kitchen scene
        base_x, base_y, base_z, span_x = 0.15, 1.32, 1.34, 0.42

    placements = [
        ("sticky_note_thanks.png", (-0.34, 0.18), 0.17, -7.0),
        ("sticky_note_ghost.png",  (0.32,  0.14), 0.15,  5.5),
        ("sticky_note_carrots.png", (-0.18, -0.14), 0.15,  4.0),
        ("sticky_note_lunch.png",  (0.24, -0.16), 0.15, -6.0),
    ]
    created: list[bpy.types.Object] = []
    for idx, (fname, (ox, oz), size, rot_deg) in enumerate(placements):
        img_p = config.CARDS_DIR / fname
        bpy.ops.mesh.primitive_plane_add(
            size=size,
            location=(base_x + ox * span_x, base_y - idx * 0.001, base_z + oz),
            rotation=(math.radians(90.0), math.radians(rot_deg), 0.0),
        )
        pl = bpy.context.active_object
        pl.name = f"fridge_drawing_{idx}_{img_p.stem}"
        pl.visible_shadow = False  # Blender 4.2 shadow disable
        mat = make_bsdf_mat(
            f"{pl.name}_mat",
            color=(1.0, 0.92, 0.45, 1.0),
            roughness=0.80,
            image_path=img_p if img_p.is_file() else None,
            use_alpha_socket=img_p.is_file(),
        )
        pl.data.materials.append(mat)
        _link_only(pl, col)
        created.append(pl)
    return created


def log_scene_landmarks(env_objs: list[bpy.types.Object], location_key: str) -> dict[str, Any]:
    """Print & save world bounding boxes of key GLB landmarks (window, desk, table, fridge, door, etc.)."""
    keywords = ("window", "desk", "table", "fridge", "refrigerator", "icebox", "door", "counter", "bed", "chair", "wall", "floor")
    meshes = [o for o in env_objs if o.type == "MESH"]
    hits = [o for o in meshes if any(k in o.name.lower() for k in keywords)]
    if not hits:
        # Fall back to the 10 largest meshes if GLB nodes have generic names
        hits = sorted(
            meshes,
            key=lambda o: (lambda b: (b[1] - b[0]).length)(world_bbox([o])),
            reverse=True,
        )[:10]
    report: dict[str, Any] = {}
    print(f"\n[BBOX:{location_key}] Key objects ({len(hits)}):")
    for o in hits[:20]:
        mn, mx = world_bbox([o])
        ctr = (mn + mx) * 0.5
        sz = mx - mn
        report[o.name] = {
            "min": [round(v, 3) for v in mn],
            "max": [round(v, 3) for v in mx],
            "center": [round(v, 3) for v in ctr],
            "size": [round(v, 3) for v in sz],
        }
        print(
            f"  - {o.name}: center=({ctr.x:.2f}, {ctr.y:.2f}, {ctr.z:.2f}) "
            f"size=({sz.x:.2f}, {sz.y:.2f}, {sz.z:.2f}) z=[{mn.z:.2f}..{mx.z:.2f}]"
        )
    bb_path = config.GATES_DIR / "scene_bboxes.json"
    bb_path.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, Any] = {}
    if bb_path.is_file():
        try:
            existing = json.loads(bb_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
    existing[location_key] = report
    bb_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def attach_hand_props(
    chars: dict[str, dict[str, Any]],
    props: dict[str, bpy.types.Object],
    manifest: dict[str, Any],
    col: bpy.types.Collection,
    shot_actors: dict[str, dict[str, Any]] | None = None,
) -> None:
    """Attach ramen.glb, cake, and grocery_bag rigidly to RightHand/LeftHand bones with PROP_TUNING."""
    assets = manifest.get("assets", {})

    def _mount(ckey: str, bone_name: str, obj: bpy.types.Object, tune_key: str) -> None:
        ch = chars[ckey]
        arm = ch["arm"]
        pb = arm.pose.bones[bone_name]
        tune = config.PROP_TUNING.get(tune_key, {"offset_x": 0.0, "offset_y": 0.0, "offset_z": 0.0, "scale": 1.0})
        sc = float(tune["scale"])
        obj.scale = (obj.scale.x * sc, obj.scale.y * sc, obj.scale.z * sc)
        hand_world = arm.matrix_world @ pb.tail
        obj.location = hand_world + Vector((float(tune["offset_x"]), float(tune["offset_y"]), float(tune["offset_z"])))
        ch["attach_to_bone"](obj, bone_name)

    # Girl holds ramen.glb in RightHand when requested
    g_spec = (shot_actors or {}).get("girl", {})
    if g_spec.get("hand_prop") == "ramen":
        r_info = assets.get("ramen", {})
        if r_info.get("found") and Path(r_info["path"]).is_file():
            r_objs = import_glb(r_info["path"], col, tag="held_ramen")
            for m in r_objs:
                if m.type == "MESH":
                    _mount("girl", "RightHand", m, "ramen")

    # Hero holds cake (RightHand) and paper grocery bag (LeftHand)
    h_spec = (shot_actors or {}).get("hero", {})
    if h_spec.get("hand_prop") == "cake_and_bag":
        if "cake" in props:
            props["cake"].hide_render = False
            for ch in props["cake"].children_recursive:
                ch.hide_render = False
            _mount("hero", "RightHand", props["cake"], "cake")
        if "grocery_bag" in props:
            props["grocery_bag"].hide_render = False
            _mount("hero", "LeftHand", props["grocery_bag"], "grocery_bag")


_ACTIVE_LIPSYNC_STATE: dict[str, Any] = {}


def _ep01_frame_handler(scene: bpy.types.Scene) -> None:
    """Per-frame FacePlate swap:
    - [NARRATOR] keeps hero mouth CLOSED (emotion/blink only).
    - [HERO] & [GIRL] animate mouth ('talk.png') on spoken words from word_to_action.json.
    - Subtle 3-frame blink every ~3.5s (suppressed on 'shock').
    """
    st = _ACTIVE_LIPSYNC_STATE
    if not st:
        return
    f = int(scene.frame_current)
    t_abs = float(st["shot_start"]) + (f - 1) / float(config.FPS)
    chars = st["chars"]
    actors = st["actors"]
    lip_words = st["lip_sync_words"]

    for ckey, ch_obj in chars.items():
        if ckey not in actors:
            continue
        emo = actors[ckey].get("emotion", "neutral")
        # Check if speaker is actively pronouncing a word in [HERO] / [GIRL] lines
        speaking = any(float(w["start"]) <= t_abs <= float(w["end"]) for w in lip_words.get(ckey, []))
        # Blink every ~84 frames (3.5s) for 3 frames unless shock or actively speaking
        blink_now = (emo != "shock") and (not speaking) and ((f % 84) in (40, 41, 42))
        if blink_now:
            set_face_image(ch_obj, "blink")
        elif speaking:
            set_face_image(ch_obj, "talk")
        else:
            set_face_image(ch_obj, emo)


def register_lipsync_handler(chars: dict[str, dict[str, Any]], shot: dict[str, Any]) -> None:
    _ACTIVE_LIPSYNC_STATE.clear()
    _ACTIVE_LIPSYNC_STATE.update({
        "chars": chars,
        "actors": shot.get("actors", {}),
        "shot_start": float(shot.get("start", 0.0)),
        "lip_sync_words": shot.get("lip_sync_words", {"hero": [], "girl": []}),
    })
    handlers = bpy.app.handlers.frame_change_pre
    handlers[:] = [h for h in handlers if getattr(h, "__name__", "") != "_ep01_frame_handler"]
    handlers.append(_ep01_frame_handler)


def _pick_focus_obj(chars: dict[str, dict[str, Any]], shot: dict[str, Any] | None) -> bpy.types.Object | None:
    if not shot:
        return chars["hero"]["eye_focus"]
    fk = shot.get("focus_actor") or ""
    if fk in chars and fk in shot.get("actors", {}):
        return chars[fk]["eye_focus"]
    for cand in ("hero", "girl"):
        if cand in shot.get("actors", {}):
            return chars[cand]["eye_focus"]
    return None


# Measured from Gate 1 real [BBOX:*] logs so each GLB's ACTUAL interior floor lands at Z=0.00!
LOCATION_FLOOR_Z: dict[str, float] = {
    "bedroom": 1.29,
    "hallway": 0.46,
    "kitchen": 3.57,
}


def _build_base_scene(location_key: str, manifest: dict[str, Any], log_bboxes: bool = False) -> tuple[dict[str, dict[str, Any]], dict[str, bpy.types.Object], bpy.types.Collection]:
    clear_scene()
    setup_render_42()
    col_env = _new_collection("env")
    col_chr = _new_collection("chars")
    col_fx = _new_collection("fx")

    assets = manifest.get("assets", {})
    loc_info = assets.get(location_key, {})
    env_objs: list[bpy.types.Object] = []
    if loc_info.get("found"):
        env_objs = import_glb(loc_info["path"], col_env, tag=location_key)
        ground_objects_to_z(env_objs, floor_z=-LOCATION_FLOOR_Z.get(location_key, 0.0))
        if log_bboxes:
            log_scene_landmarks(env_objs, location_key)
    else:
        floor = _make_beveled_box(f"{location_key}_fallback_floor", (6.0, 6.0, 0.1), make_bsdf_mat("fl", (0.22, 0.24, 0.28, 1)), col_env, bevel=0.01)
        floor.location = (0, 0, -0.05)

    props = build_procedural_props(col_fx, manifest, location_key=location_key)
    if location_key == "kitchen":
        build_fridge_drawings(col_fx, env_objs)
    setup_lighting(col_fx, key_side="left" if location_key == "bedroom" else "right", warm_kitchen=(location_key == "kitchen"))

    hero_hair = Path(assets["hero_hair"]["path"]) if assets.get("hero_hair", {}).get("found") else None
    girl_hair = Path(assets["girl_hair"]["path"]) if assets.get("girl_hair", {}).get("found") else None
    apron_glb = Path(assets["apron"]["path"]) if assets.get("apron", {}).get("found") else None

    chars = {
        "hero": build_r6_character("hero", config.HERO_TARGET_HEIGHT_M, hero_hair, None, col_chr),
        "girl": build_r6_character("girl", config.GIRL_TARGET_HEIGHT_M, girl_hair, apron_glb, col_chr),
    }
    return chars, props, col_fx


def run_gate_1(manifest: dict[str, Any]) -> None:
    """Gate 1: Scale, location stills & landmark bbox dump (bedroom, hallway, kitchen)."""
    out_dir = config.GATES_DIR / "gate1_locations"
    out_dir.mkdir(parents=True, exist_ok=True)
    for loc in ("bedroom", "hallway", "kitchen"):
        chars, _, col_fx = _build_base_scene(loc, manifest, log_bboxes=True)
        chars["hero"]["arm"].location = (-0.42, 0.0, 0.0)
        chars["girl"]["arm"].location = (0.42, 0.0, 0.0)
        # rot_z = 0 faces -Y (straight toward camera at y=-3.4) so FacePlate & front hair show!
        chars["hero"]["arm"].rotation_euler = (0, 0, 0.0)
        chars["girl"]["arm"].rotation_euler = (0, 0, 0.0)
        create_camera([0.0, -3.4, 1.35], [0.0, 0.0, 1.05], 40, 2.8, col_fx, focus_obj=chars["hero"]["eye_focus"])
        out_p = out_dir / f"gate1_{loc}.png"
        bpy.context.scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[GATE 1] Rendered {out_p}")


def run_gate_2(manifest: dict[str, Any]) -> None:
    """Gate 2: Rigid hair lock check + bbox dump + all 6 FacePlate presets for hero & girl."""
    out_dir = config.GATES_DIR / "gate2_characters"
    out_dir.mkdir(parents=True, exist_ok=True)
    chars, _, col_fx = _build_base_scene("kitchen", manifest, log_bboxes=True)
    for ckey in ("hero", "girl"):
        other = "girl" if ckey == "hero" else "hero"
        chars[other]["arm"].hide_render = True
        for ch in chars[other]["arm"].children_recursive:
            ch.hide_render = True
        chars[ckey]["arm"].hide_render = False
        for ch in chars[ckey]["arm"].children_recursive:
            ch.hide_render = False
        chars[ckey]["arm"].location = (0.0, 0.0, 0.0)
        # rot_z = 0 faces -Y (straight toward close-up camera at y=-1.65)
        chars[ckey]["arm"].rotation_euler = (0, 0, 0.0)
        create_camera([0.0, -1.65, 1.32], [0.0, 0.0, 1.28], 68, 2.4, col_fx, focus_obj=chars[ckey]["eye_focus"])
        for preset in config.FACE_PRESETS:
            set_face_image(chars[ckey], preset)
            out_p = out_dir / f"gate2_{ckey}_{preset}.png"
            bpy.context.scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            print(f"[GATE 2] Rendered {out_p}")


def run_gate_3(manifest: dict[str, Any], only_segs: list[str] | None = None) -> None:
    """Gate 3: 1 verification still per shot in shots.json."""
    sb = json.loads(config.SHOTS_PATH.read_text(encoding="utf-8"))
    out_dir = config.GATES_DIR / "gate3_storyboard"
    out_dir.mkdir(parents=True, exist_ok=True)
    for shot in sb["shots"]:
        if only_segs and shot["id"] not in only_segs:
            continue
        chars, props, col_fx = _build_base_scene(shot["location"], manifest)
        for ckey, ch_obj in chars.items():
            vis = ckey in shot["actors"]
            ch_obj["arm"].hide_render = not vis
            for c in ch_obj["arm"].children_recursive:
                c.hide_render = not vis
            if vis:
                keyframe_acting(ch_obj, 1, 12, shot["actors"][ckey])
        attach_hand_props(chars, props, manifest, col_fx, shot.get("actors"))
        register_lipsync_handler(chars, shot)
        create_camera(
            shot["cam_pos"], shot["cam_target"], shot["lens_mm"], shot["fstop"], col_fx,
            focus_obj=_pick_focus_obj(chars, shot),
        )
        out_p = out_dir / f"{shot['id']}_{shot['location']}.png"
        bpy.context.scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[GATE 3] Rendered {out_p}")


def run_gate_4(manifest: dict[str, Any], only_segs: list[str] | None = None) -> None:
    """Gate 4: Render shot segments to Google Drive with checkpointing & RENDER_ONLY_SEGS."""
    sb = json.loads(config.SHOTS_PATH.read_text(encoding="utf-8"))
    config.SEGS_DIR.mkdir(parents=True, exist_ok=True)
    for shot in sb["shots"]:
        sid = shot["id"]
        if only_segs and sid not in only_segs:
            continue
        seg_dir = config.SEGS_DIR / sid
        seg_dir.mkdir(parents=True, exist_ok=True)
        done_marker = seg_dir / "_DONE"
        if done_marker.is_file() and not only_segs:
            print(f"[SKIP] {sid} already rendered on Drive.")
            continue

        chars, props, col_fx = _build_base_scene(shot["location"], manifest)
        n_frames = max(6, int(round(shot["duration"] * config.FPS)))
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = n_frames
        for ckey, ch_obj in chars.items():
            vis = ckey in shot["actors"]
            ch_obj["arm"].hide_render = not vis
            for c in ch_obj["arm"].children_recursive:
                c.hide_render = not vis
            if vis:
                keyframe_acting(ch_obj, 1, n_frames, shot["actors"][ckey])

        attach_hand_props(chars, props, manifest, col_fx, shot.get("actors"))
        register_lipsync_handler(chars, shot)
        cam = create_camera(
            shot["cam_pos"], shot["cam_target"], shot["lens_mm"], shot["fstop"], col_fx,
            focus_obj=_pick_focus_obj(chars, shot),
        )
        # Smooth BEZIER slow push-in
        p0 = Vector(shot["cam_pos"])
        tgt = Vector(shot["cam_target"])
        fwd = (tgt - p0).normalized()
        cam.location = p0
        cam.keyframe_insert("location", frame=1)
        cam.location = p0 + fwd * float(shot.get("push_in_m", 0.0))
        cam.keyframe_insert("location", frame=n_frames)
        if cam.animation_data and cam.animation_data.action:
            for fc in cam.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"

        bpy.context.scene.render.filepath = str(seg_dir / "f_")
        bpy.ops.render.render(animation=True)
        done_marker.write_text(f"{n_frames}\n", encoding="utf-8")
        print(f"[GATE 4] Finished {sid} ({n_frames} frames) -> {seg_dir}")


def _parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", type=int, required=True, choices=[1, 2, 3, 4])
    ap.add_argument("--only-segs", default="", help="Comma-separated segment IDs, e.g. S03,S07")
    return ap.parse_args(argv)


def main() -> int:
    args = _parse_args()
    only = [s.strip() for s in args.only_segs.split(",") if s.strip()] or config.RENDER_ONLY_SEGS
    manifest = _load_manifest()
    if args.gate == 1:
        run_gate_1(manifest)
    elif args.gate == 2:
        run_gate_2(manifest)
    elif args.gate == 3:
        run_gate_3(manifest, only_segs=only)
    elif args.gate == 4:
        run_gate_4(manifest, only_segs=only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
