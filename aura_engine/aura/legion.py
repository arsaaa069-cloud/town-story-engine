"""People who stand in groups: the living knights, their fathers (shadows) and the townspeople. Every pose is one mesh, shared by all copies."""
import math, random
import bpy
import gearlib as G
import people as P
import sets as S
from people import ell, loft, soft, tube
from graveyard import SHADE, SMOKE, EYE, TACHE
from power import Mat, obj
STEEL2, PLUME, KGOLD = "#8c97ad", "#c2202c", "#e2b04a"
P.RICH.update({STEEL2: lambda: P.iron("#5d6880", "#b9c4d8", .3), KGOLD: lambda: P.iron("#a87824", "#f0cf7a", .25)})
MOVES = dict(stand=((1.42, 0, 3.75), (1.62, .10, 3.0), (1.56, .22, 2.15)), sword=((1.42, 0, 3.75), (1.60, .35, 3.0), (1.05, 1.0, 2.75)), salute=((1.42, 0, 3.75), (2.05, .35, 4.05), (.95, .72, 4.75)), knee=((1.42, 0, 3.75), (1.5, .55, 3.1), (.75, 1.05, 2.45)), up=((1.42, 0, 3.85), (1.75, .1, 4.8), (1.55, .2, 5.75)), point=((1.42, 0, 3.8), (1.45, .9, 3.75), (1.25, 1.9, 3.8)), belly=((1.42, 0, 3.75), (1.65, .3, 2.9), (.65, .75, 2.7)), hip=((1.42, 0, 3.75), (2.0, -.1, 3.0), (1.3, .1, 2.35)))


def limbs(k, right, left, sleeve, hand, r=.45):
    for s, m in ((1, right), (-1, left)): p = [(s * x, y, z) for x, y, z in MOVES[m]]; tube(k, p, r, r * .92, sleeve, .6, n=4, seg=12); k.sphere(r * .92, p[-1], hand)


def legs(k, col, boot, kneel):
    if not kneel:
        for s in (-1, 1): soft(k, [(2.05, .44, .46, 0), (.7, .45, .47, 0)], col, p=.78, cx=s * .5); soft(k, [(.85, .48, .5, 0), (.3, .48, .54, .03), (.02, .5, .74, .15)], boot, p=.78, cx=s * .5)
    else: tube(k, [(.52, 0, 2.05), (.55, .75, 2.0), (.55, 1.15, 1.75)], .46, .46, col, .6, n=3, seg=12); tube(k, [(.55, 1.15, 1.8), (.55, 1.12, 1.3), (.55, 1.15, 1.08)], .46, .5, boot, .6, n=2, seg=12); tube(k, [(-.52, 0, 2.05), (-.52, .1, 1.6), (-.52, .05, 1.42)], .46, .46, col, .6, n=2, seg=12); tube(k, [(-.52, .1, 1.44), (-.52, -.7, 1.38), (-.52, -1.2, 1.34)], .45, .42, boot, .6, n=2, seg=12)


