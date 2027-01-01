"""The battlefield.  WORLD = "war".
A huge army on hills behind the villain, banners in the wind, fire bowls, dust, embers, light beams; finer materials for everybody in this film only.
Same places as the storm plain: hero (0, 6, 0), villain (0, -20, 0), the army behind (-y).
Values (aura=dict(...)):  kkey / nkey 0..1 the film lamps on the villain / on the hero | dust 0..1 | embers 0..1 | beams 0..1"""
import math, random, sys
import bpy
from mathutils import Vector
import cast
import sets as S
import people as P
from people import ell, loft, soft, tube, IRON, EDGE, GOLDEN, RED, CAPE, BLACK, BONE, FUR
import os
PX, PY = 1.26, .24                                                       # middle of Nox's pockets
ST = dict(tell=os.environ.get("TELL")); TAU = 2 * math.pi
LANE = 9.0                                                      # the drone flies between the soldiers along this x


from hills import hill


def look(LOOK, C):
    C.update(haze="#b0607c", amb="#8d86dc", amb_s=.72, mist="#e0a08c", mist_s=.5)
    LOOK.update(exposure=.34, sat=1.10, contrast=.16, lift=(.003, .0, .010), bloom=.62, bloom_threshold=.95, bloom_size=.7, haze=dict(color=C["haze"], start=70., scale=300., max=.72), dof=((48., .0), (22., 1.4), (14., 3.0), (9., 5.5), (5., 9.), (2.5, 12.)),
                sun=dict(energy=6.5, elev=24., az=152., color="#ffc890", angle=1.6), ambient=dict(color=C["amb"], strength=C["amb_s"]))
    materials()


# ------------------------------------------------------------------------------------------------ materials
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; co = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]; return K(m, nt, b, co)


