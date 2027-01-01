"""Makes a character from its card:  python aura/make_character.py <name>        (card: characters/<name>.json, all words: characters/WORDS.md)
Draws the faces, takes a real Roblox hair and gives it the colour, and puts everything into aura/people/<name>/. The clothes are built by wear.py while drawing."""
import colorsys, json, os, sys
import numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H)
import facekit as F

# every word a card may use; wear.py builds them
HAIR = sorted(f[:-5] for f in os.listdir(ROOT + "/assets/hair") if f.endswith(".json"))
MATERIALS = "cloth leather shiny rubber knit iron gold bone fur".split()
TOPS = "long_coat jacket hoodie cloak robe armour suit".split()
HEAD = "hood headphones horns antlers ram_horns small_horns crown circlet halo helmet half_mask blindfold eyepatch earring cap beanie wide_hat round_glasses shades".split()
EXTRAS = "scarf cape torn_cape fur_collar shoulder_plate shoulder_plates spikes belt strap chains sword_back staff_back wings bandages long_tails".split()
EMBLEMS = "sun moon star flame bolt eye diamond cross".split()
GLOVES = "none leather bandages iron claws wool".split()
SLEEVES = "long short rolled wide armour".split()
LEGS = "pants baggy armour robe".split(); BOOTS = "boots sneakers iron sandals".split()
EYES = "sharp sleepy light".split(); SIGNS = "sun wheel bars bear none".split(); SOUNDS = "giant hero deep plain bright old small".split()
OLD = ("nox", "king", "drip", "kiko", "bram", "rook", "tomas", "narrator")
PART = dict(color="#333333", material="cloth")
DEFAULT = dict(role="hero", size=1.0, build="slim", skin="#f1cfb4", hair=None, face=dict(eyes="sharp", iris="#5a3cff", brows="#15111c"), head=[], top=dict(type="jacket", color="#333a4a", material="cloth", inside="#1c2230", trim="#c9d0dd", shirt="#15161c"),
               arms=dict(sleeves="long", gloves="none", gloves_color="#15151a"), legs=dict(type="pants", color="#1a1b22", boots="boots", boots_color="#101014"), extras=[], emblem=None, aura=dict(color="#7a2cff", light="#e4d6ff", sign="sun"), voice=dict(free="am_fenrir", speed=.95, sound="hero"))


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def card(name):
    """The card with everything filled in that was left out."""
    c = json.load(open(ROOT + "/characters/%s.json" % name, encoding="utf8")); out = {}
    for k, v in DEFAULT.items(): out[k] = {**v, **(c.get(k) or {})} if isinstance(v, dict) else c.get(k, v)
    if out["role"] == "villain": out["size"] = c.get("size", 3.6); out["build"] = c.get("build", "wide"); out["voice"] = {**dict(free="am_onyx", speed=.92, sound="giant" if out["size"] > 2 else "deep"), **(c.get("voice") or {})}
    return {**c, **out, "name": name}


def problems(c):
    """Words in the card that nobody can build, in plain English."""
    bad = []
    def one(what, v, words):
        if v is not None and v not in words: bad.append("%s: there is no '%s'. Choose: %s" % (what, v, ", ".join(words)))
    def col(what, v):
        if not (isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(q in "0123456789abcdefABCDEF" for q in v[1:])): bad.append("%s must be a colour like #1f8a70, not %r" % (what, v))
    n = c["name"]
    if not n.isidentifier() or n != n.lower() or "_" in n: bad.append("the name must be one small word without spaces, like 'kai'")
    if n in OLD: bad.append("'%s' is one of the example people. Take another name" % n)
    known = set(DEFAULT) | {"name", "about", "secret", "custom"}; bad += ["nobody knows the word '%s' in the card" % k for k in c if k not in known]
    for k, v in DEFAULT.items():
        if isinstance(v, dict): bad += ["%s: nobody knows '%s'" % (k, q) for q in c[k] if q not in v and not (k == "top" and q == "trim_material")]
    one("role", c["role"], ("hero", "villain")); one("build", c["build"], ("slim", "normal", "wide")); col("skin", c["skin"])
    if c["hair"]:
        if "style" not in c["hair"]: bad.append("hair needs a style")
        one("hair", c["hair"].get("style"), HAIR); [col("hair " + k, c["hair"][k]) for k in ("color", "tips") if c["hair"].get(k)]; bad += ["hair: nobody knows '%s'" % k for k in c["hair"] if k not in ("style", "color", "tips")]
    one("eyes", c["face"]["eyes"], EYES); col("iris", c["face"]["iris"]); col("brows", c["face"]["brows"]); one("top", c["top"]["type"], TOPS); one("material", c["top"]["material"], MATERIALS)
    for k in ("color", "inside", "trim", "shirt"): col("top " + k, c["top"][k])
    for v in c["head"]: one("head", v, HEAD)
    for v in c["extras"]: one("extras", v.split(":")[0], EXTRAS); ":" in v and col(v.split(":")[0], v.split(":")[1])
    if c["emblem"]: one("emblem", c["emblem"], EMBLEMS)
    one("sleeves", c["arms"]["sleeves"], SLEEVES); one("gloves", c["arms"]["gloves"], GLOVES); col("gloves_color", c["arms"]["gloves_color"]); one("legs", c["legs"]["type"], LEGS); one("boots", c["legs"]["boots"], BOOTS); col("legs", c["legs"]["color"]); col("boots_color", c["legs"]["boots_color"])
    col("aura color", c["aura"]["color"]); col("aura light", c["aura"]["light"]); one("aura sign", c["aura"]["sign"], SIGNS)
    one("voice sound", c["voice"]["sound"], SOUNDS)
    if not .5 <= c["size"] <= 6: bad.append("size is %s: a hero is about 0.9, a giant about 3.6" % c["size"])
    return bad


