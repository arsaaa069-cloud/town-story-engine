"""The storm plain: sky, wet ground, army, rain, fog, and the power. Everything here belongs to Aura only."""
import math
import os
import random

import bpy
import bmesh
from mathutils import Vector

import sets as S
H = os.path.dirname(os.path.abspath(__file__))
LOOK = dict(exposure=.12, sat=1.08, contrast=.1, lift=(0, .004, .01), bloom=.5, bloom_threshold=.95, bloom_size=.6,
            haze=dict(color="#8ca1a9", start=44., scale=120., max=.84), dof=((16., 1.2), (9., 5.), (4.5, 9.)),
            sun=dict(energy=2.6, elev=27., az=152., color="#dfeaf2", angle=3.), ambient=dict(color="#8aa4b4", strength=.42))
STATE = {}
C = dict(sky="storm.jpg", amb="#8aa4b4", amb_s=.42, haze="#8ca1a9", mist="#a9bcc2", mist_s=.8, puddle="#2b3942", rock=("#1a2027", "#4a545b"))


def choose(name):
    """storm = the grey rain plain; dusk = the same plain on a warm purple evening, strong colours."""
    import places
    if places.known(name):                                       # school, street, forest ... (places.py)
        b, n = places.split(name); choose("night" if n or b == "void" else "storm" if b in ("forest", "snow") else "dusk"); places.look(name, LOOK, C); return
    if name == "night":                                          # cold blue night with a bright edge: made for a hero in black
        C.update(sky="night.jpg", amb="#7f8cf0", amb_s=.55, haze="#5b66c8", mist="#8fa4ff", mist_s=.45, puddle="#26295c", rock=("#171a33", "#434a78"))
        LOOK.update(exposure=.20, sat=1.14, contrast=.14, lift=(.002, .001, .016), bloom=.7, bloom_threshold=.92, bloom_size=.66, haze=dict(color=C["haze"], start=50., scale=150., max=.74), sun=dict(energy=3.5, elev=30., az=148., color="#f4ecff", angle=2.), ambient=dict(color=C["amb"], strength=C["amb_s"]))
    if name == "war": choose("dusk"); C["place"] = "war"; import war; war.look(LOOK, C)          # the huge army on hills (war.py)
    if name == "graves":                                         # the soldiers' graveyard under a big moon (graveyard.py)
        choose("night"); C["place"] = "graveyard"; LOOK.update(exposure=.34, haze=dict(color="#4a55b4", start=34., scale=150., max=.80)); C["haze"] = "#4a55b4"
    if name in ("square", "square_night"):                       # the castle square (castle.py)
        choose("dusk" if name == "square" else "night"); C["place"] = "castle"
        if name == "square": C.update(haze="#b56a8a", amb_s=1.05, mist_s=.25, amb="#b9a2e6"); LOOK.update(exposure=.50, haze=dict(color="#b56a8a", start=60., scale=230., max=.62), sun=dict(energy=4.6, elev=38., az=98., color="#ffcf98", angle=3.), ambient=dict(color=C["amb"], strength=1.05))
        else: C.update(mist_s=.2); LOOK.update(exposure=.36)
    if name != "dusk": return
    C.update(sky="dusk.jpg", amb="#8f8ae0", amb_s=.62, haze="#a0568f", mist="#d98aa6", mist_s=.55, puddle="#3a3560", rock=("#241f38", "#5d5273"))
    LOOK.update(exposure=.16, sat=1.16, contrast=.14, lift=(.004, .0, .014), bloom=.75, bloom_threshold=.9, bloom_size=.68, haze=dict(color=C["haze"], start=52., scale=170., max=.72), sun=dict(energy=3.0, elev=24., az=150., color="#ffd2a8", angle=3.), ambient=dict(color=C["amb"], strength=C["amb_s"]))


def link(o): bpy.context.scene.collection.objects.link(o); return o


