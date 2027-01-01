"""Who is the hero and who is the villain of this film, and what colour are they? The battlefield, the risen army, the glove and the chains ask here."""
import colorsys, json, os
H = os.path.dirname(os.path.abspath(__file__)); HERO, BAD = "nox", "king"; CARDS = {}; HEROES, VILLAINS = ("nox", "kiko", "bram", "drip", "rook"), ("king",)


def choose(names, hero=None, villain=None):
    """A film may say it itself (HERO = "kai", VILLAIN = "morrow"); otherwise the first of each kind that is in the film."""
    global HERO, BAD
    names = sorted(names); CARDS.clear()
    for n in names:
        p = "%s/people/%s/card.json" % (H, n)
        if os.path.exists(p): CARDS[n] = json.load(open(p, encoding="utf8"))
    role = lambda r, old: [n for n in names if CARDS.get(n, {}).get("role") == r] + [n for n in old if n in names]
    HERO = hero or (role("hero", HEROES) + ["nox"])[0]; BAD = villain or (role("villain", VILLAINS) + ["king"])[0]


def _turn(c, base, goal):
    """The same light or dark, strong or weak, but in the other person's colour."""
    f = lambda h: colorsys.rgb_to_hls(*[int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]); h, l, s = f(c); g = f(goal); q = colorsys.hls_to_rgb((h + g[0] - f(base)[0]) % 1, l, s * min(1, g[2] * 1.15)); return "#%02x%02x%02x" % tuple(round(v * 255) for v in q)


def tint(c): return _turn(c, "#7a2cff", CARDS[HERO]["aura"]["color"]) if HERO in CARDS else c          # violet things belong to the hero
def heat(c): return _turn(c, "#ff3208", CARDS[BAD]["aura"]["color"]) if BAD in CARDS else c            # red hot things belong to the villain
