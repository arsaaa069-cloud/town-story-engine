"""The soldiers' graveyard, and Tomas the ghost. WORLD = "graves" in a film file.
Forty stones (8 across, 5 deep), names on the +y side; Tomas' stone is at (0, 0), his grave lies in front of it (y .6 to 4). Nox usually stands at (0, 6, 0).
Values of a shot (aura=dict(...)):  clean 0-1 mud wiped off Tomas' stone | muddy 0/1 mud on the others | hand 0-1 Tomas' hand comes out of the grave, wave 0-1 it waves | glow 0-1 his name shines | lamp = (x, y, z) place of the lantern."""
import math, os, random
import bpy
from mathutils import Vector
import sets as S
import gearlib as G
import people as P
from people import ell, loft, soft, tube
from gearlib import gear
from power import Mat, obj
H = os.path.dirname(os.path.abspath(__file__)); ST = {}
NAMES = """TOMAS EDRIC MARLO OSWIN BRAN HUGO PIERS ALDEN  WILF ROLAN GARETH IVO CEDRIC NOLL FINN BERTIL  ANSEL DORAN EMERY LUCAN OTTO RURIK SILAS THEO  ULRIC VICTOR WARIN YORICK ABEL BASIL CONRAD DUNSTAN  ELIAS FELIX GODRIC HENRIK JORAH KASPAR LEOF MILO""".split()
SHADE, SMOKE, EYE, TACHE = "#0c0a15", "#191430", "#c9a8ff", "#8f7bd0"
STONE, WOOD, IRONB, INK = "#77809a", "#4a3426", "#1a1b26", "#dfe6ff"