def knight(k, ghost, right, left, tache=True, kneel=False, skin="#e6b893"):
    a, b, pl = (SHADE, SMOKE, SMOKE) if ghost else (STEEL2, KGOLD, PLUME); legs(k, a, a, kneel)
    soft(k, [(4.05, .5, .4, 0), (3.9, .94, .54, 0), (3.3, 1.0, .64, .02), (2.6, .90, .58, 0), (2.0, .98, .58, 0)], a, p=.75); k.poly([(-.62, .75), (.62, .75), (.5, -.2), (0, -.6), (-.5, -.2)], .08, .60, pl if not ghost else SMOKE, bevel=.03, z0=3.0); soft(k, [(2.38, .96, .62, 0), (2.2, .96, .62, 0)], b, p=.75)
    loft(k, [[(x * (.95 + .10 * q), -.58 - .12 * q + .07 * math.sin(x * 8 + q * .5), 3.95 - q * (.5 if not kneel else .42)) for x in [i / 9 - 1 for i in range(19)]] for q in range(6)], pl, thick=.05)
    for s in (-1, 1): k.sphere(.60, (s * 1.42, 0, 3.92), a, scale=(1, .95, .62)); k.torus(.56, .045, (s * 1.42, 0, 3.84), b)
    limbs(k, right, left, a, b); y, z = (.26, 4.42) if kneel else (0, 4.62); k.off = (0, y, z)
    soft(k, [(-.62, .50, .50, 0), (-.4, .62, .60, 0), (.3, .66, .63, 0), (.5, .60, .58, 0)], "#07060c" if ghost else skin, p=.8)
    loft(k, [ell(rx, ry, z_, 90 + op, 450 - op, 30, -.02, .85) for z_, rx, ry, op in ((-.55, .68, .68, 48), (-.1, .74, .74, 44), (.30, .76, .76, 40))], a, thick=.10); soft(k, [(.28, .80, .80, 0), (.42, .82, .82, 0), (.72, .66, .68, 0), (.98, .36, .40, 0), (1.06, .1, .1, 0)], a, p=.9); tube(k, ell(.83, .83, .34, 0, 360, 24, 0, .9), .055, .055, b, n=1)
    for i in range(6): tube(k, [(0, .42 - i * .17, .92 - abs(i - 2) * .02), (0, .30 - i * .22, 1.34 - i * .03), (0, -.05 - i * .24, 1.42 - i * .10)], .12, .02, pl, n=3)
    for s in (-1, 1):
        if ghost: k.sphere(.125, (s * .25, .57, .06), EYE, scale=(.9, .45, 1.15), emit=4.5)
        else: k.sphere(.075, (s * .24, .60, .04), "#17141c", scale=(1, .4, 1.3), rough=.2); k.box((.24, .04, .05), (s * .25, .62, .22), "#5a3d28", rot=(0, s * (14 if kneel else -6), 0), bevel=0)
        if tache: tube(k, [(0, .66, -.24), (s * .22, .70, -.20), (s * .42, .64, -.30), (s * .54, .58, -.16)], .12, .015, TACHE if ghost else "#6a4a30", .7, n=3, emit=.35 if ghost else 0)
    if not tache and not ghost: k.box((.22, .03, .04), (0, .62, -.26), "#7a3a34", bevel=0)
    k.off = (0, 0, 0)


def blade(k, ghost=False):
    """A sword, point up, its hand at the origin."""
    c = SMOKE if ghost else "#c8d2e4"; k.cyl(.07, .8, (0, 0, -.05), "#3a2418" if not ghost else SHADE, sides=8, bevel=0); k.box((.95, .16, .14), (0, 0, .38), KGOLD if not ghost else SHADE, bevel=.03); k.sphere(.12, (0, 0, -.48), KGOLD if not ghost else SHADE); k.box((.26, .07, 3.0), (0, 0, 1.95), c, rough=.18, bevel=.03); k.cyl(.18, .45, (0, 0, 3.65), c, r2=0, sides=4, rough=.18, bevel=0)


SK = ("#f0c8a6", "#d9a47c", "#a9724c", "#7d5236", "#f5d6bd"); TU = ("#3f7f6e", "#b0563c", "#5c5fa8", "#c79a3a", "#7d4a7a", "#4f7fa8", "#8d8f45", "#a84a5c", "#d8d0c2", "#59708a"); HA = ("#2a1d18", "#6a4326", "#c79a55", "#8a3d1f", "#dcd6cf", "#15131a")


