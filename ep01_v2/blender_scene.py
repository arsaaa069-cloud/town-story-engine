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
_ACTIVE_SAMPLES: int = int(config.SAMPLES)
_ACTIVE_RES: tuple[int, int] = (int(config.RES_X), int(config.RES_Y))
_GPU_LOGGED: bool = False


def _log_gpu_backend_once() -> None:
    global _GPU_LOGGED
    if _GPU_LOGGED:
        return
    _GPU_LOGGED = True
    try:
        import gpu

        vend = str(gpu.platform.vendor_get() or "unknown")
        rend = str(gpu.platform.renderer_get() or "unknown")
        is_cpu = "llvmpipe" in rend.lower() or "software" in rend.lower()
        tag = "WARNING_CPU_FALLBACK" if is_cpu else "GPU_OK"
        print(f"[GPU_BACKEND] {tag} vendor={vend} renderer={rend}", flush=True)
    except Exception as exc:
        print(f"[GPU_BACKEND] unavailable ({exc})", flush=True)


def setup_render_42(samples: int | None = None, res: tuple[int, int] | None = None) -> None:
    scene = bpy.context.scene
    eff_samples = int(_ACTIVE_SAMPLES if samples is None else samples)
    eff_res = _ACTIVE_RES if res is None else (int(res[0]), int(res[1]))
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = int(eff_res[0])
    scene.render.resolution_y = int(eff_res[1])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(config.FPS)
    scene.render.fps_base = 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_motion_blur = False

    # Color management: AgX - Punchy (fallback: AgX - Medium High Contrast)
    scene.view_settings.view_transform = config.VIEW_TRANSFORM
    for look_name in ("AgX - Punchy", config.VIEW_LOOK):
        try:
            scene.view_settings.look = look_name
            break
        except Exception:
            continue
    scene.view_settings.exposure = 0.06
    scene.view_settings.gamma = 1.0

    # EEVEE Next settings (NO use_bloom in 4.2! Keep skin silky-smooth without grainy GI/shadow noise)
    ee = scene.eevee
    ee.taa_render_samples = int(eff_samples)
    ee.taa_samples = min(16, int(eff_samples))
    if hasattr(ee, "use_raytracing"):
        ee.use_raytracing = False
    if hasattr(ee, "use_shadows"):
        ee.use_shadows = True
    if hasattr(ee, "shadow_ray_count"):
        ee.shadow_ray_count = 2
    if hasattr(ee, "shadow_step_count"):
        ee.shadow_step_count = 8

    # Compositor: crisp juicy HueSat (sat=1.20, val=1.00) + subtle warm FOG_GLOW (zero milky haze!)
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    hsv = nt.nodes.new("CompositorNodeHueSat")
    hsv.inputs["Saturation"].default_value = 1.20
    hsv.inputs["Value"].default_value = 1.00
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = 0.95
    glare.size = 7
    glare.mix = -0.78
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], hsv.inputs["Image"])
    nt.links.new(hsv.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])
    _log_gpu_backend_once()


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
        img = bpy.data.images.load(str(image_path), check_existing=False)
        img.reload()
        tex.image = img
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


def _apply_roblox_shirt_uv(obj: bpy.types.Object, part: str) -> None:
    """Apply exact Roblox R6 Classic Shirt 585x559 UV mapping onto a box OR real beveled R6 mesh (-Y = front).

    Normalizes against the WHOLE part mesh bounds so beveled R6 edge strips wrap seamlessly
    without repeating squares or diagonal stripes.
    """
    W, H = 585.0, 559.0
    if part == "Torso":
        rects = {
            "front":  (231, 74,  359, 202),  # -Y
            "back":   (427, 74,  555, 202),  # +Y
            "top":    (231, 8,   359, 72),   # +Z
            "bottom": (231, 204, 359, 268),  # -Z
            "right":  (165, 74,  229, 202),  # +X (viewer right when facing -Y)
            "left":   (361, 74,  425, 202),  # -X (viewer left when facing -Y)
        }
    elif part == "RightArm":
        rects = {
            "front":  (217, 355, 281, 483),
            "back":   (85,  355, 149, 483),
            "left":   (151, 355, 215, 483),
            "right":  (19,  355, 83,  483),
            "top":    (217, 289, 281, 353),
            "bottom": (217, 485, 281, 549),
        }
    else:  # LeftArm
        rects = {
            "front":  (308, 355, 372, 483),
            "back":   (440, 355, 504, 483),
            "right":  (374, 355, 438, 483),
            "left":   (506, 355, 570, 483),
            "top":    (308, 289, 372, 353),
            "bottom": (308, 485, 372, 549),
        }

    mesh = obj.data
    if not mesh.vertices:
        return
    all_x = [v.co.x for v in mesh.vertices]
    all_y = [v.co.y for v in mesh.vertices]
    all_z = [v.co.z for v in mesh.vertices]
    bx0, bx1 = min(all_x), max(all_x)
    by0, by1 = min(all_y), max(all_y)
    bz0, bz1 = min(all_z), max(all_z)
    sx = max(1e-5, bx1 - bx0)
    sy = max(1e-5, by1 - by0)
    sz = max(1e-5, bz1 - bz0)

    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        if ay >= ax and ay >= az:
            face_key = "front" if n.y < 0 else "back"
        elif az >= ax and az >= ay:
            face_key = "top" if n.z > 0 else "bottom"
        else:
            face_key = "right" if n.x > 0 else "left"
        x0, y0, x1, y1 = rects[face_key]
        u0, u1 = x0 / W, x1 / W
        v_top, v_bot = 1.0 - (y0 / H), 1.0 - (y1 / H)

        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            if face_key == "front":
                su = (co.x - bx0) / sx
                sv = (co.z - bz0) / sz
            elif face_key == "back":
                su = 1.0 - (co.x - bx0) / sx
                sv = (co.z - bz0) / sz
            elif face_key in ("top", "bottom"):
                su = (co.x - bx0) / sx
                sv = (co.y - by0) / sy
            elif face_key == "right":
                su = 1.0 - (co.y - by0) / sy
                sv = (co.z - bz0) / sz
            else:
                su = (co.y - by0) / sy
                sv = (co.z - bz0) / sz
            su = max(0.0, min(1.0, su))
            sv = max(0.0, min(1.0, sv))
            uv_layer.data[li].uv = (u0 + su * (u1 - u0), v_bot + sv * (v_top - v_bot))


def make_shirt_mat(
    name: str,
    skin_rgba: tuple[float, float, float, float],
    fallback_rgba: tuple[float, float, float, float],
    image_path: Path | None,
) -> bpy.types.Material:
    """Blend a Roblox 585x559 RGBA Classic Shirt texture cleanly over skin color (Blender 4.2)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.78
    if image_path is not None and image_path.is_file():
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(image_path), check_existing=True)
        tex.extension = "CLIP"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = skin_rgba  # A = skin color underneath transparent shirt areas
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tex.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = fallback_rgba
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _conv_rbx_front(p: list[float] | tuple[float, float, float]) -> Vector:
    """Roblox space (x right, y up, -z forward) -> Blender space (-Y forward, det=+1 right-handed)."""
    return Vector((-float(p[0]), float(p[2]), float(p[1])))


def _mesh_world_bbox(meshes: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    """Exact world-space bounding box computed from actual mesh vertices (immune to stale bound_box)."""
    ms = [o for o in meshes if o.type == "MESH" and len(o.data.vertices) > 0]
    if not ms:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    bpy.context.view_layer.update()
    pts = [m.matrix_world @ v.co for m in ms for v in m.data.vertices]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def _make_r6_part_mesh(
    name: str,
    part_data: dict[str, Any],
    scale_m: float,
    material: bpy.types.Material,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Build authentic classic Roblox R6 part mesh from assets/avatars_classic/ben/avatar.json."""
    verts = [(_conv_rbx_front(v) * scale_m) for v in part_data["verts"]]
    faces = [list(f) for f in part_data["faces"]]
    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(verts, [], faces)
    uv_layer = me.uv_layers.new(name="UVMap")
    uvs = part_data["uvs"]
    for loop in me.loops:
        u, v = uvs[loop.vertex_index]
        uv_layer.data[loop.index].uv = (float(u), 1.0 - float(v))
    for poly in me.polygons:
        poly.use_smooth = True
    me.validate()
    me.update()
    if len(me.vertices) == len(part_data.get("normals", [])):
        try:
            me.normals_split_custom_set_from_vertices([_conv_rbx_front(n).normalized() for n in part_data["normals"]])
        except Exception:
            pass
    me.materials.append(material)
    obj = bpy.data.objects.new(name, me)
    _link_only(obj, col)
    return obj


