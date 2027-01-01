"""Drip's two friends. Same coordinates as people.py (studs from the middle of each body part, +y = front, x = the person's right).
Kiko: teal shiny jacket, white bob, big headphones. Bram: big and gentle, orange work jacket, knitted hat, old lantern."""
import math
import people as P
from people import ell, loft, soft, tube, _nodes, _noise, _tint
from gearlib import gear

TEAL, TEALD, MINT, WHITEH, AQUA, INK, SNEAK, KSKIN = "#17a398", "#0c6b66", "#4dffc3", "#eef2f6", "#5fe3cf", "#1c1f2b", "#f4f5f8", "#c98f68"
RUST, RUSTD, FLEECE, KNIT, HAIRB, JEANS, LEATH, BSKIN, AMBER = "#c4581c", "#7c3210", "#f1e3c8", "#e0a62e", "#2a1a12", "#33405e", "#4a2c1b", "#8a5a3c", "#ffa030"


def nylon(color, dark):
    """Shiny jacket cloth with soft wrinkles."""
    m = P.cloth(color, dark); b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .36; b.inputs["Sheen Weight"].default_value = .3; b.inputs["Coat Weight"].default_value = .35; b.inputs["Coat Roughness"].default_value = .2; return m


def knit(color, dark, scale=16):
    """Rows of wool stitches."""
    m, nt, b, N, L = _nodes("knit"); co = N("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Roughness"].default_value = .95; b.inputs["Sheen Weight"].default_value = .4
    a, c = N("ShaderNodeTexWave"), N("ShaderNodeTexWave"); a.bands_direction = "Z"; c.bands_direction = "X"; a.inputs["Scale"].default_value = scale * .32; c.inputs["Scale"].default_value = scale * .32; c.inputs["Distortion"].default_value = 1.2
    for w in (a, c): L(co, w.inputs["Vector"])
    q = N("ShaderNodeMath"); q.operation = "MULTIPLY"; L(a.outputs[1], q.inputs[0]); L(c.outputs[1], q.inputs[1]); L(_tint(nt, q.outputs[0], dark, color, .0, .45), b.inputs["Base Color"]); bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = .8; bp.inputs["Distance"].default_value = .06; L(q.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"]); return m


P.RICH.update({TEAL: lambda: nylon(TEAL, "#0f7f78"), TEALD: lambda: knit(TEALD, "#06403d", 20), RUST: lambda: P.cloth("#d2642a", "#96400f"), RUSTD: lambda: P.cloth(RUSTD, "#4e1d08"), FLEECE: lambda: knit(FLEECE, "#c9b48c", 26), KNIT: lambda: knit(KNIT, "#9c6a10", 13), JEANS: lambda: P.cloth("#3b4a6d", "#222b44"), LEATH: lambda: P.rubber(LEATH, "#2c180d")})


# ---------------------------------------------------------------- Kiko
@gear("kiko", "Head")
def _(k):
    rows = [ell(rx, ry, z, 90 + op, 450 - op, 34, cy, .8) for z, rx, ry, op, cy in ((-.62, .80, .70, 60, -.04), (-.4, .84, .76, 52, -.04), (0, .80, .78, 48, -.02), (.35, .77, .77, 44, -.02), (.6, .62, .64, 34, -.03), (.78, .34, .38, 12, -.05), (.84, .1, .12, 2, -.06))]
    loft(k, rows[:2], AQUA, .4, thick=.14); loft(k, rows[1:], WHITEH, .4, thick=.14); k.sphere(.64, (0, -.10, .26), WHITEH, scale=(1.05, 1, .92), rough=.4)
    for x, l, dx, r in ((-.52, .46, -.04, .14), (-.36, .34, .0, .16), (-.18, .28, .04, .16), (.0, .25, .07, .16), (.18, .29, .08, .16), (.35, .38, .07, .15), (.5, .50, .05, .14)): tube(k, [(x * .7, .3, .74), (x, .58, .6), (x + dx * .6, .69, .62 - l * .6), (x + dx, .665, .62 - l)], r, .02, WHITEH, .4, .5)
    for s in (-1, 1):
        for i, (y, l) in enumerate(((.44, .78), (.30, .9))): tube(k, [(s * .62, y, .42), (s * .76, y + .04, 0), (s * .74, y + .08, .3 - l)], .13, .05, WHITEH, .4, .6); tube(k, [(s * .745, y + .07, -.18), (s * .75, y + .08, -.36), (s * .66, y + .12, -.62 + i * .06)], .10, .012, AQUA, .4, .6)
    tube(k, [(math.cos(math.radians(a)) * .93, -.02, .08 + math.sin(math.radians(a)) * .96) for a in range(0, 181, 18)], .085, .085, INK, .3, n=2); tube(k, [(math.cos(math.radians(a)) * .955, -.02, .10 + math.sin(math.radians(a)) * 1.0) for a in range(35, 146, 11)], .10, .10, SNEAK, .35, n=2)
    for s in (-1, 1):                                                                        # headphones with a ring of light
        k.cyl(.36, .22, (s * .93, -.02, .04), SNEAK, rot=(0, 90, 0), rough=.25, bevel=.06); k.cyl(.30, .10, (s * .80, -.02, .04), INK, rot=(0, 90, 0), rough=.7)
        for a in range(0, 360, 30): q = math.radians(a); q2 = math.radians(a + 30); tube(k, [(s * 1.05, -.02 + .23 * math.cos(q), .04 + .23 * math.sin(q)), (s * 1.05, -.02 + .23 * math.cos(q2), .04 + .23 * math.sin(q2))], .028, .028, MINT, n=1, emit=2.4)
        k.cyl(.09, .04, (s * 1.05, -.02, .04), INK, rot=(0, 90, 0))


@gear("kiko", "Torso")
def _(k):
    soft(k, [(1.03, .56, .34, 0), (.98, .84, .46, 0), (.8, 1.03, .57, 0), (.3, 1.1, .66, .01), (-.35, 1.12, .7, .01), (-.62, 1.06, .66, 0), (-.7, .98, .58, 0)], TEAL, p=.7); soft(k, [(-.62, 1.0, .6, 0), (-.72, 1.03, .63, 0), (-.92, 1.0, .6, 0), (-.98, .92, .54, 0)], TEALD, p=.7)
    tube(k, [(.62 * math.cos(math.radians(a)), .02 + .50 * math.sin(math.radians(a)), 1.04 + .05 * math.cos(math.radians(a * 2))) for a in range(0, 361, 20)], .15, .15, TEALD, n=2); k.box((.07, .05, 1.62), (0, .70, .14), SNEAK, bevel=.02, rough=.25); k.box((.1, .07, .16), (0, .735, .72), MINT, bevel=.02, emit=1.0)
    for s in (-1, 1): tube(k, [(s * .97, .42, .66), (s * .62, .66, .36), (s * .28, .70, .30)], .035, .035, SNEAK, .3); k.box((.4, .05, .07), (s * .66, .70, -.28), TEALD, rot=(0, s * 24, 0), bevel=.02)
    for a in range(5): h = (.16, .34, .52, .30, .2)[a]; k.box((.075, .04, h), (-.76 + a * .12, .695, .14), MINT, bevel=.012, emit=.9)      # sound bars on her chest
    soft(k, [(-.92, .96, .54, 0), (-1.08, .98, .56, 0)], INK, p=.7); [k.box((.12, .05, .9 - i * .12), (s * .3 * (i - .5), -.72, .15), MINT, bevel=.02, emit=.8) for s in (-1, 1) for i in (1, 2, 3)]


@gear("kiko", "Left Arm")
@gear("kiko", "Right Arm")
def _(k):
    soft(k, [(1.0, .22, .22, 0), (.96, .38, .38, 0), (.82, .52, .52, 0), (.45, .56, .56, 0), (.2, .52, .52, 0), (-.1, .57, .57, 0), (-.38, .53, .53, 0), (-.46, .44, .44, 0)], TEAL, p=.75); soft(k, [(-.40, .43, .43, 0), (-.5, .47, .47, 0), (-.62, .43, .43, 0)], TEALD, p=.75); loft(k, [ell(.585, .585, z, 0, 360, 30, 0, .75) for z in (.24, .10)], SNEAK, .3, thick=.03)
    soft(k, [(-.56, .3, .3, 0), (-.66, .38, .4, .02), (-.84, .40, .44, .04), (-.98, .36, .39, .04), (-1.06, .22, .25, .04)], KSKIN, .55, .75); tube(k, [(0, .3, -.66), (0, .49, -.76), (0, .49, -.94)], .12, .09, KSKIN, .55)


@gear("kiko", "Left Leg")
@gear("kiko", "Right Leg")
def _(k):
    soft(k, [(1.0, .44, .46, 0), (.3, .47, .49, 0), (.1, .48, .5, 0), (.05, .42, .44, 0)], INK, p=.75); soft(k, [(.1, .40, .42, 0), (-.5, .37, .39, 0), (-.7, .37, .39, 0)], "#2c3040", .8, .75); soft(k, [(-.42, .40, .42, 0), (-.46, .43, .45, 0), (-.6, .42, .44, 0)], SNEAK, p=.75)
    soft(k, [(-.56, .42, .46, 0), (-.68, .48, .60, .08), (-.82, .52, .74, .15), (-.88, .52, .75, .16)], SNEAK, .35, .72); soft(k, [(-.86, .55, .80, .16), (-1.0, .56, .82, .17)], TEAL, p=.72); [k.box((.34, .05, .05), (0, .52 + i * .1, -.62 - i * .055), MINT, rot=(-30, 0, 0), bevel=.01, emit=.8) for i in range(3)]


# ---------------------------------------------------------------- Bram
@gear("bram", "Head")
def _(k):
    loft(k, [ell(rx, ry, z, 90 + op, 450 - op, 30, cy, .75) for z, rx, ry, op, cy in ((-.45, .70, .68, 58, -.02), (-.1, .73, .73, 50, 0), (.3, .73, .74, 46, 0))], HAIRB, .7, thick=.12)
    soft(k, [(.22, .74, .74, 0), (.26, .82, .81, 0), (.5, .83, .82, 0), (.56, .77, .76, 0)], KNIT, p=.8); soft(k, [(.5, .77, .76, 0), (.72, .74, .73, 0), (.94, .58, .58, -.03), (1.08, .34, .34, -.06), (1.13, .1, .1, -.08)], KNIT, p=.85); k.sphere(.23, (0, -.08, 1.26), FLEECE, rough=.95)
    import random; g = random.Random(5)
    for i in range(46): a, b = g.uniform(0, 6.28), g.uniform(-.6, 1.5); q = (math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)); tube(k, [(q[0] * .17, -.08 + q[1] * .17, 1.26 + q[2] * .17), (q[0] * .31, -.08 + q[1] * .31, 1.26 + q[2] * .31)], .055, .012, FLEECE, .95, n=1, seg=5)
    for x, l in ((-.52, .26), (-.34, .2), (-.14, .24), (.1, .17), (.32, .24), (.5, .28)): tube(k, [(x * .95, .60, .34), (x, .70, .24), (x + .05, .66, .30 - l)], .11, .015, HAIRB, .7, .6)


