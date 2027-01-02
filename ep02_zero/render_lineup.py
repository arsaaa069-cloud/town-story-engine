"""Render ep02_zero/previews/cast_lineup.png on real town-story-engine R6 bodies.

Uses `make_rounded_cylinder_head` from `blender/char_kit.py` for classic R6
rounded-cylinder heads and beveled R6 torso/arms/legs, with our 3 clean RGBA
`neutral.png` faces wrapped onto the front of each R6 head.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from blender.char_kit import make_rounded_cylinder_head

FACES_DIR = ROOT / "faces"
OUT_PATH = ROOT / "previews" / "cast_lineup.png"


def make_mat(name: str, color: tuple[float, float, float], roughness: float = 0.62):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_r6_head_face_mat(name: str, skin_col: tuple[float, float, float], face_png: Path):
    """Map transparent RGBA face PNG cleanly onto the front (-Y) of an R6 head."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.62
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Mix skin color with RGBA face PNG using alpha
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(face_png))
    tex.extension = "CLIP"

    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*skin_col, 1.0)  # A (skin)
    links.new(tex.outputs["Alpha"], mix.inputs[0])  # Factor
    links.new(tex.outputs["Color"], mix.inputs[7])  # B (face)
    links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def add_r6_box(name: str, loc, size, mat, bevel: float = 0.018):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def add_r6_head(name: str, loc, scale: float, mat):
    """Build a real rounded-cylinder R6 head from char_kit with front planar UVs."""
    part = make_rounded_cylinder_head(radius=0.595, height=1.20, segs_u=28, bevel_rings=4, bevel_r=0.14)
    # Rotate local vertices +90° around X so cylinder stands upright along Z
    verts = [(vx, -vz, vy) for (vx, vy, vz) in part["verts"]]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], part["faces"])
    mesh.update()

    # Planar UV projection on front (-Y) face so face PNG sits centered and unstretched
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if v.y < -0.15:
                u = 0.5 + (v.x / 1.05)
                w = 0.5 + (v.z / 1.08)
                uv_layer.data[li].uv = (u, w)
            else:
                uv_layer.data[li].uv = (0.02, 0.02)

    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.scale = (scale, scale, scale)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_r6_char(name: str, x: float, skin_col, top_col, bot_col, face_png: Path):
    # Classic Roblox R6 proportions scaled nicely in meters (total height ~1.50m)
    # 1 stud ~= 0.28m -> leg=0.56, torso=0.56, head=0.336
    leg_mat = make_mat(f"{name}_bot", bot_col, 0.70)
    top_mat = make_mat(f"{name}_top", top_col, 0.65)
    skin_mat = make_mat(f"{name}_skin", skin_col, 0.60)
    head_mat = make_r6_head_face_mat(f"{name}_head_mat", skin_col, face_png)

    # Legs (standing cleanly on z=0)
    for sx in (-0.145, 0.145):
        add_r6_box(f"{name}_leg_{sx}", (x + sx, 0.0, 0.28), (0.28, 0.28, 0.56), leg_mat)
    # Torso
    add_r6_box(f"{name}_torso", (x, 0.0, 0.84), (0.56, 0.28, 0.56), top_mat)
    # Arms (flush against torso, zero shoulder gap)
    for sx in (-0.425, 0.425):
        add_r6_box(f"{name}_arm_{sx}", (x + sx, 0.0, 0.84), (0.28, 0.28, 0.56), top_mat)
    # Hands (skin cuff at bottom optional — keep pure R6 body block)
    _ = skin_mat
    # Real rounded R6 Head (center z=1.29)
    add_r6_head(f"{name}_head", (x, 0.0, 1.29), 0.305, head_mat)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    # Soft studio floor & backdrop
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("floor", (0.24, 0.25, 0.30), 0.78))
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 2.2, 2.5), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(make_mat("wall", (0.20, 0.24, 0.34), 0.88))

    # Pure R6 bodies only (no hair, no hats, no extra shapes) with our 3 neutral faces
    build_r6_char("sakuta", -1.38, (0.96, 0.82, 0.73), (0.16, 0.20, 0.28), (0.10, 0.11, 0.15), FACES_DIR / "sakuta" / "neutral.png")
    build_r6_char("mai", 0.0, (0.98, 0.87, 0.80), (0.92, 0.90, 0.94), (0.24, 0.22, 0.30), FACES_DIR / "mai" / "neutral.png")
    build_r6_char("kiki", 1.38, (0.97, 0.84, 0.76), (0.48, 0.76, 0.54), (0.20, 0.28, 0.22), FACES_DIR / "kiki" / "neutral.png")

    # Lighting
    bpy.ops.object.light_add(type="AREA", location=(-1.8, -2.6, 2.7), rotation=(math.radians(52), 0, math.radians(-28)))
    key = bpy.context.active_object
    key.data.energy = 210
    key.data.size = 2.4

    bpy.ops.object.light_add(type="AREA", location=(2.2, -2.2, 2.0), rotation=(math.radians(60), 0, math.radians(36)))
    fill = bpy.context.active_object
    fill.data.energy = 100
    fill.data.size = 2.0
    fill.data.color = (0.86, 0.92, 1.0)

    # Camera framed on all 3 R6 characters
    bpy.ops.object.camera_add(location=(0.0, -4.40, 0.98), rotation=(math.radians(87), 0, 0))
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
