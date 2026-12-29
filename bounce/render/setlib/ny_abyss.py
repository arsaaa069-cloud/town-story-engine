"""ny_abyss: Dark vertical ice shaft / abyss with rushing ice shards, snow particles & cold blue light from below."""
import math
import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _ny_common as C  # noqa: E402
from sets import emit_mat  # noqa: E402


def build(rng, lk):
    C.build_night_sky(zenith="#01030a", mid="#020718", horizon="#061430", stars=0)

    # Displaced dark vertical chasm walls completely encircling the falling camera/hero
    wall_m = C.ice_mat("ny_ab_wall", "#0f233f", rough=0.45, emit_str=0.05, coat=0.45)
    me = bpy.data.meshes.new("ny_ab_shaft")
    bm = bmesh.new()
    segs, rings = 24, 22
    z_lo, z_hi = -65.0, 48.0
    grid = []
    for r in range(rings + 1):
        z = z_lo + (z_hi - z_lo) * (r / float(rings))
        rad_base = 12.5 + 1.8 * math.sin(r * 0.65)
        row = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            jit = rng.uniform(-1.6, 1.6)
            rad = rad_base + jit
            v = bm.verts.new((rad * math.cos(a), rad * math.sin(a), z))
            row.append(v)
        grid.append(row)
    for r in range(rings):
        for s in range(segs):
            s2 = (s + 1) % segs
            # Face inward toward axis
            bm.faces.new((grid[r][s], grid[r + 1][s], grid[r + 1][s2], grid[r][s2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Flip normals inward for an enclosed shaft
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False  # faceted ice cave rock planes catch dramatic cyan light
    me.materials.append(wall_m)
    ob = C._link(bpy.data.objects.new("ny_ab_shaft", me))
    ob.visible_shadow = False

    # Deep dark icy floor / bottom glowing void far below
    glow_bot = emit_mat("ny_ab_bot", "#1f85ff", 4.5)
    C.cyl("ny_ab_glow_disc", (0, 0, -58.0), 14.0, 14.0, 0.8, glow_bot, segs=20, shadow=False)
    C.point_light("ny_ab_core_light", (0, 0, -24.0), 1400.0, color="#2ea6ff", radius=4.0, shadow=False)
    C.point_light("ny_ab_mid_light", (0, 0, -6.0), 560.0, color="#55c8ff", radius=3.0, shadow=False)
    C.point_light("ny_ab_hero_fill", (0, 8.5, 4.5), 620.0, color="#7be2ff", radius=3.5, shadow=False)

    # Ice ribs jutting out of the chasm walls for vertical speed parallax
    rib_m = C.ice_mat("ny_ab_rib", "#3b8fd1", rough=0.18, emit_str=0.22, coat=0.9)
    for k in range(28):
        a = rng.uniform(0, 2.0 * math.pi)
        z = rng.uniform(-35.0, 32.0)
        rad = rng.uniform(8.8, 11.4)
        C.cyl(f"ny_ab_ledge_{k}", (rad * math.cos(a), rad * math.sin(a), z),
              rng.uniform(0.9, 1.8), 0.12, rng.uniform(3.2, 5.5), rib_m, segs=5,
              rot=(rng.uniform(-0.4, 0.4), math.radians(78), a), shadow=False)

    # Animated rushing ice shards & snow streaks flying UP past the falling hero
    shard_m = C.ice_mat("ny_ab_shard", "#9be7ff", rough=0.08, emit_str=0.85, coat=1.0)
    snow_m = emit_mat("ny_ab_snow", "#dff4ff", 2.2)
    for k in range(36):
        is_shard = (k % 3 == 0)
        a = rng.uniform(0, 2.0 * math.pi)
        r = rng.uniform(2.8, 9.2)
        z0 = rng.uniform(-16.0, 14.0)
        spd = rng.uniform(0.55, 1.15)
        if is_shard:
            sp = C.cyl(f"ny_ab_sh_{k}", (r * math.cos(a), r * math.sin(a), z0), 0.22, 0.03, rng.uniform(0.9, 1.8),
                       shard_m, segs=5, rot=(rng.uniform(0, 3), rng.uniform(0, 3), 0), shadow=False)
        else:
            sp = C.sphere(f"ny_ab_sn_{k}", (r * math.cos(a), r * math.sin(a), z0), rng.uniform(0.08, 0.18),
                          snow_m, segs=6, rings=4, scale=(1.0, 1.0, 2.6), shadow=False)
        for f in range(1, 72):
            dz = ((f - 1) * spd) % 28.0
            sp.location = (r * math.cos(a), r * math.sin(a), -12.0 + ((z0 + 12.0 + dz) % 28.0))
            sp.keyframe_insert("location", frame=f)

    C.build_volume_box("ny_ab_vol", loc=(0.0, 0.0, 0.0), size=(30.0, 30.0, 70.0), density=0.011, color="#2e8cff")
