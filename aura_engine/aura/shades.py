"""The hero's own army: hundreds of dark knights with burning eyes rise out of the ground behind the hero, giants at the back. And the villain's burning chains. Colours: cast.py.
Used by war.py. aura values: shades = film second when the army starts to rise (0 = not there), sink = second when it goes down again, chain = 0..1 how far the chains have flown, melt = 0..1 how much of them has burnt away."""
import math, random
import bpy, numpy as np
import cast
import gearlib as G
import people as P
import sets as S
from people import tube
TAU = math.tau; ST = {}


def mats(W):
    """Black armour with violet fire inside, violet light round every edge, eyes that shine through the mist."""
    def ghost(name, dark, light, rim, fire):
        k = W.nodes(name); n = k.noise(1.6, 8); fine = k.noise(9, 7, rough=.65); c = k.ramp(k.f("ADD", k.f("MULTIPLY", n, .6), k.f("MULTIPLY", fine, .4)), dark, light, .34, .66); T = k.n("Value").outputs[0]; ST.setdefault("T", []).append(T)
        lw = k.n("LayerWeight"); lw.inputs[0].default_value = .5; edge = k.f("POWER", lw.outputs["Facing"], 3.0); s = k.n("SeparateXYZ"); k.L(k.co, s.inputs[0]); cb = k.n("CombineXYZ"); k.L(s.outputs[0], cb.inputs[0]); k.L(s.outputs[1], cb.inputs[1]); k.L(k.f("SUBTRACT", k.f("MULTIPLY", s.outputs[2], .55), T), cb.inputs[2]); fl = k.n("TexNoise"); fl.inputs["Scale"].default_value = 1.5; fl.inputs["Detail"].default_value = 6; k.L(cb.outputs[0], fl.inputs["Vector"])
        low = k.step(s.outputs[2], 3.6, -.3); veins = k.f("MULTIPLY", k.step(fl.outputs[0], .52, .72), k.f("ADD", low, .10)); e = k.f("ADD", k.f("MULTIPLY", edge, rim), k.f("MULTIPLY", veins, fire))
        k.b.inputs["Emission Color"].default_value = S.hexcol(cast.tint("#7a2cff")); k.L(e, k.b.inputs["Emission Strength"]); k.bump(fine, .25, .02); return k.end(c, .34, .55)
    eye = bpy.data.materials.new("ghost eyes"); eye.use_nodes = True; eye["no_haze"] = True; b = eye.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = S.hexcol(cast.tint("#b46bff")); b.inputs["Emission Strength"].default_value = 6
    return ghost("ghost dark", cast.tint("#05030a"), cast.tint("#191226"), .75, 2.0), ghost("ghost edge", cast.tint("#0d0818"), cast.tint("#3a2a5c"), 1.15, 1.2), eye


def horns(k, big):
    for s in (-1, 1): tube(k, [(s * .62, 0, 5.1), (s * 1.15, -.05, 5.35), (s * 1.42, -.05, 5.95), (s * 1.30, .05, 6.6)] if big else [(s * .6, 0, 5.05), (s * .95, 0, 5.3), (s * 1.0, 0, 5.75)], .20 if big else .13, .02, GH[1], .5, n=4)