def make_r6_head_mat(
    name: str,
    skin_rgba: tuple[float, float, float, float],
    face_png: Path | None,
    uv_zoom: float = 1.0,
    uv_shift_down: float = 0.0,
) -> bpy.types.Material:
    """Authentic Roblox rounded R6 Head material: warm skin + face RGBA decal (extension=CLIP).

    Includes `sr_face_map` (ShaderNodeMapping) to zoom past ~20-30% transparent PNG margins
    and lower the eyes cleanly below bangs, plus `sr_face_tex` for Gate 2 expression/blink swaps.
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.56
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.22
    if face_png is not None and face_png.is_file():
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.name = "sr_face_map"
        mp.vector_type = "POINT"
        inv_z = 1.0 / max(0.5, float(uv_zoom))
        # Center zoom around (0.5, 0.5); positive shift moves rendered face DOWN toward center/chin
        mp.inputs["Scale"].default_value = (inv_z, inv_z, 1.0)
        mp.inputs["Location"].default_value = (0.5 * (1.0 - inv_z), 0.5 * (1.0 - inv_z) + float(uv_shift_down), 0.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = "sr_face_tex"
        img = bpy.data.images.load(str(face_png), check_existing=False)
        img.reload()
        tex.image = img
        tex.interpolation = "Cubic"
        tex.extension = "CLIP"
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])

        mix = nt.nodes.new("ShaderNodeMix")
        mix.name = "sr_face_mix"
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = skin_rgba
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tex.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = skin_rgba
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _center_group_origin(meshes: list[bpy.types.Object]) -> None:
    """Bake geometry center to world (0,0,0) across a group of imported GLB meshes."""
    if not meshes:
        return
    bpy.context.view_layer.update()
    mn, mx = _mesh_world_bbox(meshes)
    center = (mn + mx) * 0.5
    for m in meshes:
        m.location -= center
    bpy.context.view_layer.update()


def _make_hair_matte_keep_textures(meshes: list[bpy.types.Object], roughness: float = 0.60) -> int:
    """Keep embedded PNG textures from Roblox UGC hair GLBs; matte finish & ZERO grainy cheek shadows."""
    tex_count = 0
    seen_mats: set[int] = set()
    for m in meshes:
        # Disable hair shadow casting on skin completely (fixes grainy black rash on cheeks/nose!)
        m.visible_shadow = False
        for slot in m.material_slots:
            mat = slot.material
            if mat is None or id(mat) in seen_mats:
                continue
            seen_mats.add(id(mat))
            if not mat.use_nodes or mat.node_tree is None:
                continue
            nt = mat.node_tree
            out_node = None
            for n in nt.nodes:
                if n.type == "TEX_IMAGE" and n.image is not None:
                    tex_count += 1
                elif n.type == "OUTPUT_MATERIAL":
                    out_node = n
                elif n.type == "BSDF_PRINCIPLED":
                    if "Roughness" in n.inputs:
                        for lk in list(n.inputs["Roughness"].links):
                            nt.links.remove(lk)
                        n.inputs["Roughness"].default_value = float(roughness)
                    if "Metallic" in n.inputs:
                        for lk in list(n.inputs["Metallic"].links):
                            nt.links.remove(lk)
                        n.inputs["Metallic"].default_value = 0.0
            # Light Path -> Is Shadow Ray mixed with Transparent BSDF (zero shadow noise on face!)
            if out_node is not None and out_node.inputs["Surface"].is_linked and nt.nodes.get("hair_shadow_bypass") is None:
                orig_sock = out_node.inputs["Surface"].links[0].from_socket
                lp = nt.nodes.new("ShaderNodeLightPath")
                lp.name = "hair_shadow_lp"
                trans = nt.nodes.new("ShaderNodeBsdfTransparent")
                trans.name = "hair_shadow_trans"
                mix_sh = nt.nodes.new("ShaderNodeMixShader")
                mix_sh.name = "hair_shadow_bypass"
                nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
                nt.links.new(orig_sock, mix_sh.inputs[1])
                nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[2])
                nt.links.new(mix_sh.outputs["Shader"], out_node.inputs["Surface"])
    return tex_count


def _lock_hair_to_head_bone(
    hair_objs: list[bpy.types.Object],
    arm_obj: bpy.types.Object,
    head_mesh: bpy.types.Object,
    char_key: str,
    stud_to_m: float = 0.28,
    hair_path: Path | None = None,
) -> list[bpy.types.Object]:
    """Rigid UGC hair lock preserving embedded glTF node quaternions & PNG textures.

    - Applies node transforms into mesh vertices first (NEVER overwrites obj.rotation_euler).
    - Rotates around world Z by per-wig rot_z_deg (hero & girl GLBs differ by 180 deg).
    - Scale mode 'auto': real Roblox UGC wigs exported in studs (raw width ~1.25..3.8 studs)
      use true 1:1 stud_to_m so fluffy spikes / long curls NEVER shrink the skull cap into the head!
      Non-stud exports fall back to width_fit (~1.45x head width).
    - Aligns X/Y by the CROWN vertices (top 25% Z) so long sweeping back hair never shifts
      bangs forward through the nose/face; aligns Z by max_z slightly above head top.
    """
    meshes = [o for o in hair_objs if o.type == "MESH"]
    if not meshes:
        return []
    if hair_path is not None:
        print(f"[HAIR_FILE:{char_key}] path={hair_path} exists={hair_path.is_file()} bytes={hair_path.stat().st_size if hair_path.is_file() else 0}")

    # Step 1: Strip rigging/animation & unparent keeping full world matrix (preserves glTF quaternion!)
    for o in hair_objs:
        o.animation_data_clear()
        for con in list(o.constraints):
            o.constraints.remove(con)
        for mod in list(o.modifiers):
            if mod.type == "ARMATURE":
                o.modifiers.remove(mod)
        if o.parent is not None:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
    bpy.context.view_layer.update()

    # Step 2: Bake embedded glTF node transform (location, quaternion rotation, scale) into mesh vertices!
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Step 3: Apply per-wig Z rotation around centered bbox (never overwrites glTF quaternion!)
    _center_group_origin(meshes)
    tune = config.HAIR_TUNING.get(
        char_key, {"offset_x": 0.0, "offset_y": 0.0, "offset_z": 0.04, "rot_z_deg": 0.0, "scale": 1.0, "width_mult": 1.45, "scale_mode": "auto"}
    )
    chosen_rot_deg = float(tune.get("rot_z_deg", 0.0))

    # Vertex orientation check ONLY for girl_hair: ensure long lower curls sit behind head (+Y)
    # and the open face cutout faces the camera (-Y) with minimal eye/mouth occlusion.
    if char_key == "girl" and bool(tune.get("auto_orient", False)):
        h_mn0, h_mx0 = _mesh_world_bbox([head_mesh])
        h_ctr0 = (h_mn0 + h_mx0) * 0.5
        h_sz0 = h_mx0 - h_mn0
        raw_pts = [m.matrix_world @ v.co for m in meshes for v in m.data.vertices]
        mode_req0 = str(tune.get("scale_mode", "auto")).lower()
        w_mult0 = float(tune.get("width_mult", 1.48))
        u_sc0 = float(tune.get("scale", 1.0))
        off_x0 = float(tune.get("offset_x", 0.0))
        off_y0 = float(tune.get("offset_y", 0.0))
        off_z0 = float(tune.get("offset_z", 0.16))

        eval_rows = []
        best_tuple = None
        for cand_deg in (-90.0, 90.0, 0.0, 180.0):
            rm3 = Matrix.Rotation(math.radians(cand_deg), 3, "Z")
            rpts = [rm3 @ p for p in raw_pts]
            rx_span = max(p.x for p in rpts) - min(p.x for p in rpts)
            if mode_req0 == "native_stud" or (mode_req0 == "auto" and 1.25 <= rx_span <= 3.80):
                sc_c = stud_to_m * u_sc0
            else:
                sc_c = ((h_sz0.x * w_mult0) / max(1e-4, rx_span)) * u_sc0
            spts = [p * sc_c for p in rpts]
            z_lo = min(p.z for p in spts)
            z_hi = max(p.z for p in spts)
            cz_cut = z_lo + 0.72 * max(1e-4, z_hi - z_lo)
            cpts = [p for p in spts if p.z >= cz_cut] or spts
            ccx = (min(p.x for p in cpts) + max(p.x for p in cpts)) * 0.5
            ccy = (min(p.y for p in cpts) + max(p.y for p in cpts)) * 0.5
            d_vec = Vector((h_ctr0.x - ccx + off_x0, h_ctr0.y - ccy + off_y0, (h_mx0.z + off_z0) - z_hi))
            ppts = [p + d_vec for p in spts]

            low_pts = [p for p in ppts if p.z < h_mn0.z + 0.05 * h_sz0.z]
            if not low_pts:
                mid_z = (z_lo + z_hi) * 0.5 + d_vec.z
                low_pts = [p for p in ppts if p.z < mid_z] or ppts
            lower_mean_y_rel = (sum(p.y for p in low_pts) / len(low_pts)) - h_ctr0.y
            front_eye_blk = sum(
                1 for p in ppts
                if abs(p.x - h_ctr0.x) <= 0.34 * h_sz0.x
                and (h_mn0.z + 0.05 * h_sz0.z) <= p.z <= (h_mx0.z - 0.25 * h_sz0.z)
                and p.y < (h_ctr0.y - 0.15 * h_sz0.y)
            )
            back_ok = 1 if lower_mean_y_rel > 0.0 else 0
            # Prefer hair strictly behind head (+Y), minimal front eye block, and furthest back tail
            score = (back_ok, -front_eye_blk, lower_mean_y_rel)
            eval_rows.append(f"{cand_deg:+.0f}deg(back_y={lower_mean_y_rel:+.3f},eye_blk={front_eye_blk})")
            if best_tuple is None or score > best_tuple[0]:
                best_tuple = (score, cand_deg, lower_mean_y_rel, front_eye_blk)

        if best_tuple is not None:
            _sc, chosen_rot_deg, win_by, win_blk = best_tuple
            print(f"[GIRL_HAIR_ORIENT:scan] " + " | ".join(eval_rows))
            print(
                f"[GIRL_HAIR_ORIENT:chosen] rot_z={chosen_rot_deg:+.0f}deg "
                f"lower_mean_y_rel={win_by:+.3f}m behind_head={win_by > 0.0} eye_block_verts={win_blk}"
            )

    rot_z = math.radians(chosen_rot_deg)
    if abs(rot_z) > 1e-4:
        rot_mat = Matrix.Rotation(rot_z, 4, "Z")
        for m in meshes:
            m.matrix_world = rot_mat @ m.matrix_world
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        _center_group_origin(meshes)

    # Step 4: Scale cleanly using exact vertex bbox
    bpy.context.view_layer.update()
    h_mn, h_mx = _mesh_world_bbox([head_mesh])
    h_center = (h_mn + h_mx) * 0.5
    h_size = h_mx - h_mn
    f_mn, f_mx = _mesh_world_bbox(meshes)
    f_size = f_mx - f_mn

    mode_req = str(tune.get("scale_mode", "auto")).lower()
    width_mult = float(tune.get("width_mult", 1.45))
    user_sc = float(tune.get("scale", 1.0))
    if mode_req == "native_stud" or (mode_req == "auto" and 1.25 <= f_size.x <= 3.80):
        sc = stud_to_m * user_sc
        used_mode = "native_stud"
    else:
        sc = ((h_size.x * width_mult) / max(1e-4, f_size.x)) * user_sc
        used_mode = "width_fit"

    for m in meshes:
        m.scale = (m.scale.x * sc, m.scale.y * sc, m.scale.z * sc)
    bpy.context.view_layer.update()

    # Step 5: Compute CROWN center (top 25% Z vertices) so long sweeping hair hangs behind back
    # instead of shifting bangs forward into the eyes/nose!
    all_pts = [m.matrix_world @ v.co for m in meshes for v in m.data.vertices]
    s_mn = Vector((min(p.x for p in all_pts), min(p.y for p in all_pts), min(p.z for p in all_pts)))
    s_mx = Vector((max(p.x for p in all_pts), max(p.y for p in all_pts), max(p.z for p in all_pts)))
    s_h = max(1e-4, s_mx.z - s_mn.z)
    crown_z = s_mn.z + 0.72 * s_h
    crown_pts = [p for p in all_pts if p.z >= crown_z] or all_pts
    c_mn_x = min(p.x for p in crown_pts)
    c_mx_x = max(p.x for p in crown_pts)
    c_mn_y = min(p.y for p in crown_pts)
    c_mx_y = max(p.y for p in crown_pts)
    crown_cx = (c_mn_x + c_mx_x) * 0.5
    crown_cy = (c_mn_y + c_mx_y) * 0.5

    delta = Vector((
        h_center.x - crown_cx + float(tune["offset_x"]),
        h_center.y - crown_cy + float(tune["offset_y"]),
        (h_mx.z + float(tune.get("offset_z", 0.04))) - s_mx.z,
    ))
    for m in meshes:
        m.location += delta
    bpy.context.view_layer.update()

    # Step 5b (girl ONLY):
    #   (a) Softly tuck hidden upper dome & back of R6 Head inward (~11%) so compact wig never shows white skull,
    #       leaving the front face UV area completely untouched.
    #   (b) Gently lift lower front edge of viewer-left bang strand (+1.8cm Z / -1.8cm X) so both eyes read cleanly
    #       without disturbing heart ahoge or long pink-hoodie curls.
    if char_key == "girl":
        hmw = head_mesh.matrix_world
        hmw_i = hmw.inverted()
        tucked_h = 0
        brow_z = h_mn.z + 0.72 * h_size.z
        for v in head_mesh.data.vertices:
            wp = hmw @ v.co
            w_top = max(0.0, min(1.0, (wp.z - brow_z) / max(1e-4, 0.28 * h_size.z)))
            w_back = max(0.0, min(1.0, (wp.y - h_center.y) / max(1e-4, 0.42 * h_size.y)))
            w_tuck = max(w_top, w_back)
            if w_tuck > 0.01:
                fac = 1.0 - 0.07 * w_tuck
                wp = h_center + (wp - h_center) * fac
                v.co = hmw_i @ wp
                tucked_h += 1
        head_mesh.data.update()

        moved_b = 0
        eye_z_lo = h_mn.z + 0.24 * h_size.z
        eye_z_hi = h_mn.z + 0.78 * h_size.z
        for m in meshes:
            mw_f = m.matrix_world
            mw_i = mw_f.inverted()
            for v in m.data.vertices:
                wp = mw_f @ v.co
                if wp.y < (h_center.y - 0.10 * h_size.y) and (h_mn.x - 0.05) <= wp.x <= (h_center.x - 0.005) and eye_z_lo <= wp.z <= eye_z_hi:
                    tx = max(0.0, 1.0 - abs(wp.x - (h_center.x - 0.064)) / 0.095)
                    tz = max(0.0, 1.0 - abs(wp.z - (h_mn.z + 0.46 * h_size.z)) / 0.13)
                    w = (tx * tz) ** 1.35
                    if w > 0.01:
                        wp.z += 0.022 * w
                        wp.x -= 0.020 * w
                        v.co = mw_i @ wp
                        moved_b += 1
            m.data.update()
        print(f"[GIRL_FIT] tucked_head_verts={tucked_h} lifted_bang_verts={moved_b} (+0.022m Z / -0.020m X)")

    # Step 6: Bake final rotation & scale cleanly (keep world location for bone pivot math)
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Step 7: Preserve embedded PNG textures from GLB with matte roughness (~0.60)
    tex_cnt = _make_hair_matte_keep_textures(meshes, roughness=0.60)

    # Step 8: Parent rigidly to Head bone preserving world transform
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

    # Step 8b: Live rigid-lock self-test (±30° pitch & yaw on Head bone -> drift must be 0.000m!)
    pb_head = arm_obj.pose.bones["Head"]
    old_mode = pb_head.rotation_mode
    old_rot = pb_head.rotation_euler.copy() if old_mode != "QUATERNION" else pb_head.rotation_quaternion.copy()
    pb_head.rotation_mode = "XYZ"
    rel0_list = [head_mesh.matrix_world.inverted() @ m.matrix_world for m in meshes]
    max_drift = 0.0
    for test_euler in (
        (math.radians(30.0), 0.0, 0.0),
        (math.radians(-30.0), 0.0, 0.0),
        (0.0, 0.0, math.radians(30.0)),
        (0.0, 0.0, math.radians(-30.0)),
    ):
        pb_head.rotation_euler = Euler(test_euler, "XYZ")
        bpy.context.view_layer.update()
        for m, rel0 in zip(meshes, rel0_list):
            rel_t = head_mesh.matrix_world.inverted() @ m.matrix_world
            drift = (rel_t.translation - rel0.translation).length
            if drift > max_drift:
                max_drift = drift
    pb_head.rotation_mode = old_mode
    if old_mode != "QUATERNION":
        pb_head.rotation_euler = old_rot
    else:
        pb_head.rotation_quaternion = old_rot
    bpy.context.view_layer.update()

    m0 = meshes[0]
    print(
        f"[HAIR_PARENT:{char_key}] obj={m0.name} count={len(meshes)} "
        f"parent={m0.parent.name if m0.parent else None} type={m0.parent_type} bone={m0.parent_bone} "
        f"max_drift_pm30={max_drift:.6f}m ({'PASS' if max_drift < 0.001 else 'FAIL'})"
    )

    # Step 9: Log final HAIR_BBOX + HEAD_BBOX for Gate 1 inspection
    w_mn, w_mx = _mesh_world_bbox(meshes)
    w_ctr = (w_mn + w_mx) * 0.5
    w_sz = w_mx - w_mn
    print(
        f"[HAIR_BBOX:{char_key}] mode={used_mode} raw=({f_size.x:.2f},{f_size.y:.2f},{f_size.z:.2f}) "
        f"sc={sc:.3f} rot_z={chosen_rot_deg:.0f} tex={tex_cnt} "
        f"center=({w_ctr.x:.3f},{w_ctr.y:.3f},{w_ctr.z:.3f}) "
        f"size=({w_sz.x:.3f},{w_sz.y:.3f},{w_sz.z:.3f}) z=[{w_mn.z:.3f}..{w_mx.z:.3f}]"
    )
    print(
        f"[HEAD_BBOX:{char_key}] center=({h_center.x:.3f},{h_center.y:.3f},{h_center.z:.3f}) "
        f"size=({h_size.x:.3f},{h_size.y:.3f},{h_size.z:.3f}) z=[{h_mn.z:.3f}..{h_mx.z:.3f}]"
    )
    return meshes


_R6_AVATAR_CACHE: dict[str, Any] | None = None


def _load_r6_base_avatar() -> dict[str, Any]:
    global _R6_AVATAR_CACHE
    if _R6_AVATAR_CACHE is None:
        _R6_AVATAR_CACHE = json.loads(config.R6_BASE_AVATAR_JSON.read_text(encoding="utf-8"))
    return _R6_AVATAR_CACHE


def build_r6_character(
    char_key: str,
    target_height_m: float,
    hair_glb: Path | None,
    apron_glb: Path | None,
    col: bpy.types.Collection,
    shirt_png: Path | None = None,
    custom_face_png: Path | None = None,
) -> dict[str, Any]:
    """Build authentic classic Roblox R6 rig from assets/avatars_classic/ben/avatar.json.

    - Rounded 517-vert Roblox Head with native face UV (faces -Y camera directly).
    - Real beveled Torso / Left Arm / Right Arm with seamless 585x559 Classic Shirt UVs.
    - Clean dark trousers + simple beveled low-top sneakers (sole bottom at Z=0.00).
    - Priority custom transparent PNG faces from town_pack_v1/faces/ (fallback: faces_gen).
    - Authentic UGC GLB hair locked rigidly to Head bone using native Roblox stud scale.
    """
    av = _load_r6_base_avatar()
    parts_data = av["parts"]
    # Total classic R6 height: Head top (+2.10) - Leg bottom (-3.00) = 5.10 studs
    stud_to_m = float(target_height_m) / 5.10
    y_shift_studs = 3.00  # shifts feet bottom (-3.00) cleanly to Z=0.00

    # Armature with exact bone names used by rigid parenting & props (facing -Y)
    arm_data = bpy.data.armatures.new(f"{char_key}_arm_data")
    arm = bpy.data.objects.new(f"{char_key}_rig", arm_data)
    _link_only(arm, col)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def _pt(x_s: float, y_s: float, z_s: float) -> tuple[float, float, float]:
        # Roblox (x, y, z) -> Blender (-x, z, y + 3.0) scaled to meters
        v = _conv_rbx_front((x_s, y_s + y_shift_studs, z_s)) * stud_to_m
        return (float(v.x), float(v.y), float(v.z))

    def _bone(nm: str, h_pt: tuple[float, float, float], t_pt: tuple[float, float, float], parent_nm: str | None = None):
        b = eb.new(nm)
        b.head = h_pt
        b.tail = t_pt
        if parent_nm:
            b.parent = eb[parent_nm]
        return b

    _bone("Root", _pt(0, -3.0, 0), _pt(0, -2.5, 0))
    _bone("Torso", _pt(0, -1.0, 0), _pt(0, 1.0, 0), "Root")
    _bone("Head", _pt(0, 1.0, 0), _pt(0, 2.1, 0), "Torso")
    _bone("LeftArm", _pt(-1.5, 1.0, 0), _pt(-1.5, -1.0, 0), "Torso")
    _bone("RightArm", _pt(1.5, 1.0, 0), _pt(1.5, -1.0, 0), "Torso")
    _bone("LeftHand", _pt(-1.5, -1.0, 0), _pt(-1.5, -1.25, -0.2), "LeftArm")
    _bone("RightHand", _pt(1.5, -1.0, 0), _pt(1.5, -1.25, -0.2), "RightArm")
    _bone("LeftLeg", _pt(-0.5, -1.0, 0), _pt(-0.5, -3.0, 0), "Root")
    _bone("RightLeg", _pt(0.5, -1.0, 0), _pt(0.5, -3.0, 0), "Root")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Warm creamy-peach skin tones
    skin_rgba = (0.965, 0.808, 0.706, 1.0) if char_key == "hero" else (0.988, 0.855, 0.776, 1.0)

    # Priority face: Drive custom transparent PNG -> fallback faces_gen neutral.png
    gen_face = config.FACES_DIR / char_key / "states" / "neutral.png"
    if custom_face_png is not None and custom_face_png.is_file():
        face_path: Path | None = custom_face_png
        face_src = "drive_custom"
    elif gen_face.is_file():
        face_path = gen_face
        face_src = "faces_gen"
    else:
        face_path = None
        face_src = "none"
    fuv = config.FACE_UV_TUNING.get(char_key, {"zoom": 1.28, "shift_down": 0.05}) if face_src == "drive_custom" else {"zoom": 1.0, "shift_down": 0.0}
    print(
        f"[FACE_TEX:{char_key}] source={face_src} path={face_path} "
        f"zoom={fuv['zoom']:.2f} shift_down={fuv['shift_down']:.3f} "
        f"exists={bool(face_path and face_path.is_file())} "
        f"bytes={face_path.stat().st_size if (face_path and face_path.is_file()) else 0}"
    )

    head_mat = make_r6_head_mat(
        f"{char_key}_head_mat", skin_rgba, face_path,
        uv_zoom=float(fuv["zoom"]),
        uv_shift_down=float(fuv["shift_down"]),
    )
    cloth_tex = shirt_png if (shirt_png is not None and shirt_png.is_file()) else (
        config.TEXTURES_DIR / ("hero_hoodie.png" if char_key == "hero" else "girl_outfit.png")
    )
    fallback_top = (0.11, 0.13, 0.19, 1.0) if char_key == "hero" else (0.88, 0.82, 0.76, 1.0)
    shirt_mat = make_shirt_mat(f"{char_key}_shirt_mat", skin_rgba, fallback_top, cloth_tex if cloth_tex.is_file() else None)
    pants_mat = make_bsdf_mat(
        f"{char_key}_pants",
        (0.08, 0.09, 0.12, 1.0) if char_key == "hero" else (0.16, 0.18, 0.25, 1.0),
        roughness=0.84,
    )
    shoe_upper_mat = make_bsdf_mat(
        f"{char_key}_shoe_upper",
        (0.14, 0.16, 0.22, 1.0) if char_key == "hero" else (0.86, 0.84, 0.82, 1.0),
        roughness=0.58,
    )
    shoe_sole_mat = make_bsdf_mat(f"{char_key}_shoe_sole", (0.92, 0.92, 0.94, 1.0), roughness=0.68)

    def _attach_to_bone(obj: bpy.types.Object, bone_name: str) -> None:
        bpy.context.view_layer.update()
        mw = obj.matrix_world.copy()
        obj.parent = arm
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        pb = arm.pose.bones[bone_name]
        bone_tail_world = arm.matrix_world @ pb.matrix @ Matrix.Translation((0.0, pb.length, 0.0))
        obj.matrix_parent_inverse = bone_tail_world.inverted()
        obj.matrix_world = mw
        bpy.context.view_layer.update()

    def _place_part(part_key: str, bone_name: str, mat: bpy.types.Material, shirt_uv_part: str | None = None) -> bpy.types.Object:
        pd = parts_data[part_key]
        obj = _make_r6_part_mesh(f"{char_key}_{bone_name}", pd, stud_to_m, mat, col)
        if shirt_uv_part is not None:
            _apply_roblox_shirt_uv(obj, shirt_uv_part)
        cx, cy, cz = pd["center"]
        obj.location = Vector(_pt(cx, cy, cz))
        _attach_to_bone(obj, bone_name)
        return obj

    torso = _place_part("Torso", "Torso", shirt_mat, shirt_uv_part="Torso")
    head = _place_part("Head", "Head", head_mat, shirt_uv_part=None)
    if char_key == "girl":
        # Sculpt ONLY girl's Head into a compact, softly tapered Roblox Woman / Female R15-style head
        # (preserves exact front face UV mapping, R6 skeleton, body, and pink hoodie!)
        bpy.context.view_layer.update()
        _hmn, _hmx = _mesh_world_bbox([head])
        _hctr = (_hmn + _hmx) * 0.5
        _hsz = _hmx - _hmn
        _neck_z = _hmn.z  # anchor bottom to hoodie collar so head never floats
        _hmw = head.matrix_world
        _hmw_i = _hmw.inverted()
        for v in head.data.vertices:
            wp = _hmw @ v.co
            dx = wp.x - _hctr.x
            dy = wp.y - _hctr.y
            dz = wp.z - _neck_z
            # 1) Compact overall female proportions (slimmer sides & softer height)
            dx *= 0.88
            dy *= 0.90
            dz *= 0.92
            # 2) Smooth Woman-head jawline taper toward a delicate rounded chin
            t_jaw = max(0.0, min(1.0, ((_hctr.z - _neck_z) * 0.92 - dz) / max(1e-4, 0.5 * _hsz.z * 0.92)))
            jaw_x = 1.0 - 0.16 * (t_jaw ** 1.55)
            jaw_y = 1.0 - 0.08 * (t_jaw ** 1.60)
            dx *= jaw_x
            dy *= jaw_y
            # 3) Very gentle upper-temple rounding for natural anime silhouette
            t_top = max(0.0, min(1.0, (dz - 0.62 * _hsz.z * 0.92) / max(1e-4, 0.38 * _hsz.z * 0.92)))
            dx *= 1.0 - 0.06 * (t_top ** 1.7)
            v.co = _hmw_i @ Vector((_hctr.x + dx, _hctr.y + dy, _neck_z + dz))
        head.data.update()
        bpy.context.view_layer.update()
        _nmn, _nmx = _mesh_world_bbox([head])
        _nsz = _nmx - _nmn
        print(f"[GIRL_WOMAN_HEAD] size=({_nsz.x:.3f}, {_nsz.y:.3f}, {_nsz.z:.3f})m z=[{_nmn.z:.3f}..{_nmx.z:.3f}]")
    l_arm = _place_part("Left Arm", "LeftArm", shirt_mat, shirt_uv_part="LeftArm")
    r_arm = _place_part("Right Arm", "RightArm", shirt_mat, shirt_uv_part="RightArm")
    l_leg = _place_part("Left Leg", "LeftLeg", pants_mat, shirt_uv_part=None)
    r_leg = _place_part("Right Leg", "RightLeg", pants_mat, shirt_uv_part=None)

    # Slim ONLY girl's body width (X) by ~9% (arms & legs shifted inward identically -> zero shoulder gap!)
    # Depth (Y) and height (Z) stay untouched so hoodie curls rest naturally and feet stay flush on Z=0.00.
    body_sx = 0.91 if char_key == "girl" else 1.0
    if body_sx != 1.0:
        bpy.context.view_layer.update()
        for part_obj in (torso, l_arm, r_arm, l_leg, r_leg):
            pmw = part_obj.matrix_world.copy()
            # Uniformly compress X around character center (x=0) so shoulders & hips stay flush with ZERO gap
            sx_mat = Matrix.Diagonal((body_sx, 1.0, 1.0, 1.0))
            part_obj.matrix_world = sx_mat @ pmw
        bpy.context.view_layer.update()

        # Additionally slim ONLY girl's arms (X: -19%, Y: -16%), keeping inner shoulder edges pinned flush to torso!
        t_mn0, t_mx0 = _mesh_world_bbox([torso])
        arm_extra_sx, arm_sy = 0.81, 0.84
        for arm_obj, inner_target_x, is_left in ((l_arm, t_mn0.x, True), (r_arm, t_mx0.x, False)):
            amn, amx = _mesh_world_bbox([arm_obj])
            actr = (amn + amx) * 0.5
            amw = arm_obj.matrix_world
            amw_i = amw.inverted()
            # Scale vertices around arm center in world space (preserves bone/pivot origin cleanly!)
            for v in arm_obj.data.vertices:
                wp = amw @ v.co
                wp.x = actr.x + (wp.x - actr.x) * arm_extra_sx
                wp.y = actr.y + (wp.y - actr.y) * arm_sy
                v.co = amw_i @ wp
            arm_obj.data.update()
            bpy.context.view_layer.update()
            # Shift arm inward so inner shoulder edge touches torso flush with ZERO gap
            nmn, nmx = _mesh_world_bbox([arm_obj])
            dx = (inner_target_x - nmx.x) if is_left else (inner_target_x - nmn.x)
            arm_obj.location.x += dx
        bpy.context.view_layer.update()
        print(f"[GIRL_BODY_SLIM] torso_sx={body_sx:.2f} arm_extra_sx={arm_extra_sx:.2f} arm_sy={arm_sy:.2f} (flush shoulders; head & hair untouched)")

    # Neat procedural cream café/kitchen apron on girl (ONE continuous piece from chest to mid-thigh, +5.5mm offset)
    if char_key == "girl":
        bpy.context.view_layer.update()
        t_mn, t_mx = _mesh_world_bbox([torso])
        t_ctr = (t_mn + t_mx) * 0.5
        t_sz = t_mx - t_mn
        apron_mat = make_bsdf_mat("girl_apron_fabric", (0.97, 0.94, 0.88, 1.0), roughness=0.85)
        trim_mat = make_bsdf_mat("girl_apron_trim", (0.80, 0.66, 0.56, 1.0), roughness=0.82)
        gap = 0.0055
        front_y = t_mn.y - gap
        back_y = t_mx.y + gap
        thick = 0.008

        def _ap_box(name: str, sz: tuple[float, float, float], loc: tuple[float, float, float], mat: bpy.types.Material, bevel: float = 0.003) -> bpy.types.Object:
            o = _make_beveled_box(name, sz, mat, col, bevel=bevel)
            o.location = loc
            _attach_to_bone(o, "Torso")
            return o

        # Waist tie belt coordinates computed first so bib tucks cleanly underneath (ZERO pink gap!)
        belt_z = t_mn.z + t_sz.z * 0.22
        belt_h = 0.036

        # Continuous bib from chest straight down UNDER the waist belt
        bib_w = t_sz.x * 0.66
        bib_top = t_mn.z + t_sz.z * 0.84
        bib_bot = belt_z - 0.014
        bib_h = bib_top - bib_bot
        bib_z = (bib_top + bib_bot) * 0.5
        _ap_box("girl_apron_bib", (bib_w, thick, bib_h), (t_ctr.x, front_y - thick * 0.5, bib_z), apron_mat, bevel=0.004)
        _ap_box("girl_apron_bib_trim", (bib_w + 0.004, thick + 0.002, 0.012), (t_ctr.x, front_y - thick * 0.6, bib_top - 0.006), trim_mat, bevel=0.002)

        # Two thin shoulder straps over collar/shoulders
        strap_w = 0.032
        for side in (-1.0, 1.0):
            sx = t_ctr.x + side * (bib_w * 0.5 - strap_w * 0.5)
            # Front strap segment rising from bib top to shoulder
            f_h = max(0.06, t_mx.z - bib_top + 0.014)
            _ap_box(f"girl_apron_strap_f_{'L' if side < 0 else 'R'}", (strap_w, thick, f_h), (sx, front_y - thick * 0.5, bib_top + f_h * 0.5 - 0.004), apron_mat, bevel=0.002)
            # Top shoulder bridge
            _ap_box(f"girl_apron_strap_t_{'L' if side < 0 else 'R'}", (strap_w, t_sz.y + gap * 2 + thick * 2, 0.012), (sx, t_ctr.y, t_mx.z + 0.007), apron_mat, bevel=0.002)
            # Short back strap down toward waist
            b_h = t_sz.z * 0.52
            _ap_box(f"girl_apron_strap_b_{'L' if side < 0 else 'R'}", (strap_w, thick, b_h), (sx, back_y + thick * 0.5, t_mx.z - b_h * 0.5 + 0.006), apron_mat, bevel=0.002)

        # Waist tie belt wrapping cleanly around torso + cute bow & ties at back
        _ap_box("girl_apron_belt", (t_sz.x + gap * 2 + 0.010, t_sz.y + gap * 2 + 0.012, belt_h), (t_ctr.x, t_ctr.y, belt_z), apron_mat, bevel=0.004)
        # Back bow knot + loops + hanging tails
        _ap_box("girl_apron_bow_knot", (0.036, 0.022, 0.030), (t_ctr.x, back_y + 0.016, belt_z), trim_mat, bevel=0.006)
        for side in (-1.0, 1.0):
            _ap_box(f"girl_apron_bow_loop_{'L' if side < 0 else 'R'}", (0.068, 0.018, 0.038), (t_ctr.x + side * 0.048, back_y + 0.018, belt_z + 0.006), apron_mat, bevel=0.006)
            _ap_box(f"girl_apron_bow_tail_{'L' if side < 0 else 'R'}", (0.026, 0.010, 0.095), (t_ctr.x + side * 0.030, back_y + 0.015, belt_z - 0.056), apron_mat, bevel=0.003)

        # Skirt panel down to mid-thigh + bottom hem trim
        sk_w = t_sz.x * 0.96
        sk_h = 0.225
        sk_z = belt_z - belt_h * 0.5 - sk_h * 0.5 + 0.012
        _ap_box("girl_apron_skirt", (sk_w, thick + 0.002, sk_h), (t_ctr.x, front_y - thick * 0.65, sk_z), apron_mat, bevel=0.004)
        _ap_box("girl_apron_skirt_trim", (sk_w + 0.004, thick + 0.003, 0.014), (t_ctr.x, front_y - thick * 0.72, sk_z - sk_h * 0.5 + 0.007), trim_mat, bevel=0.002)

        # Cute centered rectangular front pocket with stitched trim top
        pk_w = sk_w * 0.42
        pk_h = 0.088
        pk_z = sk_z + 0.018
        _ap_box("girl_apron_pocket", (pk_w, 0.009, pk_h), (t_ctr.x, front_y - thick - 0.006, pk_z), apron_mat, bevel=0.003)
        _ap_box("girl_apron_pocket_trim", (pk_w + 0.003, 0.010, 0.010), (t_ctr.x, front_y - thick - 0.007, pk_z + pk_h * 0.5 - 0.005), trim_mat, bevel=0.002)
        print(f"[GIRL_APRON] Continuous apron locked to Torso (bib={bib_w:.3f}x{bib_h:.3f}m, skirt_h={sk_h:.3f}m, gap={gap*1000:.1f}mm)")

    # Clean simple low-top sneakers seated flush on Z=0.00 over bottom of R6 legs
    leg_w = 1.0 * stud_to_m * body_sx
    leg_d = 1.0 * stud_to_m
    sole_h = 0.11 * stud_to_m
    upper_h = 0.18 * stud_to_m
    for rbx_name, bone_name in (("Left Leg", "LeftLeg"), ("Right Leg", "RightLeg")):
        cx, _cy, cz = parts_data[rbx_name]["center"]
        lx, ly, _ = _pt(cx, -3.0, cz)
        lx *= body_sx
        sole = _make_beveled_box(f"{char_key}_{bone_name}_Sole", (leg_w * 1.02, leg_d * 1.14, sole_h), shoe_sole_mat, col, bevel=0.008 * stud_to_m * 3.0)
        sole.location = (lx, ly - 0.07 * stud_to_m, sole_h * 0.5)
        _attach_to_bone(sole, bone_name)

        shoe = _make_beveled_box(f"{char_key}_{bone_name}_Shoe", (leg_w * 1.01, leg_d * 1.11, upper_h), shoe_upper_mat, col, bevel=0.014 * stud_to_m * 3.0)
        shoe.location = (lx, ly - 0.06 * stud_to_m, sole_h + upper_h * 0.5)
        _attach_to_bone(shoe, bone_name)

    # Compute head world bbox for hair lock & DoF eye focus
    # NOTE: 3D tear sphere droplets completely removed (caused white 3D ovals under eyes in Gate 2!).
    # Delicate translucent 2D tears are now painted directly onto sad.png.
    h_mn, h_mx = _mesh_world_bbox([head])
    h_ctr = (h_mn + h_mx) * 0.5
    h_sz = h_mx - h_mn
    tears_objs: list[bpy.types.Object] = []

    # Rigidly locked UGC GLB hair on native rounded R6 head
    hair_locked: list[bpy.types.Object] = []
    if hair_glb is not None and hair_glb.is_file():
        h_raw = import_glb(hair_glb, col, tag=f"{char_key}_hair")
        hair_locked = _lock_hair_to_head_bone(
            h_raw, arm, head, char_key,
            stud_to_m=stud_to_m,
            hair_path=hair_glb,
        )

    # Eye-level DoF focus target parented rigidly to Head bone
    eye_focus = bpy.data.objects.new(f"{char_key}_EyeFocus", None)
    eye_focus.empty_display_type = "PLAIN_AXES"
    eye_focus.empty_display_size = 0.25 * stud_to_m
    eye_focus.location = (h_ctr.x, h_mn.y, h_ctr.z + 0.06 * h_sz.z)
    _link_only(eye_focus, col)
    _attach_to_bone(eye_focus, "Head")

    # Apron stays disabled when apron_glb is None
    if apron_glb is not None and apron_glb.is_file():
        print(f"[APRON] Skipped/optional apron: {apron_glb}")

    return {
        "key": char_key,
        "arm": arm,
        "head": head,
        "faceplate": head,  # backward-compat alias: face decal lives directly on R6 Head material
        "eye_focus": eye_focus,
        "hair": hair_locked,
        "tears": tears_objs,
        "height_m": target_height_m,
        "custom_face_png": custom_face_png if (custom_face_png and custom_face_png.is_file()) else None,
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
        # 1) Rope + detailed lunchbox basket at bedroom window (rope stops STRICTLY at top handle — never pierces bottom!)
        rope_x, rope_y = 1.85, 1.42
        rope_mat = make_bsdf_mat("rope_mat", (0.64, 0.53, 0.36, 1.0), roughness=0.92)
        basket_mat = make_bsdf_mat("basket_mat", (0.28, 0.38, 0.54, 1.0), roughness=0.52)
        lid_mat = make_bsdf_mat("basket_lid_mat", (0.94, 0.88, 0.78, 1.0), roughness=0.46)
        rib_mat = make_bsdf_mat("basket_rib_mat", (0.90, 0.34, 0.32, 1.0), roughness=0.42)

        basket = _make_beveled_box("prop_plastic_basket", (0.36, 0.28, 0.16), basket_mat, col, bevel=0.02)
        basket.location = (rope_x, rope_y, 1.31)
        props["rope_basket"] = basket

        # Lid rim + strap + handle arch mounted on TOP of basket (z = 1.39..1.47)
        lid = _make_beveled_box("prop_basket_lid", (0.38, 0.30, 0.032), lid_mat, col, bevel=0.01)
        lid.location = (rope_x, rope_y, 1.395)
        lid.parent = basket
        lid.matrix_parent_inverse = basket.matrix_world.inverted()
        for side_x in (-0.11, 0.11):
            st = _make_beveled_box(f"prop_basket_strap_{side_x:+.2f}", (0.024, 0.306, 0.042), rib_mat, col, bevel=0.005)
            st.location = (rope_x + side_x, rope_y, 1.395)
            st.parent = basket
            st.matrix_parent_inverse = basket.matrix_world.inverted()
        handle = _make_beveled_box("prop_basket_handle", (0.18, 0.028, 0.026), rope_mat, col, bevel=0.008)
        handle.location = (rope_x, rope_y, 1.465)
        handle.parent = basket
        handle.matrix_parent_inverse = basket.matrix_world.inverted()
        for hx in (-0.08, 0.08):
            hp = _make_beveled_box(f"prop_basket_hp_{hx:+.2f}", (0.022, 0.024, 0.070), rope_mat, col, bevel=0.006)
            hp.location = (rope_x + hx, rope_y, 1.435)
            hp.parent = basket
            hp.matrix_parent_inverse = basket.matrix_world.inverted()
        # Rope bottom stops right at handle knot (z=1.475 -> center = 1.475 + 0.90 = 2.375)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.013, depth=1.80, location=(rope_x, rope_y, 2.375))
        rope = bpy.context.active_object
        rope.name = "prop_rope"
        rope.data.materials.append(rope_mat)
        _link_only(rope, col)
        props["rope"] = rope
        knot = _make_beveled_box("prop_rope_knot", (0.046, 0.046, 0.042), rope_mat, col, bevel=0.014)
        knot.location = (rope_x, rope_y, 1.48)
        knot.parent = basket
        knot.matrix_parent_inverse = basket.matrix_world.inverted()

        # Small readable yellow sticky note ("EAT!" + heart) stuck to the front of the basket
        sn_mat = _make_room_tex_mat("basket_note_mat", "basket_note_heart.png", (1.0, 0.90, 0.36, 1.0), roughness=0.72, emission_strength=0.14)
        sn = _make_uv_quad("prop_basket_note", 0.12, 0.12, sn_mat, col, (rope_x + 0.04, rope_y - 0.148, 1.31))
        sn.rotation_euler = (0.0, math.radians(-8.0), 0.0)
        sn.parent = basket
        sn.matrix_parent_inverse = basket.matrix_world.inverted()

        # Import real bento_box_clean.glb inside the plastic basket (no procedural food box)
        bento_info = assets.get("bento_box", {})
        if bento_info.get("found") and Path(bento_info["path"]).is_file():
            b_objs = import_glb(bento_info["path"], col, tag="prop_bento")
            b_meshes = [o for o in b_objs if o.type == "MESH"]
            if b_meshes:
                _center_group_origin(b_meshes)
                mn, mx = world_bbox(b_meshes)
                sz = mx - mn
                fit = 0.28 / max(1e-4, max(sz.x, sz.y))
                for m in b_meshes:
                    m.scale = (m.scale.x * fit, m.scale.y * fit, m.scale.z * fit)
                bpy.context.view_layer.update()
                mn2, mx2 = world_bbox(b_meshes)
                c2 = (mn2 + mx2) * 0.5
                for m in b_meshes:
                    m.location += Vector((rope_x - c2.x, rope_y - c2.y, 1.34 - mn2.z))
                    m.parent = basket
                    m.matrix_parent_inverse = basket.matrix_world.inverted()
                props["bento_box"] = b_meshes[0]
                print(f"[PROP_BBOX:bento_box] size=({(mx2.x-mn2.x):.3f}, {(mx2.y-mn2.y):.3f}, {(mx2.z-mn2.z):.3f})")

        # Digital clock + wall frames (rule #11: no empty walls)
        clk_mat = make_bsdf_mat("clock_mat", (0.08, 0.09, 0.12, 1.0), roughness=0.4, emission=(0.25, 0.85, 1.0, 1.0), emission_strength=1.8)
        clk = _make_beveled_box("prop_digital_clock", (0.22, 0.06, 0.09), clk_mat, col, bevel=0.008)
        clk.location = (-0.85, 0.85, 1.48)
        props["clock"] = clk

        frame_mat = make_bsdf_mat("wall_frame_mat", (0.24, 0.20, 0.16, 1.0), roughness=0.7)
        fr = _make_beveled_box("prop_wall_frame", (0.42, 0.03, 0.56), frame_mat, col, bevel=0.008)
        fr.location = (-1.15, 1.45, 1.62)
        props["wall_frames"] = fr

        # NOTE: white 3D rain cylinder streaks removed from bedroom interior (Tsumazi clean look).

    if location_key == "kitchen":
        # Two crisp towers of cheap instant noodle packs with white label bands on open countertop next to fridge
        pack_mats = [
            make_bsdf_mat("noodle_pack_red", (0.92, 0.28, 0.20, 1.0), roughness=0.40),
            make_bsdf_mat("noodle_pack_yel", (0.98, 0.76, 0.18, 1.0), roughness=0.42),
        ]
        band_mat = make_bsdf_mat("noodle_label_white", (0.98, 0.96, 0.92, 1.0), roughness=0.48)
        for ti, tx in enumerate((0.28, 0.46)):
            for i in range(4):
                pk = _make_beveled_box(f"prop_noodle_pack_{ti}_{i}", (0.16, 0.13, 0.048), pack_mats[(i + ti) % 2], col, bevel=0.008)
                pk.location = (tx, 1.32, 0.93 + i * 0.049)
                pk.rotation_euler = (0, 0, math.radians(((i + ti) % 3 - 1) * 7.0))
                lbl = _make_beveled_box(f"prop_noodle_lbl_{ti}_{i}", (0.12, 0.134, 0.020), band_mat, col, bevel=0.003)
                lbl.location = (tx, 1.32, 0.93 + i * 0.049)
                lbl.rotation_euler = pk.rotation_euler
                lbl.parent = pk
                lbl.matrix_parent_inverse = pk.matrix_world.inverted()
                if ti == 0 and i == 0:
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
    box_mat = make_bsdf_mat("cake_box_mat", (0.98, 0.96, 0.94, 1.0), roughness=0.52)
    rib_mat = make_bsdf_mat("cake_ribbon_mat", (0.90, 0.24, 0.36, 1.0), roughness=0.34)
    cream_mat = make_bsdf_mat("cake_cream_mat", (1.0, 0.96, 0.88, 1.0), roughness=0.42)
    box = _make_beveled_box("prop_cake_fallback_box", (0.26, 0.26, 0.16), box_mat, col, bevel=0.012)
    box.location = (0.0, -0.35, 0.96)
    rib1 = _make_beveled_box("prop_cake_ribbon_x", (0.27, 0.032, 0.17), rib_mat, col, bevel=0.004)
    rib1.location = (0, 0, 0)
    rib1.parent = box
    rib2 = _make_beveled_box("prop_cake_ribbon_y", (0.032, 0.27, 0.17), rib_mat, col, bevel=0.004)
    rib2.location = (0, 0, 0)
    rib2.parent = box
    # Top bakery window badge + ribbon bow loops
    badge = _make_beveled_box("prop_cake_badge", (0.14, 0.14, 0.016), cream_mat, col, bevel=0.008)
    badge.location = (0, 0, 0.086)
    badge.parent = box
    for bx in (-0.032, 0.032):
        bow = _make_beveled_box(f"prop_cake_bow_{bx:+.2f}", (0.055, 0.028, 0.032), rib_mat, col, bevel=0.01)
        bow.location = (bx, 0, 0.104)
        bow.rotation_euler = (0, math.radians(-18 if bx < 0 else 18), 0)
        bow.parent = box
    return box


# ---------------------------------------------------------------------------
# Lighting: cool dark bg + one warm key side + Rim Light on hair (Rules #4 & #6)
# ---------------------------------------------------------------------------
def setup_lighting(
    col: bpy.types.Collection,
    key_side: str = "left",
    warm_kitchen: bool = False,
    anchor: Vector | None = None,
) -> None:
    ctr = anchor if anchor is not None else Vector((0.0, 0.0, 0.0))
    world = bpy.data.worlds.new("ep01_world")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        # Clean airy daylight base lowered ~0.35 EV so whites, wood & pastel colors stay rich & NEVER milky!
        bg.inputs["Color"].default_value = (0.64, 0.72, 0.86, 1.0) if not warm_kitchen else (0.78, 0.74, 0.68, 1.0)
        bg.inputs["Strength"].default_value = 0.50 if not warm_kitchen else 0.54

    sgn = -1.0 if key_side == "left" else 1.0
    # Crisp sunny directional golden Key Light for rich volume & soft contact shadows
    kd = bpy.data.lights.new("KeyLight", type="AREA")
    kd.energy = 240.0 if warm_kitchen else 225.0
    kd.color = (1.0, 0.88, 0.68)
    kd.size = 1.45
    key = bpy.data.objects.new("KeyLight", kd)
    key.location = ctr + Vector((sgn * 2.0, -1.55, 2.35))
    key_dir = (ctr + Vector((0.0, 0.0, 1.08))) - key.location
    key.rotation_euler = key_dir.to_track_quat("-Z", "Y").to_euler()
    _link_only(key, col)

    # Gentle cool-sky bounce fill (keeps shadows readable without flattening contrast)
    cd = bpy.data.lights.new("CoolFill", type="AREA")
    cd.energy = 62.0
    cd.color = (0.78, 0.84, 0.98)
    cd.size = 3.0
    if hasattr(cd, "use_shadow"):
        cd.use_shadow = False
    fill = bpy.data.objects.new("CoolFill", cd)
    fill.location = ctr + Vector((-sgn * 2.2, -0.9, 1.95))
    fill_dir = (ctr + Vector((0.0, 0.25, 1.08))) - fill.location
    fill.rotation_euler = fill_dir.to_track_quat("-Z", "Y").to_euler()
    _link_only(fill, col)

    # Soft warm Rim Light creating glowing edges on dark hair strands
    rd = bpy.data.lights.new("RimLight", type="SPOT")
    rd.energy = 260.0
    rd.color = (1.0, 0.82, 0.56)
    rd.spot_size = math.radians(60)
    rd.spot_blend = 0.50
    rim = bpy.data.objects.new("RimLight", rd)
    rim.location = ctr + Vector((-sgn * 0.95, 2.05, 2.38))
    direction = (ctr + Vector((0.0, 0.0, 1.24))) - rim.location
    rim.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    _link_only(rim, col)


def _reposition_lights_around(anchor: Vector, key_side: str = "left") -> None:
    sgn = -1.0 if key_side == "left" else 1.0
    targets = {
        "KeyLight": (anchor + Vector((sgn * 2.0, -1.45, 2.35)), anchor + Vector((0.0, 0.0, 1.08))),
        "CoolFill": (anchor + Vector((-sgn * 2.3, 1.4, 2.05)), anchor + Vector((0.0, 0.0, 1.02))),
        "RimLight": (anchor + Vector((-sgn * 0.95, 2.05, 2.38)), anchor + Vector((0.0, 0.0, 1.24))),
    }
    for name, (loc, tgt) in targets.items():
        obj = bpy.data.objects.get(name)
        if obj is not None:
            obj.location = loc
            obj.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()


def create_camera(
    pos: list[float],
    target: list[float],
    lens_mm: float,
    fstop: float,
    col: bpy.types.Collection,
    focus_obj: bpy.types.Object | None = None,
    track_obj: bpy.types.Object | None = None,
    shot_type: str = "",
) -> bpy.types.Object:
    cd = bpy.data.cameras.new("Cam")
    cd.lens = float(lens_mm)
    cd.sensor_width = 36.0
    cd.dof.use_dof = True
    st = (shot_type or "").lower()
    is_sharp_insert = st == "macro_insert" or st.startswith("pov_")
    if is_sharp_insert:
        cd.dof.focus_object = None
        cd.dof.focus_distance = max(0.3, (Vector(target) - Vector(pos)).length)
        cd.dof.aperture_fstop = 5.6
    else:
        if focus_obj is not None:
            cd.dof.focus_object = focus_obj
        else:
            cd.dof.focus_distance = max(0.3, (Vector(target) - Vector(pos)).length)
        cd.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new("Cam", cd)
    cam.location = Vector(pos)
    direction = Vector(target) - Vector(pos)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    if track_obj is not None:
        con = cam.constraints.new("TRACK_TO")
        con.target = track_obj
        con.track_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"
    _link_only(cam, col)
    bpy.context.scene.camera = cam
    return cam


def set_face_image(char: dict[str, Any], state_name: str) -> None:
    custom_p: Path | None = char.get("custom_face_png")
    use_custom = (state_name == "neutral" and custom_p is not None and custom_p.is_file())
    if use_custom:
        p = custom_p
    else:
        p = config.FACES_DIR / char["key"] / "states" / f"{state_name}.png"
    if not p.is_file():
        print(f"[WARN] Missing face state: {p}")
        return
    fp = char["head"]
    if not fp.data.materials:
        return
    nt = fp.data.materials[0].node_tree
    target_node = nt.nodes.get("sr_face_tex")
    if target_node is None:
        target_node = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if target_node is not None:
        target_node.image = bpy.data.images.load(str(p), check_existing=True)

    # Match UV Mapping zoom to the actual image margins (custom Drive PNGs & their variants vs faces_gen)
    mp = nt.nodes.get("sr_face_map")
    if mp is not None:
        ver_file = config.FACES_DIR / char["key"] / "_style_version.txt"
        is_custom_variant = ver_file.is_file() and ver_file.read_text(encoding="utf-8").strip().startswith("custom:")
        if use_custom or is_custom_variant:
            fuv = config.FACE_UV_TUNING.get(char["key"], {"zoom": 1.28, "shift_down": 0.0})
            inv_z = 1.0 / max(0.5, float(fuv["zoom"]))
            mp.inputs["Scale"].default_value = (inv_z, inv_z, 1.0)
            mp.inputs["Location"].default_value = (
                0.5 * (1.0 - inv_z),
                0.5 * (1.0 - inv_z) + float(fuv["shift_down"]),
                0.0,
            )
        else:
            mp.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
            mp.inputs["Location"].default_value = (0.0, 0.0, 0.0)


def _facing_dot(yaw_deg: float, actor_pos: list[float] | tuple[float, ...], cam_pos: list[float] | tuple[float, ...]) -> float:
    """Dot product of actor local -Y forward vector (after Z yaw) with XY vector toward camera."""
    yaw = math.radians(float(yaw_deg))
    fwd_x = math.sin(yaw)
    fwd_y = -math.cos(yaw)
    dx = float(cam_pos[0]) - float(actor_pos[0])
    dy = float(cam_pos[1]) - float(actor_pos[1])
    norm = math.hypot(dx, dy)
    if norm < 1e-6:
        return 1.0
    return (fwd_x * dx + fwd_y * dy) / norm


POSE_LIBRARY: dict[str, dict[str, tuple[float, float, float]]] = {
    # Clean base + hold poses (prop grips stay untouched!)
    "relaxed": {
        "Torso": (2.0, 0.0, 0.0),
        "Head": (0.0, 0.0, 0.0),
        "RightArm": (8.0, 6.0, 0.0),
        "LeftArm": (8.0, -6.0, 0.0),
    },
    "sit_eat_table": {
        "Torso": (8.0, 0.0, 0.0),
        "Head": (6.0, 2.0, 0.0),
        "RightArm": (14.0, 4.0, 0.0),
        "LeftArm": (14.0, -4.0, 0.0),
    },
    "hold_cake_and_bag": {
        "Torso": (4.0, 0.0, 0.0),
        "Head": (3.0, 2.0, 0.0),
        "RightArm": (16.0, 4.0, 0.0),
        "LeftArm": (16.0, -4.0, 0.0),
    },
    "hold_ramen_cup": {
        "Torso": (4.0, 0.0, -3.0),
        "Head": (3.0, -3.0, 2.0),
        "RightArm": (16.0, 3.5, 0.0),
        "LeftArm": (16.0, -3.5, 0.0),
    },
    # Expressive face-safe cartoon R6 acting poses (torso +-12 deg, head down <=11 deg, arms outward so shoulders stay flush!)
    "shock_arms_up": {
        "Torso": (-8.0, 0.0, 0.0),
        "Head": (-8.0, 4.0, 0.0),
        "RightArm": (62.0, 34.0, 0.0),
        "LeftArm": (66.0, -36.0, 0.0),
    },
    "point_window": {
        "Torso": (8.0, 4.0, -10.0),
        "Head": (-8.0, -6.0, 10.0),
        "RightArm": (58.0, 26.0, 0.0),
        "LeftArm": (10.0, -16.0, 0.0),
    },
    "spread_arms": {
        "Torso": (-6.0, 0.0, 4.0),
        "Head": (2.0, 6.0, -6.0),
        "RightArm": (44.0, 46.0, 0.0),
        "LeftArm": (48.0, -48.0, 0.0),
    },
    "talk_wave": {
        "Torso": (6.0, -3.0, 8.0),
        "Head": (-4.0, 8.0, -8.0),
        "RightArm": (56.0, 36.0, 0.0),
        "LeftArm": (18.0, -14.0, 0.0),
    },
    "cheer_win": {
        "Torso": (-10.0, 0.0, 0.0),
        "Head": (-8.0, 5.0, 0.0),
        "RightArm": (76.0, 36.0, 0.0),
        "LeftArm": (74.0, -34.0, 0.0),
    },
    "facepalm_tired": {
        "Torso": (10.0, 3.0, -5.0),
        "Head": (10.0, -6.0, 4.0),
        "RightArm": (48.0, 22.0, 0.0),
        "LeftArm": (10.0, -10.0, 0.0),
    },
    "knock_door_4b": {
        "Torso": (8.0, 0.0, -8.0),
        "Head": (-6.0, 5.0, 8.0),
        "RightArm": (58.0, 20.0, 0.0),
        "LeftArm": (14.0, -10.0, 0.0),
    },
    "look_up_window": {
        "Torso": (-7.0, 0.0, 8.0),
        "Head": (-10.0, 6.0, -10.0),
        "RightArm": (28.0, 20.0, 0.0),
        "LeftArm": (14.0, -14.0, 0.0),
    },
    "shock_shoulders_drop": {
        "Torso": (10.0, 0.0, 0.0),
        "Head": (9.0, -8.0, 0.0),
        "RightArm": (-10.0, 12.0, 0.0),
        "LeftArm": (-8.0, -12.0, 0.0),
    },
}


_AURA_FEEL: dict[str, tuple[float, float, float, float]] = {
    # Crisp 3-4 frame snap with ~12-18% overshoot ported from aura_engine/aura/motion.py
    "snap": (22.0, 0.48, 0.08, 0.09),
    "soft": (12.0, 0.72, 0.05, 0.14),
    "heavy": (14.0, 0.54, 0.10, 0.18),
    "hit": (28.0, 0.46, 0.00, 0.06),
    "slow": (6.0, 0.92, 0.00, 0.10),
    "whip": (20.0, 0.85, 0.00, 0.08),
}
_AURA_LAG: dict[str, float] = {
    # Head leads (-0.05s), torso follows (0.00s), arms arrive last (+0.04..+0.06s)
    "Head": -0.05,
    "Torso": 0.00,
    "RightArm": 0.04,
    "LeftArm": 0.06,
}


def _aura_spring(x: float, w: float, z: float) -> float:
    if x <= 0.0:
        return 0.0
    if z >= 1.0:
        return 1.0 - math.exp(-w * x) * (1.0 + w * x)
    d = w * math.sqrt(max(1e-6, 1.0 - z * z))
    return 1.0 - math.exp(-z * w * x) * (math.cos(d * x) + z * w / d * math.sin(d * x))


def _aura_go(x: float, feel: str = "snap", firm: bool = False) -> float:
    """0 before move -> anticipation -> fast 3-4 frame snap -> 12-18% overshoot -> settle at 1."""
    w, z, back, ln = _AURA_FEEL.get(feel, _AURA_FEEL["snap"])
    if x <= 0.0:
        if firm or x < -ln or not back:
            return 0.0
        return -back * math.sin(math.pi * 0.5 * (1.0 + x / ln)) ** 2
    q = _aura_spring(x, w * (0.85 if firm else 1.0), 1.0 if firm else z)
    return q if (firm or not back) else (q - back * math.exp(-x * 28.0))


def keyframe_acting(char: dict[str, Any], f0: int, f1: int, spec: dict[str, Any], seg_id: str = "") -> None:
    """aura_engine spring physics + joint LAG + bold R6 cartoon poses + emotion pop every 1.0-1.5s."""
    arm = char["arm"]
    ckey = str(char.get("key", ""))
    arm.location = Vector(spec["pos"])
    # FacePlate/R6 head faces local -Y, matching approved Gate 1 apply_relaxed_pose(yaw_deg=0 -> faces -Y camera)
    arm.rotation_euler = Euler((0.0, 0.0, math.radians(float(spec["yaw_deg"]))), "XYZ")
    emo = str(spec.get("emotion", "neutral"))
    prev_emo = str(spec.get("prev_emotion", emo))
    set_face_image(char, emo)
    for td in char["tears"]:
        td.hide_render = not bool(spec.get("tears", False))

    pose_name = str(spec.get("pose") or "")
    if not pose_name:
        hp = spec.get("hand_prop")
        if hp == "cake_and_bag":
            pose_name = "hold_cake_and_bag"
        elif hp == "ramen":
            pose_name = "hold_ramen_cup"
        elif hp == "meal_bowl":
            pose_name = "sit_eat_table"
        else:
            pose_name = "relaxed"
    pose_def = POSE_LIBRARY.get(pose_name, POSE_LIBRARY["relaxed"])

    head_pb = arm.pose.bones["Head"]
    torso_pb = arm.pose.bones["Torso"]
    head_pb.rotation_mode = "XYZ"
    torso_pb.rotation_mode = "XYZ"

    # Bold story-driven head/torso targets (+-15..28 deg turns readable on phone screens!)
    emo_changed = prev_emo != emo
    head_yaw_tgt = math.radians(float(spec.get("look_dx", 0.0)) * 24.0)
    head_pitch_tgt = math.radians(float(spec.get("look_dy", 0.0)) * 20.0)
    feel = "soft" if emo in ("sad", "blush") else "snap"
    if seg_id.startswith("S01") and ckey == "hero":
        head_yaw_tgt += math.radians(20.0)
        head_pitch_tgt += math.radians(-16.0)
        feel = "hit"
    elif seg_id.startswith("S11") or seg_id.startswith("S13"):
        head_yaw_tgt += math.radians(16.0 if ckey == "hero" else -16.0)
        feel = "snap"
    elif emo_changed:
        # Crisp synchronized head/torso pop on emotion change
        head_pitch_tgt += math.radians(10.0 if emo in ("happy", "smug") else (-11.0 if emo in ("shock", "surprised") else 7.0))
        feel = "hit" if emo == "shock" else feel

    h_base = tuple(math.radians(v) for v in pose_def["Head"])
    t_base = tuple(math.radians(v) for v in pose_def["Torso"])
    base_loc = Vector(spec["pos"])
    phase = 0.0 if ckey == "hero" else 1.7
    t_move = 0.04  # crisp 3-4 frame snap right after the cut!

    total_f = max(1, f1 - f0)
    breath_step = max(2, min(4, total_f // 12))
    breath_frames = sorted(set(list(range(f0, f1 + 1, breath_step)) + [f0, min(f1, f0 + 2), min(f1, f0 + 4), min(f1, f0 + 7), min(f1, f0 + 11), f1]))

    # Remove stale DAMPED_TRACK hold constraints before setting pose
    for bn in ("RightArm", "LeftArm"):
        pb = arm.pose.bones.get(bn)
        if pb is not None:
            for c in list(pb.constraints):
                if c.name == "ep01_hold_track":
                    pb.constraints.remove(c)

    is_hold_pose = pose_name in ("hold_cake_and_bag", "hold_ramen_cup", "sit_eat_table")

    for fr in breath_frames:
        t_sec = (fr - f0) / float(config.FPS)
        breath = math.sin(t_sec * 2.35 + phase)
        sway = math.sin(t_sec * 1.45 + phase * 0.7)

        # Joint LAG: head leads (-0.05s) -> torso (0.00s) -> arms (+0.04..+0.06s)
        g_head = _aura_go(t_sec - t_move - _AURA_LAG["Head"], feel)
        g_torso = _aura_go(t_sec - t_move - _AURA_LAG["Torso"], feel)

        # Short pop bounce on emotion change
        pop_z = 0.022 * math.exp(-max(0.0, t_sec - t_move) * 14.0) * math.sin(max(0.0, t_sec - t_move) * 28.0) if emo_changed else 0.0

        # Face-safe head turn + strict pitch clamp (-14 deg up .. +12 deg down so eyes NEVER hide behind hair!)
        h_yaw_d = math.radians(3.4) * sway
        h_pitch_d = math.radians(2.0) * breath
        h_roll_d = math.radians(2.2) * math.sin(t_sec * 1.15 + phase + 0.6)
        h_rx = max(math.radians(-14.0), min(math.radians(12.0), h_base[0] * g_head + head_pitch_tgt * g_head + h_pitch_d))
        head_pb.rotation_euler = (
            h_rx,
            h_base[1] * g_head + h_roll_d + head_yaw_tgt * 0.14 * g_head,
            h_base[2] * g_head + head_yaw_tgt * g_head + h_yaw_d,
        )
        head_pb.keyframe_insert("rotation_euler", frame=fr)

        # Readable torso lean strictly clamped to +-12 deg so torso NEVER covers face
        t_rx = max(math.radians(-12.0), min(math.radians(12.0), t_base[0] * g_torso + math.radians(2.0) * (0.5 + 0.5 * breath)))
        torso_pb.rotation_euler = (
            t_rx,
            t_base[1] * g_torso + math.radians(1.8) * sway,
            t_base[2] * g_torso + head_yaw_tgt * 0.30 * g_torso + math.radians(2.2) * sway,
        )
        torso_pb.keyframe_insert("rotation_euler", frame=fr)

        # Energetic breathing + subtle pop bounce
        arm.location = base_loc + Vector((0.014 * sway, 0.0, 0.016 * (0.5 + 0.5 * breath) + pop_z))
        arm.keyframe_insert("location", frame=fr)

        # Face-safe delayed arm swings on non-hold poses; keep arms clear in opening S01_01
        if not is_hold_pose:
            arm_mult = 0.40 if seg_id == "S01_01" else 1.0
            for bn in ("RightArm", "LeftArm"):
                pb = arm.pose.bones.get(bn)
                if pb is not None and bn in pose_def:
                    pb.rotation_mode = "XYZ"
                    a_base = tuple(math.radians(v) for v in pose_def[bn])
                    g_arm = _aura_go(t_sec - t_move - _AURA_LAG[bn], feel)
                    sgn = 1.0 if bn == "RightArm" else -1.0
                    pb.rotation_euler = (
                        a_base[0] * g_arm * arm_mult + math.radians(2.5) * math.sin(t_sec * 2.1 + phase + sgn * 0.4),
                        a_base[1] * g_arm + math.radians(2.0 * sgn) * (0.5 + 0.5 * breath),
                        a_base[2] * g_arm,
                    )
                    pb.keyframe_insert("rotation_euler", frame=fr)

    if is_hold_pose:
        for bn in ("RightArm", "LeftArm"):
            pb = arm.pose.bones.get(bn)
            if pb is not None:
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = (0.0, 0.0, 0.0)
                if ckey == "girl":
                    for c in list(pb.constraints):
                        pb.constraints.remove(c)
                    pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)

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
) -> list[bpy.types.Object]:
    """Place crisp, camera-readable hand props squarely in front of Torso (-Y, chest/stomach height)."""
    temp_objs: list[bpy.types.Object] = []

    # Reset persistent hand props so they never leak from a previous shot
    for pk in ("cake", "grocery_bag"):
        obj = props.get(pk)
        if obj is not None:
            obj.parent = None
            obj.hide_render = True
            for ch in obj.children_recursive:
                ch.hide_render = True

    def _torso_front_pos(ckey: str, local_x: float, local_y: float, local_z: float) -> Vector:
        arm = chars[ckey]["arm"]
        torso_obj = bpy.data.objects.get(f"{ckey}_Torso")
        if torso_obj is not None:
            t_mn, t_mx = _mesh_world_bbox([torso_obj])
            t_ctr = (t_mn + t_mx) * 0.5
        else:
            t_ctr = arm.matrix_world @ Vector((0.0, 0.0, 0.90))
        yaw = arm.rotation_euler.z
        rot = Matrix.Rotation(yaw, 3, "Z")
        return t_ctr + (rot @ Vector((local_x, local_y, local_z)))

    def _make_part_child(parent: bpy.types.Object, name: str, prim: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat: bpy.types.Material, bevel: float = 0.004) -> bpy.types.Object:
        if prim == "box":
            o = _make_beveled_box(name, size, mat, col, bevel=bevel)
            o.location = Vector(parent.location) + Vector(loc)
        elif prim == "cyl":
            bpy.ops.mesh.primitive_cylinder_add(radius=size[0], depth=size[2], location=tuple(Vector(parent.location) + Vector(loc)))
            o = bpy.context.active_object
            o.name = name
            o.data.materials.append(mat)
            _link_only(o, col)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=size[0], location=tuple(Vector(parent.location) + Vector(loc)))
            o = bpy.context.active_object
            o.name = name
            o.scale = (1.0, size[1], size[2])
            o.data.materials.append(mat)
            _link_only(o, col)
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
        return o

    def _hands_midpoint(ckey: str, frac: float = 1.0, y_fwd: float = 0.0, z_off: float = 0.0) -> Vector:
        bpy.context.view_layer.update()
        arm = chars[ckey]["arm"]
        pts = []
        for bn in ("RightArm", "LeftArm"):
            pb = arm.pose.bones.get(bn)
            if pb is not None:
                p_local = pb.tail if frac >= 0.999 else pb.head.lerp(pb.tail, frac)
                pts.append(arm.matrix_world @ p_local)
        if pts:
            mid = sum(pts, Vector((0.0, 0.0, 0.0))) / float(len(pts))
            yaw = arm.rotation_euler.z
            rot = Matrix.Rotation(yaw, 3, "Z")
            return mid + (rot @ Vector((0.0, y_fwd, z_off)))
        return _torso_front_pos(ckey, 0.0, -0.32 + y_fwd, 0.02 + z_off)

    # Remove stale DAMPED_TRACK hold constraints from previous shot before wiring new targets
    for ch in chars.values():
        arm_o = ch["arm"]
        for bn in ("RightArm", "LeftArm"):
            pb = arm_o.pose.bones.get(bn)
            if pb is not None:
                for c in list(pb.constraints):
                    if c.name == "ep01_hold_track":
                        pb.constraints.remove(c)

    def _attach_arm_damped_track(ckey: str, prop_obj: bpy.types.Object, half_w_x: float, y_off: float = 0.0, z_off: float = -0.01) -> None:
        arm_o = chars[ckey]["arm"]
        if ckey == "girl":
            # Girl's rig pulls arms behind torso under DAMPED_TRACK; keep clean rest pose visible in front.
            for bn in ("RightArm", "LeftArm"):
                pb = arm_o.pose.bones.get(bn)
                if pb is not None:
                    for c in list(pb.constraints):
                        pb.constraints.remove(c)
                    pb.rotation_euler = (0.0, 0.0, 0.0)
                    pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            bpy.context.view_layer.update()
            print("[ARM_TRACK] girl: SKIPPED (clean rest pose, constraints removed)", flush=True)
            return
        yaw = arm_o.rotation_euler.z
        rot = Matrix.Rotation(yaw, 3, "Z")
        targets: dict[str, bpy.types.Object] = {}
        # RightArm is at character -X (viewer-left), LeftArm is at character +X (viewer-right)
        for bn, sx in (("RightArm", -half_w_x), ("LeftArm", half_w_x)):
            emp = bpy.data.objects.new(f"tmp_grip_{ckey}_{bn}", None)
            emp.empty_display_type = "PLAIN_AXES"
            emp.empty_display_size = 0.03
            emp.location = prop_obj.location + (rot @ Vector((sx, y_off, z_off)))
            _link_only(emp, col)
            emp.parent = prop_obj
            emp.matrix_parent_inverse = prop_obj.matrix_world.inverted()
            temp_objs.append(emp)
            targets[bn] = emp
            pb = arm_o.pose.bones.get(bn)
            if pb is not None:
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = (0.0, 0.0, 0.0)
                con = pb.constraints.new("DAMPED_TRACK")
                con.name = "ep01_hold_track"
                con.target = emp
                con.influence = 0.55

                torso_obj = bpy.data.objects.get(f"{ckey}_Torso")
                arm_mesh = bpy.data.objects.get(f"{ckey}_{bn}")
                t_top = _mesh_world_bbox([torso_obj])[1].z if torso_obj is not None else 99.0

                best_axis = None
                best_score = -999.0
                for cand_axis in ("TRACK_Y", "TRACK_NEGATIVE_Y"):
                    con.track_axis = cand_axis
                    bpy.context.view_layer.update()
                    head_w = arm_o.matrix_world @ pb.head
                    tail_w = arm_o.matrix_world @ pb.tail
                    vec = tail_w - head_w
                    down_dot = vec.normalized().dot(Vector((0.0, 0.0, -1.0))) if vec.length > 1e-5 else -1.0
                    below_ok = tail_w.z < (head_w.z - 0.10)
                    a_top = _mesh_world_bbox([arm_mesh])[1].z if arm_mesh is not None else -99.0
                    mesh_ok = True if ckey == "hero" else (a_top <= (t_top + 0.09))
                    if below_ok and mesh_ok and down_dot > best_score:
                        best_score = down_dot
                        best_axis = cand_axis
                    print(
                        f"[ARM_TRACK_TRY] {ckey}:{bn} axis={cand_axis} "
                        f"head_z={head_w.z:.3f} tail_z={tail_w.z:.3f} down_dot={down_dot:+.2f} "
                        f"arm_top={a_top:.3f} torso_top={t_top:.3f} ok={below_ok and mesh_ok}",
                        flush=True,
                    )

                if best_axis is not None:
                    con.track_axis = best_axis
                    print(f"[ARM_TRACK] {ckey}:{bn} selected={best_axis} down_dot={best_score:+.2f}", flush=True)
                else:
                    # Safety fallback: remove constraint and leave clean relaxed arm pose (never wings!)
                    pb.constraints.remove(con)
                    sgn_s = 1.0 if bn == "RightArm" else -1.0
                    pb.rotation_euler = Euler((math.radians(4.0), math.radians(sgn_s * 5.0), 0.0), "XYZ")
                    print(f"[ARM_TRACK] {ckey}:{bn} FALLBACK relaxed (neither axis kept arm below shoulder)", flush=True)

        bpy.context.view_layer.update()
        char_fwd_w = (arm_o.matrix_world.to_3x3() @ Vector((0.0, -1.0, 0.0))).normalized()
        for bn, emp in targets.items():
            pb = arm_o.pose.bones.get(bn)
            if pb is None:
                continue
            head_w = arm_o.matrix_world @ pb.head
            tail_w = arm_o.matrix_world @ pb.tail
            tgt_w = emp.matrix_world.translation
            fwd_proj = (tail_w - head_w).dot(char_fwd_w)
            below_ok = tail_w.z < (head_w.z - 0.10)
            fwd_ok = fwd_proj > 0.04
            dist = (tail_w - tgt_w).length
            tag = "PASS" if (below_ok and fwd_ok) else "RELAXED"
            print(
                f"[ARM_CHECK:{ckey}:{bn}] head_z={head_w.z:.3f} tail_z={tail_w.z:.3f} "
                f"fwd={fwd_proj:+.3f} dist={dist:.3f} ({tag})",
                flush=True,
            )

    # 1) Girl holds crisp instant ramen cup in ONE hand (RightArm), LeftArm relaxed at rest pose (S13 & S22_FB_TOP)
    g_spec = (shot_actors or {}).get("girl", {})
    if g_spec.get("hand_prop") == "ramen":
        g_arm = chars["girl"]["arm"]
        char_fwd_w = (g_arm.matrix_world.to_3x3() @ Vector((0.0, -1.0, 0.0))).normalized()

        # Remove all constraints on both girl arms and reset LeftArm to pure rest pose
        for bn in ("LeftArm", "RightArm"):
            pb_g = g_arm.pose.bones.get(bn)
            if pb_g is not None:
                for c in list(pb_g.constraints):
                    pb_g.constraints.remove(c)
                pb_g.location = (0.0, 0.0, 0.0)
                pb_g.rotation_mode = "XYZ"
                pb_g.rotation_euler = (0.0, 0.0, 0.0)
                pb_g.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        bpy.context.view_layer.update()

        def _find_girl_rarm_mesh() -> bpy.types.Object | None:
            for ch in g_arm.children_recursive:
                if ch.type == "MESH" and ("rightarm" in ch.name.lower() or "right arm" in ch.name.lower()):
                    return ch
            return None

        def _eval_mesh_bbox_world(obj: bpy.types.Object) -> tuple[Vector, Vector, list[Vector]]:
            dg = bpy.context.evaluated_depsgraph_get()
            oe = obj.evaluated_get(dg)
            corners = [oe.matrix_world @ Vector(c) for c in oe.bound_box]
            xs, ys, zs = [p.x for p in corners], [p.y for p in corners], [p.z for p in corners]
            return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs))), corners

        def _top_inner_shoulder_pt(corners: list[Vector], torso_ctr: Vector) -> Vector:
            max_z = max(p.z for p in corners)
            top_pts = [p for p in corners if p.z >= max_z - 0.05]
            top_pts.sort(key=lambda p: abs(p.x - torso_ctr.x))
            return top_pts[0].copy()

        r_pb = g_arm.pose.bones.get("RightArm")
        r_mesh = _find_girl_rarm_mesh()
        torso_obj = next(
            (ch for ch in g_arm.children_recursive if ch.type == "MESH" and "torso" in ch.name.lower()),
            None,
        )
        pos = _torso_front_pos("girl", -0.22, -0.26, 0.01)

        if r_pb is not None and r_mesh is not None:
            rest_bmin, rest_bmax, rest_corners = _eval_mesh_bbox_world(r_mesh)
            rest_ctr = (rest_bmin + rest_bmax) * 0.5
            if torso_obj is not None:
                tbmin, tbmax, _ = _eval_mesh_bbox_world(torso_obj)
                torso_ctr_w = (tbmin + tbmax) * 0.5
            else:
                torso_ctr_w = g_arm.matrix_world.translation.copy()
            shoulder_rest_w = _top_inner_shoulder_pt(rest_corners, torso_ctr_w)
            inward_w = torso_ctr_w - rest_ctr
            inward_w.z = 0.0
            inward_w = inward_w.normalized() if inward_w.length > 1e-5 else Vector((1.0, 0.0, 0.0))

            # Step 1: pick best 24° forward axis
            ang = math.radians(24.0)
            candidates = [
                (ang, 0.0, 0.0),
                (-ang, 0.0, 0.0),
                (0.0, ang, 0.0),
                (0.0, -ang, 0.0),
                (0.0, 0.0, ang),
                (0.0, 0.0, -ang),
            ]
            best_euler = None
            best_fwd = -999.0
            for cand in candidates:
                r_pb.location = (0.0, 0.0, 0.0)
                r_pb.rotation_mode = "XYZ"
                r_pb.rotation_euler = cand
                bpy.context.view_layer.update()
                bmin, bmax, _ = _eval_mesh_bbox_world(r_mesh)
                ctr = (bmin + bmax) * 0.5
                fwd_delta = (ctr - rest_ctr).dot(char_fwd_w)
                shoulder_ok = bmax.z <= (rest_bmax.z + 0.08)
                deg_t = tuple(round(math.degrees(a), 1) for a in cand)
                print(
                    f"[GIRL_RARM_TRY] euler_deg={deg_t} fwd_delta={fwd_delta:+.3f} "
                    f"top_z={bmax.z:.3f} rest_top_z={rest_bmax.z:.3f} ok={shoulder_ok}",
                    flush=True,
                )
                if shoulder_ok and fwd_delta > best_fwd:
                    best_fwd = fwd_delta
                    best_euler = cand

            if best_euler is not None and best_fwd > 0.01:
                # Step 2: add gentle ~12° inward tilt toward chest center so ramen cup stays inside S13 frame
                in_ang = math.radians(12.0)
                fwd_axis = next(i for i, v in enumerate(best_euler) if abs(v) > 1e-5)
                final_euler = best_euler
                best_in = -999.0
                for ax in (0, 1, 2):
                    if ax == fwd_axis:
                        continue
                    for sgn in (1.0, -1.0):
                        e_list = list(best_euler)
                        e_list[ax] += sgn * in_ang
                        cand_in = (e_list[0], e_list[1], e_list[2])
                        r_pb.rotation_euler = cand_in
                        bpy.context.view_layer.update()
                        bmin_i, bmax_i, corners_i = _eval_mesh_bbox_world(r_mesh)
                        low_i = sorted(corners_i, key=lambda p: p.z)[:2]
                        hand_i = (low_i[0] + low_i[1]) * 0.5
                        in_delta = (hand_i - rest_ctr).dot(inward_w)
                        if bmax_i.z <= (rest_bmax.z + 0.10) and in_delta > best_in:
                            best_in = in_delta
                            final_euler = cand_in

                # Step 3: apply final rotation and compensate shoulder pivot gap via pb.location
                r_pb.location = (0.0, 0.0, 0.0)
                r_pb.rotation_euler = final_euler
                bpy.context.view_layer.update()
                _, _, rot_corners = _eval_mesh_bbox_world(r_mesh)
                shoulder_rot_w = _top_inner_shoulder_pt(rot_corners, torso_ctr_w)
                delta_w = shoulder_rest_w - shoulder_rot_w
                bone_to_world = (g_arm.matrix_world @ r_pb.bone.matrix_local).to_3x3()
                r_pb.location = bone_to_world.inverted() @ delta_w
                bpy.context.view_layer.update()

                # Step 4: seat ramen cup at the lower front edge (hand) of the compensated arm
                _, _, win_corners = _eval_mesh_bbox_world(r_mesh)
                shoulder_chk_w = _top_inner_shoulder_pt(win_corners, torso_ctr_w)
                gap_after = (shoulder_rest_w - shoulder_chk_w).length
                hand_sorted = sorted(win_corners, key=lambda p: p.dot(char_fwd_w) - 0.85 * p.z, reverse=True)
                hand_pt = (hand_sorted[0] + hand_sorted[1]) * 0.5
                pos = hand_pt + Vector((0.0, 0.0, 0.12))
                deg_w = tuple(round(math.degrees(a), 1) for a in final_euler)
                print(
                    f"[GIRL_RARM_WIN] euler_deg={deg_w} fwd_delta={best_fwd:+.3f} "
                    f"shoulder_gap_before={(delta_w.length):.3f}m after={gap_after:.3f}m "
                    f"hand=({hand_pt.x:.2f},{hand_pt.y:.2f},{hand_pt.z:.2f})",
                    flush=True,
                )
            else:
                r_pb.location = (0.0, 0.0, 0.0)
                r_pb.rotation_euler = (0.0, 0.0, 0.0)
                bpy.context.view_layer.update()
                print("[GIRL_RARM_WIN] FALLBACK rest pose (0, 0, 0)", flush=True)

        cup_m = make_bsdf_mat("held_ramen_cup_m", (0.98, 0.96, 0.92, 1.0), roughness=0.45)
        band_m = make_bsdf_mat("held_ramen_band_m", (0.92, 0.24, 0.16, 1.0), roughness=0.40)
        lid_m = make_bsdf_mat("held_ramen_lid_m", (0.98, 0.78, 0.22, 1.0), roughness=0.35)
        chop_m = make_bsdf_mat("held_chop_m", (0.76, 0.56, 0.34, 1.0), roughness=0.68)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.072, depth=0.145, location=pos)
        cup = bpy.context.active_object
        cup.name = "held_ramen_cup"
        cup.data.materials.append(cup_m)
        _link_only(cup, col)
        band = _make_part_child(cup, "held_ramen_band", "cyl", (0.0, 0.0, 0.0), (0.0745, 0.0745, 0.056), band_m)
        lid = _make_part_child(cup, "held_ramen_lid", "cyl", (0.0, 0.0, 0.076), (0.077, 0.077, 0.014), lid_m)
        ch1 = _make_part_child(cup, "held_ramen_chop", "box", (0.025, 0.0, 0.105), (0.010, 0.010, 0.14), chop_m, bevel=0.002)
        ch1.rotation_euler = (math.radians(12.0), math.radians(-18.0), 0.0)
        chars["girl"]["attach_to_bone"](cup, "Torso")
        temp_objs.extend([cup, band, lid, ch1])
        print(f"[PROP_POS:girl:ramen] ({pos.x:.2f}, {pos.y:.2f}, {pos.z:.2f})", flush=True)

    # 2) Hero holds cake box visibly in front of his chest + kraft grocery bag at right side (S13)
    h_spec = (shot_actors or {}).get("hero", {})
    if h_spec.get("hand_prop") == "cake_and_bag":
        c_pos = _torso_front_pos("hero", -0.02, -0.30, 0.02)
        box_m = make_bsdf_mat("held_cake_box_m", (0.98, 0.96, 0.93, 1.0), roughness=0.48)
        rib_m = make_bsdf_mat("held_cake_rib_m", (0.90, 0.22, 0.34, 1.0), roughness=0.35)
        berry_m = make_bsdf_mat("held_cake_berry_m", (0.94, 0.16, 0.22, 1.0), roughness=0.28)
        cake_box = _make_beveled_box("held_cake_box", (0.30, 0.24, 0.14), box_m, col, bevel=0.012)
        cake_box.location = c_pos
        cake_box.rotation_euler = (0.0, 0.0, chars["hero"]["arm"].rotation_euler.z)
        rx = _make_part_child(cake_box, "held_cake_rib_x", "box", (0.0, 0.0, 0.005), (0.31, 0.032, 0.148), rib_m, bevel=0.003)
        ry = _make_part_child(cake_box, "held_cake_rib_y", "box", (0.0, 0.0, 0.005), (0.032, 0.25, 0.148), rib_m, bevel=0.003)
        berry = _make_part_child(cake_box, "held_cake_berry", "sphere", (0.0, -0.02, 0.095), (0.036, 1.0, 1.05), berry_m)
        chars["hero"]["attach_to_bone"](cake_box, "Torso")
        temp_objs.extend([cake_box, rx, ry, berry])

        # Kraft paper grocery bag tucked snugly beside hero's right side (viewer-left, clear of girl!)
        b_pos = _torso_front_pos("hero", -0.26, -0.22, -0.02)
        bag_m = make_bsdf_mat("held_bag_kraft_m", (0.76, 0.57, 0.36, 1.0), roughness=0.86)
        leaf_m = make_bsdf_mat("held_bag_green_m", (0.34, 0.72, 0.34, 1.0), roughness=0.62)
        bag = _make_beveled_box("held_grocery_bag", (0.20, 0.15, 0.28), bag_m, col, bevel=0.010)
        bag.location = b_pos
        bag.rotation_euler = (0.0, math.radians(-5.0), chars["hero"]["arm"].rotation_euler.z)
        gr1 = _make_part_child(bag, "held_bag_veg1", "cyl", (-0.03, 0.0, 0.175), (0.024, 0.024, 0.10), leaf_m)
        gr2 = _make_part_child(bag, "held_bag_veg2", "cyl", (0.035, 0.01, 0.165), (0.020, 0.020, 0.085), leaf_m)
        chars["hero"]["attach_to_bone"](bag, "Torso")
        temp_objs.extend([bag, gr1, gr2])
        _attach_arm_damped_track("hero", cake_box, half_w_x=0.24, y_off=0.0, z_off=-0.02)
        # Slightly lower hero's LeftArm in S13 so the sleeve doesn't stick out like a stiff vertical board
        h_arm_o = chars["hero"]["arm"]
        l_pb = h_arm_o.pose.bones.get("LeftArm")
        l_con = l_pb.constraints.get("ep01_hold_track") if l_pb is not None else None
        if l_con is not None:
            l_con.influence = 0.42
            if l_con.target is not None:
                l_con.target.location = l_con.target.location + Vector((0.0, 0.0, -0.075))
            bpy.context.view_layer.update()
        print(f"[PROP_POS:hero:cake_and_bag] cake=({c_pos.x:.2f},{c_pos.y:.2f},{c_pos.z:.2f}) bag=({b_pos.x:.2f},{b_pos.y:.2f},{b_pos.z:.2f})", flush=True)

    # 3) Hero holds warm ceramic bowl of rice & curry visibly in front of chest (S22_FB_BOT)
    elif h_spec.get("hand_prop") == "meal_bowl":
        m_pos = _torso_front_pos("hero", 0.0, -0.29, 0.04)
        bowl_m = make_bsdf_mat("held_bowl_m", (0.22, 0.24, 0.30, 1.0), roughness=0.38)
        rice_m = make_bsdf_mat("held_rice_m", (0.98, 0.96, 0.92, 1.0), roughness=0.72)
        curry_m = make_bsdf_mat("held_curry_m", (0.78, 0.44, 0.14, 1.0), roughness=0.34)
        chop_m = make_bsdf_mat("held_meal_chop_m", (0.78, 0.58, 0.36, 1.0), roughness=0.65)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.118, depth=0.094, location=m_pos)
        bowl = bpy.context.active_object
        bowl.name = "held_meal_bowl"
        bowl.data.materials.append(bowl_m)
        _link_only(bowl, col)
        rice = _make_part_child(bowl, "held_meal_rice", "cyl", (-0.022, 0.0, 0.048), (0.094, 0.094, 0.020), rice_m)
        curry = _make_part_child(bowl, "held_meal_curry", "cyl", (0.028, 0.0, 0.050), (0.074, 0.074, 0.018), curry_m)
        ch = _make_part_child(bowl, "held_meal_chop", "box", (0.045, -0.02, 0.088), (0.010, 0.010, 0.15), chop_m, bevel=0.002)
        ch.rotation_euler = (math.radians(52.0), math.radians(-18.0), 0.0)
        chars["hero"]["attach_to_bone"](bowl, "Torso")
        temp_objs.extend([bowl, rice, curry, ch])
        _attach_arm_damped_track("hero", bowl, half_w_x=0.24, y_off=0.0, z_off=-0.01)
        print(f"[PROP_POS:hero:meal_bowl] ({m_pos.x:.2f}, {m_pos.y:.2f}, {m_pos.z:.2f})", flush=True)

    return temp_objs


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


def apply_relaxed_pose(
    char: dict[str, Any],
    yaw_deg: float = 0.0,
    torso_twist_deg: float = 0.0,
    head_tilt_deg: float = 0.0,
    head_nod_deg: float = 0.0,
    arm_spread_deg: float = 8.0,
    arm_fwd_deg: float = 5.0,
) -> None:
    """Natural relaxed Tsumazi idle pose (never stiff toy-soldier arms straight down)."""
    arm = char["arm"]
    arm.rotation_euler = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ")

    torso_pb = arm.pose.bones.get("Torso")
    if torso_pb:
        torso_pb.rotation_mode = "XYZ"
        torso_pb.rotation_euler = Euler((math.radians(2.0), 0.0, math.radians(torso_twist_deg)), "XYZ")

    head_pb = arm.pose.bones.get("Head")
    if head_pb:
        head_pb.rotation_mode = "XYZ"
        head_pb.rotation_euler = Euler((math.radians(head_nod_deg), math.radians(head_tilt_deg), math.radians(-torso_twist_deg * 0.6)), "XYZ")

    # RightArm is at -X, LeftArm is at +X in rest pose facing -Y
    for bn, sgn in (("RightArm", -1.0), ("LeftArm", 1.0)):
        pb = arm.pose.bones.get(bn)
        if pb:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((math.radians(arm_fwd_deg), math.radians(-sgn * arm_spread_deg), 0.0), "XYZ")
    bpy.context.view_layer.update()


def _raycast_floor_z(x: float, y: float, z_start: float = 1.6) -> float | None:
    """Cast straight down ignoring characters/fx to detect real interior floor Z."""
    deps = bpy.context.evaluated_depsgraph_get()
    hit, loc, _norm, _idx, obj, _mat = bpy.context.scene.ray_cast(deps, Vector((x, y, z_start)), Vector((0.0, 0.0, -1.0)), distance=3.0)
    if hit and obj is not None:
        return float(loc.z)
    return None


def _check_camera_clearance(
    cam_pos: Vector,
    target: Vector,
    loc_name: str,
    min_dist: float = 2.45,
) -> tuple[Vector, Vector, float]:
    """Find an unblocked camera sightline >= min_dist around target (NO shoving actors into walls!).

    Tests nominal angle first, then rotates around Z (±25°, ±50°, ±75°, ±110°, 180°).
    Returns (cam_pos, actor_shift, cam_azimuth_deg_from_minus_y).
    """
    deps = bpy.context.evaluated_depsgraph_get()
    base_vec = cam_pos - target
    base_xy = Vector((base_vec.x, base_vec.y, 0.0))
    dist = max(min_dist, base_xy.length)
    z_off = base_vec.z
    if base_xy.length < 1e-3:
        base_dir_xy = Vector((0.0, -1.0, 0.0))
    else:
        base_dir_xy = base_xy.normalized()

    best_pos = cam_pos
    best_dist = -1.0
    best_ang = 0.0
    for ang_deg in (0.0, 25.0, -25.0, 50.0, -50.0, 75.0, -75.0, 110.0, -110.0, 180.0):
        rot = Matrix.Rotation(math.radians(ang_deg), 3, "Z")
        dir_xy = (rot @ base_dir_xy).normalized()
        cand_pos = Vector((target.x + dir_xy.x * dist, target.y + dir_xy.y * dist, target.z + z_off))
        ray_vec = cand_pos - target
        ray_len = ray_vec.length
        hit, loc, _norm, _idx, obj, _mat = bpy.context.scene.ray_cast(deps, target, ray_vec.normalized(), distance=ray_len)
        clear_d = (loc - target).length if (hit and obj is not None) else ray_len
        if clear_d >= min_dist:
            # Compute azimuth from -Y so actors face this camera cleanly
            az_deg = math.degrees(math.atan2(dir_xy.x, -dir_xy.y))
            if ang_deg == 0.0:
                print(f"[CAM_CHECK:{loc_name}] Clear sightline ang=0 cam=({cand_pos.x:.2f},{cand_pos.y:.2f},{cand_pos.z:.2f}) target=({target.x:.2f},{target.y:.2f},{target.z:.2f}) dist={ray_len:.2f}m")
            else:
                print(f"[CAM_CHECK:{loc_name}] Rotated clear sightline ang={ang_deg:+.0f}deg cam=({cand_pos.x:.2f},{cand_pos.y:.2f},{cand_pos.z:.2f}) target=({target.x:.2f},{target.y:.2f},{target.z:.2f}) dist={ray_len:.2f}m")
            return cand_pos, Vector((0.0, 0.0, 0.0)), az_deg
        if clear_d > best_dist:
            best_dist = clear_d
            best_pos = target + ray_vec.normalized() * max(1.15, clear_d - 0.30)
            best_ang = math.degrees(math.atan2(dir_xy.x, -dir_xy.y))

    print(
        f"[CAM_CHECK:{loc_name}] Best fallback sightline clear={best_dist:.2f}m "
        f"cam=({best_pos.x:.2f},{best_pos.y:.2f},{best_pos.z:.2f}) target=({target.x:.2f},{target.y:.2f},{target.z:.2f})"
    )
    return best_pos, Vector((0.0, 0.0, 0.0)), best_ang


def _make_room_tex_mat(
    name: str,
    fname: str,
    fallback_rgba: tuple[float, float, float, float],
    roughness: float = 0.78,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Base Color"].default_value = fallback_rgba
    p = config.TEXTURES_DIR / "rooms" / fname
    if p.is_file():
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(p), check_existing=True)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    elif emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = fallback_rgba
        bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_uv_quad(
    name: str,
    w: float,
    h: float,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    loc: tuple[float, float, float],
    horizontal: bool = False,
) -> bpy.types.Object:
    """Create a razor-sharp UV-mapped quad facing -Y (vertical) or +Z (horizontal floor/rug)."""
    hw, hh = w * 0.5, h * 0.5
    if horizontal:
        verts = [(-hw, -hh, 0.0), (hw, -hh, 0.0), (hw, hh, 0.0), (-hw, hh, 0.0)]
    else:
        verts = [(-hw, 0.0, -hh), (hw, 0.0, -hh), (hw, 0.0, hh), (-hw, 0.0, hh)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], [(0, 1, 2, 3)])
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for i, uv in enumerate(uvs):
        uv_layer.data[i].uv = uv
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.data.materials.append(mat)
    _link_only(obj, col)
    return obj


def _add_potted_plant(
    prefix: str,
    x: float,
    y: float,
    z_base: float,
    scale: float,
    col: bpy.types.Collection,
    pot_mat: bpy.types.Material,
    leaf_mat: bpy.types.Material,
    leaf2_mat: bpy.types.Material,
) -> None:
    pot_h = 0.22 * scale
    pot = _make_beveled_box(f"{prefix}_pot", (0.18 * scale, 0.18 * scale, pot_h), pot_mat, col, bevel=0.025 * scale)
    pot.location = (x, y, z_base + pot_h * 0.5)
    for i, (ox, oy, oz, r, m) in enumerate((
        (0.0, 0.0, 0.13, 0.12, leaf_mat),
        (-0.08, -0.04, 0.16, 0.09, leaf2_mat),
        (0.08, 0.03, 0.18, 0.095, leaf_mat),
        (0.02, -0.06, 0.24, 0.085, leaf2_mat),
    )):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r * scale, location=(x + ox * scale, y + oy * scale, z_base + pot_h + oz * scale))
        lf = bpy.context.active_object
        lf.name = f"{prefix}_leaf_{i}"
        lf.scale = (1.15, 0.95, 0.85)
        lf.data.materials.append(m)
        _link_only(lf, col)


def _add_framed_poster(
    name: str,
    fname: str,
    w: float,
    h: float,
    loc: tuple[float, float, float],
    frame_mat: bpy.types.Material,
    col: bpy.types.Collection,
    emission: float = 0.08,
) -> None:
    fr = _make_beveled_box(f"{name}_fr", (w + 0.045, 0.026, h + 0.045), frame_mat, col, bevel=0.006)
    fr.location = loc
    mat = _make_room_tex_mat(f"{name}_mat", fname, (0.92, 0.86, 0.82, 1.0), roughness=0.72, emission_strength=emission)
    _make_uv_quad(f"{name}_art", w, h, mat, col, (loc[0], loc[1] - 0.015, loc[2]))


def _add_soft_light(name: str, ltype: str, energy: float, color: tuple[float, float, float], loc: tuple[float, float, float], col: bpy.types.Collection, size: float = 0.5) -> None:
    ld = bpy.data.lights.new(name, type=ltype)
    ld.energy = float(energy)
    ld.color = color
    if ltype == "AREA":
        ld.size = float(size)
    elif ltype == "POINT":
        ld.shadow_soft_size = float(size)
    if hasattr(ld, "use_shadow"):
        ld.use_shadow = False  # fast EEVEE Next rendering for cozy accent lights
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    _link_only(lo, col)


def dress_cozy_rooms(location_key: str, col: bpy.types.Collection, env_objs: list[bpy.types.Object]) -> None:
    """Build bright, dense, textured @tsumazi-style backdrops squarely inside the 9:16 camera frustum."""
    oak_light = make_bsdf_mat("cozy_oak_light", (0.82, 0.66, 0.48, 1.0), roughness=0.68)
    cream_mat = make_bsdf_mat("cozy_cream", (0.97, 0.94, 0.89, 1.0), roughness=0.65)
    white_mat = make_bsdf_mat("cozy_white", (0.99, 0.98, 0.96, 1.0), roughness=0.58)
    mint_mat = make_bsdf_mat("cozy_mint", (0.76, 0.90, 0.84, 1.0), roughness=0.56)
    frame_wood = make_bsdf_mat("cozy_frame_wood", (0.58, 0.41, 0.27, 1.0), roughness=0.62)
    brass_mat = make_bsdf_mat("cozy_brass", (0.92, 0.76, 0.40, 1.0), roughness=0.28, metallic=0.85)
    pot_mat = make_bsdf_mat("cozy_terracotta", (0.82, 0.50, 0.36, 1.0), roughness=0.78)
    leaf_mat = make_bsdf_mat("cozy_leaf1", (0.34, 0.64, 0.38, 1.0), roughness=0.66)
    leaf2_mat = make_bsdf_mat("cozy_leaf2", (0.48, 0.76, 0.44, 1.0), roughness=0.64)
    bulb_mat = make_bsdf_mat("cozy_warm_bulb", (1.0, 0.92, 0.70, 1.0), roughness=0.22, emission=(1.0, 0.86, 0.54, 1.0), emission_strength=4.6)
    floor_mat = _make_room_tex_mat("cozy_floor_oak", "wood_oak_light.png", (0.84, 0.68, 0.50, 1.0), roughness=0.62)
    pastel_accents = (
        (0.94, 0.54, 0.56, 1.0),
        (0.48, 0.70, 0.92, 1.0),
        (0.56, 0.80, 0.62, 1.0),
        (0.98, 0.82, 0.46, 1.0),
        (0.82, 0.64, 0.88, 1.0),
    )

    # Re-tint any imported flat grey table slab in bedroom/kitchen foreground to warm light honey-oak wood
    if location_key in ("bedroom", "kitchen"):
        warm_tbl_mat = make_bsdf_mat("cozy_warm_table", (0.76, 0.58, 0.39, 1.0), roughness=0.52)
        for eo in env_objs:
            if eo.type != "MESH" or not eo.data or not eo.data.vertices:
                continue
            pts = [eo.matrix_world @ v.co for v in eo.data.vertices]
            z0 = min(p.z for p in pts)
            z1 = max(p.z for p in pts)
            w = max(p.x for p in pts) - min(p.x for p in pts)
            # Target foreground table/desk slabs (waist height ~0.45..0.95m)
            if 0.35 <= z1 <= 1.05 and (z1 - z0) <= 0.85 and 0.45 <= w <= 2.4:
                eo.data.materials.clear()
                eo.data.materials.append(warm_tbl_mat)

    if location_key == "bedroom":
        cx, wy = 1.41, 1.72
        # Bright light oak floor cleanly above any grey imported floor + pastel striped wallpaper wall
        _make_uv_quad("bed_bright_floor", 4.8, 5.6, floor_mat, col, (cx, 0.15, 0.014), horizontal=True)
        wall_mat = _make_room_tex_mat("bed_wall_mat", "wall_bedroom_pastel.png", (0.97, 0.92, 0.86, 1.0), roughness=0.88, emission_strength=0.14)
        _make_uv_quad("bed_bright_wall", 3.4, 3.0, wall_mat, col, (cx, wy, 1.50))
        # Cozy pastel rug under characters
        rug = _make_beveled_box("bed_cozy_rug", (1.75, 1.25, 0.012), make_bsdf_mat("bed_rug_mat", (0.92, 0.84, 0.78, 1.0), roughness=0.94), col, bevel=0.006)
        rug.location = (cx, 0.55, 0.020)

        # Bright sunlit window with anime sky & curtains on viewer-right side
        win_sky = _make_room_tex_mat("bed_win_sky", "window_sky.png", (0.76, 0.88, 1.0, 1.0), roughness=0.4, emission_strength=1.65)
        _make_uv_quad("bed_window_pane", 0.78, 1.06, win_sky, col, (cx + 0.44, wy - 0.02, 1.66))
        for bx, bw, bh, bz in (
            (cx + 0.44, 0.86, 0.05, 2.20),
            (cx + 0.44, 0.86, 0.05, 1.12),
            (cx + 0.03, 0.05, 1.12, 1.66),
            (cx + 0.85, 0.05, 1.12, 1.66),
            (cx + 0.44, 0.026, 1.06, 1.66),
            (cx + 0.44, 0.78, 0.026, 1.66),
        ):
            m = _make_beveled_box(f"bed_mullion_{bx:.2f}_{bz:.2f}", (bw, 0.04, bh), white_mat, col, bevel=0.004)
            m.location = (bx, wy - 0.03, bz)
        # Soft cream curtains flanking window
        curt_mat = make_bsdf_mat("bed_curtain", (0.98, 0.94, 0.88, 1.0), roughness=0.88)
        for side in (-1.0, 1.0):
            cu = _make_beveled_box(f"bed_curtain_{'L' if side < 0 else 'R'}", (0.16, 0.06, 1.24), curt_mat, col, bevel=0.02)
            cu.location = (cx + 0.44 + side * 0.48, wy - 0.06, 1.64)
        _add_soft_light("CozyBedWindowGlow", "AREA", 75.0, (1.0, 0.92, 0.76), (cx + 0.44, wy - 0.18, 1.72), col, size=0.9)

        # 3 vibrant framed posters + wall calendar directly inside 9:16 frustum
        _add_framed_poster("bed_poster_city", "poster_city.png", 0.34, 0.45, (cx - 0.42, wy - 0.02, 1.98), frame_wood, col, emission=0.14)
        _add_framed_poster("bed_poster_cat", "poster_cat.png", 0.28, 0.36, (cx - 0.06, wy - 0.02, 2.04), white_mat, col, emission=0.12)
        _add_framed_poster("bed_poster_sun", "poster_sunset.png", 0.28, 0.36, (cx - 0.78, wy - 0.02, 1.56), white_mat, col, emission=0.14)
        _add_framed_poster("bed_calendar", "calendar_wall.png", 0.22, 0.28, (cx - 0.12, wy - 0.02, 1.54), white_mat, col, emission=0.10)

        # Floating wooden shelf packed with colorful books, mug, alarm clock & plant
        shelf = _make_beveled_box("bed_shelf_1", (0.98, 0.20, 0.036), oak_light, col, bevel=0.006)
        shelf.location = (cx - 0.34, wy - 0.10, 1.24)
        for bi in range(6):
            bk = _make_beveled_box(f"bed_book_{bi}", (0.048, 0.14, 0.18 + (bi % 3) * 0.028), make_bsdf_mat(f"bed_bk_{bi}", pastel_accents[bi % len(pastel_accents)], roughness=0.72), col, bevel=0.004)
            bk.location = (cx - 0.74 + bi * 0.058, wy - 0.10, 1.35 + (bi % 3) * 0.014)
        mug = _make_beveled_box("bed_mug", (0.075, 0.075, 0.088), cream_mat, col, bevel=0.018)
        mug.location = (cx - 0.26, wy - 0.10, 1.30)
        alarm = _make_beveled_box("bed_alarm", (0.09, 0.05, 0.09), make_bsdf_mat("bed_alarm_m", (0.96, 0.74, 0.68, 1.0), roughness=0.45), col, bevel=0.02)
        alarm.location = (cx - 0.10, wy - 0.10, 1.30)
        _add_potted_plant("bed_shelf_plant", cx + 0.05, wy - 0.10, 1.26, 0.62, col, pot_mat, leaf_mat, leaf2_mat)

        # Warm glowing fairy-light string across upper wall
        for li in range(11):
            lx = cx - 0.90 + li * 0.18
            lz = 2.34 - math.sin((li / 10.0) * math.pi) * 0.14
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.024, location=(lx, wy - 0.06, lz))
            b = bpy.context.active_object
            b.name = f"bed_fairy_{li}"
            b.visible_shadow = False
            b.data.materials.append(bulb_mat)
            _link_only(b, col)

        # Cozy side desk with laptop & potted floor plant
        desk = _make_beveled_box("bed_desk", (0.86, 0.42, 0.04), oak_light, col, bevel=0.008)
        desk.location = (cx + 0.56, wy - 0.24, 0.72)
        # Act 1 lonely desk props (glass of water + textbook) — hidden in Act 3
        w_glass = _make_beveled_box("bed_act1_water", (0.068, 0.068, 0.11), make_bsdf_mat("bed_water_m", (0.76, 0.90, 0.98, 0.72), roughness=0.08, alpha=0.72), col, bevel=0.018)
        w_glass.location = (cx + 0.26, wy - 0.28, 0.795)
        w_glass.visible_shadow = False
        # Detailed textbook (navy cover + crisp white page edges visible on front/side)
        tb_cov = _make_beveled_box("bed_act1_book", (0.24, 0.18, 0.032), make_bsdf_mat("bed_tb_m", (0.26, 0.42, 0.68, 1.0), roughness=0.72), col, bevel=0.004)
        tb_cov.location = (cx + 0.72, wy - 0.28, 0.756)
        tb_pages = _make_beveled_box("bed_act1_book_pages", (0.226, 0.168, 0.022), cream_mat, col, bevel=0.002)
        tb_pages.location = (cx + 0.724, wy - 0.286, 0.756)
        # Act 3 warm shared desk props (two mugs + her yellow sticky note) — hidden in Act 1
        for mi, (mx, mc) in enumerate(((cx + 0.24, cream_mat), (cx + 0.36, make_bsdf_mat("bed_mug_pink", (0.98, 0.78, 0.82, 1.0), roughness=0.45)))):
            mg = _make_beveled_box(f"bed_act3_mug_{mi}", (0.075, 0.075, 0.092), mc, col, bevel=0.02)
            mg.location = (mx, wy - 0.28, 0.786)
            mg.hide_render = True
        sn_mat = _make_room_tex_mat("bed_act3_note_mat", "sticky_dinner_7pm.png", (1.0, 0.94, 0.52, 1.0), roughness=0.80, emission_strength=0.14)
        sn_obj = _make_uv_quad("bed_act3_note", 0.14, 0.14, sn_mat, col, (cx + 0.68, wy - 0.34, 0.755), horizontal=True)
        sn_obj.hide_render = True
        # Detailed laptop: dark metallic bezel, keyboard deck, trackpad & glowing $1.40 bank UI screen
        lap_body_mat = make_bsdf_mat("bed_lap_body", (0.20, 0.22, 0.27, 1.0), roughness=0.38, metallic=0.35)
        lap_key_mat = make_bsdf_mat("bed_lap_key", (0.10, 0.11, 0.14, 1.0), roughness=0.58)
        laptop = _make_beveled_box("bed_laptop", (0.32, 0.22, 0.016), lap_body_mat, col, bevel=0.004)
        laptop.location = (cx + 0.48, wy - 0.22, 0.748)
        # Keyboard grid bars
        for kr in range(3):
            krow = _make_beveled_box(f"bed_lap_krow_{kr}", (0.26, 0.026, 0.005), lap_key_mat, col, bevel=0.001)
            krow.location = (cx + 0.48, wy - 0.18 - kr * 0.036, 0.757)
        tpad = _make_beveled_box("bed_lap_tpad", (0.088, 0.048, 0.004), make_bsdf_mat("bed_lap_tp", (0.28, 0.31, 0.36, 1.0), roughness=0.32), col, bevel=0.001)
        tpad.location = (cx + 0.48, wy - 0.30, 0.757)
        # Dark display bezel + glowing bank balance $1.40 screen quad cleanly in front (no z-fighting!)
        lap_bezel = _make_beveled_box("bed_lap_scr_bezel", (0.32, 0.014, 0.21), lap_body_mat, col, bevel=0.004)
        lap_bezel.location = (cx + 0.48, wy - 0.118, 0.855)
        lap_scr_mat = _make_room_tex_mat("bed_scr_bank", "laptop_bank_140.png", (0.12, 0.16, 0.24, 1.0), roughness=0.22, emission_strength=1.65)
        _make_uv_quad("bed_lap_scr", 0.292, 0.184, lap_scr_mat, col, (cx + 0.48, wy - 0.127, 0.855))
        _add_potted_plant("bed_floor_plant", cx - 0.84, wy - 0.28, 0.0, 1.25, col, pot_mat, leaf_mat, leaf2_mat)
        _add_soft_light("CozyBedLamp", "POINT", 42.0, (1.0, 0.86, 0.62), (cx - 0.25, wy - 0.30, 1.48), col, size=0.35)

        # Vibrant extra book spines (blue, red, yellow, teal) + bright wall sticky notes + nightlight
        bold_cols = (
            (0.18, 0.50, 0.96, 1.0),
            (0.95, 0.30, 0.32, 1.0),
            (0.99, 0.82, 0.20, 1.0),
            (0.16, 0.78, 0.74, 1.0),
            (0.96, 0.52, 0.22, 1.0),
        )
        for bi in range(5):
            bc = make_bsdf_mat(f"bed_bold_bk_{bi}", bold_cols[bi], roughness=0.58)
            bk2 = _make_beveled_box(f"bed_bold_book_{bi}", (0.046, 0.13, 0.16 + (bi % 2) * 0.035), bc, col, bevel=0.004)
            bk2.location = (cx + 0.16 + bi * 0.055, wy - 0.10, 1.34 + (bi % 2) * 0.017)
        # Bright sticky notes cluster on bedroom wall
        for si, (sx, sz, scol) in enumerate((
            (cx - 0.58, 1.68, (1.0, 0.92, 0.32, 1.0)),
            (cx - 0.44, 1.62, (1.0, 0.72, 0.80, 1.0)),
            (cx - 0.52, 1.50, (0.62, 0.94, 0.82, 1.0)),
            (cx - 0.34, 1.72, (0.72, 0.86, 1.0, 1.0)),
        )):
            sn = _make_beveled_box(f"bed_wall_sticker_{si}", (0.095, 0.008, 0.095), make_bsdf_mat(f"bed_ws_{si}", scol, roughness=0.68, emission=scol, emission_strength=0.18), col, bevel=0.002)
            sn.location = (sx, wy - 0.022, sz)
            sn.rotation_euler = (0.0, math.radians((-8, 6, -5, 10)[si]), 0.0)
        # Soft glowing nightlight lamp on desk
        nl_mat = make_bsdf_mat("bed_nightlight_m", (1.0, 0.88, 0.58, 1.0), roughness=0.25, emission=(1.0, 0.82, 0.46, 1.0), emission_strength=5.2)
        nl_orb = _make_beveled_box("bed_nightlight", (0.11, 0.11, 0.14), nl_mat, col, bevel=0.045)
        nl_orb.location = (cx + 0.80, wy - 0.24, 0.81)
        nl_orb.visible_shadow = False
        # NOTE: overlapping bed_neighbor_win_* boxes removed to eliminate z-fighting on bed_window_pane!

    elif location_key == "hallway":
        cx, wy = 0.0, 1.22
        # Hide any blank imported yellow GLB wall sitting between the actors and our cozy 4B door backdrop
        for eo in env_objs:
            if eo.type != "MESH" or not eo.data or not eo.data.vertices:
                continue
            pts = [eo.matrix_world @ v.co for v in eo.data.vertices]
            cy = sum(p.y for p in pts) / max(1, len(pts))
            hz = max(p.z for p in pts) - min(p.z for p in pts)
            if hz > 1.0 and 0.45 < cy < 2.2:
                eo.hide_render = True
                eo.hide_viewport = True
        # Bright honey-oak parquet floor (completely replaces dark black floor!) + cream/sage wainscot wall
        _make_uv_quad("hall_bright_floor", 4.2, 5.2, floor_mat, col, (cx, 0.25, 0.014), horizontal=True)
        wall_mat = _make_room_tex_mat("hall_wall_mat", "wall_cream_wainscot.png", (0.96, 0.92, 0.84, 1.0), roughness=0.84, emission_strength=0.10)
        _make_uv_quad("hall_bright_wall", 3.6, 3.0, wall_mat, col, (cx, wy, 1.50))

        # Handsome wooden apartment door right in frame behind characters + crisp 4B plaque
        door = _make_beveled_box("hall_door", (0.92, 0.06, 2.04), oak_light, col, bevel=0.012)
        door.location = (cx, wy - 0.02, 1.02)
        # Door trim molding
        for bx, bw, bh, bz in (
            (cx, 1.04, 0.06, 2.06),
            (cx - 0.49, 0.06, 2.08, 1.04),
            (cx + 0.49, 0.06, 2.08, 1.04),
        ):
            tr = _make_beveled_box(f"hall_trim_{bx:.2f}_{bz:.2f}", (bw, 0.08, bh), white_mat, col, bevel=0.006)
            tr.location = (bx, wy - 0.02, bz)
        # Recessed decorative panels
        for pz in (0.62, 1.38):
            pn = _make_beveled_box(f"hall_panel_{pz:.2f}", (0.68, 0.072, 0.56), make_bsdf_mat(f"hall_pn_{pz}", (0.76, 0.60, 0.42, 1.0), roughness=0.66), col, bevel=0.01)
            pn.location = (cx, wy - 0.024, pz)
        # Brass door handle & peephole
        handle = _make_beveled_box("hall_handle", (0.11, 0.05, 0.032), brass_mat, col, bevel=0.008)
        handle.location = (cx + 0.31, wy - 0.065, 1.00)
        peep = _make_beveled_box("hall_peep", (0.036, 0.025, 0.036), brass_mat, col, bevel=0.012)
        peep.location = (cx, wy - 0.06, 1.56)
        # Crisp oversized 4B plaque with brass backing frame clearly readable in S11-S17 & S13_hallway
        pl_fr = _make_beveled_box("hall_4b_frame", (0.39, 0.016, 0.21), brass_mat, col, bevel=0.006)
        pl_fr.location = (cx, wy - 0.056, 1.72)
        pl_mat = _make_room_tex_mat("hall_4b_mat", "plaque_4b.png", (0.20, 0.24, 0.30, 1.0), roughness=0.45, emission_strength=0.18)
        _make_uv_quad("hall_4b_plaque", 0.36, 0.18, pl_mat, col, (cx, wy - 0.066, 1.72))

        # Warm glowing sconce beside door
        sconce = _make_beveled_box("hall_sconce", (0.13, 0.11, 0.20), bulb_mat, col, bevel=0.025)
        sconce.location = (cx + 0.68, wy - 0.06, 1.68)
        _add_soft_light("CozyHallSconce", "POINT", 58.0, (1.0, 0.88, 0.66), (cx + 0.68, wy - 0.26, 1.68), col, size=0.35)

        # Cork board with colorful sticky notes + 2 framed botanical/cat prints
        board_fr = _make_beveled_box("hall_board_fr", (0.50, 0.03, 0.42), frame_wood, col, bevel=0.008)
        board_fr.location = (cx - 0.78, wy - 0.02, 1.66)
        st_mat = _make_room_tex_mat("hall_sticky_mat", "sticky_notes.png", (0.86, 0.68, 0.50, 1.0), roughness=0.86, emission_strength=0.10)
        _make_uv_quad("hall_sticky_board", 0.45, 0.37, st_mat, col, (cx - 0.78, wy - 0.038, 1.66))
        _add_framed_poster("hall_poster_bot", "poster_botanical.png", 0.28, 0.37, (cx + 0.76, wy - 0.02, 2.08), white_mat, col, emission=0.10)
        _add_framed_poster("hall_poster_cat", "poster_cat.png", 0.26, 0.34, (cx - 0.78, wy - 0.02, 2.12), white_mat, col, emission=0.10)

        # Shoe bench + key tray + 2 lush potted plants + woven doormat
        bench = _make_beveled_box("hall_bench", (0.64, 0.30, 0.38), oak_light, col, bevel=0.012)
        bench.location = (cx - 0.82, wy - 0.18, 0.19)
        tray = _make_beveled_box("hall_tray", (0.18, 0.14, 0.028), cream_mat, col, bevel=0.008)
        tray.location = (cx - 0.78, wy - 0.16, 0.40)
        _add_potted_plant("hall_plant_L", cx - 0.68, wy - 0.28, 0.0, 1.15, col, pot_mat, leaf_mat, leaf2_mat)
        _add_potted_plant("hall_plant_R", cx + 0.72, wy - 0.26, 0.0, 1.25, col, pot_mat, leaf_mat, leaf2_mat)
        mat_obj = _make_beveled_box("hall_doormat", (0.86, 0.46, 0.020), make_bsdf_mat("hall_mat_m", (0.76, 0.58, 0.42, 1.0), roughness=0.94), col, bevel=0.008)
        mat_obj.location = (cx, wy - 0.34, 0.024)

    elif location_key == "kitchen":
        cx, wy = 0.0, 1.62
        # Bright honey-oak floor + crisp white/soft-mint subway tile backsplash wall
        _make_uv_quad("kit_bright_floor", 3.6, 4.4, floor_mat, col, (cx, 0.25, 0.004), horizontal=True)
        tile_mat = _make_room_tex_mat("kit_tile_mat", "kitchen_tile_mint.png", (0.92, 0.97, 0.95, 1.0), roughness=0.38, emission_strength=0.14)
        _make_uv_quad("kit_tile_wall", 3.4, 3.0, tile_mat, col, (cx, wy, 1.50))

        # Light countertop + lower cabinets + upper mint/cream cabinets
        counter = _make_beveled_box("kit_counter", (2.6, 0.46, 0.05), white_mat, col, bevel=0.008)
        counter.location = (cx - 0.10, wy - 0.23, 0.88)
        low_cab = _make_beveled_box("kit_low_cab", (2.6, 0.42, 0.86), mint_mat, col, bevel=0.01)
        low_cab.location = (cx - 0.10, wy - 0.21, 0.43)
        # Upper cabinets on left & right framing open wooden shelves
        for side in (-1.0, 1.0):
            uc = _make_beveled_box(f"kit_ucab_{'L' if side < 0 else 'R'}", (0.58, 0.28, 0.56), cream_mat, col, bevel=0.01)
            uc.location = (cx + side * 0.82, wy - 0.14, 2.08)

        # Open wooden shelves packed with colorful mugs, stacked plates, spice jars & cookbooks
        for sz in (1.58, 1.94):
            sh = _make_beveled_box(f"kit_shelf_{sz:.2f}", (0.98, 0.22, 0.036), oak_light, col, bevel=0.006)
            sh.location = (cx - 0.04, wy - 0.11, sz)
        for ji in range(5):
            jcol = pastel_accents[ji % len(pastel_accents)]
            jar = _make_beveled_box(f"kit_jar_{ji}", (0.095, 0.095, 0.12 + (ji % 2) * 0.04), make_bsdf_mat(f"kit_jm_{ji}", jcol, roughness=0.38), col, bevel=0.018)
            jar.location = (cx - 0.42 + ji * 0.15, wy - 0.11, 1.67)
        for pi in range(3):
            pl = _make_beveled_box(f"kit_plate_{pi}", (0.19, 0.19, 0.022), white_mat, col, bevel=0.01)
            pl.location = (cx - 0.30, wy - 0.11, 1.97 + pi * 0.024)
        for bi in range(3):
            cb = _make_beveled_box(f"kit_book_{bi}", (0.048, 0.15, 0.20), make_bsdf_mat(f"kit_cb_{bi}", pastel_accents[(bi + 2) % len(pastel_accents)], roughness=0.72), col, bevel=0.004)
            cb.location = (cx + 0.08 + bi * 0.056, wy - 0.11, 2.06)
        _add_potted_plant("kit_herb_pot", cx + 0.34, wy - 0.11, 1.96, 0.56, col, pot_mat, leaf_mat, leaf2_mat)

        # Minimalist wall clock right inside frame
        clk_mat = _make_room_tex_mat("kit_clock_mat", "clock_face.png", (0.98, 0.96, 0.92, 1.0), roughness=0.55, emission_strength=0.14)
        _make_uv_quad("kit_clock", 0.28, 0.28, clk_mat, col, (cx + 0.62, wy - 0.02, 1.66))

        # Bright pastel fridge on right with freezer seam, metallic handles, magnets & sticky notes
        fridge = _make_beveled_box("kit_fridge", (0.68, 0.54, 1.78), make_bsdf_mat("kit_fridge_m", (0.92, 0.96, 0.95, 1.0), roughness=0.28), col, bevel=0.03)
        fridge.location = (cx + 0.88, wy - 0.28, 0.89)
        f_chrome = make_bsdf_mat("kit_fridge_chrome", (0.76, 0.80, 0.84, 1.0), roughness=0.22, metallic=0.88)
        f_seam = _make_beveled_box("kit_fridge_seam", (0.682, 0.014, 0.014), make_bsdf_mat("kit_fridge_seam_m", (0.58, 0.64, 0.66, 1.0), roughness=0.5), col, bevel=0.002)
        f_seam.location = (cx + 0.88, wy - 0.556, 1.24)
        for hn, hz, hh in (("top", 1.46, 0.24), ("bot", 0.92, 0.36)):
            hd = _make_beveled_box(f"kit_fridge_handle_{hn}", (0.026, 0.036, hh), f_chrome, col, bevel=0.008)
            hd.location = (cx + 0.59, wy - 0.568, hz)
        fnotes = _make_room_tex_mat("kit_fnotes", "sticky_notes.png", (0.95, 0.92, 0.85, 1.0), roughness=0.82, emission_strength=0.10)
        _make_uv_quad("kit_fridge_notes", 0.42, 0.36, fnotes, col, (cx + 0.88, wy - 0.558, 1.46))
        # Hilariously goofy readable drawing on fridge for pause frames (stick figure chef + BEST GRANDMA)
        fdraw = _make_room_tex_mat("kit_fdraw", "fridge_drawings_panel.png", (0.99, 0.98, 0.94, 1.0), roughness=0.78, emission_strength=0.14)
        _make_uv_quad("kit_fridge_drawings", 0.30, 0.30, fdraw, col, (cx + 0.88, wy - 0.564, 0.98))
        # Act 3 Easter egg sticky note (hidden in Acts 1-2, appears in Act 3: S22-S27!)
        k3_mat = _make_room_tex_mat("kit_act3_note_mat", "sticky_dinner_7pm.png", (1.0, 0.94, 0.52, 1.0), roughness=0.80, emission_strength=0.16)
        k3_note = _make_uv_quad("kit_act3_note", 0.22, 0.22, k3_mat, col, (cx + 0.66, wy - 0.568, 1.44))
        k3_note.hide_render = True

        # Hanging rail + cute pan/ladle + countertop kettle, toaster, cutting board & fruit bowl
        rail = _make_beveled_box("kit_rail", (0.76, 0.025, 0.025), brass_mat, col, bevel=0.006)
        rail.location = (cx - 0.08, wy - 0.04, 1.28)
        for hi in range(3):
            ut = _make_beveled_box(f"kit_ut_{hi}", (0.04, 0.02, 0.18 + (hi == 1) * 0.04), brass_mat if hi < 2 else make_bsdf_mat("kit_pan", (0.28, 0.30, 0.34, 1.0), roughness=0.4), col, bevel=0.008)
            ut.location = (cx - 0.30 + hi * 0.20, wy - 0.05, 1.18)
        kettle = _make_beveled_box("kit_kettle", (0.16, 0.16, 0.19), make_bsdf_mat("kit_ket_m", (0.98, 0.78, 0.78, 1.0), roughness=0.26), col, bevel=0.04)
        kettle.location = (cx - 0.54, wy - 0.24, 1.00)
        toaster = _make_beveled_box("kit_toaster", (0.20, 0.14, 0.15), cream_mat, col, bevel=0.025)
        toaster.location = (cx - 0.22, wy - 0.24, 0.98)
        board = _make_beveled_box("kit_board", (0.28, 0.20, 0.024), oak_light, col, bevel=0.006)
        board.location = (cx + 0.12, wy - 0.26, 0.92)
        bowl = _make_beveled_box("kit_bowl", (0.20, 0.20, 0.08), white_mat, col, bevel=0.03)
        bowl.location = (cx + 0.40, wy - 0.26, 0.95)
        for fi, fc in enumerate(((0.98, 0.42, 0.36, 1.0), (0.98, 0.76, 0.22, 1.0), (0.58, 0.84, 0.36, 1.0))):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.042, location=(cx + 0.36 + fi * 0.042, wy - 0.26, 1.00))
            fr_o = bpy.context.active_object
            fr_o.name = f"kit_fruit_{fi}"
            fr_o.data.materials.append(make_bsdf_mat(f"kit_fr_{fi}", fc, roughness=0.45))
            _link_only(fr_o, col)
        # Warm under-shelf light strip (shadowless for fast EEVEE Next!)
        _add_soft_light("CozyKitStrip", "AREA", 72.0, (1.0, 0.92, 0.72), (cx - 0.04, wy - 0.24, 1.50), col, size=1.2)
        # Warm glowing fairy-light string across upper kitchen wall for golden evening finale
        for li in range(9):
            lx = cx - 0.80 + li * 0.20
            lz = 2.32 - math.sin((li / 8.0) * math.pi) * 0.12
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.022, location=(lx, wy - 0.06, lz))
            kb = bpy.context.active_object
            kb.name = f"kit_fairy_{li}"
            kb.visible_shadow = False
            kb.data.materials.append(bulb_mat)
            _link_only(kb, col)
        # Colorful pastel sticky notes on kitchen backsplash wall
        for si, (sx, sz, scol) in enumerate((
            (cx - 0.68, 1.48, (1.0, 0.92, 0.34, 1.0)),
            (cx - 0.56, 1.40, (1.0, 0.72, 0.80, 1.0)),
            (cx + 0.56, 1.38, (0.62, 0.94, 0.82, 1.0)),
        )):
            ks = _make_beveled_box(f"kit_wall_sticker_{si}", (0.09, 0.008, 0.09), make_bsdf_mat(f"kit_ws_{si}", scol, roughness=0.68, emission=scol, emission_strength=0.18), col, bevel=0.002)
            ks.location = (sx, wy - 0.024, sz)
            ks.rotation_euler = (0.0, math.radians((-6, 7, -4)[si]), 0.0)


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
    dress_cozy_rooms(location_key, col_fx, env_objs)
    if location_key == "kitchen":
        build_fridge_drawings(col_fx, env_objs)
    setup_lighting(col_fx, key_side="left" if location_key == "bedroom" else "right", warm_kitchen=(location_key == "kitchen"))

    hero_hair = Path(assets["hero_hair"]["path"]) if assets.get("hero_hair", {}).get("found") else None
    girl_hair = Path(assets["girl_hair"]["path"]) if assets.get("girl_hair", {}).get("found") else None
    hero_face = Path(assets["hero_face"]["path"]) if assets.get("hero_face", {}).get("found") else None
    girl_face = Path(assets["girl_face"]["path"]) if assets.get("girl_face", {}).get("found") else None
    # apron.glb disabled: girl_shirt.png fits cleanly without it
    apron_glb = None
    hero_shirt = Path(assets["hero_shirt"]["path"]) if assets.get("hero_shirt", {}).get("found") else None
    girl_shirt = Path(assets["girl_shirt"]["path"]) if assets.get("girl_shirt", {}).get("found") else None

    chars = {
        "hero": build_r6_character("hero", config.HERO_TARGET_HEIGHT_M, hero_hair, None, col_chr, shirt_png=hero_shirt, custom_face_png=hero_face),
        "girl": build_r6_character("girl", config.GIRL_TARGET_HEIGHT_M, girl_hair, apron_glb, col_chr, shirt_png=girl_shirt, custom_face_png=girl_face),
    }
    return chars, props, col_fx


# Open interior floor candidates per room (shifted so real interior floor ≈ Z=0.00)
_GATE1_PRESETS: dict[str, dict[str, Any]] = {
    # bedroom_Part.013 (bed/desk) occupies x=[-1.22..+0.55], y=[-3.82..-0.02] -> open floor on right side
    "bedroom": {
        "hero_pos": (1.06, 0.50, 0.0),
        "girl_pos": (1.76, 0.44, 0.0),
        "cam_pos": (1.42, -2.50, 1.24),
        "cam_target": (1.41, 0.47, 0.94),
        "lens_mm": 36.0,
    },
    # Hallway & kitchen: wider 34mm lens and >= 2.55m clear sightline distance
    "hallway": {
        "hero_pos": (-0.38, 0.55, 0.0),
        "girl_pos": (0.38, 0.55, 0.0),
        "cam_pos": (0.05, -2.35, 1.24),
        "cam_target": (0.0, 0.55, 0.94),
        "lens_mm": 34.0,
    },
    "kitchen": {
        "hero_pos": (-0.38, 0.40, 0.0),
        "girl_pos": (0.38, 0.40, 0.0),
        "cam_pos": (0.05, -2.35, 1.24),
        "cam_target": (0.0, 0.40, 0.94),
        "lens_mm": 34.0,
    },
}


def run_gate_1(manifest: dict[str, Any]) -> None:
    """Gate 1: Scale, location stills & landmark bbox dump (bedroom, hallway, kitchen)."""
    out_dir = config.GATES_DIR / "gate1_locations"
    out_dir.mkdir(parents=True, exist_ok=True)
    for loc in ("bedroom", "hallway", "kitchen"):
        chars, _, col_fx = _build_base_scene(loc, manifest, log_bboxes=True)
        pr = _GATE1_PRESETS[loc]

        # Hide characters briefly to raycast pure env floor Z & clear camera sightline
        for ck in ("hero", "girl"):
            chars[ck]["arm"].hide_viewport = True
            for ch in chars[ck]["arm"].children_recursive:
                ch.hide_viewport = True
        bpy.context.view_layer.update()

        cam_p, shift, cam_az_deg = _check_camera_clearance(Vector(pr["cam_pos"]), Vector(pr["cam_target"]), loc, min_dist=2.45)
        hx, hy, hz = pr["hero_pos"][0] + shift.x, pr["hero_pos"][1] + shift.y, pr["hero_pos"][2]
        gx, gy, gz = pr["girl_pos"][0] + shift.x, pr["girl_pos"][1] + shift.y, pr["girl_pos"][2]

        fh = _raycast_floor_z(hx, hy)
        fg = _raycast_floor_z(gx, gy)
        # Only snap if ray hits actual near-floor interior slab (avoid standing on tables/beds)
        if fh is not None and -0.25 <= fh <= 0.18:
            hz = fh
        if fg is not None and -0.25 <= fg <= 0.18:
            gz = fg
        print(f"[FLOOR_CHECK:{loc}] hero_hit={fh} -> z={hz:.3f} | girl_hit={fg} -> z={gz:.3f}")

        for ck in ("hero", "girl"):
            chars[ck]["arm"].hide_viewport = False
            for ch in chars[ck]["arm"].children_recursive:
                ch.hide_viewport = False

        # Arrange actors perpendicular to camera azimuth so neither blocks the other if camera rotated
        mid_xy = Vector(((hx + gx) * 0.5, (hy + gy) * 0.5, 0.0))
        half_sep = 0.36
        if abs(cam_az_deg) > 10.0:
            right_v = Matrix.Rotation(math.radians(cam_az_deg), 3, "Z") @ Vector((1.0, 0.0, 0.0))
            hx, hy = mid_xy.x - right_v.x * half_sep, mid_xy.y - right_v.y * half_sep
            gx, gy = mid_xy.x + right_v.x * half_sep, mid_xy.y + right_v.y * half_sep

        chars["hero"]["arm"].location = (hx, hy, hz)
        chars["girl"]["arm"].location = (gx, gy, gz)
        # Natural relaxed Tsumazi stance facing the resolved camera azimuth
        apply_relaxed_pose(chars["hero"], yaw_deg=cam_az_deg + 10.0, torso_twist_deg=-5.0, head_tilt_deg=3.0, head_nod_deg=2.0, arm_spread_deg=7.5, arm_fwd_deg=4.5)
        apply_relaxed_pose(chars["girl"], yaw_deg=cam_az_deg - 12.0, torso_twist_deg=6.0, head_tilt_deg=-4.5, head_nod_deg=-1.5, arm_spread_deg=4.5, arm_fwd_deg=5.0)

        # Compute exact final midpoint target AFTER placement & lock camera via TRACK_TO
        mid_floor = Vector(((hx + gx) * 0.5, (hy + gy) * 0.5, (hz + gz) * 0.5))

        # Guarantee hallway cozy backdrop (oak floor, wainscot, 4B door, sconce, frames) sits
        # dead-center behind characters EVEN if _check_camera_clearance() rotated the camera!
        if loc == "hallway":
            hall_root = bpy.data.objects.new("HallDecorRoot", None)
            hall_root.location = Vector((0.0, 0.55, 0.0))
            _link_only(hall_root, col_fx)
            hall_objs = [o for o in col_fx.objects if o is not hall_root and (o.name.startswith("hall_") or o.name == "CozyHallSconce")]
            bpy.context.view_layer.update()
            for o in hall_objs:
                mw = o.matrix_world.copy()
                o.parent = hall_root
                o.matrix_parent_inverse = hall_root.matrix_world.inverted()
                o.matrix_world = mw
                if o.name == "hall_bright_floor":
                    o.location.z = 0.014
            hall_root.location = Vector((mid_floor.x, mid_floor.y, mid_floor.z))
            hall_root.rotation_euler = Euler((0.0, 0.0, math.radians(cam_az_deg)), "XYZ")
            bpy.context.view_layer.update()
            print(f"[HALLWAY_ALIGN] Aligned {len(hall_objs)} decor objs behind mid_floor rotated cam_az={cam_az_deg:+.1f}deg")

        cam_tgt = Vector((mid_floor.x, mid_floor.y, mid_floor.z + 0.92))
        mid_empty = bpy.data.objects.new(f"CamTarget_{loc}", None)
        mid_empty.location = cam_tgt
        _link_only(mid_empty, col_fx)

        _reposition_lights_around(mid_floor, key_side="left" if loc == "bedroom" else "right")

        create_camera(
            [cam_p.x, cam_p.y, cam_p.z],
            [cam_tgt.x, cam_tgt.y, cam_tgt.z],
            float(pr["lens_mm"]),
            2.8,
            col_fx,
            focus_obj=chars["hero"]["eye_focus"],
            track_obj=mid_empty,
        )
        out_p = out_dir / f"gate1_{loc}.png"
        bpy.context.scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[GATE 1] Rendered {out_p}")

        if loc == "kitchen":
            # Fast waist-up close-up of girl to verify procedural apron fit & zero clipping with hair/hoodie
            chars["hero"]["arm"].hide_render = True
            for ch in chars["hero"]["arm"].children_recursive:
                ch.hide_render = True
            girl_tgt = Vector((gx, gy, gz + 0.84))
            ap_empty = bpy.data.objects.new("CamTarget_girl_apron", None)
            ap_empty.location = girl_tgt
            _link_only(ap_empty, col_fx)
            create_camera(
                [gx - 0.14, gy - 1.38, gz + 0.96],
                [girl_tgt.x, girl_tgt.y, girl_tgt.z],
                46.0,
                4.0,
                col_fx,
                focus_obj=chars["girl"]["eye_focus"],
                track_obj=ap_empty,
            )
            ap_out = out_dir / "gate1_girl_apron.png"
            bpy.context.scene.render.filepath = str(ap_out)
            bpy.ops.render.render(write_still=True)
            print(f"[GATE 1] Rendered {ap_out}")


def run_gate_2(manifest: dict[str, Any]) -> None:
    """Gate 2: Unobstructed close-up check of rigid hair lock + all 6 face emotions for hero & girl."""
    out_dir = config.GATES_DIR / "gate2_characters"
    out_dir.mkdir(parents=True, exist_ok=True)
    assets = manifest.get("assets", {})

    hero_hair = Path(assets["hero_hair"]["path"]) if assets.get("hero_hair", {}).get("found") else None
    girl_hair = Path(assets["girl_hair"]["path"]) if assets.get("girl_hair", {}).get("found") else None
    hero_face = Path(assets["hero_face"]["path"]) if assets.get("hero_face", {}).get("found") else None
    girl_face = Path(assets["girl_face"]["path"]) if assets.get("girl_face", {}).get("found") else None
    hero_shirt = Path(assets["hero_shirt"]["path"]) if assets.get("hero_shirt", {}).get("found") else None
    girl_shirt = Path(assets["girl_shirt"]["path"]) if assets.get("girl_shirt", {}).get("found") else None

    clear_scene()
    setup_render_42()
    col_chr = _new_collection("chars")
    col_fx = _new_collection("fx")
    setup_lighting(col_fx, key_side="right", warm_kitchen=True)

    chars = {
        "hero": build_r6_character("hero", config.HERO_TARGET_HEIGHT_M, hero_hair, None, col_chr, shirt_png=hero_shirt, custom_face_png=hero_face),
        "girl": build_r6_character("girl", config.GIRL_TARGET_HEIGHT_M, girl_hair, None, col_chr, shirt_png=girl_shirt, custom_face_png=girl_face),
    }

    for ckey in ("hero", "girl"):
        other = "girl" if ckey == "hero" else "hero"
        chars[other]["arm"].hide_render = True
        for ch in chars[other]["arm"].children_recursive:
            ch.hide_render = True
        chars[ckey]["arm"].hide_render = False
        for ch in chars[ckey]["arm"].children_recursive:
            ch.hide_render = False
        chars[ckey]["arm"].location = (0.0, 0.0, 0.0)

        # Natural relaxed pose facing -Y close-up camera
        apply_relaxed_pose(
            chars[ckey],
            yaw_deg=6.0 if ckey == "hero" else -6.0,
            head_tilt_deg=2.0 if ckey == "hero" else -2.5,
            arm_spread_deg=7.5,
            arm_fwd_deg=4.0,
        )
        # Dynamic head framing per character height (hero 1.56m vs girl 1.33m!)
        h_mn, h_mx = _mesh_world_bbox([chars[ckey]["head"]])
        h_ctr = (h_mn + h_mx) * 0.5
        tgt = bpy.data.objects.new(f"Gate2Tgt_{ckey}", None)
        tgt.location = (h_ctr.x, h_ctr.y, h_ctr.z - 0.02)
        _link_only(tgt, col_fx)
        _reposition_lights_around(Vector((0.0, 0.0, 0.0)), key_side="right")
        create_camera(
            [0.0, -1.65, h_ctr.z + 0.04],
            [h_ctr.x, h_ctr.y, h_ctr.z - 0.02],
            58.0,
            2.8,
            col_fx,
            focus_obj=chars[ckey]["eye_focus"],
            track_obj=tgt,
        )
        print(f"[GATE 2:{ckey}] head_z=[{h_mn.z:.3f}..{h_mx.z:.3f}] cam_z={h_ctr.z + 0.04:.3f}")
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
            shot_type=str(shot.get("shot_type", "")),
        )
        out_p = out_dir / f"{shot['id']}_{shot['location']}.png"
        bpy.context.scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[GATE 3] Rendered {out_p}")


def run_gate_4(manifest: dict[str, Any], only_segs: list[str] | None = None) -> None:
    """Gate 4: Render shot segments to local SSD (/tmp/ep01_render), bulk-copy to Drive, live frame progress."""
    import shutil

    sb = json.loads(config.SHOTS_PATH.read_text(encoding="utf-8"))
    config.SEGS_DIR.mkdir(parents=True, exist_ok=True)
    local_root = Path("/tmp/ep01_render")
    local_root.mkdir(parents=True, exist_ok=True)
    all_shots = sb["shots"]
    done_n = sum(1 for sh in all_shots if (config.SEGS_DIR / sh["id"] / "_DONE").is_file())
    print(f"[RESUME] {done_n}/{len(all_shots)} shots already rendered on Drive (skipping completed unless --only-segs).", flush=True)
    for shot_idx, shot in enumerate(all_shots):
        sid = shot["id"]
        if only_segs and sid not in only_segs:
            continue
        seg_dir = config.SEGS_DIR / sid
        seg_dir.mkdir(parents=True, exist_ok=True)
        done_marker = seg_dir / "_DONE"
        n_frames_expected = max(6, int(round(shot["duration"] * config.FPS)))
        if not only_segs:
            if done_marker.is_file():
                print(f"[SKIP] {sid} already rendered on Drive (_DONE).", flush=True)
                continue
            existing_pngs = len(list(seg_dir.glob("f_*.png")))
            if existing_pngs >= n_frames_expected and (seg_dir / "f_0001.png").is_file():
                done_marker.write_text(f"{existing_pngs}\n", encoding="utf-8")
                print(f"[SKIP] {sid} complete on Drive ({existing_pngs}/{n_frames_expected} frames); restored _DONE.", flush=True)
                continue

        chars, props, col_fx = _build_base_scene(shot["location"], manifest)
        n_frames = n_frames_expected
        mood = str(shot.get("lighting_mood", "gate1_warm_bright"))
        stype = str(shot.get("shot_type", ""))
        _apply_act_lighting_mood(mood)
        apply_act_easter_eggs(int(shot.get("act", 3)), sid, props, f0=1, f1=n_frames)
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = n_frames
        is_pov_hide_hero = stype in ("pov_sticky_note", "pov_cake_hands", "pov_rope_basket")
        for ckey, ch_obj in chars.items():
            vis = (ckey in shot["actors"]) and not (is_pov_hide_hero and ckey == "hero")
            ch_obj["arm"].hide_render = not vis
            for c in ch_obj["arm"].children_recursive:
                c.hide_render = not vis
            if vis:
                keyframe_acting(ch_obj, 1, n_frames, shot["actors"][ckey], seg_id=sid)

        if not is_pov_hide_hero:
            attach_hand_props(chars, props, manifest, col_fx, shot.get("actors"))
        register_lipsync_handler(chars, shot)
        cam = create_camera(
            shot["cam_pos"], shot["cam_target"], shot["lens_mm"], shot["fstop"], col_fx,
            focus_obj=None if (stype == "macro_insert" or stype.startswith("pov_")) else _pick_focus_obj(chars, shot),
            shot_type=stype,
        )
        p0 = Vector(shot["cam_pos"])
        tgt = Vector(shot["cam_target"])
        animate_cinematic_camera(
            cam, p0, tgt, 1, n_frames,
            shot_type=stype, seg_id=sid, shot_idx=shot_idx,
            base_push_in=float(shot.get("push_in_m", 0.0)),
            dutch_deg=float(shot.get("dutch_deg", 0.0)),
            is_punch=bool(shot.get("punch", False)),
        )
        spawn_atmospheric_particles(cam, tgt, mood, 1, n_frames, col_fx)

        # Render to fast local SSD first, then bulk-copy to Drive (lossless, zero quality drop!)
        local_dir = local_root / sid
        if local_dir.exists():
            shutil.rmtree(local_dir, ignore_errors=True)
        local_dir.mkdir(parents=True, exist_ok=True)

        state = {"count": 0}

        def _on_render_post(_scene, _depsgraph=None):
            state["count"] += 1
            fr_cur = bpy.context.scene.frame_current
            print(f"[SEG {sid}] frame {state['count']}/{n_frames} (f={fr_cur})", flush=True)

        bpy.app.handlers.render_post.append(_on_render_post)
        try:
            bpy.context.scene.render.filepath = str(local_dir / "f_")
            bpy.ops.render.render(animation=True)
        finally:
            if _on_render_post in bpy.app.handlers.render_post:
                bpy.app.handlers.render_post.remove(_on_render_post)

        # Bulk-copy completed shot frames from SSD to Google Drive and mark _DONE
        copied = 0
        for png in sorted(local_dir.glob("*.png")):
            shutil.copy2(png, seg_dir / png.name)
            copied += 1
        shutil.rmtree(local_dir, ignore_errors=True)
        done_marker.write_text(f"{n_frames}\n", encoding="utf-8")
        print(f"[GATE 4] Finished {sid} ({copied}/{n_frames} frames via SSD) -> {seg_dir}", flush=True)


def run_tune_girl_hair(manifest: dict[str, Any]) -> Path:
    """Fast 3x3 close-up tiles (~10-15s) to lock exact girl_hair (x, y, z, scale) in one Colab pass.

    Saves tile_1..9.png + grid_meta.json (no PIL needed inside Blender's bundled Python).
    Stitch with Pillow in Colab Python to produce gates/girl_hair_grid.png.
    """
    assets = manifest.get("assets", {})
    girl_hair = Path(assets["girl_hair"]["path"]) if assets.get("girl_hair", {}).get("found") else None
    girl_face = Path(assets["girl_face"]["path"]) if assets.get("girl_face", {}).get("found") else None
    girl_shirt = Path(assets["girl_shirt"]["path"]) if assets.get("girl_shirt", {}).get("found") else None

    base = dict(config.HAIR_TUNING["girl"])
    fixed_x = round(float(base["offset_x"]) + 0.015, 3)
    fixed_scale = round(float(base["scale"]) * 1.10, 3)
    base_y = float(base["offset_y"])
    base_z = float(base["offset_z"])
    fixed_rot = float(base["rot_z_deg"])

    z_vals = [round(base_z + dz, 3) for dz in (0.030, 0.055, 0.080)]
    y_vals = [round(base_y + dy, 3) for dy in (0.015, 0.030, 0.045)]

    tile_w, tile_h = 360, 360
    tmp_dir = config.GATES_DIR / "_girl_hair_tiles"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    meta: list[dict[str, Any]] = []
    idx = 0

    print(
        f"[TUNE_GIRL_HAIR] Fixed: x={fixed_x:+.3f} scale={fixed_scale:.3f} rot_z={fixed_rot:.0f} | "
        f"z_rows={z_vals} | y_cols={y_vals}"
    )

    for oz in z_vals:
        for oy in y_vals:
            idx += 1
            config.HAIR_TUNING["girl"].update({
                "offset_x": fixed_x,
                "offset_y": oy,
                "offset_z": oz,
                "scale": fixed_scale,
                "rot_z_deg": fixed_rot,
                "auto_orient": False,
            })
            clear_scene()
            setup_render_42(samples=12, res=(tile_w, tile_h))
            col = _new_collection("tune")
            setup_lighting(col, key_side="right", warm_kitchen=True)

            girl = build_r6_character(
                "girl",
                config.GIRL_TARGET_HEIGHT_M,
                girl_hair,
                None,
                col,
                shirt_png=girl_shirt,
                custom_face_png=girl_face,
            )
            girl["arm"].location = (0.0, 0.0, 0.0)
            girl["arm"].rotation_euler = (0.0, 0.0, 0.0)

            h_mn, h_mx = _mesh_world_bbox([girl["head"]])
            h_ctr = (h_mn + h_mx) * 0.5
            tgt = bpy.data.objects.new("TuneTgt", None)
            tgt.location = (0.0, 0.0, h_ctr.z - 0.03)
            _link_only(tgt, col)
            create_camera(
                [0.0, -1.35, h_ctr.z + 0.03],
                [0.0, 0.0, h_ctr.z - 0.03],
                52.0,
                3.2,
                col,
                focus_obj=girl["eye_focus"],
                track_obj=tgt,
            )
            out_tile = tmp_dir / f"tile_{idx}.png"
            bpy.context.scene.render.filepath = str(out_tile)
            bpy.ops.render.render(write_still=True)

            label = f"#{idx}  x={fixed_x:+.3f}  y={oy:+.3f}  z={oz:+.3f}  s={fixed_scale:.3f}"
            meta.append({
                "idx": idx,
                "path": str(out_tile),
                "label": label,
                "x": fixed_x,
                "y": oy,
                "z": oz,
                "scale": fixed_scale,
                "rot_z": fixed_rot,
            })
            print(f"[TUNE_TILE] {label}")

    # Restore original HAIR_TUNING["girl"]
    config.HAIR_TUNING["girl"].update(base)

    meta_path = tmp_dir / "grid_meta.json"
    meta_path.write_text(json.dumps({"tile_w": tile_w, "tile_h": tile_h, "tiles": meta}, indent=2), encoding="utf-8")
    print(f"[TUNE_DONE] Saved {len(meta)} tiles + {meta_path}")
    return meta_path


def _apply_act_lighting_mood(mood: str) -> None:
    """Apply distinct vibrant per-scene color palettes WITHOUT touching locked cast/hair geometry."""
    scene = bpy.context.scene
    world = scene.world
    bg = world.node_tree.nodes.get("Background") if (world and world.use_nodes) else None
    key = bpy.data.objects.get("KeyLight")
    fill = bpy.data.objects.get("CoolFill")
    rim = bpy.data.objects.get("RimLight")
    bed_lamp = bpy.data.objects.get("CozyBedLamp")
    kit_strip = bpy.data.objects.get("CozyKitStrip")

    def _dim_room_mat(mat_name: str, val_mult: float, emission_val: float = 0.0, sat_mult: float = 1.12) -> None:
        m = bpy.data.materials.get(mat_name)
        if not m or not m.use_nodes:
            return
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            return
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = float(emission_val)
        bc_in = bsdf.inputs["Base Color"]
        hsv = nt.nodes.get("ep01_mood_hsv")
        if bc_in.is_linked:
            src_sock = bc_in.links[0].from_socket
            if hsv is None:
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.name = "ep01_mood_hsv"
                nt.links.new(src_sock, hsv.inputs["Color"])
                nt.links.new(hsv.outputs["Color"], bc_in)
            hsv.inputs["Value"].default_value = float(val_mult)
            hsv.inputs["Saturation"].default_value = float(sat_mult)
        elif hsv is not None:
            hsv.inputs["Value"].default_value = float(val_mult)
            hsv.inputs["Saturation"].default_value = float(sat_mult)

    # Restore vibrant baseline before applying active palette
    _dim_room_mat("bed_wall_mat", 1.0, 0.16, 1.12)
    _dim_room_mat("cozy_floor_oak", 1.0, 0.0, 1.10)
    _dim_room_mat("kit_tile_mat", 1.0, 0.16, 1.12)
    _dim_room_mat("hall_wall_mat", 1.0, 0.12, 1.10)

    # Subtle clean saturation boost in view_settings / compositor (zero muddy grey look!)
    try:
        scene.view_settings.exposure = 0.10
    except Exception:
        pass

    # Toggle delicate night back rim light (does NOT modify any existing lights!)
    back_rim = bpy.data.objects.get("ep01_night_rim_back")
    is_dark_night = mood in ("cool_night_one_side", "split_warm_bedroom", "golden_evening_finale")
    if is_dark_night:
        if back_rim is None:
            ldata = bpy.data.lights.new("ep01_night_rim_back", type="AREA")
            ldata.shape = "RECTANGLE"
            ldata.size = 1.6
            ldata.size_y = 0.8
            if hasattr(ldata, "use_shadow"):
                ldata.use_shadow = False
            back_rim = bpy.data.objects.new("ep01_night_rim_back", ldata)
            scene.collection.objects.link(back_rim)
        back_rim.hide_render = False
        back_rim.location = Vector((-0.65, 1.35, 2.35))
        back_rim.rotation_euler = (Vector((0.0, -0.05, 1.15)) - back_rim.location).to_track_quat("-Z", "Y").to_euler()
        if mood == "golden_evening_finale":
            back_rim.data.energy = 95.0
            back_rim.data.color = (1.0, 0.82, 0.48)
        else:
            back_rim.data.energy = 90.0 if mood == "cool_night_one_side" else 76.0
            back_rim.data.color = (0.62, 0.84, 1.0)
        print(f"[NIGHT_RIM] Enabled ep01_night_rim_back energy={back_rim.data.energy:.0f} mood={mood}")
    elif back_rim is not None:
        back_rim.hide_render = True

    if mood in ("cool_night_one_side", "split_warm_bedroom"):
        is_split_warm = mood == "split_warm_bedroom"
        # Palette 1: Cool blue-cyan rainy room + ONE crisp warm window/note accent (clean lifted shadows!)
        if bg:
            bg.inputs["Color"].default_value = (0.09, 0.16, 0.34, 1.0) if not is_split_warm else (0.14, 0.14, 0.24, 1.0)
            bg.inputs["Strength"].default_value = 0.18 if not is_split_warm else 0.22
        if key and key.data:
            key.data.energy = 250.0 if not is_split_warm else 290.0
            key.data.color = (1.0, 0.78, 0.44) if not is_split_warm else (1.0, 0.82, 0.48)
        if fill and fill.data:
            fill.data.energy = 28.0 if not is_split_warm else 32.0
            fill.data.color = (0.42, 0.66, 1.0)
        if rim and rim.data:
            rim.data.energy = 230.0
            rim.data.color = (0.50, 0.76, 1.0)
        if bed_lamp and bed_lamp.data:
            bed_lamp.data.energy = 52.0 if not is_split_warm else 82.0
            bed_lamp.data.color = (1.0, 0.78, 0.42)
        _dim_room_mat("bed_wall_mat", 0.46 if not is_split_warm else 0.58, 0.04, 1.18)
        _dim_room_mat("cozy_floor_oak", 0.52 if not is_split_warm else 0.64, 0.0, 1.14)
        win_obj = bpy.data.objects.get("bed_window_pane")
        night_png = config.TEXTURES_DIR / "rooms" / "window_night_rain.png"
        if win_obj is not None and win_obj.data and win_obj.data.materials:
            wm = _make_room_tex_mat("bed_win_night", "window_night_rain.png", (0.08, 0.14, 0.30, 1.0), roughness=0.45, emission_strength=0.95)
            win_obj.data.materials[0] = wm
            print(f"[NIGHT_WIN] Swapped bed_window_pane -> {night_png.name} (exists={night_png.is_file()})")
        wg = bpy.data.objects.get("CozyBedWindowGlow")
        if wg and wg.data:
            wg.data.energy = 28.0
            wg.data.color = (0.42, 0.68, 1.0)
    elif mood == "peach_warm_care":
        # Palette 2: Sunny warm peach-yellow (60 days of care & sticky notes!)
        if bg:
            bg.inputs["Color"].default_value = (1.0, 0.84, 0.68, 1.0)
            bg.inputs["Strength"].default_value = 0.48
        if key and key.data:
            key.data.energy = 265.0
            key.data.color = (1.0, 0.86, 0.62)
        if fill and fill.data:
            fill.data.energy = 58.0
            fill.data.color = (1.0, 0.80, 0.66)
        if rim and rim.data:
            rim.data.energy = 240.0
            rim.data.color = (1.0, 0.92, 0.72)
        if bed_lamp and bed_lamp.data:
            bed_lamp.data.energy = 78.0
            bed_lamp.data.color = (1.0, 0.84, 0.52)
        _dim_room_mat("bed_wall_mat", 1.12, 0.22, 1.24)
        _dim_room_mat("cozy_floor_oak", 1.08, 0.04, 1.16)
        wg = bpy.data.objects.get("CozyBedWindowGlow")
        if wg and wg.data:
            wg.data.energy = 95.0
            wg.data.color = (1.0, 0.90, 0.66)
    elif mood == "split_cool_kitchen":
        # Split-screen top half: crisp cool evening kitchen (girl alone with instant noodles)
        if bg:
            bg.inputs["Color"].default_value = (0.14, 0.22, 0.38, 1.0)
            bg.inputs["Strength"].default_value = 0.22
        if key and key.data:
            key.data.energy = 195.0
            key.data.color = (0.76, 0.88, 1.0)
        if fill and fill.data:
            fill.data.energy = 30.0
            fill.data.color = (0.48, 0.68, 1.0)
        if rim and rim.data:
            rim.data.energy = 225.0
            rim.data.color = (0.58, 0.78, 1.0)
        if kit_strip and kit_strip.data:
            kit_strip.data.energy = 28.0
        _dim_room_mat("kit_tile_mat", 0.58, 0.04, 1.16)
    elif mood == "hallway_sconce":
        # Palette 3: Clean warm cream-wood hallway 4B + soft cyan/blue rim contrast
        if bg:
            bg.inputs["Color"].default_value = (0.56, 0.54, 0.56, 1.0)
            bg.inputs["Strength"].default_value = 0.42
        if key and key.data:
            key.data.energy = 250.0
            key.data.color = (1.0, 0.86, 0.62)
        if fill and fill.data:
            fill.data.energy = 48.0
            fill.data.color = (0.58, 0.84, 1.0)
        if rim and rim.data:
            rim.data.energy = 265.0
            rim.data.color = (0.48, 0.84, 1.0)
        _dim_room_mat("hall_wall_mat", 1.06, 0.16, 1.16)
    elif mood == "fridge_dramatic":
        # Palette 4a: Clean contrast focusing on fridge drawings & noodles (lifted readable shadows!)
        if bg:
            bg.inputs["Color"].default_value = (0.28, 0.34, 0.50, 1.0)
            bg.inputs["Strength"].default_value = 0.32
        if key and key.data:
            key.data.energy = 260.0
            key.data.color = (1.0, 0.88, 0.68)
        if fill and fill.data:
            fill.data.energy = 42.0
            fill.data.color = (0.56, 0.72, 1.0)
        if rim and rim.data:
            rim.data.energy = 230.0
            rim.data.color = (0.62, 0.80, 1.0)
        _dim_room_mat("kit_tile_mat", 0.82, 0.08, 1.18)
    elif mood == "golden_evening_finale":
        # Palette 4b: Deep cozy evening + golden warm fairy lights + bright soft hero lighting!
        if bg:
            bg.inputs["Color"].default_value = (0.24, 0.20, 0.36, 1.0)
            bg.inputs["Strength"].default_value = 0.30
        if key and key.data:
            key.data.energy = 285.0
            key.data.color = (1.0, 0.84, 0.54)
        if fill and fill.data:
            fill.data.energy = 52.0
            fill.data.color = (1.0, 0.78, 0.62)
        if rim and rim.data:
            rim.data.energy = 260.0
            rim.data.color = (1.0, 0.86, 0.50)
        if kit_strip and kit_strip.data:
            kit_strip.data.energy = 98.0
            kit_strip.data.color = (1.0, 0.86, 0.54)
        if bed_lamp and bed_lamp.data:
            bed_lamp.data.energy = 86.0
            bed_lamp.data.color = (1.0, 0.82, 0.48)
        _dim_room_mat("kit_tile_mat", 0.96, 0.14, 1.22)
        _dim_room_mat("bed_wall_mat", 0.86, 0.12, 1.22)
    # 'gate1_warm_bright' stays as clean baseline!


def apply_act_easter_eggs(act: int, seg_id: str, props: dict[str, bpy.types.Object], f0: int = 1, f1: int = 12) -> None:
    """Toggle Act 1 vs Act 3 room Easter eggs & animate S01 descending rope-basket hook."""
    is_act3 = act >= 3 or seg_id in ("S22", "S22_POV", "S23", "S24", "S25", "S26", "S27")
    for obj in bpy.data.objects:
        if obj.name.startswith("bed_act1_"):
            obj.hide_render = is_act3
        elif obj.name.startswith("bed_act3_") or obj.name == "kit_act3_note":
            obj.hide_render = not is_act3

    # S01 visual hook: basket on rope already descending into frame in the first 0.3-0.5s
    if seg_id == "S01":
        rb = props.get("rope_basket") or bpy.data.objects.get("rope_basket")
        if rb is not None:
            base_loc = rb.location.copy()
            rb.location = base_loc + Vector((0.0, 0.0, 0.55))
            rb.keyframe_insert(data_path="location", frame=f0)
            rb.location = base_loc
            rb.keyframe_insert(data_path="location", frame=min(f1, f0 + 11))
            print(f"[HOOK:S01] rope_basket descending over frames {f0}..{min(f1, f0 + 11)}")


def apply_handheld_sway(
    cam_obj: bpy.types.Object,
    f0: int,
    f1: int,
    shot_type: str = "",
    seg_id: str = "",
) -> None:
    """Add gentle organic handheld camera sway (~0.26 deg rot, ~4mm drift).

    Halved on macro_insert; smoothly damped to 0.0 on first frame of S01 & last frame of S27 (seamless Loop).
    """
    if cam_obj is None or f1 <= f0:
        return
    amp = 0.5 if shot_type == "macro_insert" else 1.0
    rot_amp = math.radians(0.26) * amp
    loc_amp = 0.004 * amp
    base_loc = cam_obj.location.copy()
    base_rot = cam_obj.rotation_euler.copy()
    total = max(1, f1 - f0)
    step = max(1, total // 16)
    frames = sorted(set(list(range(f0, f1 + 1, step)) + [f0, f1]))
    for fr in frames:
        u = (fr - f0) / float(total)
        # Smoothly damp to 0.0 at S01 start & S27 end for seamless loop seam
        env = 1.0
        if seg_id == "S01":
            env = min(1.0, u / 0.25)
            env = env * env * (3.0 - 2.0 * env)
        elif seg_id == "S27":
            env = min(1.0, (1.0 - u) / 0.25)
            env = env * env * (3.0 - 2.0 * env)
        t = fr / float(config.FPS)
        sx = (math.sin(t * 1.9) * 0.65 + math.sin(t * 4.3 + 1.1) * 0.35) * env
        sy = (math.sin(t * 1.5 + 2.3) * 0.60 + math.sin(t * 3.7 + 0.4) * 0.40) * env
        sz = (math.sin(t * 1.2 + 0.8) * 0.70 + math.sin(t * 3.1 + 1.9) * 0.30) * env
        cam_obj.location = base_loc + Vector((sx * loc_amp, sy * loc_amp * 0.5, sz * loc_amp))
        cam_obj.rotation_euler = Euler((
            base_rot.x + sy * rot_amp,
            base_rot.y + sz * rot_amp * 0.45,
            base_rot.z + sx * rot_amp,
        ), "XYZ")
        cam_obj.keyframe_insert(data_path="location", frame=fr)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=fr)


_AURA_SHAKES_CACHE: dict[str, Any] | None = None


def _load_aura_shakes() -> dict[str, Any]:
    global _AURA_SHAKES_CACHE
    if _AURA_SHAKES_CACHE is None:
        sp = config.REPO_ROOT / "aura_engine" / "aura" / "shakes.json"
        try:
            _AURA_SHAKES_CACHE = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
        except Exception:
            _AURA_SHAKES_CACHE = {}
    return _AURA_SHAKES_CACHE


def animate_cinematic_camera(
    cam_obj: bpy.types.Object,
    p0: Vector,
    tgt: Vector,
    f0: int,
    f1: int,
    shot_type: str = "",
    seg_id: str = "",
    shot_idx: int = 0,
    base_push_in: float = 0.0,
    dutch_deg: float = 0.0,
    is_punch: bool = False,
) -> None:
    """aura_engine-powered cinema camera for ep01_v2 fast cuts:
    - Real recorded camera shake tracks from aura_engine/aura/shakes.json
    - Crisp whip / cubic ease-out fly-in during the first 4-6 frames
    - Alternating confident push/pull (18-25% dist) and arc/slide parallax (15-22 deg orbit)
    - Optional Dutch tilt (+-5..9 deg) on shock/comedy beats
    - Short FOV punch zoom-hit + decaying tremor on hooks & accents
    - Calm gentle push-in on macro_insert / pov_* so text stays razor sharp
    """
    if cam_obj is None or f1 <= f0:
        return
    st = (shot_type or "").lower()
    is_macro = st == "macro_insert" or st.startswith("pov_")
    vec_from_tgt = p0 - tgt
    dist = max(0.45, vec_from_tgt.length)
    base_lens = float(cam_obj.data.lens) if cam_obj.data else 38.0
    base_dutch_rad = math.radians(float(dutch_deg))

    # Pick real shake profile & strength from aura_engine/aura/shakes.json
    shakes = _load_aura_shakes()
    if is_macro:
        shake_key, shake_gain = "close", 0.14
    elif seg_id.startswith(("S16", "S17", "S18", "S19")):
        shake_key, shake_gain = "stand", 0.65
    elif seg_id.startswith(("S09", "S10", "S11", "S12")):
        shake_key, shake_gain = "walk", 0.55
    else:
        shake_key, shake_gain = ("close", 0.50) if (shot_idx % 2 == 0) else ("stand", 0.46)
    R = shakes.get(shake_key)

    # Subtle 3/4 horizontal offset so shots avoid flat "passport" head-on angles
    # (kept gentle at +-10..12 deg so FACING_CHECK stays PASS and shoulders never block!)
    if is_macro:
        yaw_bias = 0.0
        arc_deg = 0.0
        push_frac = 0.09
        move_mode = "macro_push"
    elif shot_idx % 3 == 0:
        move_mode = "push_in"
        yaw_bias = math.radians(11.0 if (shot_idx % 2 == 0) else -11.0)
        arc_deg = 8.0 if (shot_idx % 2 == 0) else -8.0
        push_frac = 0.22
    elif shot_idx % 3 == 1:
        move_mode = "circle_parallax"
        yaw_bias = math.radians(-12.0 if (shot_idx // 3) % 2 == 0 else 12.0)
        arc_deg = 18.0 if (shot_idx // 3) % 2 == 0 else -18.0
        push_frac = 0.12
    else:
        move_mode = "pull_reveal"
        yaw_bias = math.radians(10.0 if (shot_idx // 3) % 2 == 0 else -10.0)
        arc_deg = -15.0 if (shot_idx // 3) % 2 == 0 else 15.0
        push_frac = -0.19

    # Keep S22_FB split halves crisp & well-framed inside 50/50 crop
    if seg_id in ("S22_FB_TOP", "S22_FB_BOT"):
        yaw_bias *= 0.6
        arc_deg *= 0.55
        push_frac = 0.14 if seg_id == "S22_FB_TOP" else -0.12

    # Key-beat punch (short FOV zoom-hit + decaying tremor from aura/film.py)
    punch_frames: list[tuple[int, float]] = []
    if is_punch or seg_id.startswith("S01_01"):
        punch_frames = [(f0 + 2, 0.85)]
    elif seg_id == "S22_FB_BOT":
        punch_frames = [(f0 + 3, 0.70)]
    elif seg_id in ("S01", "S11", "S12", "S18", "S19", "S22"):
        punch_frames = [(f0 + 2, 0.80)]

    total = max(1, f1 - f0)
    step = max(2, total // 18)
    frames_set = set(range(f0, f1 + 1, step))
    frames_set.update(range(f0, min(f1, f0 + 7) + 1))  # crisp 4-6 frame whip/ease-out entry
    for pf, _ in punch_frames:
        frames_set.update(range(pf, min(f1, pf + 7) + 1))
    frames_set.update((f0, f1))
    frames = sorted(frames_set)

    # Rotate horizontal vector from tgt for base 3/4 framing
    base_rel_xy = Vector((vec_from_tgt.x, vec_from_tgt.y, 0.0))
    base_rel_z = vec_from_tgt.z
    base_r = max(0.30, base_rel_xy.length)
    base_ang = math.atan2(base_rel_xy.y, base_rel_xy.x)

    is_first_loop = seg_id in ("S01", "S01_01")
    is_last_loop = seg_id.startswith("S27") or seg_id.startswith("S23_02")

    for fr in frames:
        u = (fr - f0) / float(total)
        q = (fr - f0) / float(config.FPS)
        # Fast whip / cubic ease-out fly-in over the first 5 frames blended with smooth ride
        entry_u = min(1.0, (fr - f0) / 5.0)
        entry_ease = 1.0 - (1.0 - entry_u) ** 3.0
        ride_ease = 0.34 * entry_ease + 0.66 * (1.0 - (1.0 - u) ** 2.35)

        # Seamless loop damping on first/last shot
        loop_env = 1.0
        if is_first_loop:
            lu = min(1.0, u / 0.16)
            loop_env = lu * lu * (3.0 - 2.0 * lu)
        elif is_last_loop:
            lu = min(1.0, (1.0 - u) / 0.22)
            loop_env = lu * lu * (3.0 - 2.0 * lu)

        # Orbital arc + push/pull distance (enforce safe min distance so hair never fills frame!)
        is_closeup = "closeup" in st or "ots_" in st
        min_r = 0.45 if is_macro else (1.35 if is_closeup else 0.95)
        cur_ang = base_ang + yaw_bias + math.radians(arc_deg) * ride_ease
        cur_push = push_frac * dist * ride_ease + float(base_push_in) * (ride_ease if push_frac >= 0 else 0.0)
        cur_r = max(min_r, base_r - cur_push)
        cam_pos = tgt + Vector((math.cos(cur_ang) * cur_r, math.sin(cur_ang) * cur_r, base_rel_z))
        look_tgt = tgt.copy()

        # Real shake track from aura_engine/aura/shakes.json
        fwd = (look_tgt - cam_pos).normalized()
        right = fwd.cross(Vector((0.0, 0.0, 1.0)))
        right = right.normalized() if right.length > 1e-5 else Vector((1.0, 0.0, 0.0))
        roll_rad = base_dutch_rad * loop_env
        if R and len(R) >= 6:
            idx_s = (fr + 37 * shot_idx) % len(R[0])
            v = [float(R[k][idx_s]) * shake_gain * loop_env for k in range(6)]
            cam_pos = cam_pos + right * (v[0] * 0.55) + Vector((0.0, 0.0, v[1] * 0.55))
            look_tgt = look_tgt + right * (-v[4] * cur_r * 0.22) + Vector((0.0, 0.0, v[3] * cur_r * 0.22))
            roll_rad += v[5] * 0.65

        # Punch zoom-hit + decaying tremor (aura/film.py)
        hit = sum(g * math.exp(-((fr - pf) / float(config.FPS)) * 7.5) for pf, g in punch_frames if fr >= pf)
        if hit > 1e-4:
            roll_rad += math.radians(1.2 * hit * math.sin(q * 47.0))
            look_tgt = look_tgt + right * (cur_r * 0.015 * hit * math.sin(q * 51.0)) + Vector((0.0, 0.0, cur_r * 0.013 * hit * math.sin(q * 60.0 + 1.0)))

        base_rot = (look_tgt - cam_pos).to_track_quat("-Z", "Y").to_euler("XYZ")
        cam_obj.location = cam_pos
        cam_obj.rotation_euler = Euler((base_rot.x, base_rot.y + roll_rad, base_rot.z), "XYZ")
        cam_obj.keyframe_insert(data_path="location", frame=fr)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=fr)
        if cam_obj.data:
            cam_obj.data.lens = base_lens * (1.0 + 0.11 * hit)
            cam_obj.data.keyframe_insert(data_path="lens", frame=fr)

    if cam_obj.animation_data and cam_obj.animation_data.action:
        for fc in cam_obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
    print(
        f"[CAM_DYN] {seg_id} mode={move_mode} shake={shake_key}({len(R[0]) if R else 0}) "
        f"yaw_bias={math.degrees(yaw_bias):+.1f} arc={arc_deg:+.1f} dutch={dutch_deg:+.1f} push={push_frac:+.2f} punches={len(punch_frames)}",
        flush=True,
    )


def spawn_atmospheric_particles(
    cam_obj: bpy.types.Object,
    tgt: Vector,
    mood: str,
    f0: int,
    f1: int,
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Spawn lightweight semi-transparent 'living air' particles in front of camera.
    - Night moods: slanted cool rain streaks / night motes drifting diagonally downward.
    - Warm/day moods: soft slowly drifting warm dust motes.
    """
    import random

    for old in list(bpy.data.objects):
        if old.name.startswith("ep01_atmo_"):
            bpy.data.objects.remove(old, do_unlink=True)

    is_night = mood in ("cool_night_one_side", "split_warm_bedroom")
    count = 20 if is_night else 16
    rng = random.Random(42 + (1 if is_night else 2))

    fwd = (tgt - cam_obj.location).normalized()
    right = fwd.cross(Vector((0.0, 0.0, 1.0)))
    right = right.normalized() if right.length > 1e-5 else Vector((1.0, 0.0, 0.0))
    up = right.cross(fwd).normalized()

    mat_name = "ep01_atmo_night_m" if is_night else "ep01_atmo_dust_m"
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        if is_night:
            col_rgba = (0.72, 0.84, 1.0, 1.0)
            em_str = 1.4
            alpha_v = 0.24
        else:
            col_rgba = (1.0, 0.94, 0.78, 1.0)
            em_str = 1.2
            alpha_v = 0.20
        bsdf.inputs["Base Color"].default_value = col_rgba
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = col_rgba
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = em_str
        bsdf.inputs["Alpha"].default_value = alpha_v
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    created: list[bpy.types.Object] = []
    dur_s = max(0.5, (f1 - f0) / float(config.FPS))
    win_obj = bpy.data.objects.get("bed_window_pane")
    if is_night:
        # Spawn rain strictly on the window glass pane (NEVER inside the room or in front of the hero!)
        if win_obj is None:
            print("[ATMO] Night rain skipped (no bedroom window in this scene)", flush=True)
            return created
        wx0, wx1 = 1.41 + 0.07, 1.41 + 0.81
        wz0, wz1 = 1.18, 2.14
        wy_glass = 1.72 - 0.024
        for i in range(count):
            px = rng.uniform(wx0, wx1)
            pz = rng.uniform(wz0, wz1)
            p_start = Vector((px, wy_glass, pz))
            bpy.ops.mesh.primitive_plane_add(size=1.0, location=p_start)
            obj = bpy.context.active_object
            obj.scale = (0.003, 0.075, 1.0)
            obj.rotation_euler = Euler((math.radians(90.0), math.radians(14.0), 0.0), "XYZ")
            drift = Vector((-0.06 * dur_s, 0.0, -0.34 * dur_s))
            # Clamp end inside lower sill
            p_end = Vector((max(wx0, min(wx1, p_start.x + drift.x)), wy_glass, max(wz0, p_start.z + drift.z)))
            obj.name = f"ep01_atmo_{i:02d}"
            obj.visible_shadow = False
            obj.data.materials.append(mat)
            _link_only(obj, col)
            obj.location = p_start
            obj.keyframe_insert("location", frame=f0)
            obj.location = p_end
            obj.keyframe_insert("location", frame=f1)
            created.append(obj)
        print(f"[ATMO] Spawned {len(created)} window_only_rain_streaks", flush=True)
        return created

    for i in range(count):
        d = rng.uniform(1.05, 3.6)
        ox = rng.uniform(-0.85, 0.85) * (d * 0.65)
        oz = rng.uniform(-0.95, 1.05) * (d * 0.75)
        p_start = cam_obj.location + fwd * d + right * ox + up * oz
        bpy.ops.mesh.primitive_plane_add(size=rng.uniform(0.008, 0.016), location=p_start)
        obj = bpy.context.active_object
        obj.rotation_euler = (cam_obj.location - p_start).to_track_quat("Z", "Y").to_euler()
        drift = Vector((rng.uniform(-0.08, 0.08) * dur_s, rng.uniform(-0.03, 0.03) * dur_s, rng.uniform(0.05, 0.14) * dur_s))

        obj.name = f"ep01_atmo_{i:02d}"
        obj.visible_shadow = False
        obj.data.materials.append(mat)
        _link_only(obj, col)

        obj.location = p_start
        obj.keyframe_insert("location", frame=f0)
        obj.location = p_start + drift
        obj.keyframe_insert("location", frame=f1)
        created.append(obj)

    print(f"[ATMO] Spawned {len(created)} warm_dust_motes", flush=True)
    return created


def run_gate_storyboard(
    manifest: dict[str, Any],
    only_segs: list[str] | None = None,
    out_dir: Path | None = None,
    samples: int = 8,
    res: tuple[int, int] = (360, 640),
    force_overwrite: bool = False,
) -> None:
    """Fast comic-sheet storyboard: build each room ONCE, skip existing frames, configurable res/samples."""
    import time

    sb = json.loads(config.SHOTS_PATH.read_text(encoding="utf-8"))
    out_dir = out_dir or (config.GATES_DIR / "storyboard_frames")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Group pending shots by location so we import GLBs & lock hair only 3 times instead of 30!
    by_loc: dict[str, list[dict[str, Any]]] = {}
    skipped = 0
    for shot in sb["shots"]:
        sid = shot["id"]
        if only_segs and sid not in only_segs:
            continue
        loc = shot["location"]
        out_p = out_dir / f"{sid}_{loc}.png"
        if not only_segs and not force_overwrite and out_p.is_file() and out_p.stat().st_size > 1024:
            skipped += 1
            continue
        by_loc.setdefault(loc, []).append(shot)

    total_todo = sum(len(v) for v in by_loc.values())
    print(f"[RESUME] storyboard todo={total_todo} skipped={skipped} locs={list(by_loc.keys())} res={res[0]}x{res[1]} spp={samples}", flush=True)
    if total_todo == 0:
        return

    facing_fails = 0
    facing_checked = 0

    for loc, loc_shots in by_loc.items():
        t_scene = time.perf_counter()
        chars, props, col_fx = _build_base_scene(loc, manifest)
        setup_render_42(samples=samples, res=res)
        # Cache original daytime bedroom window material so Act 3 restores it after Act 1 night shots
        win_obj = bpy.data.objects.get("bed_window_pane")
        day_win_mat = win_obj.data.materials[0] if (win_obj and win_obj.data and win_obj.data.materials) else None
        print(f"[SB_SCENE] Built {loc} once for {len(loc_shots)} shots in {time.perf_counter() - t_scene:.1f}s", flush=True)
        temp_shot_objs: list[bpy.types.Object] = []

        for shot in loc_shots:
            # Clean up any temporary hand props / POV cards from the previous shot
            for to in temp_shot_objs:
                if to and to.name in bpy.data.objects:
                    bpy.data.objects.remove(to, do_unlink=True)
            temp_shot_objs.clear()

            t0 = time.perf_counter()
            sid = shot["id"]
            stype = str(shot.get("shot_type", ""))
            mood = str(shot.get("lighting_mood", "gate1_warm_bright"))
            is_pov_hands = stype in ("pov_sticky_note", "pov_cake_hands", "pov_rope_basket")
            allow_back = bool(shot.get("allow_back_shot", False)) or stype.startswith("pov_") or stype == "macro_insert"

            if win_obj is not None and day_win_mat is not None:
                win_obj.data.materials[0] = day_win_mat
                wg = bpy.data.objects.get("CozyBedWindowGlow")
                if wg and wg.data:
                    wg.data.energy = 75.0
                    wg.data.color = (1.0, 0.92, 0.76)
            _apply_act_lighting_mood(mood)
            apply_act_easter_eggs(int(shot.get("act", 3)), sid, props, f0=1, f1=12)

            for ckey, ch_obj in chars.items():
                arm = ch_obj["arm"]
                if arm.animation_data:
                    arm.animation_data_clear()
                vis = ckey in shot["actors"]
                if is_pov_hands and ckey == "hero":
                    vis = False  # never let hero's hoodie back block first-person POV hands!
                arm.hide_render = not vis
                for c in arm.children_recursive:
                    c.hide_render = not vis
                if vis:
                    spec = dict(shot["actors"][ckey])
                    spec["tears"] = False  # strictly enforce RULES.md (zero 3D tears)
                    keyframe_acting(ch_obj, 1, 12, spec)
                    z_val = float(arm.location.z)
                    f_dot = _facing_dot(spec.get("yaw_deg", 0.0), spec["pos"], shot["cam_pos"])
                    ok_face = (f_dot > 0.25) or allow_back
                    if not allow_back:
                        facing_checked += 1
                        if not ok_face:
                            facing_fails += 1
                    tag = "PASS" if ok_face else "FAIL"
                    print(
                        f"[FACING_CHECK:{sid}:{ckey}] yaw={float(spec.get('yaw_deg', 0.0)):+.1f} dot={f_dot:+.2f} "
                        f"z={z_val:.3f} emo={spec.get('emotion')} ({tag})",
                        flush=True,
                    )

            # Attach rigid hand props (ramen.glb / cake / grocery_bag) for non-POV-hidden actors
            bpy.context.view_layer.update()
            if not is_pov_hands:
                temp_shot_objs.extend(attach_hand_props(chars, props, manifest, col_fx, shot.get("actors")))

            # Remove previous temporary camera before placing next shot camera
            old_cam = bpy.data.objects.get("Cam")
            if old_cam is not None:
                bpy.data.objects.remove(old_cam, do_unlink=True)
            bpy.context.scene.frame_set(6)
            cam = create_camera(
                shot["cam_pos"], shot["cam_target"], shot["lens_mm"], shot["fstop"], col_fx,
                focus_obj=None if (stype == "macro_insert" or is_pov_hands) else _pick_focus_obj(chars, shot),
                shot_type=stype,
            )

            # First-person POV foreground props held directly in front of lens
            if stype == "pov_sticky_note":
                note_p = config.CARDS_DIR / "sticky_note_ghost.png"
                p_cam = Vector(shot["cam_pos"])
                fwd = (Vector(shot["cam_target"]) - p_cam).normalized()
                right = fwd.cross(Vector((0.0, 0.0, 1.0))).normalized()
                up = right.cross(fwd).normalized()
                bpy.ops.mesh.primitive_plane_add(size=0.22, location=p_cam + fwd * 0.56 - up * 0.04)
                pl = bpy.context.active_object
                pl.name = "tmp_pov_sticky_note"
                pl.rotation_euler = (p_cam - pl.location).to_track_quat("Z", "Y").to_euler()
                pl.visible_shadow = False
                mat = make_bsdf_mat(
                    "tmp_pov_note_mat", (1.0, 0.94, 0.48, 1.0), roughness=0.72,
                    image_path=note_p if note_p.is_file() else None, use_alpha_socket=note_p.is_file(),
                )
                pl.data.materials.append(mat)
                _link_only(pl, col_fx)
                temp_shot_objs.append(pl)
            elif stype == "pov_cake_hands":
                p_cam = Vector(shot["cam_pos"])
                fwd = (Vector(shot["cam_target"]) - p_cam).normalized()
                right = fwd.cross(Vector((0.0, 0.0, 1.0))).normalized()
                up = right.cross(fwd).normalized()
                if "cake" in props:
                    ck = props["cake"]
                    ck.parent = None
                    ck.hide_render = False
                    for ch in ck.children_recursive:
                        ch.hide_render = False
                    ck.location = p_cam + fwd * 0.78 - right * 0.14 - up * 0.22
                if "grocery_bag" in props:
                    bg = props["grocery_bag"]
                    bg.parent = None
                    bg.hide_render = False
                    bg.location = p_cam + fwd * 0.84 + right * 0.16 - up * 0.24

            apply_handheld_sway(cam, 1, 12, shot_type=stype, seg_id=sid)
            bpy.context.scene.frame_set(6)
            out_p = out_dir / f"{sid}_{loc}.png"
            bpy.context.scene.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
            print(f"[STORYBOARD_FRAME] {sid} act={shot.get('act')} mood={mood} dt={time.perf_counter() - t0:.1f}s -> {out_p.name}", flush=True)

        # Clean trailing temps after location finishes
        for to in temp_shot_objs:
            if to and to.name in bpy.data.objects:
                bpy.data.objects.remove(to, do_unlink=True)

    summary_status = "PASS" if facing_fails == 0 else "FAIL"
    print(f"[FACING_CHECK: {summary_status}] checked={facing_checked} fails={facing_fails}", flush=True)


def run_gate_hero3(manifest: dict[str, Any]) -> None:
    """Fast HD showcase: S01, S13, and S22_FB split pair at 1080x1920 @ 24 samples."""
    run_gate_storyboard(
        manifest,
        only_segs=["S01", "S13", "S22_FB_TOP", "S22_FB_BOT"],
        out_dir=config.GATES_DIR / "hero3_frames",
        samples=24,
        res=(1080, 1920),
        force_overwrite=True,
    )


def _parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", choices=["1", "2", "3", "4", "storyboard", "hero3"], default=None)
    ap.add_argument("--tune-girl-hair", action="store_true", help="Render fast 3x3 close-up girl_hair tuning grid")
    ap.add_argument("--only-segs", default="", help="Comma-separated segment IDs, e.g. S03,S07")
    ap.add_argument("--samples", type=int, default=0, help="Override EEVEE Next render samples (e.g. 12, 16, 24)")
    ap.add_argument("--res", default="", help="Override render resolution WxH (e.g. 720x1280)")
    return ap.parse_args(argv)


def main() -> int:
    global _ACTIVE_SAMPLES, _ACTIVE_RES
    args = _parse_args()
    if int(args.samples or 0) > 0:
        _ACTIVE_SAMPLES = int(args.samples)
    if args.res and "x" in args.res.lower():
        rw, rh = args.res.lower().split("x", 1)
        _ACTIVE_RES = (int(rw.strip()), int(rh.strip()))
    if int(args.samples or 0) > 0 or args.res:
        print(f"[RENDER_OVERRIDE] res={_ACTIVE_RES[0]}x{_ACTIVE_RES[1]} samples={_ACTIVE_SAMPLES}", flush=True)
    only = [s.strip() for s in args.only_segs.split(",") if s.strip()] or config.RENDER_ONLY_SEGS
    manifest = _load_manifest()
    if args.tune_girl_hair:
        run_tune_girl_hair(manifest)
        return 0
    if args.gate is None:
        raise SystemExit("Pass --gate {1,2,3,4,storyboard,hero3} or --tune-girl-hair")
    if args.gate == "storyboard":
        run_gate_storyboard(manifest, only_segs=only)
    elif args.gate == "hero3":
        run_gate_hero3(manifest)
    elif args.gate == "1":
        run_gate_1(manifest)
    elif args.gate == "2":
        run_gate_2(manifest)
    elif args.gate == "3":
        run_gate_3(manifest, only_segs=only)
    elif args.gate == "4":
        run_gate_4(manifest, only_segs=only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
