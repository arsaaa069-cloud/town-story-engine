"""Objects for Aura films. In a film file:
    PROPS = [dict(prop="desk", at=(2, 3, 0), yaw=20, scale=1), dict(prop="car", at=(0, 0, 0), path=[(second, x, y, z, yaw), ...], show=(from second, to second))]
    in a hand: one("kai", hold="lantern")          All names: python aura/things.py
The town's objects live in bounce/render/proplib.py. These are the extra ones. Front = +y, bottom at 0, a person is about 5 high.
Own object: write a function here with one letter k (the shapes: k.box(size, place, colour), k.cyl(radius, height, place, colour), k.sphere(radius, place, colour)) and add its size to INFO."""
import math, os, random, sys
H = os.path.dirname(os.path.abspath(__file__)); W, D, I, GOLD = "#8a5a36", "#5d3a22", "#3a3f4b", "#e9b73a"


def _legs(k, x, y, h, c, r=.12): [k.box((r * 2, r * 2, h), (a * x, b * y, h / 2), c, bevel=.02) for a in (-1, 1) for b in (-1, 1)]
def desk(k): k.box((4.4, 2.2, .22), (0, 0, 2.9), W); _legs(k, 2.0, .9, 2.8, D); k.box((1.5, 2.0, 1.2), (1.3, 0, 2.2), D); k.box((.5, .08, .1), (1.3, 1.04, 2.3), GOLD)
def bus_stop(k): [k.box((.25, .25, 7), (s * 3.4, -1, 3.5), I) for s in (-1, 1)]; k.box((7.6, 3.2, .25), (0, 0, 7.1), I); k.box((6.8, .1, 5), (0, -1, 3.6), "#8fb2c8", rough=.1); k.box((5.4, 1.2, .2), (0, -.2, 1.6), W); k.box((1.4, .15, 1.4), (4.4, 0, 6.2), "#2f6fe0", emit=1.2); k.cyl(.1, 6, (4.4, 0, 3), I)
def throne(k): k.box((5, 4.6, .8), (0, 0, .4), "#2a2433"); k.box((3.4, 3, 1.6), (0, -.2, 1.6), "#3a3148"); k.box((3, 2.6, .3), (0, 0, 2.5), "#8d1f35", bevel=.1); k.box((3.4, .6, 6.4), (0, -1.6, 4.4), "#3a3148"); k.box((2.4, .1, 4.2), (0, -1.28, 4.6), "#8d1f35"); [k.cyl(.28, 1.8, (s * 1.55, -1.6, 8.3), GOLD, r2=.02) for s in (-1, 0, 1)]; [k.box((.5, 2.6, .4), (s * 1.6, .1, 3.5), GOLD) for s in (-1, 1)]
def mirror(k): k.box((3.2, .3, 6.4), (0, 0, 3.4), GOLD, bevel=.1); k.box((2.7, .1, 5.8), (0, .14, 3.4), "#cfe0ea", rough=.02); k.box((3.4, 1.4, .3), (0, 0, .15), D)
def tv(k): k.box((5, .3, 3), (0, 0, 3.6), "#0b0c10"); k.box((4.7, .05, 2.7), (0, .16, 3.6), "#6fd0ff", emit=2.2); k.box((5.4, 1.5, 1.9), (0, 0, .95), D)
def sword_stone(k): k.sphere(1.7, (0, 0, .5), "#5b6068", scale=(1.2, 1, .8)); k.box((.42, .1, 3.4), (0, 0, 3.0), "#dfe8f2", rough=.15); k.box((1.5, .25, .22), (0, 0, 4.7), GOLD); k.cyl(.12, 1.0, (0, 0, 5.2), D); k.sphere(.2, (0, 0, 5.8), GOLD)
def door(k): k.box((4.6, .5, 8.6), (0, 0, 4.3), "#efe9dc"); k.box((3.8, .3, 7.8), (0, .2, 4.0), D, bevel=.05); k.sphere(.2, (1.4, .5, 3.9), GOLD)
def phone_box(k): k.box((3, 3, .3), (0, 0, .15), "#b3202a"); [k.box((.25, .25, 7.6), (x * 1.35, y * 1.35, 4), "#b3202a") for x in (-1, 1) for y in (-1, 1)]; k.box((3.1, 3.1, .9), (0, 0, 8.1), "#b3202a"); k.box((2.2, .1, .4), (0, 1.56, 8.1), "#fff4d6", emit=3); k.box((1.1, .5, 1.6), (0, -1.1, 4.4), "#14151a")
def fire(k): [k.cyl(.16, 2.4, (0, 0, .3), D, rot=(0, 78, a)) for a in (0, 60, 120)]; [k.cyl(r, h, (x, y, h / 2 + .2), c, r2=.02, emit=e) for r, h, x, y, c, e in ((.7, 2.4, 0, 0, "#ff6a1a", 5), (.4, 1.7, .4, .2, "#ffb52e", 7), (.35, 1.4, -.4, -.1, "#ffb52e", 7))]
# ---- in the hand
def lantern(k): k.cyl(.34, .1, (0, 0, .05), I); k.cyl(.24, .62, (0, 0, .42), "#ffd27a", emit=7); k.cyl(.36, .22, (0, 0, .84), I, r2=.1); [k.box((.05, .05, .7), (x * .27, y * .27, .42), I) for x in (-1, 1) for y in (-1, 1)]
def book(k): k.box((1.1, .28, 1.5), (0, 0, .75), "#7a1f2b"); k.box((1.02, .2, 1.42), (.06, 0, .75), "#f3ead6"); k.box((.4, .3, .4), (0, 0, .8), GOLD)
def flower(k): k.cyl(.04, 1.3, (0, 0, .65), "#3f8f46"); [k.sphere(.16, (.2 * math.cos(a), .2 * math.sin(a), 1.35), "#ff5d8f") for a in (0, 1.26, 2.5, 3.8, 5.0)]; k.sphere(.13, (0, 0, 1.4), "#ffd23f")
def orb(k): k.sphere(.55, (0, 0, .55), "#8fe9ff", emit=6)
def mask(k): k.box((1.1, .2, 1.3), (0, 0, .65), "#f4f1ea", bevel=.1); [k.box((.28, .22, .14), (s * .26, .03, .8), "#0b0c10") for s in (-1, 1)]; k.box((.1, .23, .9), (.3, .03, .5), "#c0202c", bevel=0)