@gear("bram", "Torso")
def _(k):
    import random; g = random.Random(8)
    soft(k, [(1.05, .7, .42, 0), (.98, .98, .56, 0), (.75, 1.14, .68, 0), (.2, 1.18, .78, .03), (-.5, 1.18, .82, .04), (-1.0, 1.14, .76, .02), (-1.12, 1.06, .68, 0)], RUST, p=.7); soft(k, [(-1.0, 1.15, .78, .02), (-1.1, 1.19, .82, .02), (-1.24, 1.15, .78, .02)], RUSTD, p=.7)
    for i in range(150):                                                                    # warm fleece collar
        a = math.radians(g.uniform(-40, 220)) if i % 4 else math.radians(g.uniform(0, 360)); r = g.uniform(.9, 1.1); x, y = math.cos(a) * .80 * r, math.sin(a) * .56 * r; z = 1.0 + g.uniform(-.1, .16) - .12 * max(0, math.sin(a)); k.sphere(g.uniform(.11, .17), (x, y + .02, z), FLEECE, rough=.95)
    k.box((.12, .06, 1.95), (0, .84, -.12), RUSTD, bevel=.02); [k.cyl(.085, .06, (.0, .90, z), P.GOLDEN, rot=(90, 0, 0)) for z in (.52, .08, -.36, -.8)]
    for s in (-1, 1): k.box((.62, .1, .52), (s * .60, .84, .24), RUST, rot=(0, 0, s * -5), bevel=.05); k.box((.68, .13, .17), (s * .60, .86, .5), RUSTD, rot=(0, 0, s * -5), bevel=.04); k.box((.66, .1, .5), (s * .62, .87, -.68), RUST, rot=(0, 0, s * -5), bevel=.05)
    k.box((.34, .05, .34), (.62, .925, -.66), "#7a8f5a", rot=(0, 9, 0), bevel=.02); [k.box((.03, .06, .1), (.62 + x, .94, -.66 + z), FLEECE, rot=(0, 9, 0), bevel=0) for x, z in ((-.12, .19), (.05, .19), (-.05, -.19), (.12, -.19))]


