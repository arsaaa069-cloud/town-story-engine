"""The town: ONE fixed town that every outdoor "town" set shares (Blender side).

    import town_kit
    town_kit.build(rng, lk, at="main")      # render/setlib/town*.py do exactly this

Everything always stands in the same spot. A set only picks where in town the actors are (ANCHORS): the whole town is
moved so that this spot is the origin and its building is behind the actors (-y), as in every other set.

Town map (town coordinates, studs; the main road runs along x):
    x -250  Maple Hill School, facing the road        x +252  Town Hall with the bell tower, at the end of the road
    south side of the main road (y < 0):  houses -96 / -64, the EMPTY HOUSE -32, BAKERY 0, SHOP 32, Grandma 64, Jax 96
     front doors: Jax (100.8, -33), Grandma (68.8, -33; window 59.2), empty house (-27.2, -33), bakery (0, -29)
    north side (y > 0):                   houses -96 -64 -32, the park x -12 .. 78, house 96
    MANSION (2026-12-26) x 148 .. 200, front wall y -43, gate (174, -21) 10 wide, bars 8 high; no houses there.
    cross streets at x -128 / +128, back streets at y -105 / +105, hills all around.
HOMES (2026-12-27): every main-street house belongs to somebody and looks like it (render/town/, one function per home):
    south: farmer -190, builder -158, burglar -96, mailman -64, EMPTY -32, Grandma 64, Jax 96
    north: teacher -190, lunch lady -158, firefighter -96, pizza guy -64, baker -32, doctor 98, police officer 158, mayor 190
    Cars, trees, lamps, mailboxes, kerbs, grass and road: render/town/street.py (each car and mailbox belongs to somebody too).
    Bakery, shop, school: render/town/places.py.
    After a change in render/town/: bash bounce/render/town/make_cache.sh. NO_HOMES=1 = the old plain houses.
Looks (sets.LOOKS): town (day), town_dusk, town_night, danger. Windows and lamps light up when look["night"] is set.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane

# name -> (x, y, yaw): the spot that becomes the origin; yaw turns the town so the spot's building is at -y
ANCHORS = {"main": (16.0, -8.0, 0), "jax": (96.0, -21.0, 0), "grandma": (64.0, -21.0, 0), "park": (33.0, 36.0, 0),
           "mansion": (174.0, -14.0, 0), "school": (-214.0, 0.0, 90), "hall": (206.0, 0.0, -90)}

WALLS = ["#f6cf6b", "#8fc3ea", "#f4a9b8", "#c3b1e6", "#a5dcc0", "#f7b98a", "#f3ead8", "#d9705f"]
ROOFS = ["#5b6275", "#b5533c", "#4c7a63", "#7b5a49", "#46608f"]
DOORS = ["#c8402f", "#2f6fb0", "#2e8b62", "#f0b429", "#7a4fb0"]
CARS = ["#e24b3b", "#3b82d6", "#f2c12e", "#46b37a", "#f4f4f2"]
MATS = {}
SLABS = False                                    # True: the pavement material draws its own slabs


def M(color, rough=0.75, emit=0.0):
    k = (color, rough, emit)
    if k not in MATS:
        MATS[k] = emit_mat("tw" + color, color, emit) if emit else mat("tw" + color, color, rough, spec=0.2)
    return MATS[k]


def shade(h, f):
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v * f))) for v in c)


class At:
    """A local frame on a Batch: things are described facing +y, then turned (yaw) and moved to x, y."""

    def __init__(self, B, x, y, yaw=0.0, s=1.0):
        self.B, self.x, self.y, self.yaw, self.s = B, x, y, yaw, s
        self.c, self.n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def p(self, x, y, z=0.0):
        x, y = x * self.s, y * self.s
        return (self.x + x * self.c - y * self.n, self.y + x * self.n + y * self.c, z * self.s)

    def box(self, c, size, m, yaw=0.0):
        self.B.box(self.p(*c), tuple(v * self.s for v in size), m, self.yaw + yaw)

    def cone(self, c, r0, r1, h, m, sides=10, rot=0.0):
        self.B.cone(self.p(*c), r0 * self.s, r1 * self.s, h * self.s, m, sides, rot + math.radians(self.yaw))

    def ball(self, c, r, m, sz=1.0, seg=10, rings=6):
        vs, fs = self.B.parts.setdefault(m, ([], []))
        o = len(vs)
        for i in range(1, rings):
            a = math.pi * i / rings
            for k in range(seg):
                b = 2 * math.pi * k / seg
                vs.append(self.p(c[0] + r * math.sin(a) * math.cos(b), c[1] + r * math.sin(a) * math.sin(b),
                                 c[2] + r * sz * math.cos(a)))
        vs += [self.p(c[0], c[1], c[2] + r * sz), self.p(c[0], c[1], c[2] - r * sz)]
        top, bot = len(vs) - 2, len(vs) - 1
        for k in range(seg):
            k2 = (k + 1) % seg
            fs.append((top, o + k, o + k2))
            fs.append((bot, o + (rings - 2) * seg + k2, o + (rings - 2) * seg + k))
            for i in range(rings - 2):
                a, b = o + i * seg, o + (i + 1) * seg
                fs.append((a + k, b + k, b + k2, a + k2))

    def slab(self, poly, a0, a1, m, along="y"):
        """Extrude a polygon drawn in (u, z) from a0 to a1 along local y (u = x) or local x (u = y)."""
        vs, fs = self.B.parts.setdefault(m, ([], []))
        o, n = len(vs), len(poly)
        for a in (a0, a1):
            for (u, z) in poly:
                vs.append(self.p(u, a, z) if along == "y" else self.p(a, u, z))
        fs.append(tuple(o + i for i in range(n)))
        fs.append(tuple(o + n + i for i in reversed(range(n))))
        for i in range(n):
            j = (i + 1) % n
            fs.append((o + i, o + n + i, o + n + j, o + j))


def gable(A, w, d, h, rise, roof, wall, along="y", over=1.2, th=0.7, y0=0.0):
    """Pitched roof with filled gable ends; ridge along local y ("y") or local x ("x"). w, d: footprint."""
    span, length, c0 = (w, d, y0) if along == "y" else (d, w, 0.0)
    u0 = 0.0 if along == "y" else y0
    k = rise / (span / 2)
    A.slab([(u0 - span / 2, h), (u0 + span / 2, h), (u0, h + rise)], c0 - length / 2, c0 + length / 2, wall, along)
    for s in (-1, 1):
        e = span / 2 + over
        A.slab([(u0, h + rise), (u0 + s * e, h - over * k), (u0 + s * e, h - over * k + th), (u0, h + rise + th * 1.2)],
               c0 - length / 2 - over, c0 + length / 2 + over, roof, along)


def window(A, x, y, z, w, h, night, rng, shutters=None, box=None, plain=False):
    trim = M("#fbfaf5")
    lit = night and rng.random() < 0.72
    glass = M("#ffd873", emit=1.5) if lit else M("#34466e" if night else "#a9dcf5", 0.25)
    A.box((x, y + 0.1, z), (w + 0.7, 0.3, h + 0.7), trim)
    A.box((x, y + 0.24, z), (w, 0.12, h), glass)
    if plain:
        return
    A.box((x, y + 0.32, z), (0.22, 0.1, h), trim)
    A.box((x, y + 0.32, z), (w, 0.1, 0.22), trim)
    A.box((x, y + 0.45, z - h / 2 - 0.45), (w + 1.2, 0.9, 0.3), trim)
    if shutters:
        for s in (-1, 1):
            A.box((x + s * (w / 2 + 0.95), y + 0.16, z), (1.1, 0.25, h + 0.5), shutters)
    if box:
        A.box((x, y + 0.75, z - h / 2 - 0.95), (w + 0.6, 0.9, 0.8), M("#8a5a3c"))
        for k in range(4):
            A.ball((x + (k - 1.5) * w / 4, y + 0.8, z - h / 2 - 0.4), 0.42, M(box[k % len(box)]), seg=6, rings=4)


def house(B, x, y, yaw, rng, night, wall=None, roof=None, door=None, w=22.0, d=20.0, near=True, style=None, porch=None, side=None):
    """A two-storey toy house, front toward local +y, centred on x, y."""
    A = At(B, x, y, yaw)
    wall, roof, door = wall or rng.choice(WALLS), roof or rng.choice(ROOFS), door or rng.choice(DOORS)
    style = style or rng.choice(("front", "side", "side"))
    porch = rng.random() < 0.6 if porch is None else porch
    wm, rm, trim = M(wall), M(roof), M("#fbfaf5")
    h, f = 17.0, d / 2
    A.box((0, 0, h / 2), (w, d, h), wm)
    A.box((0, 0, 0.5), (w + 0.6, d + 0.6, 1.0), M("#a7a3ad"))
    if style == "front":
        gable(A, w, d, h, 9.5, rm, wm, "y")
        if near:
            window(A, 0, f, h + 3.2, 2.6, 2.8, night, rng, plain=True)
    else:
        gable(A, w, d, h, 8.5, rm, wm, "x")
    if near:
        line = M(shade(wall, 0.9))
        for k in range(1, 11):                                       # clapboard lines
            A.box((0, 0, 1.0 + k * 1.5), (w + 0.08, d + 0.08, 0.14), line)
        for sx in (-1, 1):
            for sy in (-1, 1):
                A.box((sx * w / 2, sy * d / 2, h / 2), (0.7, 0.7, h), trim)
        A.box((w * 0.28, -d * 0.15, h + 7.5), (2.4, 2.4, 9.0), M("#b0604c"))
        A.box((w * 0.28, -d * 0.15, h + 12.2), (3.0, 3.0, 0.7), M("#8c4a3b"))
    sh = M(shade(roof, 0.95)) if near else None
    fl = ["#ff6f91", "#ffd23f", "#ffffff"] if near else None
    side = side or rng.choice((-1, 1))
    dx = side * w * 0.22
    A.box((dx, f + 0.12, 4.0), (4.4, 0.35, 8.0), trim)
    A.box((dx, f + 0.3, 3.8), (3.5, 0.3, 7.2), M(door))
    if near:
        A.ball((dx + 1.2, f + 0.6, 3.7), 0.24, M("#f7d154", 0.3), seg=6, rings=4)
    window(A, -side * w * 0.22, f, 5.6, 5.4, 4.4, night, rng, sh, fl, plain=not near)
    for sx in (-1, 1):
        window(A, sx * w * 0.24, f, 13.2, 3.8, 4.0, night, rng, sh, None, plain=not near)
        window(A, sx * w * 0.24, -f - 0.5, 13.2, 3.8, 4.0, night, rng, plain=True)
    for s in (-1, 1):                                                # side windows
        E = At(B, *A.p(s * w / 2, 0)[:2], yaw=yaw - 90 * s)
        for z in (5.6, 13.2):
            window(E, 0, 0, z, 4.0, 4.0, night, rng, plain=True)
    if porch:
        A.box((0, f + 3.0, 0.5), (w, 6.0, 1.0), M("#d8c7ae"))
        A.slab([(f, 10.6), (f + 6.8, 8.9), (f + 6.8, 9.5), (f, 11.4)], -w / 2 - 0.6, w / 2 + 0.6, rm, "x")
        for px in (-w / 2 + 0.6, -w / 6, w / 6, w / 2 - 0.6):
            if abs(px - dx) > 2.4:
                A.box((px, f + 5.6, 5.0), (0.7, 0.7, 8.4), trim)
        if near:
            for (a, b) in ((-w / 2 + 0.6, dx - 2.6), (dx + 2.6, w / 2 - 0.6)):
                if b - a > 1.0:
                    A.box(((a + b) / 2, f + 5.6, 3.6), (b - a, 0.35, 0.35), trim)
                    for k in range(int((b - a) / 1.1) + 1):
                        A.box((a + k * 1.1, f + 5.6, 2.3), (0.22, 0.22, 2.6), trim)
        A.box((dx, f + 6.7, 0.25), (4.6, 1.6, 0.5), M("#d8c7ae"))
    return A, dx, f + (7.0 if porch else 0.3)


def tree(B, x, y, s, rng, leaf=None):
    A = At(B, x, y, rng.uniform(0, 360), s)
    leaf = M(leaf or rng.choice(("#58b04a", "#479c46", "#72c257")))
    A.cone((0, 0, 0), 0.75, 0.5, 5.2, M("#855536"), 7)
    A.ball((0, 0, 8.0), 3.7, leaf, 0.95)
    A.ball((2.0, 0.6, 6.6), 2.5, leaf)
    A.ball((-1.9, -0.8, 6.9), 2.6, leaf)
    A.ball((0.2, 1.0, 10.6), 2.4, leaf)


def bush(B, x, y, r, rng):
    At(B, x, y).ball((0, 0, r * 0.7), r, M(rng.choice(("#4aa04a", "#5cb455"))), 0.9, 9, 6)


def car(B, x, y, yaw, color):
    A = At(B, x, y, yaw)
    A.box((0, 0, 2.0), (13.0, 6.0, 2.2), M(color, 0.35))
    A.box((-0.6, 0, 4.0), (7.4, 5.4, 2.0), M("#33415c", 0.2))
    A.box((-0.6, 0, 5.15), (7.0, 5.5, 0.5), M(color, 0.35))
    for sx in (-4.1, 4.1):
        for sy in (-2.9, 2.9):
            A.slab([(sx + 1.3 * math.cos(k * math.pi / 5), 1.3 + 1.3 * math.sin(k * math.pi / 5)) for k in range(10)],
                   sy - 0.45, sy + 0.45, M("#262a33"))
    for sy in (-2.0, 2.0):
        A.box((6.5, sy, 2.3), (0.2, 1.1, 0.8), M("#fff6cf"))
        A.box((-6.5, sy, 2.3), (0.2, 1.1, 0.8), M("#d23a34"))


def lamp(B, x, y, face, night):
    A = At(B, x, y, face)
    dark = M("#2c3140")
    A.cone((0, 0, 0), 0.7, 0.45, 1.2, dark, 8)
    A.box((0, 0, 6.0), (0.4, 0.4, 12.0), dark)
    A.box((0, 1.2, 12.0), (0.35, 2.8, 0.35), dark)
    A.cone((0, 2.4, 10.9), 1.0, 0.45, 1.0, dark, 8)
    A.ball((0, 2.4, 10.8), 0.65, M("#ffe39a", emit=6.0) if night else M("#fff3cf"), seg=8, rings=5)
    return A.p(0, 2.4, 10.0)


def hydrant(B, x, y):
    A = At(B, x, y)
    A.cone((0, 0, 0), 0.6, 0.55, 2.2, M("#e2382f", 0.4), 9)
    A.ball((0, 0, 2.3), 0.62, M("#e2382f", 0.4))
    A.box((0, 0, 1.5), (1.8, 0.5, 0.5), M("#e2382f", 0.4))


def mailbox(B, x, y):
    A = At(B, x, y)
    A.box((0, 0, 1.6), (0.35, 0.35, 3.2), M("#8a5a3c"))
    A.box((0, 0, 3.7), (1.3, 2.0, 1.3), M("#3b82d6", 0.4))


def ground_mat(kind, color):                     # kind: grass | road | pave
    return M(color, 0.95 if kind == "grass" else 0.9)


def extras(night):                               # town_homes adds kerbs, drains and tufts of grass here
    pass


def bench(B, x, y, yaw):
    A = At(B, x, y, yaw)
    A.box((0, 0, 1.6), (6.0, 1.8, 0.3), M("#b9793f"))
    A.box((0, -0.9, 2.9), (6.0, 0.3, 1.5), M("#b9793f"))
    for s in (-2.4, 2.4):
        A.box((s, 0, 0.8), (0.4, 1.6, 1.6), M("#2c3140"))


def shop(B, x, y, yaw, wall, stripe, night, w=27.0):
    A = At(B, x, y, yaw)
    h, f = 15.0, 11.0
    trim = M("#fbfaf5")
    A.box((0, 0, h / 2), (w, 22.0, h), M(wall))
    A.box((0, 0, h + 0.7), (w + 1.4, 23.4, 1.4), trim)
    A.box((0, f - 0.4, h + 3.0), (w, 1.2, 4.6), M(shade(wall, 0.8)))
    A.box((0, f - 0.4, h + 5.5), (w + 1.0, 1.8, 0.6), trim)
    glass = M("#ffd873", emit=1.3) if night else M("#a9dcf5", 0.2)
    for s in (-1, 1):
        A.box((s * w * 0.3, f + 0.1, 4.9), (w * 0.33 + 0.7, 0.3, 6.6), trim)
        A.box((s * w * 0.3, f + 0.25, 4.9), (w * 0.33, 0.15, 5.9), glass)
        A.box((s * w * 0.3, f + 0.6, 1.2), (w * 0.33 + 1.0, 1.0, 0.8), M(shade(wall, 0.7)))
    A.box((0, f + 0.1, 4.2), (5.0, 0.3, 8.4), trim)
    A.box((0, f + 0.25, 4.0), (4.0, 0.2, 7.6), M(stripe))
    A.box((0, f + 0.38, 5.2), (2.8, 0.1, 3.6), glass)
    n = 9
    for k in range(n):                                               # striped awning
        a, b = -w / 2 + 0.6 + k * (w - 1.2) / n, -w / 2 + 0.6 + (k + 1) * (w - 1.2) / n
        A.slab([(f, 12.0), (f + 4.6, 9.4), (f + 4.6, 8.7), (f, 11.3)], a, b, M(stripe) if k % 2 == 0 else trim, "x")
    return A


def sign(A, text, x, y, z, size, color, emit=0.0):
    p = A.p(x, y, z)
    return K.text(text, p, size, color, rot=(math.radians(90), 0, math.radians(180 + A.yaw)), emit=emit, extrude=0.12)


def town_hall(B, G, x, y, yaw, night):
    """Columns, wide steps and the bell tower: the landmark at the end of the main road."""
    A = At(B, x, y, yaw)
    stone, trim, roof, gold = M("#f3e6cf"), M("#fffdf7"), M("#3f7f74"), M("#f4c22b", 0.3)
    A.box((0, 0, 12.0), (72.0, 26.0, 20.0), stone)
    A.box((0, 0, 1.0), (76.0, 30.0, 2.0), M("#cfc6bb"))
    A.box((0, 0, 22.6), (75.0, 29.0, 1.4), trim)
    gable(A, 74.0, 28.0, 23.2, 7.0, roof, stone, "x", over=0.8)
    for k in range(4):
        A.box((0, 21.6 - k * 1.5, 0.3 + k * 0.45), (34.0, 5.0, 0.6), M("#ded6cc"))
    A.box((0, 17.0, 1.0), (32.0, 8.0, 2.0), M("#ded6cc"))
    for px in (-14.0, -8.4, 8.4, 14.0):
        A.cone((px, 19.0, 2.0), 1.3, 1.1, 15.4, trim, 14)
        A.box((px, 19.0, 17.6), (3.0, 3.0, 0.8), trim)
    A.box((0, 17.0, 18.8), (33.0, 8.0, 2.0), trim)
    A.slab([(-17.0, 19.8), (17.0, 19.8), (0, 27.0)], 13.0, 21.2, stone, "y")
    A.box((0, 13.3, 7.4), (9.0, 0.5, 11.0), trim)
    for s in (-1, 1):
        A.box((s * 2.1, 13.6, 7.0), (3.8, 0.4, 10.0), M("#8a4f2c"))
    r = random.Random(3)
    for s in (-1, 1):
        for px in (22.0, 30.0):
            for z in (7.6, 16.4):
                window(A, s * px, 13.0, z, 4.2, 5.4, night, r)
    # the tower, standing on the middle of the building
    T = 13.0
    A.box((0, -1.0, 36.0), (T, T, 34.0), stone)
    A.box((0, -1.0, 34.0), (T + 1.4, T + 1.4, 1.2), trim)
    A.box((0, -1.0, 53.4), (T + 2.4, T + 2.4, 1.6), trim)
    for (fx, fy, a) in ((0, 1, 0), (0, -1, 180), (1, 0, -90), (-1, 0, 90)):       # clock faces
        E = At(B, *A.p(fx * T / 2, -1.0 + fy * T / 2)[:2], yaw=yaw + a)
        for (rr, y0, m) in ((4.7, 0.35, gold), (4.0, 0.5, M("#fffbe6", emit=1.2) if night else trim)):
            E.slab([(rr * math.cos(k * math.pi / 14), 44.5 + rr * math.sin(k * math.pi / 14)) for k in range(28)],
                   0.0, y0, m)
        for k in range(12):
            t = k * math.pi / 6
            E.box((3.3 * math.sin(t), 0.55, 44.5 + 3.3 * math.cos(t)), (0.4, 0.12, 0.4), M("#2c3140"))
        E.slab([(-0.22, 44.5), (0.22, 44.5), (0.1, 47.6), (-0.1, 47.6)], 0.5, 0.75, M("#2c3140"))
        E.slab([(-0.3, 44.5), (0.3, 44.5), (0.2, 42.0), (-0.2, 42.0)], 0.5, 0.75, M("#2c3140"))     # six o'clock
    for sx in (-1, 1):                                                              # open belfry
        for sy in (-1, 1):
            A.box((sx * (T / 2 - 0.9), -1.0 + sy * (T / 2 - 0.9), 60.2), (1.8, 1.8, 12.0), trim)
    A.box((0, -1.0, 66.6), (T + 2.0, T + 2.0, 1.4), trim)
    A.cone((0, -1.0, 67.2), 10.8, 0.0, 15.0, roof, 4, math.pi / 4)
    A.ball((0, -1.0, 82.6), 1.1, gold)
    bell = At(G, *A.p(0, -1.0)[:2], yaw=yaw)                                        # the bell: its own batch
    bell.cone((0, 0, 57.4), 3.6, 2.9, 1.2, gold, 16)
    bell.cone((0, 0, 58.6), 2.9, 1.9, 3.6, gold, 16)
    bell.ball((0, 0, 62.0), 1.95, gold, 0.8, 16, 8)
    bell.ball((0, 0, 57.0), 0.8, M("#8a6a1c"))
    bell.box((0, 0, 64.6), (0.6, 10.0, 0.6), M("#6b4630"))
    A.box((0, 21.3, 18.8), (19.0, 0.3, 2.9), M("#3f7f74"))
    sign(A, "TOWN HALL", 0, 21.6, 18.8, 2.3, "#fff4c4", 1.2 if night else 0.0)


def school(B, x, y, yaw, night):
    A = At(B, x, y, yaw)
    brick, trim = M("#cf6249"), M("#fffdf7")
    A.box((0, 0, 10.5), (92.0, 26.0, 21.0), brick)
    A.box((0, 0, 21.6), (94.0, 28.0, 1.4), trim)
    A.box((0, 0, 0.8), (93.0, 27.0, 1.6), M("#a7a3ad"))
    A.box((0, 1.0, 14.0), (26.0, 28.0, 28.0), M("#d9705a"))
    gable(A, 26.0, 28.0, 28.0, 7.5, M("#46608f"), M("#d9705a"), "y", y0=1.0)
    r = random.Random(5)
    for s in (-1, 1):
        for k in range(4):
            for z in (6.6, 15.8):
                window(A, s * (18.5 + k * 8.0), 13.0, z, 5.4, 5.2, night, r)
    for s in (-1, 1):
        window(A, s * 7.5, 15.0, 22.0, 4.4, 5.0, night, r)
        A.box((s * 2.5, 15.5, 5.0), (4.6, 0.3, 9.2), M("#ffd873", emit=1.2) if night else M("#a9dcf5", 0.2))
        A.box((s * 7.6, 20.0, 5.2), (1.4, 1.4, 10.4), trim)
    A.box((0, 15.2, 5.2), (11.0, 0.4, 10.4), M("#2f6fb0"))
    A.box((0, 18.0, 10.9), (18.0, 7.0, 1.0), trim)
    A.box((0, 17.6, 0.5), (18.0, 6.0, 1.0), M("#d8d3dc"))
    A.box((0, 15.3, 14.6), (24.0, 0.5, 3.8), M("#1d4ed8"))
    sign(A, "MAPLE HILL SCHOOL", 0, 15.7, 14.6, 1.75, "#ffffff", 1.2 if night else 0.0)
    A.box((26.0, 24.0, 11.0), (0.4, 0.4, 22.0), M("#e6e9ef", 0.3))
    A.box((23.6, 24.0, 19.8), (4.6, 0.12, 3.0), M("#ef4444"))


def mansion(B, x, y, yaw, night):
    """Mr. Gold's house: too big, too much gold. Centre of the front gate at local (0, 35)."""
    A = At(B, x, y, yaw)
    wall, trim, gold, roof = M("#fbeecb"), M("#fffdf7"), M("#f2b81f", 0.3), M("#7a2f4a")
    w, d, h, f = 50.0, 24.0, 20.0, 12.0
    A.box((0, 0, h / 2), (w, d, h), wall)
    A.box((0, 0, 0.7), (w + 1.2, d + 1.2, 1.4), M("#cfc6bb"))
    A.box((0, 0, 10.4), (w + 0.5, d + 0.5, 0.6), gold)
    A.box((0, 0, h + 0.5), (w + 1.8, d + 1.8, 1.2), gold)
    gable(A, w, d, h + 1.0, 6.5, roof, wall, "x")
    for s in (-1, 1):                                                                # towers with gold domes
        A.box((s * 21.0, 5.0, 14.0), (11.0, 17.0, 28.0), wall)
        A.box((s * 21.0, 5.0, 28.4), (12.4, 18.4, 1.2), gold)
        A.ball((s * 21.0, 5.0, 29.0), 6.0, gold, 0.95, 18, 10)
        A.cone((s * 21.0, 5.0, 34.0), 0.6, 0.05, 4.0, gold, 8)
    r = random.Random(9)
    for s in (-1, 1):
        for z in (6.0, 15.4):
            window(A, s * 10.6, f, z, 4.4, 5.6, night, r)
            window(A, s * 21.0, 13.5, z, 5.0, 5.6, night, r)
        window(A, s * 21.0, 13.5, 24.0, 4.0, 4.0, night, r)
    A.box((0, f + 3.0, 0.8), (14.0, 6.0, 1.6), trim)                                 # porch, columns, gold doors
    for s in (-1, 1):
        A.cone((s * 5.6, f + 5.0, 1.6), 0.95, 0.8, 13.0, trim, 12)
        A.box((s * 5.6, f + 5.0, 14.8), (2.3, 2.3, 0.6), gold)
        A.box((s * 1.85, f + 0.4, 6.0), (3.4, 0.4, 8.8), gold)
        A.ball((s * 0.7, f + 0.8, 5.8), 0.3, M("#fff3b0", 0.2), seg=6, rings=4)
    A.box((0, f + 3.0, 15.9), (15.0, 7.0, 1.6), trim)
    A.slab([(-7.5, 16.7), (7.5, 16.7), (0, 21.6)], f, f + 6.4, trim, "y")
    A.cone((0, f + 6.5, 17.9), 1.5, 1.5, 0.1, gold, 16)
    A.box((0, f + 14.4, 0.05), (7.0, 17.0, 0.1), M("#ecd9b0", 0.95))                 # garden: path, hedges
    for s in (-1, 1):
        A.box((s * 5.4, f + 14.0, 1.0), (1.6, 13.0, 2.0), M("#3f9a45", 0.95))
        for q in (9.0, 19.0):
            A.cone((s * 14.0, f + q, 0.0), 2.4, 0.1, 6.5, M("#3f9a45", 0.95), 10)


