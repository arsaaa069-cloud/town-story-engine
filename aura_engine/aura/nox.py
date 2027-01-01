"""Nox, the hero.
Long black coat, violet inside, silver edges, one steel shoulder, messy black hair with one white lock. Same coordinates as people.py."""
import math
import people as P
from people import ell, loft, soft, tube
from friends import nylon
from gearlib import gear

COAT, LIN, SILV, SHIRT, STEEL, NHAIR, LOCK, NSKIN, GLOW, PANT, NBOOT = "#0d0c13", "#4a1fb0", "#b9c0d4", "#17151f", "#343a4c", "#0f0d16", "#e6e8f6", "#f1cfb4", "#8a4dff", "#15141c", "#0b0b10"


def leather(a, b):
    m = P.cloth(a, b); q = m.node_tree.nodes["Principled BSDF"]; q.inputs["Roughness"].default_value = .42; q.inputs["Coat Weight"].default_value = .35; q.inputs["Coat Roughness"].default_value = .25; return m


def lining():
    m = nylon("#6a35e6", "#3a14a8"); q = m.node_tree.nodes["Principled BSDF"]; q.inputs["Emission Color"].default_value = (.16, .03, .60, 1); q.inputs["Emission Strength"].default_value = .55; return m


P.RICH.update({COAT: lambda: leather("#15131d", "#08070c"), LIN: lambda: lining(), SILV: lambda: P.iron("#8f97ad", "#e4e9f6", .22), STEEL: lambda: P.iron("#262b3a", "#66708c", .28), SHIRT: lambda: P.cloth("#1f1c2a", "#100e17"), PANT: lambda: P.cloth("#1a1823", "#0c0b11"), NBOOT: lambda: P.rubber("#15131c", "#08070b")})


@gear("nox", "Head")
def _(k): k.sphere(.045, (-.66, .10, -.30), GLOW, emit=2.0); tube(k, [(-.66, .10, -.33), (-.67, .10, -.50)], .02, .02, SILV, n=1)                    # one small earring; the hair is a real Roblox hair (make_assets.HAIR)


def edge(op_top, op_low): return [(1.0, .86, .47, op_top), (.92, 1.08, .60, op_top + 2), (.5, 1.13, .70, op_top + 4), (-.1, 1.06, .68, op_top + 6), (-.75, 1.05, .68, op_top + 9), (-1.3, 1.16, .80, op_top + 14), (-2.0, 1.34, 1.02, op_low - 4), (-2.7, 1.54, 1.26, op_low), (-3.05, 1.64, 1.38, op_low + 2)]


