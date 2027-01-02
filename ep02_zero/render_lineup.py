"""Render ep02_zero/previews/cast_lineup.png using FULL town-story-engine R6 avatars.

Loads real avatars from `assets/avatars_classic/` via `blender/rbx_import.py`:
  - remy -> Sakuta (with ep02_zero/faces/sakuta/neutral.png)
  - nora -> Mai    (with ep02_zero/faces/mai/neutral.png)
  - zoe  -> Kiki   (with ep02_zero/faces/kiki/neutral.png)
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

    # Camera framed on all 3 full R6 avatars (scale is in Roblox studs: ~5.2 units tall)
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
