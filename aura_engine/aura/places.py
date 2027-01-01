"""Everyday places for Aura films.  WORLD = one of NAMES, or with "_night" behind it.
  school   a long school corridor with lockers, along y          | classroom  blackboard, desks, x +-14, y -10 to 11 | bedroom  x +-12, y +-10 | kitchen  x +-14, y -9 to 11 | mansion  big red hall with gold, x +-17, y -11 to 13
  street   a city street along y, shops, lamps, towers far away  | rooftop    a flat roof high over the city, x +-20, y -34 to 20 | forest  tall trees, a clear path along y | snow  the same forest in snow | ruins  an old temple, broken pillars, moon | dungeon  a long stone hall, torches, red banners, a throne at y -50 | sky  a flying island above the clouds | void  nothing but a dark mirror floor
Rooms have a ceiling: people up to scale 1.8 there, giants outside. aura values: dim 0-1 (all lamps go out too), rain 1 / 0 hanging / 2 none (outside), sky (the sky tears open)."""
import importlib.util, math, os, random
NAMES = ("school", "classroom", "bedroom", "kitchen", "mansion", "street", "rooftop", "forest", "snow", "ruins", "dungeon", "sky", "void"); ROOMS = NAMES[:5]; ST = {}
CLEAR = dict(school=(8, 55), classroom=(13, 9), bedroom=(11, 9), kitchen=(13, 8.5), mansion=(16, 10.5))          # how far people can stand from the middle (x, y)


def split(name): return (name[:-6], True) if name.endswith("_night") else (name, False)
def known(name): return split(name)[0] in NAMES


def look(name, LOOK, C):
    """Light and colours. Called by world.choose after dusk / night / storm."""
    import sets as S
    base, night = split(name); ST.update(base=base, night=night); C["place"] = "places"
    if base in ROOMS:
        q = S.LOOKS[("hall" if base in ("school", "classroom") else "room") + ("_night" if night else "")]; amb = q["ambient"]
        LOOK.update(exposure=q["exposure"] + (.12 if night else -.05), sat=1.12, contrast=.10, bloom=.6, bloom_threshold=.9, bloom_size=.6, haze=None, dof=q["dof"], sun=dict(energy=0.0, elev=40., az=150., color="#ffffff", angle=3.), lights=q["lights"], night=night, ambient=dict(color=amb["color"], strength=amb["strength"] * .8)); C.update(amb=amb["color"], amb_s=amb["strength"] * .8, haze="#000000")
    elif base == "void":
        LOOK.update(exposure=.15, haze=None, sun=dict(energy=3.2, elev=34., az=205., color="#f4ecff", angle=3.), ambient=dict(color="#5560a8", strength=.35)); C.update(amb="#5560a8", amb_s=.35)
    else:
        LOOK["sun"] = dict(LOOK["sun"], az=205., elev=34.); LOOK.update(exposure=LOOK["exposure"] + .10)          # light from the front: faces read
        h = dict(street=(70., 200., .7), rooftop=(70., 260., .85), forest=(26., 70., .88), snow=(30., 90., .86), ruins=(50., 130., .8), dungeon=(40., 90., .85), sky=(60., 160., .8))[base]; LOOK["haze"] = dict(color=C["haze"], start=h[0], scale=h[1], max=h[2])


def _shelf(loc, yaw):
    import bpy, sets as S
    B = S.Batch("shelf"); w = S.mat("shelf_wood", "#8a5a36", .6); r = random.Random(5); [B.box((0, 0, z), (4.4, 1.4, .18), w) for z in (.1, 2.1, 4.1, 6.1, 8)]; [B.box((s * 2.2, 0, 4), (.18, 1.4, 8), w) for s in (-1, 1)]
    for z in (.2, 2.2, 4.2, 6.2):
        x = -2.0
        while x < 1.8: t, h = r.uniform(.16, .34), r.uniform(1.0, 1.6); B.box((x + t / 2, .1, z + h / 2), (t, .9, h), S.mat("book%d" % r.randrange(6), ("#b8323f", "#2f5fb0", "#e0a92e", "#3d8b63", "#6b4aa0", "#e8dfcc")[r.randrange(6)], .7)); x += t + .03
    root = bpy.data.objects.new("shelf", None); bpy.context.scene.collection.objects.link(root)
    for o in B.build(): o.parent = root
    root.location, root.rotation_euler = loc, (0, 0, math.radians(yaw)); return root


