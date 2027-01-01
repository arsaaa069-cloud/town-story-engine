"""The wardrobe (runs inside Blender): builds what a character card says. Coordinates in studs from the middle of each body part:
x = the person's right, +y = front, z = up. Torso 2 x 1 x 2, arms and legs 1 x 1 x 2, head about 1.2 wide (its front at y .6).
Something no card word can say: characters/<name>_extra.py with  def head(k, c)  torso(k, c)  arm(k, c, side)  leg(k, c, side);  k = the shapes, c = this person's colours."""
import importlib.util, json, math, os, random
import bpy
import numpy as np
import people as P
import friends
import sets as S
from people import ell, loft, soft, tube
from gearlib import gear
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); CARDS = {}; cos, sin, rad = math.cos, math.sin, math.radians


def mix(a, b, t): a, b = [[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (a, b)]; return "#%02x%02x%02x" % tuple(int(p + (q - p) * t) for p, q in zip(a, b))
def dark(c, t=.45): return mix(c, "#000000", t)
def pale(c, t=.3): return mix(c, "#ffffff", t)


def fabric(c, rough=.85, spots=.16, grain=34, depth=.10, folds=.30, sheen=0.0, coat=0.0):
    """Woven cloth or leather: quiet colour, fine grain, soft long folds."""
    m, nt, b, N, L = P._nodes("fabric"); co = N("ShaderNodeTexCoord").outputs["Object"]; L(P._tint(nt, P._noise(nt, co, 1.1, 4), dark(c, spots), pale(c, .05), .25, .75), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; b.inputs["Sheen Weight"].default_value = sheen; b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = .25
    u = N("ShaderNodeBump"); u.inputs["Strength"].default_value = folds; u.inputs["Distance"].default_value = .25; L(P._noise(nt, co, 1.7, 2, (1, 1, .30)), u.inputs["Height"]); v = N("ShaderNodeBump"); v.inputs["Strength"].default_value = depth; v.inputs["Distance"].default_value = .03; L(P._noise(nt, co, grain, 2), v.inputs["Height"]); L(u.outputs[0], v.inputs["Normal"]); L(v.outputs[0], b.inputs["Normal"]); return m


def stuff(kind, c):
    """A material: what it is made of + its colour."""
    if kind == "leather": return fabric(c, .42, .30, 14, .22, .18, coat=.35)
    if kind == "shiny": return fabric(c, .36, .18, 40, .05, .45, sheen=.3, coat=.35)
    if kind == "rubber": return P.rubber(c, dark(c, .25))
    if kind == "knit": return friends.knit(c, dark(c, .4), 20)
    if kind == "iron": return P.iron(dark(c, .30), pale(c, .22), .30)
    if kind == "gold": return P.iron(dark(c, .25), pale(c, .35), .20)
    if kind == "bone": return bone(c)
    if kind == "fur": return fabric(c, .95, .25, 22, .35, .1, sheen=.8)
    return fabric(c, sheen=.15)


def bone(c): m = P.iron(dark(c, .30), pale(c, .12), .46); m.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0; return m


class Cols:
    """Names of this person's materials: c.main, c.trim, c.inside ... each can be used as a colour in k.sphere, tube, soft, loft."""
    def __init__(self, d):
        n = d["name"]; t, a, l = d["top"], d["arms"], d["legs"]; self.d, self.glow, self.light = d, d["aura"]["color"], d["aura"]["light"]; self.hair = (d["hair"] or {}).get("color") or "#241a1e"
        hard = {"iron", "bone", "gold"}; M = t["material"]
        def put(slot, kind, col): key = "%s:%s" % (n, slot); P.RICH[key] = lambda: stuff(kind, col); setattr(self, slot, key)
        put("main", M, t["color"]); put("under", "cloth" if M in hard else M, dark(t["color"], .35) if M not in hard else t["shirt"]); put("inside", "shiny", t["inside"]); put("trim", t.get("trim_material") or ("gold" if t["type"] in ("armour", "robe", "suit") else "iron"), t["trim"]); put("shirt", "cloth", t["shirt"]); put("skin", "cloth", d["skin"])
        m = P.RICH[self.skin] = lambda: skin(d["skin"])
        put("glove", dict(iron="iron", claws="bone", wool="knit", bandages="cloth").get(a["gloves"], "leather"), a["gloves_color"]); put("legs", "iron" if l["type"] == "armour" and M not in hard else M if l["type"] == "armour" else "cloth", l["color"]); put("boot", dict(iron="iron", sneakers="shiny").get(l["boots"], "leather"), l["boots_color"]); put("sole", "rubber", dark(l["boots_color"], .5))
        put("black", "leather", "#0b0b10"); put("steel", "iron", "#6b7488"); put("horn", "bone", "#8d8478"); put("hairy", "shiny", self.hair)
        for e in d["extras"]: w, _, col = e.partition(":"); put(w, dict(scarf="knit", cape="cloth", torn_cape="cloth", fur_collar="fur", shoulder_plate=M if M in hard else "iron", shoulder_plates=M if M in hard else "iron", spikes="bone", belt="leather", strap="leather", chains="iron", sword_back="iron", staff_back="bone", wings="bone", bandages="cloth", long_tails="cloth").get(w, "cloth"), col or dict(scarf="#b3202c", cape=t["inside"], torn_cape=t["inside"], fur_collar="#d9d2c6", shoulder_plate=t["trim"], shoulder_plates=t["color"], spikes="#8d8478", chains="#6b7488", sword_back="#8d98ad", staff_back="#6d5a44", wings="#1a1a22", bandages="#e6dcc8", long_tails=t["color"]).get(w, "#17140f"))


def skin(c): return fabric(c, .55, .04, 60, .02, .0)


def ring(k, rx, ry, z, r, col, cy=0.0, p=.8, emit=0.0): tube(k, ell(rx, ry, z, 0, 360, 30, cy, p), r, r, col, n=1, emit=emit)
def spike(k, a, b, r, col): tube(k, [a, tuple((x + y) / 2 for x, y in zip(a, b)), b], r, .008, col, n=4, seg=8)


# ---------------------------------------------------------------- head
def head(k, c, d):
    W, cov = d["head"], {"hood", "helmet"} & set(d["head"])
    if "hood" in W:
        rows = [ell(rx, ry, z, 90 + op, 450 - op, 36, cy, .72) for z, rx, ry, op, cy in ((-.84, .84, .76, 60, -.06), (-.6, .95, .88, 56, -.04), (-.2, 1.0, .94, 52, -.03), (.2, .99, .95, 50, -.03), (.5, .90, .92, 47, -.05), (.72, .72, .82, 40, -.1), (.9, .48, .62, 28, -.22), (1.06, .27, .36, 14, -.42), (1.17, .06, .08, 2, -.62))]
        loft(k, rows, c.main, .22, thick=.09); rim = [r[0] for r in rows[:-1]] + [r[-1] for r in rows[:-1]][::-1]; tube(k, [(x, y + .02, z) for x, y, z in rim], .055, .055, c.trim, n=3)
        if d["face"]["eyes"] != "light":
            k.sphere(.63, (0, -.02, .2), c.hairy, scale=(1.0, .95, .84), rough=.45)
            for x, l, dx, r in ((-.5, .66, -.1, .13), (-.36, .52, .05, .15), (-.2, .62, -.07, .15), (-.04, .46, .05, .15), (.12, .58, -.05, .15), (.27, .44, .07, .15), (.41, .58, .03, .14), (.53, .68, .09, .12)): tube(k, [(x * .75, .28, .72), (x, .56, .62), (x + dx * .6, .68, .62 - l * .55), (x + dx, .655, .62 - l)], r, .012, c.hairy, .42, .55)
    if "helmet" in W:
        loft(k, [ell(rx, ry, z, 90 + op, 450 - op, 34) for z, rx, ry, op in ((-.86, .84, .8, 36), (-.5, .87, .85, 40), (0, .88, .88, 41), (.35, .86, .88, 38), (.55, .78, .82, 24), (.74, .56, .62, 8), (.86, .2, .28, 1))], c.main, thick=.12)
        tube(k, [(-.86, .42, .34), (-.55, .78, .5), (0, .93, .38), (.55, .78, .5), (.86, .42, .34)], .12, .12, c.trim); tube(k, [(0, .92, .4), (0, .8, .72), (0, .35, .95), (0, -.3, .92), (0, -.75, .5)], .085, .05, c.trim); k.poly([(0, .56), (.1, .38), (0, .18), (-.1, .38)], .07, 1.03, c.glow, .3, emit=2.2)
        for s in (-1, 1): k.poly([(s * .92, .3), (s * .6, .34), (s * .52, -.42), (s * .7, -1.02), (s * .9, -.7)][::s], .1, .62, c.main, bevel=.03); [k.sphere(.045, (-s * .76, .745, z), c.trim) for z in (.12, -.18, -.48)]
    o = .10 if cov else 0
    for s in (-1, 1):
        if "horns" in W:
            tube(k, [(s * (.62 + o), -.05, .42), (s * (1.16 + o), -.02, .52), (s * (1.60 + o), .08, .96), (s * (1.66 + o), .22, 1.6), (s * (1.36 + o), .42, 2.2)], .27, .02, c.horn, .45, seg=14, n=8); [k.torus(r, .04, (s * (x + o), y, z), c.trim, rot=(0, s * (78 - i * 26), 0)) for i, (x, y, z, r) in enumerate(((.86, -.04, .45, .275), (1.20, -.01, .55, .25)))]
        if "small_horns" in W: tube(k, [(s * .34, .42, .66), (s * .44, .56, .98), (s * .40, .60, 1.32)], .13, .01, c.horn, .4, seg=10, n=6)
        if "ram_horns" in W: tube(k, [(s * (.55 + o), .05, .55), (s * (.95 + o), -.25, .72), (s * (1.30 + o), -.35, .30), (s * (1.28 + o), .05, -.22), (s * (1.10 + o), .48, -.18), (s * (1.18 + o), .62, .18)], .27, .03, c.horn, .5, seg=12, n=8)
        if "antlers" in W:
            A = [(s * .42, -.05, .70), (s * .78, -.14, 1.22), (s * 1.28, -.10, 1.66), (s * 1.50, .02, 2.28), (s * 1.34, .18, 2.92)]; tube(k, A, .15, .03, c.horn, .5, seg=10, n=6)
            for a, b, e, r in ((A[1], (s * .72, .24, 1.66), (s * .56, .44, 2.04), .10), (A[2], (s * 1.72, .10, 1.82), (s * 2.10, .22, 2.16), .10), (A[2], (s * 1.06, .16, 2.10), (s * .92, .28, 2.56), .09), (A[3], (s * 1.86, .10, 2.52), (s * 2.08, .18, 2.92), .08)): tube(k, [a, b, e], r, .012, c.horn, .5, seg=8, n=5)
        if "headphones" in W:
            k.cyl(.35, .22, (s * .95, -.02, .04), c.trim, rot=(0, 90, 0), rough=.25, bevel=.06); k.cyl(.30, .12, (s * .82, -.02, .04), c.black, rot=(0, 90, 0), rough=.7); [tube(k, [(s * 1.07, -.02 + .22 * cos(rad(a)), .04 + .22 * sin(rad(a))), (s * 1.07, -.02 + .22 * cos(rad(a + 30)), .04 + .22 * sin(rad(a + 30)))], .026, .026, c.glow, n=1, emit=2.4) for a in range(0, 360, 30)]
    if "headphones" in W: tube(k, [(cos(rad(a)) * .95, -.02, .08 + sin(rad(a)) * 1.0) for a in range(0, 181, 18)], .085, .085, c.trim, .3, n=2)
    for w, hi, lo in (("crown", .74, .48), ("circlet", .20, .12)):
        if w in W:
            r = (.90, .93) if cov else (.76, .78); z = .46 if w == "crown" else .32; loft(k, [ell(r[0], r[1], q, 0, 360, 48, 0, .85) for q in (z, z + (.26 if w == "crown" else .09))], c.trim, thick=.09)
            for i in range(10):
                a = rad(90 + i * 36); x, y = cos(a) * r[0], sin(a) * r[1]; h = hi if i % 2 == 0 else lo; tube(k, [(x, y, z + .2), (x * 1.07, y * 1.07, z + .2 + h * .5), (x * 1.13, y * 1.13, z + .2 + h)], .13 if w == "crown" else .05, .012, c.trim, n=3, flat=.6)
                if i == 0 or (w == "crown" and i % 2 == 0): k.sphere(.085, (x * 1.06, y * 1.06, z + .13), c.glow, emit=1.8)
    if "halo" in W: tube(k, [(.80 * cos(rad(a)), -.55, .55 + .80 * sin(rad(a))) for a in range(0, 361, 10)], .045, .045, c.glow, n=1, emit=3.0); [spike(k, (.86 * cos(rad(a)), -.55, .55 + .86 * sin(rad(a))), (1.22 * cos(rad(a)), -.55, .55 + 1.22 * sin(rad(a))), .05, c.trim) for a in range(0, 360, 30)]
    if "half_mask" in W: loft(k, [ell(.67, .69, z, 90 - a, 90 + a, 24, 0, .7) for z, a in ((-.10, 84), (-.25, 88), (-.45, 86), (-.62, 74))], c.main if not cov else c.trim, thick=.05); ring(k, .685, .70, -.10, .022, c.trim, 0, .7)
    if "blindfold" in W: loft(k, [ell(.68, .70, z, 0, 360, 40, 0, .72) for z in (.24, -.10)], c.black, thick=.04); [tube(k, [(s * .1, -.72, .08), (s * .3, -1.0, -.25), (s * .42, -1.1, -.85)], .09, .05, c.black, n=4, flat=.3) for s in (-1, 1)]
    if "eyepatch" in W: k.cyl(.20, .05, (-.27, .66, .04), c.black, rot=(90, 0, 0), bevel=.02); tube(k, ell(.68, .68, .14, 0, 360, 30, 0, .75), .03, .03, c.black, n=1)
    if "earring" in W: k.sphere(.05, (-.63, .12, -.10), c.trim); tube(k, [(-.64, .12, -.12), (-.655, .12, -.30)], .02, .02, c.trim, n=1); k.sphere(.055, (-.655, .12, -.34), c.glow, emit=1.8)
    if "beanie" in W: soft(k, [(.22, .80, .80, 0), (.26, .88, .87, 0), (.5, .89, .88, 0), (.56, .84, .83, 0)], c.shirt, p=.8); soft(k, [(.5, .84, .83, 0), (.78, .80, .79, 0), (1.02, .60, .60, -.03), (1.16, .34, .34, -.06), (1.21, .1, .1, -.08)], c.shirt, p=.85)
    if "cap" in W: soft(k, [(.28, .82, .82, 0), (.34, .84, .84, 0), (.66, .78, .78, 0), (.90, .54, .54, 0), (1.0, .2, .2, 0)], c.main, p=.85); k.poly([(-.52, .0), (.52, .0), (.40, .05), (-.40, .05)], .58, .78, c.trim, bevel=.02, z0=.32); k.sphere(.07, (0, 0, 1.02), c.trim)
    if "wide_hat" in W: loft(k, [ell(r, r, z, 0, 360, 48, 0, 1) for r, z in ((1.95, .30), (1.70, .42), (1.1, .68), (.5, 1.02), (.06, 1.30))], c.main, thick=.06); ring(k, 1.95, 1.95, .30, .04, c.trim, 0, 1)


# ---------------------------------------------------------------- body
def skirt(top, low, z0, z1, open_=0.0, n=6, p=.74, wave=.03):
    """Rows of cloth from the hips down; open_ = how far it is open in front (degrees to each side)."""
    out = []
    for i in range(n):
        u = i / (n - 1); z = z0 + (z1 - z0) * u; d = max(0, -.6 - z); rx, ry = top[0] + (low[0] - top[0]) * u, top[1] + (low[1] - top[1]) * u; op = open_ * (.6 + .4 * u); r = ell(rx, ry, z, 90 + op, 450 - op, 56, -.03 - d * .06, p)
        out.append([(x * (1 + wave * .7 * d * sin(j * .72)), y * (1 + wave * 1.2 * d * sin(j * .72 + .5)) - .05 * d, q - (.08 * abs(sin(j * .9)) if u == 1 else 0)) for j, (x, y, q) in enumerate(r)])
    return out


def sym(k, name, c, y, r=.5, z0=.20):
    """The sign on chest or back, in light."""
    f = 1 if y > 0 else -1; e = dict(n=1, emit=2.4); pt = lambda a, q, h=1.0: (q * cos(rad(a)), y, z0 + q * h * sin(rad(a)))
    if name in ("sun", "eye"): tube(k, [pt(a, r) for a in range(0, 361, 15)], .045, .045, c.glow, **e); tube(k, [pt(a, r * .70) for a in range(0, 361, 15)], .022, .022, c.trim, n=1)
    if name == "sun": [spike(k, pt(a, r * 1.16), pt(a, r * (2.6 if a == 270 else 1.55)), .045, c.trim) for a in range(0, 360, 45)]
    if name == "eye": k.sphere(r * .30, (0, y, z0), c.glow, scale=(.55, .4, 1.5), emit=2.6); [tube(k, [(-r * 1.7, y, z0), (0, y, z0 + s * r * 1.25), (r * 1.7, y, z0)], .035, .035, c.trim, n=6) for s in (-1, 1)]
    if name == "moon": tube(k, [(q[0] + r * .2, y, q[2]) for q in [pt(a, r * 1.1) for a in range(50, 311, 13)]], .05, .05, c.glow, **e); tube(k, [(q[0] + r * .68, y, q[2]) for q in [pt(a, r * .86) for a in range(62, 299, 13)]], .04, .04, c.glow, **e)
    if name == "star": [tube(k, [pt(90 + 144 * i, r * 1.25), pt(90 + 144 * (i + 1), r * 1.25)], .042, .042, c.glow, **e) for i in range(5)]
    if name == "diamond": [tube(k, [pt(90 * i, r * q, 1.5), pt(90 * (i + 1), r * q, 1.5)], .045, .045, c.glow, **e) for i in range(4) for q in (1.0, .55)]
    if name == "cross": tube(k, [(0, y, z0 + r * 1.5), (0, y, z0 - r * 2.1)], .06, .06, c.glow, **e); tube(k, [(-r, y, z0 + r * .5), (r, y, z0 + r * .5)], .06, .06, c.glow, **e)
    if name == "bolt": k.poly([(q[0] * r * 1.4, q[1] * r * 1.4 + z0) for q in ((.15, 1.2), (-.55, -.12), (-.06, -.06), (-.22, -1.2), (.55, .28), (.06, .20))], .05, y - .02, c.glow, emit=2.4, back=f < 0)
    if name == "flame": k.poly([(q[0] * r * 1.3, q[1] * r * 1.3 + z0) for q in ((0, 1.35), (-.28, .62), (-.52, .80), (-.72, .0), (-.50, -.62), (0, -.90), (.50, -.62), (.72, .05), (.48, .46), (.30, .34))], .05, y - .02, c.glow, emit=2.2, back=f < 0)


def torso(k, c, d):
    t, X = d["top"], {e.partition(":")[0] for e in d["extras"]}; T, L = t["type"], d["legs"]["type"]; front = back = .68
    def shirt(col=c.shirt): soft(k, [(1.12, .46, .40, 0), (1.0, .72, .42, 0), (.85, .92, .50, 0), (.2, .94, .56, .01), (-.5, .88, .54, 0), (-1.0, .92, .54, 0)], col, p=.7)
    if T == "long_coat":
        shirt(); ring(k, .50, .43, 1.12, .10, c.shirt, .02, 1); E = [(1.0, .86, .47, 26), (.92, 1.08, .60, 28), (.5, 1.13, .70, 30), (-.1, 1.06, .68, 32), (-.75, 1.05, .68, 35), (-1.3, 1.16, .80, 40), (-2.0, 1.34, 1.02, 50), (-2.7, 1.54, 1.26, 54), (-3.05, 1.64, 1.38, 56)]; out = []
        for z, rx, ry, op in E: q = max(0, -.6 - z); r = ell(rx, ry, z, 90 + op, 450 - op, 56, -.03 - q * .06, .74); out.append([(x * (1 + .020 * q * sin(i * .72)), y * (1 + .035 * q * sin(i * .72 + .5)) - .05 * q, w - (.10 * abs(sin(i * .9)) if z < -3 else 0)) for i, (x, y, w) in enumerate(r)])
        loft(k, out, c.main, thick=.07); loft(k, [[(x * .955, y * .93, w + .01) for x, y, w in r] for r in out], c.inside, thick=.02); [tube(k, [(r[j][0], r[j][1] + .02, r[j][2]) for r in out], .04, .04, c.trim, n=3) for j in (0, -1)]
        C = [ell(rx, ry, z, 90 + op, 450 - op, 30, cy, .8) for z, rx, ry, op, cy in ((.92, .88, .56, 38, 0), (1.12, .84, .60, 40, -.04), (1.36, .92, .72, 46, -.10), (1.52, .98, .80, 52, -.14))]; loft(k, C, c.main, thick=.07); loft(k, [[(x * .95, y * .94, z) for x, y, z in r] for r in C], c.inside, thick=.02); tube(k, C[-1], .035, .035, c.trim, n=1)
        for s in (-1, 1): k.poly([(s * .16, .86), (s * .60, .92), (s * .72, .30), (s * .40, -.30)][::s], .05, .60, c.main, bevel=.02); [k.sphere(.055, (s * .84, .62, z), c.trim) for z in (.1, -.25, -.6)]
        back = .80
    if T in ("jacket", "hoodie"):
        shirt(); op = 20 if T == "jacket" else 0.01; rows = [ell(rx, ry, z, 90 + o * op, 450 - o * op, 50, 0, .72) for z, rx, ry, o in ((1.02, .60, .38, .7), (.97, .88, .50, .8), (.80, 1.06, .60, .9), (.3, 1.12, .69, 1), (-.35, 1.13, .72, 1), (-.66, 1.08, .68, 1))]
        loft(k, [[(x * (1 + .012 * sin(i * .8 + q)), y * (1 + .02 * sin(i * .8)), z) for i, (x, y, z) in enumerate(r)] for q, r in enumerate(rows)], c.main, thick=.07); loft(k, [ell(rx, ry, z, 90 + op, 450 - op, 44, 0, .72) for z, rx, ry in ((-.64, 1.08, .68), (-.78, 1.07, .67), (-.92, 1.03, .64))], c.under, thick=.10)
        if T == "jacket": [tube(k, [(r[j][0], r[j][1] + .03, r[j][2]) for r in rows], .045, .045, c.trim, n=3) for j in (0, -1)]; loft(k, [ell(rx, ry, z, 90 + 34, 450 - 34, 30, cy, .8) for z, rx, ry, cy in ((.94, .80, .52, 0), (1.14, .78, .58, -.02), (1.30, .82, .64, -.05))], c.under, thick=.10)
        else:
            k.box((1.15, .10, .52), (0, .70, -.38), c.main, bevel=.10); [tube(k, [(s * .22, .58, .86), (s * .25, .72, .55), (s * .24, .73, .18)], .028, .028, c.trim, n=4) for s in (-1, 1)]
        if T == "hoodie" and "hood" not in d["head"]: loft(k, [ell(rx, ry, z, 90 + o, 450 - o, 40, cy, .85) for z, rx, ry, o, cy in ((.92, .80, .50, 20, 0), (1.10, .92, .74, 30, -.12), (1.22, .88, .86, 42, -.26), (1.06, .66, .80, 54, -.40), (.80, .42, .66, 66, -.46))], c.main, thick=.10)
        for s in (-1, 1): k.box((.42, .05, .05), (s * .66, .72, -.22), c.trim, rot=(0, s * 24, 0), bevel=.02)
        front, back = .74, .76
    if T == "cloak":
        shirt(); rows = []
        for z in (1.06, 1.0, .9, .78, .5, .1, -.4, -1.0, -1.6, -2.05):
            q = max(0, .9 - z); w0 = max(0, 1.04 - z); op = 16 + 7 * q; r = ell(.80 + min(w0, .24) * 1.25 + q * .19, .50 + min(w0, .24) * .62 + q * .18, z, 90 + op, 450 - op, 60, -.02, .78); rows.append([(x * (1 + .020 * q * sin(i * .74 + 1)), y * (1 + .034 * q * sin(i * .74)), w - (.12 * abs(sin(i * 1.1)) if z < -2 else 0)) for i, (x, y, w) in enumerate(r)])
        loft(k, rows, c.main, thick=.06); loft(k, [[(x * .965, y * .95, z) for x, y, z in r] for r in rows], c.inside, thick=.02); [tube(k, [(r[j][0], r[j][1] + .02, r[j][2]) for r in rows], .04, .04, c.trim, n=2) for j in (0, -1)]; ring(k, .80, .58, 1.0, .11, c.under, .0, .9); k.cyl(.15, .10, (0, .62, .90), c.trim, rot=(90, 0, 0)); k.sphere(.075, (0, .68, .90), c.glow, emit=1.6)
        front, back = .74, 1.10
    if T == "robe":
        soft(k, [(1.06, .58, .42, 0), (.96, .94, .54, 0), (.5, 1.04, .62, 0), (-.1, 1.0, .60, 0), (-.7, 1.02, .62, 0)], c.main, p=.74); R = skirt((1.02, .62), (1.62, 1.34), -.62, -2.95); loft(k, R, c.main, thick=.07); tube(k, R[-1], .05, .05, c.trim, n=1)
        for s in (-1, 1): tube(k, [(s * .52, .46, 1.02), (s * .30, .64, .62), (-s * .22, .68, -.05), (-s * .30, .66, -.56)], .09, .09, c.trim, n=4, flat=.45)
        loft(k, [[(x * (.34 + .03 * q), .66 + .055 * q + .02 * q * sin(x * 5), -.62 - q * .44) for x in (-1, -.5, 0, .5, 1)] for q in range(6)], c.inside, thick=.05); [tube(k, [(s * (.34 + .03 * q), .69 + .055 * q, -.62 - q * .44) for q in range(6)], .035, .035, c.trim, n=1) for s in (-1, 1)]; ring(k, .72, .52, 1.02, .12, c.trim, .02, .9); front, back = .70, .70
    if T == "suit":
        shirt(c.shirt); rows = [ell(rx, ry, z, 90 + o, 450 - o, 50, 0, .72) for z, rx, ry, o in ((1.02, .62, .40, 30), (.95, .94, .54, 24), (.5, 1.0, .62, 14), (-.1, .95, .60, 3), (-.6, .98, .61, 4), (-1.25, 1.06, .68, 16))]; loft(k, rows, c.main, thick=.07)
        for s in (-1, 1): k.poly([(s * .10, -.02), (s * .46, .96), (s * .74, .82), (s * .58, .46), (s * .66, .40)][::s], .05, .60, c.inside, bevel=.02); [k.sphere(.05, (s * .10, .655, z), c.trim) for z in (-.20, -.48)]
        k.poly([(-.10, .86), (.10, .86), (.14, .05), (0, -.10), (-.14, .05)], .05, .57, c.glow, .5, bevel=.01); front, back = .70, .68
    if T == "armour":
        soft(k, [(1.04, .8, .5, 0), (.92, 1.08, .62, 0), (.4, 1.12, .68, .02), (-.1, .98, .6, 0), (-.3, .9, .54, 0)], c.main, p=.7); soft(k, [(-.2, .92, .5, 0), (-1.05, .98, .52, 0)], c.black, p=.7)
        for i, z in enumerate((-.28, -.5, -.72)): soft(k, [(z + .15, 1.0 - i * .02, .6, 0), (z - .06, 1.05 - i * .02, .65, 0), (z - .1, .98, .58, 0)], c.trim if i % 2 else c.main, p=.7)
        k.poly([(-.92, .74), (0, .5), (.92, .74), (.74, .02), (0, -.42), (-.74, .02)], .12, .62, c.trim, bevel=.04); k.poly([(-.8, .62), (0, .39), (.8, .62), (.65, .06), (0, -.29), (-.65, .06)], .04, .74, c.main, bevel=.01); k.poly([(0, .36), (.17, .1), (0, -.18), (-.17, .1)], .1, .76, c.glow, .3, emit=2.6); soft(k, [(-.84, 1.08, .64, 0), (-1.04, 1.08, .64, 0)], c.trim, p=.7)
        loft(k, [[(x * (.42 + .06 * q), .66 + .02 * q + .03 * sin(x * 6 + q), -1.0 - q * .42 - (.18 * (1 - abs(x)) if q == 4 else 0)) for x in (-1, -.6, -.2, .2, .6, 1)] for q in range(5)], c.inside, thick=.05); front, back = .86, .70
    if L == "robe" and T not in ("robe", "long_coat", "cloak"): R = skirt((1.0, .62), (1.50, 1.22), -.85, -2.90); loft(k, R, c.legs, thick=.06); tube(k, R[-1], .045, .045, c.trim, n=1)
    if "long_tails" in X: [loft(k, [[(s * (.10 + .86 * a) * (1 + .05 * q), -.60 - .10 * q - .06 * sin(a * 7 + q * .6) * min(1, q / 2), -.55 - q * .42 - (.35 * a if q == 5 else 0)) for a in (0, .25, .5, .75, 1)] for q in range(6)], c.long_tails, thick=.06) for s in (-1, 1)]
    if "belt" in X: w = .06 if T in ("long_coat", "cloak") else .0; soft(k, [(-.60, 1.09 - w * 2, .70 - w, 0), (-.80, 1.09 - w * 2, .70 - w, 0)], c.belt, p=.74); k.box((.36, .09, .28), (0, .74, -.70), c.trim, bevel=.04); k.box((.20, .05, .13), (0, .79, -.70), c.black, bevel=.02)
    if "strap" in X: y = front + .02; tube(k, [(.70, y - .14, .94), (.1, y, .1), (-.66, y - .06, -.62)], .07, .07, c.strap, n=4, flat=.5); [k.box((.14, .06, .17), (.70 - 1.36 * u, y + .05, .94 - 1.56 * u), c.trim, rot=(0, -41, 0), bevel=.02) for u in (.25, .5, .75)]
    for w in ("cape", "torn_cape"):
        if w in X:
            g = random.Random(3); rows = []; tr = w == "torn_cape"
            for q in range(13): u = q / 12; z = 1.0 - 3.75 * u; wd = 1.15 + .85 * u; rows.append([(wd * (i / 48 * 2 - 1), -max(.62, back - .06) - (.55 if T in ("cloak",) else .85) * u + (.05 + .16 * u) * sin(i * .92 + .4 * sin(i * .3)), z + (g.uniform(0, .75) * (i % 3 != 1) if tr and q == 12 else 0)) for i in range(49)])
            loft(k, rows, getattr(c, w), thick=.05); tr or tube(k, rows[-1], .045, .045, c.trim, n=1); [k.sphere(.17, (s * .92, .30, .98), c.trim, scale=(1, 1, .7)) for s in (-1, 1)]; tube(k, [(-.92, .34, .98), (0, max(.60, front - .08), .80), (.92, .34, .98)], .04, .04, c.trim, n=6); back = .9
    if "fur_collar" in X:
        g = random.Random(5); big = T == "armour"
        for i in range(300):
            a = rad(g.uniform(158, 382) if big else g.uniform(0, 360)); q = max(0, sin(a)); rx, ry = (1.02, .66) if big else (.84, .56); x, y = cos(a) * rx, sin(a) * ry; l = g.uniform(.16, .30); z = (.96 if big else 1.02) - .20 * q + g.uniform(-.14, .10)
            tube(k, [(x * .84, y * .84, z), (x * 1.04, y * 1.08, z + .05), (x * (1.06 + l * .7), y * (1.10 + l * .7), z - l * .75)], .075, .008, c.fur_collar, .95, n=2, seg=5)
    if "scarf" in X:
        for z, r, q in ((1.16, .155, 0), (1.36, .145, 20), (1.06, .13, 50)): tube(k, [((.66 + .03 * sin(a * .1)) * cos(rad(a + q)), .02 + .62 * sin(rad(a + q)), z + .05 * sin(rad(a * 2 + q))) for a in range(0, 361, 18)], r, r, c.scarf, n=2)
        loft(k, [[(-.42 - .10 * u + x * (.20 + .02 * u), -.66 - .34 * u - .08 * u * u - .04 * sin(x * 3 + u * 2), 1.1 - .52 * u) for x in (-1, -.5, 0, .5, 1)] for u in range(6)], c.scarf, thick=.08); loft(k, [[(-.05 - .06 * u + x * .19, -.70 - .26 * u - .05 * sin(x * 3 + u * 2), 1.1 - .48 * u) for x in (-1, -.5, 0, .5, 1)] for u in range(5)], c.scarf, thick=.08)
    for s in (-1, 1):
        one = "shoulder_plate" in X and s == 1
        if one or "shoulder_plates" in X:
            m = c.shoulder_plate if one else c.shoulder_plates
            for i, (r, z, o) in enumerate(((.80, 1.00, 0), (.74, .78, .06), (.66, .56, .10))): k.sphere(r, (s * (1.44 + o), 0, z), m, scale=(1, .96, .50), rough=.3); k.torus(r * .97, .038, (s * (1.44 + o), 0, z - .05), c.trim)
        if "spikes" in X: [tube(k, [(s * 1.52, a, 1.26), (s * (1.70 + l * .16), a * 1.25, 1.34 + l * .5), (s * (1.72 + l * .34), a * 1.35, 1.30 + l)], .14, .009, c.spikes, n=4) for a, l in ((-.46, .7), (-.15, 1.05), (.15, 1.05), (.46, .7))]
        if "wings" in X:
            B = [(s * .35, -.72, .55), (s * 1.3, -1.10, 1.55), (s * 2.5, -1.35, 2.25), (s * 3.5, -1.45, 1.75)]; tube(k, B, .13, .05, c.wings, n=6)
            for i in range(9): u = i / 8; x = .7 + 2.75 * u; z = .75 + 1.55 * sin(u * 2.1); l = 1.5 + 1.5 * sin(u * 2.7 + .35); loft(k, [[(s * (x + .22 * q * (.4 + u) + w * .17 * (1 - q / 4) ** .6), -.95 - .45 * u - .03 * q + .02 * abs(w), z - l * q / 4) for w in (-1, 0, 1)] for q in range(5)], c.wings, thick=.04)
    if "chains" in X:
        for (x0, z0), (x1, z1), sag in (((-.95, .80), (.95, .30), .55), ((-.95, .30), (.95, .80), .55)):
            for i in range(17): u = i / 16; k.torus(.10, .032, (x0 + (x1 - x0) * u, max(front, .70) + .06 - .28 * abs(2 * u - 1) ** 3, z0 + (z1 - z0) * u - sag * 4 * u * (1 - u) * .6), c.chains, rot=(90 if i % 2 else 20, 0, 40), seg=14, ring=6)
    if "sword_back" in X: y = -back - .16; k.box((.30, .10, 3.9), (-.15, y, -.05), c.sword_back, rot=(0, 26, 0), bevel=.05); k.box((1.15, .18, .18), (.72, y, 1.80), c.trim, rot=(0, 26, 0), bevel=.05); k.cyl(.085, .85, (.95, y, 2.26), c.black, rot=(0, 26, 0)); k.sphere(.14, (1.15, y, 2.70), c.trim)
    if "staff_back" in X: y = -back - .14; tube(k, [(-1.3, y, -2.5), (0, y, .1), (1.35, y, 2.6)], .085, .085, c.staff_back, n=6); tube(k, [(1.35 + .34 * cos(rad(a)), y, 2.95 + .34 * sin(rad(a))) for a in range(-120, 181, 20)], .07, .03, c.trim, n=2); k.sphere(.19, (1.35, y, 2.95), c.glow, emit=3.0)
    if d["emblem"]: sym(k, d["emblem"], c, -back - .06 if not {"cape", "torn_cape"} & X else -back - .50, z0=.15); d["top"]["type"] in ("robe", "hoodie") and sym(k, d["emblem"], c, front + .05, r=.20, z0=.42)


# ---------------------------------------------------------------- arms and legs
def arm(k, c, d, side):
    a, T, X = d["arms"], d["top"]["type"], {e.partition(":")[0] for e in d["extras"]}; G, sl = a["gloves"], a["sleeves"]; wide = T in ("cloak", "robe") and sl == "long" or sl == "wide"
    if sl == "armour" or T == "armour":
        soft(k, [(.75, .46, .46, 0), (.1, .52, .52, 0), (-.05, .5, .5, 0)], c.black, p=.72); soft(k, [(1.0, .30, .30, 0), (.92, .50, .50, 0), (.55, .55, .55, 0), (.30, .50, .50, 0)], c.main, p=.72); soft(k, [(.06, .5, .5, 0), (.02, .64, .64, 0), (-.3, .58, .58, 0), (-.66, .52, .52, 0), (-.72, .46, .46, 0)], c.main, p=.7); k.torus(.6, .05, (0, 0, .02), c.trim); k.torus(.54, .045, (0, 0, -.64), c.trim)
        if "spikes" in X: [tube(k, [(0, .5, z), (0, .86, z + .05), (0, 1.0, z + .24)], .13, .01, c.spikes, seg=7, n=3) for z in (-.12, -.36)]
    else:
        soft(k, [(.98, .10, .10, 0), (.94, .24, .24, 0), (.84, .36, .36, 0), (.66, .44, .44, 0), (.3, .45, .45, 0), (-.3, .42, .42, 0), (-.66, .39, .40, .02)], c.skin, .55, .75)
        end = dict(short=.28, rolled=.02).get(sl, -.56)
        if wide: loft(k, [ell(r, r, z, 0, 360, 32, 0, .8) for z, r in ((1.0, .24), (.95, .44), (.80, .54), (.3, .57), (-.2, .66), (-.62, .80))], c.main, thick=.06); ring(k, .80, .80, -.62, .045, c.trim)
        else:
            q = .04 if T in ("jacket", "hoodie") else 0; sh = c.shirt if T == "cloak" else c.main; soft(k, [(1.02, .16, .16, 0), (.99, .31 + q, .33 + q, 0), (.90, .42 + q, .45 + q, 0), (.72, .48 + q, .50 + q, 0), (.45, .49 + q, .51 + q, 0), ((.45 + end) / 2, .47 + q, .48 + q, 0), (end + .10, .50 + q, .51 + q, 0), (end, .48 + q, .48 + q, 0)], sh, p=.78)
            if T == "cloak": loft(k, [ell(rr, rr * 1.03, z, 0, 360, 36, 0, .85) for z, rr in ((1.06, .10), (1.03, .32), (.92, .47), (.70, .56), (.38, .63), (.10, .70))], c.main, thick=.05); ring(k, .70, .72, .10, .032, c.trim, 0, .85)
            if sl == "rolled": soft(k, [(end + .20, .58, .58, 0), (end + .12, .62, .62, 0), (end - .04, .60, .60, 0), (end - .08, .50, .50, 0)], c.inside, p=.76)
            elif sl == "short": ring(k, .53 + q, .53 + q, end, .035, c.trim, 0, .78)
            else: soft(k, [(end + .22, .55 + q, .55 + q, 0), (end, .57 + q, .57 + q, 0), (end - .03, .47, .47, 0)], c.under, p=.76); ring(k, .565 + q, .565 + q, end + .22, .03, c.trim, 0, .78)
    hand = c.skin if G == "none" else c.glove
    if G == "bandages" or "bandages" in X:
        b = c.bandages if "bandages" in X else c.glove; top = dict(short=.16, rolled=-.10).get(sl, -.44); n = int((top + .86) / .115); hand = c.skin
        for i in range(n): z = top - i * .115; tube(k, [((.452 + .012 * (i % 2)) * cos(rad(q)), .01 + (.455 + .012 * (i % 2)) * sin(rad(q)), z + .05 * sin(rad(q + i * 70))) for q in range(0, 361, 24)], .066, .066, b, n=1, flat=.75, seg=6)
    if G == "iron" or G == "claws":
        soft(k, [(-.52, .50, .50, 0), (-.56, .58, .58, 0), (-.74, .50, .52, .02), (-.84, .46, .50, .03), (-1.0, .45, .50, .05), (-1.13, .32, .38, .05)], c.glove, p=.72); ring(k, .57, .57, -.57, .04, c.trim, 0, .78)
        for x in (-.32, -.11, .11, .32):
            tube(k, [(x, .46, -.80), (x, .58, -.94), (x, .50, -1.12)], .095, .07, c.glove, seg=6, n=2)
            if G == "claws": tube(k, [(x, .50, -1.08), (x * 1.1, .56, -1.34), (x * 1.15, .40, -1.58)], .075, .008, c.horn, n=3, seg=6)
    else:
        soft(k, [(-.56, .3, .3, 0), (-.64, .385, .41, .02), (-.82, .41, .45, .04), (-.97, .37, .40, .04), (-1.05, .22, .25, .04)], hand, .55, .75); tube(k, [(0, .3, -.62), (0, .5, -.74), (0, .5, -.94)], .12, .09, hand, .55)
        if G in ("leather", "wool"): soft(k, [(-.48, .44, .44, 0), (-.52, .50, .50, 0), (-.66, .44, .46, .01), (-.70, .38, .40, .01)], c.glove, p=.76); G == "leather" and k.box((.46, .06, .06), (0, .46, -.74), c.trim, bevel=.02)


def leg(k, c, d, side):
    l = d["legs"]; B = l["boots"]
    if l["type"] == "armour":
        soft(k, [(1.0, .48, .5, 0), (.05, .5, .52, 0)], c.black, p=.7); soft(k, [(.95, .50, .52, 0), (.80, .55, .57, 0), (.35, .53, .55, 0), (.28, .48, .50, 0)], c.legs, p=.7); soft(k, [(.12, .5, .52, 0), (0, .6, .62, 0), (-.4, .56, .58, 0), (-.76, .54, .58, .04)], c.legs, p=.7); k.sphere(.40, (0, .44, .12), c.trim, scale=(1, .62, 1.05), rough=.3); k.torus(.58, .045, (0, 0, -.1), c.trim)
    elif l["type"] == "baggy": soft(k, [(1.0, .46, .48, 0), (.4, .48, .51, 0), (-.1, .52, .56, 0), (-.40, .52, .56, 0), (-.54, .42, .44, 0), (-.60, .36, .38, 0)], c.legs, p=.78); ring(k, .43, .45, -.55, .05, c.trim, 0, .8)
    else: soft(k, [(1.0, .43, .45, 0), (.2, .43, .45, 0), (-.2, .41, .43, 0), (-.72, .39, .41, 0)], c.legs, p=.75)
    if B == "boots":
        z = -.34 if l["type"] == "baggy" else .02; soft(k, [(z, .44, .46, 0), (z - .04, .49, .51, 0), (-.5, .455, .475, 0), (-.7, .47, .56, .06), (-.82, .50, .70, .14), (-.94, .50, .74, .16)], c.boot, p=.75); soft(k, [(-.92, .53, .78, .16), (-1.0, .53, .78, .16)], c.sole, p=.75)
        for q in ((-.16, -.40) if z > 0 else (-.50,)): ring(k, .485, .505, q, .035, c.black, 0, .76); k.box((.16, .07, .13), (0, .51, q), c.trim, bevel=.02)
    if B == "sneakers": soft(k, [(-.52, .42, .46, 0), (-.66, .49, .60, .08), (-.82, .53, .75, .15), (-.88, .53, .76, .16)], c.boot, .35, .72); soft(k, [(-.86, .55, .80, .16), (-1.0, .56, .82, .17)], c.trim, p=.72); [k.box((.44, .05, .045), (0, .50 + i * .1, -.60 - i * .055), c.trim, rot=(-30, 0, 0), bevel=.01) for i in range(3)]; k.box((.03, .34, .16), (.50, .22, -.74), c.glow, bevel=.01, emit=1.2)
    if B == "iron": soft(k, [(-.60, .54, .62, .05), (-.8, .60, .84, .2), (-1.0, .62, .90, .24)], c.boot, p=.7); ring(k, .57, .64, -.62, .045, c.trim, .05, .74); [k.cyl(.09, .28, (x, 1.13, -.88), c.horn, rot=(-90, 0, 0), r2=0, sides=6, bevel=0) for x in (-.33, 0, .33)]
    if B == "sandals": soft(k, [(-.66, .38, .42, 0), (-.80, .42, .60, .12), (-.92, .43, .66, .15)], c.skin, .55, .75); soft(k, [(-.91, .47, .74, .16), (-1.0, .47, .74, .16)], c.boot, p=.75); [tube(k, [(s * .44, .10, -.90), (0, .58, -.70), (-s * .30, .62, -.88)], .05, .05, c.boot, n=4) for s in (-1, 1)]; [ring(k, .41, .43, q, .045, c.boot, 0, .8) for q in (-.44, -.58)]


# ---------------------------------------------------------------- putting it together
def load(names):
    """Registers the clothes of every card person in this film."""
    import cloth, power
    for n in names:
        p = "%s/people/%s/card.json" % (H, n)
        if not os.path.exists(p): continue
        d = CARDS[n] = json.load(open(p, encoding="utf8")); c = Cols(d); ex = None; q = "%s/characters/%s_extra.py" % (ROOT, n)
        if os.path.exists(q): sp = importlib.util.spec_from_file_location(n + "_extra", q); ex = importlib.util.module_from_spec(sp); sp.loader.exec_module(ex)
        def piece(fn, own, *a, c=c, d=d, ex=ex):
            def go(k):
                fn(k, c, d, *a); f = getattr(ex, own, None) if ex else None; f and f(k, c, *a)
            return go
        gear(n, "Head")(piece(head, "head")); gear(n, "Torso")(piece(torso, "torso"))
        for s, w in ((-1, "Left"), (1, "Right")): gear(n, w + " Arm")(piece(arm, "arm", s)); gear(n, w + " Leg")(piece(leg, "leg", s))
        power.WHO[n] = (d["aura"]["color"], d["aura"]["light"], 1.1); power.SIGN[n] = d["aura"]["sign"]; cloth.HEM[n] = -1.05; d["face"]["eyes"] == "light" and power.LIT.add(n)


def hand_look(who):
    """Three materials for the hand with fingers: hand, edge, plate. Bare skin has no plates."""
    if who not in CARDS: return None
    n, g = who, CARDS[who]["arms"]["gloves"]; return ("%s:skin" % n,) * 3 if g in ("none", "bandages") else ("%s:glove" % n, "%s:trim" % n, "%s:steel" % n)


def dress(who, rig):
    """After the clothes are on: body shape, coloured tips of the hair, a face of light."""
    d = CARDS[who]; lit = d["face"]["eyes"] == "light"
    for p, ob in rig["parts"].items():
        if p != "Head": ob.data = bpy.data.meshes.new("empty")
    hd = rig["parts"]["Head"]
    if not lit: hd.scale = (1.16,) * 3; hd.location.z += .13
    tips = (d["hair"] or {}).get("tips")
    if tips:
        for o in [o for o in hd.children_recursive if o.type == "MESH" and not o.get("gear")]:
            for sl in o.material_slots:
                nt = sl.material.node_tree; b = nt.nodes.get("Principled BSDF"); i = b and b.inputs["Base Color"]
                if not i or not i.is_linked: continue
                N, L = nt.nodes.new, nt.links.new; src = i.links[0].from_socket; g = N("ShaderNodeVectorMath"); g.operation = "LENGTH"; L(N("ShaderNodeTexCoord").outputs["Object"], g.inputs[0]); r = N("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; c = np.array([v.co.length for v in o.data.vertices]); r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = float(np.percentile(c, 72)), float(np.percentile(c, 99.5)) * 1.06; L(g.outputs["Value"], r.inputs["Value"])
                m = N("ShaderNodeMix"); m.data_type = "RGBA"; L(r.outputs[0], m.inputs[0]); L(src, m.inputs[6]); m.inputs[7].default_value = S.hexcol(tips); L(m.outputs[2], i)
    slim = dict(slim=(.84, .88, 1.20, 1.06, .93), normal=(.94, .96, 1.06, 1.0, 1.0), wide=(1.0, 1.0, 1.0, 1.0, 1.0))[d["build"]]
    if d["build"] != "wide": shape(rig, *slim)


def shape(rig, wide, deep, legs, arms, head_):
    """Less broad and taller: everything but the head gets narrower, the legs get longer. Before cloth and elbows are measured."""
    P_, J = rig["parts"], rig["joints"]; up = 2 * (legs - 1)
    for part, ob in P_.items():
        if part == "Head": ob.scale = [v * head_ for v in ob.scale]; continue
        J[part].location.x *= wide; ob.location.x *= wide; tall = legs if part.endswith("Leg") else arms if part.endswith("Arm") else 1.0
        for o in [o for o in ob.children if o.type == "MESH" and o.get("gear")]:
            me = o.data = o.data.copy(); n = len(me.vertices); c = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c); c = c.reshape(-1, 3); c[:, 0] *= wide; c[:, 1] *= deep; c[:, 2] = 1 - (1 - c[:, 2]) * tall; me.vertices.foreach_set("co", c.ravel()); me.update()
    J["Torso"].location.z += up; bpy.context.view_layer.update()
