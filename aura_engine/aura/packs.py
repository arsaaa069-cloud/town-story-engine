"""Free ready-made models and effect pictures (assets/packs, all CC0). Use them like every other object:
    PROPS = [dict(prop="city/car_police", at=(4, 2, 0), yaw=20), dict(prop="graves/crypt", at=(0, 20, 0)), dict(prop="fx/spark_05:#ff3030", at=(2, 5, 4), scale=1.5, show=(3.0, 3.3))]
    in a hand: one("kai", hold="weapon/katana")          behind the name: "@down" (blades, normal), "@front" points forward, "@up" (long ones, normal)
Groups: city, graves, dungeon, forest, weapon (models), fx (pictures of light: slash_, spark_ = lightning, magic_, twirl_, star_, smoke_, flame_, circle_ ...), flip (moving pictures: explosion_, fire_, flame_, smoke). All names: python aura/packs.py
fx and flip: behind the name ":#colour" (else the hero's aura colour), "@floor" lies on the ground and turns (magic circles), "@wall" stands still like a door; without it the picture always faces the camera. Middle of the picture = at. 8 wide, so scale=.5 is 4 wide.
grow=(from, to) lets it grow while it is shown: a shock ring is dict(prop="fx/circle_02@floor", at=(0, 6, .1), show=(5, 5.6), grow=(.2, 4))."""
import glob, math, os
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(os.path.dirname(H), "assets", "packs"); SCALE = dict(city=13, graves=2.8, dungeon=2.8, forest=5, weapon=2.6); CACHE, FLIPS, PICS = {}, [], {}
LIFT = dict(katana=.28, longsword=.55, dagger=.12, zweinhander=.85, mace=.2, double_axe=.3, war_hammer=.3, halberd=.3, spear=.3, Shield=-.3)          # the handle sits in the fist


def names():
    return sorted(g + "/" + n for g in os.listdir(D) if os.path.isdir(os.path.join(D, g)) for n in {os.path.basename(p).rsplit(".", 1)[0] for p in glob.glob(os.path.join(D, g, "*.gl*" if g in SCALE else "*.png"))} if not n.endswith("Mesh"))


def _load(name):
    """-> [(mesh, place)] of a model; every model is read once and then shared."""
    import bpy
    from mathutils import Matrix
    if name not in CACHE:
        g, n = name.split("/"); p = next(iter(glob.glob(os.path.join(D, g, n + ".gl[tb]*"))), None)
        if not p: raise SystemExit("there is no model " + name)
        old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p); new = [o for o in bpy.data.objects if o not in old]; bpy.context.view_layer.update()
        M = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Scale(SCALE[g], 4) @ Matrix.Translation((0, 0, LIFT.get(n, 0) if g == "weapon" else 0)); CACHE[name] = [(o.data, M @ o.matrix_world) for o in new if o.type == "MESH"]
        if g == "weapon":                                       # dark steel gets some light of its own, so it reads at night
            for m in {m for me, _ in CACHE[name] for m in me.materials}:
                b = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None); q = b and b.inputs["Base Color"].links
                if b: [m.node_tree.links.remove(l) for l in list(b.inputs["Metallic"].links) + list(b.inputs["Roughness"].links)]; b.inputs["Metallic"].default_value = .2; b.inputs["Roughness"].default_value = .25; b.inputs["Emission Strength"].default_value = .55
                if q: m.node_tree.links.new(q[0].from_socket, b.inputs["Emission Color"])
        for o in new: bpy.data.objects.remove(o, do_unlink=True)
    return CACHE[name]


def size(name):
    """Longest side of a model."""
    P = [m @ v.co for me, m in _load(name) for v in me.vertices]; return max(max(p[i] for p in P) - min(p[i] for p in P) for i in range(3))


def put(name, x, y, z=0.0, yaw=0.0, scale=1.0, parent=None):
    """One model in the world (or on a parent)."""
    import bpy
    from mathutils import Matrix
    T = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Scale(scale, 4); out = []
    for me, m in _load(name): o = bpy.data.objects.new("pack", me); bpy.context.scene.collection.objects.link(o); o.parent = parent; o.matrix_local = T @ m; out.append(o)
    return out


