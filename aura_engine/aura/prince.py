"""Prince Rook: gold coat, white fur, red cape, a small golden circlet, fire. Real Roblox hair (make_assets.HAIR). Same coordinates as people.py."""
import math
import people as P
from people import ell, loft, soft, tube
from gearlib import gear
from friends import nylon

GCOAT, FUR, RCAPE, GTRIM, WHT, PBOOT, RUBY, PSKIN = "#e0a21c", "#f6f1ea", "#b0121c", "#ffd766", "#f3efe8", "#3a1810", "#ff2a3c", "#f3cfae"
P.RICH.update({GCOAT: lambda: P.iron("#c27c0c", "#ffd45e", .34), GTRIM: lambda: P.iron("#d79a24", "#ffe9a0", .2), RCAPE: lambda: P.cloth("#c4141f", "#6d0711"), WHT: lambda: P.cloth("#fbf8f2", "#cfc8bd"), FUR: lambda: P.cloth("#ffffff", "#d9d3cb"), PBOOT: lambda: P.rubber("#4a2216", "#2a110a")})


@gear("rook", "Head")
def _(k):
    tube(k, ell(.70, .70, .30, 0, 360, 32, 0, .85), .045, .045, GTRIM, n=1); k.sphere(.085, (0, .70, .34), RUBY, emit=1.4)
    for a in range(30, 151, 20): q = math.radians(a); tube(k, [(.70 * math.cos(q), .70 * math.sin(q), .30), (.73 * math.cos(q), .73 * math.sin(q), .58 - .012 * abs(a - 90) * .35)], .06, .008, GTRIM, n=1)


@gear("rook", "Torso")
def _(k):
    soft(k, [(1.10, .48, .42, 0), (.95, .92, .53, 0), (.3, 1.0, .60, .01), (-.4, .90, .56, 0), (-1.0, .97, .58, 0)], GCOAT, p=.74); k.poly([(-.30, .95), (.30, .95), (.26, -.95), (-.26, -.95)], .05, .585, WHT, bevel=.02)
    for z in (.62, .28, -.06, -.40): k.sphere(.065, (-.42, .60, z), GTRIM); k.sphere(.065, (.42, .60, z), GTRIM); tube(k, [(-.42, .61, z), (0, .665, z - .06), (.42, .61, z)], .03, .03, GTRIM, n=2)
    soft(k, [(-.58, 1.0, .62, 0), (-.80, 1.0, .62, 0)], PBOOT, p=.75); k.box((.40, .1, .30), (0, .64, -.69), GTRIM, bevel=.04); k.sphere(.09, (0, .71, -.69), RUBY, emit=1.2)
    for i in range(22): a = math.radians(i * 360 / 22); k.sphere(.27, (.88 * math.cos(a), .60 * math.sin(a) - .02, .98 + .06 * math.sin(i * 2.4)), FUR, scale=(1, 1, .85))
    loft(k, [[(x * (.98 + .13 * q), -.62 - .11 * q - .05 * (q > 5) + .10 * math.sin(x * 7 + q * .5) * min(1, q / 3), .95 - q * .53) for x in [i / 11 - 1 for i in range(23)]] for q in range(8)], RCAPE, thick=.06); tube(k, [(x * 1.90, -.62 - .11 * 7 - .05 + .10 * math.sin(x * 7 + 3.5), .95 - 7 * .53) for x in [i / 11 - 1 for i in range(23)]], .05, .05, GTRIM, n=1)
    loft(k, [ell(rx, ry, z, 105, 435, 36, 0, .8) for z, rx, ry in ((-.8, .99, .62), (-1.3, 1.12, .76), (-1.9, 1.24, .92))], GCOAT, thick=.06)
    for s in (-1, 1): k.sphere(.62, (s * 1.42, 0, .92), GTRIM, scale=(1, .95, .55)); [tube(k, [(s * (1.42 + .55 * math.cos(q)), .52 * math.sin(q), .84), (s * (1.46 + .58 * math.cos(q)), .55 * math.sin(q), .52)], .05, .03, GTRIM, n=1) for q in [math.radians(a) for a in range(-80, 81, 20)]]


@gear("rook", "Left Arm")
@gear("rook", "Right Arm")
def _(k): soft(k, [(1.0, .3, .3, 0), (.82, .49, .49, 0), (.2, .50, .50, 0), (-.3, .50, .50, 0), (-.52, .57, .57, 0), (-.58, .46, .46, 0)], GCOAT, p=.76); soft(k, [(-.42, .60, .60, 0), (-.60, .60, .60, 0)], FUR, p=.8); soft(k, [(-.6, .40, .43, .02), (-.96, .38, .42, .04), (-1.05, .22, .26, .04)], WHT, .7, .78); tube(k, [(0, .3, -.64), (0, .5, -.76), (0, .5, -.92)], .12, .09, WHT, .7)


@gear("rook", "Left Leg")
@gear("rook", "Right Leg")
def _(k): soft(k, [(1.0, .43, .45, 0), (.1, .43, .45, 0), (-.2, .41, .43, 0)], WHT, p=.75); soft(k, [(.06, .50, .52, 0), (0, .52, .54, 0), (-.5, .47, .49, 0), (-.72, .49, .60, .08), (-.94, .51, .76, .16), (-1.0, .51, .76, .16)], PBOOT, p=.76); tube(k, ell(.53, .55, .03, 0, 360, 20, 0, .76), .04, .04, GTRIM, n=1)