# ---- aura things: they glow in the hero's colour, or in their own: dict(prop="portal:#ff3030", ...). Many of them move by themselves
LIVE, DARK, STEEL = [], "#0a0810", "#c9d3e0"


def live(k, spin=0.0, axis="z", bob=0.0, at=(0, 0, 0), n0=0):
    """Everything built since part n0 turns (degrees a second) and floats up and down."""
    import bpy
    e = bpy.data.objects.new("live", None); bpy.context.scene.collection.objects.link(e); e.parent = k.root; e.location = at
    for o in [o for o in k.root.children if o is not e and o.name.startswith("prop_")][n0:]: o.parent = e; o.location = [a - b for a, b in zip(o.location, at)]
    LIVE.append((e, spin, axis, bob, at))


def update(t):
    import packs; packs.update(t)
    for e, spin, axis, bob, at in LIVE: setattr(e.rotation_euler, axis, math.radians(spin * t)); e.location = (at[0], at[1], at[2] + bob * math.sin(t * 1.7 + at[0]))


def _ring(k, r, w, c, emit, z=0.0, up=False, n=48, at=(0, 0)):
    for i in range(n): a = 2 * math.pi * i / n; L = 2 * math.pi * r / n * 1.06; p = (at[0] + r * math.cos(a), 0, z + r * math.sin(a)) if up else (at[0] + r * math.cos(a), at[1] + r * math.sin(a), z); k.box((w, w, L) if up else (w, L, .05), p, c, rot=(0, -math.degrees(a), 0) if up else (0, 0, math.degrees(a)), emit=emit, bevel=0)