def _tower(A, M, w, d, h, r, night, dark):
    A.box((0, 0, h / 2), (w, d, h), M(dark)); lit, off = M("#ffd486", emit=2.0 if night else .9), M("#2b3550", .25)
    for z in range(5, int(h) - 2, 5):
        for i in range(int(w // 4)):
            for s in (-1, 1): A.box((-w / 2 + 2.4 + i * 4, s * (d / 2 + .05), z), (1.9, .12, 2.6), lit if r.random() < (.45 if night else .22) else off)
        for i in range(int(d // 4)):
            for s in (-1, 1): A.box((s * (w / 2 + .05), -d / 2 + 2.4 + i * 4, z), (.12, 1.9, 2.6), lit if r.random() < (.45 if night else .22) else off)


def _street(rng, night, S, T):
    import packs as K
    M = T.M; B = S.Batch("street"); S.plane("street_far", -900, -900, 900, 900, -.05, S.mat("far", "#23262f", .9)); wet = S._noise_mat("road", "#23262e", "#343945", scale=3.0, rough=.28, bump=.12)
    B.box((0, 0, 0), (18, 420, .04), wet); [B.box((0, y, .03), (.35, 4, .03), M("#e9e4d2")) for y in range(-200, 200, 9)]; lamps = []
    for s in (-1, 1): B.box((s * 13, 0, .15), (8, 420, .4), M("#6d7080")); B.box((s * 9.1, 0, .2), (.5, 420, .5), M("#8d90a0")); [B.box((s * 13, y, .36), (8, .1, .02), M("#585b69")) for y in range(-200, 200, 6)]
    for i, y in enumerate(range(-176, 130, 26)):
        for s in (-1, 1): K.put("city/building_%s_withoutBase" % "ABCDEFGH"[(i * 3 + (s > 0) * 4) % 8], s * 30, y, .2, 90 * s, 1.0 if abs(y) < 60 else 1.35)
        s = 1 if i % 2 else -1; K.put("city/streetlight", s * 10.4, y + 12, .3, 180 if s < 0 else 0); lamps.append((s * 8, y + 12, 11)); B.box((s * 8.2, y + 12, 11.6), (1.4, .8, .2), M("#ffe2a0", emit=8.0))
    for n, x, y in (("car_taxi", -6.5, 32), ("car_sedan", 6.5, -46), ("car_police", -6.5, -74), ("car_hatchback", 6.5, 66)): K.put("city/" + n, x, y, .9, 0 if x > 0 else 180)
    for n, x, y in (("firehydrant", 10.6, 2), ("trash_A", -14, 9), ("dumpster", 15, -14), ("bench", -14.6, -6), ("trafficlight_A", 10.4, -30), ("box_A", 14, 12)): K.put("city/" + n, x, y, .35, 90 if x < 0 else -90)
    for i in range(26): x = (-1) ** i * rng.uniform(60, 130); _tower(T.At(B, x, rng.uniform(-260, 120)), M, rng.uniform(18, 30), rng.uniform(18, 30), rng.uniform(60, 140), rng, night, rng.choice(("#2a2f45", "#353048", "#26384a")))
    for x in (-60, -22, 20, 58): _tower(T.At(B, x, -235), M, 30, 24, rng.uniform(90, 160), rng, night, "#2a2f45")
    B.build()
    for p in sorted(lamps, key=lambda p: math.hypot(p[0], p[1]))[:6]: S.point(p, "#ffcf87", 1600. if night else 700., .8).data.use_shadow = False


def _roof(rng, night, S, T):
    M = T.M; B = S.Batch("roof"); S.plane("deep", -900, -900, 900, 900, -120, S.mat("deep", "#1b2030", .9)); B.box((0, -7, -60), (42, 56, 120), M("#3a3f52")); B.box((0, -7, 0), (41, 55, .06), S._noise_mat("rooftop", "#3b4050", "#4b5164", scale=2.0, rough=.35, bump=.1))
    for x, y, w, d in ((0, 20.5, 42, 1), (0, -34.5, 42, 1), (20.5, -7, 1, 56), (-20.5, -7, 1, 56)): B.box((x, y, .8), (w, d, 1.6), M("#565c70")); B.box((x, y, 1.7), (w + .4, d + .4, .25), M("#7b8196"))
    for x, y in ((-14, -24), (14, 10), (-15, 12)): B.box((x, y, 1.5), (5, 4, 3), M("#8d93a3")); B.cone((x, y, 3), 1.5, 1.5, .3, M("#22252e"), 14)
    [B.box((13 + a * 2, -25 + b * 2, 2.5), (.3, .3, 5), M("#5c4630")) for a in (-1, 1) for b in (-1, 1)]; B.cone((13, -25, 5), 3.4, 3.4, 6, M("#7a5a3a"), 16); B.cone((13, -25, 11), 3.8, .2, 2.4, M("#4a3a2c"), 16); B.box((-17, -4, 5), (.25, .25, 10), M("#8d93a3")); B.box((-17, -4, 10.2), (.5, .5, .5), M("#ff3b30", emit=6))
    for i in range(46):
        a = rng.uniform(0, 2 * math.pi); d = rng.uniform(64, 210); h = rng.uniform(70, 165); _tower(T.At(B, math.cos(a) * d, -7 + math.sin(a) * d), lambda *q, **k: M(*q, **k), rng.uniform(20, 34), rng.uniform(20, 34), h, rng, night, rng.choice(("#2a2f45", "#353048", "#26384a")))
    obs = B.build(); import bpy
    for o in obs:                                                # the other houses stand on the ground far below
        if o.type == "MESH":
            for v in o.data.vertices:
                if math.hypot(v.co.x, v.co.y + 7) > 45: v.co.z -= 120
    S.point((0, 16, 9), "#ffcf87", 900., 1.0).data.use_shadow = False


def _forest(rng, snow, S, T):
    import packs as K
    g = S._noise_mat("forest_floor", "#dfe8f4" if snow else "#2c3a2a", "#f6faff" if snow else "#4a4a30", scale=.5, rough=.85, bump=.3, detail=7); S.plane("floor", -500, -500, 500, 500, 0, g); B = S.Batch("forest"); B.box((0, 0, .02), (7, 400, .05), S._noise_mat("path", "#c4d0e0" if snow else "#4e4234", "#dbe5f1" if snow else "#63543f", scale=1.2, rough=.9, bump=.2)); B.build()
    A = K.names(); pick = lambda *w: [a for a in A if a.startswith(tuple("forest/" + q for q in w)) and "Single" not in a]; trees, small, n = pick("Tree_Bare") if snow else pick("Tree_1", "Tree_2", "Tree_3", "Tree_4", "Tree_Bare_1"), pick("Rock") if snow else pick("Rock", "Bush", "Grass"), 0
    while n < 230:
        x, y = rng.uniform(-85, 85), rng.uniform(-150, 110)
        if abs(x) < 12 or (abs(x) < 24 and -40 < y < 16): continue
        n += 1; K.put(rng.choice(trees), x, y, 0, rng.uniform(0, 360), rng.uniform(1.0, 2.1))
    for _ in range(220): x = rng.uniform(4.8, 42); q = rng.choice(small); K.put(q, rng.choice((-1, 1)) * x, rng.uniform(-80, 60), 0, rng.uniform(0, 360), rng.uniform(.5, 1.3 if x < 12 else 4.5) / K.size(q))
    if snow:
        for m in {m for q in K.CACHE for me, _ in K.CACHE[q] for m in me.materials}: b = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None); b and [m.node_tree.links.remove(l) for l in list(b.inputs["Base Color"].links)]; b and setattr(b.inputs["Base Color"], "default_value", S.hexcol("#aebcd0"))


def _dungeon(rng, night, S, T):
    """A long stone hall with pillars, banners and torches; stairs and a throne at the far end."""
    import packs as K, proplib
    for x in range(-2, 3):
        for y in range(-7, 5): K.put("dungeon/floor_tile_large" + ("_rocks" if rng.random() < .08 else ""), x * 11.2, y * 11.2, 0, 90 * rng.randrange(4))
    for y in range(-7, 5):
        for s in (-1, 1): o = K.put("dungeon/" + rng.choice(("wall", "wall", "wall_arched", "wall_broken" if y % 3 == 0 else "wall")), s * 28, y * 11.2, 0, 90) + K.put("dungeon/wall", s * 28, y * 11.2, 11.2, 90); S.cutaway(o, (s * 26, 0, 0), (-s, 0, 0))
    for y in range(-7, 5):
        for s in (-1, 1): K.put("dungeon/pillar_decorated" if y % 2 else "dungeon/pillar", s * 15, y * 11.2 + 5.6, 0, 90 * s, 1.5); y % 2 and K.put("dungeon/banner_patternA_red", s * 26.4, y * 11.2, 4, 90 * s, 1.3)
    for x in range(-2, 3): S.cutaway(K.put("dungeon/wall", x * 11.2, -84, 0, 0) + K.put("dungeon/wall", x * 11.2, -84, 11.2, 0), (0, -82, 0), (0, 1, 0))
    K.put("dungeon/stairs_wide", 0, -62, 0, 180, 1.2); t = proplib.build("throne"); t.location = (0, -50, 0); t.scale = (1.8,) * 3
    for y in (-46, -24, -2, 20):
        for s in (-1, 1): K.put("dungeon/torch_lit", s * 12.4, y + 5, 4.2, 0, 1.4); S.point((s * 11.6, y + 5, 6.6), "#ff9a4a", 900., .5).data.use_shadow = False


def _ruins(rng, night, S, T):
    M = T.M; B = S.Batch("ruins"); S.plane("sand", -700, -700, 700, 700, 0, S._noise_mat("sand", "#3d394c", "#565066", scale=.6, rough=.9, bump=.3)); st = [S._noise_mat("old%d" % i, a, b, scale=1.5, rough=.85, bump=.25) for i, (a, b) in enumerate((("#8a8598", "#a29cae"), ("#767186", "#8f899c")))]
    for x in range(-2, 3):
        for y in range(-9, 5): B.box((x * 4.1, y * 4.1, .1 + .06 * ((x * 3 + y * 5) % 4)), (3.9, 3.9, .3), st[(x + y) % 2])
    for i, y in enumerate(range(-66, 30, 12)):
        for s in (-1, 1):
            h = (22, 9, 22, 15, 6)[(i * 2 + (s > 0)) % 5]; A = T.At(B, s * 15, y); A.box((0, 0, .8), (5, 5, 1.6), st[1]); A.cone((0, 0, 1.6), 1.7, 1.5, h, st[0], 12)
            if h == 22: A.box((0, 0, h + 2.2), (5, 5, 1.4), st[1]); A.box((0, 6 if i % 2 else 0, h + 4), (4, 14, 2.4), st[0])
            else: A.cone((-s * 5, 2, .9), 1.5, 1.5, 2.0, st[0], 12); [A.ball((rng.uniform(-5, 3), rng.uniform(-4, 4), .4), rng.uniform(.4, 1.1), st[1], .7, 6, 4) for _ in range(5)]
    for k in range(5): B.box((0, -40 - k * 2, .5 + k), (26 - k * 2, 14 - k * 2, 1.0), st[k % 2])
    B.build()
    import packs as K                                                                    # behind the hero: what is left of the temple
    for n, x, y, yaw, k in (("graves/arch", 0, 34, 0, 1.5), ("dungeon/wall_broken", -16, 36, 0, 1.3), ("dungeon/wall_broken", 17, 37, 180, 1.3), ("dungeon/pillar", -8, 24, 0, 1.3), ("dungeon/pillar", 9, 27, 0, .8), ("dungeon/rubble_large", -7, 17, 30, .8), ("dungeon/rubble_half", 8, 19, -20, .8), ("dungeon/wall_arched", -30, 50, 20, 1.8), ("dungeon/wall_arched", 31, 52, -15, 1.8), ("dungeon/wall_broken", 0, 74, 0, 2.2), ("graves/tree_dead_large", 13, 23, 0, 1.0), ("graves/tree_dead_large", -22, 30, 120, 1.3)): K.put(n, x, y, 0, yaw, k)


def _sky(rng, night, S, T):
    M = T.M; B = S.Batch("isle"); g, r = S._noise_mat("isle_grass", "#3f6b46", "#5a8a50", scale=.8, rough=.9, bump=.3), S._noise_mat("isle_rock", "#4a4458", "#6a6278", scale=.5, rough=.9, bump=.3); S.plane("clouds", -900, -900, 900, 900, -60, S._noise_mat("cloud", "#cfc6ea" if not night else "#4b57a8", "#f5eefc" if not night else "#7f8be0", scale=.03, rough=1, detail=8))
    def isle(x, y, z, s): B.cone((x, y, z - 1.2 * s), 9.4 * s, 10 * s, 1.2 * s, g, 11, rng.uniform(0, 1)); B.cone((x, y, z - 13 * s), .6 * s, 9.2 * s, 11.8 * s, r, 9, rng.uniform(0, 1))
    isle(0, 2, 0, 1.5); isle(0, -24, 0, 1.7)
    for _ in range(16): a = rng.uniform(0, 6.28); d = rng.uniform(40, 150); isle(math.cos(a) * d, -10 + math.sin(a) * d, rng.uniform(-22, 34), rng.uniform(.3, 1.6))
    B.box((0, -9, -.15), (4, 8, .3), M("#7a5a3a")); [T.tree(B, x, y, s, rng) for x, y, s in ((-10, 9, .9), (11, -28, 1.1), (-12, -30, .8))]; B.build()


def _turn(before, S):
    """The school corridor is built along x. Aura looks along y: turn it a quarter."""
    import bpy; from mathutils import Matrix, Vector
    R = Matrix.Rotation(math.radians(90), 4, "Z"); bpy.context.view_layer.update()
    for o in list(bpy.context.scene.objects):
        if o not in before and o.parent is None: o.matrix_world = R @ o.matrix_world
    for c in S.CUTAWAYS: c["p"], c["n"] = tuple(R @ Vector(c["p"])), tuple(R @ Vector(c["n"]))
    bpy.context.view_layer.update()


def build(rng):
    import bpy, sets as S, sets_school as K, town_kit as T, world as W
    base, night = ST["base"], ST["night"]; lk = dict(W.LOOK, name="aura", night=night, lights=W.LOOK.get("lights", 1.0)); before = set(bpy.context.scene.objects); mats = set(bpy.data.materials); W.STATE.update(men=[], home=[], rocks=[], rain=[], drops=[], side=type("V", (), {"default_value": 0})())
    K.place = lambda key, loc, yaw=0, scale=1.0, shadows=True, occ=False: _shelf(loc, yaw) if key == "bookshelf" else None
    if base == "school": K.school_hall(rng, lk); _turn(before, S)
    elif base == "bedroom": K.bedroom(rng, lk)
    elif base in ROOMS:
        n = dict(mansion="mansion_room").get(base, base); sp = importlib.util.spec_from_file_location("setlib_" + n, os.path.join(os.path.dirname(os.path.abspath(S.__file__)), "setlib", n + ".py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        m.build(rng, lk, board=("", "")) if base == "classroom" else m.build(rng, lk)
    elif base == "void":
        f = S.mat("mirror_floor", "#07080d", .12); S.plane("mirror_floor", -900, -900, 900, 900, 0, f)
    else: W.fog(); W.rain(rng); dict(street=lambda: _street(rng, night, S, T), rooftop=lambda: _roof(rng, night, S, T), forest=lambda: _forest(rng, False, S, T), snow=lambda: _forest(rng, True, S, T), ruins=lambda: _ruins(rng, night, S, T), dungeon=lambda: _dungeon(rng, night, S, T), sky=lambda: _sky(rng, night, S, T))[base]()
    if "mist" not in W.STATE: W.STATE["mist"] = type("V", (), {"default_value": 0})()
    ST["lamps"] = [(o.data, o.data.energy) for o in bpy.context.scene.objects if o not in before and o.type == "LIGHT" and o.data.type != "SUN"]; ST["glow"] = []
    for m in bpy.data.materials:
        if m in mats or not m.use_nodes: continue
        for n in m.node_tree.nodes:
            s = n.inputs.get("Strength") if n.type == "EMISSION" else n.inputs.get("Emission Strength") if n.type == "BSDF_PRINCIPLED" else None
            if s and not s.is_linked and s.default_value > 0 and not m.name.startswith(("rain", "drop", "mist")): ST["glow"].append((s, s.default_value))


def update(t, a):
    import world as W
    d = a.get("dim", 0)
    for l, e in ST["lamps"]: l.energy = e * (1 - .88 * d)
    for s, e in ST["glow"]: s.default_value = e * (1 - .85 * d)


def late():
    """After the world set its own light: no sky in the void."""
    import world as W
    if ST.get("base") == "void": W.STATE["skylight"].default_value *= .03