def citizen(k, i, right, left, mouth):
    rg = random.Random(i); skin, tunic, hair, dark = SK[i % 5], TU[i % 10], HA[(i * 5 + 1) % 6], ("#3b2f2b", "#2c3242", "#4a3a2c")[i % 3]; girl = i % 2
    if girl: loft(k, [ell(rx, ry, z, 0, 360, 24, 0, .8) for z, rx, ry in ((2.4, .92, .56), (1.4, 1.15, .82), (.35, 1.4, 1.05))], tunic, thick=.06); legs(k, dark, dark, False)
    else: legs(k, dark, "#2a1c14", False); soft(k, [(2.3, .98, .6, 0), (1.75, 1.06, .68, 0)], tunic, p=.78)
    soft(k, [(4.05, .5, .4, 0), (3.9, .94, .52, 0), (2.7, .92, .54, 0), (2.0, .95, .56, 0)], tunic, p=.78); soft(k, [(2.55, .97, .59, 0), (2.38, .97, .59, 0)], "#2a1c14", p=.78); limbs(k, right, left, tunic, skin, .42); k.off = (0, 0, 4.62)
    soft(k, [(-.62, .48, .48, 0), (-.4, .60, .58, 0), (.3, .62, .60, 0), (.55, .5, .5, 0)], skin, p=.82)
    for s in (-1, 1): k.sphere(.075, (s * .23, .575, .06), "#17141c", scale=(1, .4, 1.4), rough=.2)
    if mouth == "open": k.sphere(.16, (0, .55, -.25), "#5a1a22", scale=(1.25, .3, .85)); k.box((.26, .04, .07), (0, .60, -.18), "#ffffff", bevel=.01)
    else: k.box((.22, .03, .04), (0, .60, -.24), "#6a2c2c", bevel=0)
    q = i % 5
    if q in (0, 3): k.sphere(.70, (0, -.06, .24), hair, scale=(1, 1, .86), rough=.6); [tube(k, [(x, .35, .72), (x * 1.2, .68, .50), (x * 1.4, .64, .26)], .18, .03, hair, .6, n=2) for x in (-.4, -.15, .12, .38)]
    if q in (1, 4): k.sphere(.70, (0, -.06, .24), hair, scale=(1, 1, .9), rough=.6); [tube(k, [(s * .55, .1, .4), (s * .74, .1, -.2), (s * .72, .16, -.95)], .24, .10, hair, .6, n=3) for s in (-1, 1)]
    if q == 2: soft(k, [(.22, .72, .72, 0), (.6, .70, .70, -.04), (.95, .45, .5, -.2), (1.05, .2, .25, -.3)], TU[(i + 3) % 10], p=.9); k.torus(.70, .08, (0, 0, .28), TU[(i + 3) % 10])
    k.off = (0, 0, 0)


def merged(name, fn, *a, **k): g = G.Gear(name); fn(g, *a, **k); return G._merged(g.root)


class Shadows:
    """The forty. n = how many are out of the ground (4.5 = four, and half of the fifth)."""
    def __init__(self, places, rng, size=.95):
        kinds = [merged("shade%d" % i, knight, True, r, l, t) for i, (r, l, t) in enumerate((("stand", "stand", True), ("salute", "stand", True), ("knee", "knee", False), ("sword", "stand", False), ("stand", "hip", True)))]; sw = merged("shadesword", blade, True)
        m = Mat("darkpool", "#8a3cff", "#e4d6ff"); x, y, z, *_ = m.xyz(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", y, y))); n = m.noise(x, y, 0.0, 1.8, 3); a = m.f("MULTIPLY", m.f("SUBTRACT", 1, r, True), m.f("ADD", n, .35)); mt = m.done(m.f("MULTIPLY", a, 1.5), m.step(r, .55, .1), 1.7); self.o = []
        for i, (px, py, yaw) in enumerate(places):
            q = 0 if i == 0 else rng.choice((0, 0, 1, 2, 3, 3, 4)); o = S._link(bpy.data.objects.new("shade", kinds[q])); o.scale = (size * rng.uniform(.96, 1.05),) * 3; o.visible_shadow = False; s = None
            if q in (2, 3): s = S._link(bpy.data.objects.new("shadesword", sw)); s.parent = o; s.location = (.75, 1.1, 2.6) if q == 2 else (1.05, 1.05, 2.75); s.rotation_euler = (math.pi if q == 2 else -.25, 0, 0)
            d = obj("darkpool", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], mt, False); d.location = (px, py, .10 + .002 * i); self.o.append((o, s, d, px, py, yaw, rng.uniform(0, 6.3)))

    def set(self, n, t, z0=0.0, move=(0, 0)):
        for i, (o, s, d, x, y, yaw, ph) in enumerate(self.o):
            u = max(0, min(1, n - i)); e = 1 - (1 - u) ** 3; hid = u <= .01; o.hide_render = d.hide_render = hid; o.location = (x + move[0], y + move[1], z0 - 5.6 * (1 - e) + .06 * math.sin(t * 1.6 + ph)); o.rotation_euler = (0, 0, math.radians(yaw) + .05 * math.sin(t * .9 + ph)); q = 2.3 * min(1, u * 3) * (1.25 - .35 * e); d.scale = (q, q, 1); d.location = (x + move[0], y + move[1], z0 + .10 + .002 * i)
            if s: s.hide_render = hid
