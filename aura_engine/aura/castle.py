"""The town square in front of the castle: the magic stone, the king's steps, townspeople, knights. WORLD = "square" (evening gold) or "square_night".
Nox and everybody walk on the line x = 0. +y = the town gate where people come in, -y = the king's steps (y -20, floor 2.4 high) and the castle.
Values (aura=dict(...)):  stone 0/1, num = the number on the stone (0 none, 1, 2, 100), glow 0-1 its light | people 0/1, cheer 0-1 arms up and jumping, laugh 0-1 pointing | guards 0/1, march = (y) they walk behind the king at that y,
sword 0-1 swords fall, kneel 0-1 one after the other | shades 0-40 | eclipse 0-1 black sun over the gate | steps = (y) burning footsteps behind that place."""
import math, os, random
import bpy
import gearlib as G
import people as P
import sets as S
from people import ell, loft, soft, tube
from power import Mat, obj
import legion as LG
from graveyard import noise_mat, SMOKE
ST = {}; STO, ROOF, RED, GLD, W = "#8b83a0", "#5a3f6e", "#b3202c", "#e2b04a", "#ffc46b"
SY = -4.0                                                       # the stone


def paving():
    m = bpy.data.materials.new("paving"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new; b = nt.nodes["Principled BSDF"]; g = N("ShaderNodeNewGeometry"); br = N("ShaderNodeTexBrick"); L(g.outputs["Position"], br.inputs["Vector"]); br.inputs["Scale"].default_value = .42; br.inputs["Mortar Size"].default_value = .022; br.inputs["Color1"].default_value = S.hexcol("#8d8199"); br.inputs["Color2"].default_value = S.hexcol("#a89aab"); br.inputs["Mortar"].default_value = S.hexcol("#2f2a42")
    n = N("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.1; n.inputs["Detail"].default_value = 8; L(g.outputs["Position"], n.inputs["Vector"]); mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = .8; r = N("ShaderNodeValToRGB"); r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .7; r.color_ramp.elements[0].color = (.42, .42, .5, 1); L(n.outputs[0], r.inputs[0]); L(br.outputs[0], mx.inputs[6]); L(r.outputs[0], mx.inputs[7]); L(mx.outputs[2], b.inputs["Base Color"])
    ro = N("ShaderNodeMapRange"); ro.inputs["To Min"].default_value = .22; ro.inputs["To Max"].default_value = .75; L(n.outputs[0], ro.inputs["Value"]); L(ro.outputs[0], b.inputs["Roughness"]); bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = .35; bp.inputs["Distance"].default_value = .12; L(br.outputs[1], bp.inputs["Height"]); bp.invert = True; L(bp.outputs[0], b.inputs["Normal"]); return m


def walls():
    st, dk = noise_mat("wall", "#a08fa6", "#c2b0bd", .5, bump=.35), noise_mat("wall2", "#7b6c8e", "#9685a4", .5, bump=.35); C = {STO: st, "#4d4668": dk}
    for key, y, s in (("castle", -40, 1), ("gate", 46, -1)):
        k = G.Gear(key); face = s                                                                    # front towards the square
        for x, r, h in ((-46, 7, 34), (-23, 6.5, 40), (23, 6.5, 40), (46, 7, 34)) if s > 0 else ((-34, 5, 21), (-11.5, 4.2, 25), (11.5, 4.2, 25), (34, 5, 21)):
            k.cyl(r, h, (x, 0, h / 2), STO, sides=20, bevel=0); k.cyl(r * 1.14, 2.2, (x, 0, h), "#4d4668", sides=20, bevel=0); k.cyl(r * 1.3, r * 2.3, (x, 0, h + 1.1 + r * 1.15), ROOF, r2=0, sides=20, bevel=0); [k.box((1.1, .5, 2.6), (x + dx, face * r * .985, z), W, emit=3.2, bevel=.1) for dx, z in ((0, h * .5), (0, h * .78))]
        hh = 24 if s > 0 else 15; gap = 0 if s > 0 else 7.2
        for sx in (-1, 1): L_ = 60 - gap; k.box((L_, 4, hh), (sx * (gap + L_ / 2), 0, hh / 2), STO, bevel=0); [k.box((2.2, 4.6, 2.0), (sx * (gap + 1.6 + i * 4.0), 0, hh + 1), "#4d4668", bevel=0) for i in range(int(L_ // 4))]
        if s < 0: k.box((15, 4.2, 4), (0, 0, 17.5), STO, bevel=0); [k.box((2.2, 4.6, 2), (-6 + i * 4, 0, 20.4), "#4d4668", bevel=0) for i in range(4)]; tube(k, [(7.2 * math.cos(math.radians(a)), 2.2, 10 + 5.6 * math.sin(math.radians(a))) for a in range(0, 181, 15)], .55, .55, "#4d4668", n=1)
        else:
            k.box((26, 7, 46), (0, -3, 23), STO, bevel=0); k.cyl(18, 20, (0, -3, 56), ROOF, r2=0, sides=4, rot=(0, 0, 45), bevel=0); k.torus(4.2, .5, (0, .9, 34), GLD, rot=(90, 0, 0)); k.cyl(4.0, .4, (0, .7, 34), W, rot=(90, 0, 0), emit=1.6); [k.box((.25, .3, 8), (0, 1.0, 34), "#4d4668", rot=(0, a, 0), bevel=0) for a in (0, 45, 90, 135)]
            k.box((9, .5, 12), (0, .8, 8.4), "#4a2c22", bevel=.05); [k.box((.3, .6, 12), (x, .9, 8.4), GLD, bevel=0) for x in (-4.4, 0, 4.4)]
            for x in (-17, 17): k.box((4.4, .4, 7), (x, 2.2, 15), W, emit=1.4, bevel=.2)
        for x in ((-31, -11.5, 11.5, 31) if s > 0 else (-23, 23)):                                       # long red banners with a golden crown
            top = 23 if s > 0 else 14.2; loft(k, [[(x + (q - 4) * .55, face * (2.5 if s < 0 or abs(x) > 12 else 1.0) + .10 * face * math.sin(q * 1.1 + r), top - r * 1.15 + (0 if r < 9 else -.35 * (2 - abs(abs(q - 4) - 2)))) for q in range(9)] for r in range(10)], RED, thick=.05); k.box((5, .3, .3), (x, face * 2.6, top + .1), GLD, bevel=0); yb = face * (2.75 if s < 0 or abs(x) > 12 else 1.25); [k.box((.5, .1, 1.2), (x + d, yb, top - 5), GLD, rot=(0, d * 14, 0), bevel=.03) for d in (-.8, 0, .8)]; k.box((2.3, .1, .5), (x, yb, top - 5.8), GLD, bevel=.03)
        for o in k.root.children_recursive:
            for i, m in enumerate(o.data.materials):
                for col, new in C.items():
                    if m and m.name.lower().find(col[1:].lower()) >= 0: o.data.materials[i] = new
        k.root.location = (0, y, 0)
    k = G.Gear("steps")                                          # the king's steps
    for i in range(4): k.box((22 - i * 1.6, 13 - i * 1.6, .62), (0, -21 - i * .1, .3 + i * .6), "#a79fbd", bevel=.05)
    k.box((4.6, .06, 9), (0, -14.5, .06), RED, rot=(90, 0, 0), bevel=0); k.box((5, 1.2, 8.5), (0, -26.0, 6.4), RED, bevel=.2); k.box((5.8, 1.0, 9.6), (0, -26.4, 6.8), GLD, bevel=.2); k.box((5, 3.4, 1.0), (0, -24.8, 3.9), GLD, bevel=.1); [k.box((.9, 3.2, 2.4), (s * 2.7, -24.8, 4.6), GLD, bevel=.1) for s in (-1, 1)]; [k.cyl(.4, 2.2, (s * 2.4, -26.4, 12.4), GLD, r2=0, sides=8, bevel=0) for s in (-1, 0, 1)]
    k = G.Gear("carpet"); k.box((5.6, 62, .05), (0, 15, .035), RED, bevel=0); [k.box((.3, 62, .06), (s * 2.65, 15, .04), GLD, bevel=0) for s in (-1, 1)]; ST["carpet"] = list(k.root.children_recursive)
    k = G.Gear("houses"); rg = random.Random(2)                   # roofs of the town behind the gate
    for i in range(26): x = -62 + i * 5; y = rg.uniform(62, 92); h = rg.uniform(8, 17); k.box((6, 6, h), (x, y, h / 2), "#5f5678", bevel=0); k.cyl(5.2, 5, (x, y, h + 2.5), rg.choice((ROOF, "#6e3f4c", "#454a78")), r2=0, sides=4, rot=(0, 0, 45), bevel=0); k.box((1.1, .2, 1.5), (x, y - 3.05, h * .6), W, emit=3, bevel=0)
    k = G.Gear("torches"); ST["fires"] = []
    for x, y in ((-7.4, -9), (7.4, -9), (-7.4, 9), (7.4, 9), (-7.4, 25), (7.4, 25)): k.cyl(.16, 5.2, (x, y, 2.6), "#2a2433", sides=8, bevel=0); k.cyl(.35, .7, (x, y, 5.3), "#2a2433", r2=.6, sides=10, bevel=0); ST["fires"].append((x, y, 5.5))


def flames(rng):
    m = Mat("fire", "#ff6a10", "#ffe9a8"); x, y, z, *_ = m.xyz(); T = m.val(); n = m.noise(m.f("MULTIPLY", x, 1.6), m.f("MULTIPLY", y, 1.6), m.f("SUBTRACT", m.f("MULTIPLY", z, 1.5), T), 1.5, 3); a = m.f("MULTIPLY", m.step(m.f("SUBTRACT", n, m.f("MULTIPLY", z, .24)), .18, .40), m.step(z, 0, .1)); mt = m.done(a, m.step(m.f("SUBTRACT", m.facing(), m.f("MULTIPLY", z, -.05)), .75, .2), 4.0); ST["T"] = T
    from power import turned
    prof = [(0, .30), (.2, .52), (.45, .55), (.8, .42), (1.2, .24), (1.6, .03)]; ST["torch"] = []
    for x, y, z in ST["fires"]: o = turned("fire", prof, mt, 16); o.location = (x, y, z); o.hide_render = False; ST["torch"].append((o, S.point((x, y, z + 1.0), "#ff9a4a", 420, .5)))
    ST["steps"] = [turned("fire", prof, mt, 12) for _ in range(14)]
    for i, o in enumerate(ST["steps"]): o.location = (.55 if i % 2 else -.55, 30 - i * 2.2, .05)


def stone():
    m = bpy.data.materials.new("crystal"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes.new, nt.links.new; b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = S.hexcol("#141238"); b.inputs["Roughness"].default_value = .12; b.inputs["Coat Weight"].default_value = .6; c = N("ShaderNodeTexCoord"); v = N("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = .85; ns = N("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = .8; L(c.outputs["Object"], ns.inputs["Vector"]); mxv = N("ShaderNodeMix"); mxv.data_type = "VECTOR"; mxv.inputs[0].default_value = .35; L(c.outputs["Object"], mxv.inputs[4]); L(ns.outputs[1], mxv.inputs[5]); L(mxv.outputs[1], v.inputs["Vector"])
    r = N("ShaderNodeMapRange"); r.inputs["From Min"].default_value = .05; r.inputs["From Max"].default_value = 0; L(v.outputs["Distance"], r.inputs["Value"]); q = N("ShaderNodeMath"); q.operation = "MULTIPLY"; L(r.outputs[0], q.inputs[0]); q.inputs[1].default_value = 1; L(q.outputs[0], b.inputs["Emission Strength"]); ST["vein"], ST["veincol"] = q.inputs[1], b.inputs["Emission Color"]; m["no_haze"] = True
    k = G.Gear("stone"); k.poly([(-1.5, 0), (1.5, 0), (1.95, 2.2), (1.7, 6.2), (.5, 8.4), (-.7, 7.8), (-1.8, 5.6), (-2.0, 2.0)], 1.7, -1.7, "#141238", bevel=.28)
    for u, h, w, y in ((-2.5, 3.2, .7, -.9), (2.5, 3.8, .75, -1.1), (-1.6, 2.0, .5, .2), (1.9, 1.7, .5, .25), (3.2, 2.0, .5, -.7), (-3.2, 1.8, .5, -.6)): k.poly([(-w, 0), (w, 0), (w * .8, h * .7), (0, h), (-w, h * .75)], w * 1.2, y - w * .6, "#141238", u0=u, bevel=.1)
    for o in k.root.children_recursive: o.data.materials.clear(); o.data.materials.append(m)
    k.poly([(-1.72, 2.6), (1.72, 2.6), (1.5, 6.0), (-1.45, 6.0)], .06, .02, "#0a0820", bevel=.04); k.cyl(4.6, .5, (0, -.6, .2), "#6e6590", sides=24, bevel=.05); k.torus(4.2, .10, (0, -.6, .46), GLD); ST["num"] = {}; ST["stone"] = list(k.root.children_recursive)
    for n, col in ((100, "#ffb63a"), (20, "#3df0b4"), (1, "#b9c4e8"), (2, "#a566ff")):
        d = G.Gear("num%d" % n); o = d.words(str(n), 0, 3.75, .34, 1.85 if n == 100 else 2.7 if n == 20 else 3.3, "#ffffff"); mt = bpy.data.materials.new("num"); mt.use_nodes = True; q = mt.node_tree.nodes["Principled BSDF"]; q.inputs["Base Color"].default_value = S.hexcol(col); q.inputs["Emission Color"].default_value = S.hexcol(col); mt["no_haze"] = True; o.data.materials.clear(); o.data.materials.append(mt); d.root.location = (0, SY, 0); ST["num"][n] = (o, q.inputs["Emission Strength"], S.hexcol(col))
    k.root.location = (0, SY, 0); ST["lamp"] = S.point((0, SY + 2.6, 3.6), "#ffffff", 0, 1.0)


def eclipse():
    m = Mat("eclipse2", "#7a2cff", "#efe4ff"); x, y, z, *_ = m.xyz(); V, T = m.val(), m.val(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", z, z))); an = m.f("ARCTAN2", z, x); n = m.noise(m.f("MULTIPLY", m.f("COSINE", an), 1.6), m.f("MULTIPLY", m.f("SINE", an), 1.6), m.f("SUBTRACT", r, T), 1.7, 4); R = .40; out = m.f("SUBTRACT", 1, m.f("MULTIPLY", m.f("SUBTRACT", r, R), 1 / (1 - R)), True); glow = m.f("MULTIPLY", m.step(r, R - .01, R + .004), m.f("ADD", m.f("POWER", out, 6), m.f("MULTIPLY", m.f("POWER", out, 1.8), m.step(n, .42, .75)))); dark = m.step(r, R + .004, R - .01)
    e = m.n("Emission"); L = m.nt.links.new; mx = m.n("Mix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = m.color; mx.inputs[7].default_value = m.hot; L(m.step(r, R + .06, R), mx.inputs[0]); L(mx.outputs[2], e.inputs[0]); L(m.f("MULTIPLY", glow, 4.2), e.inputs[1]); t = m.n("BsdfTransparent"); s = m.n("MixShader"); L(m.f("MULTIPLY", m.f("MAXIMUM", glow, dark, True), V, True), s.inputs[0]); L(t.outputs[0], s.inputs[1]); L(e.outputs[0], s.inputs[2]); o = m.n("OutputMaterial"); L(s.outputs[0], o.inputs[0])
    ob = obj("eclipse", [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], m.m, False); ob.scale = (100,) * 3; ob.location = (0, 255, 92); ST["eclipse"] = (ob, V, T)


def crowd(rng):
    kinds = [[LG.merged("citizen%d%s" % (i, p), LG.citizen, i, r, l, mo) for p, r, l, mo in (("a", "stand", "stand", ""), ("b", "up", "up", "open"), ("c", "point", "belly", "open"))] for i in range(10)]; ST["crowd"] = []
    def one(x, y, yaw): i = rng.randrange(10); o = S._link(bpy.data.objects.new("citizen", kinds[i][0])); z = rng.uniform(.86, 1.02); o.scale = (z, z, z); ST["crowd"].append((o, x + rng.uniform(-.3, .3), y + rng.uniform(-.35, .35), math.radians(yaw) + rng.uniform(-.2, .2), i, rng.uniform(0, 6.3), rng.random(), rng.uniform(4.4, 6.0)))
    for s in (-1, 1):
        for r in range(4):
            for c in range(13): one(s * (9.6 + r * 2.7), -9.5 + c * 2.75, 90 * s + (18 if s > 0 else -18) * (1 if c > 6 else -.4))          # they look at the middle
    for r in range(2):
        for s in (-1, 1):
            for c in range(5): one(s * (8.4 + c * 2.6), 29 + r * 2.8, 180)
    ST["ckinds"] = kinds


def guards(rng):
    a = [LG.merged("guard%d" % i, LG.knight, False, "sword", "stand", i != 1, False, SKN) for i, SKN in enumerate(("#e6b893", "#a9724c", "#f0c8a6"))]; b = [LG.merged("guardk%d" % i, LG.knight, False, "knee", "knee", i != 1, True, SKN) for i, SKN in enumerate(("#e6b893", "#a9724c", "#f0c8a6"))]; c = [LG.merged("guards%d" % i, LG.knight, False, "stand", "stand", i != 1, False, SKN) for i, SKN in enumerate(("#e6b893", "#a9724c", "#f0c8a6"))]; sw = LG.merged("sword", LG.blade); ST["guards"], ST["gk"] = [], (a, b, c)
    for r in range(2):
        for i in range(12):
            x = (i - 5.5) * 2.75; x += 1.3 * (1 if x > 0 else -1); y = -8.4 - r * 3.1; q = rng.randrange(3); o = S._link(bpy.data.objects.new("guard", a[q])); w = S._link(bpy.data.objects.new("gsword", sw)); ST["guards"].append((o, w, x, y, q, rng.random(), len(ST["guards"])))


def build(rng):
    import world as WD
    S.plane("ground", -900, -900, 900, 900, 0, paving()); walls(); flames(rng); stone(); crowd(rng); guards(rng); eclipse()
    ST["shades"] = LG.Shadows([(3.4, 9.5, 180)] + [(x + rng.uniform(-.25, .25), 12.6 + r * 3.5 + (.9 if x in (-3, 3) else 0), 180) for r in range(8) for x in (0, -3, 3, -6, 6)][:39], rng)
    WD.STATE.update(men=[], home=[], rocks=[], rain=[], drops=[], side=type("V", (), {"default_value": 0})())


def update(t, a):
    ez = lambda u: max(0, min(1, u)) ** 2 * (3 - 2 * max(0, min(1, u))); ST["T"].default_value = t * 2.4; dark = a.get("dim", 0)
    for i, (o, L) in enumerate(ST["torch"]): o.scale = (1, 1, 1 + .16 * math.sin(t * 13 + i * 2)); L.data.energy = (260 + 520 * dark) * (1 + .12 * math.sin(t * 17 + i)) * (1 - a.get("out", 0)); o.hide_render = a.get("out", 0) > .5
    son, num, gl = a.get("stone", 1), int(round(a.get("num", 0))), a.get("glow", 1)
    for o in ST["stone"]: o.hide_render = not son
    col = (.30, .42, 1, 1)
    for n, (o, e, c) in ST["num"].items(): on = son and n == num; o.hide_render = not on; e.default_value = 5.5 * gl; col = c if on else col
    ST["veincol"].default_value = col; ST["vein"].default_value = (1.2 if num == 0 else .35 if num == 1 else 1.0 + 1.3 * gl) * (1 + .15 * math.sin(t * 3)); ST["lamp"].data.color = col[:3]; ST["lamp"].data.energy = son * ({100: 520, 20: 380, 1: 70, 2: 460}.get(num, 90)) * (gl if num else 1)
    for o in ST["carpet"]: o.hide_render = not a.get("carpet", 1)
    ppl, ch, la = a.get("people", 1), a.get("cheer", 0), a.get("laugh", 0)
    for o, x, y, yaw, i, ph, r, sp in ST["crowd"]:
        up, pt = ch > r * .9 + .05, la > r * .9 + .05; o.hide_render = not ppl; w = math.sin(t * sp + ph); k = ST["ckinds"][i][(1 if math.sin(t * 1.7 + ph * 3) > -.72 else 0) if up else (2 if math.sin(t * 1.3 + ph * 2) > -.5 else 0) if pt else 0]          # (motion 2026-12-29) arms go up and down again, laughing people rock, waiting people shift and look about
        if o.data != k: o.data = k
        h = abs(w); g = max(0, math.sin(t * .55 + ph * 1.7)) ** 6; z0 = ST.setdefault("cz", {}).setdefault(o.name, o.scale[0]); sq = 1 + (.05 * (h - .4) if up else 0); o.scale = (z0 / sq ** .5, z0 / sq ** .5, z0 * sq)
        o.location = (x, y, .75 * h ** .8 if up else .13 * abs(math.sin(t * sp * 1.6 + ph)) if pt else 0)
        o.rotation_euler = ((.05 * w, .07 * math.sin(t * sp * .5 + ph), yaw + .10 * w) if up else (-.12 + .13 * math.sin(t * sp * 1.6 + ph), .05 * math.sin(t * 2 + ph), yaw + .22 * math.sin(t * 1.1 + ph)) if pt else (.018 * math.sin(t * 1.9 + ph), .035 * math.sin(t * .8 + ph), yaw + .08 * math.sin(t * .8 + ph) + .45 * g * (1 if r > .5 else -1)))
    A, B, C = ST["gk"]; sw, kn, mr = a.get("sword", 0), a.get("kneel", 0), a.get("march")
    for o, w, x, y, q, r, i in ST["guards"]:
        o.hide_render = w.hide_render = not a.get("guards", 1); late = abs(x) / 17 * .75 + r * .22; d = max(0, min(1, (sw * 1.9 - late) / .55)); k_ = kn * 1.9 - late; kneel = k_ > .35; k = (B if kneel else C if d > .02 else A)[q]; f = 1 - d * d
        if o.data != k: o.data = k
        yaw, z = 0, 0
        if mr is not None: x, y, yaw = (i % 6 - 2.5) * 2.35, mr + 5.0 + (i // 6) * 3.0, math.pi; z = .16 * abs(math.sin(math.pi * t / .5))
        z -= (1.12 if kneel else 0) * 1.0 - (.28 * math.exp(-max(0, k_ - .35) * 9) if kneel else 0); o.location = (x, y, z); o.rotation_euler = (-.10 if kneel else 0, 0, yaw); c, s = math.cos(yaw), math.sin(yaw); px, py = 1.05, 1.0 + .5 * d; w.location = (x + c * px - s * py, y + s * px + c * py, z * (1 - min(1, d * 4)) + .1 + 2.65 * f + (.10 if d > .98 else 0)); w.rotation_euler = (-math.pi / 2 * min(1, d * 1.15) - .08, 0, yaw + r * d)
    ST["shades"].set(a.get("shades", 0), t, move=(0, a.get("shade_y", 0))); o, V, T = ST["eclipse"]; e = a.get("eclipse", 0); o.hide_render = e < .01; V.default_value = e; T.default_value = t * .25; o.scale = (100 * (.7 + .3 * ez(e)),) * 3; fy = a.get("steps")
    for i, o in enumerate(ST["steps"]): y = o.location.y; on = fy is not None and y > fy + .4; age = (y - fy) / 7 if on else 1; o.hide_render = not on or age >= 1; q = 1.15 * (1 - age) ** .6 if on and age < 1 else .01; o.scale = (q, q, q * 1.2)
