"""Clothes and things a character wears, built from simple shapes."""
import math
import os

import bmesh
import bpy
from mathutils import Matrix

import proplib

GEAR = {}
_CACHE = {}
GOLD, WHITE, DARK = "#f7b917", "#fbfbf8", "#23232b"


def gear(names, part, hand=False):
    """hand=True: held in the left hand; the renderer leaves it out of a scene where that arm goes up (hide_hands)."""
    def deco(fn):
        for n in names.split():
            GEAR.setdefault(n, []).append((part + "#hand" if hand else part, fn))
        return fn
    return deco


class Gear(proplib.Kit):
    off = (0, 0, 0)

    def _ob(self, bm, color, loc, *a):
        return super()._ob(bm, color, tuple(loc[i] + self.off[i] for i in range(3)), *a)

    def poly(self, pts, depth, y, color, rough=0.55, emit=0.0, back=False, bevel=0.015, z0=0.0, u0=0.0, scale=1.0):
        """A flat shape (u, z) on the front (or back) whose underside is at y, `depth` thick."""
        s = 1 if back else -1
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new((s * (u0 + u * scale), 0, z0 + z * scale)) for u, z in pts])
        ret = bmesh.ops.extrude_face_region(bm, geom=[f])
        for v in ret["geom"]:
            if isinstance(v, bmesh.types.BMVert):
                v.co.y = -depth if back else depth
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return self._ob(bm, color, (0, y, 0), (0, 0, 0), rough, emit, bevel, False)

    def words(self, body, u, z, y, size, color, tilt=0.0):
        return self.text(body, (-u, y, z), size, color, rot=(90, tilt, 180))

    def line(self, pts, r, color, rough=0.4):
        """A round cord through the points."""
        for a, b in zip(pts, pts[1:]):
            d = [b[i] - a[i] for i in range(3)]
            n = math.sqrt(sum(c * c for c in d))
            th, ph = math.degrees(math.acos(max(-1, min(1, d[2] / n)))), math.degrees(math.atan2(d[1], d[0]))
            self.cyl(r, n + r * 0.6, [(a[i] + b[i]) / 2 for i in range(3)], color, rot=(0, th, ph), sides=8, rough=rough, bevel=0.0)


def _merged(root):
    """All pieces of a kit as one mesh (bevels applied)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    verts, faces, mats, idx, smooth = [], [], [], [], []
    inv = root.matrix_world.inverted()
    kids = list(root.children_recursive)
    for ob in kids:
        if ob.type not in ("MESH", "FONT", "CURVE"):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw, base = inv @ ob.matrix_world, len(verts)
        verts += [tuple(mw @ v.co) for v in me.vertices]
        slots = [s.material for s in ob.material_slots]
        for p in me.polygons:
            m = slots[p.material_index] if slots else None
            if m not in mats:
                mats.append(m)
            faces.append([base + i for i in p.vertices])
            idx.append(mats.index(m))
            smooth.append(p.use_smooth)
        ev.to_mesh_clear()
    out = bpy.data.meshes.new(root.name + "_gear")
    out.from_pydata(verts, [], faces)
    for m in mats:
        out.materials.append(m)
    out.polygons.foreach_set("material_index", idx)
    out.polygons.foreach_set("use_smooth", smooth)
    out.update()
    for ob in kids + [root]:
        bpy.data.objects.remove(ob, do_unlink=True)
    return out


def apply(avatar, name, parts, col):
    if os.environ.get("NO_GEAR"):
        return
    byp = {}
    for part, fn in GEAR.get(avatar, []):
        byp.setdefault(part, []).append(fn)
    for key_part, fns in byp.items():
        part = key_part.split("#")[0]
        if part not in parts:
            continue
        key = (avatar, key_part)
        if key not in _CACHE:
            k = Gear("%s_%s" % (avatar, part.replace(" ", "")))
            for fn in fns:
                fn(k)
            _CACHE[key] = _merged(k.root)
        ob = bpy.data.objects.new("%s_%s_gear" % (name, part), _CACHE[key])
        ob["gear"] = 1
        if "#hand" in key_part:
            ob["hand"] = 1
        ob.parent = parts[part]
        ob.matrix_parent_inverse = Matrix.Identity(4)
        col.objects.link(ob)


def hide_hands(rigs, frames, order="XYZ", limit=75.0):
    """A bag in front of the face looks wrong: leave hand things out of a scene where the left arm goes up past `limit`."""
    from mathutils import Euler, Vector
    down = Vector((0, 0, -1))
    for name, rig in rigs.items():
        obs = [o for o in rig["collection"].objects if o.get("hand")]
        if not obs:
            continue
        top = 0.0
        for fr in frames[::3]:
            e = fr["actors"].get(name, {}).get("joints", {}).get("Left Arm")
            if e:
                o = order.get("Left Arm", "XYZ") if isinstance(order, dict) else order
                top = max(top, math.degrees((Euler(e, o).to_matrix() @ down).angle(down)))
        if top > limit:
            for o in obs:
                rig["collection"].objects.unlink(o)
                bpy.data.objects.remove(o, do_unlink=True)


# ------------------------------------------------------------------ pieces many characters use

def sneaker(k, color, sole=WHITE, lace=WHITE, toe=None):
    k.box((1.1, 1.34, 0.16), (0, 0.13, -0.93), sole, bevel=0.06)
    k.box((1.06, 1.08, 0.4), (0, 0.0, -0.68), color, bevel=0.1)
    k.box((1.06, 0.42, 0.26), (0, 0.55, -0.74), toe or color, bevel=0.1)
    for i in range(2):
        k.box((0.52, 0.07, 0.06), (0, 0.56, -0.5 - i * 0.09), lace, bevel=0.02)
    k.box((1.075, 0.6, 0.07), (0, -0.05, -0.72), sole, bevel=0.0)                 # side stripe


def dress_shoe(k, color=DARK, buckle=None):
    k.box((1.08, 1.32, 0.1), (0, 0.12, -0.96), "#15100d", bevel=0.03)
    k.box((1.05, 1.04, 0.3), (0, 0.0, -0.77), color, rough=0.15, bevel=0.08)
    k.box((1.04, 0.48, 0.22), (0, 0.52, -0.81), color, rough=0.15, bevel=0.1)
    if buckle:
        k.box((0.4, 0.06, 0.2), (0, 0.6, -0.68), buckle, rough=0.2, bevel=0.03)


def curly_moustache(k, color, z=-0.19, y=0.6, s=1.0):
    for sx in (-1, 1):
        k.sphere(0.15 * s, (sx * 0.12 * s, y, z), color, scale=(1.25, 0.55, 0.62), rough=0.8)
        k.sphere(0.11 * s, (sx * 0.29 * s, y - 0.04, z + 0.0), color, scale=(1.2, 0.55, 0.6), rough=0.8)
        k.torus(0.075 * s, 0.032 * s, (sx * 0.42 * s, y - 0.1, z + 0.075), color, rot=(90, 0, 0), seg=14, ring=6, rough=0.8)


BOLT = [(0.12, 0.52), (-0.32, -0.06), (-0.04, -0.06), (-0.14, -0.52), (0.32, 0.12), (0.04, 0.12), (0.26, 0.52)]
