"""Everybody's power. One Power object per hero; all values come from the film file:  who = {"drip": dict(..., pow=dict(...))}

  rim 0-1    light along the edge of the body        eyes 0-1   the eyes shine (use the *_power face)
  flame 0-1  fire of light around the body           rise 0-1   sparks flying up, small stones lifting off the ground
  ring 0-1   shock ring: 0 starts, 1 has run out     crack 0-1  burning cracks run through the ground
  beam 0-1   column of light up to the sky           bolt 0-1   lightning around the body
  sign 0-1   their own sign: drip = star wheel behind him, kiko = circle of dancing sound bars, bram = a giant bear of light
Colours are fixed per hero in WHO. Nothing here is bound to the body: it follows the place and size of the hero."""
import math, os, random
import bpy
import numpy as np
from mathutils import Vector
import sets as S
H = os.path.dirname(os.path.abspath(__file__)); TAU = 2 * math.pi
WHO = dict(drip=("#2f86ff", "#d8ecff", 1.0), kiko=("#00e6a0", "#dafff2", 1.0), bram=("#ff6a10", "#ffe9b8", 1.15), king=("#ff2410", "#ffd0a0", 1.0), nox=("#7a2cff", "#e4d6ff", 1.1), tomas=("#7a2cff", "#e4d6ff", .8), rook=("#ff5a08", "#ffe7a6", 1.0))
SIGN = dict(nox="sun", drip="wheel", kiko="bars", bram="bear")          # card people: wear.load adds theirs
LIT = {"king"}          # a face of light
KEYS = ("rim", "eyes", "flame", "rise", "ring", "crack", "beam", "bolt", "sign", "gate")