def mansion_fence(B, x, y):
    """The gold fence and its closed gate (10 wide, bars 8 high), along local x at y."""
    A = At(B, x, y)
    gold, stone = M("#f2b81f", 0.3), M("#efe3c8")
    for s in (-1, 1):
        A.box((s * 5.9, 0, 5.0), (1.8, 1.8, 10.0), stone)
        A.box((s * 5.9, 0, 10.2), (2.3, 2.3, 0.6), gold)
        A.ball((s * 5.9, 0, 11.3), 1.0, gold)
        A.box((s * 16.4, 0, 0.8), (19.2, 1.0, 1.6), stone)
        for z in (2.4, 5.6):
            A.box((s * 16.4, 0, z), (19.2, 0.3, 0.3), gold)
        for k in range(13):
            A.box((s * (7.6 + k * 1.5), 0, 4.0), (0.26, 0.26, 5.2), gold)
            A.cone((s * (7.6 + k * 1.5), 0, 6.6), 0.32, 0.0, 0.8, gold, 4)
        for k in range(4):                                                           # the gate
            A.box((s * (0.55 + k * 1.3), 0, 4.0), (0.26, 0.26, 7.6), gold)
            A.cone((s * (0.55 + k * 1.3), 0, 7.8), 0.34, 0.0, 0.9, gold, 4)
    for z in (0.7, 4.0, 7.2):
        A.box((0, 0, z), (10.0, 0.34, 0.34), gold)


