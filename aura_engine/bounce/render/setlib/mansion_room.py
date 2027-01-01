"""mansion_room: Mr. Gold's chair room, shelves full of things he found (metadata in mansion_room.json).

The gold chair is a prop ("gold_chair", pos [0, -4.6, 0]; seat "gold_chair" in core/propinfo.py). Double doors in the left wall
at y 1. Every wall is a cutaway.
"""
import math
import random

import sets_school as K
from sets import Batch, mat, emit_mat, plane, cutaway


def build(rng, lk):
    X, Y0, Y1, H = 17.0, -11.0, 13.0, 15.0
    night = bool(lk.get("night"))
    plane("mr_floor", -X - 25, Y0 - 25, X + 25, Y1 + 25, 0.0, mat("mr_floor", "#e9d9bd", 0.35))
    wall, low, gold = mat("mr_wall", "#8f2f4c", 0.85), mat("mr_low", "#f4e5c4", 0.7), mat("mr_gold", "#f2b81f", 0.3)
    r = random.Random(12)
    Fl = Batch("mr_tiles")
    for i in range(-5, 6):
        for k in range(-3, 5):
            if (i + k) % 2:
                Fl.box((i * 3.2, k * 3.2, 0.005), (3.2, 3.2, 0.012), mat("mr_tile", "#cfb58c", 0.35))
    Fl.box((0, 1.8, 0.02), (6.4, 19.0, 0.04), gold)
    Fl.box((0, 1.8, 0.035), (5.6, 19.0, 0.05), mat("mr_carpet", "#c22a45", 0.95))
    Fl.build(shadows=False)

    def room(name, fn, p, n):
        B = Batch(name)
        fn(B)
        cutaway(B.build(), p, n)

    def side(B, c, s, along):                                                        # one wall: panel, gold rails
        B.box((c[0], c[1], H / 2), (s[0], s[1], H), wall)
        for (z, h, m, e) in ((1.7, 3.4, low, 0.12), (3.55, 0.3, gold, 0.3), (H - 0.4, 0.8, gold, 0.3)):
            B.box((c[0], c[1], z), (s[0] + (0 if along == "x" else 2 * e), s[1] + (2 * e if along == "x" else 0), h), m)

    toys = ["#e24b3b", "#3b82d6", "#f2c12e", "#46b37a", "#f58ac0", "#8a5fd0", "#ffffff", "#f08a3c"]

    def shelf(B, x, w):                                                              # shelves of found things on the back wall
        wood = mat("mr_wood", "#6c4730", 0.8)
        for s in (-1, 1):
            B.box((x + s * w / 2, Y0 + 1.1, 5.2), (0.35, 2.0, 10.4), wood)
        for z in (0.4, 2.9, 5.4, 7.9, 10.4):
            B.box((x, Y0 + 1.1, z), (w, 2.0, 0.3), wood)
            q = x - w / 2 + 0.9
            while z < 10 and q < x + w / 2 - 0.8:
                a, b = r.uniform(0.7, 1.3), r.uniform(0.8, 1.9)
                m = mat("mr_toy%d" % r.randrange(8), toys[r.randrange(8)], 0.6)
                if r.random() < 0.3:
                    B.cone((q, Y0 + 1.3, z + 0.15), a * 0.5, a * r.choice((0.2, 0.5)), b, m, 10)
                else:
                    B.box((q, Y0 + 1.3, z + 0.15 + b / 2), (a, 1.0, b), m)
                q += a + 0.25

    def back(B):
        side(B, (0, Y0 - 0.25), (2 * X, 0.5), "x")
        shelf(B, -10.5, 11.0)
        shelf(B, 10.5, 11.0)
        B.box((0, Y0 + 0.15, 8.4), (7.4, 0.3, 9.4), gold)
        B.box((0, Y0 + 0.33, 8.4), (6.4, 0.1, 8.4), mat("mr_curtain", "#b3243f", 0.9))

    def window_wall(B):
        side(B, (X + 0.25, 1.0), (0.5, Y1 - Y0), "y")
        for y in (-5.0, 3.0):
            B.box((X - 0.1, y, 7.6), (0.3, 5.0, 7.0), gold)
            B.box((X - 0.27, y, 7.6), (0.1, 4.2, 6.2), emit_mat("mr_sky", "#24346e" if night else "#ffd0a0", 1.3))
            B.box((X - 0.34, y, 7.6), (0.1, 0.25, 6.2), gold)

    def door_wall(B):
        side(B, (-X - 0.25, 1.0), (0.5, Y1 - Y0), "y")
        B.box((-X + 0.1, 1.0, 5.2), (0.3, 9.0, 10.4), gold)
        for s in (-1, 1):
            B.box((-X + 0.3, 1.0 + s * 2.05, 4.8), (0.2, 3.9, 9.6), low)

    room("mr_back", back, (0, Y0 + 2.2, 0), (0, 1, 0))
    def front(B):                                                                    # paintings: things he is proud of
        side(B, (0, Y1 + 0.25), (2 * X, 0.5), "x")
        for (x, z, w, h, c, m) in ((-11.0, 8.2, 5.0, 6.0, "#5b9bd5", 1), (-3.8, 8.6, 4.6, 5.0, "#79c25a", 0), (3.6, 8.2, 5.2, 6.2, "#f4a9b8", 1),
                                   (11.0, 8.6, 5.0, 5.0, "#8a5fd0", 0)):
            B.box((x, Y1 - 0.1, z), (w + 0.9, 0.3, h + 0.9), gold)
            B.box((x, Y1 - 0.3, z), (w, 0.14, h), mat("mr_art" + c, c, 0.8))
            if m:                                                                    # a top hat
                B.box((x, Y1 - 0.42, z + 0.5), (w * 0.42, 0.1, h * 0.4), mat("mr_hat", "#1c1a22", 0.8))
                B.box((x, Y1 - 0.42, z - h * 0.14), (w * 0.72, 0.1, h * 0.08), mat("mr_hat", "#1c1a22", 0.8))
            else:                                                                    # a house
                B.box((x, Y1 - 0.42, z - 0.7), (w * 0.46, 0.1, h * 0.4), mat("mr_house", "#fbeecb", 0.8))
                B.box((x, Y1 - 0.44, z + 0.65), (w * 0.62, 0.1, h * 0.16), mat("mr_roofs", "#b5533c", 0.8))

    room("mr_front", front, (0, Y1, 0), (0, -1, 0))
    room("mr_right", window_wall, (X, 0, 0), (-1, 0, 0))
    room("mr_left", door_wall, (-X, 0, 0), (1, 0, 0))
    C = Batch("mr_ceiling")
    C.box((0, 1.0, H + 0.2), (2 * X + 1, Y1 - Y0 + 1, 0.4), low)
    cutaway(C.build(shadows=False), (0, 0, H), (0, 0, -1))
    K.area_light((0, 1.0, H - 0.6), (14.0, 12.0), 1550.0, "#fff0d6" if not night else "#c4d0ff", shadow=True, square=True)
    K.area_light((0, 9.0, 9.0), (12.0, 5.0), 500.0, "#ffe9d2", shadow=False, rot=(math.radians(-60), 0, 0))
