"""Nox's shadow knights in full detail: sharp plates, horned helmets with a real eye slit, torn capes, gauntlets with fingers, swords, spears, shields.
And Nox's black glove with moving fingers. Feet at z 0, front = +y, about 6 studs high. Everything in one mesh per knight, shared by all copies."""
import math, random
import bmesh, bpy
import numpy as np
from mathutils import Matrix, Vector
import cast
import gearlib as G
import people as P
from people import ell, loft, soft, tube
TAU = math.tau
GD, GE, GC, GM, GEYE = "#07060b", "#211c31", "#0d0817", "#050409", cast.tint("#b98aff")          # plate, bright edge, cloth, mail, light


def hull(k, rings, col, bevel=.018, smooth=False, caps=True):
    """A closed shape through rings of points."""
    bm = bmesh.new(); V = [[bm.verts.new(p) for p in r] for r in rings]; n = len(rings[0])
    for a, b in zip(V, V[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if caps: bm.faces.new(V[0]); bm.faces.new(V[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return k._ob(bm, col, (0, 0, 0), (0, 0, 0), .4, 0, bevel, smooth)


def ring(rx, ry, z, ridge=0.0, cx=0.0, cy=0.0, n=16, p=.86, back=0.0):
    """One outline of a plate: a soft box with a sharp ridge in front."""
    o = []
    for i in range(n):
        a = TAU * i / n; c, s = math.cos(a), math.sin(a); d = abs((a - math.pi / 2 + math.pi) % TAU - math.pi) / (TAU / n); o.append((cx + math.copysign(abs(c) ** p, c) * rx, cy + math.copysign(abs(s) ** p, s) * ry + ridge * max(0, 1 - d / 2.0) - (back if i == 3 * n // 4 else 0), z))
    return o


def limb(k, a, b, prof, col, out=(0, 1, 0), n=10, bevel=.016, ridge=.16):
    """A plate round an arm or a leg: prof = [(0..1 along it, radius)], with a ridge towards `out`."""
    a, b = Vector(a), Vector(b); d = (b - a); L = d.length; d /= L; u = Vector(out); u = (u - d * u.dot(d)).normalized(); v = d.cross(u); R = []
    for t, r in prof: R.append([tuple(a + d * (L * t) + (u * math.cos(TAU * i / n) * (1 + (ridge if i == 0 else 0)) + v * math.sin(TAU * i / n)) * r) for i in range(n)])
    return hull(k, R, col, bevel)


def shell(k, rows, col, thick=.05, bevel=.012):
    ob = loft(k, rows, col, .4, thick=thick)
    for p in ob.data.polygons: p.use_smooth = False
    if bevel: m = ob.modifiers.new("b", "BEVEL"); m.width = bevel; m.segments = 1; m.limit_method = "ANGLE"
    return ob


def fin(k, pts, thick, col, x=0.0, bevel=.012):
    """A flat blade standing in the yz plane."""
    return hull(k, [[(x - thick / 2, y, z) for y, z in pts], [(x + thick / 2, y, z) for y, z in pts]], col, bevel)


def spike(k, a, b, r, col, n=5): tube(k, [a, b], r, .004, col, n=1, seg=n)


def fist(k, c, axis, out, r=.20, col=GE):
    """A steel hand that holds a pole: palm plate, four fingers with three parts, a thumb. out = where the back of the hand looks."""
    c, w, u = Vector(c), Vector(axis).normalized(), Vector(out); u = (u - w * u.dot(w)).normalized(); v = w.cross(u); at = lambda a, q, l: tuple(c + (u * math.cos(a) + v * math.sin(a)) * q + w * l)
    hull(k, [[at(a, q, l) for a, l in ((-.75, -.25), (.75, -.25), (.85, 0), (.75, .25), (-.75, .25), (-.85, 0))] for q in (r * .75, r * 1.7)], GD, .03); hull(k, [[at(a * .7, q, l * .7) for a, l in ((-.75, -.25), (.75, -.25), (.85, 0), (.75, .25), (-.75, .25), (-.85, 0))] for q in (r * 1.65, r * 1.95)], col, .02)
    for i in range(4):
        l = -.235 + i * .157; A = [.75, 1.55, 2.35, 3.15]
        for j in range(3): limb(k, at(A[j], r * 1.22, l), at(A[j + 1], r * 1.18, l), [(0, .078), (.15, .088), (.85, .080), (1, .068)], col if j % 2 == 0 else GD, out=tuple((u * math.cos(A[j] + .4) + v * math.sin(A[j] + .4))), n=6, bevel=.008, ridge=.3)
        spike(k, at(.78, r * 1.45, l), at(.62, r * 2.25, l), .055, col, 4)
    limb(k, at(-.7, r * 1.3, .10), at(-2.0, r * 1.25, .16), [(0, .09), (.5, .10), (1, .07)], col, n=6, bevel=.008)


def claw(k, c, s):
    """An open steel hand that hangs down, fingers a little bent."""
    x, y, z = c; hull(k, [ring(.13, .20, z + .12, n=8, cx=x, cy=y), ring(.15, .25, z - .08, n=8, cx=x, cy=y), ring(.12, .24, z - .28, n=8, cx=x, cy=y)], GE, .02)
    for i in range(4):
        q = y + .19 - i * .125; a, b, d, e = (x, q, z - .26), (x + s * .05, q + .03 * (1.5 - i), z - .44), (x - s * .02, q + .05 * (1.5 - i), z - .60), (x - s * .12, q + .06 * (1.5 - i), z - .76)
        limb(k, a, b, [(0, .062), (.8, .068), (1, .055)], GE, (s, 0, 0), 6, .007, .3); limb(k, b, d, [(0, .060), (.8, .062), (1, .05)], GD, (s, 0, 0), 6, .007, .3); spike(k, d, e, .058, GE, 5)
    limb(k, (x - s * .05, y + .2, z - .05), (x - s * .12, y + .34, z - .26), [(0, .075), (1, .06)], GE, (0, 1, 0), 6, .007); spike(k, (x - s * .12, y + .34, z - .25), (x - s * .18, y + .36, z - .46), .055, GE, 5)


def sword(k, c, axis, ln=3.2, w=.19):
    """A long sword; c = middle of the grip, axis = where the point looks."""
    c, d = Vector(c), Vector(axis).normalized(); u = Vector((1, 0, 0)); u = (u - d * u.dot(d)).normalized(); v = d.cross(u); pt = lambda l, a, b: tuple(c + d * l + u * a + v * b)
    limb(k, pt(-.48, 0, 0), pt(.44, 0, 0), [(i / 8, .066 if i % 2 else .078) for i in range(9)], GM, n=8, bevel=0, ridge=0); hull(k, [[pt(-.62 + q, a * s, b * s) for a, b in ((.09, 0), (0, .09), (-.09, 0), (0, -.09))] for q, s in ((0, .3), (.08, 1.2), (.17, .5))], GE, .01)
    for s in (-1, 1): limb(k, pt(.47, 0, 0), pt(.47 + .10, s * .46, 0), [(0, .095), (.6, .07), (1, .10)], GE, out=tuple(d), n=6, bevel=.01); spike(k, pt(.56, s * .44, 0), pt(.84, s * .70, 0), .085, GE, 4)
    L0 = .5; R = []
    for l, q in ((0, .80), (.10, 1.18), (.28, .92), (.55, 1.0), (.86, .78), (.95, .48), (1.0, .03)): R.append([pt(L0 + l * ln, a * w * q, b * .045 * min(1, q * 1.3)) for a, b in ((1, 0), (.32, 1), (-.32, 1), (-1, 0), (-.32, -1), (.32, -1))])
    hull(k, R, GE, .004)
    for b in (-1, 1): hull(k, [[pt(L0 + l * ln, a * .022, b * (.046 + q)) for a, q in ((-1, 0), (1, 0), (1, .008), (-1, .008))] for l in (.06, .70)], GEYE, 0).data.materials[0] = light(3.0)


LI = {}
def light(power):
    if power not in LI: m = bpy.data.materials.new("glow"); m.use_nodes = True; m["no_haze"] = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = P.S.hexcol(cast.tint("#8c46ff")); b.inputs["Emission Strength"].default_value = power; LI[power] = m
    return LI[power]


def glow(k, pts, r, power=2.2, n=2): tube(k, pts, r, r * .4, GEYE, n=n, seg=5).data.materials[0] = light(power)


def helmet(k, kind, big=False):
    """A closed helmet: pointed face plate, deep eye slit, horns. Origin = middle of the head."""
    k.sphere(.47, (0, .0, .10), "#020103", rough=1)
    hull(k, [ring(.20, .22, -.56, .16, cy=.10), ring(.34, .37, -.44, .24, cy=.06), ring(.47, .50, -.16, .22, cy=.02), ring(.52, .55, .045, .10)], GD, .02)          # the lower face, like a ship's bow
    hull(k, [ring(.57, .60, .165, .18), ring(.60, .62, .24, .20), ring(.57, .59, .46, .12), ring(.46, .48, .70, .05, cy=-.02), ring(.26, .28, .87, .02, cy=-.04), ring(.05, .06, .94, 0, cy=-.05)], GD, .02)
    for s in (-1, 1):
        hull(k, [[(s * x, y, z) for x, y, z in q] for q in ([(.09, .60, .040), (.40, .44, .135), (.42, .46, .182), (.09, .62, .082)], [(.09, .50, .040), (.38, .36, .135), (.40, .38, .182), (.09, .52, .082)])], GEYE, 0).data.materials[0] = light(9.0)
        tube(k, [(0, .84, .21), (s * .28, .62, .27), (s * .55, .22, .30), (s * .60, -.15, .28)], .050, .035, GE, n=4, seg=6)                                       # brow
        shell(k, [[(s * .62, .12, .20), (s * .55, .38, .10), (s * .47, .52, -.02)], [(s * .60, .08, -.15), (s * .52, .36, -.20), (s * .38, .56, -.24)], [(s * .48, .02, -.48), (s * .40, .28, -.50), (s * .27, .47, -.50)], [(s * .36, .02, -.74), (s * .31, .18, -.70), (s * .25, .32, -.64)]], GE, .045)          # cheek plates
        for i in range(4): k.box((.022, .05, .20 - i * .02), (s * (.07 + i * .075), .70 - i * .075, -.22 - i * .012), GM, rot=(8, 0, s * -30), bevel=0)                          # breath slits
    if kind == 0:          # long horns that sweep up and back
        for s in (-1, 1):
            H = [(s * .46, .05, .42), (s * .92, .08, .58), (s * 1.22, .0, 1.02), (s * 1.18, -.12, 1.62), (s * .92, -.22, 2.05)] if big else [(s * .46, .05, .42), (s * .82, .05, .55), (s * 1.02, -.05, .92), (s * .98, -.18, 1.38)]
            tube(k, H, .175, .012, GE, n=6, seg=9); [k.torus(.168 - i * .012, .022, tuple(Vector(H[0]).lerp(Vector(H[1]), .18 + i * .22)), GD, rot=(0, 72, s * 4), seg=10, ring=5) for i in range(4)]
        fin(k, [(.50, .74), (.30, 1.06), (-.20, 1.16), (-.55, .84), (-.58, .55), (-.2, .84), (.3, .78)], .05, GE)
    elif kind == 1:        # a crown of blades
        for i in range(9):
            a = math.radians(-20 + i * 27.5); h = .62 if i == 4 else .46 if i % 2 == 0 else .30; x, y = math.cos(a), math.sin(a); limb(k, (x * .54, y * .56, .40), (x * .74, y * .76, .40 + h), [(0, .085), (.3, .11), (1, .006)], GE, out=(x, y, 0), n=4, bevel=.008)
        tube(k, [(.57 * math.cos(a), .59 * math.sin(a), .42) for a in [TAU * i / 20 for i in range(21)]], .045, .045, GE, n=1, seg=6)
    else:                  # a tall crest and short bull horns
        fin(k, [(.62, .60), (.50, 1.02), (.10, 1.42), (-.45, 1.46), (-.95, 1.10), (-1.05, .66), (-.70, .70), (-.45, .86), (.0, .90), (.35, .74)], .06, GE); [fin(k, [(.30 - i * .25, .92), (.24 - i * .27, 1.20 - i * .02), (.18 - i * .26, .92)], .085, GD) for i in range(5)]
        for s in (-1, 1): tube(k, [(s * .48, .12, .40), (s * .84, .28, .40), (s * .98, .56, .62), (s * .90, .74, .92)], .135, .01, GE, n=5, seg=8)


def cape(k, rg, w=1.0, long=.35):
    """Torn cloth: every strip ends somewhere else, with folds."""
    n = 34; end = [long + rg.random() ** 2 * 1.5 + (.5 if i % 5 == 0 else 0) for i in range(n + 1)]; ph = rg.uniform(0, 6)
    rows = [[((i / n * 2 - 1) * (w * (.92 + .055 * q)) , -.50 - .065 * q - .006 * q * q - (.05 + .016 * q) * math.sin(i * 1.15 + ph + q * .16) - .10 * (1 - (i / n * 2 - 1) ** 2), 4.55 - (4.55 - end[i]) * q / 10) for i in range(n + 1)] for q in range(11)]; loft(k, rows, GC, thick=.03)


def body(k, kind, rg):
    """Legs, skirt plates, breast, shoulders."""
    for s in (-1, 1):
        x = s * .55; f = s * .10; limb(k, (x * .80, 0, 2.55), (x, .02, 1.40), [(0, .36), (.3, .39), (.75, .32), (1, .28)], GM, n=12, bevel=0, ridge=0); limb(k, (x * .84, .03, 2.35), (x, .05, 1.55), [(0, .36), (.1, .42), (.7, .37), (1, .33)], GD)
        limb(k, (x, .06, 1.24), (x + f * .3, -.02, .22), [(0, .26), (.06, .33), (.35, .36), (.8, .24), (.94, .24), (1, .32)], GD, ridge=.22); hull(k, [[(x + a * q, .22 + d, 1.38 + b * q) for a, b in ((0, .34), (.27, .08), (.20, -.20), (0, -.30), (-.20, -.20), (-.27, .08))] for d, q in ((0, 1), (.14, .92), (.30, .42), (.44, .02))], GE, .012)          # knee with a spike
        hull(k, [[(x + f * y + a * q, y, .02 + b * h) for a, b in ((-1, 0), (-.95, .55), (-.4, 1), (.4, 1), (.95, .55), (1, 0))] for y, q, h in ((-.34, .20, .34), (-.05, .26, .46), (.28, .27, .36), (.62, .20, .22), (.98, .03, .05))], GD, .016); [tube(k, [(x + f * y - q * 1.03, y, .05), (x + f * y - q * .45, y, h), (x + f * y + q * .45, y, h), (x + f * y + q * 1.03, y, .05)], .028, .028, GE, n=3, seg=5) for y, q, h in ((.14, .26, .44), (.38, .25, .35), (.62, .20, .26))]
        for j, (y0, z0, wd) in enumerate(((.46, 2.72, .36), (.30, 2.74, .34), (-.34, 2.72, .34))):          # hip plates, three rows each
            for i in range(3):
                px = s * ((.24 if j == 0 else .66 if j == 1 else .40) + .05 * i); yy = y0 + .055 * i * (1 if y0 > 0 else -1); t = s * (0 if j == 0 else 1) * (1 if y0 > 0 else -1); shell(k, [[(px + u * wd * (1 + .06 * i), yy + (.05 - abs(u) * .07) * (1 if y0 > 0 else -1) - abs(t) * u * s * (.16 if y0 > 0 else -.16), z0 - i * .25 - q * .17 - (.10 * (1 - abs(u)) if q == 2 else 0)) for u in (-1, -.5, 0, .5, 1)] for q in range(3)], GD if i % 2 else GE, .04)
    hull(k, [ring(.60, .42, 2.50, .05), ring(.68, .47, 2.66, .06), ring(.66, .45, 2.80, .05)], GE, .02); hull(k, [[(a * q, .50 + d, 2.66 + b * q) for a, b in ((0, .20), (.17, .06), (.12, -.16), (0, -.24), (-.12, -.16), (-.17, .06))] for d, q in ((0, 1), (.07, .8), (.10, .3))], GE, .01); glow(k, [(0, .62, 2.74), (0, .63, 2.56)], .030, 4)
    for i in range(3): hull(k, [ring(.62 + i * .035, .44 + i * .02, 2.78 + i * .17, .10), ring(.67 + i * .04, .48 + i * .025, 2.84 + i * .17, .14), ring(.63 + i * .04, .45 + i * .025, 2.98 + i * .17, .10)], GD, .016)          # bands over the belly
    hull(k, [ring(.70, .48, 3.22, .16), ring(.86, .58, 3.48, .30), ring(1.00, .64, 3.86, .30), ring(1.02, .60, 4.16, .18), ring(.80, .48, 4.42, .06), ring(.50, .36, 4.56, .02)], GD, .024)
    for s in (-1, 1):
        shell(k, [[(s * .06, .96, 3.98), (s * .42, .86, 4.10), (s * .80, .62, 4.14)], [(s * .05, .96, 3.72), (s * .46, .82, 3.74), (s * .90, .56, 3.84)], [(s * .04, .86, 3.44), (s * .34, .76, 3.40), (s * .70, .58, 3.50)]], GE, .05); glow(k, [(s * .05, .99, 3.60), (s * .22, .93, 3.84), (s * .52, .84, 3.93), (s * .74, .70, 4.02)], .024, 2.6, 3)          # second breast plate, violet light in the gap
        glow(k, [(s * .07, .82, 3.30), (s * .30, .74, 3.24), (s * .55, .58, 3.32)], .018, 1.8)
        for i in range(4): R = .62 - i * .055; z = 4.50 - i * .20; x0 = s * (.92 + i * .10); shell(k, [[(x0 + s * (q * .30 * (1 + .25 * (1 - abs(u)))), R * math.sin(u * 1.45) * (1 - .05 * q), z + .17 * math.cos(u * 1.45) - q * q * .12 - q * .05 - (1 - math.cos(u * 1.45)) * .30) for u in [j / 5 - 1 for j in range(11)]] for q in range(3)], GE if i == 0 else GD, .05)          # shoulders: four pointed shells
        for a, l in ((-.34, .34), (0, .62), (.34, .40)): limb(k, (s * 1.14, a, 4.60), (s * (1.30 + l * .35), a * 1.35, 4.62 + l), [(0, .115), (.25, .13), (1, .004)], GE, out=(0, 1, 0), n=5, bevel=.006)
    hull(k, [ring(.40, .36, 4.46, .06), ring(.44, .42, 4.62, .10), ring(.52, .52, 4.86, .16)], GD, .016, caps=False); [spike(k, (.50 * math.cos(a), .50 * math.sin(a), 4.80), (.62 * math.cos(a), .62 * math.sin(a), 5.08), .07, GE, 4) for a in [math.radians(-70 + i * 32) for i in range(11) if i not in (4, 5, 6)]]
    n = 12; end = [.95 + rg.random() * .7 for _ in range(n + 1)]; loft(k, [[((i / n * 2 - 1) * (.24 + .012 * q), .62 + .03 * math.sin(i * 1.3 + q * .3) + .012 * q, 2.52 - (2.52 - end[i]) * q / 7) for i in range(n + 1)] for q in range(8)], GC, thick=.025)          # torn cloth in front


def arm(k, s, E, W, hand=True):
    S_ = (s * 1.10, 0, 4.32); limb(k, S_, E, [(0, .27), (.5, .29), (1, .23)], GM, n=12, bevel=0, ridge=0); limb(k, S_, E, [(.30, .27), (.36, .33), (.78, .30), (.84, .26)], GD, (s, .3, 0)); e, w = Vector(E), Vector(W); o = (e - (Vector(S_) + w) / 2); o = o.normalized() if o.length > .05 else Vector((s, -.5, 0)).normalized()
    k.sphere(.29, tuple(e), GD, scale=(1, 1, 1)); limb(k, e + o * .08, e + o * .62, [(0, .30), (.25, .24), (.5, .12), (1, .004)], GE, (0, 0, 1), 8, .01); limb(k, E, W, [(.06, .20), (.14, .30), (.50, .28), (.82, .19), (.90, .19), (1, .27)], GD, tuple(o), ridge=.22); limb(k, E, W, [(.20, .31), (.24, .33), (.28, .31)], GE, tuple(o), ridge=.22); limb(k, E, W, [(.93, .25), (.97, .29), (1.01, .28)], GE, tuple(o), ridge=.2)
    for q in (.35, .55, .74): c = e.lerp(w, q); spike(k, c + o * .24, c + o * .48 + (e - w).normalized() * .12, .06, GE, 4)


def shield(k, c):
    """A tall shield with a black sun of light."""
    X, Y, Z = c; W = ((1.55, .0), (1.45, .52), (1.15, .74), (.5, .80), (-.3, .74), (-1.0, .52), (-1.55, .24), (-1.95, .03)); U = [i / 6 - 1 for i in range(13)]; f = lambda u, z, w, d=0: (X + u * w, Y + d + .26 * (1 - (u * w / .8) ** 2), Z + z + (.24 * (1 - abs(u)) if z > 1.4 else 0))
    shell(k, [[f(u, z, max(.03, w)) for u in U] for z, w in W], GD, .09, .02); [tube(k, [f(s, z, max(.03, w), .02) for z, w in W], .055, .045, GE, n=2, seg=6) for s in (-1, 1)]; hull(k, [[(X + a * q, Y + .28 + d, Z + .15 + b * q) for a, b in ((0, .30), (.16, .0), (0, -.30), (-.16, .0))] for d, q in ((0, 1), (.16, .7), (.42, .02))], GE, .01)
    glow(k, [(X + .36 * math.cos(a), Y + .33 - .10 * math.cos(a) ** 2, Z + .15 + .36 * math.sin(a)) for a in [TAU * i / 24 for i in range(25)]], .026, 3, 1)
    for i in range(8): a = TAU * i / 8 + .39; glow(k, [(X + r * math.cos(a), Y + .325 - .55 * (r * math.cos(a)) ** 2, Z + .15 + r * math.sin(a)) for r in (.44, .56, .68)], .024, 2.5, 1)


def knight(k, kind, big=False):
    """0 = both hands on a long sword that stands in front of him, 1 = spear and shield, 2 = sword up, open claw."""
    rg = random.Random(kind + 3); body(k, kind, rg); cape(k, rg, 1.12, .30)
    if kind == 0:
        c = Vector((0, 1.02, 3.62)); sword(k, c, (0, -.02, -1), 2.95, .22)
        for s, dz in ((1, .20), (-1, -.20)): arm(k, s, (s * 1.50, .28, 3.45), (s * .30, .86, 3.62 + dz)); fist(k, c + Vector((0, 0, dz)), (0, 0, 1), (s * .8, -.35, 0), .125)
    elif kind == 1:
        arm(k, 1, (1.62, .02, 3.42), (1.60, .62, 3.10 + .25)); fist(k, (1.60, .84, 3.42), (0, 0, 1), (.7, -.6, 0), .125); k.cyl(.060, 8.0, (1.60, .84, 4.0), GM, sides=8, bevel=0)
        hull(k, [[(1.60 + a * q, .84 + b, 7.9 + z) for a, b in ((1, 0), (.25, .05), (-.25, .05), (-1, 0), (-.25, -.05), (.25, -.05))] for z, q in ((0, .07), (.25, .22), (.45, .15), (.6, .17), (1.45, .01))], GE, .006); [tube(k, [(1.60, .84, 8.0), (1.60 + s * .30, .84, 8.02), (1.60 + s * .38, .84, 8.34)], .05, .006, GE, n=3, seg=5) for s in (-1, 1)]; [k.torus(.075, .022, (1.60, .84, z), GE, seg=10, ring=5) for z in (7.5, 7.6, 7.7, 2.2, 1.0)]
        end = [1.0 + rg.random() * .8 for _ in range(7)]; loft(k, [[(1.64 + q * end[i] / 7, .84 + .09 * math.sin(q * .9 + i * .2), 7.45 - i * .13 - q * .035) for i in range(7)] for q in range(9)], GC, thick=.02); arm(k, -1, (-1.62, .10, 3.40), (-1.22, .70, 3.15)); shield(k, (-1.16, .86, 3.05))
    else:
        arm(k, 1, (1.66, .25, 3.55), (1.28, .98, 3.92)); fist(k, (1.22, 1.16, 4.02), (-.05, .12, 1), (.8, -.3, 0), .125); sword(k, (1.22, 1.16, 4.02), (.10, .10, 1), 3.1, .20); arm(k, -1, (-1.66, -.05, 3.42), (-1.62, .22, 2.66)); claw(k, (-1.62, .25, 2.52), -1)
    k.off = (0, .02, 5.22); helmet(k, kind, big); k.off = (0, 0, 0)


def materials(W, times):
    """Black steel with scratches, violet fire low on the body, a thin edge of violet light; torn cloth; mail."""
    S = P.S
    def fire(m, rim, low_, side=3.4):
        nt = m.node_tree; k = W.K(m, nt, nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]); T = k.n("Value").outputs[0]; times.append(T); lw = k.n("LayerWeight"); lw.inputs[0].default_value = .5; s = k.n("SeparateXYZ"); k.L(k.co, s.inputs[0]); cb = k.n("CombineXYZ"); k.L(s.outputs[0], cb.inputs[0]); k.L(s.outputs[1], cb.inputs[1]); k.L(k.f("SUBTRACT", k.f("MULTIPLY", s.outputs[2], .5), T), cb.inputs[2]); q = k.n("TexNoise"); q.inputs["Scale"].default_value = 1.7; q.inputs["Detail"].default_value = 6; k.L(cb.outputs[0], q.inputs["Vector"])
        e = k.f("ADD", k.f("MULTIPLY", k.f("POWER", lw.outputs["Facing"], side), rim), k.f("MULTIPLY", k.f("MULTIPLY", k.step(q.outputs[0], .50, .74), k.step(s.outputs[2], 2.4, -.2)), low_)); k.b.inputs["Emission Color"].default_value = S.hexcol(cast.tint("#7226ff")); k.L(e, k.b.inputs["Emission Strength"]); m.name = "ghost " + m.name; return m
    P.RICH.update({GD: lambda: fire(W.steel(cast.tint("#06050a"), cast.tint("#1c1928"), .30, .55, 0, cast.tint("#020103")), .55, 1.5), GE: lambda: fire(W.steel(cast.tint("#1b1728"), cast.tint("#6d6690"), .24, .8, .4, cast.tint("#07050c")), .7, .8), GC: lambda: fire(W.weave(cast.tint("#05030c"), cast.tint("#1c0f38"), cast.tint("#04030a")), .45, 1.1), GM: lambda: fire(W.mail(cast.tint("#040307"), cast.tint("#2b2738")), .3, .9)})


# ------------------------------------------------------------------------------------------------ Nox's glove
FING = ((.285, 1.0), (.095, 1.10), (-.095, 1.03), (-.275, .84)); SEG = (.25, .19, .17); BASE = -1.13; THUMB = (.33, -.86)
def _turn(ax, ay): return Matrix.Rotation(ay, 4, "Y") @ Matrix.Rotation(ax, 4, "X") if False else Matrix.Rotation(ax, 4, "X") @ Matrix.Rotation(ay, 4, "Y")


class Glove:
    """A hand with real fingers (a black glove, or what the character card says) on the end of the hero's arm (hangs on `bend_b`). Fingers look down (-z), the thumb to the front (+y), the palm to his body. set(curl (4 numbers 0 open .. 1 fist), spread, thumb)."""
    def __init__(self, parent, s, look=None):
        import nox as N
        self.s = s; self.parent = parent; L, SI, ST_ = look or (N.COAT, N.SILV, N.STEEL); light_ = cast.tint(N.GLOW); bare = L in (SI, ST_)
        def made(nm, fn): k = G.Gear(nm); fn(k); me = G._merged(k.root); o = bpy.data.objects.new(nm, me); bpy.context.scene.collection.objects.link(o); return o
        def palm(k):
            soft(k, [(-.52, .36, .40, 0), (-.60, .42, .46, 0), (-.68, .38, .43, 0), (-.76, .27, .34, 0)], L, .5, .85); bare or tube(k, ell(.43, .47, -.56, 0, 360, 26, 0, .85), .035, .035, SI, n=1); bare or tube(k, ell(.285, .355, -.755, 0, 360, 24, 0, .85), .026, .026, SI, n=1)
            soft(k, [(-.70, .20, .29, .01), (-.78, .215, .33, .01), (-.92, .235, .39, .01), (-1.04, .225, .405, .0), (-1.13, .185, .395, 0), (-1.19, .11, .35, 0)], L, .5, .84); k.sphere(.17, (-s * .10, .25, -.86), L, scale=(1.0, 1.1, 1.35))
            if bare: return
            hull(k, [[(s * (x + .012), y * q, -.93 + z * q) for y, z in ((0, .19), (.20, .12), (.26, -.06), (.12, -.15), (-.12, -.15), (-.26, -.06), (-.20, .12))] for x, q in ((.20, 1), (.262, .94), (.275, .80))], ST_, .012)          # steel plate on the back of the hand with the black sun
            tube(k, [(s * .293, .085 * math.cos(a), -.92 + .085 * math.sin(a)) for a in [TAU * i / 18 for i in range(19)]], .012, .012, light_, n=1, seg=6, emit=3.0); [tube(k, [(s * .293, .105 * math.cos(a), -.92 + .105 * math.sin(a)), (s * .290, .145 * math.cos(a), -.92 + .145 * math.sin(a))], .010, .003, light_, n=1, seg=5, emit=3.0) for a in [TAU * i / 8 for i in range(8)]]
            for y, l in FING: k.sphere(.108, (s * .155, y, -1.115), ST_, scale=(.72, .92, .92)); spike(k, (s * .20, y, -1.11), (s * .32, y, -1.15), .05, SI, 5); tube(k, [(s * .225, y * .92, -1.06), (s * .245, y * .8, -.98), (s * .24, y * .6, -.90)], .012, .012, SI, n=3, seg=5)
        def part(j, r, ln, silver):
            def fn(k):
                q = r * (1 - .07 * j); soft(k, [(.055, q * .5, q * .5, 0), (.03, q * .86, q * .86, 0), (-.02, q, q, 0), (-ln * .5, q * .93, q * .93, 0), (-ln * .86, q * .97, q * .97, 0)] + ([(-ln - .01, q * .8, q * .8, 0), (-ln - .03, q * .4, q * .4, 0)] if j < 2 else [(-ln * 1.0, q * .84, q * .84, 0), (-ln * 1.12, q * .56, q * .56, 0), (-ln * 1.18, q * .2, q * .2, 0)]), L, .5, .95)
                tube(k, [(s * q * .99, 0, .01), (s * q * .96, 0, -ln * .5), (s * q * .98, 0, -ln * .9)], .011, .011, "#050409" if not bare else L, n=2, seg=5); [tube(k, [(q * 1.0 * math.cos(a), q * 1.0 * math.sin(a), -.005 - c * .035) for a in [math.pi * (1 if s > 0 else 0) + math.radians(-70 + 20 * i) for i in range(8)]], .008, .008, "#050409" if not bare else L, n=1, seg=4) for c in range(2)]
                if silver and not bare: [k.torus(q * 1.04, w, (0, 0, -ln * .55 + d), SI, seg=24, ring=8) for w, d in ((.030, 0), (.016, .045), (.016, -.045))]; k.sphere(.040, (s * q * 1.14, 0, -ln * .55), light_, scale=(.6, 1, 1), emit=3)
            return fn
        self.palm = made("glove", palm); self.palm.parent = parent; self.f = []
        for i, (y, l) in enumerate(FING + ((0, 0),)):
            chain_, up = [], self.palm
            for j in range(3 if i < 4 else 2): ln = SEG[j] * l if i < 4 else (.25, .22)[j]; o = made("glove%d%d" % (i, j), part(j if i < 4 else j + 1, .093 if i < 3 else .084 if i == 3 else .108, ln, (i, j) == (1, 0))); o.parent = up; o.location = ((s * .02, y, BASE) if i < 4 else (-s * .10, THUMB[0], THUMB[1])) if j == 0 else (0, 0, -pl); pl = ln; chain_.append((o, ln)); up = o
            self.f.append(chain_)
        self.set((.3,) * 4, .2, .4)

    def set(self, curl, spread=.3, thumb=.4):
        s = self.s
        for i, c in enumerate(curl):
            for j, (o, _) in enumerate(self.f[i]): o.rotation_euler = (((.20, .06, -.07, -.22)[i] * spread if j == 0 else 0), s * c * (1.35, 1.65, 1.1)[j], 0)
        for j, (o, _) in enumerate(self.f[4]): o.rotation_euler = ((.95 - .55 * thumb if j == 0 else -.15 - .5 * thumb), s * ((.25 + .75 * thumb) if j == 0 else .35 * thumb), 0)

    def tips(self, M):
        """Where the fingertips, the thumb and the palm are; M = the place of `parent` in the world."""
        out = []
        for ch in self.f:
            Q = M.copy()
            for o, ln in ch: Q = Q @ Matrix.Translation(o.location) @ o.rotation_euler.to_matrix().to_4x4()
            out.append(Q @ Vector((0, 0, -ch[-1][1])))
        return out, M @ Vector((-self.s * .30, 0, -1.0))
