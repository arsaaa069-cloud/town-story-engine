"""Render ep02_zero/previews/cast_lineup.png using FULL town-story-engine R6 avatars
with user-provided custom Roblox Classic Shirt templates and custom neutral faces.

Mapping:
  - remy -> Sakuta (sakuta_shirt.png + sakuta/neutral.png)
  - nora -> Mai    (mai_shirt.png    + mai/neutral.png)
  - zoe  -> Kiki   (kiki_shirt.png   + kiki/neutral.png)
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from blender.rbx_import import import_avatar

AVATARS_DIR = REPO_ROOT / "assets" / "avatars_classic"
ASSETS_DIR = ROOT / "assets"
FACES_DIR = ROOT / "faces"
OUT_PATH = ROOT / "previews" / "cast_lineup.png"


def make_mat(name: str, color: tuple[float, float, float], roughness: float = 0.72):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def swap_head_face(rig_name: str, face_png: Path) -> None:
    """Replace the loaded avatar's head face image texture with our custom PNG."""
    new_img = bpy.data.images.load(str(face_png))
    for mat in bpy.data.materials:
        if rig_name in mat.name and "head" in mat.name.lower() and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE":
                    node.image = new_img
                    node.extension = "CLIP"
                    print(f"[FACE_SWAP] {mat.name} -> {face_png.name}")


def _crop_shirt_panel(shirt_img: Image.Image, box_585: tuple[int, int, int, int], out_path: Path) -> Path:
    """Crop a region defined in standard 585x559 Roblox Shirt coordinates."""
    sx = shirt_img.width / 585.0
    sy = shirt_img.height / 559.0
    x0, y0, x1, y1 = box_585
    crop = shirt_img.crop((int(x0 * sx), int(y0 * sy), int(x1 * sx), int(y1 * sy)))
    crop.save(out_path)
    return out_path


def _make_tex_mat(name: str, img_path: Path, roughness: float = 0.68):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(img_path))
    tex.extension = "EXTEND"
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def apply_custom_shirt_to_r6(rig_name: str, shirt_png: Path) -> None:
    """Map user's Roblox Classic Shirt PNG onto the avatar's Torso and Arms."""
    tmp_dir = ROOT / "previews" / "_shirt_crops"
    torso_front_p = tmp_dir / f"{rig_name}_torso_f.png"
    torso_back_p = tmp_dir / f"{rig_name}_torso_b.png"
    arm_front_p = tmp_dir / f"{rig_name}_arm_f.png"

    mat_tf = _make_tex_mat(f"{rig_name}_shirt_tf", torso_front_p)
    mat_tb = _make_tex_mat(f"{rig_name}_shirt_tb", torso_back_p)
    mat_arm = _make_tex_mat(f"{rig_name}_shirt_arm", arm_front_p)

    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.name.startswith(rig_name):
            continue
        lname = obj.name.lower()
        is_torso = "torso" in lname
        is_arm = "arm" in lname
        if not (is_torso or is_arm):
            continue

        # Assign clean planar front/back UVs in local object bounds
        me = obj.data
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        zs = [v.co.z for v in me.vertices]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        z0, z1 = min(zs), max(zs)
        dx = max(1e-5, x1 - x0)
        dz = max(1e-5, z1 - z0)

        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        uv_layer = me.uv_layers.active.data

        obj.data.materials.clear()
        if is_torso:
            obj.data.materials.append(mat_tf)  # slot 0: front
            obj.data.materials.append(mat_tb)  # slot 1: back/sides
            for poly in me.polygons:
                # Avatar is rotated 180° around Z, so local +Y faces the camera (-Y world)
                poly.material_index = 0 if poly.normal.y > 0.35 else 1
                for li in poly.loop_indices:
                    v = me.vertices[me.loops[li].vertex_index].co
                    u = 1.0 - (v.x - x0) / dx if poly.normal.y > 0.35 else (v.x - x0) / dx
                    w = (v.z - z0) / dz
                    uv_layer[li].uv = (u, w)
        else:
            obj.data.materials.append(mat_arm)
            for poly in me.polygons:
                for li in poly.loop_indices:
                    v = me.vertices[me.loops[li].vertex_index].co
                    u = (v.x - x0) / dx
                    w = (v.z - z0) / dz
                    uv_layer[li].uv = (u, w)
        print(f"[SHIRT_SWAP] {obj.name} -> {shirt_png.name}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Soft studio floor & backdrop
    bpy.ops.mesh.primitive_plane_add(size=24, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("floor", (0.28, 0.29, 0.34), 0.80))
    bpy.ops.mesh.primitive_plane_add(size=24, location=(0, 3.8, 3.2), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("wall", (0.22, 0.26, 0.36), 0.90))

    specs = [
        ("remy", "sakuta", -4.8),
        ("nora", "mai", 0.0),
        ("zoe", "kiki", 4.8),
    ]
    for av_name, char_name, x in specs:
        res = import_avatar(str(AVATARS_DIR / av_name), name=char_name)
        rig = res.get("root") or res.get("armature") or bpy.data.objects.get(char_name)
        if rig:
            rig.location.x = x
            rig.location.y = 0.0
            rig.rotation_euler.z = math.pi
        swap_head_face(char_name, FACES_DIR / char_name / "neutral.png")
        apply_custom_shirt_to_r6(char_name, ASSETS_DIR / f"{char_name}_shirt.png")

    # Lighting
    bpy.ops.object.light_add(type="AREA", location=(-4.0, -7.0, 6.5), rotation=(math.radians(52), 0, math.radians(-26)))
    key = bpy.context.active_object
    key.data.energy = 1200
    key.data.size = 5.0

    bpy.ops.object.light_add(type="AREA", location=(5.0, -6.0, 4.5), rotation=(math.radians(60), 0, math.radians(34)))
    fill = bpy.context.active_object
    fill.data.energy = 550
    fill.data.size = 4.5
    fill.data.color = (0.86, 0.92, 1.0)

    # Camera framed on all 3 full R6 avatars
    bpy.ops.object.camera_add(location=(0.0, -16.0, 2.75), rotation=(math.radians(88), 0, 0))
    cam = bpy.context.active_object
    cam.data.lens = 38
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.image_settings.file_format = "PNG"
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(OUT_PATH)
    bpy.ops.render.render(write_still=True)
    print(f"[LINEUP] Saved {OUT_PATH}")


if __name__ == "__main__":
    main()
