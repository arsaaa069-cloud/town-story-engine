"""Blender side: loads the shared drawing program and swaps in Aura's own people, faces, world and power. Changes no shared file."""
import os
import sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); SRC = os.path.join(ROOT, "bounce", "render", "blender_render.py")
sys.path[:0] = [H, os.path.join(ROOT, "bounce", "render"), os.path.join(ROOT, "blender"), os.path.join(ROOT, "bounce", "core")]
import bpy  # noqa: E402
import sets as S  # noqa: E402
import rbx_import  # noqa: E402
import people  # noqa: E402
import friends  # noqa: E402,F401
import nox  # noqa: E402,F401
import graveyard  # noqa: E402
import prince  # noqa: E402,F401
import world  # noqa: E402
import power  # noqa: E402
import cloth  # noqa: E402
import bend  # noqa: E402
import wear  # noqa: E402
import cast  # noqa: E402
import things  # noqa: E402
import json  # noqa: E402
_d = json.load(open(sys.argv[sys.argv.index("--") + 1])); WAR = _d.get("world") == "war"; RIGS = {}; cast.choose({n for f in _d["frames"] for n in f["actors"]}, _d.get("hero"), _d.get("villain")); HANDS = WAR and any((f.get("aura") or {}).get("slide") for f in _d["frames"]); world.choose(_d.get("world", "storm")); POWERED = {n for f in _d["frames"] for n, a in f["actors"].items() if a.get("pow")}; wear.load({n for f in _d["frames"] for n in f["actors"]}); del _d

things.register((wear.CARDS.get(cast.HERO) or {}).get("aura", {}).get("color"))
UMB, CAT, POW, CROWN, BROOM, CLOTH, BEND, rigs_seen = {}, {}, {}, {}, {}, {}, {}, []; HANDED = {}
S.LOOKS["aura_storm"] = world.LOOK
S.sky = world.sky
_build = S.build


def build(name, scene, look=None):
    lk = look; S.sky(scene, "day", lk); s = lk["sun"]; world.STATE["sun"] = S.sun(s["energy"], s["elev"], s["az"], s["color"], s["angle"]); world.build(None, lk); return dict(night=False, look=lk)


_imp = rbx_import.import_avatar


def import_avatar(d, name=None):
    who = os.path.basename(os.path.normpath(d)); rig = _imp(os.path.join(H, "people", who), name)
    lit = who in wear.CARDS and wear.CARDS[who]["face"]["eyes"] == "light"
    if who in wear.CARDS: wear.dress(who, rig)
    if who == "king" or lit:                                          # his face is light inside a black helmet
        for sl in rig["parts"]["Head"].material_slots:
            nt = sl.material.node_tree; tx = next(n for n in nt.nodes if n.type == "TEX_IMAGE"); b = nt.nodes["Principled BSDF"]; nt.links.new(tx.outputs["Color"], b.inputs["Emission Color"]); nt.links.new(tx.outputs["Alpha"], b.inputs["Emission Strength"])
            m = nt.nodes.new("ShaderNodeMath"); m.operation = "MULTIPLY"; m.inputs[1].default_value = 3.2; nt.links.new(tx.outputs["Alpha"], m.inputs[0]); nt.links.new(m.outputs[0], b.inputs["Emission Strength"])
    S.apply_haze(world.LOOK); RIGS[name] = rig
    if who == "king": CROWN[name] = people.Crown(rig)
    if who in ("kiko", "bram", "nox", "tomas", "rook"):
        for p, ob in rig["parts"].items():
            if p != "Head": ob.data = bpy.data.meshes.new("empty")
        rig["parts"]["Head"].scale = (1.16,) * 3; rig["parts"]["Head"].location.z += .13
    if who == "rook": BROOM[name] = graveyard.Broom(rig)
    if who == "nox" and WAR: import war; war.slim(rig)          # taller and slimmer, no broom and no kitten
    elif who == "nox": CAT[name] = people.Kitten(rig, False); BROOM[name] = graveyard.Broom(rig)
    if who == "drip":                                          # his body is only his clothes: rounder than the block body
        for p, ob in rig["parts"].items():
            if p != "Head": ob.data = bpy.data.meshes.new("empty")
        rig["parts"]["Head"].scale = (1.16,) * 3; rig["parts"]["Head"].location.z += .13; UMB[name], CAT[name] = people.Umbrella(rig, world.STATE["cosmos"]), people.Kitten(rig)
    if who != "king" and not lit: rigs_seen.append([o for o in rig["parts"]["Head"].children_recursive if o.type == "MESH"])
    CLOTH[name] = cloth.Cloth(who, rig)
    if who in ("nox", "rook", "kiko", "tomas", "king") or who in wear.CARDS:
        BEND[name] = b = bend.Bend(rig)
        if who == cast.HERO and HANDS: import shades; shades.gloves(b, wear.hand_look(who))
        if name in BROOM: BROOM[name].root.parent = next(x[6] for x in b.limbs if x[1] == "Right Arm")
    if name in POWERED: POW[name] = power.Power(who, rig)
    world.STATE["hazed"] = [n for m in bpy.data.materials if m.get("hazed") for n in m.node_tree.nodes if n.type == "EMISSION" and n.label != "power"]
    return rig