def faces(c):
    n, f = c["name"] + "_", c["face"]; iris, br, glow = rgb(f["iris"]), rgb(f["brows"]) + (255,), rgb(c["aura"]["color"])
    if f["eyes"] == "light":
        hot, core = rgb(c["aura"]["color"]), rgb(c["aura"]["light"])
        for k, v in dict(calm="glare", talk="shout", shout="shout", angry="glare", look="glare", side="glare", bored="glare", smirk="proud", grin="proud", proud="proud", scared="shock", sad="beg", beg="beg", afraid="dread", afraid_talk="dread_talk", power="glare", power_talk="shout", power_smirk="proud").items(): F.light(n + k, v, hot, core)
    elif f["eyes"] == "sharp":
        k = dict(tint=tuple(int(v * .62) for v in iris), glow=glow, ink=br); g = lambda e, *a, **q: F.sharp(n + e, *a, **{**k, **q})
        g("calm", .45); g("talk", .45, mouth="talk"); g("side", .4, look=1); g("bored", .62); g("smirk", .35, mouth="smirk"); g("grin", .3, mouth="grin"); g("look", 0); g("firm", .22, mouth="talk"); g("sad", .42, mouth="sad", brow="sad"); g("soft", .4, mouth="soft", brow="sad"); g("scared", .1, mouth="sad", brow="sad", wide=.12, iris=.8)
        g("shocked", 0, mouth="gasp", brow="up", wide=.1, iris=.8); g("angry", .05, mouth="teeth", wide=.1); g("shout", .05, mouth="shout", wide=.1); g("closed", closed=True); g("power", .1, power=True); g("power_talk", .1, mouth="talk", power=True); g("power_smirk", .1, mouth="smirk", power=True)
        g("beg", .2, mouth="sad", brow="sad", tear=True); g("proud", .5, mouth="smirk"); g("afraid", .1, mouth="teeth", brow="sad", iris=.8); g("afraid_talk", .1, mouth="talk", brow="sad", iris=.8)
    else:
        k = dict(iris=(tuple(int(v * .45) for v in iris), iris), thick=34); g = lambda e, lid=.46, look=(0, 0), **q: F.sleepy(n + e, lid, look, **{**k, **q})
        g("calm", mouth="flat"); g("talk", mouth="talk"); g("side", .44, (-.9, 0)); g("bored", .62); g("smirk", mouth="smirk", brow=-10); g("grin", .3, mouth="grin"); g("look", .2, low=.05); g("firm", .3, brow=-20, mouth="talk"); g("sad", .5, brow=30); g("soft", .5, mouth="smile"); g("scared", .05, brow=34, mouth="talk")
        g("shocked", 0, brow=34, mouth="talk"); g("angry", .2, brow=-40); g("shout", .1, brow=-34, mouth="talk"); g("closed", 1); g("power", .3, brow=-22, power=glow); g("power_talk", .3, brow=-22, mouth="talk", power=glow); g("power_smirk", .3, brow=-22, mouth="smirk", power=glow)
        g("beg", .1, brow=36, mouth="talk"); g("proud", .55, mouth="smirk"); g("afraid", .05, brow=34); g("afraid_talk", .05, brow=34, mouth="talk")
    D = H + "/faces/"; lit = f["eyes"] == "light"                                         # eyes shut for a moment: everybody blinks
    if lit:
        im = Image.open(D + n + "calm.png"); out = Image.new("RGBA", im.size); out.paste(im.crop((0, 390, 1024, 630)).resize((1024, 28)), (0, 505)); out.save(D + n + "closed.png")
    shut = Image.open(D + n + "closed.png").convert("RGBA")
    for p in [q for q in os.listdir(D) if q.startswith(n) and not q.endswith("_b.png") and "power" not in q and "closed" not in q]:
        im = Image.open(D + p).convert("RGBA"); out = Image.new("RGBA", im.size)
        if lit: out.paste(im.crop((0, 630, 1024, 1024)), (0, 630)); out.paste(im.crop((0, 390, 1024, 630)).resize((1024, 28)), (0, 505))
        else: a, b = (404 if "shocked" in p else 436, 590) if f["eyes"] == "sharp" else (0, 632); a and out.paste(im.crop((0, 0, 1024, a)), (0, 0)); out.paste(shut.crop((0, a, 1024, b)), (0, a)); out.paste(im.crop((0, b, 1024, 1024)), (0, b))
        out.save(D + p[:-4] + "_b.png")


