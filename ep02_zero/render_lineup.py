"""Render ep02_zero/previews/cast_lineup.png in Blender 4.2 (Cycles CPU @ 4 samples)."""

from __future__ import annotations

import math
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent
FACES_DIR = ROOT / "faces"
OUT_PATH = ROOT / "previews" / "cast_lineup.png"


def make_mat(name: str, color: tuple[float, float, float], roughness: float = 0.65):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_face_mat(name: str, img_path: Path):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(img_path))
    tex.extension = "CLIP"
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


def add_box(name: str, loc, scale, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    return obj


def build_character(name: str, x: float, skin_col, top_col, bot_col, hair_col, face_png: Path, acc: str):
    # Legs (standing firmly on z=0)
    for sx in (-0.11, 0.11):
        add_box(f"{name}_leg_{sx}", (x + sx, 0.0, 0.27), (0.19, 0.19, 0.54), make_mat(f"{name}_bot", bot_col))
    # Torso
    add_box(f"{name}_torso", (x, 0.0, 0.80), (0.44, 0.24, 0.52), make_mat(f"{name}_top", top_col))
    # Arms (tight to torso, zero shoulder gap)
    for sx in (-0.30, 0.30):
        add_box(f"{name}_arm_{sx}", (x + sx, 0.0, 0.78), (0.16, 0.18, 0.48), make_mat(f"{name}_arm", top_col))
    # Head
    add_box(f"{name}_head", (x, 0.0, 1.27), (0.40, 0.38, 0.40), make_mat(f"{name}_skin", skin_col))

    # 2D Face plane (transparent RGBA directly in front of head -Y)
    bpy.ops.mesh.primitive_plane_add(size=0.38, location=(x, -0.194, 1.26), rotation=(math.radians(90), 0, 0))
    fp = bpy.context.active_object
    fp.name = f"{name}_face"
    fp.data.materials.append(make_face_mat(f"{name}_face_mat", face_png))

    # Hair cap kept strictly above eye band so bangs never block pupils
    hmat = make_mat(f"{name}_hair", hair_col, roughness=0.55)
    add_box(f"{name}_hair_top", (x, 0.02, 1.49), (0.44, 0.42, 0.14), hmat)
    add_box(f"{name}_hair_back", (x, 0.16, 1.28), (0.44, 0.12, 0.44), hmat)
    # Side locks
    for sx in (-0.21, 0.21):
        add_box(f"{name}_hair_side_{sx}", (x + sx, -0.02, 1.29), (0.06, 0.28, 0.36), hmat)

    if acc == "headphones":
        hp_dark = make_mat("hp_dark", (0.10, 0.11, 0.14), roughness=0.35)
        hp_acc = make_mat("hp_acc", (0.28, 0.62, 0.92), roughness=0.30)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.14, minor_radius=0.022,
            location=(x, -0.04, 1.07),
            rotation=(math.radians(15), 0, 0),
        )
        bpy.context.active_object.data.materials.append(hp_dark)
        for sx in (-0.14, 0.14):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.052, depth=0.045, location=(x + sx, -0.09, 1.06), rotation=(0, math.radians(90), 0))
            bpy.context.active_object.data.materials.append(hp_acc)
    elif acc == "bunny_clip":
        # Cute white bunny hairpin on viewer-left upper hair
        bmat = make_mat("bunny_white", (0.96, 0.96, 0.98), roughness=0.40)
        pmat = make_mat("bunny_pink", (0.96, 0.64, 0.72), roughness=0.45)
        add_box(f"{name}_bunny_base", (x - 0.15, -0.17, 1.46), (0.09, 0.04, 0.06), bmat)
        for sx in (-0.025, 0.025):
            add_box(f"{name}_bunny_ear_{sx}", (x - 0.15 + sx, -0.17, 1.54), (0.028, 0.028, 0.12), bmat)
            add_box(f"{name}_bunny_in_{sx}", (x - 0.15 + sx, -0.186, 1.54), (0.014, 0.01, 0.075), pmat)
    elif acc == "frog_hat":
        # Cute green frog hat with two bulging eyes on top
        gmat = make_mat("frog_green", (0.28, 0.68, 0.34), roughness=0.55)
        wmat = make_mat("frog_white", (0.98, 0.98, 0.98), roughness=0.35)
        kmat = make_mat("frog_pupil", (0.06, 0.06, 0.08), roughness=0.30)
        add_box(f"{name}_frog_dome", (x, 0.0, 1.51), (0.47, 0.45, 0.16), gmat)
        for sx in (-0.13, 0.13):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.072, location=(x + sx, -0.06, 1.62))
            bpy.context.active_object.data.materials.append(gmat)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.048, location=(x + sx, -0.11, 1.625))
            bpy.context.active_object.data.materials.append(wmat)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.024, location=(x + sx, -0.152, 1.625))
            bpy.context.active_object.data.materials.append(kmat)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Floor & soft warm studio backdrop
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("floor", (0.24, 0.23, 0.28), 0.75))
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 2.2, 2.4), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("wall", (0.20, 0.25, 0.36), 0.85))

    build_character("sakuta", -0.92, (0.96, 0.82, 0.73), (0.14, 0.17, 0.24), (0.10, 0.11, 0.15), (0.10, 0.09, 0.10), FACES_DIR / "sakuta" / "neutral.png", "headphones")
    build_character("mai", 0.0, (0.98, 0.87, 0.80), (0.92, 0.90, 0.94), (0.22, 0.20, 0.28), (0.16, 0.14, 0.18), FACES_DIR / "mai" / "neutral.png", "bunny_clip")
    build_character("kiki", 0.92, (0.97, 0.84, 0.76), (0.48, 0.76, 0.52), (0.20, 0.28, 0.22), (0.24, 0.18, 0.14), FACES_DIR / "kiki" / "neutral.png", "frog_hat")

    # Lighting
    bpy.ops.object.light_add(type="AREA", location=(-1.8, -2.5, 2.8), rotation=(math.radians(52), 0, math.radians(-30)))
    key = bpy.context.active_object
    key.data.energy = 190
    key.data.size = 2.4

    bpy.ops.object.light_add(type="AREA", location=(2.2, -2.2, 2.1), rotation=(math.radians(60), 0, math.radians(38)))
    fill = bpy.context.active_object
    fill.data.energy = 90
    fill.data.size = 2.0
    fill.data.color = (0.85, 0.92, 1.0)

    # Camera framed on all 3 characters
    bpy.ops.object.camera_add(location=(0.0, -3.55, 1.02), rotation=(math.radians(87), 0, 0))
    cam = bpy.context.active_object
    cam.data.lens = 36
    scene.camera = cam

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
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