_upd = S.update_effects


def hands():
    """Things in the hand follow the bent elbow."""
    for n, it in (g.get("HELD") or {}).items():
        if n not in BEND: continue
        h = {x[1]: x[6] for x in BEND[n].limbs}.get("Right Arm")
        for obs, *_ in it:
            for o in obs:
                if h and o.parent and o.parent.name == RIGS[n]["parts"]["Right Arm"].name: o.parent = h


def update_effects(frame, data, fr):
    if "done" not in HANDED: HANDED["done"] = 1; hands()
    things.update(fr.get("t", 0)); _upd(frame, data, fr); world.update((frame - 1) / data["fps"] if "t" not in fr else fr["t"], fr)
    for n, u in UMB.items(): u.set(fr["actors"][n].get("umb", {}))
    for n, c in CAT.items(): c.set(fr["actors"][n].get("cat") or {})
    for n in rigs_seen:                                        # hair and hoods throw no shadow on the face: cleaner faces
        for o in n: o.visible_shadow = False
    for n, c in CROWN.items(): c.set(fr["actors"][n].get("crown") or {}, fr["actors"][n].get("vis", True))
    for n, b in BROOM.items(): b.set(fr["actors"][n].get("broom") or {}, fr["actors"][n].get("vis", True))
    for n, c in CLOTH.items(): fr["actors"][n].get("vis", True) and c.set(fr["actors"][n].get("cloth"), fr.get("t", 0))
    for n, b in BEND.items(): b.set(fr["actors"][n].get("bend"))
    for n, p in POW.items(): p.set(fr["actors"][n], fr["cam"]["pos"], (frame - 1) / data["fps"] if "t" not in fr else fr["t"])
    if WAR: import shades; shades.late(fr.get("t", 0), fr.get("aura") or {}, fr, RIGS)


S.build, rbx_import.import_avatar, S.update_effects = build, import_avatar, update_effects
_rt_env = os.environ.get("AURA_RAYTRACING", "").strip().lower()
_rt_expr = "True" if _rt_env in ("1", "true", "yes") else ("False" if _rt_env in ("0", "false", "no") else "final")
code = open(SRC, encoding="utf8").read().replace('ee.taa_render_samples = SAMPLES', 'ee.taa_render_samples = SAMPLES\nAURA = True', 1)
code = code.replace('("use_raytracing", final)', f'("use_raytracing", {_rt_expr})')
g = {"__name__": "__main__", "__file__": SRC}
exec(compile(code, SRC, "exec"), g)
