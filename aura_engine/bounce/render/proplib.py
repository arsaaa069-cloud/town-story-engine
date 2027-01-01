"""Prop library (Blender side): chunky, bevelled, Roblox-style props built from code. Sizes and hand grips:
core/propinfo.py. Every builder makes its parts around a root empty: base at z = 0, front facing +y, 1 unit = 1 stud.

    root = build("cookie_jar")            # -> empty with the parts parented to it
"""
import math
import random

import bmesh
import bpy

import sets as S

_MATS = {}


def _m(color, rough=0.5, emit=0.0, spec=0.35):
    key = (color, rough, emit)
    if key not in _MATS:
        _MATS[key] = S.mat("prop_%s" % color.strip("#"), color, rough, emit, spec)
    return _MATS[key]


class Kit:
    def __init__(self, name):
        self.root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(self.root)
        self.name = name

    def _ob(self, bm, color, loc, rot, rough, emit, bevel, smooth):
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        me.materials.append(_m(color, rough, emit))
        ob = bpy.data.objects.new(self.name + "_part", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = self.root
        ob.location = loc
        ob.rotation_euler = tuple(math.radians(a) for a in rot)
        if bevel:
            md = ob.modifiers.new("bevel", "BEVEL")
            md.width = bevel
            md.segments = 2
            md.limit_method = "ANGLE"
        return ob

    def box(self, size, loc, color, rot=(0, 0, 0), rough=0.5, emit=0.0, bevel=0.05):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        return self._ob(bm, color, loc, rot, rough, emit, min(bevel, min(size) * 0.3), False)

    def cyl(self, r, h, loc, color, rot=(0, 0, 0), r2=None, sides=24, rough=0.5, emit=0.0, bevel=0.03):
        """Cylinder / frustum centred on loc (axis = local z before rot)."""
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=sides, radius1=r,
                              radius2=r if r2 is None else r2, depth=h)
        return self._ob(bm, color, loc, rot, rough, emit, min(bevel, h * 0.3, r * 0.3), True)

    def torus(self, R, r, loc, color, rot=(0, 0, 0), seg=28, ring=10, rough=0.6, emit=0.0):
        bm = bmesh.new()
        rows = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            row = []
            for j in range(ring):
                b = 2 * math.pi * j / ring
                x = (R + r * math.cos(b)) * math.cos(a)
                y = (R + r * math.cos(b)) * math.sin(a)
                z = r * math.sin(b)
                row.append(bm.verts.new((x, y, z)))
            rows.append(row)
        for i in range(seg):
            for j in range(ring):
                a, b = rows[i][j], rows[(i + 1) % seg][j]
                c, d = rows[(i + 1) % seg][(j + 1) % ring], rows[i][(j + 1) % ring]
                bm.faces.new((a, b, c, d))
        return self._ob(bm, color, loc, rot, rough, emit, 0.0, True)

    def sphere(self, r, loc, color, scale=(1, 1, 1), rough=0.5, emit=0.0):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r)
        bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
        return self._ob(bm, color, loc, (0, 0, 0), rough, emit, 0.0, True)


    def text(self, body, loc, size, color, rot=(90, 0, 180), emit=0.0):
        """Lettering that faces +y."""
        import sets_school as K
        ob = K.text(body, loc, size, color, rot=tuple(math.radians(a) for a in rot), extrude=0.02, emit=emit)
        ob.parent = self.root
        return ob

    def picture(self, w, h, loc, path, rot=(0, 0, 0)):
        """A picture file on a flat card that faces +y (a little self-lit, so it reads in a dark room)."""
        me = bpy.data.meshes.new(self.name + "_pic")
        me.from_pydata([(w / 2, 0, -h / 2), (-w / 2, 0, -h / 2), (-w / 2, 0, h / 2), (w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new()
        for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[i].uv = c
        me.materials.append(picture_mat(path))
        ob = bpy.data.objects.new(self.name + "_pic", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent, ob.location = self.root, loc
        ob.rotation_euler = tuple(math.radians(a) for a in rot)
        return ob

    def light(self, loc, color, energy, radius=0.3):
        ob = S.point(loc, color, energy, radius)
        ob.parent = self.root
        return ob


def picture_mat(path):
    key = ("picture", path)
    if key not in _MATS:
        m = bpy.data.materials.new("picture")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        tx = m.node_tree.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(path, check_existing=True)
        m.node_tree.links.new(tx.outputs["Color"], b.inputs["Base Color"])
        m.node_tree.links.new(tx.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.35
        b.inputs["Roughness"].default_value = 0.6
        _MATS[key] = m
    return _MATS[key]


# ------------------------------------------------------------------ hand props

def controller(k):
    k.box((1.1, 0.55, 0.32), (0, 0, 0.16), "#2b2f3a", bevel=0.12)
    for sx in (-1, 1):
        k.box((0.36, 0.5, 0.36), (sx * 0.52, -0.15, 0.16), "#2b2f3a", rot=(0, 0, sx * 18), bevel=0.14)
    k.cyl(0.11, 0.12, (-0.28, 0.08, 0.36), "#111318")                           # sticks
    k.cyl(0.11, 0.12, (0.12, -0.1, 0.36), "#111318")
    for (x, y, c) in ((0.38, 0.14, "#ef4444"), (0.48, 0.04, "#3b82f6"), (0.28, 0.04, "#22c55e"), (0.38, -0.06, "#facc15")):
        k.cyl(0.05, 0.06, (x, y, 0.34), c, bevel=0.01)
    k.box((0.3, 0.12, 0.04), (0, 0.12, 0.33), "#60a5fa", emit=0.8, bevel=0.01)  # light bar


def mug(k):
    k.cyl(0.32, 0.8, (0, 0, 0.4), "#f8fafc", sides=24)
    k.cyl(0.27, 0.05, (0, 0, 0.78), "#5b3a1e", bevel=0.0)                       # coffee
    k.torus(0.2, 0.06, (0.36, 0, 0.42), "#f8fafc", rot=(90, 0, 0))
    k.cyl(0.325, 0.12, (0, 0, 0.5), "#ef4444", bevel=0.01)                      # stripe


def knife(k):
    k.box((0.16, 0.8, 0.12), (0, -0.55, 0.06), "#3a2416", bevel=0.05)            # handle
    k.box((0.2, 0.08, 0.16), (0, -0.13, 0.06), "#9ca3af", bevel=0.02)            # bolster
    k.box((0.22, 1.05, 0.03), (0, 0.45, 0.06), "#e5e7eb", rough=0.2, bevel=0.01)  # blade
    k.box((0.12, 0.25, 0.03), (0.04, 0.95, 0.06), "#e5e7eb", rot=(0, 0, 20), rough=0.2, bevel=0.01)


def soda(k):
    k.cyl(0.26, 0.95, (0, 0, 0.475), "#dc2626", sides=24, rough=0.3)
    k.cyl(0.2, 0.05, (0, 0, 0.97), "#d1d5db", rough=0.25)
    k.cyl(0.265, 0.25, (0, 0, 0.55), "#f8fafc", bevel=0.0)                       # label band


def toothbrush(k):
    k.box((0.12, 1.2, 0.1), (0, 0, 0.05), "#38bdf8", bevel=0.04)
    k.box((0.16, 0.32, 0.12), (0, 0.55, 0.15), "#f8fafc", bevel=0.03)            # bristles
    k.box((0.14, 0.2, 0.05), (0, 0.6, 0.24), "#7dd3fc", bevel=0.02)             # toothpaste


def ticket(k):
    k.box((1.0, 0.03, 0.5), (0, 0, 0.25), "#fbbf24", bevel=0.01)
    k.box((0.04, 0.035, 0.5), (0.3, 0, 0.25), "#b45309", bevel=0.0)
    k.box((0.5, 0.035, 0.12), (-0.15, 0, 0.32), "#7c2d12", bevel=0.0)


def remote(k):
    k.box((0.36, 1.2, 0.16), (0, 0, 0.08), "#1f2937", bevel=0.08)
    k.cyl(0.07, 0.04, (0, 0.42, 0.17), "#ef4444", bevel=0.01)
    for i in range(3):
        for j in range(2):
            k.box((0.08, 0.08, 0.03), (-0.07 + j * 0.14, 0.1 - i * 0.16, 0.17), "#9ca3af", bevel=0.01)


def remote_floor(k):
    remote(k)


def cookie(k):
    k.cyl(0.28, 0.12, (0, 0, 0.06), "#c98a4b", sides=20, bevel=0.04)
    rng = random.Random(3)
    for _ in range(5):
        k.box((0.06, 0.06, 0.04), (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0.13), "#3b2314", bevel=0.01)


def pizza_slice(k):
    me = bmesh.new()
    v = [me.verts.new(p) for p in ((-0.5, 0.7, 0), (0.5, 0.7, 0), (0, -0.7, 0))]
    me.faces.new(v)
    ret = bmesh.ops.extrude_face_region(me, geom=me.faces[:])
    for vv in [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]:
        vv.co.z = 0.08
    k._ob(me, "#f59e0b", (0, 0, 0), (0, 0, 0), 0.6, 0.0, 0.02, False)
    k.box((1.0, 0.18, 0.14), (0, 0.66, 0.07), "#d97706", bevel=0.06)             # crust
    for (x, y) in ((-0.15, 0.3), (0.15, 0.25), (0.0, -0.05), (0.05, 0.45)):
        k.cyl(0.09, 0.03, (x, y, 0.1), "#b91c1c", bevel=0.0)                     # pepperoni


def homework(k):
    k.box((1.3, 1.7, 0.08), (0, 0, 0.04), "#2563eb", bevel=0.03)                 # notebook cover
    k.box((1.2, 1.6, 0.04), (0.02, 0, 0.09), "#f8fafc", bevel=0.01)
    for i in range(6):
        k.box((1.0, 0.025, 0.005), (0.05, 0.6 - i * 0.22, 0.112), "#93c5fd", bevel=0.0)
    k.box((0.08, 0.9, 0.08), (0.3, -0.1, 0.16), "#facc15", rot=(0, 0, 30), bevel=0.02)  # pencil


def homework_desk(k):
    for i, (dx, dy, r) in enumerate(((0, 0, 0), (0.25, 0.1, 12), (-0.3, -0.05, -9))):
        k.box((1.2, 1.55, 0.02), (dx, dy, 0.012 + i * 0.022), "#f8fafc", rot=(0, 0, r), bevel=0.0)
    k.box((0.08, 0.9, 0.08), (0.5, 0.2, 0.1), "#facc15", rot=(0, 0, 30), bevel=0.02)


# ------------------------------------------------------------------ table / floor props

def lamp(k):
    k.cyl(0.55, 0.15, (0, 0, 0.075), "#374151", bevel=0.05)
    k.cyl(0.08, 2.2, (0, 0, 1.25), "#9ca3af")
    k.cyl(0.65, 0.8, (0, 0, 2.7), "#fde68a", r2=0.38, rough=0.8, emit=0.6)
    k.sphere(0.2, (0, 0, 2.45), "#fff7d6", emit=2.0)


def lamp_broken(k):
    k.cyl(0.55, 0.15, (-0.6, 0.2, 0.075), "#374151", bevel=0.05)                  # base on its side
    k.cyl(0.08, 2.0, (0.2, -0.1, 0.12), "#9ca3af", rot=(0, 90, 25))               # pole lying down
    k.cyl(0.65, 0.8, (1.2, -0.4, 0.45), "#fde68a", r2=0.38, rot=(80, 0, 40), rough=0.8)   # shade tipped over
    rng = random.Random(7)
    for _ in range(6):                                                             # bulb glass shards
        s = rng.uniform(0.1, 0.22)
        k.box((s, s * 0.7, 0.03), (rng.uniform(-1.2, 1.4), rng.uniform(-1.0, 1.0), 0.02), "#e0f2fe",
              rot=(0, 0, rng.uniform(0, 90)), rough=0.15, bevel=0.0)


def mud(k):
    k.cyl(1.4, 0.04, (0, 0, 0.02), "#5b3a1e", sides=14, rough=0.9, bevel=0.0)
    k.cyl(0.8, 0.045, (1.2, 0.6, 0.022), "#4a2e17", sides=11, rough=0.9, bevel=0.0)
    for i in range(4):                                                              # muddy footprints leading off
        side = 0.35 if i % 2 else -0.35
        k.box((0.45, 0.75, 0.02), (1.6 + i * 0.75, -0.6 + side * 0.3, 0.012), "#5b3a1e", rot=(0, 0, -70), rough=0.9,
              bevel=0.0)


def cookie_jar(k):
    k.cyl(0.6, 1.2, (0, 0, 0.6), "#bfe3f5", rough=0.15, sides=28)                  # glass
    k.cyl(0.66, 0.2, (0, 0, 1.3), "#b45309", sides=28)                             # lid
    k.sphere(0.16, (0, 0, 1.48), "#92400e")
    k.box((0.7, 0.04, 0.35), (0, 0.6, 0.65), "#fef3c7", bevel=0.02)                # label
    k.box((0.5, 0.045, 0.08), (0, 0.61, 0.7), "#b45309", bevel=0.0)


def plates_broken(k):
    rng = random.Random(11)
    for _ in range(9):
        s = rng.uniform(0.3, 0.7)
        x, y = rng.uniform(-1.4, 1.4), rng.uniform(-1.1, 1.1)
        k.box((s, s * 0.6, 0.05), (x, y, 0.03), "#f8fafc", rot=(rng.uniform(-8, 8), 0, rng.uniform(0, 180)), rough=0.7,
              bevel=0.01)
        k.box((s * 0.9, 0.04, 0.055), (x, y + s * 0.25, 0.035), "#2563eb", rot=(0, 0, rng.uniform(0, 180)), bevel=0.0)
    k.cyl(0.5, 0.06, (1.0, -0.8, 0.03), "#f8fafc", r2=0.4, rough=0.7)               # one plate still whole


def tray(k):
    k.box((1.8, 1.3, 0.1), (0, 0, 0.05), "#ff7a59", bevel=0.05)
    for sx in (-1, 1):
        k.box((0.08, 1.3, 0.16), (sx * 0.86, 0, 0.12), "#e8663f", bevel=0.03)
    k.cyl(0.35, 0.08, (-0.45, 0.15, 0.14), "#f8fafc", rough=0.6)                     # plate
    k.sphere(0.24, (-0.45, 0.15, 0.24), "#fbbf24", scale=(1, 1, 0.5))               # mac and cheese
    k.box((0.55, 0.4, 0.22), (0.35, 0.25, 0.21), "#7cb342", bevel=0.06)              # salad cup
    k.box((0.3, 0.3, 0.45), (0.45, -0.35, 0.32), "#f8fafc", bevel=0.05)              # milk carton
    k.box((0.31, 0.31, 0.12), (0.45, -0.35, 0.4), "#3b82f6", bevel=0.02)
    k.box((0.5, 0.35, 0.1), (-0.3, -0.35, 0.15), "#c98a4b", bevel=0.04)              # cookie


def plate_stack(k):
    for i in range(5):
        k.cyl(0.75, 0.08, (0, 0, 0.05 + i * 0.1), "#f8fafc", r2=0.65, rough=0.7)
        k.cyl(0.76, 0.02, (0, 0, 0.08 + i * 0.1), "#60a5fa", bevel=0.0)


def pizza_box(k):
    k.box((2.4, 2.4, 0.3), (0, 0, 0.15), "#d4a373", rough=0.8)
    k.box((2.4, 0.06, 2.4), (0, -1.2, 1.3), "#d4a373", rot=(-15, 0, 0), rough=0.8)  # open lid
    k.box((1.2, 0.07, 0.5), (0, -1.22, 1.6), "#dc2626", rot=(-15, 0, 0), rough=0.8)
    k.cyl(1.05, 0.08, (0, 0, 0.34), "#d97706")
    k.cyl(0.95, 0.06, (0, 0, 0.39), "#f59e0b")
    for a in range(8):
        r = 0.55 if a % 2 else 0.3
        k.cyl(0.13, 0.04, (r * math.cos(a), r * math.sin(a), 0.43), "#b91c1c", bevel=0.0)


def nest(k):
    for i in range(3):
        k.torus(0.7 - i * 0.05, 0.16, (0, 0, 0.18 + i * 0.13), ("#7a5230", "#8b6238", "#6b4423")[i])
    k.cyl(0.62, 0.12, (0, 0, 0.12), "#6b4423")
    for (x, y) in ((-0.18, 0.1), (0.15, 0.12), (0.0, -0.18)):
        k.sphere(0.17, (x, y, 0.32), "#bfdbfe", scale=(1, 1, 1.3))                   # eggs


def night_light(k):
    k.box((0.5, 0.15, 0.5), (0, 0, 0.25), "#f8fafc", bevel=0.06)
    k.sphere(0.2, (0, 0.1, 0.3), "#fff3a0", scale=(1, 0.6, 1), emit=4.0)


def console(k):
    k.box((3.0, 1.4, 1.2), (0, 0, 0.6), "#8b5a2b", rough=0.7)                    # TV stand
    k.box((2.8, 0.25, 1.6), (0, -0.2, 2.0), "#111318", rough=0.3, bevel=0.06)     # TV
    k.box((2.5, 0.05, 1.35), (0, -0.06, 2.0), "#38bdf8", emit=1.2, bevel=0.0)     # game on screen
    k.box((1.6, 0.06, 0.35), (0, -0.04, 2.25), "#22c55e", emit=1.4, bevel=0.0)
    k.box((0.9, 0.8, 0.25), (0.6, 0.1, 1.33), "#f8fafc", bevel=0.06)              # console


def skateboard(k):
    k.box((0.8, 2.6, 0.08), (0, 0, 0.36), "#7c3aed", bevel=0.04)
    k.box((0.78, 2.4, 0.01), (0, 0, 0.405), "#1f2937", bevel=0.0)                 # grip tape
    for y in (-0.85, 0.85):
        k.box((0.6, 0.12, 0.12), (0, y, 0.26), "#9ca3af", bevel=0.02)
        for x in (-0.33, 0.33):
            k.cyl(0.12, 0.12, (x, y, 0.13), "#facc15", rot=(0, 90, 0))


def bike(k):
    for y in (-1.6, 1.6):
        k.torus(0.8, 0.12, (0, y, 0.92), "#111318", rot=(0, 90, 0))
        k.cyl(0.08, 0.2, (0, y, 0.92), "#9ca3af", rot=(0, 90, 0))
        for a in range(0, 180, 45):                                                   # spokes
            k.box((0.03, 1.5, 0.03), (0, y, 0.92), "#d1d5db", rot=(a, 0, 0), bevel=0.0)
    col = "#ef4444"
    k.box((0.14, 2.1, 0.14), (0, 0.1, 1.75), col, rot=(-8, 0, 0), bevel=0.05)        # top tube
    k.box((0.14, 1.8, 0.14), (0, -0.6, 1.25), col, rot=(38, 0, 0), bevel=0.05)        # down tube
    k.box((0.14, 0.14, 1.3), (0, -0.55, 1.55), col, rot=(-15, 0, 0), bevel=0.05)      # seat tube
    k.box((0.14, 0.14, 1.2), (0, 1.35, 1.45), col, rot=(18, 0, 0), bevel=0.05)        # fork
    k.box((0.4, 0.8, 0.14), (0, -0.75, 2.27), "#1f2937", bevel=0.06)                   # seat
    k.box((1.4, 0.12, 0.12), (0, 1.15, 2.2), "#1f2937", bevel=0.04)                    # handlebar
    k.cyl(0.18, 0.2, (0, -0.1, 0.92), "#9ca3af", rot=(0, 90, 0))                        # pedals hub


def swing_set(k):
    wood, rope = "#8b5a2b", "#d6c4a8"
    for x in (-4.8, 4.8):
        for dy in (-1.6, 1.6):
            k.box((0.35, 0.35, 7.3), (x, dy * 0.5, 3.4), wood, rot=(math.degrees(math.atan2(dy, 7.0)) * -1, 0, 0),
                  bevel=0.06)
    k.box((10.0, 0.4, 0.4), (0, 0, 6.9), wood, bevel=0.06)
    for x in (-2.2, 2.2):
        for dx in (-0.55, 0.55):
            k.cyl(0.05, 5.2, (x + dx, 0, 4.25), rope, sides=8)
        k.box((1.4, 0.6, 0.12), (x, 0, 1.6), "#ef4444" if x < 0 else "#3b82f6", bevel=0.04)   # seats


def bleachers(k):
    for i in range(4):
        z = 0.9 + i * 1.0
        y = 2.0 - i * 1.3
        k.box((12.0, 1.0, 0.18), (0, y, z), "#cbd5e1", rough=0.3, bevel=0.03)              # bench plank
        k.box((12.0, 0.12, z - 0.1), (0, y + 0.55, (z - 0.1) / 2), "#64748b", bevel=0.0)      # riser
    for x in (-5.8, -2, 2, 5.8):
        k.box((0.2, 5.4, 0.2), (x, 0.0, 2.2), "#475569", rot=(-37, 0, 0), bevel=0.03)


def stairs(k):
    for i in range(6):
        k.box((5.0, 1.0, 0.5 * (i + 1)), (0, 2.5 - i * 1.0, 0.25 * (i + 1)), "#d6d3d1", rough=0.8, bevel=0.04)
    for x in (-2.6, 2.6):
        k.box((0.15, 6.4, 0.15), (x, 0, 3.4), "#9ca3af", rot=(-26, 0, 0), bevel=0.04)       # rails
        for i in range(4):
            k.box((0.12, 0.12, 1.2), (x, 2.2 - i * 1.6, 0.5 * (2 + i * 1.6) + 0.6), "#9ca3af", bevel=0.03)


# ------------------------------------------------------------------ cooties props (2026-11-19)

def marker(k):
    # chunky cartoon marker (about 1.7x real size, so it reads in a medium shot)
    k.cyl(0.24, 1.9, (0, 0, 0.95), "#f8fafc", sides=16, bevel=0.05)                    # barrel
    k.cyl(0.26, 0.7, (0, 0, 2.15), "#16a34a", sides=16, bevel=0.05)                     # cap
    k.cyl(0.25, 0.3, (0, 0, 0.6), "#16a34a", sides=16, bevel=0.03)                      # colour band
    k.cyl(0.11, 0.24, (0, 0, 2.62), "#16a34a", r2=0.04, sides=12, bevel=0.0)            # nib


def pool_noodle(k):
    k.cyl(0.32, 5.0, (0, 1.9, 0.32), "#f472b6", rot=(90, 0, 0), sides=10, rough=0.7, bevel=0.06)
    k.cyl(0.12, 5.02, (0, 1.9, 0.32), "#be185d", rot=(90, 0, 0), sides=10, bevel=0.0)   # hollow core


def oven_mitt(k):
    k.box((0.75, 0.6, 1.0), (0, 0, 0.5), "#ef4444", rough=0.9, bevel=0.22)
    k.box((0.3, 0.45, 0.55), (0.42, 0.05, 0.62), "#ef4444", rot=(0, 25, 0), rough=0.9, bevel=0.12)  # thumb
    k.box((0.8, 0.65, 0.25), (0, 0, 0.05), "#fde68a", rough=0.9, bevel=0.08)            # cuff


def mailbag(k):
    k.box((1.5, 0.6, 1.2), (0, 0, 0.6), "#1e3a8a", rough=0.8, bevel=0.15)
    k.box((1.52, 0.62, 0.45), (0, 0.02, 1.0), "#1e40af", rough=0.8, bevel=0.1)          # flap
    for i, c in enumerate(("#f8fafc", "#fde68a", "#f8fafc")):                            # letters poking out
        k.box((0.5, 0.06, 0.4), (-0.4 + i * 0.4, -0.1, 1.3), c, rot=(0, 0, 6 - i * 6), bevel=0.01)


def microphone(k):
    k.cyl(0.6, 0.12, (0, 0, 0.06), "#1f2937", sides=20)
    k.cyl(0.07, 4.2, (0, 0, 2.15), "#4b5563", sides=10, bevel=0.0)
    k.cyl(0.12, 0.6, (0, 0.1, 4.35), "#111827", rot=(-25, 0, 0), sides=12)
    k.sphere(0.2, (0, 0.25, 4.65), "#9ca3af", rough=0.3)


def soccer_ball(k):
    k.sphere(0.65, (0, 0, 0.65), "#f8fafc", rough=0.4)
    for i in range(12):                                   # small dark patches spread over the whole ball
        th = math.acos(1 - 2 * (i + 0.5) / 12)
        ph = math.pi * (1 + 5 ** 0.5) * i
        x, y, z = math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)
        k.sphere(0.13, (0.6 * x, 0.6 * y, 0.65 + 0.6 * z), "#111827", rough=0.4)


def cereal_bowl(k):
    k.cyl(0.65, 0.5, (0, 0, 0.25), "#60a5fa", r2=0.8, sides=24, bevel=0.04)
    k.cyl(0.72, 0.06, (0, 0, 0.47), "#fef3c7", sides=24, bevel=0.0)                     # milk
    for i in range(9):
        a = i * 0.7
        k.torus(0.1, 0.04, (math.cos(a) * 0.4 * (i % 3) / 2, math.sin(a) * 0.4 * (i % 3) / 2, 0.52),
                ("#f59e0b", "#ef4444", "#22c55e")[i % 3], seg=10, ring=6)
    k.box((0.12, 1.1, 0.06), (0.35, 0.2, 0.62), "#d1d5db", rot=(20, 0, 30), rough=0.25, bevel=0.02)  # spoon


def wedding_arch(k):
    for x in (-3.4, 3.4):
        k.box((0.4, 0.4, 6.0), (x, 0, 3.0), "#f8fafc", bevel=0.08)
    for i in range(9):                                                                   # arched top
        a = math.radians(180 * i / 8)
        k.box((0.5, 0.5, 0.9), (-3.4 * math.cos(a), 0, 6.0 + 1.6 * math.sin(a)), "#f8fafc", rot=(0, -90 + 180 * i / 8, 0), bevel=0.08)
    for i in range(14):                                                                  # flowers
        a = math.radians(180 * i / 13)
        k.sphere(0.32, (-3.4 * math.cos(a), 0.25, 6.0 + 1.6 * math.sin(a)), ("#f9a8d4", "#fde68a", "#f8fafc")[i % 3])
    for x in (-3.4, 3.4):
        for j in range(4):
            k.sphere(0.28, (x, 0.25, 1.2 + j * 1.3), ("#f9a8d4", "#86efac")[j % 2])


def rocking_chair(k):
    wood = "#92400e"
    for x in (-0.9, 0.9):
        k.box((0.2, 2.6, 0.2), (x, 0, 0.15), wood, rot=(0, 0, 0), bevel=0.06)           # rockers
        k.box((0.2, 0.2, 1.4), (x, 0.8, 0.85), wood, bevel=0.05)
        k.box((0.2, 0.2, 3.4), (x, -0.8, 1.9), wood, rot=(-8, 0, 0), bevel=0.05)
        k.box((0.18, 1.6, 0.18), (x, 0.05, 2.3), wood, bevel=0.05)                     # arms
    k.box((2.0, 1.8, 0.25), (0, 0, 1.55), wood, bevel=0.06)                             # seat
    k.box((1.6, 0.18, 2.0), (0, -0.85, 2.9), wood, rot=(-8, 0, 0), bevel=0.06)          # back
    k.box((1.7, 1.5, 0.2), (0, 0.05, 1.75), "#dc2626", rough=0.9, bevel=0.08)           # cushion


def shelf_photo(k):
    k.box((3.0, 0.9, 0.18), (0, 0, 0), "#a16207", bevel=0.04)
    k.box((1.0, 0.12, 1.2), (-0.6, 0.0, 0.7), "#78350f", rot=(-8, 0, 0), bevel=0.04)    # frame
    k.box((0.8, 0.04, 1.0), (-0.6, 0.07, 0.7), "#93c5fd", rot=(-8, 0, 0), bevel=0.0)    # photo
    k.box((0.3, 0.05, 0.45), (-0.6, 0.1, 0.6), "#ef4444", rot=(-8, 0, 0), bevel=0.0)    # kid in the photo
    k.box((0.22, 0.05, 0.22), (-0.6, 0.1, 0.92), "#facc15", rot=(-8, 0, 0), bevel=0.0)


def sandbox(k):
    for (sx, sy, x, y) in ((9.0, 0.6, 0, 3.9), (9.0, 0.6, 0, -3.9), (0.6, 8.4, 4.2, 0), (0.6, 8.4, -4.2, 0)):
        k.box((sx, sy, 0.9), (x, y, 0.45), "#a16207", rough=0.8, bevel=0.08)
    k.box((7.8, 7.2, 0.5), (0, 0, 0.3), "#f2d48a", rough=1.0, bevel=0.0)                # sand
    k.box((1.0, 1.0, 0.8), (-2.5, 1.5, 0.75), "#ef4444", rot=(0, 0, 20), bevel=0.12)    # toy bucket
    k.box((0.4, 1.2, 0.15), (2.0, -1.8, 0.6), "#3b82f6", rot=(10, 0, -30), bevel=0.05)  # spade
    for i in range(5):                                                                   # mounds
        k.sphere(0.9, (-2.6 + i * 1.3, -0.6 + (i % 2) * 1.4, 0.45), "#ebc877", scale=(1, 1, 0.45), rough=1.0)


def slide(k):
    k.box((3.0, 3.0, 0.3), (0, -3.0, 5.0), "#f59e0b", bevel=0.08)                       # deck
    for (x, y) in ((-1.4, -4.4), (1.4, -4.4), (-1.4, -1.6), (1.4, -1.6)):
        k.cyl(0.18, 5.0, (x, y, 2.5), "#2563eb", sides=12)
    for i in range(6):                                                                   # ladder
        k.box((2.0, 0.2, 0.2), (0, -4.6, 0.8 * (i + 1)), "#2563eb", bevel=0.05)
    k.box((2.4, 8.0, 0.25), (0, 2.4, 2.6), "#ef4444", rot=(-35, 0, 0), bevel=0.06)       # chute
    for x in (-1.25, 1.25):
        k.box((0.18, 8.0, 0.6), (x, 2.4, 2.9), "#dc2626", rot=(-35, 0, 0), bevel=0.05)
    for x in (-1.4, 1.4):
        k.box((0.15, 3.0, 0.15), (x, -3.0, 6.2), "#2563eb", bevel=0.04)                 # rails


def jungle_gym(k):
    blue, yel = "#2563eb", "#facc15"
    for x in (-3.0, 0.0, 3.0):
        for y in (-1.5, 1.5):
            k.cyl(0.14, 5.0, (x, y, 2.5), blue, sides=10)
    for z in (1.6, 3.2, 4.8):
        for y in (-1.5, 1.5):
            k.cyl(0.11, 6.0, (0, y, z), yel, rot=(0, 90, 0), sides=10)
        for x in (-3.0, 0.0, 3.0):
            k.cyl(0.11, 3.0, (x, 0, z), yel, rot=(90, 0, 0), sides=10)


def exam_bed(k):
    k.box((2.6, 6.0, 0.5), (0, 0, 2.6), "#93c5fd", rough=0.7, bevel=0.12)                # padded top
    k.box((2.7, 6.1, 0.2), (0, 0, 2.3), "#e5e7eb", bevel=0.05)
    for (x, y) in ((-1.1, -2.6), (1.1, -2.6), (-1.1, 2.6), (1.1, 2.6)):
        k.box((0.25, 0.25, 2.2), (x, y, 1.1), "#9ca3af", bevel=0.04)
    k.box((2.4, 1.6, 0.2), (0, -2.3, 3.1), "#bfdbfe", rot=(-20, 0, 0), bevel=0.08)       # pillow end
    k.box((2.5, 5.8, 0.04), (0, 0.3, 2.87), "#f8fafc", rough=0.9, bevel=0.0)           # paper sheet


def medical_cabinet(k):
    k.box((4.0, 1.6, 3.2), (0, 0, 1.6), "#f8fafc", bevel=0.06)
    k.box((4.1, 1.7, 0.15), (0, 0, 3.25), "#cbd5e1", bevel=0.04)
    for x in (-1.0, 1.0):
        k.box((1.85, 0.06, 2.8), (x, 0.82, 1.6), "#e2e8f0", bevel=0.02)
        k.box((0.12, 0.1, 0.6), (x * 0.2, 0.88, 1.8), "#94a3b8", bevel=0.02)
    k.box((1.2, 0.1, 1.2), (0, 0.85, 4.6), "#f8fafc", bevel=0.04)                       # red cross sign
    k.box((0.8, 0.12, 0.25), (0, 0.9, 4.6), "#ef4444", bevel=0.0)
    k.box((0.25, 0.12, 0.8), (0, 0.9, 4.6), "#ef4444", bevel=0.0)
    k.cyl(0.3, 0.7, (1.3, 0, 3.7), "#fbbf24", sides=12)                                  # jar of lollipops
    for i in range(4):
        k.sphere(0.13, (1.15 + i * 0.1, 0.1 * (i % 2), 4.25), ("#ef4444", "#22c55e", "#3b82f6", "#f472b6")[i])



# ------------------------------------------------------------------ the maze (2026-11-20)

STONE, STONE2, GROOVE, IVY = "#8a8e93", "#9da0a3", "#55595e", "#2f8f3a"


def maze_door(k):
    """One leaf of the great gate: a 36-stud stone slab with iron bands (slides sideways to shut)."""
    k.box((7.4, 2.0, 36.0), (0, 0, 18.0), STONE, rough=0.9, bevel=0.1)
    for z in range(3, 36, 3):
        k.box((7.5, 2.06, 0.18), (0, 0, z), GROOVE, rough=0.9, bevel=0.0)
    for z in (6.0, 18.0, 30.0):
        k.box((7.6, 2.3, 0.8), (0, 0, z), "#3a3f47", rough=0.45, bevel=0.06)
        for x in (-2.8, 0.0, 2.8):
            k.sphere(0.28, (x, 1.18, z), "#2b2f36", rough=0.4)
    k.box((1.2, 0.3, 14.0), (2.4, 1.05, 22.0), IVY, rough=0.9, bevel=0.05)


def maze_slab(k):
    """A moving maze wall segment, 16 long x 3 thick x 36 tall (slides across a hall at night)."""
    k.box((16.0, 3.0, 36.0), (0, 0, 18.0), STONE, rough=0.9, bevel=0.1)
    for z in range(3, 36, 3):
        k.box((16.1, 3.06, 0.18), (0, 0, z), GROOVE, rough=0.9, bevel=0.0)
    k.box((16.6, 3.6, 0.8), (0, 0, 36.4), "#b9bcbf", rough=0.85, bevel=0.05)
    k.box((16.5, 3.5, 1.2), (0, 0, 0.6), "#3f7d36", rough=0.95, bevel=0.05)
    for (x, L) in ((-5.0, 16.0), (3.5, 11.0)):
        k.box((2.2, 3.4, L), (x, 0, 36 - L / 2), IVY, rough=0.9, bevel=0.05)


def door_leaf(k):
    """The tiny door's wooden leaf, hinged at x = 0 and extending to +x (swing it with path yaw)."""
    k.box((3.5, 0.3, 5.5), (1.8, 0, 2.75), "#7c4a24", rough=0.7, bevel=0.06)
    for z in (1.0, 4.4):
        k.box((3.6, 0.42, 0.35), (1.8, 0, z), "#3a3f47", rough=0.45, bevel=0.04)
    k.sphere(0.2, (3.1, 0.28, 2.7), "#facc15", rough=0.3)


def statue_broken(k):
    """A broken stone statue on a pedestal: legs and half a torso standing, the head on the ground."""
    k.box((4.0, 4.0, 2.4), (0, 0, 1.2), STONE2, rough=0.9, bevel=0.15)
    k.box((4.4, 4.4, 0.4), (0, 0, 2.5), STONE, rough=0.9, bevel=0.1)
    for x in (-0.6, 0.6):
        k.box((1.0, 1.0, 3.0), (x, 0, 4.2), STONE2, rough=0.9, bevel=0.1)
    k.box((2.4, 1.2, 2.0), (0, 0, 6.6), STONE2, rough=0.9, bevel=0.1)
    k.box((1.2, 1.1, 0.8), (-0.4, 0.1, 7.9), STONE2, rot=(0, 25, 10), rough=0.9, bevel=0.1)
    k.box((1.0, 1.0, 1.0), (1.5, 0.2, 3.2), STONE2, rot=(30, 10, 0), rough=0.9, bevel=0.1)
    k.box((1.6, 1.6, 1.6), (2.6, 2.0, 0.8), STONE2, rot=(15, 0, 35), rough=0.9, bevel=0.2)
    for x in (2.3, 2.9):
        k.box((0.3, 0.1, 0.3), (x, 2.75, 1.05), "#3b3f45", rot=(15, 0, 35), rough=0.9, bevel=0.0)
    k.box((1.5, 0.35, 6.0), (-1.4, 2.0, 4.0), IVY, rough=0.9, bevel=0.05)


def puddle(k):
    """A dark, shiny puddle with two ripple rings (the stomps make it ripple)."""
    k.cyl(2.2, 0.05, (0, 0, 0.04), "#1e3a5f", rough=0.05, bevel=0.0, sides=28)
    k.cyl(1.4, 0.06, (0.4, -0.5, 0.045), "#27507d", rough=0.04, bevel=0.0, sides=24)
    k.torus(1.0, 0.05, (0.3, 0.2, 0.08), "#9cc3e6", rough=0.1)
    k.torus(1.6, 0.04, (0.3, 0.2, 0.08), "#7ea7cf", rough=0.1)


def fallen_slab(k):
    """A big wall slab fallen against the wall behind it (-y), leaving a low gap underneath to hide in."""
    k.box((9.0, 1.6, 9.5), (0, -1.8, 3.6), STONE, rot=(-48, 0, 0), rough=0.9, bevel=0.12)
    for (x, y, sz) in ((-4.0, 1.2, 1.2), (4.2, 0.8, 1.0), (3.4, 2.0, 0.7), (-3.0, 2.1, 0.6)):
        k.box((sz, sz, sz), (x, y, sz / 2), STONE2, rot=(0, 0, 25), rough=0.9, bevel=0.1)
    k.box((2.0, 0.4, 5.0), (-2.5, -0.2, 6.0), IVY, rot=(-48, 0, 0), rough=0.9, bevel=0.05)


def _maze_lines(k, w, h, y, z0, color="#3b2f2f", seed=3):
    r = random.Random(seed)
    for i in range(7):
        horiz = r.random() < 0.5
        L = r.uniform(0.25, 0.7) * (w if horiz else h)
        x, z = r.uniform(-w / 2 + 0.1, w / 2 - 0.1), r.uniform(z0 - h / 2 + 0.1, z0 + h / 2 - 0.1)
        sx, sz = (L, 0.05) if horiz else (0.05, L)
        x = max(-w / 2 + sx / 2, min(w / 2 - sx / 2, x))
        z = max(z0 - h / 2 + sz / 2, min(z0 + h / 2 - sz / 2, z))
        k.box((sx, 0.02, sz), (x, y, z), color, rough=0.8, bevel=0.0)


def map_paper(k):
    """A hand-drawn paper map of the maze (held up in the fist, face toward +y)."""
    k.box((1.5, 0.04, 1.15), (0, 0, 0.58), "#f3e3bf", rough=0.85, bevel=0.0)
    _maze_lines(k, 1.4, 1.05, 0.03, 0.58)


def map_stack(k):
    """A tall wobbly stack of paper maps (stack several to reach a ceiling)."""
    r = random.Random(9)
    z = 0.0
    while z < 9.6:
        t = r.uniform(0.25, 0.6)
        k.box((2.4, 1.8, t), (r.uniform(-0.15, 0.15), r.uniform(-0.12, 0.12), z + t / 2),
              r.choice(("#f3e3bf", "#efe0bb", "#f8ecd0", "#e9d6aa")), rot=(0, 0, r.uniform(-6, 6)), rough=0.9, bevel=0.0)
        z += t
    k.box((2.0, 0.02, 1.4), (0.1, 0.92, 9.0), "#f3e3bf", rot=(70, 0, 8), rough=0.9, bevel=0.0)


def map_pile(k):
    """Maps spread on a desk, the same corner circled in red on every one (top at z ~0.3)."""
    r = random.Random(4)
    for i in range(6):
        x, y = r.uniform(-1.1, 1.1), r.uniform(-0.6, 0.6)
        k.box((1.5, 1.15, 0.04), (x, y, 0.05 + i * 0.045), "#f3e3bf", rot=(0, 0, r.uniform(-20, 20)), rough=0.9, bevel=0.0)
        k.torus(0.18, 0.025, (x + 0.45, y - 0.3, 0.09 + i * 0.045), "#dc2626", rough=0.6)


def pizza_box_open(k):
    """An open pizza box, lid up, completely empty except crumbs."""
    k.box((2.4, 2.4, 0.3), (0, 0, 0.15), "#d4a373", rough=0.8)
    k.box((2.2, 2.2, 0.04), (0, 0, 0.31), "#c08a5a", rough=0.85, bevel=0.0)
    k.box((2.4, 0.06, 2.4), (0, -1.2, 1.3), "#d4a373", rot=(-15, 0, 0), rough=0.8)
    k.box((1.2, 0.07, 0.5), (0, -1.22, 1.6), "#dc2626", rot=(-15, 0, 0), rough=0.8)
    for (x, y) in ((0.3, 0.2), (-0.5, -0.1), (0.1, -0.6)):
        k.box((0.12, 0.12, 0.06), (x, y, 0.35), "#b45309", rough=0.9, bevel=0.0)


def finish_ribbon(k):
    """Two posts with a finish banner on top and a ribbon across (race finish line)."""
    for x in (-4.0, 4.0):
        k.box((0.35, 0.35, 4.6), (x, 0, 2.3), "#f8fafc", rough=0.5, bevel=0.05)
    k.box((8.4, 0.2, 1.0), (0, 0, 4.3), "#16a34a", rough=0.6, bevel=0.05)
    k.box((8.0, 0.06, 0.14), (0, 0, 2.7), "#ef4444", rough=0.6, bevel=0.0)
    for x in range(-3, 4):
        k.box((0.45, 0.22, 0.45), (x * 1.1, 0.02, 4.3), "#111827" if x % 2 else "#ffffff", rough=0.6, bevel=0.0)


# ------------------------------------------------------------------ bells kit (bells_banned, 2026-12-25)

def _bell(k, x, y, z, s=1.0):
    """A golden bell hanging from (x, y, z) downward, about 1.0 * s tall."""
    gold = "#ffc21a"
    k.cyl(0.42 * s, 0.7 * s, (x, y, z - 0.5 * s), gold, r2=0.2 * s, rough=0.25, emit=0.15)
    k.cyl(0.52 * s, 0.14 * s, (x, y, z - 0.87 * s), gold, rough=0.25, emit=0.15)
    k.sphere(0.22 * s, (x, y, z - 0.16 * s), gold, rough=0.25, emit=0.15)
    k.sphere(0.15 * s, (x, y, z - 1.0 * s), "#8a5a00", rough=0.4)


def ice_cream_truck(k):
    """Pink and white ice cream truck, side window facing +y, cab at -x, a giant cone and a golden bell on top."""
    pink, white, dark = "#ff7eb6", "#fffaf2", "#23262e"
    k.box((8.2, 4.4, 4.6), (1.2, 0, 3.4), white, bevel=0.2)                     # body
    k.box((8.3, 4.5, 1.3), (1.2, 0, 1.7), pink, bevel=0.15)                     # lower stripe
    k.box((2.9, 4.2, 3.0), (-4.2, 0, 2.6), pink, bevel=0.25)                    # cab
    k.box((0.2, 3.4, 1.3), (-5.62, 0, 3.2), "#a9dcf7", rough=0.15, bevel=0.05)  # windscreen
    k.box((1.5, 0.12, 1.2), (-4.3, 2.12, 3.2), "#a9dcf7", rough=0.15, bevel=0.03)
    k.box((4.4, 0.12, 2.0), (1.6, 2.2, 4.1), "#5b3a4a", bevel=0.03)             # serving window
    k.box((4.9, 0.9, 0.2), (1.6, 2.6, 3.0), pink, bevel=0.06)                   # counter
    for i in range(6):                                                          # striped awning
        k.box((0.82, 1.5, 0.16), (-0.45 + i * 0.82, 2.8, 5.35), pink if i % 2 else white, rot=(-22, 0, 0), bevel=0.03)
    for x in (-3.9, 3.4):
        for y in (-2.0, 2.0):
            k.cyl(0.95, 0.6, (x, y, 0.95), dark, rot=(90, 0, 0))
            k.cyl(0.45, 0.66, (x, y, 0.95), "#d5d9e0", rot=(90, 0, 0))
    for y in (-1.4, 1.4):
        k.sphere(0.28, (-5.65, y, 1.9), "#fff3b0", emit=1.0)
    k.cyl(0.12, 2.0, (3.0, 0, 7.0), "#d99a4e", r2=0.95, rough=0.7)              # giant cone
    k.sphere(1.1, (3.0, 0, 8.4), "#ff9ecb", rough=0.5)
    k.sphere(0.8, (3.0, 0, 9.4), white, rough=0.5)
    k.sphere(0.28, (3.0, 0, 10.2), "#e11d2e", rough=0.3)
    for x in (-1.9, 0.3):                                                       # bell frame
        k.box((0.2, 0.2, 2.3), (x, 1.2, 6.8), dark, bevel=0.04)
    k.box((2.5, 0.25, 0.22), (-0.8, 1.2, 7.95), dark, bevel=0.04)
    _bell(k, -0.8, 1.2, 7.85, 1.6)


def ice_cream_cone(k):
    k.cyl(0.08, 1.1, (0, 0, 0.55), "#d99a4e", r2=0.4, rough=0.7)
    k.sphere(0.46, (0, 0, 1.3), "#ff9ecb", rough=0.5)
    k.sphere(0.34, (0, 0, 1.78), "#fffaf2", rough=0.5)
    k.sphere(0.13, (0, 0, 2.14), "#e11d2e", rough=0.3)


def hand_bell(k):
    k.box((0.24, 0.24, 0.8), (0, 0, 0.4), "#7a4320", bevel=0.06)
    gold = "#ffc21a"
    k.cyl(0.24, 0.8, (0, 0, 1.15), gold, r2=0.55, rough=0.25, emit=0.15)
    k.cyl(0.66, 0.16, (0, 0, 1.6), gold, rough=0.25, emit=0.15)
    k.sphere(0.18, (0, 0, 1.72), "#8a5a00")


def earmuffs(k):
    """Big furry red earmuffs. Built round the head centre at z = 0.65 (worn) or lying on the floor."""
    for sx in (-1, 1):
        k.cyl(0.52, 0.4, (sx * 0.88, 0, 0.62), "#e0243b", rot=(0, 90, 0), rough=0.95)
        for i in range(9):                                                      # furry tufts
            a = 2 * math.pi * i / 9
            k.sphere(0.2, (sx * 0.92, 0.42 * math.cos(a), 0.62 + 0.42 * math.sin(a)), "#ff5468", rough=1.0)
        k.sphere(0.34, (sx * 1.0, 0, 0.62), "#ff5468", rough=1.0)
    for i in range(9):                                                          # band over the head
        a = math.pi * (i + 0.5) / 9
        k.box((0.36, 0.3, 0.13), (0.9 * math.cos(a), 0, 0.66 + 0.86 * math.sin(a)), "#2b2f3a",
              rot=(0, 90 - math.degrees(a), 0), bevel=0.03)


def guard_cap(k):
    k.cyl(0.74, 0.36, (0, 0, 1.2), "#17233f", rough=0.7)
    k.cyl(0.76, 0.3, (0, 0, 1.5), "#22345e", r2=0.95, rough=0.7)
    k.box((1.0, 0.6, 0.1), (0, 0.85, 1.08), "#0b0f1a", rot=(-12, 0, 0), rough=0.25, bevel=0.03)
    k.box((0.36, 0.12, 0.36), (0, 0.86, 1.48), "#ffc21a", rough=0.25, emit=0.2, bevel=0.05)


def claw(k):
    """Long green claw out of a sleeve: +z = away from the hand; the tips hook toward -y."""
    k.box((0.9, 0.9, 0.7), (0, 0, 0.1), "#2fa84f", rough=0.5, bevel=0.15)
    for x in (-0.32, 0.0, 0.32):
        k.cyl(0.2, 1.3, (x, 0.0, 1.0), "#3fcf64", r2=0.15, rot=(8, x * 30, 0), rough=0.35)
        k.cyl(0.15, 1.0, (x * 1.5, -0.32, 1.95), "#8df5a0", r2=0.02, rot=(32, x * 30, 0), rough=0.25, emit=0.1)


# ------------------------------------------------------------------ the six o'clock bell (2026-12-26)

def _doorway(k, color, emit):
    k.box((3.7, 0.6, 7.4), (0, 0.3, 3.7), color, rough=0.9, emit=emit, bevel=0.0)
    for sx in (-1, 1):
        k.box((0.45, 0.8, 7.8), (sx * 2.0, 0.4, 3.9), "#fbfaf5", bevel=0.05)
    k.box((4.45, 0.8, 0.5), (0, 0.4, 7.6), "#fbfaf5", bevel=0.05)


def doorway(k):
    """An open front door seen from outside: warm light inside. Base point on the wall, the opening faces +y."""
    _doorway(k, "#ffd27a", 0.9)


def doorway_dark(k):
    _doorway(k, "#17131c", 0.0)


def _door(k, color, glass=False):
    """A door leaf hinged at x = 0, 3.6 wide toward +x (swing it with the path yaw: 0 = closed, -100 = wide open)."""
    k.box((3.6, 0.3, 7.2), (1.8, 0, 3.6), color, bevel=0.06)
    if glass:
        k.box((2.5, 0.4, 3.2), (1.8, 0, 4.9), "#bfe6f7", rough=0.15, bevel=0.03)
    else:
        for z in (1.9, 5.2):
            k.box((2.4, 0.38, 2.3), (1.8, 0, z), color, rough=0.7, bevel=0.12)
    for y in (-0.3, 0.3):
        k.sphere(0.24, (3.15, y, 3.5), "#f7d154", rough=0.3)


def door_yellow(k):
    _door(k, "#f0b429")


def door_green(k):
    _door(k, "#2e8b62")


def door_red(k):
    _door(k, "#e2574c", True)


def door_old(k):
    _door(k, "#6b5b52")


def closet_l(k):
    """Left closet door, hinged at x = 0, 2.4 wide toward +x; closet_r is its mirror."""
    k.box((2.4, 0.25, 7.4), (1.2, 0, 3.7), "#7a5236", rough=0.75, bevel=0.05)
    for z in (2.0, 5.5):
        k.box((1.7, 0.33, 2.7), (1.2, 0, z), "#8b6042", rough=0.75, bevel=0.1)
    k.sphere(0.18, (2.1, 0.25, 3.7), "#d9b24a", rough=0.3)


def closet_r(k):
    k.box((2.4, 0.25, 7.4), (-1.2, 0, 3.7), "#7a5236", rough=0.75, bevel=0.05)
    for z in (2.0, 5.5):
        k.box((1.7, 0.33, 2.7), (-1.2, 0, z), "#8b6042", rough=0.75, bevel=0.1)
    k.sphere(0.18, (-2.1, 0.25, 3.7), "#d9b24a", rough=0.3)


def open_window(k):
    """A window pushed wide open, seen from outside (dark inside, so whoever climbs in disappears into it)."""
    k.box((5.0, 0.4, 4.2), (0, 0.2, 2.4), "#2a2233", rough=0.9, bevel=0.0)
    for sx in (-1, 1):
        k.box((0.4, 0.7, 5.0), (sx * 2.6, 0.35, 2.5), "#fbfaf5", bevel=0.05)
    k.box((5.6, 0.7, 0.4), (0, 0.35, 4.8), "#fbfaf5", bevel=0.05)
    k.box((5.9, 1.1, 0.4), (0, 0.5, 0.2), "#fbfaf5", bevel=0.05)
    k.box((4.9, 0.2, 0.9), (0, 0.55, 4.2), "#a9dcf5", rough=0.15, bevel=0.03)


def letter(k):
    k.box((1.7, 0.08, 1.15), (0, 0, 0.58), "#fffaf0", bevel=0.02)
    for sx in (-1, 1):
        k.box((1.0, 0.1, 0.05), (sx * 0.42, 0.02, 0.82), "#c9b99a", rot=(0, sx * 35, 0), bevel=0.0)
        k.box((1.0, 0.1, 0.05), (sx * 0.42, -0.02, 0.82), "#c9b99a", rot=(0, sx * 35, 0), bevel=0.0)
    for y in (-0.06, 0.06):
        k.cyl(0.17, 0.06, (0, y, 0.55), "#e0243b", rot=(90, 0, 0))


def teddy(k):
    fur, light, dark = "#a86a38", "#e2b98a", "#1c1512"
    k.sphere(0.52, (0, 0, 0.62), fur, scale=(1, 0.85, 1.1), rough=0.95)
    k.sphere(0.33, (0, 0.27, 0.6), light, scale=(1, 0.6, 1.1), rough=0.95)
    k.sphere(0.46, (0, 0.03, 1.45), fur, rough=0.95)
    k.sphere(0.2, (0, 0.4, 1.36), light, rough=0.95)
    k.sphere(0.07, (0, 0.6, 1.42), dark)
    for sx in (-1, 1):
        k.sphere(0.2, (sx * 0.36, 0, 1.84), fur, rough=0.95)
        k.sphere(0.12, (sx * 0.36, 0.13, 1.84), light, rough=0.95)
        k.sphere(0.065, (sx * 0.17, 0.42, 1.56), dark, rough=0.2)
        k.sphere(0.2, (sx * 0.56, 0.1, 0.85), fur, scale=(1.2, 0.9, 1.4), rough=0.95)
        k.sphere(0.24, (sx * 0.32, 0.3, 0.2), fur, scale=(0.9, 1.4, 0.9), rough=0.95)
    k.box((0.5, 0.12, 0.22), (0, 0.42, 1.03), "#e0243b", bevel=0.06)


def baby(k):
    """A baby wrapped in a blue blanket, lying with the head at -x and looking up / toward +y."""
    skin = "#F5CDB0"
    k.sphere(0.72, (0.35, 0, 0.6), "#7fb8f0", scale=(1.35, 0.95, 0.85), rough=0.9)
    k.box((0.3, 1.45, 0.25), (0.35, 0, 1.12), "#ffffff", rot=(0, 8, 0), rough=0.9, bevel=0.1)
    k.sphere(0.56, (-0.72, 0.05, 0.72), "#5d9fe0", rough=0.9)
    k.sphere(0.48, (-0.74, 0.2, 0.78), skin, rough=0.6)
    k.sphere(0.13, (-0.76, 0.42, 1.2), "#f3d27a", scale=(1.6, 1, 0.8), rough=0.8)
    for sx in (-1, 1):
        k.box((0.18, 0.06, 0.05), (-0.74 + sx * 0.18, 0.66, 0.86), "#1c1512", rot=(0, sx * 20, 0), bevel=0.0)
        k.sphere(0.06, (-0.74 + sx * 0.26, 0.64, 0.7), "#58b4ff", rough=0.1)
    k.sphere(0.13, (-0.74, 0.62, 0.62), "#7a1f2b", scale=(1, 0.5, 1.1), rough=0.5)


def slipper(k):
    k.box((0.75, 1.55, 0.22), (0, 0, 0.12), "#ffb3d1", rough=0.95, bevel=0.1)
    k.sphere(0.44, (0, 0.38, 0.36), "#ff7eb6", scale=(0.95, 1.05, 0.85), rough=1.0)
    for sx in (-1, 1):
        k.sphere(0.13, (sx * 0.18, 0.5, 0.86), "#ffd6e6", scale=(0.7, 0.6, 2.0), rough=1.0)


def blanket(k):
    k.box((5.8, 5.4, 1.1), (0, 0, 0.55), "#3f7be0", rough=0.9, bevel=0.35)
    k.box((5.9, 0.9, 1.16), (0, -2.35, 0.57), "#ffffff", rough=0.9, bevel=0.3)


def burglar_hat(k):
    """Black beanie and eye mask, worn on the head (centre z 0.62)."""
    black = "#17181d"
    k.sphere(0.76, (0, 0, 1.12), black, scale=(1, 1, 0.82), rough=0.95)
    k.cyl(0.78, 0.3, (0, 0, 1.12), "#2a2c35", rough=0.95)
    k.cyl(0.665, 0.36, (0, 0, 0.76), black, rough=0.8, bevel=0.0)
    for sx in (-1, 1):
        k.sphere(0.15, (sx * 0.23, 0.6, 0.76), "#ffffff", scale=(0.95, 0.5, 1.0), rough=0.3)
        k.sphere(0.08, (sx * 0.21, 0.67, 0.75), "#111111", scale=(0.9, 0.5, 1.1), rough=0.2)


# ------------------------------------------------------------------ finders keepers (2026-12-26)

GOLD = "#f2b81f"


def _sofa(k, y=0.0):
    red, dark = "#d8433b", "#b5332d"
    k.box((8.0, 3.2, 1.0), (0, y, 0.95), dark, rough=0.85, bevel=0.15)
    k.box((8.0, 0.95, 2.9), (0, y - 1.25, 2.1), red, rough=0.85, bevel=0.3)
    for sx in (-1, 1):
        k.box((1.0, 3.3, 2.0), (sx * 3.7, y, 1.45), red, rough=0.85, bevel=0.3)
        k.box((3.1, 2.3, 0.75), (sx * 1.6, y + 0.35, 1.75), "#e85a50", rough=0.85, bevel=0.25)
        k.box((0.4, 0.4, 0.5), (sx * 3.4, y + 1.1, 0.25), "#5a3a26")


def _rope(k, a, b, r=0.09):
    d = [b[i] - a[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    k.cyl(r, n, tuple((a[i] + b[i]) / 2 for i in range(3)), "#d9b57a", sides=8, rough=0.95, bevel=0.0,
          rot=(math.degrees(math.acos(max(-1, min(1, d[2] / n)))), 0, math.degrees(math.atan2(d[1], d[0])) + 90))


def sofa(k):
    _sofa(k)


def sofa_drag(k):
    """A sofa pulled along +y: its ropes end 6 studs ahead, at the shoulders of whoever drags it."""
    _sofa(k)
    for sx in (-1, 1):
        _rope(k, (sx * 3.0, 1.6, 1.0), (sx * 0.5, 6.0, 3.4))


def haul_drag(k):
    """Everything somebody owns, tied on a little cart; pulled along +y by a rope that ends 5 studs ahead."""
    k.box((3.6, 4.0, 0.35), (0, 0, 0.9), "#a8703d", rough=0.85)
    for sx in (-1, 1):
        for y in (-1.3, 1.3):
            k.cyl(0.55, 0.3, (sx * 1.75, y, 0.55), "#2b2f3a", rot=(0, 90, 0))
    k.box((2.6, 1.0, 1.8), (0, -0.9, 2.0), "#23262f", bevel=0.12)                   # TV
    k.box((2.2, 0.1, 1.4), (0, -0.37, 2.0), "#6fd0ff", rough=0.15, emit=0.4)
    k.box((1.5, 1.4, 1.3), (-0.8, 0.9, 1.75), "#c99455", rough=0.9)                  # box
    k.cyl(0.12, 1.6, (0.9, 0.9, 1.9), "#8a6a4c")                                     # lamp
    k.cyl(0.85, 0.9, (0.9, 0.9, 3.0), "#ffe08a", r2=0.5, emit=0.3)
    k.sphere(0.6, (-0.8, 0.9, 2.9), "#58b4ff", rough=0.4)                            # ball
    for x in (-0.55, 0.55):
        k.box((0.12, 3.9, 0.12), (x, 0, 2.98), "#d9b57a", rough=0.95)
        k.box((0.12, 0.12, 2.0), (x, 1.95, 2.0), "#d9b57a", rough=0.95)
    _rope(k, (0, 2.0, 1.0), (0.3, 5.0, 3.3))


def gold_car(k):
    """Mr. Gold's open car, front +y, 12.4 long. Seats: x -1.35 / +1.35, y -0.9, seat top z 1.75 (verb "drive")."""
    dark, cream = "#2a2430", "#fff1cf"
    k.box((6.0, 12.4, 1.0), (0, 0, 1.45), GOLD, rough=0.22, bevel=0.25)
    k.box((5.8, 4.4, 1.0), (0, 3.9, 2.35), GOLD, rough=0.22, bevel=0.35)             # bonnet
    k.box((5.8, 2.7, 1.1), (0, -4.7, 2.4), GOLD, rough=0.22, bevel=0.35)             # boot
    for sx in (-1, 1):
        k.box((0.45, 5.2, 1.3), (sx * 2.75, -0.8, 2.35), GOLD, rough=0.22, bevel=0.15)
        k.box((2.3, 0.7, 2.6), (sx * 1.35, -2.75, 3.0), cream, rough=0.7, bevel=0.25)
        k.sphere(0.5, (sx * 2.1, 6.1, 2.35), "#fffbe0", scale=(1, 0.5, 1), rough=0.1, emit=0.8)
        k.box((0.9, 0.2, 0.4), (sx * 2.1, -6.1, 2.4), "#d8232f", emit=0.5)
        for y in (-3.9, 3.9):
            k.cyl(1.25, 0.8, (sx * 2.85, y, 1.25), dark, rot=(0, 90, 0), rough=0.8)
            k.cyl(0.62, 0.9, (sx * 2.85, y, 1.25), "#ffe28a", rot=(0, 90, 0), rough=0.2)
    k.box((5.2, 4.2, 0.3), (0, -0.6, 1.65), cream, rough=0.7)
    k.box((5.3, 0.14, 1.5), (0, 1.75, 3.45), "#cdeefb", rot=(18, 0, 0), rough=0.05)
    k.torus(0.62, 0.1, (-1.35, 1.1, 2.9), dark, rot=(65, 0, 0))
    k.box((4.0, 0.25, 0.9), (0, 6.2, 1.75), "#3a3340", bevel=0.08)
    k.sphere(0.35, (0, 5.8, 3.05), "#fff3b0", rough=0.1)


def gold_chair(k):
    """Mr. Gold's gold chair, front +y, seat top z 2.0."""
    red = "#b3243f"
    k.box((4.6, 3.6, 0.5), (0, 0, 0.25), GOLD, rough=0.25, bevel=0.12)
    k.box((3.8, 3.2, 1.2), (0, 0, 1.0), GOLD, rough=0.25, bevel=0.12)
    k.box((3.2, 2.9, 0.45), (0, 0.15, 1.78), red, rough=0.85, bevel=0.18)
    k.box((3.9, 0.7, 6.4), (0, -1.6, 4.4), GOLD, rough=0.25, bevel=0.2)
    k.box((2.9, 0.3, 4.6), (0, -1.2, 4.5), red, rough=0.85, bevel=0.2)
    for sx in (-1, 1):
        k.box((0.7, 3.0, 0.5), (sx * 1.95, 0, 3.25), GOLD, rough=0.25, bevel=0.15)
        k.box((0.6, 0.6, 1.6), (sx * 1.95, 1.1, 2.3), GOLD, rough=0.25, bevel=0.1)
        k.sphere(0.45, (sx * 1.95, 1.45, 3.4), "#ffe28a", rough=0.15)
        k.sphere(0.5, (sx * 1.8, -1.6, 7.8), "#ffe28a", rough=0.15)
    for (x, h) in ((-0.9, 0.9), (0.0, 1.4), (0.9, 0.9)):
        k.cyl(0.45, h, (x, -1.6, 7.5 + h / 2), GOLD, r2=0.04, sides=4, rough=0.25)
    k.sphere(0.35, (0, -1.15, 7.2), "#e0243b", rough=0.1)


def _key(k, x, tilt, color, head="round", s=1.0):
    k.box((0.16 * s, 0.12, 1.1 * s), (x, 0, 0.55 * s), color, rot=(0, tilt, 0), rough=0.25)
    for (dz, w) in ((0.12, 0.34), (0.34, 0.26)):
        k.box((w * s, 0.12, 0.13 * s), (x + 0.16 * s, 0, dz * s), color, rot=(0, tilt, 0), rough=0.25)
    if head == "round":
        k.torus(0.3 * s, 0.09 * s, (x, 0, 1.38 * s), color, rot=(90, 0, 0), rough=0.25)
    else:
        k.box((0.8 * s, 0.22, 0.6 * s), (x, 0, 1.3 * s), "#23262f", bevel=0.1)
        k.cyl(0.1 * s, 0.05, (x, 0.13, 1.35 * s), "#e0243b", rot=(90, 0, 0), emit=0.5)


def car_key(k):
    _key(k, 0, 0, "#c9ced8", "fob", 1.25)
    k.box((0.7, 0.1, 0.4), (0, 0, 2.15), GOLD, rough=0.2, bevel=0.05)                # a little gold car
    k.box((0.36, 0.12, 0.2), (0, 0, 2.42), GOLD, rough=0.2, bevel=0.04)


def house_key(k):
    k.torus(0.42, 0.07, (0, 0, 2.05), "#c9ced8", rot=(90, 0, 0), rough=0.25)
    for (x, t, c) in ((-0.45, 16, GOLD), (0.05, 0, "#d98b3a"), (0.5, -16, "#e9d27a")):
        _key(k, x, t, c, "round", 1.05)


def baker_keys(k):
    k.torus(0.34, 0.07, (0, 0, 1.75), "#c9ced8", rot=(90, 0, 0), rough=0.25)
    _key(k, -0.22, 10, "#e9d27a")
    _key(k, 0.25, -10, "#c9ced8")


def gold_shoe(k):
    k.box((1.1, 2.0, 0.22), (0, 0.1, 0.11), "#2a2430", bevel=0.06)
    k.box((1.0, 1.1, 0.95), (0, -0.35, 0.68), GOLD, rough=0.25, bevel=0.18)
    k.sphere(0.56, (0, 0.55, 0.42), GOLD, scale=(0.92, 1.1, 0.75), rough=0.25)
    k.box((0.7, 0.75, 0.12), (0, -0.4, 1.14), "#17131c", bevel=0.05)
    k.box((0.66, 0.2, 0.28), (0, 0.18, 0.98), "#fff3b0", rough=0.15, bevel=0.05)


def sock(k):
    """Over one blocky foot (1 x 1 x 1): a striped sock with a toe sticking out."""
    for i in range(4):
        k.box((1.1, 1.1, 0.25), (0, 0, 0.13 + i * 0.24), "#ff5fa2" if i % 2 == 0 else "#ffffff", rough=0.95, bevel=0.05)
    k.box((1.08, 0.5, 0.46), (0, 0.7, 0.24), "#ff5fa2", rough=0.95, bevel=0.16)
    k.sphere(0.17, (0.22, 0.95, 0.28), "#F5CDB0", rough=0.6)


def backpack(k):
    pink, dark = "#ff6fae", "#d94c8c"
    k.box((2.0, 1.1, 2.2), (0, 0, 1.1), pink, rough=0.85, bevel=0.3)
    k.box((1.5, 0.45, 1.0), (0, 0.65, 0.75), dark, rough=0.85, bevel=0.18)
    k.box((1.7, 0.8, 0.12), (0, 0, 2.2), "#4a2238", rough=0.9, bevel=0.0)
    k.box((2.0, 0.2, 1.1), (0, -0.7, 2.7), pink, rot=(-28, 0, 0), rough=0.85, bevel=0.1)
    k.sphere(0.2, (0, 0.92, 0.95), "#ffe28a", rough=0.2)


def cake_slice(k):
    k.cyl(0.95, 0.1, (0, 0, 0.05), "#ffffff", rough=0.25)
    k.box((0.95, 1.2, 0.42), (0, 0, 0.32), "#f3c98b", rough=0.9, bevel=0.05)
    k.box((0.97, 1.22, 0.14), (0, 0, 0.58), "#ff86b3", rough=0.7, bevel=0.03)
    k.box((0.95, 1.2, 0.36), (0, 0, 0.82), "#f3c98b", rough=0.9, bevel=0.05)
    k.box((1.02, 1.28, 0.2), (0, 0, 1.08), "#ffffff", rough=0.6, bevel=0.08)
    k.sphere(0.2, (0, 0, 1.32), "#e0243b", rough=0.2)


def cake_table(k):
    k.cyl(1.7, 0.22, (0, 0, 2.7), GOLD, rough=0.25)
    k.cyl(0.25, 2.6, (0, 0, 1.3), GOLD, rough=0.25)
    k.cyl(1.0, 0.2, (0, 0, 0.1), GOLD, rough=0.25)
    for (r, z, h, c) in ((1.25, 2.82, 0.9, "#ff9cc2"), (0.85, 3.72, 0.8, "#ffffff"), (0.5, 4.52, 0.6, "#ff9cc2")):
        k.cyl(r, h, (0, 0, z + h / 2), c, rough=0.7, bevel=0.08)
    k.sphere(0.25, (0, 0, 5.3), "#e0243b", rough=0.2)


# ------------------------------------------------------------------ nobody sang (2026-12-27)

PHOTOS = S.os.path.join(S.ROOT, "assets", "textures", "photos")


def _candle(k, x, y, z, h=0.55, r=0.07, c="#58b4ff"):
    k.cyl(r, h, (x, y, z + h / 2), c, sides=12, rough=0.6, bevel=0.0)
    k.sphere(r * 1.35, (x, y, z + h + r * 1.7), "#ffb52e", scale=(0.9, 0.9, 1.9), emit=5.0)


def _cake(k, z=0.0):
    k.cyl(1.12, 0.1, (0, 0, z + 0.05), "#ffffff", rough=0.25)
    k.cyl(0.95, 0.72, (0, 0, z + 0.46), "#ff9cc2", rough=0.7, bevel=0.08)
    k.cyl(0.99, 0.22, (0, 0, z + 0.8), "#ffffff", rough=0.6, bevel=0.08)
    k.cyl(0.6, 0.5, (0, 0, z + 1.12), "#8fd3ff", rough=0.7, bevel=0.07)
    k.cyl(0.64, 0.14, (0, 0, z + 1.36), "#ffffff", rough=0.6, bevel=0.05)
    for i in range(8):
        a = i * math.pi / 4
        k.sphere(0.13, (0.9 * math.cos(a), 0.9 * math.sin(a), z + 0.93), ("#e0243b", "#ffd23f")[i % 2], rough=0.3)


def birthday_cake(k):
    _cake(k)
    for (x, y, c) in ((0, 0.0, "#ffd23f"), (-0.32, 0.12, "#ff5d73"), (0.32, 0.12, "#7ddf64"), (-0.12, -0.32, "#58b4ff"), (0.2, -0.28, "#c58cff")):
        _candle(k, x, y, 1.42, 0.45, 0.06, c)


def cake_splat(k):
    """The birthday cake after it hit the floor. A candle fits in the top at (0.1, 0.1), z 0.95."""
    for (x, y, r, c) in ((0, 0, 1.75, "#ffffff"), (1.35, 0.7, 0.6, "#ff9cc2"), (-1.4, 0.5, 0.7, "#ffffff"), (-0.7, -1.3, 0.55, "#8fd3ff"),
                         (0.9, -1.3, 0.6, "#ffffff"), (2.1, -0.4, 0.3, "#ff9cc2"), (-2.1, -0.5, 0.32, "#8fd3ff"), (0.2, 1.7, 0.4, "#ff9cc2")):
        k.cyl(r, 0.1, (x, y, 0.05 + 0.01 * r), c, rough=0.6, bevel=0.03)
    k.cyl(1.05, 0.55, (0.05, 0, 0.36), "#ff9cc2", rot=(7, -9, 0), rough=0.7, bevel=0.12)
    k.cyl(1.0, 0.18, (0.05, 0.02, 0.68), "#ffffff", rot=(7, -9, 0), rough=0.6, bevel=0.07)
    k.cyl(0.6, 0.45, (1.15, -0.75, 0.42), "#8fd3ff", rot=(58, 20, 0), rough=0.7, bevel=0.08)
    k.sphere(0.45, (-0.75, 0.75, 0.25), "#f3c98b", scale=(1, 1, 0.6), rough=0.95)
    for (x, y) in ((-1.5, -0.6), (1.7, 0.2), (0.4, 1.35), (-0.3, -1.75)):
        k.sphere(0.13, (x, y, 0.16), "#e0243b", rough=0.3)
    for (x, y, a, c) in ((-1.2, 1.2, 40, "#ffd23f"), (1.5, 1.2, -30, "#7ddf64")):
        k.cyl(0.06, 0.5, (x, y, 0.16), c, rot=(90, 0, a), sides=10, bevel=0.0)


def candle(k):
    """One lit birthday candle, thick enough to see; gives warm light."""
    k.cyl(0.16, 1.3, (0, 0, 0.65), "#ffffff", sides=16, rough=0.6)
    for i in range(4):
        k.torus(0.16, 0.035, (0, 0, 0.2 + i * 0.3), "#ff5d73", rot=(14, 0, 0), seg=16, ring=6)
    k.cyl(0.02, 0.14, (0, 0, 1.36), "#3a2a20", sides=6, bevel=0.0)
    k.sphere(0.17, (0, 0, 1.62), "#ffb52e", scale=(0.85, 0.85, 1.75), emit=6.0)
    k.sphere(0.09, (0, 0, 1.55), "#fff6cf", scale=(0.9, 0.9, 1.6), emit=9.0)
    k.light((0, 0.5, 1.9), "#ffb45a", 34.0, 0.25)


def balloons(k):
    """Five balloons on strings; held at the knot at the bottom."""
    for (x, y, z, c) in ((0, 0, 5.1, "#ff5d73"), (-0.95, 0.1, 4.3, "#ffd23f"), (0.95, 0.0, 4.4, "#58b4ff"), (-0.45, 0.35, 3.4, "#7ddf64"),
                         (0.5, 0.35, 3.45, "#c58cff")):
        k.sphere(0.66, (x, y, z), c, scale=(1, 1, 1.16), rough=0.15)
        k.cyl(0.1, 0.14, (x, y, z - 0.8), c, r2=0.03, sides=8, bevel=0.0)
        n = math.sqrt(x * x + y * y + (z - 0.85) ** 2)
        k.cyl(0.025, n, (x / 2, y / 2, (z - 0.85) / 2), "#ffffff", rot=(-math.degrees(math.asin(y / n)), math.degrees(math.atan2(x, z - 0.85)), 0),
              sides=6, bevel=0.0)


def party_hat(k):
    """Worn on the head (centre z 0.62)."""
    k.cyl(0.52, 1.25, (0, 0, 1.75), "#ff5d73", r2=0.03, sides=20, rough=0.5, bevel=0.0)
    for (z, r) in ((1.3, 0.47), (1.62, 0.34), (1.92, 0.21)):
        k.torus(r, 0.05, (0, 0, z), "#ffd23f", seg=20, ring=6)
    k.sphere(0.17, (0, 0, 2.42), "#ffffff", rough=0.9)


def tricycle(k):
    """A little kid's tricycle with a mail basket, front +y. Seat top z 1.45 at y -0.55 (verb "ride", "item": "tricycle")."""
    red, dark = "#e0243b", "#23262f"
    for (x, y, r) in ((0, 1.35, 0.85), (-0.85, -1.15, 0.55), (0.85, -1.15, 0.55)):
        k.torus(r - 0.13, 0.15, (x, y, r), dark, rot=(0, 90, 0), rough=0.8)
        k.cyl(r - 0.2, 0.1, (x, y, r), "#ffd23f", rot=(0, 90, 0), rough=0.4)
        k.cyl(0.12, 0.3, (x, y, r), "#ffffff", rot=(0, 90, 0))
    k.box((1.7, 0.18, 0.18), (0, -1.15, 0.55), red)
    k.box((0.26, 2.1, 0.26), (0, -0.05, 1.0), red, rot=(14, 0, 0), bevel=0.1)
    k.box((0.2, 0.2, 1.7), (0, 1.05, 1.65), red, rot=(18, 0, 0), bevel=0.07)
    k.box((0.95, 0.95, 0.22), (0, -0.55, 1.34), dark, rough=0.8, bevel=0.1)
    k.box((1.7, 0.14, 0.14), (0, 0.8, 2.4), "#d1d5db", rough=0.25)
    for sx in (-1, 1):
        k.box((0.4, 0.2, 0.2), (sx * 0.85, 0.8, 2.4), "#58b4ff", bevel=0.07)
        for i, c in enumerate(("#ff5fa2", "#ffd23f", "#7ddf64")):
            k.box((0.05, 0.05, 0.55), (sx * (1.08 + i * 0.05), 0.75 - i * 0.06, 2.14), c, rot=(0, sx * -14, 0), bevel=0.0)
        k.box((0.4, 0.3, 0.12), (sx * 0.3, 1.35, 0.85 - sx * 0.3), "#ffffff", bevel=0.04)
    k.box((1.5, 0.9, 0.12), (0, 1.85, 1.95), "#c99455", rough=0.9)                      # basket full of letters
    for (x, y, sx, sy) in ((-0.72, 1.85, 0.1, 0.9), (0.72, 1.85, 0.1, 0.9), (0, 1.43, 1.5, 0.1), (0, 2.28, 1.5, 0.1)):
        k.box((sx, sy, 0.7), (x, y, 2.3), "#c99455", rough=0.9)
    for i in range(6):
        k.box((0.85, 0.06, 0.6), (-0.3 + (i % 3) * 0.3, 1.6 + i * 0.1, 2.72 + (i % 2) * 0.12), ("#fffaf0", "#ffe9b0", "#dff0ff")[i % 3],
              rot=(0, -14 + i * 6, 0), bevel=0.01)
        k.cyl(0.08, 0.08, (-0.3 + (i % 3) * 0.3, 1.63 + i * 0.1, 2.8 + (i % 2) * 0.12), "#e0243b", rot=(90, 0, 0), bevel=0.0)


def hide_box(k):
    """An upside-down cardboard box for a small kid to hide under; eyes look out in front (+y)."""
    card, dark = "#c99455", "#8a6236"
    k.box((3.2, 2.6, 3.2), (0, 0, 1.6), card, rough=0.95, bevel=0.08)
    k.box((3.24, 0.5, 3.22), (0, 0, 1.61), "#e2c08c", rough=0.6, bevel=0.0)
    k.box((1.9, 0.1, 0.7), (0, 1.29, 2.35), "#1d1512", bevel=0.03)
    for sx in (-1, 1):
        k.sphere(0.27, (sx * 0.42, 1.3, 2.35), "#ffffff", scale=(1, 0.35, 1), rough=0.3)
        k.sphere(0.11, (sx * 0.42 - 0.08, 1.4, 2.33), "#111111", scale=(1, 0.35, 1), rough=0.2)
        k.box((0.1, 2.4, 0.9), (sx * 1.75, 0, 0.3), dark, rot=(0, sx * -28, 0), rough=0.95)
    k.text("NOT BEN", (0, 1.36, 1.2), 0.72, "#2a1b12")


def baby_mom(k):
    """The baby in the old photo: pink blanket, brown hair like Mom."""
    skin = "#F5CDB0"
    k.sphere(0.72, (0.35, 0, 0.6), "#ff9cc2", scale=(1.35, 0.95, 0.85), rough=0.9)
    k.box((0.3, 1.45, 0.25), (0.35, 0, 1.12), "#ffffff", rot=(0, 8, 0), rough=0.9, bevel=0.1)
    k.sphere(0.56, (-0.72, 0.05, 0.72), "#f27aa8", rough=0.9)
    k.sphere(0.48, (-0.74, 0.2, 0.78), skin, rough=0.6)
    k.sphere(0.15, (-0.76, 0.42, 1.2), "#6b4a34", scale=(1.8, 1, 0.8), rough=0.8)
    for sx in (-1, 1):
        k.sphere(0.085, (-0.74 + sx * 0.17, 0.64, 0.86), "#1c1512", rough=0.1)
        k.sphere(0.09, (-0.74 + sx * 0.3, 0.6, 0.7), "#ff9a9a", scale=(1, 0.4, 0.8), rough=0.6)
    k.sphere(0.11, (-0.74, 0.64, 0.66), "#7a1f2b", scale=(1.3, 0.5, 0.8), rough=0.5)


def _photo(k, n):
    """An old instant photo, 2.6 x 3.1, standing on its lower edge."""
    k.box((2.6, 0.08, 3.1), (0, 0, 1.55), "#f6ecd6", rough=0.7, bevel=0.02)
    k.picture(2.2, 2.2, (0, 0.06, 1.8), S.os.path.join(PHOTOS, "mom_%d.png" % n))
    k.text(("MOM, AGE 1", "MOM, AGE 6", "MOM, AGE 12", "MOM, AGE 20")[n - 1], (0, 0.06, 0.36), 0.32, "#4a3527")


def photo_1(k):
    _photo(k, 1)


def photo_2(k):
    _photo(k, 2)


def photo_3(k):
    _photo(k, 3)


def photo_4(k):
    _photo(k, 4)


def ben_mark(k):
    """The new pencil mark on the kitchen wall."""
    k.box((1.5, 0.06, 0.12), (0, 0, 0), "#e0243b", bevel=0.0)
    k.text("7!", (-1.25, 0.03, 0.05), 0.62, "#e0243b")


# ------------------------------------------------------------------ mom's day off (2026-12-27)

def _pancake(k, x, y, z, r=0.75, rot=(0, 0, 0)):
    k.cyl(r, 0.2, (x, y, z), "#e0a04a", rot=rot, rough=0.75, bevel=0.07)
    n = _axis(rot)
    k.cyl(r * 0.88, 0.05, (x + n[0] * 0.1, y + n[1] * 0.1, z + n[2] * 0.1), "#cf8436", rot=rot, rough=0.8, bevel=0.0)
    for (dx, dv, q) in ((0, 0, 0.46), (0.3, -0.32, 0.17), (-0.36, -0.2, 0.2), (0.1, 0.36, 0.18), (-0.2, 0.3, 0.15)):       # syrup
        k.cyl(r * q, 0.05, (x + dx * r, y + n[1] * 0.13 + dv * r * n[2], z + n[2] * 0.13 + dv * r * n[1]), "#9a4e16", rot=rot, sides=14, rough=0.12, bevel=0.0)
    k.box((0.34, 0.34, 0.14), (x + n[0] * 0.2, y + n[1] * 0.2, z + n[2] * 0.2), "#ffe27a", rot=rot, rough=0.4, bevel=0.04)


def _axis(rot):
    """Where local +z points after rot (x tilt only is enough here)."""
    a = math.radians(rot[0])
    return (0.0, -math.sin(a), math.cos(a))


def pancake(k):
    """One pancake with butter and syrup, held up like a sign: its face looks along +y."""
    _pancake(k, 0, 0, 0.8, 0.8, rot=(-90, 0, 0))


def baby_bow(k):
    """Poppy's look: a curl of blond hair and a big pink bow (worn on the head, centre z 0.62)."""
    hair = "#f4d06f"
    k.sphere(0.655, (0, -0.06, 0.84), hair, scale=(1.0, 1.0, 0.72), rough=0.9)
    for (x, y, z, r) in ((0, 0.5, 1.18, 0.17), (0.12, 0.58, 1.06, 0.12), (-0.26, 0.46, 1.16, 0.13), (0.3, 0.42, 1.16, 0.13)):
        k.sphere(r, (x, y, z), hair, rough=0.9)
    for sx in (-1, 1):
        k.sphere(0.4, (sx * 0.42, 0.12, 1.5), "#ff4fa0", scale=(1.1, 0.5, 0.85), rough=0.6)
        k.sphere(0.2, (sx * 0.5, 0.3, 1.5), "#ffa3cd", scale=(1.1, 0.4, 0.8), rough=0.6)
    k.sphere(0.2, (0, 0.2, 1.5), "#e0247f", rough=0.5)


def pancake_mouth(k):
    """Stuffed in a mouth: worn on the head (centre z 0.62), covers the mouth."""
    k.cyl(0.4, 0.16, (0, 0.72, 0.4), "#e0a04a", rot=(-72, 0, 0), rough=0.75, bevel=0.05)
    k.cyl(0.33, 0.05, (0, 0.8, 0.43), "#b86f2a", rot=(-72, 0, 0), rough=0.8, bevel=0.0)
    k.box((0.16, 0.16, 0.08), (0.02, 0.86, 0.45), "#ffe27a", rot=(-72, 0, 0), rough=0.4, bevel=0.02)


def pancake_plate(k):
    """The last pancake on a plate."""
    k.cyl(1.15, 0.1, (0, 0, 0.05), "#ffffff", r2=1.25, rough=0.3)
    k.torus(1.15, 0.05, (0, 0, 0.1), "#58b4ff", seg=32, ring=6)
    _pancake(k, 0, 0, 0.22, 0.85)


def pancake_stack(k):
    k.cyl(1.15, 0.1, (0, 0, 0.05), "#ffffff", r2=1.25, rough=0.3)
    for i in range(6):
        k.cyl(0.85, 0.22, (0.06 * math.sin(i * 2.1), 0.05 * math.cos(i * 1.7), 0.22 + i * 0.23), ("#e0a04a", "#d28f3a")[i % 2], rough=0.75, bevel=0.08)
    _pancake(k, 0, 0, 1.62, 0.85)


def high_chair(k):
    """A toddler's high chair, front +y; seat top z 2.3 (sit seat "high_chair" in the kitchen)."""
    wood, pink = "#f2d0a0", "#ff9cc2"
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.box((0.22, 0.22, 2.3), (sx * 0.85, sy * 0.75, 1.1), wood, rot=(sy * 5, -sx * 5, 0))
    k.box((1.7, 1.5, 0.25), (0, 0, 2.18), pink, rough=0.8, bevel=0.1)
    k.box((1.7, 0.25, 1.7), (0, -0.8, 3.1), pink, rough=0.8, bevel=0.1)
    k.box((1.9, 0.16, 0.16), (0, 0.85, 1.0), wood)


def shopping_cart(k):
    """Shopping cart, front +y. The rider sits in the basket (verb "ride", "item": "shopping_cart", hip 2.1)."""
    steel, red = "#c4ccd6", "#e0243b"
    k.box((2.9, 4.2, 0.12), (0, 0.5, 1.15), steel, rough=0.25)
    for z in (1.45, 1.85, 2.25, 2.65):
        for sx in (-1, 1):
            k.box((0.07, 4.2, 0.07), (sx * 1.45, 0.5, z), steel, rough=0.25, bevel=0.0)
        for y in (-1.6, 2.6):
            k.box((2.9, 0.07, 0.07), (0, y, z), steel, rough=0.25, bevel=0.0)
    for i in range(9):
        for sx in (-1, 1):
            k.box((0.06, 0.06, 1.6), (sx * 1.45, -1.6 + i * 0.525, 1.95), steel, rough=0.25, bevel=0.0)
    for i in range(7):
        for y in (-1.6, 2.6):
            k.box((0.06, 0.06, 1.6), (-1.45 + i * 0.483, y, 1.95), steel, rough=0.25, bevel=0.0)
    for sx in (-1, 1):
        k.box((0.13, 4.2, 0.13), (sx * 1.45, 0.5, 2.75), red, rough=0.4)
        k.box((0.13, 1.0, 0.13), (sx * 1.35, -2.0, 3.0), steel, rot=(-28, 0, 0), rough=0.25)
        for y in (-1.2, 2.2):
            k.box((0.1, 0.1, 0.6), (sx * 1.2, y, 0.85), steel, rough=0.25)
            k.cyl(0.36, 0.2, (sx * 1.2, y, 0.36), "#23262f", rot=(0, 90, 0), rough=0.8)
    k.box((2.9, 0.13, 0.13), (0, 2.6, 2.75), red, rough=0.4)
    k.cyl(0.13, 2.9, (0, -2.45, 3.22), red, rot=(0, 90, 0), rough=0.5)
    k.box((1.7, 0.08, 0.75), (0, 2.68, 2.0), red, rough=0.5)
    k.text("SHOP", (0, 2.74, 2.0), 0.5, "#ffffff")


def pizza_hat(k):
    """A whole pizza worn as a hat, tipped forward so the toppings show, cheese dripping (worn on the head, centre z 0.62)."""
    t, o = -32.0, (0.0, -0.05, 1.62)
    c, n = math.cos(math.radians(t)), math.sin(math.radians(t))
    def at(x, y, z):                                                                  # pizza space -> head space
        return (o[0] + x, o[1] + y * c - z * n, o[2] + y * n + z * c)
    k.cyl(1.55, 0.16, at(0, 0, 0), "#d99a45", rot=(t, 0, 0), rough=0.8, bevel=0.06)
    k.torus(1.5, 0.14, at(0, 0, 0.06), "#c47f2e", rot=(t, 0, 0), seg=30, ring=8)
    k.cyl(1.4, 0.08, at(0, 0, 0.1), "#ffc53a", rot=(t, 0, 0), rough=0.45, bevel=0.0)
    for (r, a) in ((0.95, 20), (0.95, 92), (0.95, 164), (0.95, 236), (0.95, 308), (0.3, 60), (0.35, 230)):
        k.cyl(0.27, 0.08, at(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0.17), "#c4261d", rot=(t, 0, 0), rough=0.5, bevel=0.02)
    for (r, a) in ((0.6, 50), (0.62, 200), (1.15, 130), (1.15, 270), (0.7, 120)):
        k.box((0.3, 0.16, 0.06), at(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0.17), "#3f9b3a", rot=(t, 0, 0), bevel=0.0)
    for (a, h) in ((38, 0.6), (58, 0.4), (122, 0.45), (145, 0.7), (12, 0.8), (172, 0.55), (215, 0.7), (270, 0.8), (325, 0.7)):   # cheese drips
        x, y, z = at(1.55 * math.cos(math.radians(a)), 1.55 * math.sin(math.radians(a)), 0)
        k.cyl(0.1, h, (x, y, z - h / 2), "#ffc53a", r2=0.07, sides=10, rough=0.4, bevel=0.0)
        k.sphere(0.14, (x, y, z - h), "#ffc53a", scale=(1, 1, 1.25), rough=0.4)


def _tiny_shoe(k, x, y, z, a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    def at(dx, dy):
        return x + dx * c - dy * s, y + dx * s + dy * c
    k.box((0.7, 1.25, 0.14), (*at(0, 0.05), z + 0.07), "#2a2430", rot=(0, 0, a), bevel=0.04)
    k.box((0.64, 0.68, 0.6), (*at(0, -0.22), z + 0.43), GOLD, rot=(0, 0, a), rough=0.25, bevel=0.1)
    k.sphere(0.36, (*at(0, 0.36), z + 0.27), GOLD, scale=(0.92, 1.1, 0.75), rough=0.25)
    for d in (-0.2, 0.05):                                                            # grill marks
        k.box((0.66, 0.07, 0.62), (*at(0, -0.22 + d), z + 0.44), "#4a3208", rot=(0, 0, a), rough=0.9, bevel=0.0)


def barbecue(k):
    """Barbecue with Mr. Gold's shoes on it, flames and smoke. Grill top z 2.9; stand behind it (-y) facing +y."""
    dark, steel = "#23262f", "#aab2bd"
    k.box((3.8, 2.2, 1.0), (0, 0, 2.3), "#d8232f", rough=0.3, bevel=0.2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.box((0.18, 0.18, 1.9), (sx * 1.6, sy * 0.8, 0.95), dark)
        k.box((0.9, 1.7, 0.12), (sx * 2.35, 0, 2.7), "#c99455", rough=0.8)
    k.box((3.5, 1.9, 0.12), (0, 0, 2.78), "#ff7a1a", emit=2.2, bevel=0.0)
    for i in range(12):
        k.box((0.08, 1.95, 0.08), (-1.65 + i * 0.3, 0, 2.88), steel, rough=0.3, bevel=0.0)
    _tiny_shoe(k, -0.75, 0.1, 2.92, -14)
    _tiny_shoe(k, 0.6, 0.1, 2.92, 12)
    for (x, y, h) in ((-1.5, 0.5, 0.7), (-0.1, 0.75, 0.6), (1.45, 0.55, 0.75), (-1.2, -0.7, 0.8), (1.2, -0.7, 0.7)):
        k.cyl(0.2, h, (x, y, 2.85 + h / 2), "#ff8a1f", r2=0.02, sides=10, emit=4.0, bevel=0.0)
        k.cyl(0.1, h * 0.6, (x, y + 0.05, 2.85 + h * 0.3), "#ffe04a", r2=0.01, sides=8, emit=6.0, bevel=0.0)


def smoke(k):
    """A dark smoke puff column; move it with a path."""
    rng = random.Random(5)
    for i in range(9):
        r = 0.32 + i * 0.09
        k.sphere(r, (rng.uniform(-0.25, 0.25) * (1 + i * 0.25), rng.uniform(-0.2, 0.2), i * 0.55), ("#6a6f7a", "#858b96", "#565b66")[i % 3], rough=1.0)


def spatula(k):
    k.cyl(0.08, 1.6, (0, -0.2, 0.2), "#23262f", rot=(90, 0, 0), sides=10)
    k.box((0.75, 0.9, 0.07), (0, 1.0, 0.2), "#aab2bd", rough=0.25)


def garden_hose(k):
    """Hose nozzle in the hand with a strong water jet along +y that lands about 7 studs ahead, 3 studs lower."""
    green, water = "#2f9e44", "#8fe0ff"
    k.cyl(0.2, 0.9, (0, 0.1, 0.25), "#ffc21a", rot=(-90, 0, 0), r2=0.28, sides=14, rough=0.4)
    k.cyl(0.16, 1.6, (0, -0.9, -0.1), green, rot=(-115, 0, 0), sides=12, rough=0.6)
    k.cyl(0.16, 2.2, (0.1, -1.7, -1.3), green, rot=(-10, 0, 0), sides=12, rough=0.6)
    pts = [(0.5 + i * 0.62, 0.25 + 0.16 * i - 0.045 * i * i) for i in range(12)]
    for i in range(11):
        (y0, z0), (y1, z1) = pts[i], pts[i + 1]
        n = math.hypot(y1 - y0, z1 - z0)
        k.cyl(0.13 + i * 0.022, n * 1.15, (0.05 * math.sin(i * 1.9), (y0 + y1) / 2, (z0 + z1) / 2), water, rot=(-math.degrees(math.atan2(y1 - y0, z1 - z0)), 0, 0),
              sides=10, rough=0.08, emit=0.35, bevel=0.0)
    rng = random.Random(9)
    for i in range(34):
        u = rng.uniform(2, 11)
        j = int(u)
        y, z = pts[min(j, 11)]
        k.sphere(rng.uniform(0.07, 0.17), (rng.uniform(-0.12, 0.12) * u * 0.6, y + rng.uniform(-0.3, 0.3), z + rng.uniform(-0.1, 0.12) * u * 0.5), "#c9f1ff", rough=0.05, emit=0.3)


def dish_pile(k):
    """Dirty dishes on the lawn: plates, pots, soap bubbles."""
    for (x, n, t) in ((-1.5, 7, 0), (0.2, 11, 3), (1.8, 6, -3)):
        for i in range(n):
            k.cyl(0.85, 0.09, (x + 0.05 * math.sin(i * 2.3 + x), 0.05 * math.cos(i * 1.9), 0.06 + i * 0.17), ("#ffffff", "#dff0ff")[i % 2], r2=0.95, rot=(t, 0, 0), rough=0.25)
    k.cyl(0.75, 0.9, (-0.6, 1.4, 0.45), "#e0243b", rough=0.35)
    k.cyl(0.8, 0.1, (-0.6, 1.4, 0.92), "#23262f", rough=0.4)
    rng = random.Random(4)
    for _ in range(26):
        k.sphere(rng.uniform(0.12, 0.36), (rng.uniform(-2.6, 2.8), rng.uniform(-0.9, 1.8), rng.uniform(0.1, 0.9)), "#f4fcff", rough=0.08)


def splash(k):
    rng = random.Random(12)
    for i in range(30):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.2, 2.2)
        k.sphere(rng.uniform(0.08, 0.24), (r * math.cos(a), r * math.sin(a), rng.uniform(0.1, 2.0) * (1.2 - r / 3)), "#bdeeff", rough=0.05, emit=0.3)


def suitcase(k):
    """Carried with the arm hanging down ("hold" + "arm": "down"): the handle is at the top, z 2.2."""
    c, d = "#ff7a59", "#c9502f"
    k.box((0.8, 2.3, 1.8), (0, 0, 0.95), c, rough=0.5, bevel=0.18)
    for y in (-0.7, 0.7):
        k.box((0.84, 0.18, 1.84), (0, y, 0.95), d, rough=0.6, bevel=0.03)
    for y in (-0.4, 0.4):
        k.box((0.16, 0.14, 0.36), (0, y, 2.0), "#23262f")
    k.box((0.18, 0.94, 0.16), (0, 0, 2.18), "#23262f")
    k.cyl(0.32, 0.03, (0.41, 0.0, 1.0), "#ffe04a", rot=(0, 90, 0), bevel=0.0)
    k.cyl(0.32, 0.03, (-0.41, 0.0, 1.0), "#58b4ff", rot=(0, 90, 0), bevel=0.0)


def sunglasses(k):
    """Big holiday sunglasses, worn on the head (centre z 0.62)."""
    for sx in (-1, 1):
        k.cyl(0.31, 0.1, (sx * 0.32, 0.72, 0.78), "#ff4fa0", rot=(-90, 0, 0), rough=0.3)
        k.cyl(0.25, 0.12, (sx * 0.32, 0.74, 0.78), "#17131c", rot=(-90, 0, 0), rough=0.05)
        k.box((0.13, 0.03, 0.05), (sx * 0.32 - 0.08, 0.81, 0.87), "#ffffff", rot=(0, 35, 0), emit=0.8, bevel=0.0)
        k.box((0.07, 0.95, 0.09), (sx * 0.67, 0.25, 0.82), "#ff4fa0", rough=0.3, bevel=0.0)
    k.box((0.16, 0.08, 0.08), (0, 0.72, 0.84), "#ff4fa0", rough=0.3, bevel=0.0)


def deck_chair(k):
    """Striped lounger, front +y; seat top z 1.2 at the origin (seat "deck_chair" in town_park)."""
    wood = "#d9a562"
    for sx in (-1, 1):
        k.box((0.2, 5.4, 0.2), (sx * 1.45, 0.9, 1.0), wood)
        k.box((0.2, 0.2, 4.4), (sx * 1.45, -2.5, 2.8), wood, rot=(24, 0, 0))
        for y in (-1.4, 3.2):
            k.box((0.2, 0.2, 1.0), (sx * 1.45, y, 0.5), wood)
        k.box((0.35, 2.3, 0.14), (sx * 1.5, -0.6, 2.3), wood)
        k.box((0.18, 0.18, 1.3), (sx * 1.5, 0.35, 1.65), wood)
    for i in range(7):
        c = ("#ff5d73", "#ffffff")[i % 2]
        k.box((0.4, 5.0, 0.12), (-1.2 + i * 0.4, 0.95, 1.12), c, rough=0.9, bevel=0.0)
        k.box((0.4, 0.12, 4.0), (-1.2 + i * 0.4, -2.42, 2.95), c, rot=(24, 0, 0), rough=0.9, bevel=0.0)


def beach_umbrella(k):
    k.cyl(0.13, 9.0, (0, 0, 4.5), "#ffffff", sides=12, rough=0.4)
    n = 12
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in ((0, 0, 9.4), (4.4 * math.cos(a0), 4.4 * math.sin(a0), 7.4), (4.4 * math.cos(a1), 4.4 * math.sin(a1), 7.4))]
        w = [bm.verts.new(p) for p in ((0, 0, 9.2), (4.4 * math.cos(a0), 4.4 * math.sin(a0), 7.2), (4.4 * math.cos(a1), 4.4 * math.sin(a1), 7.2))]
        bm.faces.new(v)
        bm.faces.new(w[::-1])
        bm.faces.new((v[1], w[1], w[2], v[2]))
        k._ob(bm, ("#ffd23f", "#ffffff")[i % 2], (0, 0, 0), (0, 0, 0), 0.9, 0.0, 0.0, False)
    k.sphere(0.25, (0, 0, 9.5), "#ff5d73")


def home_phone(k):
    """A big red phone receiver with a curly cord; held to the ear with the arm bent up."""
    red = "#e0243b"
    k.box((0.42, 0.42, 1.7), (0, 0, 0.85), red, rough=0.3, bevel=0.15)
    for z in (0.2, 1.5):
        k.cyl(0.36, 0.45, (0, 0.28, z), red, rot=(-90, 0, 0), rough=0.3, bevel=0.08)
        k.cyl(0.24, 0.04, (0, 0.52, z), "#23262f", rot=(-90, 0, 0), bevel=0.0)
    for i in range(8):
        k.torus(0.12, 0.035, (0, 0, -0.08 - i * 0.12), "#23262f", rot=(12, 0, 0), seg=12, ring=5)


def poof_cloud(k):
    rng = random.Random(21)
    for i in range(22):
        a, z = rng.uniform(0, 2 * math.pi), rng.uniform(0.4, 5.2)
        r = rng.uniform(0.4, 1.5)
        k.sphere(rng.uniform(0.55, 1.1), (r * math.cos(a), r * math.sin(a), z), ("#ffffff", "#f1e6ff", "#ffe6f4")[i % 3], rough=1.0, emit=0.25)


BUILDERS = {name: fn for name, fn in globals().items() if callable(fn) and name in (
    "controller mug knife soda toothbrush ticket remote remote_floor cookie pizza_slice homework homework_desk lamp "
    "lamp_broken mud cookie_jar plates_broken plate_stack tray pizza_box nest night_light console skateboard bike "
    "swing_set bleachers stairs marker pool_noodle oven_mitt mailbag microphone soccer_ball cereal_bowl wedding_arch "
    "rocking_chair shelf_photo sandbox slide jungle_gym exam_bed medical_cabinet maze_door maze_slab door_leaf "
    "statue_broken puddle fallen_slab map_paper map_stack map_pile pizza_box_open finish_ribbon "
    "ice_cream_truck ice_cream_cone hand_bell earmuffs guard_cap claw doorway doorway_dark door_yellow door_green "
    "door_red door_old closet_l closet_r open_window letter teddy baby slipper blanket burglar_hat "
    "sofa sofa_drag haul_drag gold_car gold_chair car_key house_key baker_keys gold_shoe sock backpack cake_slice cake_table "
    "birthday_cake cake_splat candle balloons party_hat tricycle hide_box baby_mom photo_1 photo_2 photo_3 photo_4 ben_mark "
    "baby_bow pancake pancake_mouth pancake_plate pancake_stack high_chair shopping_cart pizza_hat barbecue smoke spatula garden_hose "
    "dish_pile splash suitcase sunglasses deck_chair beach_umbrella home_phone poof_cloud").split()}


def build(name, parent=None):
    """name, or "name:#colour" for things that glow."""
    if "/" in name:                                    # free packs (aura/packs.py)
        import packs; r = packs.build(name, GLOW[0]); r.parent = parent; return r
    name, _, color = name.partition(":"); k = Kit("prop_" + name); k.glow = color or GLOW[0]; BUILDERS[name](k)
    if parent is not None:
        k.root.parent = parent
    return k.root


GLOW = ["#8a4dff"]