def playground(B, x, y):
    A = At(B, x, y, 0)
    red, yel, blu = M("#ef5a46", 0.4), M("#ffcf3a", 0.4), M("#3b82d6", 0.4)
    for sx in (-3, 3):
        for sy in (-3, 3):
            A.box((sx, sy, 5.0), (0.6, 0.6, 10.0), blu)
    A.box((0, 0, 5.4), (6.6, 6.6, 0.5), yel)
    A.cone((0, 0, 10.0), 5.4, 0.0, 4.0, red, 4, math.pi / 4)
    A.slab([(3.2, 5.6), (12.5, 0.6), (14.5, 0.6), (14.5, 0.2), (12.3, 0.2), (3.2, 5.1)], -1.4, 1.4, red, "y")
    for s in (-1.6, 1.6):
        A.slab([(3.2, 6.7), (12.5, 1.6), (14.5, 1.5), (14.5, 0.2), (12.3, 0.2), (3.2, 5.1)], s - 0.15, s + 0.15, yel, "y")
    for k in range(5):
        A.box((-3.4 - (4 - k) * 0.5, 0, 0.6 + k * 1.1), (0.7, 3.0, 0.35), blu)
    for s in (-1, 1):                                                # swings
        A.slab([(-26, 0), (-25.4, 0), (-22.6, 10), (-23.2, 10)], s * 6 - 0.25, s * 6 + 0.25, red)
        A.slab([(-20, 0), (-19.4, 0), (-22.6, 10), (-23.2, 10)], s * 6 - 0.25, s * 6 + 0.25, red)
        for q in (-0.9, 0.9):
            A.box((-22.9, s * 2.6 + q, 5.9), (0.1, 0.1, 7.6), M("#555b6b"))
        A.box((-22.9, s * 2.6, 2.0), (1.2, 2.2, 0.25), yel)
    A.box((-22.9, 0, 10.0), (0.6, 13.0, 0.6), red)