@gear("nox", "Torso")
def _(k):
    soft(k, [(1.12, .46, .40, 0), (1.0, .72, .42, 0), (.85, .92, .50, 0), (.2, .94, .56, .01), (-.5, .88, .54, 0), (-1.0, .92, .54, 0)], SHIRT, p=.7); tube(k, [(.50 * math.cos(math.radians(a)), .02 + .43 * math.sin(math.radians(a)), 1.12) for a in range(0, 361, 24)], .10, .10, SHIRT, n=2)
    out, inn = [], []
    for z, rx, ry, op in edge(26, 54):
        d = max(0, -.6 - z); r = ell(rx, ry, z, 90 + op, 450 - op, 56, -.03 - d * .06, .74); r = [(x * (1 + .020 * d * math.sin(i * .72)), y * (1 + .035 * d * math.sin(i * .72 + .5)) - .05 * d, q - (.10 * abs(math.sin(i * .9)) if z < -3 else 0)) for i, (x, y, q) in enumerate(r)]; out.append(r); inn.append([(x * .955, y * .93, q + .01) for x, y, q in r])
    loft(k, out, COAT, thick=.07); loft(k, inn, LIN, thick=.02)
    for j in (0, -1): tube(k, [(r[j][0], r[j][1] + .02, r[j][2]) for r in out], .045, .045, SILV, n=3)
    tube(k, [(x, y, z) for x, y, z in out[-1]], .03, .03, SILV, n=1)
    C = [ell(rx, ry, z, 90 + op, 450 - op, 30, cy, .8) for z, rx, ry, op, cy in ((.92, .88, .56, 38, 0), (1.12, .84, .60, 40, -.04), (1.42, .94, .76, 46, -.10), (1.66, 1.02, .88, 52, -.16))]; loft(k, C, COAT, thick=.07); loft(k, [[(x * .95, y * .94, z) for x, y, z in r] for r in C], LIN, thick=.02); tube(k, C[-1], .04, .04, SILV, n=1); [tube(k, [r[j] for r in C], .04, .04, SILV, n=2) for j in (0, -1)]       # high standing collar
    for r0, wd, col, em in ((.50, .05, GLOW, 2.2), (.36, .025, SILV, 0)): tube(k, [(r0 * math.cos(math.radians(a)), -.80, .20 + r0 * math.sin(math.radians(a))) for a in range(0, 361, 15)], wd, wd, col, n=1, emit=em)          # the black sun on his back
    for a in range(0, 360, 45): q = math.radians(a); tube(k, [(.58 * math.cos(q), -.79, .20 + .58 * math.sin(q)), ((.98 if a == 270 else .74) * math.cos(q), -.79, .20 + (1.5 if a == 270 else .74) * math.sin(q))], .045, .006, GLOW, n=1, emit=2.2)
    for s in (-1, 1): k.poly([(s * .16, .86), (s * .60, .92), (s * .72, .30), (s * .40, -.30)][::s], .05, .60, COAT, bevel=.02); tube(k, [(-s * .16, .67, .86), (-s * .40, .67, -.30), (-s * .72, .64, .30)], .025, .025, SILV, n=1)
    k.box((1.75, .1, .20), (0, .50, -.72), "#0b0b10", bevel=.03); k.cyl(.21, .09, (0, .60, -.72), SILV, rot=(90, 0, 0)); k.cyl(.17, .1, (.055, .62, -.68), SHIRT, rot=(90, 0, 0)); tube(k, [(.62, .57, .92), (.1, .64, .1), (-.55, .58, -.62)], .055, .055, "#0b0b10", n=3, flat=.5); [k.box((.12, .07, .15), (.62 - 1.17 * u, .66, .92 - 1.54 * u), SILV, rot=(0, -37, 0), bevel=.02) for u in (.25, .5, .75)]       # crescent buckle, strap
    for i, (r, z, o) in enumerate(((.74, 1.02, 0), (.68, .80, .06), (.60, .58, .10))): k.sphere(r, (1.46 + o, 0, z), STEEL, scale=(1, .98, .50), rough=.3); k.torus(r * .97, .035, (1.46 + o, 0, z - .05), SILV)                                       # one steel shoulder
    for a, l in ((-.34, .55), (0, .85), (.34, .55)): tube(k, [(1.52, a, 1.24), (1.74 + l * .12, a * 1.2, 1.34 + l * .5), (1.84 + l * .32, a * 1.3, 1.30 + l)], .13, .008, STEEL, n=4)


@gear("nox", "Left Arm")
@gear("nox", "Right Arm")
def _(k):
    soft(k, [(1.0, .22, .22, 0), (.96, .40, .40, 0), (.82, .50, .50, 0), (.4, .51, .51, 0), (0, .48, .48, 0), (-.3, .52, .52, 0), (-.56, .58, .58, 0), (-.6, .48, .48, 0)], COAT, p=.74); k.torus(.55, .04, (0, 0, -.56), SILV)
    for z in (-.12, -.30): loft(k, [ell(.545 + (.02 if z < -.2 else 0), .545 + (.02 if z < -.2 else 0), z + d, 0, 360, 28, 0, .74) for d in (.04, -.04)], SILV, .3, thick=.03)
    soft(k, [(-.5, .3, .3, 0), (-.6, .38, .4, .02), (-.80, .41, .45, .04)], "#0b0b10", p=.75); soft(k, [(-.78, .405, .445, .04), (-.96, .37, .40, .04), (-1.05, .22, .25, .04)], NSKIN, .55, .75); tube(k, [(0, .3, -.62), (0, .5, -.74), (0, .5, -.92)], .12, .09, NSKIN, .55); k.box((.5, .06, .07), (0, .47, -.72), SILV, bevel=.02)


@gear("nox", "Left Leg")
@gear("nox", "Right Leg")
def _(k):
    soft(k, [(1.0, .43, .45, 0), (.2, .43, .45, 0), (-.2, .40, .42, 0)], PANT, p=.75); soft(k, [(.02, .44, .46, 0), (-.02, .49, .51, 0), (-.5, .45, .47, 0), (-.7, .47, .56, .06), (-.82, .50, .70, .14), (-.94, .50, .74, .16)], NBOOT, p=.75); soft(k, [(-.92, .53, .78, .16), (-1.0, .53, .78, .16)], STEEL, p=.75)
    for z in (-.10, -.34): tube(k, [(x, y, z) for x, y, _ in ell(.50, .52, z, 0, 360, 20, 0, .75)], .035, .035, "#0b0b10", n=1); k.box((.16, .07, .13), (0, .52, z), SILV, bevel=.02)