@gear("bram", "Left Arm")
@gear("bram", "Right Arm")
def _(k):
    soft(k, [(1.03, .26, .26, 0), (.98, .46, .46, 0), (.8, .60, .60, 0), (.4, .62, .62, 0), (0, .58, .58, 0), (-.35, .61, .61, 0), (-.42, .5, .5, 0)], RUST, p=.75); soft(k, [(-.34, .62, .62, 0), (-.42, .66, .66, 0), (-.56, .62, .62, 0), (-.6, .5, .5, 0)], FLEECE, p=.78)
    soft(k, [(-.5, .36, .36, 0), (-.62, .45, .47, .02), (-.84, .48, .52, .04), (-1.0, .43, .46, .04), (-1.1, .26, .3, .04)], BSKIN, .55, .75); tube(k, [(0, .34, -.64), (0, .57, -.76), (0, .57, -.98)], .14, .11, BSKIN, .55)


@gear("bram", "Left Arm")
def _(k):                                                                                   # the old lantern hangs from his hand
    z0 = -1.12; tube(k, [(-.0, .1 + .36 * math.cos(math.radians(a)), z0 - .28 + .36 * math.sin(math.radians(a))) for a in range(0, 181, 20)], .035, .035, P.GOLDEN, n=2); k.cyl(.20, .16, (0, .1, z0 - .30), P.GOLDEN, r2=.10); k.cyl(.40, .10, (0, .1, z0 - .42), P.GOLDEN); k.cyl(.40, .14, (0, .1, z0 - 1.16), P.GOLDEN)
    k.sphere(.23, (0, .1, z0 - .80), "#ffd27a", scale=(1, 1, 1.3), emit=5.0); [k.cyl(.03, .72, (.33 * math.cos(q), .1 + .33 * math.sin(q), z0 - .79), P.GOLDEN, bevel=0, sides=8) for q in [math.radians(45 + 60 * i) for i in range(6)]]


@gear("bram", "Left Leg")
@gear("bram", "Right Leg")
def _(k):
    soft(k, [(1.0, .5, .52, 0), (.2, .53, .55, 0), (-.3, .52, .54, 0), (-.42, .54, .56, 0), (-.46, .46, .48, 0)], JEANS, p=.75); soft(k, [(-.36, .57, .59, 0), (-.42, .59, .61, 0), (-.52, .56, .58, 0)], "#6d7da3", .85, .75)
    soft(k, [(-.44, .48, .5, 0), (-.62, .54, .62, .06), (-.8, .58, .8, .16), (-.92, .58, .82, .18)], LEATH, p=.75); soft(k, [(-.90, .62, .88, .18), (-1.0, .62, .88, .18)], "#1a120d", p=.75); [k.box((.4, .05, .05), (0, .56 + i * .1, -.55 - i * .07), FLEECE, rot=(-32, 0, 0), bevel=.01) for i in range(3)]
