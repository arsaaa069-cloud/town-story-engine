"""Clothes and armour of the Aura people. Coordinates in studs from the middle of each body part: x = the person's right,
+y = front, z = up. Torso 2 x 1 x 2, arms and legs 1 x 1 x 2, head about 1.2 wide (its front at y .6)."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import gearlib as G
import proplib
import sets as S
from gearlib import gear

YEL, DEEP, HAIR = "#ffc414", "#d99200", "#241a1e"


def loft(k, rows, color, rough=.5, emit=0.0, thick=.05):
    """A smooth skin through rows of points (cloth, hood, cape)."""
    bm = bmesh.new(); V = [[bm.verts.new(p) for p in r] for r in rows]
    for a, b in zip(V, V[1:]):
        for i in range(len(a) - 1): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); ob = k._ob(bm, color, (0, 0, 0), (0, 0, 0), rough, emit, 0.0, True)
    m = ob.modifiers.new("t", "SOLIDIFY"); m.thickness = thick; m.offset = 0
    return ob


def ell(rx, ry, z, a0, a1, n=20, cy=0.0, p=.62):
    """Part of a soft box outline; angle 90 = front."""
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n); c, s = math.cos(a), math.sin(a)
        out.append((math.copysign(abs(c) ** p, c) * rx, cy + math.copysign(abs(s) ** p, s) * ry, z))
    return out


def tube(k, pts, r0, r1, color, rough=.4, flat=1.0, seg=8, n=5, emit=0.0):
    """A smooth, tapering, curved cord through the points (horns, locks of hair, rims)."""
    P = [Vector(p) for p in pts]; Q = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        Q += [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for t in (x / n for x in range(n))]
    Q.append(P[-1]); bm = bmesh.new(); rows = []; side = None
    for i, q in enumerate(Q):
        d = (Q[min(i + 1, len(Q) - 1)] - Q[max(i - 1, 0)]).normalized()
        side = (side - d * side.dot(d)).normalized() if side else d.cross(Vector((0, 1, .01)) if abs(d.y) < .9 else Vector((1, 0, 0))).normalized()
        up = d.cross(side); r = r0 + (r1 - r0) * i / (len(Q) - 1)
        rows.append([bm.verts.new(q + side * r * math.cos(2 * math.pi * m / seg) + up * r * flat * math.sin(2 * math.pi * m / seg)) for m in range(seg)])
    for a, b in zip(rows, rows[1:]):
        for m in range(seg): bm.faces.new((a[m], a[(m + 1) % seg], b[(m + 1) % seg], b[m]))
    bm.faces.new(rows[0]); bm.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return k._ob(bm, color, (0, 0, 0), (0, 0, 0), rough, emit, 0.0, True)


def soft(k, rows, color, rough=.5, p=.6, cx=0.0):
    """A closed, rounded shape from (z, half width, half depth, y) rows."""
    bm = bmesh.new(); V = [[bm.verts.new((x + cx, y, z)) for x, y, z in ell(rx, ry, z, 0, 360, 28, cy, p)[:-1]] for z, rx, ry, cy in rows]
    for a, b in zip(V, V[1:]):
        for i in range(28): bm.faces.new((a[i], a[(i + 1) % 28], b[(i + 1) % 28], b[i]))
    bm.faces.new(V[0]); bm.faces.new(V[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return k._ob(bm, color, (0, 0, 0), (0, 0, 0), rough, 0.0, 0.0, True)


# ---------------------------------------------------------------- materials: wet raincoat, worn iron, cloth
def _nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; return m, nt, nt.nodes["Principled BSDF"], nt.nodes.new, nt.links.new


def _noise(nt, co, scale, detail=5, stretch=None):
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; src = co
    if stretch: mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; nt.links.new(co, mp.inputs[0]); src = mp.outputs[0]
    nt.links.new(src, n.inputs["Vector"]); return n.outputs[0]


def _tint(nt, fac, a, b, lo=.3, hi=.7):
    r = nt.nodes.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].position, e[1].position = lo, hi; e[0].color, e[1].color = S.hexcol(a), S.hexcol(b); nt.links.new(fac, r.inputs[0]); return r.outputs[0]


def rubber(color, dark):
    """Shiny raincoat: soft creases and real drops of water on it."""
    m, nt, b, N, L = _nodes("rubber"); co = N("ShaderNodeTexCoord").outputs["Object"]; L(_tint(nt, _noise(nt, co, 1.3), dark, color, .25, .55), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .38; b.inputs["Coat Weight"].default_value = .7; b.inputs["Coat Roughness"].default_value = .08
    v = N("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 11; L(co, v.inputs["Vector"]); r = N("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; r.inputs["From Min"].default_value = .26; r.inputs["From Max"].default_value = .12; L(v.outputs["Distance"], r.inputs["Value"])
    sc = N("ShaderNodeSeparateColor"); L(v.outputs["Color"], sc.inputs[0]); g = N("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .6; L(sc.outputs[0], g.inputs[0]); q = N("ShaderNodeMath"); q.operation = "MULTIPLY"; L(r.outputs[0], q.inputs[0]); L(g.outputs[0], q.inputs[1])
    a = N("ShaderNodeBump"); a.inputs["Strength"].default_value = .22; a.inputs["Distance"].default_value = .3; L(_noise(nt, co, 1.9, 3, (1, 1, .55)), a.inputs["Height"]); c = N("ShaderNodeBump"); c.inputs["Strength"].default_value = .8; c.inputs["Distance"].default_value = .03; L(q.outputs[0], c.inputs["Height"]); L(a.outputs[0], c.inputs["Normal"]); L(c.outputs[0], b.inputs["Normal"]); L(c.outputs[0], b.inputs["Coat Normal"]); return m


def iron(color, light, rough=.34):
    m, nt, b, N, L = _nodes("iron"); co = N("ShaderNodeTexCoord").outputs["Object"]; n = _noise(nt, co, 3.2, 9); L(_tint(nt, n, color, light, .42, .74), b.inputs["Base Color"]); b.inputs["Metallic"].default_value = .82
    r = N("ShaderNodeMapRange"); r.inputs["To Min"].default_value = rough - .1; r.inputs["To Max"].default_value = rough + .3; L(n, r.inputs["Value"]); L(r.outputs[0], b.inputs["Roughness"]); a = N("ShaderNodeBump"); a.inputs["Strength"].default_value = .3; a.inputs["Distance"].default_value = .05; L(_noise(nt, co, 5, 8, (1, 1, 7)), a.inputs["Height"]); L(a.outputs[0], b.inputs["Normal"]); return m


def cloth(color, dark):
    m, nt, b, N, L = _nodes("cloth"); co = N("ShaderNodeTexCoord").outputs["Object"]; L(_tint(nt, _noise(nt, co, 2.2, 8), dark, color), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .85; a = N("ShaderNodeBump"); a.inputs["Strength"].default_value = .35; a.inputs["Distance"].default_value = .04; L(_noise(nt, co, 22, 3, (1, 1, .3)), a.inputs["Height"]); L(a.outputs[0], b.inputs["Normal"]); return m


IRON, EDGE, GOLDEN, RED, CAPE, FUR, BLACK, BONE, BOOT, SKIN = "#20252d", "#566170", "#b98a3a", "#ff3418", "#5c1014", "#5a5049", "#12151a", "#8d8478", "#1f2c3a", "#e9b993"
RICH = {YEL: lambda: rubber(YEL, "#e8a400"), DEEP: lambda: rubber(DEEP, "#a86d00"), BOOT: lambda: rubber("#22364a", "#152230"), IRON: lambda: iron("#1a1f27", "#3a4450"), EDGE: lambda: iron("#46525f", "#8d9aa6", .28), GOLDEN: lambda: iron("#8c6325", "#e0b45c", .26),
        BLACK: lambda: iron("#0c0f13", "#1d232a", .45), CAPE: lambda: cloth("#6e1418", "#2a0709"), BONE: lambda: iron("#6d6459", "#cfc4b2", .4)}
_RM, _plain = {}, proplib._m


def _rich(color, rough=.5, emit=0.0, *a, **kw):
    if color in RICH and not emit:
        if color not in _RM: _RM[color] = RICH[color]()
        return _RM[color]
    return _plain(color, rough, emit, *a, **kw)


proplib._m = _rich


# ---------------------------------------------------------------- Drip: yellow raincoat, hood up
@gear("drip", "Head")
def _(k):
    rows = []                                                                      # hood: a soft pointed hat shape, open in front
    for z, rx, ry, op, cy in ((-.84, .82, .74, 60, -.06), (-.6, .93, .86, 56, -.04), (-.2, .98, .92, 52, -.03), (.2, .97, .93, 50, -.03), (.5, .88, .9, 47, -.05), (.72, .7, .8, 40, -.1), (.9, .46, .6, 28, -.22), (1.06, .25, .34, 14, -.42), (1.17, .06, .08, 2, -.62)):
        rows.append(ell(rx, ry, z, 90 + op, 450 - op, 36, cy, .72))
    loft(k, rows, YEL, .22, thick=.09); rim = [r[0] for r in rows[:-1]] + [r[-1] for r in rows[:-1]][::-1]; tube(k, [(x, y + .02, z) for x, y, z in rim], .065, .065, DEEP, n=3)
    k.sphere(.63, (0, -.02, .2), HAIR, scale=(1.0, .95, .84), rough=.45)
    for x, l, dx, r in ((-.5, .66, -.1, .13), (-.36, .52, .05, .15), (-.2, .62, -.07, .15), (-.04, .46, .05, .15), (.12, .58, -.05, .15), (.27, .44, .07, .15), (.41, .58, .03, .14), (.53, .68, .09, .12)):       # locks over the forehead
        tube(k, [(x * .75, .28, .72), (x, .56, .62), (x + dx * .6, .68, .62 - l * .55), (x + dx, .655, .62 - l)], r, .012, HAIR, .42, .55)
    for sx in (-1, 1): tube(k, [(sx * .52, .3, .4), (sx * .64, .38, .0), (sx * .6, .42, -.42)], .13, .02, HAIR, .42, .6)


@gear("drip", "Torso")
def _(k):
    rows = []
    for z in (1.02, .98, .86, .6, .2, -.3, -.8, -1.3, -1.7, -1.95):
        d = max(0, .75 - z); r = ell((.72 if z > 1 else .9 if z > .95 else 1.02) + d * .15, (.4 if z > 1 else .5 if z > .95 else .57) + d * .17, z, 0, 360, 60)
        rows.append([(x * (1 + .012 * d * math.sin(i * .84 + 1)), y * (1 + .022 * d * math.sin(i * .84)), q) for i, (x, y, q) in enumerate(r)])
    loft(k, rows, YEL, .22, thick=.06); tube(k, rows[-1], .05, .05, DEEP, n=1); tube(k, [(.86 * math.cos(math.radians(a)), .04 + .74 * math.sin(math.radians(a)), 1.02 - .1 * max(0, math.sin(math.radians(a)))) for a in range(0, 361, 20)], .13, .13, DEEP, n=2)      # thick collar
    k.box((.34, .05, 2.62), (0, .82, -.52), YEL, rot=(9.6, 0, 0), bevel=.02)
    for sx in (-1, 1): k.box((.03, .03, 2.62), (sx * .185, .845, -.52), DEEP, rot=(9.6, 0, 0), bevel=0)
    for z in (.55, .02, -.52, -1.06):
        y = .61 + (.75 - z) * .172; k.cyl(.105, .06, (0, y + .045, z), "#fff6da", rot=(90, 0, 0), rough=.2)
        for a in (-.03, .03): k.cyl(.016, .07, (a, y + .05, z), "#6b4b12", rot=(90, 0, 0), sides=8, bevel=0)
    for s in (-1, 1): k.box((.6, .07, .46), (s * .72, .875, -1.02), YEL, rot=(10, 0, s * -7), bevel=.05); k.box((.66, .1, .17), (s * .72, .87, -.8), DEEP, rot=(10, 0, s * -7), bevel=.04)
    rows = [ell(1.135 + d * .01, .69 + d * .01, z, 0, 360, 50) for z, d in ((-.06, 0), (-.2, 2.3))]; loft(k, rows, "#eef3f4", .3, thick=.03)                                            # pale safety stripe


@gear("drip", "Left Arm")
@gear("drip", "Right Arm")
def _(k):
    soft(k, [(1.0, .22, .22, 0), (.96, .38, .38, 0), (.84, .5, .5, 0), (.5, .53, .53, 0), (.1, .5, .5, 0), (-.25, .54, .54, 0), (-.56, .6, .6, 0), (-.6, .5, .5, 0)], YEL, p=.72); k.torus(.545, .055, (0, 0, -.56), DEEP); loft(k, [ell(.555, .555, z, 0, 360, 30, 0, .72) for z in (-.2, -.34)], "#eef3f4", .3, thick=.03)
    soft(k, [(-.5, .3, .3, 0), (-.6, .38, .4, .02), (-.8, .41, .45, .04), (-.96, .37, .4, .04), (-1.05, .22, .25, .04)], SKIN, .55, .75); tube(k, [(0, .3, -.62), (0, .5, -.74), (0, .5, -.92)], .12, .09, SKIN, .55)      # round hand and thumb


@gear("drip", "Left Leg")
@gear("drip", "Right Leg")
def _(k):
    soft(k, [(.9, .4, .4, 0), (.2, .42, .42, 0), (.1, .42, .42, 0)], "#2f3b46", .8, .75); soft(k, [(.22, .47, .47, 0), (.2, .52, .52, 0), (-.4, .46, .47, 0), (-.66, .48, .56, .06), (-.8, .52, .7, .14), (-.95, .53, .74, .16)], BOOT, p=.75); k.torus(.5, .055, (0, 0, .19), "#eef3f4", rough=.3); soft(k, [(-.92, .55, .78, .16), (-1.0, .55, .78, .16)], "#0f161d", p=.75)


# ---------------------------------------------------------------- the Iron King
def rivets(k, pts, r=.05, color=GOLDEN): [k.sphere(r, p, color, rough=.25) for p in pts]


@gear("king", "Head")
def _(k):
    loft(k, [ell(rx, ry, z, 90 + op, 450 - op, 34) for z, rx, ry, op in ((-.86, .84, .8, 36), (-.5, .87, .85, 40), (0, .88, .88, 41), (.35, .86, .88, 38), (.55, .78, .82, 24), (.74, .56, .62, 8), (.86, .2, .28, 1))], IRON, thick=.12)
    tube(k, [(-.86, .42, .34), (-.55, .78, .5), (0, .93, .38), (.55, .78, .5), (.86, .42, .34)], .13, .13, EDGE); tube(k, [(0, .92, .4), (0, .8, .72), (0, .35, .95), (0, -.3, .92), (0, -.75, .5)], .09, .05, GOLDEN)
    k.poly([(0, .56), (.1, .38), (0, .18), (-.1, .38)], .07, 1.03, RED, .3, emit=2.4)
    for s in (-1, 1):
        tube(k, [(s * .72, -.05, .42), (s * 1.28, -.02, .5), (s * 1.74, .08, .95), (s * 1.8, .22, 1.6), (s * 1.48, .42, 2.25)], .3, .02, "#2b2728", .45, seg=14, n=8)
        for i, (x, y, z, r) in enumerate(((.98, -.04, .44, .3), (1.32, -.01, .53, .275), (1.6, .05, .8, .24))): k.torus(r, .045, (s * x, y, z), GOLDEN if i % 2 == 0 else EDGE, rot=(0, s * (78 - i * 26), 0))
        k.poly([(s * .92, .3), (s * .6, .34), (s * .52, -.42), (s * .7, -1.02), (s * .9, -.7)][::s], .1, .62, EDGE, bevel=.03); rivets(k, [(-s * .76, .74, z) for z in (.12, -.18, -.48)])


@gear("king", "Torso")
def _(k):
    import random
    rg = random.Random(3); soft(k, [(1.04, .8, .5, 0), (.92, 1.08, .62, 0), (.4, 1.12, .68, .02), (-.1, .98, .6, 0), (-.3, .9, .54, 0)], IRON, p=.7); soft(k, [(-.2, .92, .5, 0), (-1.05, .98, .52, 0)], BLACK, p=.7)
    for i, z in enumerate((-.28, -.5, -.72)): soft(k, [(z + .15, 1.0 - i * .02, .6, 0), (z - .06, 1.05 - i * .02, .65, 0), (z - .1, .98, .58, 0)], EDGE if i % 2 else IRON, p=.7)
    k.poly([(-.92, .74), (0, .5), (.92, .74), (.74, .02), (0, -.42), (-.74, .02)], .12, .62, EDGE, bevel=.04); k.poly([(-.8, .62), (0, .39), (.8, .62), (.65, .06), (0, -.29), (-.65, .06)], .04, .74, IRON, bevel=.01); k.poly([(0, .36), (.17, .1), (0, -.18), (-.17, .1)], .1, .76, RED, .3, emit=3.0)
    for a, b in (((0, .4), (.21, .1)), ((.21, .1), (0, -.23)), ((0, -.23), (-.21, .1)), ((-.21, .1), (0, .4))): tube(k, [(-a[0], .82, a[1]), (-b[0], .82, b[1])], .035, .035, GOLDEN, n=1)
    soft(k, [(-.84, 1.08, .64, 0), (-1.04, 1.08, .64, 0)], GOLDEN, p=.7); k.cyl(.27, .12, (0, .68, -.94), GOLDEN, rot=(90, 0, 0)); k.cyl(.15, .16, (0, .7, -.94), RED, rot=(90, 0, 0), emit=1.5)
    for s in (-1, 1):
        for i, (r, z) in enumerate(((.92, .98), (.86, .74), (.78, .5))): k.sphere(r, (s * (1.42 + i * .07), 0, z), (IRON, EDGE, IRON)[i], scale=(1, .92, .5), rough=.3); k.torus(r * .97, .04, (s * (1.42 + i * .07), 0, z - .06), GOLDEN if i == 0 else EDGE)
        for a, l in ((-.5, .8), (-.17, 1.15), (.17, 1.15), (.5, .8)): tube(k, [(s * 1.62, a, 1.32), (s * (1.8 + l * .16), a * 1.25, 1.36 + l * .55), (s * (1.74 + l * .34), a * 1.35, 1.36 + l)], .15, .01, BONE, n=4)
    rows = []                                                                              # heavy cape with folds and a torn edge
    for q in range(12):
        u = q / 11; z = 1.0 - 4.0 * u; w = 1.3 + 1.15 * u; rows.append([(w * (i / 48 * 2 - 1), -.62 - 1.25 * u + (.06 + .2 * u) * math.sin(i * .92 + .4 * math.sin(i * .3)) + .1 * math.cos((i / 48 * 2 - 1) * 1.5), z + (rg.uniform(0, .5) if q == 11 else 0)) for i in range(49)])
    loft(k, rows, CAPE, thick=.05)
    for i in range(130): a = math.radians(rg.uniform(-28, 208)); x, y = math.cos(a) * 1.05, -math.sin(a) * .62 - .08; l = rg.uniform(.35, .62); z = 1.1 + rg.uniform(-.1, .12); tube(k, [(x * .9, y * .9, z), (x * 1.12, y * 1.18, z + .1), (x * (1.1 + l * .5), y * (1.2 + l * .6), z - l * .7)], .1, .008, FUR if i % 3 else "#8b7f74", .95, .6, 5, 2)
    rows = [[(x * (.42 + .06 * q), .66 + .02 * q + .03 * math.sin(x * 6 + q), -1.0 - q * .42 - (.18 * (1 - abs(x)) if q == 4 else 0)) for x in (-1, -.6, -.2, .2, .6, 1)] for q in range(5)]; loft(k, rows, CAPE, thick=.05)
    k.box((.36, .12, 4.6), (-.25, -1.0, .15), EDGE, rot=(0, 24, 0), bevel=.05); k.box((1.5, .2, .22), (.78, -1.0, 2.35), GOLDEN, rot=(0, 24, 0), bevel=.06); k.cyl(.1, 1.0, (1.02, -1.0, 2.9), "#2b2728", rot=(0, 24, 0)); k.sphere(.19, (1.26, -1.0, 3.42), GOLDEN)     # great sword on his back


@gear("king", "Left Arm")
@gear("king", "Right Arm")
def _(k):
    soft(k, [(.75, .46, .46, 0), (.1, .52, .52, 0), (-.05, .5, .5, 0)], BLACK, p=.72); soft(k, [(.06, .5, .5, 0), (.02, .64, .64, 0), (-.3, .58, .58, 0), (-.66, .52, .52, 0), (-.72, .46, .46, 0)], IRON, p=.7); k.torus(.6, .05, (0, 0, .02), GOLDEN); k.torus(.54, .045, (0, 0, -.64), EDGE)
    soft(k, [(-.66, .4, .44, 0), (-.8, .5, .56, .03), (-1.0, .48, .54, .05), (-1.14, .34, .4, .05)], EDGE, p=.7)
    for x in (-.32, -.11, .11, .32): tube(k, [(x, .5, -.78), (x, .62, -.92), (x, .54, -1.1)], .1, .07, IRON, seg=6, n=2); k.cyl(.07, .2, (x, .62, -.76), BONE, rot=(-70, 0, 0), r2=0, sides=6, bevel=0)
    for z in (-.12, -.36): tube(k, [(0, .5, z), (0, .86, z + .05), (0, 1.0, z + .24)], .13, .01, BONE, seg=7, n=3)


@gear("king", "Left Leg")
@gear("king", "Right Leg")
def _(k):
    soft(k, [(1.0, .48, .5, 0), (.05, .5, .52, 0)], BLACK, p=.7); soft(k, [(.12, .5, .52, 0), (0, .6, .62, 0), (-.4, .56, .58, 0), (-.76, .54, .58, .04)], IRON, p=.7); k.sphere(.4, (0, .46, .1), EDGE, scale=(1, .62, 1.05), rough=.3); tube(k, [(0, .66, .14), (0, .86, .22), (0, .9, .5)], .13, .01, BONE, n=3)
    k.torus(.58, .045, (0, 0, -.1), GOLDEN); soft(k, [(-.66, .56, .66, .06), (-.8, .62, .86, .2), (-1.0, .64, .92, .24)], EDGE, p=.7)
    for x in (-.35, 0, .35): k.cyl(.1, .3, (x, 1.16, -.88), BONE, rot=(-90, 0, 0), r2=0, sides=6, bevel=0)


# ---------------------------------------------------------------- the umbrella: closed stick, or open with the whole sky inside
class Umbrella:
    N, R, L = 8, 2.7, 3.1

    def __init__(self, rig, cosmos):
        k = G.Gear("umbrella"); self.root = k.root; self.root.parent = rig["root"]
        k.cyl(.055, self.L, (0, 0, self.L / 2 - .25), "#cfd6dc", rough=.2, bevel=0); k.cyl(.05, .42, (0, 0, self.L - .02), "#cfd6dc", r2=.015, rough=.2, bevel=0)
        tube(k, [(0, 0, .25), (0, 0, -.3), (0, 0, -.62), (0, .1, -.84), (0, .3, -.88), (0, .44, -.74), (0, .45, -.6)], .1, .1, YEL, n=6); k.torus(.1, .03, (0, 0, .25), GOLDEN)
        m = bpy.data.materials.new("umbrella"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.012, .016, .035, 1); b.inputs["Roughness"].default_value = .25
        g = nt.nodes.new("ShaderNodeNewGeometry"); im = nt.nodes.new("ShaderNodeTexImage"); im.image = cosmos; em = nt.nodes.new("ShaderNodeEmission"); self.glow = em.inputs["Strength"]; mix = nt.nodes.new("ShaderNodeMixShader"); out = nt.nodes["Material Output"]
        nt.links.new(im.outputs[0], em.inputs[0]); nt.links.new(g.outputs["Backfacing"], mix.inputs[0]); nt.links.new(b.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs["Surface"]); m["no_haze"] = True
        self.S, self.T = 8, self.N * 8; self.me = bpy.data.meshes.new("canopy"); vs = [(0, 0, 0)] * ((self.S + 1) * self.T); fs = []
        for i in range(self.S):
            for j in range(self.T): a, c = i * self.T + j, i * self.T + (j + 1) % self.T; fs.append((a, a + self.T, c + self.T, c))
        self.me.from_pydata(vs, [], fs); self.me.materials.append(m); uv = self.me.uv_layers.new()
        for lp in self.me.loops:
            i, j = divmod(lp.vertex_index, self.T); a = 2 * math.pi * j / self.T; uv.data[lp.index].uv = (.75 + .085 * i / self.S * math.cos(a), .762 + .17 * i / self.S * math.sin(a))
        self.can = bpy.data.objects.new("canopy", self.me); bpy.context.scene.collection.objects.link(self.can); self.can.parent = self.root
        for p in self.me.polygons: p.use_smooth = True
        self.lamp = k.light((0, 0, self.L - 1.3), "#9ec8ff", 0, 1.2); self.lamp.data.use_shadow = False; self.set({})

    def set(self, st):
        """st: pos (from the feet), tilt (degrees forward, sideways), open 0..1, glow"""
        o = st.get("open", 0.0); self.root.location = st.get("pos", (-.95, .35, 1.4)); tx, ty = st.get("tilt", (0, 0)); self.root.rotation_euler = (math.radians(tx), math.radians(ty), 0)
        co = []
        for i in range(self.S + 1):
            u = i / self.S
            for j in range(self.T):
                a = 2 * math.pi * j / self.T; rib = abs(math.cos(self.N / 2 * a)); sag = 1 - (1 - rib) * (.02 + .09 * u) * o - (1 - rib) * .35 * (1 - o); th = math.radians(3 + (85 - 30 * u * u) * o); rr = self.R * u * math.sin(th) * sag + .05 * (1 - o) * (1 + math.sin(u * 3.1))
                zz = self.L - .3 - self.R * u * math.cos(th) * (1 - .1 * o) + (1 - rib) * .1 * u * u * o; co += [rr * math.cos(a), rr * math.sin(a), zz]
        self.me.vertices.foreach_set("co", co); self.me.update(); g = st.get("glow", o); self.glow.default_value = 1.6 * g; self.lamp.data.energy = 900 * g


class Crown:
    """The king's crown: sits on his head, or anywhere: {"pos": (x, y, z), "rot": (degrees), "size": 1}"""
    def __init__(self, rig):
        k = G.Gear("crown"); self.root = k.root; self.head = rig["parts"]["Head"]; loft(k, [ell(.86, .90, z, 0, 360, 48, 0, .85) for z in (.42, .74)], GOLDEN, thick=.12)
        for z in (.42, .74): tube(k, ell(.88, .92, z, 0, 360, 24, 0, .85), .06, .06, GOLDEN, n=1)
        for i in range(10):
            a = math.radians(90 + i * 36); c, s = math.cos(a), math.sin(a); h = .74 if i % 2 == 0 else .48; tube(k, [(c * .87, s * .91, .70), (c * .95, s * .99, .74 + h * .5), (c * 1.02, s * 1.07, .74 + h)], .17, .012, GOLDEN, seg=8, n=3, flat=.6)
            if i % 2 == 0: k.sphere(.075, (c * 1.03, s * 1.08, .78 + h), GOLDEN, rough=.2); k.sphere(.10, (c * .90, s * .94, .58), RED, emit=1.6)
        self.obs = list(self.root.children_recursive)

    def set(self, st, vis):
        free = bool(st) and "pos" in st; self.root.parent = None if free else self.head; self.root.location = st["pos"] if free else (0, 0, 0); z = st.get("size", 1.0) if free else 1.0; self.root.scale = (z, z, z); self.root.rotation_euler = [math.radians(v) for v in (st.get("rot", (0, 0, 0)) if free else (0, 0, 0))]
        for o in self.obs: o.hide_render = not (vis or free)