class K:
    """Short words for building a material."""
    def __init__(self, m, nt, b, co): self.m, self.nt, self.b, self.co, self.last = m, nt, b, co, None
    def n(self, t): return self.nt.nodes.new("ShaderNode" + t)
    def L(self, a, b): self.nt.links.new(a, b)
    def put(self, x, s): self.L(x, s) if not isinstance(x, (int, float)) else setattr(s, "default_value", x)
    def f(self, op, a, b=0.0, clamp=False): n = self.n("Math"); n.operation = op; n.use_clamp = clamp; self.put(a, n.inputs[0]); self.put(b, n.inputs[1]); return n.outputs[0]
    def step(self, x, a, b, lo=0., hi=1.):
        n = self.n("MapRange"); n.interpolation_type = "SMOOTHSTEP"; self.L(x, n.inputs["Value"])
        for k, v in (("From Min", a), ("From Max", b), ("To Min", lo), ("To Max", hi)): n.inputs[k].default_value = v
        return n.outputs[0]
    def at(self, scale=(1, 1, 1), rot=(0, 0, 0)): n = self.n("Mapping"); n.inputs["Scale"].default_value = scale; n.inputs["Rotation"].default_value = [math.radians(v) for v in rot]; self.L(self.co, n.inputs[0]); return n.outputs[0]
    def noise(self, scale, detail=5, stretch=None, rot=(0, 0, 0), rough=.5): n = self.n("TexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough; self.L(self.at(stretch, rot) if stretch else self.co, n.inputs["Vector"]); return n.outputs[0]
    def cells(self, scale, feature="F1", rnd=1.0, out="Distance", stretch=None): n = self.n("TexVoronoi"); n.feature = feature; n.inputs["Scale"].default_value = scale; n.inputs["Randomness"].default_value = rnd; self.L(self.at(stretch) if stretch else self.co, n.inputs["Vector"]); return n.outputs[out]
    def wave(self, scale, dist=0., detail=2, d="X", stretch=None): n = self.n("TexWave"); n.bands_direction = d; n.inputs["Scale"].default_value = scale; n.inputs["Distortion"].default_value = dist; n.inputs["Detail"].default_value = detail; self.L(self.at(stretch) if stretch else self.co, n.inputs["Vector"]); return n.outputs["Fac"]
    def ramp(self, fac, a, b, lo=.3, hi=.7): r = self.n("ValToRGB"); e = r.color_ramp.elements; e[0].position, e[1].position = lo, hi; e[0].color, e[1].color = S.hexcol(a), S.hexcol(b); self.L(fac, r.inputs[0]); return r.outputs[0]
    def mix(self, fac, a, b, kind="MIX"):
        n = self.n("Mix"); n.data_type = "RGBA"; n.blend_type = kind; self.put(fac, n.inputs[0])
        for s, v in ((6, a), (7, b)): self.L(v, n.inputs[s]) if not isinstance(v, str) else setattr(n.inputs[s], "default_value", S.hexcol(v))
        return n.outputs[2]
    def bump(self, h, strength, dist):
        n = self.n("Bump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = dist; self.L(h, n.inputs["Height"])
        if self.last: self.L(self.last, n.inputs["Normal"])
        self.last = n.outputs[0]; return self
    def end(self, color, rough, metal=0.0):
        b = self.b; self.L(color, b.inputs["Base Color"]); self.put(rough, b.inputs["Roughness"]); b.inputs["Metallic"].default_value = metal
        if self.last: self.L(self.last, b.inputs["Normal"])
        return self.m


def steel(dark, light, rough=.30, wear=1.0, damask=0.0, dirt="#1a1010"):
    """Used armour: hammered dents, three directions of scratches, pits, dirt; damask = the flowing lines of forged steel."""
    k = nodes("steel"); big = k.noise(1.7, 8); fine = k.noise(9, 9, rough=.62)
    bend = k.n("VectorMath"); bend.operation = "ADD"; nv = k.n("TexNoise"); nv.inputs["Scale"].default_value = 1.4; nv.inputs["Detail"].default_value = 2; k.L(k.co, nv.inputs["Vector"]); k.L(k.co, bend.inputs[0]); k.L(nv.outputs[1], bend.inputs[1]); flat, k.co = k.co, bend.outputs[0]          # bent, so that no two scratches run side by side
    sc = k.f("MAXIMUM", k.f("MAXIMUM", k.step(k.noise(3.1, 3, (1, 1.6, 22), (21, 38, 10)), .70, .74), k.step(k.noise(2.7, 3, (19, 1, 1.4), (33, 12, 57)), .71, .75)), k.step(k.noise(4.3, 3, (1.3, 17, 2), (48, 9, 28)), .72, .76)); sc = k.f("MULTIPLY", sc, k.step(k.noise(.9, 4), .46, .60)); k.co = flat
    c = k.ramp(k.f("ADD", k.f("MULTIPLY", big, .55), k.f("MULTIPLY", fine, .45)), dark, light, .36, .68)
    if damask: w = k.wave(1.6, 9, 4, "Z"); c = k.mix(k.f("MULTIPLY", k.step(w, .35, .65), damask), c, light); k.bump(w, .12 * damask, .02)
    c = k.mix(k.f("MULTIPLY", sc, .75 * wear), c, "#d8dce6"); grime = k.step(k.noise(2.6, 9, rough=.7), .50, .70); c = k.mix(k.f("MULTIPLY", grime, .62), c, dirt)
    r = k.f("ADD", k.f("ADD", k.f("MULTIPLY", fine, .30), rough - .12), k.f("SUBTRACT", k.f("MULTIPLY", grime, .34), k.f("MULTIPLY", sc, .16)), True)
    k.bump(k.cells(2.3, "SMOOTH_F1"), .32, .10); k.bump(k.noise(16, 6, rough=.7), .20, .02); k.bump(sc, .5 * wear, -.012); return k.end(c, r, .92)


def mail(dark, light):
    """Chain mail: rows of small rings."""
    k = nodes("mail"); d = k.cells(8.5, "F1", .10, stretch=(1, 1, 1.25)); ring = k.f("MULTIPLY", k.step(d, .16, .30), k.step(d, .60, .46)); c = k.mix(ring, dark, k.ramp(k.noise(3, 6), dark, light, .3, .6)); k.bump(ring, .9, .035); return k.end(c, k.step(ring, 0, 1, .8, .32), .85)


def leather(dark, light, coat=.35):
    k = nodes("leather"); g = k.cells(64, "DISTANCE_TO_EDGE"); g2 = k.step(g, 0, .10); wr = k.noise(2.1, 6, (1, 1, .45)); c = k.ramp(k.f("ADD", k.f("MULTIPLY", wr, .7), k.f("MULTIPLY", k.noise(12, 6), .3)), dark, light, .34, .66); worn = k.step(k.noise(4.5, 9, rough=.7), .60, .74); c = k.mix(k.f("MULTIPLY", worn, .28), c, "#26243c")
    k.bump(wr, .45, .16); k.bump(g2, .20, .006); k.bump(k.noise(55, 3), .12, .006); k.b.inputs["Coat Weight"].default_value = coat; k.b.inputs["Coat Roughness"].default_value = .28; k.b.inputs["Specular IOR Level"].default_value = .32; return k.end(c, k.f("ADD", .46, k.f("MULTIPLY", worn, .25)), 0)


def weave(dark, light, dirt="#1b0d0c"):
    """Heavy woven cloth with threads, folds and mud."""
    k = nodes("weave"); a = k.wave(17, .4, 1, "X"); b = k.wave(17, .4, 1, "Z"); th = k.f("MAXIMUM", a, b); c = k.ramp(k.noise(1.8, 8), dark, light, .30, .68); c = k.mix(k.f("MULTIPLY", k.step(th, .9, .45), .45), c, dirt); c = k.mix(k.f("MULTIPLY", k.step(k.noise(2.4, 9, rough=.7), .54, .72), .6), c, dirt)
    k.bump(k.noise(3, 4, (1, 1, .3)), .35, .08); k.bump(th, .40, .010); k.b.inputs["Sheen Weight"].default_value = .35; return k.end(c, .86, 0)


def bone():
    k = nodes("bone"); w = k.noise(3, 8, (1, 1, .25)); c = k.ramp(w, "#4b4038", "#d9ccb4", .34, .62); k.bump(k.noise(7, 7, (3, 3, .4)), .5, .04); return k.end(c, .42, 0)


def materials():
    import nox as N
    P.RICH.update({IRON: lambda: steel("#141820", "#4a5566", .32), EDGE: lambda: steel("#39434f", "#a9b4c2", .26, damask=.5), GOLDEN: lambda: steel("#6d4714", "#ecc069", .24, .7, .35, "#2a1408"), BLACK: lambda: mail("#07090c", "#59626e"), CAPE: lambda: weave(cast.heat("#2b0608"), cast.heat("#861a1f")), BONE: bone,
                   N.COAT: lambda: leather("#040408", "#12101b", .12), N.SILV: lambda: steel("#7d869c", "#eef1fa", .20, .6, .3, "#2a2740"), N.STEEL: lambda: steel("#1b2030", "#77829e", .24, damask=.7), N.SHIRT: lambda: weave("#0c0a12", "#262234", "#08070c"), N.PANT: lambda: weave("#0a090f", "#211e2c", "#08070c"), N.NBOOT: lambda: leather("#040407", "#12101a", .2)})


# ------------------------------------------------------------------------------------------------ more detail on the clothes (called once, before the people are made)
def chain(k, a, b, sag, n, col, r=.055, y=0):
    for i in range(n):
        u = i / (n - 1); p = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u + y * 4 * u * (1 - u), a[2] + (b[2] - a[2]) * u - sag * 4 * u * (1 - u)); k.torus(r, r * .34, p, col, rot=(90 if i % 2 else 25, 0, math.degrees(math.atan2(b[2] - a[2], b[0] - a[0])) if i % 2 else 90))


def details():
    if ST.get("details"): return
    ST["details"] = 1; import gearlib as G, nox as N
    @G.gear("king", "Torso")
    def _(k):
        for s in (-1, 1):
            chain(k, (s * .86, .80, .74), (s * .12, .92, -.06), .16, 13, GOLDEN, .062, .05); [k.sphere(.05, (s * (.80 - i * .155), .80 + i * .008, .60 - i * .21), GOLDEN, scale=(1, .6, 1)) for i in range(5)]
            for i in range(9): a = math.radians(20 + i * 17.5); k.sphere(.052, (s * 1.42 + .90 * math.cos(a) * s, .84 * math.sin(a), .93), GOLDEN)                                    # rivets round the shoulders
            k.poly([(s * .34, .02), (s * .62, .16), (s * .60, .02), (s * .38, -.14)][::s], .03, .78, GOLDEN, bevel=.01); k.poly([(s * .40, -.20), (s * .56, -.10), (s * .50, -.24)][::s], .03, .74, RED, .3, emit=1.6, bevel=.005)
        for i in range(11): x = -.86 + i * .172; k.box((.10, .05, .15), (x, .60 + .06 * (1 - (x / .86) ** 2), -.94), EDGE, bevel=.015)
        chain(k, (-.95, .60, -.86), (.95, .60, -.86), .42, 21, EDGE, .06, .10)
    @G.gear("king", "Head")
    def _(k):
        for s in (-1, 1):
            [k.cyl(.045, .05, (s * (.30 + i * .15), .93 - i * i * .018, .36 + .03 * i), GOLDEN, rot=(90, 0, 0), sides=8, bevel=0) for i in range(4)]; tube(k, [(s * .74, .72, .22), (s * .80, .70, -.2), (s * .74, .72, -.62)], .03, .03, GOLDEN, n=3)
    @G.gear("king", "Left Arm")
    @G.gear("king", "Right Arm")
    def _(k):
        for i in range(10): a = TAU * i / 10; k.sphere(.045, (.61 * math.cos(a), .61 * math.sin(a), -.20), GOLDEN)
    @G.gear("nox", "Torso")
    def _(k):
        for s in (-1, 1):                                             # pockets with a silver edge, where the hands go in
            soft(k, [(-.66, .51, .50, PY), (-.74, .53, .52, PY), (-1.15, .52, .50, PY), (-1.46, .42, .40, PY - .03), (-1.56, .28, .26, PY - .05)], N.COAT, p=.7, cx=s * PX, )
            tube(k, [(s * PX + .525 * math.cos(q), PY + .51 * math.sin(q), -.68) for q in (i * TAU / 20 for i in range(21))], .045, .045, N.SILV, n=1)
            k.poly([(-s * PX - .40, -.72), (-s * PX + .40, -.72), (-s * PX + .34, -.98), (-s * PX, -1.10), (-s * PX - .34, -.98)], .05, PY + .47, N.COAT, bevel=.02); k.cyl(.065, .06, (s * PX, PY + .54, -.98), N.SILV, rot=(90, 0, 0), sides=14)          # the flap with its button
            [k.box((.06, .025, .018), (s * PX - .30 + i * .10, PY + .525, -.77), "#8f97ad", bevel=0) for i in range(7)]; [k.box((.018, .03, .07), (s * PX + d * .43, PY + .40, -.84 - i * .13), "#8f97ad", bevel=0) for d in (-1, 1) for i in range(4)]
            for i in range(17): z = .70 - i * .165; k.box((.018, .035, .075), (s * (.60 + .012 * i + (.02 * max(0, i - 9))), .715 - .004 * i, z), "#8f97ad", rot=(8, 0, 0), bevel=0)          # stitches along the edges of the coat
            for i in range(3): k.cyl(.062, .05, (s * .80, .70, .42 - i * .34), N.SILV, rot=(90, 0, 0), sides=14); k.torus(.062, .012, (s * .80, .73, .42 - i * .34), N.STEEL, rot=(90, 0, 0))
        chain(k, (.18, .64, -.74), (.92, .74, -.80), .24, 15, N.SILV, .045, .06); [k.poly([(d, .02), (d + .05, -.10), (d, -.22), (d - .05, -.10)], .02, .70, N.GLOW, emit=1.6, z0=.05, bevel=0) for d in (0,)]
    @G.gear("nox", "Left Arm")
    @G.gear("nox", "Right Arm")
    def _(k):
        for z in (.42, .30): tube(k, [(x, y, z) for x, y, _ in ell(.535, .535, z, 0, 360, 24, 0, .74)], .026, .026, N.STEEL, n=1)
        k.box((.20, .06, .17), (0, .56, .36), N.SILV, bevel=.03); k.box((.11, .07, .09), (0, .575, .36), N.COAT, bevel=.01); [k.box((.03, .03, .07), (s * .22, .515, .80 - i * .15), "#8f97ad", bevel=0) for s in (-1, 1) for i in range(3)]


def slim(rig, wide=.80, deep=.86, leg=1.30, arm=1.10, head=.90):
    """Nox taller and less broad: everything but the head gets narrower, the legs get longer. Called before cloth and elbows are measured."""
    P_, J = rig["parts"], rig["joints"]; up = 2 * (leg - 1)
    for part, ob in P_.items():
        if part == "Head": ob.scale = [v * head for v in ob.scale]; J[part].location.z += -.10; ob.location.z -= .06; continue
        J[part].location.x *= wide; ob.location.x *= wide; tall = leg if part.endswith("Leg") else arm if part.endswith("Arm") else 1.0
        for o in [o for o in ob.children if o.type == "MESH" and o.get("gear")]:
            me = o.data = o.data.copy(); n = len(me.vertices); import numpy as np; c = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c); c = c.reshape(-1, 3); c[:, 0] *= wide; c[:, 1] *= deep; c[:, 2] = 1 - (1 - c[:, 2]) * tall; me.vertices.foreach_set("co", c.ravel()); me.update()
    J["Torso"].location.z += up; bpy.context.view_layer.update()