def _gem(k, r, h, loc, c, tilt=(0, 0, 0), emit=3.0): k.cyl(r, h * .68, (loc[0], loc[1], loc[2] + h * .34), c, r2=r * .8, sides=6, rot=tilt, emit=emit, bevel=0); a, b = math.radians(tilt[0]), math.radians(tilt[1]); d = h * .5; k.cyl(r * .8, h * .32, (loc[0] + math.sin(b) * d, loc[1] - math.sin(a) * d, loc[2] + h * .34 + d * math.cos(a) * math.cos(b)), c, r2=.01, sides=6, rot=tilt, emit=emit * 1.4, bevel=0)
def _blade(k, l, w, z, c, emit=0.0): k.box((w, .07, l), (0, 0, z + l / 2), c, rough=.12, emit=emit, bevel=0); k.box((w * .7071, .068, w * .7071), (0, 0, z + l), c, rot=(0, 45, 0), rough=.12, emit=emit, bevel=0)


def portal(k):
    """A gate of light, 9 high, stands like a door."""
    g = k.glow; k.cyl(3.9, .06, (0, 0, 0), DARK, rot=(90, 0, 0)); [_ring(k, r, w, g, e, up=True) for r, w, e in ((4.1, .34, 5), (3.3, .12, 3), (2.3, .08, 2))]
    for i in range(18): a = 2 * math.pi * i / 18; r = 4.7 + .5 * (i % 3); k.box((.16, .16, 1.3), (r * math.cos(a), 0, r * math.sin(a)), g, rot=(0, 90 - math.degrees(a) + 24, 0), emit=5, bevel=0)
    for i in range(30): a = i * .62; r = .25 + i * .11; k.box((.1, .1, .6), (r * math.cos(a), .06, r * math.sin(a)), g, rot=(0, -math.degrees(a), 0), emit=1.5 + i * .12, bevel=0)
    live(k, 38, "y", 0, (0, 0, 5.2)); [setattr(c, "location", (c.location[0], c.location[1], c.location[2] + 5.2)) for c in LIVE[-1][0].children]
def magic_circle(k):
    """Lies on the ground, 12 wide, turns."""
    g = k.glow; [_ring(k, r, w, g, 4, .06, n=64) for r, w in ((6, .2), (5.3, .08), (3.2, .12))]
    for q in range(2):
        for i in range(3): a, b = [math.radians(90 + 60 * q + 120 * (i + j)) for j in (0, 1)]; x0, y0, x1, y1 = 5.3 * math.cos(a), 5.3 * math.sin(a), 5.3 * math.cos(b), 5.3 * math.sin(b); k.box((.1, math.dist((x0, y0), (x1, y1)), .05), ((x0 + x1) / 2, (y0 + y1) / 2, .07), g, rot=(0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0)) - 90), emit=4, bevel=0)
    for i in range(24): a = 2 * math.pi * i / 24; [k.box((.08, .34, .05), (5.65 * math.cos(a + d * .03), 5.65 * math.sin(a + d * .03), .07), g, rot=(0, 0, math.degrees(a) + (40, -40, 90)[(i + d) % 3]), emit=5, bevel=0) for d in (0, 1)]
    live(k, 16)
def crystals(k): r = random.Random(3); [_gem(k, r.uniform(.25, .6), r.uniform(1.4, 4.6), (r.uniform(-1.6, 1.6), r.uniform(-1.2, 1.2), 0), k.glow, (r.uniform(-24, 24), r.uniform(-24, 24), 0), r.uniform(1.2, 3)) for _ in range(11)]
def crystal_float(k): _gem(k, .8, 1.9, (0, 0, 3.4), k.glow, emit=3); k.cyl(.8, 1.3, (0, 0, 2.75), k.glow, r2=.01, rot=(180, 0, 0), sides=6, emit=3, bevel=0); _ring(k, 1.6, .07, k.glow, 4, 3.4, n=32); live(k, 50, "z", .35)
def rocks_float(k):
    """Stones that circle round one place (put it on the hero)."""
    r = random.Random(8)
    for i in range(22): a = i * 2.4; d = r.uniform(3.4, 6.5); s = r.uniform(.15, .62); k.sphere(s, (d * math.cos(a), d * math.sin(a), r.uniform(.6, 9)), "#3a3d48", scale=(1, r.uniform(.6, .9), r.uniform(.6, .9)), rough=.95)
    live(k, 22, "z", .25)
def black_hole(k):
    """Hangs in the sky. Size 14."""
    k.sphere(4, (0, 0, 0), "#000000"); [_ring(k, 4.6 + i * .42, .3, k.glow if i % 2 else "#fff2dc", 6 - i * .7, n=72) for i in range(7)]; _far(k); live(k, 30); _ring(k, 4.25, .22, "#fff2dc", 8, up=True, n=64)
    k.root.rotation_mode = "XYZ"