def shade(a, st):
    """Black smoke with a violet edge."""
    m = bpy.data.materials.new("shade"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = S.hexcol(a); b.inputs["Roughness"].default_value = .6; lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5; p = nt.nodes.new("ShaderNodeMath"); p.operation = "POWER"; p.inputs[1].default_value = 2.0; q = nt.nodes.new("ShaderNodeMath"); q.operation = "MULTIPLY"; q.inputs[1].default_value = st
    nt.links.new(lw.outputs["Facing"], p.inputs[0]); nt.links.new(p.outputs[0], q.inputs[0]); nt.links.new(q.outputs[0], b.inputs["Emission Strength"]); b.inputs["Emission Color"].default_value = S.hexcol("#7a3cff"); m["no_haze"] = True; return m


P.RICH.update({SHADE: lambda: shade("#0b0912", 2.6), SMOKE: lambda: shade("#1c1636", 2.0)})


# ------------------------------------------------ Tomas: an old soldier, kind round eyes, a big moustache
@gear("tomas", "Head")
def _(k):
    soft(k, [(-.62, .50, .50, 0), (-.4, .62, .60, 0), (.3, .66, .63, 0), (.5, .60, .58, 0)], "#07060c", p=.8)
    loft(k, [ell(rx, ry, z, 90 + op, 450 - op, 34, -.02, .85) for z, rx, ry, op in ((-.55, .68, .68, 48), (-.1, .74, .74, 44), (.30, .76, .76, 40))], SHADE, thick=.10); soft(k, [(.28, .80, .80, 0), (.42, .82, .82, 0), (.72, .66, .68, 0), (.98, .36, .40, 0), (1.06, .1, .1, 0)], SHADE, p=.9); tube(k, ell(.83, .83, .34, 0, 360, 30, 0, .9), .055, .055, SMOKE, n=1)
    for i in range(6): tube(k, [(0, .42 - i * .17, .92 - abs(i - 2) * .02), (0, .30 - i * .22, 1.34 - i * .03), (0, -.05 - i * .24, 1.42 - i * .10)], .12, .02, SMOKE, n=3)
    for s in (-1, 1): k.sphere(.125, (s * .25, .57, .06), EYE, scale=(.9, .45, 1.15), emit=4.5); tube(k, [(0, .66, -.24), (s * .22, .70, -.20), (s * .44, .64, -.30), (s * .58, .58, -.16)], .13, .015, TACHE, .7, n=4, emit=.35); tube(k, [(s * .12, .62, .30), (s * .26, .65, .36), (s * .42, .60, .28)], .05, .02, TACHE, .7, n=2, emit=.35)


@gear("tomas", "Torso")
def _(k):
    soft(k, [(1.05, .5, .4, 0), (.9, .94, .54, 0), (.3, 1.0, .64, .02), (-.4, .90, .58, 0), (-1.0, .98, .58, 0)], SHADE, p=.75); k.poly([(-.62, .75), (.62, .75), (.5, -.2), (0, -.6), (-.5, -.2)], .08, .60, SMOKE, bevel=.03); soft(k, [(-.62, .96, .62, 0), (-.80, .96, .62, 0)], SMOKE, p=.75)
    loft(k, [[(x * (.95 + .10 * q), -.58 - .12 * q + .07 * math.sin(x * 8 + q * .5), .95 - q * .5) for x in [i / 9 - 1 for i in range(19)]] for q in range(6)], SMOKE, thick=.05)
    for s in (-1, 1): k.sphere(.62, (s * 1.42, 0, .92), SHADE, scale=(1, .95, .62)); k.torus(.58, .045, (s * 1.42, 0, .84), SMOKE)


@gear("tomas", "Left Arm")
@gear("tomas", "Right Arm")
def _(k): soft(k, [(1.0, .3, .3, 0), (.8, .46, .46, 0), (0, .44, .44, 0), (-.2, .52, .52, 0), (-.6, .54, .54, 0)], SHADE, p=.8); soft(k, [(-.6, .40, .42, 0), (-.9, .42, .46, .02), (-1.08, .26, .30, .02)], SMOKE, p=.8)


@gear("tomas", "Left Leg")
@gear("tomas", "Right Leg")
def _(k): soft(k, [(1.0, .43, .45, 0), (.1, .45, .48, 0), (-.5, .46, .50, 0), (-.8, .5, .7, .12), (-1.0, .52, .78, .15)], SHADE, p=.8); k.sphere(.26, (0, .44, .05), SMOKE, scale=(1, .5, 1))


class Broom:
    """Held in the right hand. {"rot": (degrees), "pos": (x, y, z)} from the middle of the arm."""
    def __init__(self, rig):
        k = G.Gear("broom"); self.root = k.root; self.root.parent = rig["parts"]["Right Arm"]; k.cyl(.06, 4.6, (0, 0, .9), WOOD, sides=10, bevel=0); k.cyl(.17, .28, (0, 0, -1.45), IRONB)
        for i in range(26): a = i * 2.4; r = .03 + .012 * (i % 12); tube(k, [(r * math.cos(a), r * math.sin(a), -1.5), (r * 2.2 * math.cos(a), r * 1.6 * math.sin(a), -2.0), (r * 3.6 * math.cos(a), r * 2.2 * math.sin(a), -2.55)], .045, .02, "#b98d4b", .9, n=2, seg=5)
        self.obs = list(self.root.children_recursive)

    def set(self, st, vis):
        self.root.location = st.get("pos", (0, .12, -.86)) if st else (0, 0, 0); self.root.rotation_euler = [math.radians(v) for v in (st or {}).get("rot", (0, 0, 0))]
        for o in self.obs: o.hide_render = not (st and vis)


# ------------------------------------------------ the place
def noise_mat(name, a, b, scale, rough=.9, bump=.25):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new; q = nt.nodes["Principled BSDF"]; g = N("ShaderNodeNewGeometry"); n = N("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 7; L(g.outputs["Position"], n.inputs["Vector"]); r = N("ShaderNodeValToRGB"); r.color_ramp.elements[0].position = .36; r.color_ramp.elements[1].position = .66
    r.color_ramp.elements[0].color = S.hexcol(a); r.color_ramp.elements[1].color = S.hexcol(b); L(n.outputs[0], r.inputs[0]); L(r.outputs[0], q.inputs["Base Color"]); q.inputs["Roughness"].default_value = rough; q.inputs["Specular IOR Level"].default_value = .15; bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .15; L(n.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], q.inputs["Normal"]); return m


def spot(i): return ((i % 8 - (0 if i < 8 else 0)) * 5.0 if i % 8 < 5 else (i % 8 - 8) * 5.0, -7.2 * (i // 8))          # Tomas is in the middle of the first row


def mud(w, h):
    """A dirty layer on a stone; its value 0-1 wipes it away from left to right."""
    m = Mat("mud", "#3d2f22", "#5a4632"); x, y, z, *_ = m.xyz(); V = m.val(); n = m.noise(m.f("MULTIPLY", x, 1.0), 0.0, m.f("MULTIPLY", z, 1.0), 2.2, 5); keep = m.step(m.f("ADD", m.f("SUBTRACT", m.f("SUBTRACT", m.f("MULTIPLY", V, w * 1.9), w * .95), m.f("MULTIPLY", x, -1)), m.f("MULTIPLY", n, .55)), .42, .18); a = m.f("MULTIPLY", keep, m.step(n, .22, .36)); fade = lambda v, k: m.step(m.f("ADD", m.f("ABSOLUTE", v), m.f("MULTIPLY", n, .35)), k, k - .10); a = m.f("MULTIPLY", a, m.f("MULTIPLY", fade(x, w / 2 + .08), fade(z, h / 2 + .08)))
    nt = m.nt; b = nt.nodes.new("ShaderNodeBsdfDiffuse"); r = m.n("Mix"); r.data_type = "RGBA"; r.inputs[6].default_value = S.hexcol("#1d150f"); r.inputs[7].default_value = S.hexcol("#6b5239"); nt.links.new(n, r.inputs[0]); nt.links.new(r.outputs[2], b.inputs[0]); t = m.n("BsdfTransparent"); s = m.n("MixShader"); nt.links.new(a, s.inputs[0]); nt.links.new(t.outputs[0], s.inputs[1]); nt.links.new(b.outputs[0], s.inputs[2]); o = m.n("OutputMaterial"); nt.links.new(s.outputs[0], o.inputs[0])
    return obj("mud", [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [(0, 1, 2, 3)], m.m, False), V


def outline(w, h, kind):
    if kind == 0: return [(-w, 0), (w, 0), (w, h - w)] + [(w * math.cos(math.radians(a)), h - w + w * math.sin(math.radians(a))) for a in range(15, 180, 15)] + [(-w, h - w)]
    if kind == 1: return [(-w, 0), (w, 0), (w, h - .5), (w * .55, h), (-w * .55, h), (-w, h - .5)]
    return [(-w, 0), (w, 0), (w, h - .7), (0, h), (-w, h - .7)]


def stones(rng):
    st = [noise_mat("stone%d" % i, a, b, 1.4) for i, (a, b) in enumerate((("#4c5470", "#8d96b4"), ("#444a63", "#7c84a0"), ("#565b74", "#989fba")))]; earth = noise_mat("earth", "#2a2130", "#54434a", 2.4, bump=.6); ST["muds"] = []
    for i, nm in enumerate(NAMES):
        x, y = spot(i); k = G.Gear("grave%d" % i); T = i == 0; w, h = (1.35, 3.0) if T else (rng.uniform(1.10, 1.3), rng.uniform(2.4, 3.0)); kind = 0 if T else rng.randrange(3); a = k.poly(outline(w, h, kind), .42, 0, STONE, bevel=.05); k.poly(outline(w * .84, h * .93, kind), .03, .42, STONE, bevel=.01, z0=.06); k.box((w * 2 + .5, .95, .34), (0, .2, .12), STONE, bevel=.05)
        for o in k.root.children_recursive: o.data.materials.clear(); o.data.materials.append(st[i % 3])
        size = min(.62, 2.75 / len(nm)) if T else min(.50, 2.5 / len(nm)); tx = k.words(nm, 0, h * .50, .46, size, INK); k.box((w * .9, .03, .05), (0, .455, h * .50 - .30), INK, bevel=0)
        if T:
            q = tx.data.materials[0] = tx.data.materials[0].copy(); ST["name"] = next(n for n in q.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); ST["name"].inputs["Emission Color"].default_value = S.hexcol("#8a4dff"); q["no_haze"] = True
        zz = h * .50 + (.78 if h > 2.7 else .66); k.poly([(-.20, .20), (.20, .20), (.19, -.04), (0, -.26), (-.19, -.04)], .03, .455, INK, z0=zz, bevel=.01); k.poly([(-.13, .14), (.13, .14), (.12, -.02), (0, -.17), (-.12, -.02)], .03, .47, "#59618a", z0=zz, bevel=0)        # a soldier's shield over the name
        k.root.location = (x, y, 0); k.root.rotation_euler = (0 if T else math.radians(rng.uniform(-5, 3)), math.radians(0 if T else rng.uniform(-4, 4)), math.radians(0 if T else rng.uniform(-5, 5)))
        md, V = mud(w * 1.75, h * .62); md.parent = k.root; md.location = (0, .50, h * .47); ST["muds"].append((md, V, T))
        vs, fs = [], []; n = 18                                                                      # the earth over him
        for j in range(7):
            u = j / 6; r = math.cos(u * math.pi / 2) ** .8; vs += [(x + 1.15 * r * math.copysign(abs(math.cos(b)) ** .7, math.cos(b)) + rng.uniform(-.05, .05), y + 2.6 + 1.9 * r * math.copysign(abs(math.sin(b)) ** .7, math.sin(b)) + rng.uniform(-.05, .05), .42 * math.sin(u * math.pi / 2) - .04 + rng.uniform(-.02, .02)) for b in [2 * math.pi * c / n for c in range(n)]]
            if j: fs += [((j - 1) * n + c, (j - 1) * n + (c + 1) % n, j * n + (c + 1) % n, j * n + c) for c in range(n)]
        o = obj("mound", vs, fs, earth); o.visible_shadow = True; o.hide_render = False


def grass(rng):
    m = S.mat("blade", "#2f4f5e", .8); m2 = S.mat("blade2", "#3f6a70", .8)
    for mt, cnt in ((m, 2600), (m2, 1500)):
        vs, fs = [], []
        for _ in range(cnt):
            while True:
                x, y = rng.uniform(-34, 34), rng.uniform(-44, 30)
                if any(abs(x - a) < 1.3 and -.5 < y - b < 4.7 for a, b in map(spot, range(40))) or (abs(x) < 2.6 and 4 < y < 9): continue
                break
            for _ in range(4): a, l = rng.uniform(0, 6.28), rng.uniform(.25, .75); X, Y = x + rng.uniform(-.2, .2), y + rng.uniform(-.2, .2); c, s = math.cos(a), math.sin(a); i = len(vs); vs += [(X - .045 * s, Y + .045 * c, 0), (X + .045 * s, Y - .045 * c, 0), (X + c * l * .45, Y + s * l * .45, l)]; fs.append((i, i + 1, i + 2))
        o = obj("grass", vs, fs, mt, False); o.hide_render = False


def castle():
    k = G.Gear("castle"); c = "#232748"; W = "#ffc46b"
    for x, y, r, h in ((0, 0, 7, 40), (-15, 3, 5, 28), (14, 2, 5.5, 32), (-27, 6, 4, 19), (27, 6, 4, 21), (6, 9, 4, 50)):
        k.cyl(r, h, (x, y, h / 2), c, sides=14, bevel=0); k.cyl(r * 1.15, 2, (x, y, h), c, sides=14, bevel=0); k.cyl(r * 1.25, r * 2.1, (x, y, h + 1 + r * 1.05), "#1b1c3c", r2=0, sides=14, bevel=0)
        for j in range(int(h // 9)): k.box((1.0, .4, 1.9), (x + (-1.8 if j % 2 else 1.6), y - r * .97, 8 + j * 8.2), W, emit=5, bevel=0)
    k.box((58, 5, 13), (0, 5, 6.5), c, bevel=0); [k.box((2.2, 5.6, 2), (-28 + i * 4.3, 5, 13.8), c, bevel=0) for i in range(14)]; k.root.location = (-26, 175, 10); k.root.scale = (1.25,) * 3
    hill = obj("hill", [(q * 92 * math.cos(a) - 26, 185 + q * 60 * math.sin(a), 13 * (1 - q * q) + .1) for q in (0, .3, .6, .8, 1) for a in [i * math.pi / 16 for i in range(32)]], [(j * 32 + i, j * 32 + (i + 1) % 32, (j + 1) * 32 + (i + 1) % 32, (j + 1) * 32 + i) for j in range(4) for i in range(32)], S.mat("hill", "#1d2138", .95)); hill.hide_render = False


def trees(rng):
    for x, y, h in ((-25, -12, 15), (25, -3, 13), (-22, 16, 14), (24, 20, 16), (-13, -42, 14), (15, -44, 16), (33, -26, 15)):
        k = G.Gear("tree"); lean = rng.uniform(-1.5, 1.5); tube(k, [(0, 0, -.3), (lean * .2, 0, h * .3), (lean, .3, h * .65), (lean * .6, 0, h)], .75, .12, "#1a1626", .9, n=5)
        for _ in range(11): z = rng.uniform(.38, .95) * h; a = rng.uniform(0, 6.28); l = rng.uniform(2.0, 4.6) * (1.25 - z / h); b = lean * z / h; tube(k, [(b, 0, z), (b + math.cos(a) * l * .5, math.sin(a) * l * .5, z + l * .25), (b + math.cos(a + .4) * l, math.sin(a + .4) * l, z + l * .75)], .20, .03, "#1a1626", .9, n=3, seg=6)
        k.root.location = (x, y, 0)
    k = G.Gear("fence")
    for x in range(-34, 35, 2):
        for y in (-40,): k.cyl(.09, 4.2, (x, y, 2.1), IRONB, sides=6, bevel=0); k.cyl(.2, .6, (x, y, 4.4), IRONB, r2=0, sides=4, bevel=0)
    for z in (.8, 3.4): k.box((70, .12, .14), (0, -40, z), IRONB, bevel=0)


def lantern():
    k = G.Gear("lantern"); g = "#9a7434"; k.cyl(.36, .12, (0, 0, .06), g); k.cyl(.36, .10, (0, 0, .98), g); k.cyl(.30, .28, (0, 0, 1.15), g, r2=.08); k.sphere(.17, (0, 0, .46), "#ffcf74", scale=(1, 1, 1.5), emit=9); [k.cyl(.03, .85, (.29 * math.cos(a), .29 * math.sin(a), .53), g, sides=6, bevel=0) for a in [math.radians(45 + 90 * i) for i in range(4)]]; tube(k, [(.26 * math.cos(math.radians(a)), 0, 1.28 + .30 * math.sin(math.radians(a))) for a in range(0, 181, 20)], .025, .025, g, n=2)
    k.root.scale = (1.05,) * 3; L = S.point((0, 0, 0), "#ffb25c", 260, .35); ST["lamp"] = (k.root, L)
    b = G.Gear("bucket"); b.cyl(.42, .8, (0, 0, .4), WOOD, r2=.52); b.torus(.50, .04, (0, 0, .62), IRONB); b.torus(.45, .04, (0, 0, .2), IRONB); b.cyl(.44, .04, (0, 0, .74), "#6fa3d8", rough=.05); tube(b, [(.5 * math.cos(math.radians(a)), .1, .75 + .4 * math.sin(math.radians(a))) for a in range(0, 181, 20)], .025, .025, IRONB, n=1); b.root.location = (-5.2, 5.6, 0)


def hand():
    k = G.Gear("hand"); soft(k, [(-2.2, .36, .36, 0), (-.5, .40, .40, 0), (-.35, .52, .50, 0), (.25, .56, .54, 0), (.32, .42, .42, 0)], SHADE, p=.85); tube(k, ell(.55, .53, .22, 0, 360, 26, 0, .9), .05, .05, SMOKE, n=1); soft(k, [(.28, .30, .24, 0), (.5, .46, .26, 0), (.95, .50, .26, 0), (1.05, .42, .22, 0)], SMOKE, p=.8)
    for i, (x, l) in enumerate(((-.38, .55), (-.13, .70), (.13, .68), (.38, .52))): tube(k, [(x, 0, .95), (x * 1.18, .02, 1.0 + l * .5), (x * 1.35, .0, 1.0 + l)], .135, .10, SMOKE, n=3); k.sphere(.10, (x * 1.35, 0, 1.0 + l), SMOKE)
    tube(k, [(.42, .02, .48), (.72, .04, .72), (.90, .04, 1.0)], .15, .10, SMOKE, n=3); k.sphere(.10, (.90, .04, 1.0), SMOKE); ST["hand"] = k.root; ST["hand_obs"] = list(k.root.children_recursive)
    rg = random.Random(5); e = S.mat("clod", "#4a3a40", .95); ST["clods"] = []
    for i in range(26): q = rg.uniform(.05, .17); o = obj("clod", [(q, 0, 0), (-q * .8, q * .4, 0), (0, -q, q * .3), (0, q * .5, q), (0, .1 * q, -q)], [(0, 3, 1), (1, 3, 2), (2, 3, 0), (0, 1, 4), (1, 2, 4), (2, 0, 4)], e, False); ST["clods"].append((o, rg.uniform(0, 6.28), rg.uniform(.35, 1.25), rg.uniform(.6, 2.2)))


def moon():
    m = Mat("moon", "#cfd9ff", "#ffffff"); x, y, z, *_ = m.xyz(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", z, z))); n = m.noise(x, z, 0.0, 2.6, 4); disc = m.step(r, .335, .325); halo = m.f("MULTIPLY", m.f("POWER", m.f("SUBTRACT", 1, r, True), 3.2), .42); mt = m.done(m.f("MAXIMUM", disc, halo), m.f("MULTIPLY", disc, m.step(n, .32, .62)), 1.15); o = obj("moon", [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], mt, False); o.scale = (74,) * 3; o.location = (34, -285, 98); o.hide_render = False


def build(rng):
    import world as W
    S.plane("ground", -900, -900, 900, 900, 0, noise_mat("turf", "#16202f", "#2b4152", .5, bump=.5)); stones(rng); grass(rng); castle(); trees(rng); lantern(); hand(); moon()
    import legion as LG; rr = random.Random(9); ST["shades"] = LG.Shadows([(0, 2.6, 0)] + [(spot(i)[0], spot(i)[1] + 2.6, 0) for i in (7, 1, 6, 2, 15, 9, 8, 10, 14)], rr)
    W.STATE.update(men=[], home=[], rocks=[], rain=[], drops=[], side=type("V", (), {"default_value": 0})())


def update(t, a):
    clean, muddy = a.get("clean", 0), a.get("muddy", 1)
    for o, V, T in ST["muds"]: V.default_value = clean if T else 0; o.hide_render = clean >= .99 if T else muddy < .5
    ST["name"].inputs["Emission Strength"].default_value = 7 * a.get("glow", 0); r, L = ST["lamp"]; p = a.get("lamp", (-2.0, 4.2, 0)); r.location = p; L.location = (p[0], p[1] + .02, p[2] + .95); L.data.energy = 250 * (1 + .05 * math.sin(t * 11) + .04 * math.sin(t * 17.3))
    ST["shades"].set(a.get("shades", 0), t, .25)
    h, w = a.get("hand", 0), a.get("wave", 0); k = ST["hand"]; k.location = (0, 2.5, -1.75 + 2.35 * h); k.rotation_euler = (0, math.radians(24) * w * math.sin(t * 9.5), 0)
    for o in ST["hand_obs"]: o.hide_render = h <= .02
    for o, an, rr, up in ST["clods"]: u = min(1, h * 1.15); o.location = (math.cos(an) * (.3 + rr * u), 2.5 + math.sin(an) * (.3 + rr * u), .38 * (1 - u) + .06 + up * 4 * u * (1 - u)); o.hide_render = h <= .02