LANE = 92          # so far back goes the free way through the middle of the army (the camera flies there)
def build(W, rng):
    import ghosts as Q
    dark, edge, eye = mats(W); Q.materials(W, ST["T"] if "T" in ST else ST.setdefault("T", [])); simple = lambda me: [me.materials.__setitem__(i, edge if m.name.startswith("ghost steel.0") else eye if m.name.startswith("glow") else dark) for i, m in enumerate(list(me.materials))] and me
    def body(name, kind, big=False): k = G.Gear(name); Q.knight(k, kind, big); me = G._merged(k.root); me.name = name; return me
    near = [body("gs%d" % i, i) for i in range(3)]; giants = [body("gsG0", 0, True), body("gsG2", 2, True)]
    def eyes(name, s0=1.0):          # big simple eyes: the far ones must still shine
        vs, fs = [], []
        for s in (-1, 1): n = len(vs); vs += [(s * (.25 - .17 * s0), .74, 5.26), (s * (.25 + .17 * s0), .74, 5.34), (s * (.25 + .17 * s0), .74, 5.34 + .12 * s0), (s * (.25 - .17 * s0), .74, 5.26 + .11 * s0)]; fs.append((n, n + 1, n + 2, n + 3))
        me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.materials.append(eye); return me
    def join(a, b, name):
        import bmesh
        bm = bmesh.new(); bm.from_mesh(a); n = len(bm.faces); bm.from_mesh(b); bm.faces.ensure_lookup_table(); idx = len(a.materials); me = bpy.data.meshes.new(name)
        for f in bm.faces[n:]: f.material_index = idx
        [me.materials.append(m) for m in a.materials]; me.materials.append(eye); bm.to_mesh(me); bm.free(); return me
    mid = [join(W.lod(m, .22, "gm"), eyes("e1", 1.1), "gmid") for m in near]; far = [join(simple(W.lod(m, .022, "gf")), eyes("e2", 1.5), "gfar") for m in near]
    ST["men"] = []; n = [0, 0, 0]; when = lambda x, y: (lambda r: max(.02, (min(r, 73) - 15) / 14.8) + max(0, r - 73) / 115)(math.hypot(x, y - 6))          # the ground breaks open in a ring that runs just in front of the camera
    for r in range(48):
        y0 = 13 + r * 5.0 + (r // 8) * 5
        for c in range(-46, 47):
            if not c: continue
            lane = y0 < LANE and abs(c) < 3; x0 = math.copysign((3.45 if r % 2 else 4.25) + (abs(c) - 1) * 4.3 + 3 * (abs(c) // 9), c)
            if abs(x0) > 22 + y0 * .95: continue
            v = 0 if lane or y0 < 20 and abs(x0) < 12 else 1 if y0 < 100 and abs(x0) < 62 else 2; q = (r + c + (c > 0)) % 3 if v == 0 else rng.choice((0, 1, 1, 2)); o = S._link(bpy.data.objects.new("shade", (near, mid, far)[v][q])); s = rng.uniform(.95, 1.10); j = (.12, .5) if lane else (.4, .5) if v < 2 else (1.3, 1.5); x, y = x0 + rng.uniform(-1, 1) * j[0], y0 + rng.uniform(-1, 1) * j[1]
            o.scale = (s,) * 3; yaw = math.pi + rng.uniform(-.10, .10) + ((-.38 if x > 0 else .38) if lane and abs(c) == 1 else 0); o.rotation_euler = (0, 0, yaw); o.visible_shadow = v == 0 and abs(c) == 1 and y0 < 60; o.hide_render = True; ST["men"].append((o, x, y, s, when(x, y) + rng.uniform(0, .5 if lane else .40), rng.uniform(.50, .70), rng.random(), yaw)); n[v] += 1
    for i, (x, y, s, d) in enumerate(((-17, 92, 4.4, 1.5), (20, 108, 4.8, 2.3), (-70, 118, 6.2, 4.5), (76, 126, 6.4, 4.7), (3, 165, 9.0, 3.0), (-128, 170, 7.5, 4.9), (134, 178, 7.5, 5.0))):
        o = S._link(bpy.data.objects.new("shade giant", giants[i % 2])); o.scale = (s,) * 3; yaw = math.pi + math.atan2(-x, y + 20) * -.6; o.rotation_euler = (0, 0, yaw); o.hide_render = True; o.visible_shadow = False; ST["men"].append((o, x, y, s, d, 1.9, rng.random(), yaw))
    dirt(W, rng)
    print("SHADES", sum(n), n, "points", [len(m.vertices) for m in near + mid + far + giants])
    ground(); smoke(rng); chains(); pockets()
    ST["lamps"] = []
    for p, e in (((0, 30, 16), 26000), ((-46, 62, 26), 42000), ((46, 66, 26), 42000), ((0, 135, 70), 160000)): l = S.point(p, cast.tint("#7a34ff"), 0, 4.0); l.data.use_shadow = False; l.hide_render = True; ST["lamps"].append((l, e))
    l = S.point((0, 0, 0), cast.tint("#b9a2ff"), 0, 1.5); l.data.use_shadow = False; ST["fly"] = l; ST["on"] = None; l = S.point((3, -3, 15), cast.tint("#7a34ff"), 0, 3.0); l.data.use_shadow = False; ST["scare"] = l


def ground():
    """Violet light that runs through the ground under the army."""
    from power import Mat, obj
    m = Mat("darkfield", cast.tint("#7a2cff"), cast.tint("#e0c8ff")); x, y, z, *_ = m.xyz(); T, R = m.val(), m.val(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", y, y))); n = m.noise(m.f("MULTIPLY", x, .16), m.f("MULTIPLY", y, .16), T, 1.5, 6); vein = m.step(m.f("ABSOLUTE", m.f("SUBTRACT", n, .5)), .035, .0); front = m.step(m.f("ABSOLUTE", m.f("SUBTRACT", r, R)), 9.0, .0); inside = m.step(m.f("SUBTRACT", R, r), -2.0, 6.0)
    a = m.f("ADD", m.f("MULTIPLY", inside, m.f("ADD", m.f("MULTIPLY", vein, .55), m.f("MULTIPLY", n, .22))), m.f("MULTIPLY", front, .8)); a = m.f("MULTIPLY", a, m.step(y, -7.0, 5.0)); o = obj("darkfield", [(-260, -8, 0), (260, -8, 0), (260, 280, 0), (-260, 280, 0)], [(0, 1, 2, 3)], m.done(a, m.f("MULTIPLY", vein, .25), 1.7), False); o.location = (0, 6, .10); o.hide_render = True; ST["field"] = (o, T, R)


def smoke(rng):
    from power import Mat, obj
    m = Mat("darksmoke", cast.tint("#4a16a8"), cast.tint("#a06bff")); x, y, z, *_ = m.xyz(); T, V = m.val(), m.val(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", z, z))); g = m.n("ObjectInfo").outputs["Random"]; n = m.noise(m.f("ADD", m.f("MULTIPLY", x, 1.3), m.f("MULTIPLY", g, 37)), m.f("MULTIPLY", g, 11), m.f("SUBTRACT", m.f("MULTIPLY", z, 1.3), T), 1.3, 6)
    a = m.f("MULTIPLY", m.f("MULTIPLY", m.step(r, 1.0, .15), m.step(n, .36, .72)), V); mt = m.done(m.f("MULTIPLY", a, .42), m.f("MULTIPLY", n, .35), 1.0); ST["smoke"] = []; ST["smokeV"], ST["smokeT"] = V, T; base = None
    for i in range(46):
        y = 9 + 110 * (i / 46) ** 1.3 + rng.uniform(-3, 3); x = rng.uniform(-1, 1) * (16 + y * .75); s = rng.uniform(5, 9) * (1 + y / 70)
        o = obj("darksmoke", [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], mt, False) if base is None else S._link(bpy.data.objects.new("darksmoke", base)); base = o.data; o.hide_render = True; o.visible_shadow = False; ST["smoke"].append((o, x, y, s, rng.uniform(-1, 1), .05 + max(0, math.hypot(x, y) - 20) / 20))


def pockets():
    """Violet light that pours out of the pockets when the hands come out."""
    from power import Mat, turned
    m = Mat("pocketlight", cast.tint("#7a2cff"), cast.tint("#e9d8ff")); x, y, z, *_ = m.xyz(); T, V = m.val(), m.val(); n = m.noise(m.f("MULTIPLY", x, 2.2), m.f("MULTIPLY", y, 2.2), m.f("SUBTRACT", m.f("MULTIPLY", z, 1.6), T), 1.5, 5); q = m.f("SUBTRACT", 1, m.facing())
    a = m.f("MULTIPLY", m.f("MULTIPLY", m.f("POWER", m.f("SUBTRACT", 1, z, True), 1.7), m.f("MULTIPLY", m.f("MULTIPLY", q, m.step(z, .0, .22)), m.step(n, .25, .65))), V); mt = m.done(a, m.f("MULTIPLY", m.step(z, .35, .0), .6), 2.6); ST["pocket"] = [(turned("pocketlight", [(0, .36), (.3, .46), (.65, .62), (1, .80)], mt, 40), s) for s in (-1, 1)]; ST["pocketV"], ST["pocketT"] = V, T
    l = S.point((0, 0, 0), cast.tint("#8a4dff"), 0, .5); l.data.use_shadow = False; ST["pocketL"] = l


# ------------------------------------------------------------------------------------------------ stones and earth that fly when a knight breaks out
def dirt(W, rng):
    men = [m for m in ST["men"] if m[3] < 2 and abs(m[1]) < 14 and m[2] < LANE + 4]; n = 26; R = np.random.RandomState(4); N_ = len(men) * n; k = W.nodes("dirt"); c = k.ramp(k.noise(5, 6), "#0c0910", "#3a2f36", .3, .7); k.bump(k.noise(9, 5), .6, .05); m = k.end(c, .9, 0)
    oc = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float); F = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]; a = R.uniform(0, TAU, N_); sp = R.uniform(1.2, 5.5, N_); size = .05 + .24 * R.rand(N_) ** 2.6
    st = dict(p0=np.repeat(np.array([(q[1], q[2], 0) for q in men]), n, 0) + np.stack([np.cos(a) * .9, np.sin(a) * .9, np.zeros(N_)], 1), v=np.stack([np.cos(a) * sp, np.sin(a) * sp, R.uniform(6, 17, N_)], 1), t=np.repeat([q[4] for q in men], n) + R.uniform(-.02, .22, N_), s=size, tpl=oc * R.uniform(.55, 1.3, (N_, 6, 1)), w=R.uniform(-9, 9, (N_, 2)))
    me = bpy.data.meshes.new("dirt"); me.from_pydata([((q % 2) * 60 - 30, (q // 2 % 2) * 120 - 5, (q // 4 % 2) * 12) for q in range(N_ * 6)], [], [tuple(i * 6 + q for q in f) for i in range(N_) for f in F]); me.materials.append(m); o = S._link(bpy.data.objects.new("dirt", me)); o.location = (0, 0, -900); ST["dirt"] = (o, st)


def throw_dirt(q):
    o, d = ST["dirt"]; t = q - d["t"]; on = (t > 0) & (t < 1.9); o.location = (0, 0, 0 if on.any() else -900)
    if not on.any(): return
    t = np.clip(t, 0, 2)[:, None]; p = d["p0"] + d["v"] * t; p[:, 2:] -= 15 * t ** 2; s = d["s"] * on * np.clip((1.9 - t[:, 0]) * 3, 0, 1); a, b = (d["w"] * t).T; ca, sa, cb, sb = np.cos(a), np.sin(a), np.cos(b), np.sin(b); x, y, z = np.moveaxis(d["tpl"], 2, 0); x, y = x * ca[:, None] - y * sa[:, None], x * sa[:, None] + y * ca[:, None]; y, z = y * cb[:, None] - z * sb[:, None], y * sb[:, None] + z * cb[:, None]
    me = o.data; me.vertices.foreach_set("co", (np.stack([x, y, z], 2) * s[:, None, None] + p[:, None]).astype(np.float32).ravel()); me.update(); me.update_tag(); o.update_tag()


# ------------------------------------------------------------------------------------------------ Nox's hands: black gloves with real fingers, burning shackles, lightning
def gloves(b, look=None):
    """Once, after the arms can bend: the old round hands disappear in the sleeve, the gloves hang on the same place."""
    import ghosts as Q
    ST["glove"] = []; b.last = None
    for i, x in enumerate(b.limbs):
        if not x[1].endswith("Arm"): continue
        p = x[3]; low = p[:, 2] < -.66; p[low, 2] = -.64; p[low, :2] *= .45
        if not any(s == (1 if x[1][0] == "R" else -1) for _, s, _ in ST["glove"]):
            s = 1 if x[1][0] == "R" else -1; g = Q.Glove(x[6], s, look); k = G.Gear("shackle"); k.torus(.50, .085, (0, 0, -.60), "#2a0d08", seg=36, ring=10); k.torus(.50, .05, (0, 0, -.50), "#2a0d08", seg=36, ring=8); k.torus(.50, .05, (0, 0, -.70), "#2a0d08", seg=36, ring=8); [k.sphere(.07, (.58 * math.cos(a), .58 * math.sin(a), -.60), "#2a0d08") for a in [TAU * j / 8 for j in range(8)]]; me = G._merged(k.root); me.materials.clear(); me.materials.append(ST["chain"].data.materials[0]); o = bpy.data.objects.new("shackle", me); bpy.context.scene.collection.objects.link(o); o.parent = x[6]; ST["glove"].append((g, s, o))
    m = bpy.data.materials.new("handbolt"); m.use_nodes = True; m["no_haze"] = True; n = m.node_tree.nodes["Principled BSDF"]; n.inputs["Base Color"].default_value = (0, 0, 0, 1); n.inputs["Emission Color"].default_value = S.hexcol(cast.tint("#b79aff")); n.inputs["Emission Strength"].default_value = 7; me = bpy.data.meshes.new("handbolt"); nb = 2 * NB * BP; me.from_pydata([((q % 2) * 8 - 4, (q // 2 % 2) * 20 - 6, (q // 4 % 2) * 14) for q in range(nb * 3)], [], [(i * 3 + j, i * 3 + (j + 1) % 3, i * 3 + 3 + (j + 1) % 3, i * 3 + 3 + j) for c in range(2 * NB) for i in range(c * BP, c * BP + BP - 1) for j in range(3)]); me.materials.append(m); o = S._link(bpy.data.objects.new("handbolt", me)); o.location = (0, 0, -900); ST["bolt"] = o; ST["boltL"] = []
    for _ in range(2): l = S.point((0, 0, 0), cast.tint("#9a62ff"), 0, .25); l.data.use_shadow = False; ST["boltL"].append(l)


NB, BP = 11, 9          # lightning cords per hand, points per cord
ease = lambda u: (lambda u: u * u * (3 - 2 * u))(max(0, min(1, u)))
def fingers(t, a):
    """slide = film second when the hand starts to leave the pocket, open = when it opens, back = when it goes in again."""
    from mathutils import Vector
    sl, op, bk = a.get("slide", 1e9), a.get("open", 1e9), a.get("back", 1e9); full = ease((t - op) / .5) * (1 - ease((t - bk) / .35)); ch = (a.get("chain", 0) > .5 or a.get("throw", 1e9) + .25 < t) * (1 - max(0, a.get("melt", 0))); pts = []
    for g, s, sh in ST.get("glove", ()):
        cu = []
        for i in range(4):
            c = .34 + .05 * i; c += (.62 - .06 * i - c) * ease((t - sl - .5) / .6); c += ((-.06 - .02 * i) - c) * ease((t - op - .11 * (3 - i)) / .38); c += .035 * math.sin(t * 2.3 + i * 1.1) * (t > sl) + .03 * full * math.sin(t * 31 + i * 2); cu.append(c + ((.34 + .05 * i) - c) * ease((t - bk) / .4))
        g.set(cu, .15 + 1.25 * full, .55 - .50 * full); g.palm.rotation_euler = (0, 0, -s * math.radians(a.get("roll", 0)) * ease((t - op + .55) / .7) * (1 - ease((t - bk) / .5))); k_ = .80 + .20 * ease((t - sl - .3) / .6) * (1 - ease((t - bk - .2) / .4)); g.palm.scale = (k_,) * 3; sh.scale = (max(.001, min(1, ch * 1.3)) if ch > .02 else .001,) * 3; pts.append((g, s))
    o = ST.get("bolt")
    if o is None: return
    v = full * a.get("spark", 1); o.location = (0, 0, 0 if v > .02 else -900)
    for l in ST["boltL"]: l.data.energy = 0
    if v <= .02: return
    f = int(t * 24 / 2); rg = np.random.RandomState(f * 7 + 1); co = []
    for h, (g, s) in enumerate(pts):
        M = world_of(g.palm); T_, c = g.tips(M) if False else tips(g, M); c = np.array(c); T_ = [np.array(q) for q in T_]; up = np.array((0, 0, 1.0)); ends = [(T_[i], T_[i + 1]) for i in range(3)] + [(T_[4], T_[0])] + [(c, T_[i]) for i in range(5)] + [(c, c + rg.normal(0, .45, 3) + up * .3) for _ in range(2)]
        for p0, p1 in ends[:NB]:
            q = np.linspace(0, 1, BP)[:, None]; L_ = np.linalg.norm(p1 - p0) + 1e-6; P_ = p0 + (p1 - p0) * q + rg.normal(0, .13, (BP, 3)) * L_ * np.sin(q * math.pi) + up * .10 * np.sin(q * math.pi) * L_; w = (.006 + .010 * rg.rand()) * (rg.rand() < .30 + .70 * v) * (1 - .6 * q); d = (p1 - p0) / L_; s1 = np.cross(d, (.3, .2, 1)); s1 /= np.linalg.norm(s1) + 1e-6; s2 = np.cross(d, s1); co.append(np.stack([P_ + (s1 * math.cos(k * TAU / 3) + s2 * math.sin(k * TAU / 3)) * w for k in range(3)], 1).reshape(-1, 3))
        ST["boltL"][h].location = Vector(c) + Vector((0, -.25, .35)); ST["boltL"][h].data.energy = 16 * v * (.6 + .8 * rg.rand())
    me = o.data; me.vertices.foreach_set("co", np.concatenate(co).astype(np.float32).ravel()); me.update(); me.update_tag(); o.update_tag()


def tips(g, M):
    """Fingertips and palm in the world (the glove hangs on `bend_b`, its own turn is already in M)."""
    from mathutils import Matrix, Vector
    out = []
    for ch in g.f:
        Q = M.copy()
        for o, ln in ch: Q = Q @ Matrix.Translation(o.location) @ o.rotation_euler.to_matrix().to_4x4()
        out.append(Q @ Vector((0, 0, -ch[-1][1])))
    return out, M @ Vector((-g.s * .30, 0, -1.0))


# ------------------------------------------------------------------------------------------------ the king's chains
N, SEG, RING = 58, 10, 6
def chains():
    m = bpy.data.materials.new("hot chain"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = S.hexcol("#2a0d08"); b.inputs["Metallic"].default_value = .8; b.inputs["Roughness"].default_value = .35; b.inputs["Emission Color"].default_value = S.hexcol(cast.heat("#ff3208")); ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 3.2; ns.inputs["Detail"].default_value = 5; nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], ns.inputs["Vector"])
    r = nt.nodes.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value = .40; r.inputs["From Max"].default_value = .70; r.inputs["To Min"].default_value = .25; r.inputs["To Max"].default_value = 5.5; nt.links.new(ns.outputs[0], r.inputs["Value"]); nt.links.new(r.outputs[0], b.inputs["Emission Strength"])
    T = np.array([[(1.0 + .0 * j) * math.cos(TAU * i / SEG) * (1.55 if False else 1) for i in range(SEG)] for j in range(RING)]); tpl = []
    for i in range(SEG):
        a = TAU * i / SEG; cx, cz = math.cos(a) * .62, math.sin(a)
        for j in range(RING): q = TAU * j / RING; tpl.append((cx * (1 + .30 * math.cos(q)), .22 * math.sin(q), cz * (1 + .22 * math.cos(q))))          # z = along the chain
    ST["tpl"] = np.array(tpl, np.float32); fs = [(l * SEG * RING + i * RING + j, l * SEG * RING + ((i + 1) % SEG) * RING + j, l * SEG * RING + ((i + 1) % SEG) * RING + (j + 1) % RING, l * SEG * RING + i * RING + (j + 1) % RING) for l in range(2 * N) for i in range(SEG) for j in range(RING)]
    me = bpy.data.meshes.new("chain"); me.from_pydata([((q % 2) * 40 - 20, (q // 2 % 2) * 60 - 40, (q // 4 % 2) * 40 - 5) for q in range(2 * N * SEG * RING)], [], fs); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = S._link(bpy.data.objects.new("king chain", me)); o.hide_render = True; ST["chain"] = o; ST["clamp"] = S.point((0, 0, 0), cast.heat("#ff3a10"), 0, .8); ST["clamp"].data.use_shadow = False


def world_of(o):
    """Where an object really is in this picture (matrix_world is still the one of the picture before)."""
    M = o.matrix_basis.copy()
    while o.parent: M = o.parent.matrix_basis @ o.matrix_parent_inverse @ M if o.parent else M; o = o.parent
    return M


def hand(who, side, z):
    from mathutils import Vector
    key = who + side
    if key not in ST: ST[key] = next(o for o in bpy.data.objects if o.name.startswith("bend_b") and o.parent.parent.name.startswith("%s_%s Arm" % (who, side)))
    return np.array(world_of(ST[key]) @ Vector((0, 0, z)))


def pose(fr, rigs):
    """Blender moves the people only after this code ran (and never on these copies while it draws a film): put king and Nox where this picture has them."""
    for n in (cast.BAD, cast.HERO):
        if n not in rigs: continue
        st, rig = fr["actors"][n], rigs[n]; q = rig["root"]; q.location = st["loc"]; q.rotation_euler = (0, 0, st["yaw"])
        if "scale" in st: q.scale = (st["scale"],) * 3
        for part, e in st["joints"].items(): j = rig["joints"][part]; j.rotation_euler = e


def late(t, a, fr, rigs):
    """After the people have their pose: the chains hang between the king's fist and Nox's wrists."""
    from mathutils import Matrix, Vector
    if cast.HERO not in rigs: return
    if a.get("chain") or a.get("throw") or a.get("pocket") or a.get("slide"): pose(fr, rigs)
    fingers(t, a)
    sl = a.get("slide", 1e9); up = (.62 if cast.HERO == "nox" else 0) * ease((t - sl) / .85) * (1 - ease((t - sl - 1.15) / .55))          # the shoulders lift the hands straight up out of the pockets
    for side in ("Left Arm", "Right Arm"):
        j = rigs[cast.HERO]["joints"][side]; z = ST.setdefault("z" + side, j.location.z); j.location.z = z + up
    v = a.get("pocket", 0); ST["pocketV"].default_value = v; ST["pocketT"].default_value = t * 3.2; ST["pocketL"].data.energy = 160 * v * (1 + .2 * math.sin(t * 27))
    if v > .01:
        if "torso" not in ST: ST["torso"] = bpy.data.objects[cast.HERO + "_Torso"]
        M = world_of(ST["torso"])
        for ob, s in ST["pocket"]: ob.location = M @ Vector((s * 1.26, .24, -.78)); ob.scale = (.85, .85, 2.6 * min(1, v)); ob.hide_render = False
        ST["pocketL"].location = M @ Vector((-1.7, 1.3, .2))
    else:
        for ob, s in ST["pocket"]: ob.hide_render = True
    u = a.get("chain", 0) or (max(0, min(1, (t - a["throw"]) / .27)) if a.get("throw") else 0); o = ST["chain"]; o.hide_render = False; o.location = (0, 0, -900 if u <= .01 else 0); ST["clamp"]          # never hidden: once hidden for some pictures, Blender did not draw it again
    ST["clamp"].data.energy = 0
    if u <= .01 or cast.BAD not in rigs: return
    A = hand(cast.BAD, "Right", -1.0); co = []; tpl = ST["tpl"]; melt = max(0, min(1, a.get("melt", 0))); rg = random.Random(7)
    for c, side in enumerate(("Right", "Left")):
        B = hand(cast.HERO, side, -.72); B = A + (B - A) * min(1, u); D = np.linalg.norm(B - A); sag = (.05 + .10 * (1 - min(1, u))) * D * (1 - .8 * a.get("tight", 0)); sw = (1 - .75 * a.get("tight", 0)) * (.9 if u < 1 else .35)
        q = np.linspace(0, 1, N + 1); P_ = A + (B - A) * q[:, None]; bell = 4 * q * (1 - q); P_[:, 2] -= sag * bell; P_[:, 0] += bell * sw * np.sin(q * 11 - t * 21 + c * 2) * (1.0 + D * .02) + (c - .5) * bell * 1.6; P_[:, 2] += bell * sw * .8 * np.sin(q * 9 - t * 17 + c)
        for i in range(N):
            a_, b_ = P_[i], P_[i + 1]; d = b_ - a_; ln = np.linalg.norm(d) + 1e-6; d /= ln; s1 = np.cross(d, (0, 0, 1.0)); s1 /= np.linalg.norm(s1) + 1e-6; s2 = np.cross(d, s1); w = .34 - .20 * q[i]          # big links at the king's fist, small ones at Nox
            if i % 2: s1, s2 = s2, -s1
            gone = max(0, 1 - max(0, melt * 1.5 - (1 - q[i]) * .4 - rg.random() * .25) * 4); L_ = ln * .74 * gone; w *= gone; co.append((a_ + b_) / 2 + tpl[:, :1] * s1 * w + tpl[:, 1:2] * s2 * w * 1.3 + tpl[:, 2:] * d * L_)
    me = o.data; me.vertices.foreach_set("co", np.concatenate(co).astype(np.float32).ravel()); me.update(); me.update_tag(); o.update_tag()
    if u > .8: ST["clamp"].location = (hand(cast.HERO, "Right", -.8) + hand(cast.HERO, "Left", -.8)) / 2 + np.array((0, -1.4, .2)); ST["clamp"].data.energy = 420 * (1 - melt) * (1 + .25 * math.sin(t * 31))


def update(t, a, cam, target):
    t0, sink = a.get("shades", 0), a.get("sink", 0); on = t0 > 0 and t >= t0 and target[1] > cam[1]; field, T, R = ST["field"]
    for v in ST["T"]: v.default_value = t * .9
    ST["scare"].data.energy = 9000 * a.get("scare", 0) * (1 + .2 * math.sin(t * 23)); ST["scare"].hide_render = not a.get("scare")
    if on != ST["on"] and not on:
        for o, *_ in ST["men"]: o.hide_render = True
        for o, *_ in ST["smoke"]: o.hide_render = True
        for l, _ in ST["lamps"]: l.hide_render = True
    ST["on"] = on; field.hide_render = not on
    if not on: ST["fly"].data.energy = 0; ST["dirt"][0].location = (0, 0, -900); return
    q = t - t0; down = lambda rnd: max(0, min(1, (t - sink - rnd * .45) / .75)) if sink else 0; gone = down(.6)
    for o, x, y, s, d, ln, rnd, yaw in ST["men"]:
        u = max(0, min(1, (q - d) / ln)); u = 1 - (1 - u) ** 3; w = down(rnd); u *= 1 - w * w; o.hide_render = u <= .005
        if u > .005: h = 10.2; o.location = (x, y, -h * s * (1 - u) + (.03 * s * math.sin(t * 1.5 + rnd * 40) if u > .98 else 0))
        if u > .98 and a.get("stomp"): z = (t - a["stomp"]) / .34; o.location[2] += .95 * s * ease(z + 1) * (1 if z < -.25 else max(0, -z / .25) ** .5 if z < 0 else 0)          # up together, down together
        if u > .005 and y < LANE + 4 and s < 3: k = 1 - min(1, max(0, (q - d - .10) / .75)); o.rotation_euler = (-.50 * k * k, 0, yaw + (rnd - .5) * .8 * k * k)          # comes out bent forward, then stands up straight
    T.default_value = t * .35; R.default_value = (min(q, 3.92) * 14.8 + max(0, q - 3.92) * 115 + 18) * (1 - gone) if not sink else 300 * (1 - gone); throw_dirt(q); ST["fly"].location = (cam[0] * .6, cam[1] + 3.5, cam[2] + 2.6); ST["fly"].data.energy = 2600 * max(0, a.get("fly", 0)); full = min(1, q / .5) * (1 - gone)
    for l, e in ST["lamps"]: l.hide_render = False; l.data.energy = e * full * (1 + .08 * math.sin(t * 19))
    ST["smokeV"].default_value = 1 - gone; ST["smokeT"].default_value = t * .55
    from mathutils import Vector
    face = (Vector(target) - Vector(cam)).to_track_quat("-Z", "Y") @ Vector((1, 0, 0)); yaw = math.atan2(face.y, face.x)
    for o, x, y, s, v, d in ST["smoke"]: k = max(0, min(1, (q - d) / .9)); o.hide_render = k <= .01 or gone > .98; o.location = (x + v * 1.2 * q, y, .5 + s * .32); o.rotation_euler = (0, 0, yaw); o.scale = (s * 1.5 * (.4 + .6 * k), 1, s * .62 * (.3 + .7 * k))