def _far(k): [m.__setitem__("no_haze", 1) for o in k.root.children for m in o.data.materials]          # mist never hides it
def red_moon(k): k.sphere(20, (0, 0, 0), "#ff3a2a", emit=2.2); [k.sphere(s, (x, y, z), "#c41f1a", scale=(1, .25, 1), emit=1.6) for s, x, y, z in ((5, -6, 18.2, 4), (3.4, 7, 18, -5), (2.6, 3, 18.9, 8), (4, -3, 18.6, -9))]; _far(k)
def eclipse(k): k.sphere(14, (0, 0, 0), "#000000"); [_ring(k, 14.2 + i * .5, .6, k.glow, 9 - 2.4 * i, up=True, n=96) for i in range(4)]; _far(k)
def sword_field(k):
    """Fifty old swords in the ground round the middle."""
    r = random.Random(12)
    for i in range(58):
        a = i * 2.4; d = 4.5 + i * .36; x, y, h = d * math.cos(a), d * math.sin(a), r.uniform(2.6, 4.4)
        if abs(x) < 3.2 and y < 0: continue          # the camera looks from there
        tx, ty = r.uniform(-16, 16), r.uniform(-16, 16); R = lambda q: (x + math.sin(math.radians(ty)) * q, y - math.sin(math.radians(tx)) * q, q * math.cos(math.radians(tx)) * math.cos(math.radians(ty))); k.box((.34, .09, h), R(h / 2), STEEL if i % 3 else "#77808e", rot=(tx, ty, 0), rough=.25, bevel=0); k.box((1.2, .2, .18), R(h), GOLD if i % 4 == 0 else I, rot=(tx, ty, 0), bevel=0); k.box((.15, .15, .9), R(h + .5), D, rot=(tx, ty, 0), bevel=0)
def shrine_gate(k): [k.cyl(.55, 11, (s * 4.4, 0, 5.5), "#b3261e") for s in (-1, 1)]; [k.cyl(.75, .8, (s * 4.4, 0, .4), DARK) for s in (-1, 1)]; k.box((12.4, 1, .8), (0, 0, 9.2), "#b3261e"); k.box((14.6, 1.5, .9), (0, 0, 11.3), "#b3261e"); k.box((15.4, 1.9, .4), (0, 0, 12), DARK); k.box((.9, .5, 1.5), (0, 0, 10.2), DARK)
def slash(k):
    """A cut of light, 9 wide. Let it fly with path= and show=."""
    for i in range(40): u = i / 39; a = math.radians(-70 + 140 * u); w = .9 * math.sin(math.pi * u) + .04; k.box((w, .07, .46), ((5 - w / 2) * math.cos(a) - 3, 0, 5 * math.sin(a)), k.glow if u < .2 or u > .8 else "#ffffff", rot=(0, -math.degrees(a), 0), emit=8, bevel=0)
def light_sword(k): k.cyl(.12, .9, (0, 0, .45), DARK); k.box((1.1, .2, .16), (0, 0, .95), STEEL); _blade(k, 3.8, .36, 1, "#ffffff", 5); _blade(k, 3.9, .5, .98, k.glow, 3)
def scythe(k): k.cyl(.09, 7, (0, 0, 2.6), DARK); [k.box((.62 - .055 * i, .08, .62), (.45 + i * .46, 0, 6.1 - .035 * i * i), STEEL if i % 2 else "#aeb9c8", rot=(0, 90 + 4 * i, 0), rough=.15, bevel=0) for i in range(9)]; [k.box((.07, .1, .6), (.45 + i * .46, 0, 5.82 - .035 * i * i + .025 * i), k.glow, rot=(0, 90 + 4 * i, 0), emit=6, bevel=0) for i in range(9)]
def magic_staff(k): k.cyl(.1, 6, (0, 0, 2.6), D); _gem(k, .34, 1.1, (0, 0, 5.8), k.glow, emit=5); [k.box((.1, .1, 1.1), (s * .42, 0, 5.9), GOLD, rot=(0, s * 14, 0)) for s in (-1, 1)]
def power_ball(k): k.sphere(.5, (0, 0, .7), "#ffffff", emit=7); _ring(k, .8, .06, k.glow, 7, .7, n=28); _ring(k, .95, .05, k.glow, 7, .7, up=True, n=28); live(k, 160, "z", .05)
def crown_fire(k): _ring(k, .62, .1, GOLD, 0, .1, n=20); [k.cyl(.12, .6, (.62 * math.cos(a), .62 * math.sin(a), .4), k.glow, r2=.01, emit=6, bevel=0) for a in [i * math.pi / 4 for i in range(8)]]