# ------------------------------------------------------------------------------------------------ soldiers
def soldier(k, kind):
    import world as WD
    WD.soldier(k, kind)
    for s in (-1, 1):
        for i in range(6): a = math.radians(15 + i * 30); k.sphere(.045, (s * 1.45 + .67 * math.cos(a), .64 * math.sin(a), 3.86), GOLDEN if kind == 2 else EDGE)
        tube(k, [(s * .28, .67, 4.95), (s * .52, .55, 4.99), (s * .66, .30, 5.02)], .055, .03, EDGE, n=3); k.box((.05, .10, .62), (s * .20, .70, 4.44), IRON, bevel=.01); [k.box((.16, .03, .035), (s * .36, .64, 4.62 - i * .13), "#07080a", bevel=0) for i in range(3)]          # breathing slits
        soft(k, [(2.15, .24, .10, 0), (1.45, .30, .12, .03), (1.32, .22, .10, .03)], IRON, p=.7, cx=s * .52, ) if kind else None
        k.torus(.50, .035, (s * .52, 0, .95), GOLDEN if kind == 2 else EDGE); k.torus(.49, .04, (s * 1.5, .06, 2.72), EDGE)
    loft(k, [[(x * (.40 + .03 * q), .63 + .03 * q + .03 * math.sin(x * 7 + q), 2.02 - q * .33 - (.14 * (1 - abs(x)) if q == 4 else 0)) for x in (-1, -.5, 0, .5, 1)] for q in range(5)], CAPE, thick=.04); k.cyl(.20, .10, (0, .66, 2.1), GOLDEN, rot=(90, 0, 0)); chain(k, (-.7, .60, 2.0), (.7, .60, 2.0), .22, 9, EDGE, .055, .06)
    for i in range(5): k.sphere(.04, (-.6 + i * .3, .665, 3.62 - .06 * (2 - abs(i - 2))), GOLDEN if kind == 2 else EDGE)
    if kind == 0: loft(k, [[(x * (.84 + .10 * q), -.56 - .10 * q + .07 * math.sin(x * 9 + q * .4), 3.92 - q * .46 - (.16 * abs(math.sin(x * 7)) if q == 5 else 0)) for x in [i / 8 - 1 for i in range(17)]] for q in range(6)], CAPE, thick=.05)          # a short red cape
    if kind == 0:                                                 # the king's sign on every shield: a burning diamond with a crown
        k.poly([(0, .50), (.26, .06), (0, -.52), (-.26, .06)], .05, 1.01, GOLDEN, z0=2.7, u0=-1.3, bevel=.01); k.poly([(0, .30), (.14, .04), (0, -.30), (-.14, .04)], .05, 1.05, RED, .3, emit=2.0, z0=2.7, u0=-1.3, bevel=0); k.poly([(-.30, .62), (-.30, .86), (-.14, .72), (0, .92), (.14, .72), (.30, .86), (.30, .62)], .04, 1.01, GOLDEN, z0=2.7, u0=-1.3, bevel=.005)
        [k.sphere(.05, (1.3 + math.copysign(.64, u) * -1 * 1, .97, 2.7 + z), EDGE) for u in (-1, 1) for z in (.95, .45, -.05)]


