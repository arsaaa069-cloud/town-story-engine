"""kitchen: the kitchen of Jax's house (saved set; metadata in kitchen.json).

Back wall (y -9), from screen right (-x) to screen left: fridge -11.5, height marks at x -5 (Ben's marks all at z 3.75; Jax's climb),
cookie shelf x 0 .. 4.4 (top board z 4.3, y -8.1), counter with sink and window x 6 .. 13. Every wall is a cutaway.
"""
import math

import sets_school as K
from sets import Batch, mat, emit_mat, plane, cutaway


def build(rng, lk):
    X, Y0, Y1, H = 14.0, -9.0, 11.0, 11.0
    plane("ki_floor", -X - 20, Y0 - 20, X + 20, Y1 + 20, 0.0, mat("ki_floor", "#fff3dc", 0.35))
    F = Batch("ki_tiles")
    for i in range(-5, 6):
        for k in range(-4, 5):
            if (i + k) % 2:
                F.box((i * 2.7, 1.0 + k * 2.4, 0.005), (2.7, 2.4, 0.012), mat("ki_tile", "#9fd8d2", 0.35))
    F.build(shadows=False)
    sky = emit_mat("ki_sky_n", "#26356f", 0.7) if lk.get("night") else emit_mat("ki_sky", "#bfe6ff", 1.6)
    wall, low, white, wood = mat("ki_wall", "#ffdf8f", 0.85), mat("ki_low", "#fff6e2", 0.7), mat("ki_white", "#ffffff", 0.4), mat("ki_wood", "#b9783f", 0.6)
    cab, top = mat("ki_cab", "#4fb0a5", 0.6), mat("ki_top", "#f4ead6", 0.3)

    def side(name, c, s, p, n, extra=None):
        B = Batch(name)
        B.box((c[0], c[1], H / 2), (s[0], s[1], H), wall)
        B.box((c[0] + n[0] * 0.1, c[1] + n[1] * 0.1, 0.45), (s[0], s[1], 0.9), low)
        if extra:
            extra(B)
        objs = B.build()
        if name == "ki_back":
            objs += marks_text
        cutaway(objs, p, n)

    marks_text = []

    def back(B):
        y = Y0
        B.box((-11.3, y + 1.5, 4.2), (4.2, 3.0, 8.4), white)                                   # fridge with drawings
        B.box((-11.3, y + 3.04, 5.6), (4.0, 0.1, 0.12), mat("ki_line", "#c9ced8", 0.4))
        B.box((-9.7, y + 3.15, 3.9), (0.25, 0.25, 2.0), mat("ki_line", "#c9ced8", 0.3))
        for (x, z, c) in ((-12.0, 4.1, "#ff8fab"), (-11.0, 3.3, "#8fd3ff"), (-11.8, 6.8, "#ffe08a")):
            B.box((x, y + 3.06, z), (1.0, 0.05, 1.2), mat("ki_draw" + c, c, 0.8))
        B.box((-5.0, y + 0.08, 4.0), (3.9, 0.16, 7.2), white)                                  # board with everybody's height marks
        red, blue = mat("ki_red", "#e0243b", 0.8), mat("ki_blue", "#3b6fd6", 0.8)
        for (i, dz) in enumerate((-0.1, 0.0, 0.1, -0.04, 0.06)):                               # Ben: the same height, year after year
            B.box((-6.0 + 0.05 * (i % 2), y + 0.18, 3.75 + dz), (1.3, 0.03, 0.05), red)
        for i in range(6):                                                                     # Jax: up every year
            B.box((-4.0, y + 0.18, 3.0 + i * 0.44), (1.2, 0.03, 0.08), blue)
        for (body, x, z, size, c) in (("BEN", -6.0, 7.0, 0.62, "#e0243b"), ("JAX", -4.0, 7.0, 0.62, "#3b6fd6"), ("6 6 6 6 6", -6.0, 3.35, 0.4, "#e0243b")):
            marks_text.append(K.text(body, (x, y + 0.2, z), size, c, extrude=0.02))
        for sx in (0.0, 4.4):                                                                  # cookie shelf
            B.box((sx, y + 0.95, 2.2), (0.25, 1.7, 4.4), wood)
        for z in (0.35, 1.7, 3.0, 4.2):
            B.box((2.2, y + 0.95, z), (4.6, 1.8, 0.2), wood)
        for (x, z, w, h, c) in ((0.8, 0.45, 1.0, 1.0, "#e24b3b"), (2.1, 0.45, 1.1, 0.8, "#3b82d6"), (3.5, 0.45, 1.0, 1.0, "#46b37a"),
                                (0.9, 1.8, 1.2, 0.9, "#f08a3c"), (2.4, 1.8, 1.0, 1.0, "#8a5fd0"), (3.6, 1.8, 0.9, 0.7, "#f2c12e"),
                                (0.8, 3.1, 0.9, 0.9, "#46b37a"), (2.0, 3.1, 1.2, 0.8, "#ff8fab"), (3.4, 3.1, 1.0, 0.95, "#3b82d6")):
            B.box((x, y + 1.0, z + h / 2), (w, 1.1, h), mat("ki_box" + c, c, 0.6))
        B.box((9.8, y + 1.5, 1.7), (8.2, 3.0, 3.4), cab)                                       # counter, sink, window
        B.box((9.8, y + 1.55, 3.5), (8.4, 3.2, 0.3), top)
        for x in (7.1, 9.1, 11.1, 13.0):
            B.box((x, y + 3.04, 1.8), (1.7, 0.1, 2.6), mat("ki_door", "#63c4b8", 0.6))
            B.box((x + 0.6, y + 3.14, 2.6), (0.18, 0.18, 0.5), mat("ki_brass", "#f2b81f", 0.3))
        B.box((9.6, y + 0.12, 7.2), (5.6, 0.24, 4.4), white)
        B.box((9.6, y + 0.26, 7.2), (5.0, 0.08, 3.8), sky)
        B.box((9.6, y + 0.32, 7.2), (0.2, 0.08, 3.8), white)
        for sx in (-1, 1):
            B.box((9.6 + sx * 2.9, y + 0.4, 7.2), (1.0, 0.4, 4.8), mat("ki_curtain", "#ff7a6b", 0.8))
        B.cone((12.6, y + 1.4, 3.65), 0.55, 0.45, 1.2, mat("ki_pot", "#e0243b", 0.4), sides=16)

    side("ki_back", (0, Y0 - 0.25), (2 * X, 0.5), (0, Y0 + 0.1, 0), (0, 1, 0), back)

    def front(B):
        B.box((-5.0, Y1 - 0.15, 4.0), (4.6, 0.3, 8.2), white)
        B.box((-5.0, Y1 - 0.3, 3.9), (3.8, 0.2, 7.8), cab)
        for (x, c) in ((2.0, "#ff8fab"), (6.0, "#8fd3ff"), (10.0, "#7ddf64")):
            B.box((x, Y1 - 0.1, 6.6), (2.8, 0.2, 3.4), wood)
            B.box((x, Y1 - 0.22, 6.6), (2.3, 0.1, 2.9), mat("ki_art" + c, c, 0.8))

    side("ki_front", (0, Y1 + 0.25), (2 * X, 0.5), (0, Y1, 0), (0, -1, 0), front)
    for s in (-1, 1):
        def ex(B, s=s):
            B.box((s * (X - 0.1), 2.0, 6.4), (0.2, 5.4, 4.4), white)
            B.box((s * (X - 0.24), 2.0, 6.4), (0.1, 4.8, 3.8), sky)
        side("ki_side%d" % s, (s * (X + 0.25), 1.0), (0.5, Y1 - Y0), (s * X, 0, 0), (-s, 0, 0), ex)
    C = Batch("ki_ceiling")
    C.box((0, 1.0, H + 0.2), (2 * X + 40, Y1 - Y0 + 40, 0.4), low)
    C.cone((0, 0.0, H - 0.3), 1.5, 1.1, 0.3, emit_mat("ki_lamp", "#fff3d6", 2.2), sides=20)
    cutaway(C.build(shadows=False), (0, 0, H), (0, 0, -1))
    K.area_light((0, 0.5, H - 0.5), (9.0, 8.0), 1150.0, "#fff2dc", shadow=True, square=True)
    K.area_light((0, 8.5, 7.0), (10.0, 5.0), 420.0, "#fff1dc", shadow=False, rot=(math.radians(-65), 0, 0))