class Kitten:
    """Button: a tiny wet black kitten. Looks out of the top of Drip's coat, or sits on the ground."""
    def __init__(self, rig, pouch=True):
        k = G.Gear("kitten"); self.root = k.root; self.coat = rig["parts"]["Torso"]; self.foot = rig["root"]; c, g = "#1b1a20", "#ffd84a"
        k.sphere(.3, (0, 0, .28), c, scale=(.85, 1, 1), rough=.6); k.sphere(.27, (0, .16, .68), c, scale=(1.1, .95, .92), rough=.6); k.sphere(.1, (0, .4, .6), "#e9e4e0", scale=(1.2, .6, .7), rough=.6); k.sphere(.028, (0, .465, .63), "#ff9aa8"); tube(k, [(0, -.25, .15), (.25, -.42, .12), (.42, -.2, .16), (.4, .02, .22)], .06, .04, c, .6)
        for s in (-1, 1):
            tube(k, [(s * .17, .12, .84), (s * .23, .12, 1.08)], .12, .01, c, .6, .6, n=1); k.sphere(.085, (s * .115, .385, .71), g, scale=(1, .5, 1.1), rough=.1, emit=.22); k.sphere(.05, (s * .115, .42, .71), "#0b0b0e", scale=(1.05, .5, 1.3), rough=.1); k.sphere(.016, (s * .115 + .025, .45, .75), "#ffffff", emit=2); k.sphere(.09, (s * .13, .26, .06), "#e9e4e0", scale=(1, 1.3, .7), rough=.6)
        self.obs = list(self.root.children_recursive); self.set({})
        if not pouch: return
        p = G.Gear("pouch"); p.root.parent = self.coat; p.root.location = (0, .66, -.22); k = p
        loft(k, [ell(rx, ry, z, -12, 192, 26, -.02) for z, rx, ry in ((-.3, .2, .16), (-.22, .4, .34), (.1, .47, .42), (.42, .46, .43))], YEL, thick=.06); tube(k, [(x, y, .43) for x, y, _ in ell(.46, .43, 0, -12, 192, 12, -.02)], .045, .045, DEEP, n=2)
        self.set({})                    # the big front pocket belongs to the coat; she hides in it ("up": 0) or looks out ("up": 1)

    def set(self, st):
        on = bool(st)
        up = st.get("up", 1.0); on = on and up > .04
        self.root.parent = self.coat if st.get("in") == "coat" else self.foot; self.root.location = st.get("pos", (0, .66, -.22) if st.get("in") == "coat" else (0, 1.6, 0)); z = st.get("scale", 1.0); self.root.scale = (z, z, z * max(.05, up)); self.root.rotation_euler = (math.radians(st.get("nod", 0)), 0, math.radians(st.get("yaw", 0)))
        for o in self.obs: o.hide_render = not on