def _mat(path, color, flip, soft):
    import bpy, sets as S
    k = (path, color, flip and len(PICS))
    if k in PICS: return PICS[k]
    m = bpy.data.materials.new("fx"); m.use_nodes = True; m["no_haze"] = 1; nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new; tx = N("ShaderNodeTexImage"); tx.image = bpy.data.images.load(path, check_existing=True); tx.extension = "CLIP" if not flip else "REPEAT"
    uv = N("ShaderNodeTexCoord"); mp = N("ShaderNodeMapping"); L(uv.outputs["UV"], mp.inputs[0]); L(mp.outputs[0], tx.inputs[0]); bw = N("ShaderNodeRGBToBW"); L(tx.outputs[0], bw.inputs[0]); a = N("ShaderNodeMath"); a.operation = "MULTIPLY"; a.use_clamp = True; L(bw.outputs[0], a.inputs[0])
    if tx.image.depth in (32, 64) or tx.image.channels == 4: L(tx.outputs[1], a.inputs[1])
    else: a.inputs[1].default_value = 1.4
    f = tx.outputs[1] if soft else a.outputs[0]; e = N("ShaderNodeEmission")
    if flip and not color: L(tx.outputs[0], e.inputs[0]); e.inputs[1].default_value = .8 if soft else 3.0
    else:
        mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; c = S.hexcol(color); mx.inputs[6].default_value = c; mx.inputs[7].default_value = tuple(min(1, .55 + .45 * v) for v in c[:3]) + (1,); p = N("ShaderNodeMath"); p.operation = "POWER"; p.inputs[1].default_value = 2.5; L(a.outputs[0], p.inputs[0]); L(p.outputs[0], mx.inputs[0]); L(mx.outputs[2], e.inputs[0]); e.inputs[1].default_value = .9 if soft else 2.6
    t = N("ShaderNodeBsdfTransparent"); s = N("ShaderNodeMixShader"); L(f, s.inputs[0]); L(t.outputs[0], s.inputs[1]); L(e.outputs[0], s.inputs[2]); o = N("ShaderNodeOutputMaterial"); L(s.outputs[0], o.inputs[0]); m.surface_render_method = "BLENDED"; PICS[k] = (m, mp); return PICS[k]


def build(name, glow):
    """-> the root of one object."""
    import bpy
    name, *opt = name.split("@"); name, _, color = name.partition(":"); g, n = name.split("/"); root = bpy.data.objects.new("pack_root", None); bpy.context.scene.collection.objects.link(root)
    if g in SCALE: put(name, 0, 0, parent=root); return root
    p = os.path.join(D, g, n + ".png"); flip = g == "flip"
    if not os.path.exists(p): raise SystemExit("there is no picture " + name)
    soft = any(w in n for w in ("smoke", "cloud", "dirt")); m, mp = _mat(p, color or ("" if flip else "#c9ccd6" if soft else glow), flip, soft); nx, ny = map(int, n.rsplit("_", 1)[1].split("x")) if flip else (1, 1); w = 4.0; h = w
    me = bpy.data.meshes.new("fx"); me.from_pydata([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [], [(0, 1, 2, 3)]); u = me.uv_layers.new(); [setattr(u.data[i], "uv", q) for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]; me.materials.append(m)
    o = bpy.data.objects.new("fx", me); bpy.context.scene.collection.objects.link(o); o.parent = root; o.visible_shadow = False
    if "floor" in opt: import things; things.LIVE.append((o, 14 if any(w_ in n for w_ in ("magic", "twirl")) else 0, "z", 0, (0, 0, .06)))
    elif "wall" in opt: o.rotation_euler = (math.radians(90), 0, 0)
    else: c = o.constraints.new("COPY_ROTATION"); c.target = bpy.data.objects["cam"]
    if flip: s = next((float(q[1:]) for q in opt if q[0] == "s" and q[1:2].isdigit()), 0.0); mp.inputs["Scale"].default_value = (1 / nx, 1 / ny, 1); FLIPS.append((mp, nx, ny, s, n.startswith("explosion")))
    return root


def update(t):
    for mp, nx, ny, s, once in FLIPS:
        i = int(max(0, t - s) * 30); i = min(i, nx * ny - 1) if once else i % (nx * ny); mp.inputs["Location"].default_value = ((i % nx) / nx, 1 - (i // nx + 1) / ny, 0)


if __name__ == "__main__":
    A = names()
    for g in sorted({a.split("/")[0] for a in A}): print(g + ":", " ".join(a.split("/")[1] for a in A if a.startswith(g + "/")), "\n")