def _apply(before, at):
    """Move everything built since `before` so the anchor is the origin."""
    ax, ay, yaw = ANCHORS[at]
    X = Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Translation((-ax, -ay, 0))
    bpy.context.view_layer.update()
    for ob in list(bpy.context.scene.objects):
        if ob not in before and ob.parent is None:
            ob.matrix_world = X @ ob.matrix_world
    bpy.context.view_layer.update()
    global LAST_X
    LAST_X = X
    return X


def build(rng, lk, at="main"):
    rng = random.Random(21)                      # always the same town, whatever the caller did with its own rng
    MATS.clear()
    night = bool(lk.get("night"))
    before = set(bpy.context.scene.objects)
    occ = []                                     # groups that may hide when they block a shot

    def own(name, fn):
        b = Batch(name)
        r = fn(b)
        occ.append(b.build())
        return r

    # ---- ground, roads, pavements
    plane("tw_grass", -2500, -2500, 2500, 2500, 0.0, ground_mat("grass", "#79c25a"))
    G = Batch("tw_ground")
    asphalt, pave, joint, white = ground_mat("road", "#565a68"), ground_mat("pave", "#d9d5dc"), M("#c3bec8", 0.9), M("#f7f7f2", 0.7)
    G.box((0, 0, 0.03), (440.0, 22.0, 0.06), asphalt)                                   # main road
    for s in (-1, 1):
        for (x0, x1) in ((-220, -136), (-120, 120), (136, 220)):
            G.box(((x0 + x1) / 2, s * 14.5, 0.07), (x1 - x0, 7.0, 0.14), pave)
            for k in range(0 if SLABS else int((x1 - x0) / 7)):
                G.box((x0 + 3.5 + k * 7.0, s * 14.5, 0.145), (0.14, 7.0, 0.01), joint)
        G.box((0, s * 10.3, 0.07), (440.0, 0.3, 0.02), white)
        G.box((0, s * 105.0, 0.03), (440.0, 16.0, 0.06), asphalt)                        # back streets
        for e in (-10.0, 10.0):
            G.box((0, s * 105.0 + e, 0.05), (440.0, 4.0, 0.1), pave)
        G.box((s * 128.0, 0, 0.035), (16.0, 300.0, 0.07), asphalt)                       # cross streets
        for k in range(-24, 25):
            if abs(k * 9.0) > 14:
                G.box((k * 9.0, s * 105.0, 0.075), (4.0, 0.4, 0.02), white)
        for q in range(8):                                                               # crosswalks
            G.box((s * 116.0, -8.0 + q * 2.3, 0.08), (5.0, 1.2, 0.02), white)
    for k in range(-24, 25):
        if abs(abs(k * 9.0) - 116) > 5:              # not through the crosswalks
            G.box((k * 9.0, 0, 0.075), (4.4, 0.5, 0.02), white)
    for (x, c) in ((-222.0, "#d9d5dc"), (218.0, "#eadfcf")):                              # plazas at both ends
        G.box((x, 0, 0.09), (34.0, 76.0, 0.18), M(c, 0.9))
    G.build()

    # ---- the main street: every house is its own group
    def lot(x, s, ghost=False, **kw):                # ghost: draws nothing but uses the same random numbers
        def f(b):
            A, dx, fy = house(b, x, s * 43.0, 0 if s < 0 else 180, rng, night, **kw)
            path = Batch("tw_path")            # not part of the house: its box must end at the front wall (occluder)
            At(path, x, s * 43.0, 0 if s < 0 else 180).box((dx, (fy + 25.5) / 2, 0.08), (4.0, max(0.1, 25.5 - fy), 0.16),
                                                           M("#d9d5dc", 0.9))
            if not ghost:
                path.build(shadows=False)
            for k in range(5):
                q = -10.0 + k * 5.0
                if abs(q - dx) > 3.4:
                    p = A.p(q, fy + 1.6)
                    bush(b, p[0], p[1], rng.uniform(1.1, 1.6), rng)
        if ghost:
            f(Batch("tw_ghost"))
        else:
            own("tw_house", f)

    lot(96, -1, wall="#8fc3ea", roof="#46608f", door="#f0b429", style="side", porch=False, side=1)      # Jax
    lot(64, -1, wall="#f4a9b8", roof="#7b5a49", door="#2e8b62", style="front", porch=False, side=1)     # Grandma
    lot(-32, -1, wall="#a29ba8", roof="#46424d", door="#6b5b52", style="front", porch=False, side=1)    # the empty house
    empty = occ[-1]
    lot(-64, -1, wall="#c3b1e6", roof="#5b6275", style="front", porch=True)
    lot(-96, -1, wall="#a5dcc0", roof="#b5533c", style="side", porch=True)
    Eh = Batch("tw_boards")                      # the empty house: planks nailed over the windows, a sign on the lawn
    for (wx, wz, r) in ((-36.84, 5.6, 2.9), (-37.28, 13.2, 2.3), (-26.72, 13.2, 2.3)):
        for (a, b) in ((-1, 1), (1, -1)):
            At(Eh, wx, -33.0).slab([(-r, wz + a * r * 0.7 - 0.35), (r, wz + b * r * 0.7 - 0.35),
                                    (r, wz + b * r * 0.7 + 0.35), (-r, wz + a * r * 0.7 + 0.35)], 0.5, 0.8, M("#8a6a4c"))
    empty += Eh.build()                          # hidden together with the house
    Eh = Batch("tw_empty_sign")
    Eh.box((-20.4, -24.0, 1.5), (0.35, 0.35, 3.0), M("#8a6a4c"))
    Eh.box((-20.4, -23.9, 3.6), (5.2, 0.3, 2.0), M("#efe6d2"))
    sign(At(Eh, -20.4, -23.9), "EMPTY", 0, 0.22, 3.15, 1.25, "#5b2a2a")
    Eh.build()
    lot(-96, 1, wall="#f6cf6b", roof="#5b6275", style="front", porch=True)
    lot(-64, 1, wall="#a5dcc0", roof="#7b5a49", style="side", porch=False)
    lot(-32, 1, wall="#d9705f", roof="#46608f", style="side", porch=True)
    lot(98, 1, wall="#8fc3ea", roof="#b5533c", style="front", porch=True)
    for s in (-1, 1):
        for (x, w, r) in ((-190, "#f7b98a", "#46608f"), (-158, "#c3b1e6", "#7b5a49"), (158, "#f6cf6b", "#4c7a63"),
                          (190, "#f4a9b8", "#5b6275")):
            lot(x * (1 if s < 0 else -1), s, ghost=s < 0 and x > 0, wall=w, roof=r)       # 158, 190 south: the mansion
    own("tw_mansion", lambda b: mansion(b, 174.0, -56.0, 0, night))
    Fn = Batch("tw_fence")                       # never hidden: Jax climbs its gate
    mansion_fence(Fn, 174.0, -21.0)
    Fn.build()
    signs = []
    for (x, wall, stripe, name) in ((0, "#f7dcae", "#e2574c", "BAKERY"), (32, "#9fd3cf", "#2f8f83", "SHOP")):
        n0 = set(bpy.context.scene.objects)
        b = Batch("tw_shop")
        A = shop(b, x, -40.0, 0, wall, stripe, night)
        obs = b.build()
        sign(A, name, 0, 11.4, 18.0, 3.0, "#ffffff" if name == "SHOP" else "#a83228", 1.5 if night else 0.0)
        occ.append(obs + [o for o in bpy.context.scene.objects if o not in n0 and o not in obs])

    # ---- landmarks
    Lm, Bell = Batch("tw_landmarks"), Batch("tw_bell")
    town_hall(Lm, Bell, 252.0, 0.0, 90, night)
    school(Lm, -254.0, 0.0, -90, night)
    Lm.build()
    Bell.build()

    # ---- the park
    Pk = Batch("tw_park")
    Pk.box((33.0, 40.0, 0.05), (90.0, 5.0, 0.1), M("#ecd9b0", 0.95))
    Pk.box((33.0, 28.0, 0.05), (5.0, 22.0, 0.1), M("#ecd9b0", 0.95))
    Pk.cone((62.0, 58.0, 0.0), 11.0, 11.0, 0.2, M("#d5ccba"), 28)
    Pk.cone((62.0, 58.0, 0.0), 9.8, 9.8, 0.26, M("#4db6ec", 0.1), 28)
    Pk.box((8.0, 58.0, 0.04), (44.0, 20.0, 0.08), M("#f1dca6", 0.95))
    for k in range(-12, 79, 3):                                                          # picket fence
        if abs(k - 33) > 5:
            Pk.box((k, 19.6, 1.3), (0.7, 0.3, 2.6), M("#fbfaf5"))
    for (a, b) in ((-12.5, 27.5), (38.5, 78.5)):
        Pk.box(((a + b) / 2, 19.45, 1.7), (b - a, 0.25, 0.35), M("#fbfaf5"))
    playground(Pk, 12.0, 58.0)
    for k in range(26):
        p = (rng.uniform(-10, 76), rng.choice((22.0, 23.5, 44.0, 45.0)))
        if abs(p[0] - 33) > 6:
            At(Pk, *p).ball((0, 0, 0.6), 0.5, M(rng.choice(("#ff6f91", "#ffd23f", "#b388ff", "#ffffff"))), seg=6, rings=4)
    Pk.build()
    for (x, y, a) in ((20.0, 43.6, 180), (46.0, 43.6, 180), (54.0, 36.4, 0)):
        own("tw_bench", lambda b: bench(b, x, y, a))

    # ---- street furniture: lamps, cars, trees, hydrants, mailboxes
    lamps = []
    for k, x in enumerate((-204, -172, -112, -80, -48, -16, 48, 80, 112, 172, 204)):
        for s in (-1, 1):
            if (k + (s > 0)) % 2 == 0:
                lamps.append(own("tw_lamp", lambda b: lamp(b, x, s * 12.4, 0 if s < 0 else 180, night)))
    for (x, s, c) in ((-176, 1, 0), (-120 + 44, 1, 1), (-46, -1, 2), (52, -1, 0), (84, 1, 3), (150, -1, 4), (182, 1, 1)):
        own("tw_car", lambda b: car(b, x, s * 7.0, 0 if s < 0 else 180, CARS[c]))
    for x in (-206, -174, -142, -112, -80, -48, 48, 80, 112, 142, 174, 206):
        for s in (-1, 1):
            if s > 0 and -14 < x < 80:
                continue
            grow = lambda b: tree(b, x, s * (24.5 + rng.uniform(-1, 1)), rng.uniform(1.0, 1.35), rng)  # noqa: E731
            if s < 0 and x == 174:
                grow(Batch("tw_ghost"))              # the mansion's gate is here
            else:
                own("tw_tree", grow)
    for (x, y) in ((-8, 26), (4, 34), (76, 27), (74, 40), (44, 66), (-10, 46), (34, 70), (78, 70), (-10, 70), (20, 74)):
        own("tw_tree", lambda b: tree(b, x, y, rng.uniform(1.1, 1.5), rng))
    Sm = Batch("tw_small")
    for x in (-104, -40, 72, 160):
        hydrant(Sm, x, -12.6)
    for x in (-88, -56, -24, 72, 104, -166, 198):
        mailbox(Sm, x, -18.8)
    Sm.build()
    extras(night)

    # ---- the rest of the town (simple houses), then hills and woods to the horizon
    F, near = Batch("tw_far"), []
    for s in (-1, 1):
        for x in range(-206, 207, 29):
            if abs(abs(x) - 128) < 20:
                continue
            if not (s > 0 and -16 < x < 82):
                house(F, x, s * 79.0, 180 if s < 0 else 0, rng, night, near=False, w=20.0, d=17.0)
            house(F, x, s * 131.0, 0 if s < 0 else 180, rng, night, near=False, w=20.0, d=17.0)
            near.append((x + 14.5, s * rng.uniform(88, 90)))
            near.append((x + 14.5, s * rng.uniform(121, 134)))
            near.append((x + rng.uniform(-9, 9), s * rng.uniform(146, 160)))
        for y in (30, 60, -30, -60):                                                     # beside the landmarks
            near.append((s * 236.0, y + rng.uniform(-4, 4)))
        for y in (62, 92, 122, -62, -92, -122):
            house(F, s * 252.0, y, 90 if s > 0 else -90, rng, night, near=False, w=20.0, d=17.0)
    for (x, y) in near:
        if abs(abs(x) - 128) > 11:
            tree(F, x, y, rng.uniform(1.0, 1.7), rng)
    for i in range(210):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(1.0, 1.9)
        tree(F, math.cos(a) * 300 * r, math.sin(a) * 190 * r, rng.uniform(1.6, 3.0), rng)
    hills = ("#6ab553", "#5fa84f", "#7cc364")
    for i in range(34):
        a, r = 2 * math.pi * i / 34 + rng.uniform(-0.06, 0.06), rng.uniform(1.0, 1.55)
        At(F, math.cos(a) * 640 * r, math.sin(a) * 520 * r).ball((0, 0, -12.0), rng.uniform(120, 190),
                                                                 M(hills[i % 3], 0.95), rng.uniform(0.3, 0.5), 22, 10)
    F.build()

    X = _apply(before, at)
    global X_NOW
    X_NOW = X                                    # sets.prop(kind "bell") swings the bell with this
    for obs in occ:
        S.occluder(obs)
    if night:                                     # warm pools under the lamps nearest to the actors
        pts = sorted((X @ Matrix.Translation(p)).translation.to_tuple() for p in lamps)
        for p in sorted(pts, key=lambda p: math.hypot(p[0], p[1]))[:8]:
            L = S.point(p, "#ffcf87", 900.0, 0.8)
            L.data.use_shadow = False