def lod(me, ratio, name):
    o = S._link(bpy.data.objects.new("tmp", me)); m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio; bpy.context.view_layer.update(); q = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); q.name = name; bpy.data.objects.remove(o); return q


def plain(me, name):
    """Far soldiers: the same shapes with simple colours, so the distance does not flicker."""
    flat = {}
    for i, m in enumerate(list(me.materials)):
        col = next((c for c, q in P._RM.items() if q == m), None); base = {IRON: "#2a313c", EDGE: "#6f7b89", GOLDEN: "#b98a3a", CAPE: "#5c1014", BLACK: "#1a1d22", BONE: "#8d8478"}.get(col)
        if base:
            if base not in flat: q = S.mat("far", base, .55 if col != CAPE else .9); q.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0 if col in (CAPE, BONE) else .55; flat[base] = q
            me.materials[i] = flat[base]
    return me


def army(rng):
    import gearlib as G
    near, mid, far = [], [], []
    for q in range(3): k = G.Gear("war%d" % q); soldier(k, q); near.append(G._merged(k.root)); mid.append(lod(near[q], .30, "mid%d" % q)); far.append(plain(lod(near[q], .055, "far%d" % q), "far"))
    print("WAR soldiers, points each:", [len(m.vertices) for m in near], [len(m.vertices) for m in mid], [len(m.vertices) for m in far]); ST["men"] = []; n = [0, 0, 0]
    cols = [LANE + 4.4 + c * 4.7 + (c // 9) * 6.5 for c in range(50)] + [LANE - 4.4 - c * 4.7 - (c // 9) * 6.5 for c in range(54)]
    for r in range(62):
        y0 = -35 - r * 5.6 - (r // 9) * 7.5
        for c, x0 in enumerate(cols):
            if abs(x0) > 262 or (r < 1 and abs(x0) < 12): continue
            e = c if c < 50 else c - 50; q = 2 if e % 9 == 0 and r % 9 == 0 else 1 if (r + e) % 9 in (3, 7) and r % 3 == 0 else 0; x, y = x0 + rng.uniform(-.28, .28), y0 + rng.uniform(-.32, .32); d = abs(x - LANE); v = 0 if (d < 11 and y > -215) or (y > -64 and abs(x) < 34) else 1 if (d < 48 and y > -260) or (y > -110 and abs(x) < 80) else 2
            o = S._link(bpy.data.objects.new("man", (near, mid, far)[v][q])); z = rng.uniform(.95, 1.09); o.scale = (z,) * 3; o.location = (x, y, hill(x, y) - .05); o.rotation_euler = (0, 0, rng.uniform(-.09, .09)); o.visible_shadow = v < 2 or r % 1 == 0; n[v] += 1; ST.setdefault("all", []).append(o)
            if (r * 7 + e * 3) % 11 == 0 and d > 6: ST.setdefault("spots", []).append((x, y, hill(x, y)))
            if v < 2: ST["men"].append((o, x, y, hill(x, y) - .05, o.rotation_euler[2], rng.uniform(0, 6.3)))
    fl = bpy.data.materials.new("torch fire"); fl.use_nodes = True; fl["no_haze"] = True; b = fl.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = S.hexcol("#ff5a10"); b.inputs["Emission Strength"].default_value = 7; k = G.Gear("torch"); k.cyl(.07, 3.4, (0, 0, 4.9), IRON, sides=6, bevel=0); soft(k, [(6.5, .08, .08, 0), (6.7, .17, .17, 0), (6.95, .13, .13, 0), (7.4, .01, .01, 0)], "#ff7a1e"); tm = G._merged(k.root)
    for i in range(len(tm.materials)): tm.materials[i] = fl if i else tm.materials[i]
    ST["torches"] = []
    for i, (x, y, z) in enumerate(ST.pop("spots")): o = S._link(bpy.data.objects.new("torch", tm)); o.location = (x + 1.7, y + .7, z); o.visible_shadow = False; ST["torches"].append((o, i)); ST["all"].append(o)
    print("WAR army:", sum(n), "soldiers", n)


# ------------------------------------------------------------------------------------------------ land, banners, fires, towers
def ground():
    k = nodes("war ground"); k.co = k.n("NewGeometry").outputs["Position"]; wet = k.step(k.noise(.075, 6), .53, .46); fine = k.noise(1.5, 10, rough=.62); mud = k.ramp(fine, "#1c1420", "#6a5054", .34, .70); st = k.cells(1.1, "F1"); pebble = k.step(st, .30, .12); c = k.mix(k.f("MULTIPLY", pebble, .55), mud, "#7d6a6c"); c = k.mix(wet, c, "#2c2440")
    feet = k.cells(.62, "F1", .8, stretch=(1, .72, 1)); dry = k.f("SUBTRACT", 1, wet); h = k.f("ADD", k.f("MULTIPLY", k.f("ADD", fine, k.f("MULTIPLY", pebble, .35)), dry), k.f("MULTIPLY", k.step(feet, .12, .34), k.f("MULTIPLY", dry, .45))); k.bump(h, .8, .40); k.bump(k.noise(7, 8, rough=.7), .30, .05); m = k.end(c, k.step(wet, 0, 1, .82, .13), 0)
    xs = [-9000, -900, -600, -420] + [-300 + i * 12 for i in range(51)] + [420, 600, 900, 9000]; ys = [9000, 900, 500, 200, 60] + [20 - i * 9 for i in range(46)] + [-480, -640, -900, -9000]; vs = [(x, y, hill(x, y)) for y in ys for x in xs]; w = len(xs); me = bpy.data.meshes.new("land"); me.from_pydata(vs, [], [(j * w + i, j * w + w + i, j * w + w + i + 1, j * w + i + 1) for j in range(len(ys) - 1) for i in range(w - 1)]); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update(); S._link(bpy.data.objects.new("land", me))


def far_mist():
    """A soft glowing wall of mist far behind the mountains: the land melts into the sky, no hard line."""
    n = 64; R = 2400; vs = [(R * math.cos(i * TAU / n), R * math.sin(i * TAU / n), z) for z in (-300, 520) for i in range(n)]; me = bpy.data.meshes.new("far mist"); me.from_pydata(vs, [], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
    m = bpy.data.materials.new("far mist"); m.use_nodes = True; m["no_haze"] = True; nt = m.node_tree; nt.nodes.clear(); N_ = nt.nodes.new; L = nt.links.new
    g = N_("ShaderNodeNewGeometry"); sp = N_("ShaderNodeSeparateXYZ"); L(g.outputs["Position"], sp.inputs[0]); mr = N_("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; mr.inputs[1].default_value = 170; mr.inputs[2].default_value = 510; mr.inputs[3].default_value = 1; mr.inputs[4].default_value = 0; L(sp.outputs[2], mr.inputs[0])
    e = N_("ShaderNodeEmission"); up = S.hexcol("#b8627f"); cr = N_("ShaderNodeValToRGB"); hz = N_("ShaderNodeMapRange"); hz.inputs[1].default_value = 70; hz.inputs[2].default_value = 400; L(sp.outputs[2], hz.inputs[0]); L(hz.outputs[0], cr.inputs[0]); cr.color_ramp.interpolation = "EASE"
    cr.color_ramp.elements[0].color = (up[0] * .70, up[1] * .74, up[2] * .78, 1); cr.color_ramp.elements[1].color = tuple(up)[:3] + (1,); L(cr.outputs[0], e.inputs[0]); t = N_("ShaderNodeBsdfTransparent"); mx = N_("ShaderNodeMixShader"); L(mr.outputs[0], mx.inputs[0]); L(t.outputs[0], mx.inputs[1]); L(e.outputs[0], mx.inputs[2]); o = N_("ShaderNodeOutputMaterial"); L(mx.outputs[0], o.inputs[0])
    m.surface_render_method = "BLENDED"; me.materials.append(m); ob = S._link(bpy.data.objects.new("far mist", me)); ob.visible_shadow = False


FW, FH = 18, 30
def flag(ph, t):
    out = []
    for q in range(FH + 1):
        v = q / FH
        for a in range(FW + 1): u = a / FW; g = .25 + u * .9 + v * .5; out.append((5.6 * u, g * (.42 * math.sin(u * 5.2 - t * 5.4 + ph + v * 1.7) + .16 * math.sin(u * 11 - t * 9 + ph * 2 + v * 3)), -13.5 * v - .35 * u * math.sin(t * 2 + ph) - ((1.7 * abs(u - .5) * 2 - 1.7) if q == FH else 0) * -1 * 0 - (1.6 * (1 - abs(u - .5) * 2) if q == FH else 0)))
    return out


def banners(rng):
    k = nodes("banner"); uv = k.n("TexCoord").outputs["UV"]; sp = k.n("SeparateXYZ"); k.L(uv, sp.inputs[0]); x, y = sp.outputs[0], sp.outputs[1]; ax = k.f("ABSOLUTE", k.f("SUBTRACT", x, .5)); dy = k.f("ABSOLUTE", k.f("SUBTRACT", y, .60)); dia = k.f("ADD", k.f("MULTIPLY", ax, 2.9), k.f("MULTIPLY", dy, 4.6)); ring = k.f("MULTIPLY", k.step(dia, .98, .94), k.step(dia, .66, .70)); core = k.step(dia, .44, .40); edge = k.f("MAXIMUM", k.step(ax, .425, .435), k.step(y, .07, .06))
    cy = k.f("SUBTRACT", y, .85); zig = k.f("ABSOLUTE", k.f("SUBTRACT", k.f("FRACT", k.f("MULTIPLY", ax, 6.2)), .5)); crown = k.f("MULTIPLY", k.f("MULTIPLY", k.step(ax, .245, .235), k.step(cy, -.035, -.03)), k.step(k.f("SUBTRACT", cy, k.f("MULTIPLY", zig, .13)), .012, .006)); g = k.f("MAXIMUM", k.f("MAXIMUM", ring, core), k.f("MAXIMUM", edge, crown), True)
    k.co = uv; th = k.f("MAXIMUM", k.wave(60, .3, 1, "X"), k.wave(130, .3, 1, "Y")); c = k.ramp(k.noise(5, 8), "#7a0d14", "#d02a30", .3, .7); c = k.mix(k.f("MULTIPLY", k.step(th, .9, .4), .4), c, "#1b0608"); c = k.mix(g, c, "#d9a544"); k.bump(th, .35, .02); k.bump(g, .5, .03); m = k.end(c, .8, 0); tr = k.n("BsdfTranslucent"); k.L(c, tr.inputs[0]); mx = k.n("MixShader"); mx.inputs[0].default_value = .55; out = next(n for n in k.nt.nodes if n.type == "OUTPUT_MATERIAL"); k.L(k.b.outputs[0], mx.inputs[1]); k.L(tr.outputs[0], mx.inputs[2]); k.L(mx.outputs[0], out.inputs[0]); m.use_backface_culling = False
    ST["flags"] = []
    for i in range(4):
        me = bpy.data.meshes.new("banner"); w = FW + 1; me.from_pydata(flag(i * 1.7, 0), [], [(q * w + a, q * w + a + 1, q * w + w + a + 1, q * w + w + a) for q in range(FH) for a in range(FW)]); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); l = me.uv_layers.new()
        for lp in me.loops: q, a = divmod(lp.vertex_index, w); l.data[lp.index].uv = (a / FW, 1 - q / FH)
        ST["flags"].append((me, i * 1.7))
    pole = P._rich(IRON); gold = P._rich(GOLDEN); n = 0; near, far = S.Batch("poles"), S.Batch("far poles")
    for x, y, h in [(LANE + s * 5.8 + (1.2 if s > 0 else -6.8 + 5.6), -52 - j * 50.4, 21) for j in range(6) for s in (-1, 1)] + [(s * (24 + c * 31) + rng.uniform(-3, 3), -42 - r * 46 + rng.uniform(-4, 4), rng.choice((22, 25, 29))) for s in (-1, 1) for c in range(7) for r in range(5)]:
        z = hill(x, y); B = far if y < -95 else near; B.box((x, y, z + h / 2), (.34, .34, h), pole); B.box((x + 2.7, y, z + h - .6), (6.0, .26, .26), pole); B.box((x, y, z + h + .5), (.7, .7, 1.0), gold); o = S._link(bpy.data.objects.new("banner", ST["flags"][n % 4][0])); o.location = (x + .1, y, z + h - .7); n += 1; ST.setdefault("all", []).append(o)
        if y < -95: ST.setdefault("farflags", []).append(o)
    near.build(); have = set(bpy.data.objects); far.build(); ST["farflags"] += [o for o in bpy.data.objects if o not in have]


def fires(rng):
    import gearlib as G
    from power import Mat, turned
    m = Mat("warfire", "#ff5a0c", "#ffe2a0"); x, y, z, *_ = m.xyz(); T = m.val(); n = m.noise(m.f("MULTIPLY", x, 1.7), m.f("MULTIPLY", y, 1.7), m.f("SUBTRACT", m.f("MULTIPLY", z, 1.5), T), 1.6, 5); a = m.f("MULTIPLY", m.step(m.f("SUBTRACT", n, m.f("MULTIPLY", z, .22)), .20, .42), m.step(z, 0, .1)); mt = m.done(a, m.step(m.f("SUBTRACT", m.facing(), m.f("MULTIPLY", z, -.05)), .75, .2), 5.0); ST["T"] = T; prof = [(0, .34), (.2, .62), (.5, .66), (.9, .50), (1.35, .30), (1.9, .03)]
    k = G.Gear("bowl"); k.cyl(1.0, .7, (0, 0, 3.55), IRON, r2=1.35, sides=20); k.torus(1.33, .09, (0, 0, 3.9), GOLDEN); [tube(k, [(math.cos(q) * .9, math.sin(q) * .9, 3.4), (math.cos(q) * .55, math.sin(q) * .55, 1.8), (math.cos(q) * 1.15, math.sin(q) * 1.15, 0)], .11, .09, IRON, n=3) for q in (0, TAU / 3, 2 * TAU / 3)]; [k.box((.12, .12, .5), (1.33 * math.cos(q), 1.33 * math.sin(q), 4.0), BONE, bevel=.02) for q in [i * TAU / 8 for i in range(8)]]; me = G._merged(k.root); ST["fires"] = []
    for i, (x, y) in enumerate([(-15, -29), (24, -29)] + [(LANE + s * 2.9, -58 - j * 50.4 + (24 if s > 0 else 0)) for j in range(5) for s in (-1, 1)]):
        z = hill(x, y); o = S._link(bpy.data.objects.new("bowl", me)); o.location = (x, y, z); s = .82 if i > 1 else 1.25; o.scale = (s,) * 3; f = turned("fire", prof, mt, 20); f.location = (x, y, z + 3.9 * s); f.hide_render = False; L = S.point((x, y, z + 6 * s), "#ff8a3a", 900 * s, .6); L.data.use_shadow = False; ST["fires"].append((f, L, s))


def towers(rng):
    import gearlib as G
    k = G.Gear("tower"); w, d = "#3a2a26", "#241a1a"
    for i in range(5): q = 9 - i * .9; k.box((q, q, 7), (0, 0, 4 + i * 7), w if i % 2 else d, bevel=.1); [k.box((q + .5, q + .5, .7), (0, 0, 7.4 + i * 7), EDGE, bevel=.05)]; [k.box((1.0, .3, 1.8), (s * 1.8, q / 2 + .02, 4.6 + i * 7), "#ff9a3c", emit=3.2, bevel=0) for s in (-1, 1)]
    [k.cyl(2.4, 1.0, (s * 4.9, y, 2.3), d, rot=(0, 90, 0), sides=16) for s in (-1, 1) for y in (-3, 3)]; [k.cyl(.35, 6, (sx * 2.6, sy * 2.6, 40), BONE, r2=0, sides=6, bevel=0) for sx in (-1, 1) for sy in (-1, 1)]; me = plain(G._merged(k.root), "tower")
    for x, y, s in ((-62, -205, 1.0), (74, -190, 1.05), (-128, -262, 1.3), (148, -250, 1.25), (-34, -345, 1.35), (52, -352, 1.3), (-205, -190, 1.2), (212, -200, 1.2)): o = S._link(bpy.data.objects.new("tower", me)); o.location = (x, y, hill(x, y) - 1); o.scale = (s,) * 3; o.rotation_euler = (0, 0, rng.uniform(-.2, .2))


# ------------------------------------------------------------------------------------------------ air: dust, embers, light beams
def air(rng):
    from power import Mat, obj
    m = Mat("dust", "#c98478", "#ffd9b0"); x, y, z, *_ = m.xyz(); V = m.val(); T = m.val(); ST["dustV"], ST["dustT"] = V, T; r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", y, y))); oi = m.n("ObjectInfo").outputs["Random"]; sh = m.f("MULTIPLY", oi, 37.0); n = m.noise(m.f("ADD", x, sh), m.f("ADD", y, m.f("MULTIPLY", T, .10)), m.f("ADD", sh, m.f("MULTIPLY", T, .16)), 1.7, 6); cam = m.n("CameraData").outputs["View Distance"]; fade = m.f("MULTIPLY", m.step(cam, 2.5, 17), m.step(cam, 330, 190))
    a = m.f("MULTIPLY", m.f("MULTIPLY", m.f("MULTIPLY", m.step(r, 1.0, .12), m.step(n, .36, .74)), fade), V); mat = m.done(a, m.f("MULTIPLY", m.step(y, -.5, .8), .55), .78); ST["puffs"] = []
    def puff(x, y, dz, s, amp=1): o = obj("puff", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], mat, False); o.hide_render = False; o.rotation_mode = "QUATERNION"; ST["puffs"].append((o, x, y, hill(x, y) + dz, s, rng.uniform(0, 6.3), rng.uniform(.6, 1.6)))
    for i in range(46): puff(LANE + rng.gauss(0, 34), rng.uniform(-300, -44), rng.uniform(1, 5), rng.uniform(10, 20))
    for i in range(16): puff(LANE + rng.gauss(4, 7), rng.uniform(-246, -186), rng.uniform(5, 17), rng.uniform(10, 17))                     # the cloud the drone dives through
    for i in range(16): puff(rng.uniform(-45, 45), rng.uniform(-40, -25), rng.uniform(0, 2.5), rng.uniform(6, 11))
    for i in range(10): puff(rng.uniform(-30, 30), rng.uniform(12, 40), rng.uniform(0, 2), rng.uniform(6, 12))
    # embers and dust grains: blocks of the air that repeat around the camera
    ST["air"] = []
    for nm, col, hot, cnt, r0, r1, st, v in (("ember", "#ff5a14", "#ffd890", 1700, .012, .042, 9.0, (3.2, .8, 1.9)), ("grain", "#ff9a5c", "#ffd9b0", 1000, .008, .020, 1.3, (2.0, .5, .25))):
        q = Mat(nm, col, hot); W = q.val(); cd = q.n("CameraData").outputs["View Distance"]; mt = q.done(q.f("MULTIPLY", W, q.step(cd, 2.2, 5.5)), .12, st); vs, fs = [], []
        for _ in range(cnt):
            c = Vector((rng.uniform(0, 60), rng.uniform(0, 60), rng.uniform(0, 34))); s = rng.uniform(r0, r1); b = len(vs); d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * s * rng.choice((1, 1, 2.4)); e = d.orthogonal().normalized() * s; g = d.cross(e).normalized() * s; vs += [c + d, c + e, c + g, c - e, c - g, c - d]; fs += [(b, b + 1, b + 2), (b, b + 2, b + 3), (b, b + 3, b + 4), (b, b + 4, b + 1), (b + 5, b + 2, b + 1), (b + 5, b + 3, b + 2), (b + 5, b + 4, b + 3), (b + 5, b + 1, b + 4)]
        first = obj(nm, vs, fs, mt, False); tiles = [first] + [S._link(bpy.data.objects.new(nm, first.data)) for _ in range(17)]
        for o in tiles: o.visible_shadow = False; o.hide_render = False
        ST["air"].append((nm, tiles, W, v))
    b = Mat("beam", "#ffb070", "#ffe6c0"); x, y, z, *_ = b.xyz(); V = b.val(); T = b.val(); ST["beamV"], ST["beamT"] = V, T; a = b.f("MULTIPLY", b.f("MULTIPLY", b.f("POWER", b.f("SUBTRACT", 1, b.f("ABSOLUTE", x), True), 1.6), b.f("MULTIPLY", b.step(y, 0, .25), b.step(y, 1, .35))), b.f("MULTIPLY", V, b.step(b.noise(b.f("MULTIPLY", x, .6), b.f("MULTIPLY", y, 1.6), T, 1.3, 3), .25, .75))); mt = b.done(a, .3, .8); ST["beams"] = []
    for i in range(9): o = obj("beam", [(-1, 0, 0), (1, 0, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], mt, False); o.hide_render = False; o.location = (-92 + i * 23 + rng.uniform(-6, 6), -70 - 14 * (i % 4), 74 + rng.uniform(-6, 6)); w = rng.uniform(4, 10); o.rotation_euler = (math.radians(-90), 0, 0); o.scale = (w, 92, 1); o.rotation_euler = (math.radians(-90), math.radians(rng.uniform(16, 26)), 0); ST["beams"].append(o)


def lamps():
    def area(nm, loc, to, col, size): L = bpy.data.lights.new(nm, "AREA"); L.size = size; L.color = S.hexcol(col)[:3]; L.energy = 0; o = S._link(bpy.data.objects.new(nm, L)); o.location = loc; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (Vector(to) - Vector(loc)).to_track_quat("-Z", "Y"); return o
    ST["lamps"] = [(area("king key", (-13, -6, 25), (0, -19, 13), "#ffc79a", 5), "kkey", 4200), (area("king fill", (13, -5, 9), (0, -19, 13), "#8f8cff", 8), "kkey", 2400), (area("king fire", (0, -9, 2), (0, -19, 13), "#ff7a3c", 4), "kkey", 420), (area("king rim", (12, -31, 26), (0, -20, 15), "#ffd9a8", 5), "kkey", 5200),
                   (area("nox key", (5.5, -1.5, 8.5), (0, 6, 3), "#fff0e6", 3), "nkey", 60), (area("nox fill", (-6, 0, 3), (0, 6, 3), "#7f78ff", 4), "nkey", 90), (area("nox rim l", (-5, 12, 8), (0, 6, 3.4), "#ff9a6a", 2.5), "nkey", 800), (area("nox rim r", (5, 12.5, 6), (0, 6, 3.4), cast.tint("#8a5cff"), 2.5), "nkey", 900)]
    for o, key, e in ST["lamps"]: o.data.use_shadow = o.name.endswith("key") or "rim" in o.name          # the soft filling light needs no shadow


def build(rng):
    import world as WD
    bpy.context.scene.camera.data.clip_end = 30000
    ground(); far_mist(); army(random.Random(5)); banners(random.Random(6)); fires(random.Random(7)); air(random.Random(9)); lamps(); details(); import shades; shades.build(sys.modules[__name__], random.Random(12))
    for o in WD.STATE.get("sheets", []): o.hide_render = True
    for o in bpy.data.objects:
        if o.name.startswith("peak") and o.location.y < -60: o.location = (o.location.x * 1.75, o.location.y * 1.75, 4); o.scale = (1.4, 1.4, 1.8)
    WD.STATE.update(men=[], home=[], rocks=[], rain=[], drops=[], side=type("V", (), {"default_value": 0})())


def update(t, a, cam=(0, 0, 0), target=(0, -1, 0)):
    ST["T"].default_value = t * 2.6; ST["dustT"].default_value = t; ST["dustV"].default_value = .62 * a.get("dust", 1); ST["beamT"].default_value = t * .12; ST["beamV"].default_value = .34 * a.get("beams", 1) * max(0, min(1, (cam[1] + 45) / 30)); C = Vector(cam); q = (Vector(target) - C).to_track_quat("-Z", "Y")
    if ST.get("tell"):                                            # only for finding poses: where are the hands, seen from the chest
        tor = bpy.data.objects.get(cast.HERO + "_Torso"); q = [tor.matrix_world.inverted() @ o.matrix_world.translation for o in bpy.data.objects if o.name.startswith("bend_b") and o.parent.parent.name.startswith(cast.HERO + "_Right Arm")]; open(ST["tell"], "a").write("%.2f %s\n" % (t, [[round(v, 2) for v in p] for p in q]))
    away = (cam[1] > -30 or a.get("shades", 0) > 0) and target[1] > cam[1]                      # the camera looks away from the army: nobody sees it, so it is not drawn
    if ST.get("away") != away:
        ST["away"] = away
        for o in ST["all"]: o.hide_render = away
    back = target[1] < cam[1] and cam[1] > -45                       # looking back at the king: the far flags would look like houses behind him
    for o in ST["farflags"]: o.hide_render = back or away
    import world as WD; WD.STATE["sun0"] = 6.5 * a.get("sun", 1)
    for f, L, s in ST["fires"]: i = f.location.x + f.location.y; f.scale = (s, s, s * (1 + .16 * math.sin(t * 13 + i))); L.data.energy = 1000 * s * (1 + .16 * math.sin(t * 17 + i) + .08 * math.sin(t * 31 + i))
    for o, x, y, z, s, ph, v in ST["puffs"]: o.location = (x + v * 1.6 * t, y, z + .4 * math.sin(t * .5 + ph)); o.rotation_quaternion = q; o.scale = (s, s * .62, s)
    for o, i in ST["torches"]: o.scale = (1, 1, 1 + .05 * math.sin(t * 15 + i * 1.9))
    for me, ph in ST["flags"]: me.vertices.foreach_set("co", [c for p in flag(ph, t) for c in p]); me.update()
    for o, x, y, z, yaw, ph in ST["men"]:
        if abs(y - C.y) < 90 and abs(x - C.x) < 60: o.rotation_euler = (.012 * math.sin(t * 1.7 + ph), .016 * math.sin(t * 1.1 + ph * 2), yaw + .05 * math.sin(t * .7 + ph)); o.location = (x, y, z + .03 * math.sin(t * 2.1 + ph))
    for nm, tiles, W, v in ST["air"]:
        W.default_value = a.get("embers", 1); d = [v[i] * t for i in range(3)]; size = (60, 60, 34); base = [math.floor((C[i] - d[i]) / size[i] - .5) for i in range(3)]
        for i, o in enumerate(tiles): g = (i % 3, i // 3 % 3, i // 9); o.location = [(base[j] + g[j] + (0 if j < 2 else 0)) * size[j] + d[j] - (size[j] * .5 if j < 2 else 0) for j in range(3)]
    import shades; shades.update(t, a, cam, target)
    for o, key, e in ST["lamps"]: v = a.get(key, 0); o.data.energy = e * v; o.hide_render = v <= 0