def dye(im, color, tips=None):
    """The hair picture keeps its strands and light; only the colour changes."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32); v = a[..., :3] @ np.array([.3, .59, .11], np.float32); lo, hi = np.percentile(v, 3), np.percentile(v, 97); t = np.clip((v - lo) / max(hi - lo, 12), 0, 1)
    c = np.array(rgb(color), np.float32); dark, top = c * .62, np.minimum(c * 1.10 + 10, 255); out = dark + (top - dark) * t[..., None]; return Image.fromarray(np.dstack([out, a[..., 3]]).clip(0, 255).astype(np.uint8))


def body(c):
    o = H + "/people/" + c["name"]; os.makedirs(o, exist_ok=True); d = json.load(open(H + "/people/king/avatar.json")); d.update(name=c["name"], accessories=[]); covered = {"hood", "helmet"} & set(c["head"])
    skin = "#08090c" if c["face"]["eyes"] == "light" else c["skin"]; d["parts"]["Head"]["color"] = [v / 255 for v in rgb(skin)]; h = c["hair"]
    for f in os.listdir(o): os.remove(os.path.join(o, f))
    if h and not covered:
        a = json.load(open(ROOT + "/assets/hair/%s.json" % h["style"])); im = Image.open(ROOT + "/assets/hair/%s.png" % h["style"]); im = dye(im, h["color"]) if h.get("color") else im.convert("RGBA"); a["texture"] = "hair.png"; a["tips"] = h.get("tips"); im.save(o + "/hair.png")
        a["verts"] = [[v[0], v[1] + .05, v[2]] for v in a["verts"]]; d["accessories"].append(a)
    for w, down in (("round_glasses", .0), ("shades", -.56)):
        if w in c["head"]: a = json.load(open(ROOT + "/assets/worn/%s.json" % w)); a["texture"] = w + ".png"; a["verts"] = [[v[0], v[1] + down, v[2]] for v in a["verts"]]; Image.open(ROOT + "/assets/worn/%s.png" % w).save(o + "/%s.png" % w); d["accessories"].append(a)
    json.dump(d, open(o + "/avatar.json", "w"), separators=(",", ":")); Image.new("RGB", (64, 32), skin).save(o + "/body.png"); Image.open(H + "/faces/%s_calm.png" % c["name"]).save(o + "/face.png"); json.dump(c, open(o + "/card.json", "w", encoding="utf8"), indent=1, ensure_ascii=False)


def main(name):
    p = ROOT + "/characters/%s.json" % name
    if not os.path.exists(p): sys.exit("There is no card characters/%s.json" % name)
    try: c = card(name)
    except json.JSONDecodeError as e: sys.exit("The card is not written correctly in line %d: %s" % (e.lineno, e.msg))
    bad = problems(c)
    if bad: print("\n".join("PROBLEM " + b for b in bad)); sys.exit(1)
    faces(c); body(c); print("made", name, "(%s)" % c["role"])


if __name__ == "__main__": main(sys.argv[1])