class Mat:
    """Short words for building a see-through light material."""
    def __init__(self, name, color, hot):
        self.m = bpy.data.materials.new("power_" + name); self.m.use_nodes = True; self.nt = self.m.node_tree; self.nt.nodes.clear(); self.m["no_haze"] = True; self.m.surface_render_method = "BLENDED"; self.m.use_backface_culling = False; self.color, self.hot = S.hexcol(color), S.hexcol(hot)
    def n(self, t): return self.nt.nodes.new("ShaderNode" + t)
    def val(self, v=0.0): n = self.n("Value"); n.outputs[0].default_value = v; return n.outputs[0]
    def f(self, op, a, b=0.0, clamp=False):
        n = self.n("Math"); n.operation = op; n.use_clamp = clamp
        for i, x in enumerate((a, b)): self.nt.links.new(x, n.inputs[i]) if not isinstance(x, (int, float)) else setattr(n.inputs[i], "default_value", x)
        return n.outputs[0]
    def step(self, x, a, b): n = self.n("MapRange"); n.interpolation_type = "SMOOTHSTEP"; self.nt.links.new(x, n.inputs["Value"]); n.inputs["From Min"].default_value = a; n.inputs["From Max"].default_value = b; return n.outputs[0]
    def xyz(self): s = self.n("SeparateXYZ"); self.nt.links.new(self.n("TexCoord").outputs["Object"], s.inputs[0]); return s.outputs
    def noise(self, x, y, z, scale=1.0, detail=3.0):
        c = self.n("CombineXYZ"); [self.nt.links.new(v, c.inputs[i]) if not isinstance(v, (int, float)) else setattr(c.inputs[i], "default_value", v) for i, v in enumerate((x, y, z))]
        t = self.n("TexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = detail; self.nt.links.new(c.outputs[0], t.inputs["Vector"]); return t.outputs[0]
    def facing(self): n = self.n("LayerWeight"); n.inputs[0].default_value = .5; return n.outputs["Facing"]
    def done(self, alpha, hot, strength):
        """alpha = how much is there, hot = 0 colour .. 1 nearly white"""
        mx = self.n("Mix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = self.color; mx.inputs[7].default_value = self.hot; L = self.nt.links.new; L(hot, mx.inputs[0]) if not isinstance(hot, (int, float)) else setattr(mx.inputs[0], "default_value", hot)
        e = self.n("Emission"); L(mx.outputs[2], e.inputs[0]); e.inputs[1].default_value = strength; t = self.n("BsdfTransparent"); s = self.n("MixShader"); a = self.n("Clamp"); L(alpha, a.inputs[0]); L(a.outputs[0], s.inputs[0]); L(t.outputs[0], s.inputs[1]); L(e.outputs[0], s.inputs[2]); o = self.n("OutputMaterial"); L(s.outputs[0], o.inputs[0]); return self.m


def obj(name, verts, faces, mat, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(mat); me.polygons.foreach_set("use_smooth", [smooth] * len(faces)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.visible_shadow = False; o.hide_render = True; return o


def turned(name, prof, mat, seg=48):
    """Surface of revolution from (z, radius) rows."""
    v = [(r * math.cos(TAU * j / seg), r * math.sin(TAU * j / seg), z) for z, r in prof for j in range(seg)]
    return obj(name, v, [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(len(prof) - 1) for j in range(seg)], mat)


def ribbon(pts, r):
    """Thin three-sided cord through points -> (verts, faces)."""
    vs, fs = [], []
    for i, p in enumerate(pts):
        d = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized(); a = d.cross(Vector((.3, .5, .8))).normalized(); b = d.cross(a); w = r * (1 - .75 * i / (len(pts) - 1)); vs += [tuple(Vector(p) + (a * math.cos(q) + b * math.sin(q)) * w) for q in (0, TAU / 3, 2 * TAU / 3)]
        if i: k = i * 3; fs += [(k - 3 + j, k - 3 + (j + 1) % 3, k + (j + 1) % 3, k + j) for j in range(3)]
    return vs, fs


def jag(rng, a, b, n, amp):
    a, b = Vector(a), Vector(b); return [tuple(a + (b - a) * i / n + Vector([rng.uniform(-1, 1) * amp * math.sin(math.pi * min(1, i / n + .12)) for _ in range(3)])) for i in range(n + 1)]


class Power:
    def __init__(self, who, rig):
        self.who = who; self.kind = SIGN.get(who, "none"); c, hot, self.size = WHO[who]; rg = self.rg = random.Random(who); self.t = {}; self.v = {}; self.o = {}; self.last = -1; self._skin(rig, c)
        # fire of light around the body: two shells, thin in the middle so the hero stays readable
        for i, (k, th) in enumerate(((1.0, .10), (1.35, .30))):
            m = Mat("flame", c, "#06020f" if who in ("nox", "tomas") else hot); x, y, z, *_ = m.xyz(); T, V = m.val(), m.val(); n = m.noise(m.f("MULTIPLY", x, 2.1 / k), m.f("MULTIPLY", y, 2.1 / k), m.f("SUBTRACT", m.f("MULTIPLY", z, 2.6), T), 1.25, 3)
            body = m.step(m.f("SUBTRACT", n, m.f("MULTIPLY", z, .17)), .28 + th * .22, .48 + th * .22); edge = m.f("POWER", m.facing(), 1.5 + i * .6); a = m.f("MULTIPLY", m.f("MULTIPLY", m.f("MULTIPLY", body, m.step(z, .0, .30)), m.f("ADD", m.f("MULTIPLY", edge, .95), .03)), V); hotm = m.step(m.f("ADD", m.f("MULTIPLY", body, .5), m.f("MULTIPLY", n, .5)), .62, .92)
            prof = [(0, 1.45), (.12, 1.62), (.3, 1.60), (.5, 1.52), (.7, 1.40), (.9, 1.14), (1.1, .74), (1.28, .34), (1.4, .05)]; self.o["flame%d" % i] = turned("flame", [(z_, r * k) for z_, r in prof], m.done(a, m.f("MULTIPLY", hotm, .75), 2.6 - i * 1.0)); self.t["flame%d" % i], self.v["flame%d" % i] = T, V
        # shock ring: a flat disc on the ground and a low wall of light
        m = Mat("ring", c, hot); x, y, z, *_ = m.xyz(); V, T = m.val(), m.val(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", y, y))); n = m.noise(m.f("MULTIPLY", x, 5), m.f("MULTIPLY", y, 5), T, 1.6, 4); band = m.f("ADD", m.f("MULTIPLY", m.step(r, .82, .985), 1.0), m.f("MULTIPLY", m.step(m.f("ABSOLUTE", m.f("SUBTRACT", r, .66)), .03, .0), .6)); a = m.f("MULTIPLY", m.f("MULTIPLY", band, m.f("ADD", n, .25)), V)
        self.o["ring"] = obj("ring", [(q * math.cos(TAU * j / 96), q * math.sin(TAU * j / 96), 0) for q in (.4, 1.0) for j in range(96)], [(j, (j + 1) % 96, 96 + (j + 1) % 96, 96 + j) for j in range(96)], m.done(a, m.step(r, .95, .995), 2.6)); self.v["ring"], self.t["ring"] = V, T
        m = Mat("wall", c, hot); x, y, z, *_ = m.xyz(); V, T = m.val(), m.val(); n = m.noise(m.f("MULTIPLY", x, 7), m.f("MULTIPLY", y, 7), m.f("SUBTRACT", z, T), 1.8, 4); a = m.f("MULTIPLY", m.f("MULTIPLY", m.f("POWER", m.f("SUBTRACT", 1, z), 2.4), m.step(n, .32, .7)), V); self.o["wall"] = turned("wall", [(0, 1), (.33, 1), (.66, 1), (1, 1)], m.done(a, m.f("POWER", m.f("SUBTRACT", 1, z), 6), 3.2), 96); self.v["wall"], self.t["wall"] = V, T
        # column up to the sky, with cords of light winding round it
        for nm, rad, pw, st in (("beam", 1.0, 1.5, 1.7), ("core", .30, 1.0, 5.0)):
            m = Mat(nm, c, hot); x, y, z, *_ = m.xyz(); V, T = m.val(), m.val(); n = m.noise(m.f("MULTIPLY", x, 3), m.f("MULTIPLY", y, 3), m.f("SUBTRACT", m.f("MULTIPLY", z, 26), T), 1.0, 3); q = m.f("SUBTRACT", 1, m.facing()); a = m.f("MULTIPLY", m.f("MULTIPLY", m.f("POWER", q, pw), m.f("ADD", m.f("MULTIPLY", n, .9), .35)), V); self.o[nm] = turned(nm, [(0, rad), (.02, rad), (.3, rad), (1, rad)], m.done(a, .92 if nm == "core" else m.f("POWER", q, 5), st)); self.v[nm], self.t[nm] = V, T
        m = Mat("cord", c, hot); V = m.val(); vs, fs = [], []
        for s in range(4):
            p = [(1.5 * math.cos(s * TAU / 4 + i * .33) * (1 + .22 * math.sin(i * .9 + s)), 1.5 * math.sin(s * TAU / 4 + i * .33) * (1 + .22 * math.sin(i * .9 + s)), i * .55) for i in range(110)]; a_, b_ = ribbon(p, .05); fs += [tuple(len(vs) + q for q in f) for f in b_]; vs += a_
        self.o["cord"] = obj("cord", vs, fs, m.done(V, .25, 3.0)); self.v["cord"] = V
        # cracks: jagged wedges from the feet, lit from inside, growing outwards
        m = Mat("crack", c, hot); x, y, z, *_ = m.xyz(); V, T = m.val(), m.val(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", y, y))); vs, fs = [], []
        def crack(p, ang, ln, w, deep):
            n = max(4, int(ln / .8)); L_, R_ = [], []
            for i in range(n + 1):
                ww = w * (1 - i / n) * rg.uniform(.6, 1.25) + .012; q = (math.cos(ang), math.sin(ang)); L_.append((p[0] - q[1] * ww, p[1] + q[0] * ww, 0)); R_.append((p[0] + q[1] * ww, p[1] - q[0] * ww, 0))
                if deep and 0 < i < n and rg.random() < .42: crack(p, ang + rg.choice((-1, 1)) * rg.uniform(.45, 1.0), ln * (1 - i / n) * rg.uniform(.3, .6), ww * .7, deep - 1)
                p = (p[0] + q[0] * ln / n, p[1] + q[1] * ln / n); ang += rg.uniform(-.42, .42)
            k = len(vs); vs.extend(L_ + R_); fs.extend((k + i, k + i + 1, k + n + 1 + i + 1, k + n + 1 + i) for i in range(n))
        for i in range(11): a = TAU * i / 11 + rg.uniform(-.2, .2); crack((math.cos(a) * .7, math.sin(a) * .7), a, rg.uniform(9, 19), .15, 2)
        reach = m.f("MULTIPLY", V, 22.0); a = m.f("MULTIPLY", m.f("MULTIPLY", m.f("SUBTRACT", reach, r), 1.5, True), m.f("MULTIPLY", V, 12, True)); fl = m.f("ADD", .75, m.f("MULTIPLY", m.noise(x, y, T, .8, 2), .5)); self.o["crack"] = obj("crack", vs, fs, m.done(m.f("MULTIPLY", a, fl), m.f("MULTIPLY", m.step(r, 5.0, .5), .8), 2.6), False); self.v["crack"], self.t["crack"] = V, T
        # sparks and lightning: rebuilt for every picture
        m = Mat("spark", c, hot); V = m.val(); self.sp = [(rg.uniform(0, TAU), rg.uniform(.9, 5.2) ** 1.0, rg.random(), rg.uniform(.5, 1.6), rg.uniform(.018, .060), rg.uniform(-1.4, 1.4)) for _ in range(170)]; self.o["spark"] = obj("spark", [(0, 0, 0)] * (170 * 6), [tuple(i * 6 + q for q in f) for i in range(170) for f in ((0, 1, 2), (0, 2, 3), (0, 3, 1), (4, 2, 1), (4, 3, 2), (4, 1, 3))], m.done(V, .28, 3.6), False); self.v["spark"] = V
        m = Mat("bolt", c, hot); V = m.val(); self.bm = m.done(V, .6, 5.0); self.o["bolt"] = obj("bolt", [(0, 0, 0)], [], self.bm); self.v["bolt"] = V
        rock = S.mat("lifted", "#4a4458", .85); self.rocks = []
        for i in range(22):
            q = rg.uniform(.07, .24); vs = [Vector((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a))) * q * rg.uniform(.7, 1.2) for a, b in ((0, 0), (1.1, 0), (1.1, 1.6), (1.1, 3.1), (1.1, 4.7), (2.1, .8), (2.1, 2.4), (2.1, 3.9), (2.1, 5.5), (3.1, 0))]
            o = obj("lifted", vs, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (1, 5, 2), (2, 5, 6), (2, 6, 3), (3, 6, 7), (3, 7, 4), (4, 7, 8), (4, 8, 1), (1, 8, 5), (5, 9, 6), (6, 9, 7), (7, 9, 8), (8, 9, 5)], rock, False); self.rocks.append((o, rg.uniform(0, TAU), rg.uniform(1.7, 4.6), rg.random(), rg.uniform(-2, 2)))
        self.lamp = S.point((0, 0, 0), c, 0, .8); self.lamp.data.use_shadow = False; self.back = S.point((0, 0, 0), c, 0, 1.2); self.back.data.use_shadow = False; self.lamp.data.specular_factor = 0; self.back.data.specular_factor = .15; getattr(self, "sign_" + self.kind, lambda *_: None)(c, hot)

    # ------------------------------------------------ body: a light edge on every piece of clothing, and eyes that shine
    def _skin(self, rig, c):
        self.rims, self.eyes, seen = [], [], {}
        for ob in list(rig["root"].children_recursive):
            if ob.type != "MESH": continue
            head = ob is rig["parts"].get("Head")
            for sl in ob.material_slots:
                if not sl.material or not sl.material.use_nodes or sl.material.get("no_haze"): continue
                if not head:                                                                  # clothes are shared: give this hero a copy
                    if sl.material.name not in seen: q = sl.material; seen[q.name] = q.copy()
                    new = seen[sl.material.name]; sl.link = "OBJECT"; sl.material = new
                m = sl.material
                if m.get("rim"): continue
                nt = m.node_tree; out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
                if not out or not out.inputs[0].is_linked: continue
                m["rim"] = 1; N, L = nt.nodes.new, nt.links.new; lw = N("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5; p = N("ShaderNodeMath"); p.operation = "POWER"; p.inputs[1].default_value = 2.6; L(lw.outputs["Facing"], p.inputs[0]); mu = N("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = 0; L(p.outputs[0], mu.inputs[0]); e = N("ShaderNodeEmission"); e.label = "power"; e.inputs[0].default_value = S.hexcol(c); L(mu.outputs[0], e.inputs[1]); a = N("ShaderNodeAddShader"); L(out.inputs[0].links[0].from_socket, a.inputs[0]); L(e.outputs[0], a.inputs[1]); L(a.outputs[0], out.inputs[0]); self.rims.append(mu.inputs[1])
                if head and self.who not in LIT:
                    tx = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
                    if tx: bw = N("ShaderNodeRGBToBW"); L(tx.outputs[0], bw.inputs[0]); r = N("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; r.inputs["From Min"].default_value = .22; r.inputs["From Max"].default_value = .5; L(bw.outputs[0], r.inputs[0]); q = N("ShaderNodeMath"); q.operation = "MULTIPLY"; L(r.outputs[0], q.inputs[0]); L(tx.outputs[1], q.inputs[1]); g = N("ShaderNodeMath"); g.operation = "MULTIPLY"; g.inputs[1].default_value = 0; L(q.outputs[0], g.inputs[0]); e2 = N("ShaderNodeEmission"); e2.label = "power"; L(tx.outputs[0], e2.inputs[0]); L(g.outputs[0], e2.inputs[1]); a2 = N("ShaderNodeAddShader"); L(out.inputs[0].links[0].from_socket, a2.inputs[0]); L(e2.outputs[0], a2.inputs[1]); L(a2.outputs[0], out.inputs[0]); self.eyes.append(g.inputs[1])

    # ------------------------------------------------ signs
    def sign_wheel(self, c, hot):
        m = Mat("wheel", c, hot); tx = m.n("TexImage"); tx.image = bpy.data.images.load(H + "/sky/galaxy.png"); V = m.val(); uv = m.n("UVMap"); L = m.nt.links.new; L(uv.outputs[0], tx.inputs[0]); e = m.n("Emission"); L(tx.outputs[0], e.inputs[0]); e.inputs[1].default_value = 2.4; t = m.n("BsdfTransparent"); s = m.n("MixShader"); L(m.f("MULTIPLY", tx.outputs[1], V, True), s.inputs[0]); L(t.outputs[0], s.inputs[1]); L(e.outputs[0], s.inputs[2]); o = m.n("OutputMaterial"); L(s.outputs[0], o.inputs[0])
        ob = obj("wheel", [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], m.m); u = ob.data.uv_layers.new()
        for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): u.data[i].uv = q
        ob.rotation_mode = "XYZ"; self.o["sign"], self.v["sign"] = ob, V

    def sign_sun(self, c, hot):
        """A black sun: dark disc, white-violet edge, rays that move. The gate is the same light as a whirl one can walk out of."""
        for nm in ("sign", "gate"):
            m = Mat("eclipse", c, hot); x, y, z, *_ = m.xyz(); V, T = m.val(), m.val(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", z, z))); an = m.f("ARCTAN2", z, x); R = .46 if nm == "sign" else .80
            sw = m.f("ADD", an, m.f("MULTIPLY", r, 5.0)) if nm == "gate" else an; k = 1.5; n = m.noise(m.f("MULTIPLY", m.f("COSINE", sw), k), m.f("MULTIPLY", m.f("SINE", sw), k), m.f("SUBTRACT", m.f("MULTIPLY", r, 1.2), T), 1.6, 4)
            glow = m.f("MULTIPLY", m.step(r, R - .012, R + .004), m.f("ADD", m.f("POWER", m.f("SUBTRACT", 1, m.f("MULTIPLY", m.f("SUBTRACT", r, R), 1 / (1 - R)), True), 5.0), m.f("MULTIPLY", m.f("POWER", m.f("SUBTRACT", 1, m.f("MULTIPLY", m.f("SUBTRACT", r, R), 1 / (1 - R)), True), 1.6), m.step(n, .45, .75))))
            dark = m.step(r, R + .004, R - .012); inner = m.f("MULTIPLY", m.f("MULTIPLY", dark, m.step(n, .56, .80)), m.f("MULTIPLY", r, .9)) if nm == "gate" else 0.0
            e1 = m.n("Emission"); e1.inputs[0].default_value = m.color; L = m.nt.links.new; mx = m.n("Mix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = m.color; mx.inputs[7].default_value = m.hot; L(m.step(r, R + .05, R), mx.inputs[0]); L(mx.outputs[2], e1.inputs[0]); L(m.f("ADD", m.f("MULTIPLY", glow, 4.5), inner), e1.inputs[1]); t = m.n("BsdfTransparent"); s = m.n("MixShader"); L(m.f("MULTIPLY", m.f("MAXIMUM", glow, m.f("MULTIPLY", dark, .97)), V, True), s.inputs[0]); L(t.outputs[0], s.inputs[1]); L(e1.outputs[0], s.inputs[2]); o = m.n("OutputMaterial"); L(s.outputs[0], o.inputs[0])
            ob = obj(nm, [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], m.m); self.o[nm], self.v[nm], self.t[nm] = ob, V, T

    def sign_bars(self, c, hot):
        self.nb = 72; m = Mat("bars", c, hot); x, y, z, *_ = m.xyz(); V = m.val(); a = m.f("MULTIPLY", m.f("SUBTRACT", 1.0, m.f("MULTIPLY", z, .16)), V, True); fs = []
        for i in range(self.nb * 2): k = i * 8; fs += [(k, k + 1, k + 5, k + 4), (k + 1, k + 2, k + 6, k + 5), (k + 2, k + 3, k + 7, k + 6), (k + 3, k, k + 4, k + 7), (k + 4, k + 5, k + 6, k + 7)]
        self.o["sign"] = obj("bars", [(0, 0, 0)] * (self.nb * 16), fs, m.done(a, m.f("MULTIPLY", m.step(z, .7, .0), .3), 1.3), False); self.v["sign"] = V

    def sign_bear(self, c, hot):
        import bmesh
        m = Mat("bear", c, hot); x, y, z, *_ = m.xyz(); V, T = m.val(), m.val(); n = m.noise(x, y, m.f("SUBTRACT", z, T), .75, 4); a = m.f("MULTIPLY", m.f("MULTIPLY", m.f("ADD", m.f("POWER", m.facing(), 1.7), .10), m.f("ADD", m.f("MULTIPLY", n, 1.1), .25)), m.f("MULTIPLY", V, m.step(z, .2, 4.0))); mat = m.done(a, m.step(m.facing(), .72, 1.0), 3.0); bm = bmesh.new()
        def ball(p, r, s=(1, 1, 1)):
            q = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=r)
            for v in q["verts"]: v.co = Vector((v.co.x * s[0] + p[0], v.co.y * s[1] + p[1], v.co.z * s[2] + p[2]))
        ball((0, 0, 5.2), 4.2, (1.1, .8, 1.15)); ball((0, .5, 11.2), 2.9, (1.08, .95, .95)); ball((0, 3.0, 10.4), 1.35, (1.1, .9, .8))
        ball((0, 4.15, 10.85), .42, (1.35, .8, .9)); ball((0, .1, 8.3), 2.9, (1.15, .85, .8))
        for s in (-1, 1): ball((s * 2.25, 0, 13.4), 1.05, (1, .55, 1)); ball((s * 3.6, .3, 7.9), 1.9, (1.1, .95, 1)); ball((s * 4.8, 1.0, 6.2), 1.55, (1, 1, 1.5)); ball((s * 5.2, 2.0, 4.2), 1.45, (1, 1.15, 1))
        me = bpy.data.meshes.new("bear"); bm.to_mesh(me); bm.free(); me.materials.append(mat); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); ob = bpy.data.objects.new("bear", me); bpy.context.scene.collection.objects.link(ob); q = ob.modifiers.new("one", "REMESH"); q.mode = "VOXEL"; q.voxel_size = .22; q.use_smooth_shade = True; q = ob.modifiers.new("soft", "SMOOTH"); q.iterations = 14; q.factor = .6; bpy.context.view_layer.update(); one = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); ob.modifiers.clear(); ob.data = one; one.materials.clear(); one.materials.append(mat); one.polygons.foreach_set("use_smooth", [True] * len(one.polygons)); one.update(); ob.visible_shadow = False; self.o["sign"], self.v["sign"], self.t["sign"] = ob, V, T
        me2 = Mat("beareyes", hot, "#ffffff"); W = me2.val(); bm = bmesh.new(); mat2 = me2.done(W, .6, 9.0)
        for s in (-1, 1):
            q = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=.36)
            for v in q["verts"]: v.co = Vector((v.co.x * 1.15 + s * 1.15, v.co.y + 3.05, v.co.z * .75 + 11.75 - s * v.co.x * .35))
        k = bpy.data.meshes.new("beareyes"); bm.to_mesh(k); bm.free(); k.materials.append(mat2); o2 = bpy.data.objects.new("beareyes", k); bpy.context.scene.collection.objects.link(o2); o2.visible_shadow = False; self.o["sign2"], self.v["sign2"] = o2, W

    # ------------------------------------------------ every picture
    def set(self, st, cam, t):
        g = st.get("pow") or {}; vis = st.get("vis", True); p = {k: (float(g.get(k, 0)) if vis else 0.0) for k in KEYS}; sc = st.get("scale", 1.0); x, y, z = st["loc"]; h = 5.2 * sc; yaw = st.get("yaw", 0); rg = random.Random(int(t * 12) * 7 + len(self.who)); pulse = 1 + .10 * math.sin(t * 23) + .06 * math.sin(t * 41)
        for r in self.rims: r.default_value = 2.3 * p["rim"] * pulse
        for e in self.eyes: e.default_value = 1.7 * p["eyes"] * pulse
        def show(k, on, loc=(x, y, z), scale=(1, 1, 1), rot=None):
            o = self.o[k]; o.hide_render = not on; o.location = loc; o.scale = scale
            if rot: o.rotation_euler = rot
            if k in self.t: self.t[k].default_value = t * dict(flame0=3.4, flame1=2.6, beam=30, core=44, wall=1.2).get(k, .9)
        away = Vector((x - cam[0], y - cam[1], 0)); away = away.normalized() if away.length > .01 else Vector((0, 1, 0)); behind = math.atan2(away.y, away.x)
        f = p["flame"]; gr = .55 + .45 * min(1, f)
        for i in (0, 1): self.v["flame%d" % i].default_value = f * pulse * (1 - .35 * i); show("flame%d" % i, f > .01, (x, y, z - .05), (sc * 1.05 * gr, sc * 1.05 * gr, h * gr * (1 + .05 * math.sin(t * 9 + i))))
        r = p["ring"]; on = 0 < r < 1; R = 1 + 30 * (1 - (1 - r) ** 2.4) * self.size; fade = (1 - r) ** 1.3; self.v["ring"].default_value = 1.3 * fade; self.v["wall"].default_value = 1.2 * fade; show("ring", on, (x, y, .07), (R, R, 1)); show("wall", on, (x, y, .05), (R, R, 3.6 * (1 - r) + .6))
        b = p["beam"]; w = b * self.size * pulse
        for k in ("beam", "core"): self.v[k].default_value = min(1, b * 1.4); show(k, b > .01, (x + away.x * 1.5 * sc, y + away.y * 1.5 * sc, z), (1.25 * w, 1.25 * w, 160 * min(1, b * 3)))
        self.v["cord"].default_value = min(1, b * 1.2); show("cord", b > .05, (x + away.x * 1.5 * sc, y + away.y * 1.5 * sc, z), (.95 * w, .95 * w, 1.0), (0, 0, t * 7)); c = p["crack"]; self.v["crack"].default_value = c; show("crack", c > .01, (x, y, .045))
        a = p["rise"]; self.v["spark"].default_value = min(1, a * 1.5); show("spark", a > .01)
        if a > .01:
            co = []
            for an, rr, ph, sp, q, sw in self.sp:
                u = (ph + t * sp * .55) % 1; aa = an + sw * u; d = rr * (1 - .25 * u) * sc; q *= math.sin(math.pi * min(1, u * 1.25 + .02)) if u < .8 else (1 - u) * 5; q = max(q, 0) * 1.25; px, py, pz = d * math.cos(aa), d * math.sin(aa), u * 8.5 * sc * (.4 + .6 * a); co += [(px, py, pz - q * 3.2), (px + q, py, pz), (px - q * .5, py + q * .87, pz), (px - q * .5, py - q * .87, pz), (px, py, pz + q * 3.2), (px, py, pz)]
            me = self.o["spark"].data; me.vertices.foreach_set("co", np.array(co, np.float32).ravel()); me.update()
        for i, (o, an, rr, ph, sp) in enumerate(self.rocks): u = max(0, min(1, a * 1.5 - ph * .5)); o.hide_render = u <= .01; o.location = (x + rr * math.cos(an + t * .12 * sp * u) * sc, y + rr * math.sin(an + t * .12 * sp * u) * sc, .1 + u * (1.0 + ph * 4.6) * sc + .12 * u * math.sin(t * 2 + i)); o.rotation_euler = (t * sp * u, t * .7 * u, i)
        q = p["bolt"]; self.o["bolt"].hide_render = q <= .02
        if q > .02 and int(t * 12) != self.last:
            vs, fs = [], []; self.last = int(t * 12)
            for i in range(int(3 + 6 * q)):
                a0 = behind + rg.uniform(-1.75, 1.75); a1 = a0 + rg.uniform(-.5, .5); r0, r1 = rg.uniform(.8, 1.2) * sc, rg.uniform(2.2, 5.0) * sc; A = (r0 * math.cos(a0), r0 * math.sin(a0), rg.uniform(.35, 1.1) * h); B = (r1 * math.cos(a1), r1 * math.sin(a1), .05) if i % 3 else (r1 * math.cos(a1), r1 * math.sin(a1), rg.uniform(1.2, 2.2) * h); P = jag(rg, A, B, 11, .42 * sc)
                for path, wd in ((P, .045), (jag(rg, P[5], (P[5][0] + rg.uniform(-1.6, 1.6), P[5][1] + rg.uniform(-1.6, 1.6), max(.05, P[5][2] - rg.uniform(.3, 1.6))), 6, .25), .026)): v_, f_ = ribbon(path, wd * sc * 1.2); fs += [tuple(len(vs) + k for k in fc) for fc in f_]; vs += v_
            old = self.o["bolt"].data; me = bpy.data.meshes.new("bolt"); me.from_pydata(vs, [], fs); me.materials.append(self.bm); self.o["bolt"].data = me; bpy.data.meshes.remove(old)
        self.v["bolt"].default_value = min(1, q * 1.4); self.o["bolt"].location = (x, y, z)
        e = max(p["flame"], p["rim"] * .5, p["beam"], p["eyes"] * .15) * pulse; self.lamp.location = (x - away.x * 2.6, y - away.y * 2.6, .9); self.lamp.data.energy = 70 * e * sc; self.back.location = (x + away.x * 2.4, y + away.y * 2.4, z + h * .9); self.back.data.energy = 750 * e * sc
        s = p["sign"]
        if "sign" in self.o:
            u = 1 - (1 - min(1, s)) ** 3; self.v["sign"].default_value = min(1, s * 1.3) * (1 if self.kind != "bear" else pulse)
            if self.kind == "wheel": show("sign", s > .01, (x + away.x * 3.0, y + away.y * 3.0, z + h * .86), (6.2 * u * sc,) * 3, (0, t * .35, math.atan2(-away.x, away.y)))
            if self.kind == "sun":
                turn = (0, 0, math.atan2(-away.x, away.y)); show("sign", s > .01, (x + away.x * 7.0, y + away.y * 7.0, z + h * 1.35), (9.5 * u * sc,) * 3, turn); G_ = p["gate"]; self.v["gate"].default_value = min(1, G_ * 1.5); q = 9.0 * G_; show("gate", G_ > .01, (0, 13.5, q * .62), (q * .80, 1, q), (0, 0, 0))
            if self.kind == "bear":
                q = (sc * .84 * (.6 + .4 * u),) * 3; L = (x + away.x * 4.2, y + away.y * 4.2, z - 1.0 + .25 * math.sin(t * 1.6)); show("sign", s > .01, L, q, (0, 0, yaw)); show("sign2", s > .3, L, q, (0, 0, yaw)); self.v["sign2"].default_value = max(0, min(1, (s - .3) * 2))
            if self.kind == "bars":
                show("sign", s > .01)
                if s > .01:
                    co = []
                    for ring in (0, 1):
                        rr = (3.1 + 2.4 * ring) * sc * (.5 + .5 * u)
                        for i in range(self.nb):
                            an = TAU * i / self.nb + (.25 if ring else -.35) * t; hh = (.18 + (1.5 + 1.8 * ring) * abs(math.sin(i * .87 + t * 9) * math.sin(i * .31 - t * 5.3)) ** 1.5 * (.12 + .88 * max(0, min(1, .5 + 1.1 * math.cos(an - behind))))) * sc * u * 1.4; ca, sa = math.cos(an), math.sin(an); wd = TAU * rr / self.nb * .30; dp = .07
                            sq = [(ca * (rr + o1) - sa * o2, sa * (rr + o1) + ca * o2) for o1, o2 in ((-dp, -wd), (dp, -wd), (dp, wd), (-dp, wd))]; co += [(a_, b_, .05) for a_, b_ in sq] + [(a_, b_, .05 + hh) for a_, b_ in sq]
                    me = self.o["sign"].data; me.vertices.foreach_set("co", np.array(co, np.float32).ravel()); me.update()
