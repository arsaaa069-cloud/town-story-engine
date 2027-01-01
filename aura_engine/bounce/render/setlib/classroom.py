"""classroom: a room of the town school (saved set; metadata in classroom.json). Blackboard with DETENTION and a big wall
clock at 5:58 on the back wall (clock centre 6.6, -9.5, 8.0). The hero's desk is in the middle: seat "chair" at (0, -2),
desk top z 2.9 at y 0.4. Look "hall" (day) or "class_dusk" (the sun goes down). Every wall is a cutaway."""
import math

import sets as S
import sets_school as K
from sets import Batch, mat, emit_mat, plane, cutaway


def build(rng, lk, desks=True, board=("DETENTION", "be quiet!")):
    X, Y0, Y1, H = 14.0, -10.0, 11.0, 11.5
    dusk = lk.get("name") == "class_dusk" or bool(lk.get("dusk"))
    plane("cl_floor", -X - 25, Y0 - 25, X + 25, Y1 + 25, 0.0, K.checker_mat("cl_tiles", "#e9e2d2", "#d5cbb6", 2.0))
    wall, low, trim = mat("cl_wall", "#f4e6c3", 0.85), mat("cl_low", "#6fb3a4", 0.8), mat("cl_trim", "#ffffff", 0.6)
    ink, wood = mat("cl_ink", "#262a35", 0.6), mat("cl_wood", "#c98f58", 0.6)

    def room(name, c, s, p, n, extra=None):
        B = Batch(name)
        B.box((c[0], c[1], H / 2), (s[0], s[1], H), wall)
        B.box((c[0], c[1], 1.6), (s[0] + 0.06, s[1] + 0.06, 3.2), low)
        B.box((c[0], c[1], 3.3), (s[0] + 0.12, s[1] + 0.12, 0.25), trim)
        more = extra(B) if extra else []
        cutaway(B.build() + (more or []), p, n)

    def back(B):
        y = Y0
        B.box((-2.4, y + 0.12, 6.2), (13.0, 0.25, 5.4), wood)
        B.box((-2.4, y + 0.26, 6.2), (12.3, 0.1, 4.7), mat("cl_board", "#2f6b52", 0.8))
        B.box((-2.4, y + 0.5, 3.5), (12.6, 0.6, 0.2), wood)
        out = [K.text(board[0], (-2.4, y + 0.36, 6.3), 1.75 if len(board[0]) < 10 else 1.2, "#ffffff"),
               K.text(board[1], (-2.4, y + 0.36, 4.6), 1.0, "#ffe27a")]
        cx, cz = 6.6, 8.0                                                         # the clock: 5:58
        for (rr, dy, m) in ((1.75, 0.3, ink), (1.5, 0.4, trim)):
            for k in range(1):
                n0 = 28
                vs, fs = B.parts.setdefault(m, ([], []))
                o = len(vs)
                for yy in (y + 0.02, y + dy):
                    vs += [(cx + rr * math.cos(2 * math.pi * q / n0), yy, cz + rr * math.sin(2 * math.pi * q / n0)) for q in range(n0)]
                fs.append(tuple(o + n0 + q for q in range(n0)))
                fs += [(o + q, o + (q + 1) % n0, o + n0 + (q + 1) % n0, o + n0 + q) for q in range(n0)]
        for k in range(12):                                                       # seen from +y the right side is -x
            a = k * math.pi / 6
            B.box((cx - 1.25 * math.sin(a), y + 0.42, cz + 1.25 * math.cos(a)), (0.16, 0.06, 0.16), ink)

        def hand(minutes, L, w, m):
            a = minutes / 60 * 2 * math.pi
            dx, dz = -math.sin(a), math.cos(a)
            vs, fs = B.parts.setdefault(m, ([], []))
            o = len(vs)
            for (l, s) in ((-0.15, -1), (-0.15, 1), (L, 0.6), (L, -0.6)):
                vs.append((cx + dx * l + dz * s * w, y + 0.5, cz + dz * l - dx * s * w))
            fs.append((o, o + 1, o + 2, o + 3))
        hand(29.9, 0.8, 0.11, ink)
        hand(58, 1.2, 0.08, mat("cl_red", "#d8342c", 0.5))
        return out

    def left(B):                                                                  # windows
        glow = emit_mat("cl_sky", "#ff9a5c" if dusk else "#bfe6ff", 1.5)
        for wy in (-5.0, 2.0):
            B.box((-X + 0.1, wy, 6.6), (0.25, 5.2, 5.0), trim)
            B.box((-X + 0.25, wy, 6.6), (0.1, 4.6, 4.4), glow)
            B.box((-X + 0.32, wy, 6.6), (0.1, 0.25, 4.4), trim)
            B.box((-X + 0.32, wy, 6.6), (0.1, 4.6, 0.25), trim)

    def right(B):
        for (k, c) in enumerate(("#ff6f59", "#4361ee", "#ffd23f")):
            B.box((X - 0.1, -6.0 + k * 5.0, 6.8), (0.12, 3.0, 3.8), mat("cl_poster%d" % k, c, 0.7))

    room("cl_back", (0, Y0 - 0.25), (2 * X, 0.5), (0, Y0, 0), (0, 1, 0), back)
    room("cl_front", (0, Y1 + 0.25), (2 * X, 0.5), (0, Y1, 0), (0, -1, 0))
    room("cl_left", (-X - 0.25, 0.5), (0.5, Y1 - Y0), (-X, 0, 0), (1, 0, 0), left)
    room("cl_right", (X + 0.25, 0.5), (0.5, Y1 - Y0), (X, 0, 0), (-1, 0, 0), right)

    metal, seat = mat("cl_metal", "#7f8794", 0.4), mat("cl_seat", "#3b82d6", 0.6)
    for (dx, dy) in ((0, 0), (-6.5, 0), (6.5, 0), (-6.5, -5.2), (0, -5.2), (6.5, -5.2)) if desks else ():
        D = Batch("cl_desk")
        D.box((dx, 0.4 + dy, 2.75), (4.2, 2.3, 0.28), wood)
        for sx in (-1.8, 1.8):
            D.box((dx + sx, 0.4 + dy, 1.3), (0.2, 1.9, 2.6), metal)
        D.box((dx, -2.0 + dy, 1.35), (2.0, 1.9, 0.25), seat)
        D.box((dx, -3.0 + dy, 2.6), (2.0, 0.25, 2.0), seat)
        for sx in (-0.8, 0.8):
            D.box((dx + sx, -2.0 + dy, 0.6), (0.18, 1.6, 1.2), metal)
        obs = D.build()
        if dy or dx:
            S.occluder(obs)
    Ce = Batch("cl_ceiling")
    Ce.box((0, 0.5, H + 0.2), (2 * X + 40, 60, 0.4), mat("cl_ceil", "#fbfbf6", 0.9))
    for x in (-6, 6):
        Ce.box((x, 0, H - 0.05), (5.0, 1.6, 0.15), emit_mat("cl_lamp", "#fff7e8", 1.5 if dusk else 3.0))
    cutaway(Ce.build(shadows=False), (0, 0, H), (0, 0, -1))
    K.area_light((0, 0, H - 0.5), (9.0, 9.0), 900.0 if dusk else 1600.0, "#ffe2c4" if dusk else "#fff6ea", shadow=True, square=True)
    K.area_light((-X + 1.0, -1.0, 6.6), (11.0, 5.0), 900.0, "#ff9d5e" if dusk else "#dff1ff", shadow=True,
                 rot=(0, math.radians(-90), 0))