INFO = dict(desk=(4.4, 2.2, 3), bus_stop=(9, 3.2, 7.3), throne=(5, 4.6, 9.2), mirror=(3.4, 1.4, 6.7), tv=(5.4, 1.5, 5.1), sword_stone=(4, 3.4, 6), door=(4.6, .8, 8.6), phone_box=(3.1, 3.1, 8.6), fire=(2.4, 2.4, 2.6),
            lantern=(.75, .75, 1.0), book=(1.1, .3, 1.5), flower=(.6, .6, 1.5), orb=(1.1, 1.1, 1.1), mask=(1.1, .25, 1.3),
            portal=(10, 1, 10), magic_circle=(12, 12, .1), crystals=(4.4, 3.6, 4.6), crystal_float=(3.4, 3.4, 5.4), rocks_float=(13, 13, 9), black_hole=(15, 15, 9), red_moon=(40, 40, 40), eclipse=(32, 28, 32), sword_field=(52, 52, 5), shrine_gate=(15.4, 1.9, 12.2), slash=(5, .2, 10),
            light_sword=(1.1, .2, 5), scythe=(4.6, .2, 6.6), magic_staff=(1, .7, 6.8), power_ball=(1.9, 1.9, 1.7), crown_fire=(1.4, 1.4, .8)); HAND = ("lantern", "book", "flower", "orb", "mask", "light_sword", "scythe", "magic_staff", "power_ball", "crown_fire")
GRIP = dict(light_sword=.45, scythe=2.6, magic_staff=2.6)
COOL = "portal magic_circle crystals crystal_float rocks_float black_hole red_moon eclipse sword_field shrine_gate slash throne sword_stone light_sword scythe magic_staff power_ball crown_fire orb".split()


def register(color=None):
    """In the drawing program: the extra objects join the town's list."""
    import proplib, propinfo
    if color: proplib.GLOW[0] = color
    for n, s in INFO.items(): proplib.BUILDERS[n] = globals()[n]; propinfo.PROPS[n] = dict(size=s, hand=n in HAND, **({"grip": (0, -GRIP[n], -1.6)} if n in GRIP else {}))
    import packs
    for n in packs.names(): propinfo.PROPS[n] = dict(size=(1, 1, 1), hand=True, grip=(0, 0, -1.6), **({"way": "up" if n[7:] in ("spear", "halberd") else "down"} if n.startswith("weapon/") else {}))
    for n, w in dict(light_sword="down", scythe="up", magic_staff="up").items(): propinfo.PROPS[n]["way"] = w


def names():
    """-> (everything that can stand somewhere, everything a hand can hold)"""
    import re, packs; sys.path.insert(0, os.path.join(H, "..", "bounce", "core")); import propinfo; src = open(os.path.join(H, "..", "bounce", "render", "proplib.py"), encoding="utf8").read(); town = {n for n in propinfo.PROPS if re.search(r"^def %s\(" % n, src, re.M) and not re.match(r"photo_|baby|ben_|pancake|flag_|robot_|cable_", n)}
    P = set(packs.names()); return sorted(town | set(INFO) | P), sorted({n for n in town if propinfo.PROPS[n].get("hand")} | set(HAND) | {"phone", "camera"} | {p for p in P if p.startswith("weapon/") or p in ("dungeon/torch_lit", "graves/skull", "graves/lantern_hanging", "dungeon/key", "dungeon/coin")})


if __name__ == "__main__": a, b = [[x for x in q if "/" not in x] for q in names()]; print("models and effect pictures: python aura/packs.py"); print("aura things:", ", ".join(COOL)); print("stand somewhere:", ", ".join(a)); print("in the hand:", ", ".join(b))