def sky(scene, kind, lk):
    """Storm picture; a round hole (0..1) blown into it shows the cosmos picture."""
    w = bpy.data.worlds.new("aura"); scene.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); L = nt.links.new; N = nt.nodes.new
    def math_(op, a, b): n = N("ShaderNodeMath"); n.operation = op; [L(x, n.inputs[i]) if not isinstance(x, (int, float)) else setattr(n.inputs[i], "default_value", x) for i, x in enumerate((a, b))]; return n.outputs[0]
    tc = N("ShaderNodeTexCoord"); a, b = N("ShaderNodeTexEnvironment"), N("ShaderNodeTexEnvironment"); a.image = bpy.data.images.load(H + "/sky/" + C["sky"]); b.image = STATE["cosmos"] = bpy.data.images.load(H + "/sky/cosmos.jpg")
    for n in (a, b): L(tc.outputs["Generated"], n.inputs[0])
    nm = N("ShaderNodeVectorMath"); nm.operation = "NORMALIZE"; L(tc.outputs["Generated"], nm.inputs[0]); dt = N("ShaderNodeVectorMath"); dt.operation = "DOT_PRODUCT"; e = math.radians(47); dt.inputs[1].default_value = (0, -math.cos(e), math.sin(e)); L(nm.outputs[0], dt.inputs[0])
    ns = N("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 3.2; ns.inputs["Detail"].default_value = 7; L(tc.outputs["Generated"], ns.inputs["Vector"])
    ang = math_("ADD", math_("ARCCOSINE", dt.outputs["Value"], 0), math_("MULTIPLY", math_("SUBTRACT", ns.outputs[0], .5), .5)); hole = N("ShaderNodeValue"); hole.outputs[0].default_value = 0; STATE["hole"] = hole.outputs[0]; R = math_("MULTIPLY", hole.outputs[0], 2.6)
    f = N("ShaderNodeMapRange"); f.interpolation_type = "SMOOTHSTEP"; L(math_("SUBTRACT", R, ang), f.inputs["Value"]); f.inputs["From Min"].default_value = 0; f.inputs["From Max"].default_value = .13
    mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; L(math_("MULTIPLY", f.outputs[0], math_("MINIMUM", math_("MULTIPLY", hole.outputs[0], 25), 1)), mx.inputs[0]); L(a.outputs[0], mx.inputs[6]); L(b.outputs[0], mx.inputs[7])
    rim = N("ShaderNodeMix"); rim.data_type = "RGBA"; rim.blend_type = "ADD"; q = math_("SUBTRACT", 1, math_("MINIMUM", math_("ABSOLUTE", math_("DIVIDE", math_("SUBTRACT", R, ang), .11), 0), 1)); L(math_("MULTIPLY", math_("POWER", q, 2.5), math_("MINIMUM", math_("MULTIPLY", hole.outputs[0], 8), 1)), rim.inputs[0]); L(mx.outputs[2], rim.inputs[6]); rim.inputs[7].default_value = (.5, .85, 1.5, 1)
    cam = N("ShaderNodeBackground"); L(rim.outputs[2], cam.inputs[0]); STATE["skylight"] = cam.inputs[1]; amb = N("ShaderNodeBackground"); amb.inputs[0].default_value = S.hexcol(lk["ambient"]["color"]); amb.inputs[1].default_value = lk["ambient"]["strength"]; STATE["amb"] = amb
    lp = N("ShaderNodeLightPath"); m = N("ShaderNodeMixShader"); L(math_("MAXIMUM", lp.outputs["Is Camera Ray"], lp.outputs["Is Glossy Ray"]), m.inputs[0]); L(amb.outputs[0], m.inputs[1]); L(cam.outputs[0], m.inputs[2]); o = N("ShaderNodeOutputWorld"); L(m.outputs[0], o.inputs[0]); return w


def ground():
    m = bpy.data.materials.new("wet"); m.use_nodes = True; nt = m.node_tree; L = nt.links.new; N = nt.nodes.new; b = nt.nodes["Principled BSDF"]; g = N("ShaderNodeNewGeometry")
    a, c = N("ShaderNodeTexNoise"), N("ShaderNodeTexNoise"); a.inputs["Scale"].default_value = .085; a.inputs["Detail"].default_value = 6; c.inputs["Scale"].default_value = 1.6; c.inputs["Detail"].default_value = 9
    for n in (a, c): L(g.outputs["Position"], n.inputs["Vector"])
    r = N("ShaderNodeMapRange"); r.inputs["From Min"].default_value = .47; r.inputs["From Max"].default_value = .56; L(a.outputs[0], r.inputs["Value"])                    # 0 puddle, 1 rock
    ro = N("ShaderNodeMapRange"); ro.inputs["To Min"].default_value = .06; ro.inputs["To Max"].default_value = .5; L(r.outputs[0], ro.inputs["Value"]); L(ro.outputs[0], b.inputs["Roughness"])
    cr = N("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = S.hexcol(C["rock"][0]); cr.color_ramp.elements[1].color = S.hexcol(C["rock"][1]); cr.color_ramp.elements[0].position = .35; cr.color_ramp.elements[1].position = .7; L(c.outputs[0], cr.inputs[0])
    mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = S.hexcol(C["puddle"]); L(r.outputs[0], mx.inputs[0]); L(cr.outputs[0], mx.inputs[7]); L(mx.outputs[2], b.inputs["Base Color"])
    bp = N("ShaderNodeBump"); L(r.outputs[0], bp.inputs["Strength"]); bp.inputs["Distance"].default_value = .35; L(c.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"]); S.plane("ground", -900, -900, 900, 900, 0, m)


def soldier(k, kind):
    """kind 0 spear and shield, 1 two-handed axe and cape, 2 captain with a plume"""
    from people import soft, tube, IRON as I, EDGE as E, BLACK as B, CAPE as C, GOLDEN as Y, BONE
    for s in (-1, 1):
        soft(k, [(2.0, .46, .48, 0), (1.0, .48, .5, 0), (.4, .5, .54, 0), (.25, .54, .7, .1), (0, .56, .76, .14)], B if s < 0 else I, p=.7, cx=s * .52); k.sphere(.3, (s * .52, .46, 1.15), E, scale=(1, .5, 1)); soft(k, [(3.95, .4, .4, 0), (3.0, .47, .47, .05), (2.2, .5, .52, .12), (1.95, .4, .46, .14)], I, p=.7, cx=s * 1.5)
        k.sphere(.7, (s * 1.45, 0, 3.86), E, scale=(1, .95, .66)); k.torus(.66, .045, (s * 1.45, 0, 3.8), Y if kind == 2 else I)
        if kind: tube(k, [(s * .5, 0, 5.4), (s * .85, .02, 5.65), (s * .95, .1, 6.15)], .13, .01, BONE, n=3)
    soft(k, [(4.05, .7, .42, 0), (3.9, 1.02, .56, 0), (3.2, 1.04, .62, .02), (2.3, .92, .54, 0), (1.95, .98, .56, 0)], I, p=.7); k.poly([(-.7, .5), (.7, .5), (.5, -.3), (0, -.7), (-.5, -.3)], .1, .56, E, z0=3.35, bevel=.03); soft(k, [(2.2, 1.0, .6, 0), (2.02, 1.0, .6, 0)], Y if kind == 2 else E, p=.7)
    soft(k, [(4.0, .5, .5, 0), (4.3, .62, .64, 0), (5.0, .64, .68, 0), (5.35, .5, .54, 0), (5.62, .16, .18, 0)], I, p=.8); k.box((.8, .12, .13), (0, .65, 4.82), "#ff3a1c", emit=5, bevel=0); k.box((.12, .2, .75), (0, .68, 4.5), E, bevel=.02); tube(k, [(0, .66, 5.05), (0, .45, 5.55), (0, -.2, 5.72), (0, -.62, 5.2)], .07, .05, E, n=3)
    if kind == 0: k.cyl(.075, 8.4, (-1.5, .8, 4.2), "#2a2622", sides=8, bevel=0); k.cyl(.24, 1.3, (-1.5, .8, 9), E, r2=0, sides=4, bevel=0); k.torus(.13, .05, (-1.5, .8, 8.3), Y); k.poly([(-.75, 1.2), (.75, 1.2), (.7, -.3), (0, -1.35), (-.7, -.3)], .14, .82, E, z0=2.7, u0=-1.3, bevel=.05); k.poly([(-.58, 1.03), (.58, 1.03), (.54, -.22), (0, -1.08), (-.54, -.22)], .05, .96, C, z0=2.7, u0=-1.3, bevel=0)
    else:
        rows = [[(x * (.95 + .5 * q / 6), -.55 - .16 * q + .1 * math.sin(x * 9 + q * .3), 4 - q * .6) for x in [i / 9 - 1 for i in range(19)]] for q in range(7)]
        from people import loft
        loft(k, rows, C, thick=.05); k.cyl(.085, 6.2, (-1.5, .8, 3.1), "#2a2622", sides=8, bevel=0)
        if kind == 1: [k.poly([(0, -.3), (s * .95, -.72), (s * 1.1, .1), (s * .95, .85), (0, .4)][::s], .12, .74, E, z0=5.7, u0=1.5, bevel=.03) for s in (-1, 1)]
        else:
            k.box((.24, .1, 2.2), (-1.5, .8, 6.6), E, bevel=.03); k.box((.9, .16, .16), (-1.5, .8, 5.5), Y, bevel=.03)
            for i in range(7): tube(k, [(0, .3 - i * .13, 5.6), (0, .1 - i * .2, 6.35), (0, -.5 - i * .24, 6.2 - i * .16)], .13, .02, "#a01b1f", .9, n=3)


def army(rng):
    import gearlib as G
    kinds = []
    for q in range(3): k = G.Gear("soldier%d" % q); soldier(k, q); kinds.append(G._merged(k.root))
    turncoat(kinds); men = []
    for r in range(15):
        for s in (-1, 1):
            for c in range(8 + r // 2):
                q = 2 if c == 0 and r % 3 == 0 else 1 if (r + c) % 4 == 2 else 0; o = link(bpy.data.objects.new("man", kinds[q])); p = Vector((s * (9.8 + c * 4.9) + rng.uniform(-.25, .25), -17 - r * 6.4 + rng.uniform(-.3, .3), 0)); o.location = p; o.rotation_euler = (0, 0, rng.uniform(-.06, .06)); z = rng.uniform(.96, 1.07); o.scale = (z, z, z); men.append((o, p, rng.uniform(0, 1), [rng.uniform(-1, 1) for _ in range(3)]))
    STATE["home"] = []                                         # the few who walk out of the gate behind the hero (aura: home 0..1)
    for r in range(3):
        for s in (-1, 1):
            for c in range(2 + (r > 0)): o = link(bpy.data.objects.new("saved", kinds[(r + c) % 3])); o.scale = (.62,) * 3; o.rotation_euler = (0, 0, math.pi); o.hide_render = True; STATE["home"].append((o, s * (2.5 + c * 1.9 + r * .25), 8.4 + r * 2.0 + c * .5, r * .8 + c * .5))
    STATE["men"] = men; B = S.Batch("flags"); pole = S.mat("pole", "#1d1b1c"); B2 = G.Gear("cloths")
    from people import loft, CAPE
    for i in range(6):
        for s in (-1, 1):
            x, y = s * (12.4 + (i % 3) * 14.7), -20 - i * 12.8; B.box((x, y, 10), (.3, .3, 20), pole); B.box((x + 1.9, y, 19.2), (4.6, .24, .24), pole)
            loft(B2, [[(x + .1 + 3.8 * a / 12, y + (.1 + .06 * q) * math.sin(a * .9 + q * .7 + i), 19 - q - (abs(a - 6) * -.28 + 1.6 if q == 8 else 0)) for a in range(13)] for q in range(9)], CAPE, thick=.05)
    B.build()


def turncoat(kinds):
    """The soldiers' eyes and edges turn from red to violet in a wave that runs out from the hero (aura: side 0..1)."""
    WV = bpy.data.node_groups.new("wave", "ShaderNodeTree"); WV.interface.new_socket("on", in_out="OUTPUT", socket_type="NodeSocketFloat"); N, L = WV.nodes.new, WV.links.new; g = N("ShaderNodeNewGeometry"); d = N("ShaderNodeVectorMath"); d.operation = "DISTANCE"; d.inputs[1].default_value = (0, 6, 0); L(g.outputs["Position"], d.inputs[0]); v = N("ShaderNodeValue"); v.outputs[0].default_value = 0; STATE["side"] = v.outputs[0]; r = N("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; s = N("ShaderNodeMath"); s.operation = "SUBTRACT"; L(v.outputs[0], s.inputs[0]); L(d.outputs["Value"], s.inputs[1]); L(s.outputs[0], r.inputs["Value"]); r.inputs["From Max"].default_value = 5; o = N("NodeGroupOutput"); L(r.outputs[0], o.inputs[0]); done = {}
    for me in kinds:
        for i, m in enumerate(list(me.materials)):
            if m.name not in done:
                q = done[m.name] = m.copy(); nt = q.node_tree; N, L = nt.nodes.new, nt.links.new; b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None); w = N("ShaderNodeGroup"); w.node_tree = WV
                if b and b.inputs["Emission Strength"].default_value > 1: c = N("ShaderNodeMix"); c.data_type = "RGBA"; c.inputs[6].default_value = b.inputs["Emission Color"].default_value; c.inputs[7].default_value = S.hexcol("#8a4dff"); L(w.outputs[0], c.inputs[0]); L(c.outputs[2], b.inputs["Emission Color"]); L(c.outputs[2], b.inputs["Base Color"])
                else:
                    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); lw = N("ShaderNodeLayerWeight"); p = N("ShaderNodeMath"); p.operation = "POWER"; p.inputs[1].default_value = 2.2; L(lw.outputs["Facing"], p.inputs[0]); mu = N("ShaderNodeMath"); mu.operation = "MULTIPLY"; L(p.outputs[0], mu.inputs[0]); L(w.outputs[0], mu.inputs[1]); mm = N("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = 2.4; L(mu.outputs[0], mm.inputs[0]); e = N("ShaderNodeEmission"); e.label = "power"; e.inputs[0].default_value = S.hexcol("#6a2cff"); L(mm.outputs[0], e.inputs[1]); a = N("ShaderNodeAddShader"); L(out.inputs[0].links[0].from_socket, a.inputs[0]); L(e.outputs[0], a.inputs[1]); L(a.outputs[0], out.inputs[0])
            me.materials[i] = done[m.name]


def pool():
    """The hero's shadow: a black lake that runs over the ground with a burning violet edge (aura: shade 0..1)."""
    from power import Mat, obj
    m = Mat("pool", "#7a2cff", "#04020a"); x, y, z, *_ = m.xyz(); V = m.val(); r = m.f("SQRT", m.f("ADD", m.f("MULTIPLY", x, x), m.f("MULTIPLY", y, y))); n = m.noise(x, y, 0.0, .22, 4); e = m.f("SUBTRACT", m.f("MULTIPLY", V, 150), m.f("SUBTRACT", r, m.f("MULTIPLY", m.f("SUBTRACT", n, .5), m.f("ADD", 3, m.f("MULTIPLY", r, .5))))); a = m.f("MULTIPLY", m.step(e, .0, .25), .93); mat = m.done(a, m.step(e, .1, 1.5), 3.2); q = 170; STATE["pool"] = (obj("pool", [(-q, -q, 0), (q, -q, 0), (q, q, 0), (-q, q, 0)], [(0, 1, 2, 3)], mat, False), V); STATE["pool"][0].location = (0, 6, .03)


def mountains(rng):
    m = S.mat("rock", "#27323b", .9)
    for a in range(0, 360, 9):
        t = math.radians(a + rng.uniform(-3, 3)); d = rng.uniform(300, 420); x, y = math.cos(t) * d, math.sin(t) * d; back = y < 0 and abs(x) < 130; bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=9, radius1=rng.uniform(70, 110), radius2=2, depth=1); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True); h = rng.uniform(22, 62) * (.6 if back else 1)
        for v in bm.verts: v.co.z = (v.co.z + .5) * h - 2; v.co += Vector([rng.uniform(-6, 6) for _ in range(3)])
        me = bpy.data.meshes.new("peak"); bm.to_mesh(me); bm.free(); me.materials.append(m); link(bpy.data.objects.new("peak", me)).location = (x, y, 0)


def fog():
    """Soft sheets of mist standing between the rows."""
    m = bpy.data.materials.new("mist"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new; tc = N("ShaderNodeTexCoord"); g = N("ShaderNodeNewGeometry"); sp = N("ShaderNodeSeparateXYZ"); L(tc.outputs["Generated"], sp.inputs[0]); ns = N("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = .045; ns.inputs["Detail"].default_value = 5; L(g.outputs["Position"], ns.inputs["Vector"])
    def M(op, a, b): n = N("ShaderNodeMath"); n.operation = op; n.use_clamp = True; [L(x, n.inputs[i]) if not isinstance(x, (int, float)) else setattr(n.inputs[i], "default_value", x) for i, x in enumerate((a, b))]; return n.outputs[0]
    a = M("MULTIPLY", M("POWER", M("SUBTRACT", 1, sp.outputs[2]), 1.8), M("MULTIPLY", M("SUBTRACT", ns.outputs[0], .3), 1.7)); em = N("ShaderNodeEmission"); em.inputs[0].default_value = S.hexcol(C["mist"]); STATE["mist"] = em.inputs[1]; t = N("ShaderNodeBsdfTransparent"); mx = N("ShaderNodeMixShader"); L(a, mx.inputs[0]); L(t.outputs[0], mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); o = N("ShaderNodeOutputMaterial"); L(mx.outputs[0], o.inputs[0]); m.surface_render_method = "BLENDED"; m["no_haze"] = True
    for y, h in ((-31, 3), (-52, 7), (-70, 14), (-105, 22), (-150, 34), (45, 8), (90, 20), (150, 34)):
        me = bpy.data.meshes.new("mist"); me.from_pydata([(-260, 0, 0), (260, 0, 0), (260, .4, h), (-260, .4, h)], [], [(0, 1, 2, 3)]); me.materials.append(m); o = link(bpy.data.objects.new("mist", me)); o.location = (0, y, 0); o.visible_shadow = False


def rain(rng):
    st, dr = [], []; m = S.emit_mat("rain", "#cfe0e8", .75, .34); md = S.mat("drop", "#d9ecf6", .05); md.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (.5, .7, 1, 1); md.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = .55; md["no_haze"] = True
    P = [(rng.uniform(-34, 34), rng.uniform(-34, 34), rng.uniform(0, 40)) for _ in range(5200)]
    def mesh(n, w, l, mt, every):
        vs, fs = [], []
        for x, y, z in P[::every]:
            i = len(vs); vs += [(x + w, y, z), (x - w * .5, y + w * .87, z), (x - w * .5, y - w * .87, z), (x + l * .06, y, z + l), (x + l * .06, y, z - l * (.35 if w > .03 else 0))]; fs += [(i, i + 1, i + 3), (i + 1, i + 2, i + 3), (i + 2, i, i + 3)] + ([(i + 1, i, i + 4), (i + 2, i + 1, i + 4), (i, i + 2, i + 4)] if w > .03 else [])
        me = bpy.data.meshes.new(n); me.from_pydata(vs, [], fs); me.materials.append(mt); obs = []
        for _ in range(2): o = link(bpy.data.objects.new(n, me)); o.visible_shadow = False; obs.append(o)
        return obs
    STATE["rain"], STATE["drops"] = mesh("rain", .011, 1.5, m, 1), mesh("drop", .045, .13, md, 2)


def build(rng, lk):
    if C.get("place") == "places": import places; pool(); places.build(random.Random(4)); return
    if C.get("place"): import importlib; mountains(random.Random(11)); fog(); pool(); importlib.import_module(C["place"]).build(random.Random(4)); return
    rng = random.Random(11); ground(); mountains(rng); army(rng); fog(); rain(rng); pool(); m = S.mat("stone", "#39434b", .8); STATE["rocks"] = []
    for _ in range(90):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rng.choice((.25, .4, .7, 1.2))); [setattr(v, "co", v.co * rng.uniform(.65, 1.2)) for v in bm.verts]; me = bpy.data.meshes.new("rock"); bm.to_mesh(me); bm.free(); me.materials.append(m)
        while True:
            x, y = rng.uniform(-30, 30), rng.uniform(-34, 26)
            if abs(x) > (5 if y < 4 else 13): break
        o = link(bpy.data.objects.new("rock", me)); o.location = (x, y, .1); STATE["rocks"].append((o, Vector((x, y, .1)), rng.uniform(0, 1), [rng.uniform(-1, 1) for _ in range(3)]))


def update(t, fr):
    """Every picture: a = the power. sky 0..1 hole, lift 0..1 everything floats, rain 1 falling / 0 hanging still / 2 dry evening."""
    a = fr.get("aura", {}); c = fr["cam"]["pos"]; hole, lift = a.get("sky", 0), a.get("lift", 0); STATE["hole"].default_value = hole; fall = a.get("fall", t); on = a.get("rain", 1)
    for key, show in (("rain", .5 < on < 1.5), ("drops", on <= .5)):
        for i, o in enumerate(STATE[key]): o.location = (c[0], c[1], (-(fall * 62) % 40) + (i - 1) * 40); o.hide_render = not show
    hm = a.get("home", 0)
    for o, x, y, late in STATE["home"]: u = max(0, min(1, hm * 1.7 - late * .3)); o.hide_render = u <= 0; o.location = (x * (.45 + .55 * u), y + 5.5 * (1 - u), .10 * abs(math.sin(t * 5 + late * 3)) * (1 if 0 < hm < 1 else 0))
    sd = a.get("side", 0); STATE["side"].default_value = 130 * sd; o, v = STATE["pool"]; sh = a.get("shade", 0); o.hide_render = sh <= .001; v.default_value = sh
    for n, (o, p, r, s) in enumerate(STATE["men"] + STATE["rocks"]):
        man = n < len(STATE["men"]); u = max(0, min(1, lift * 1.6 - (r * .6))); u = u * u * (3 - 2 * u); z = u * ((2 + r * 26 + abs(p.x) * .22) if man else (3 + r * 15)); o.location = p + Vector((p.x * .28 * u + s[0] * 2 * u, s[1] * 2 * u, z + .25 * u * math.sin(t * 1.3 + r * 9) + (.55 * a.get("stomp", 0) * abs(math.sin(math.pi * t / .5)) if man else 0))); o.rotation_euler = tuple(k * u * (.34 if man else 3) + ((.05 if man else .3) * u * math.sin(t * .8 + r * 7) * k) for k in s)
    if C.get("place"): import importlib; importlib.import_module(C["place"]).update(t, a, *((c, fr["cam"]["target"]) if C["place"] == "war" else ())); STATE["pool"][0].location = (*a.get("pool", (0, 6)), .03)
    dim = a.get("dim", 0); STATE["skylight"].default_value = 1 - .80 * dim * (1 - .8 * hole); q = STATE["sun"].data; STATE.setdefault("sun0", q.energy); q.energy = STATE["sun0"] * (1 - .80 * dim)      # dim: the world goes dark, so light looks strong
    STATE["amb"].inputs[1].default_value = C["amb_s"] * (1 - .25 * hole) * (1 - .62 * dim); STATE["amb"].inputs[0].default_value = tuple((1 - hole) * p + hole * q for p, q in zip(S.hexcol(C["amb"]), S.hexcol("#6f86d8"))); STATE["mist"].default_value = C["mist_s"] * (1 - .69 * hole) * (1 - .85 * dim)
    for m in STATE["hazed"]: m.inputs["Color"].default_value = tuple((1 - .78 * dim) * ((1 - min(1, hole * 1.7)) * p + min(1, hole * 1.7) * q) for p, q in zip(S.hexcol(C["haze"]), S.hexcol("#141d42")))
    if C.get("place") == "places": import places; places.late()
