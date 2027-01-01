"""Draws the faces. sleepy = heavy lids, big soft eyes; sharp = long, slanted eyes; light = only burning light in the dark (for giants and monsters)."""
import math, os
from PIL import Image, ImageDraw, ImageFilter
H = os.path.dirname(os.path.abspath(__file__))
EX, EY, MY = (344, 680), 500, 760                      # eyes and mouth on the 1024 face picture


def canvas(): return Image.new("RGBA", (2048, 2048), (0, 0, 0, 0))
def save(im, n): im.resize((1024, 1024), Image.LANCZOS).save(os.path.join(H, "faces", n + ".png"), optimize=True)


def sleepy(name, lid=.5, look=(0, 0), brow=0, mouth="flat", low=.0, iris=((52, 84, 122), (122, 179, 222)), power=None, lash=0, thick=28):
    """Sleepy eyes: heavy straight lid, big grey-blue iris. lid = how much is covered, 1 = closed."""
    im = canvas(); d = ImageDraw.Draw(im); ink = (28, 24, 34, 255)
    for i, x in enumerate(EX):
        cx, cy, w, h = x * 2 + (-14 if i == 0 else 14), EY * 2, 196, 188
        if lid >= 1:
            d.arc([cx - w, cy - 70, cx + w, cy + 90], 15, 165, fill=ink, width=26)
        else:
            m = Image.new("L", im.size, 0); md = ImageDraw.Draw(m); md.ellipse([cx - w, cy - h, cx + w, cy + h], fill=255)
            top = cy - h + 2 * h * lid; md.rectangle([0, 0, 2048, top], fill=0)
            if low: md.rectangle([0, cy + h - 2 * h * low, 2048, 2048], fill=0)
            e = canvas(); ed = ImageDraw.Draw(e); ed.rectangle([0, 0, 2048, 2048], fill=(238, 242, 248, 255))
            ix, iy, r = cx + look[0] * 78, cy + 32 + look[1] * 60, 118
            for k in range(r, 0, -2):
                u = k / r; ed.ellipse([ix - k, iy - k * 1.12, ix + k, iy + k * 1.12], fill=tuple(int(p + (q - p) * (1 - u)) for p, q in zip(*iris)) + (255,))
            ed.ellipse([ix - 50, iy - 58, ix + 50, iy + 58], fill=(16, 18, 30, 255)); ed.ellipse([ix + 18, iy - 56, ix + 68, iy - 6], fill=(255, 255, 255, 255))
            ed.rectangle([0, 0, 2048, top + 34], fill=(150, 160, 185, 90))
            if power:                                                                  # the whole eye is light: colour at the edge, white in the middle
                for k in range(260, 0, -4): u = min(1, k / 215); ed.ellipse([cx - k, iy - k, cx + k, iy + k], fill=tuple(int(255 + (c - 255) * u ** 2.2) for c in power) + (255,))
            im.paste(e, (0, 0), m)
            half = w * math.sqrt(max(0.05, 1 - ((top - cy) / h) ** 2)); d.line([cx - half - 26, top + 4, cx + half + 26, top + 4], fill=ink, width=30)
            s = -1 if i == 0 else 1; d.line([cx + s * (half + 20), top + 4, cx + s * (half + 62), top + 34], fill=ink, width=20)
            for q in range(lash): d.line([cx + s * (half - 10 - q * 44), top + 2, cx + s * (half + 44 - q * 40), top - 44 - q * 10], fill=ink, width=18)
        s = 1 if i == 0 else -1; by = cy - 262; d.line([cx - 140, by + s * brow, cx + 140, by - s * brow], fill=ink, width=thick)
    bl = canvas(); bd = ImageDraw.Draw(bl)
    for x in EX: bd.ellipse([x * 2 - 170 + (-50 if x < 512 else 50), EY * 2 + 190, x * 2 + 170 + (-50 if x < 512 else 50), EY * 2 + 350], fill=(238, 112, 104, 120))
    im = Image.alpha_composite(bl.filter(ImageFilter.GaussianBlur(46)), im); d = ImageDraw.Draw(im); x, y = 1024, MY * 2 - 40
    if mouth == "flat": d.line([x - 84, y, x + 84, y], fill=ink, width=20)
    if mouth == "smile": d.arc([x - 90, y - 80, x + 90, y + 40], 25, 120, fill=ink, width=20)
    if mouth == "smirk": d.line([x - 70, y + 8, x + 40, y + 4, x + 92, y - 30], fill=ink, width=20, joint="curve")
    if mouth == "grin": d.chord([x - 110, y - 90, x + 110, y + 60], 0, 180, fill=(255, 255, 255, 255), outline=ink, width=14)
    if mouth == "talk": d.ellipse([x - 50, y - 30, x + 50, y + 34], fill=(74, 26, 34, 255), outline=ink, width=14)
    save(im, name)


def sharp(name, lid=0.0, look=0.0, mouth="flat", power=False, closed=False, wide=0.0, brow="sharp", iris=1.0, tint=(70, 44, 190), tear=False, glow=(120, 70, 255), ink=(16, 13, 24, 255)):
    """Sharp eyes: long, slanted, a heavy upper line, violet-blue iris that catches light. lid 0-1 = how sleepy."""
    im = canvas(); d = ImageDraw.Draw(im);
    for i, x in enumerate(EX):
        s, cx, cy = (1 if i == 0 else -1), x * 2 + (-8 if i == 0 else 8), EY * 2 + 6; k = 1 + wide; f = lambda P: [(cx + s * a, cy + b * k) for a, b in P]
        top = [(-236, -92), (-120, -98 + 60 * lid), (20, -60 + 62 * lid), (176, 40)]; low = [(120, 84), (-20, 108), (-140, 78)]
        if brow == "sad": top, low = [(-232, 24), (-150, -30 + 44 * lid), (0, -84 + 62 * lid), (118, -92 + 58 * lid), (184, -34 + 30 * lid)], [(150, 74), (0, 112), (-150, 92)]          # drooping outside, high inside: hurt, not angry
        if brow == "up": top = [(-228, -40), (-150, -112), (0, -138), (120, -120), (180, -44)]; low = [(140, 84), (0, 118), (-150, 90)]          # wide open
        if closed: d.line(f([(-226, 6), (-110, 58), (20, 74), (166, 60)]), fill=ink, width=34, joint="curve"); d.line(f([(-226, 6), (-268, -22)]), fill=ink, width=24)
        else:
            m = Image.new("L", im.size, 0); ImageDraw.Draw(m).polygon(f(top + low), fill=255); e = canvas(); ed = ImageDraw.Draw(e); ed.rectangle([0, 0, 2048, 2048], fill=(232, 234, 246, 255)); ix, iy = cx + s * -14 + look * 60, cy + 10
            if power:
                for q in range(260, 0, -4): u = min(1, q / 210); ed.ellipse([ix - q, iy - q, ix + q, iy + q], fill=tuple(int(255 + (c - 255) * u ** 1.6) for c in glow) + (255,))
            else:
                for q in range(int(104 * iris), 0, -2): u = q / (104 * iris); ed.ellipse([ix - q, iy - q * 1.1, ix + q, iy + q * 1.1], fill=tuple(int(c + e * (1 - u)) for c, e in zip(tint, (100, 110, 65))) + (255,))
                ed.ellipse([ix - 34, iy - 62, ix + 34, iy + 62], fill=(10, 6, 26, 255)); ed.ellipse([ix + 22, iy - 58, ix + 62, iy - 18], fill=(255, 255, 255, 255))
            ed.polygon([(px, py + 26) for px, py in f(top)] + f(top)[::-1], fill=(120, 116, 160, 130)); im.paste(e, (0, 0), m); d.line(f(top), fill=ink, width=40, joint="curve"); d.polygon(f([(-222, -74), (-300, -132), (-236, -112)]) if brow == "sharp" else f([(-226, 6), (-292, 50), (-214, 42)]), fill=ink); d.line(f(low), fill=ink, width=10, joint="curve")
        by = cy - 226 + 36 * lid; d.polygon([(cx + s * a, by + b) for a, b in dict(sharp=((-250, -36), (-100, -62), (170, 44), (176, 72), (-100, -12)), sad=((-250, 36), (-90, -26), (170, -84), (178, -54), (-84, 24)), up=((-240, -40), (-90, -110), (150, -96), (156, -62), (-86, -66)))[brow]], fill=ink)
    x, y = 1024, MY * 2 - 30; base = im; im = canvas(); d = ImageDraw.Draw(im)                    # the mouth is drawn on its own sheet and put on bigger
    if mouth == "flat": d.line([x - 78, y, x + 78, y - 4], fill=ink, width=18)
    if mouth == "smirk": d.line([x - 84, y + 6, x + 30, y + 8, x + 104, y - 34], fill=ink, width=20, joint="curve")
    if mouth == "talk": d.polygon([(x - 62, y - 22), (x + 62, y - 26), (x + 40, y + 34), (x - 40, y + 34)], fill=(70, 22, 34, 255)); d.line([x - 66, y - 22, x + 66, y - 26], fill=ink, width=16)
    if mouth == "grin": d.chord([x - 120, y - 96, x + 120, y + 74], 0, 180, fill=(255, 255, 255, 255), outline=ink, width=15); d.line([x - 104, y + 22, x + 104, y + 22], fill=(120, 110, 125, 255), width=6)
    if mouth == "shout": d.rounded_rectangle([x - 112, y - 60, x + 112, y + 96], 44, fill=(74, 18, 28, 255), outline=ink, width=16); d.rounded_rectangle([x - 88, y - 50, x + 88, y - 14], 12, fill=(255, 255, 255, 255)); d.ellipse([x - 60, y + 38, x + 60, y + 92], fill=(214, 92, 96, 255))
    if mouth == "teeth": d.rounded_rectangle([x - 110, y - 40, x + 110, y + 50], 26, fill=(255, 255, 255, 255), outline=ink, width=16); [d.line([x + q, y - 34, x + q, y + 44], fill=(150, 140, 155, 255), width=6) for q in (-66, -22, 22, 66)]; d.line([x - 104, y + 5, x + 104, y + 5], fill=(150, 140, 155, 255), width=6)
    if tear:
        for c_, q in ((EX[0] * 2 - 70, 90), (EX[1] * 2 + 70, 20)): b = ImageDraw.Draw(base); b.line([c_, EY * 2 + 104, c_, EY * 2 + 200 + q], fill=(196, 230, 255, 215), width=26); b.ellipse([c_ - 38, EY * 2 + 170 + q, c_ + 38, EY * 2 + 262 + q], fill=(150, 210, 255, 245)); b.ellipse([c_ - 18, EY * 2 + 190 + q, c_ + 2, EY * 2 + 216 + q], fill=(255, 255, 255, 255))
    if mouth == "sad": d.arc([x - 84, y - 6, x + 84, y + 90], 205, 335, fill=ink, width=18)
    if mouth == "soft": d.arc([x - 84, y - 66, x + 84, y + 24], 28, 152, fill=ink, width=18)
    if mouth == "gasp": d.ellipse([x - 46, y - 40, x + 46, y + 62], fill=(70, 22, 34, 255), outline=ink, width=15)
    if mouth == "whisper": d.ellipse([x - 40, y - 20, x + 40, y + 26], fill=(70, 22, 34, 255), outline=ink, width=14)
    z = dict(talk=1.7, shout=1.75, grin=1.45, teeth=1.5, gasp=1.7, whisper=1.6, sad=1.35, soft=1.35, smirk=1.25).get(mouth, 1.1); im = im.transform(im.size, Image.AFFINE, (1 / z, 0, x - x / z, 0, 1 / z, y - y / z), Image.BICUBIC); base.alpha_composite(im); save(base, name)


def light(name, kind, hot=(255, 48, 26), core=(255, 214, 150)):
    """Only light in a black helmet: eyes and mouth glow (aura_render makes this picture shine)."""
    im = canvas(); d = ImageDraw.Draw(im); hot, core = tuple(hot) + (255,), tuple(core) + (255,)
    for i, x in enumerate(EX):
        s, cx, cy = (1 if i == 0 else -1), x * 2, EY * 2
        if kind == "shock":
            d.ellipse([cx - 165, cy - 175, cx + 165, cy + 175], fill=hot); d.ellipse([cx - 135, cy - 145, cx + 135, cy + 145], fill=core); d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=(20, 4, 4, 255))
        elif kind == "proud": d.arc([cx - 215, cy - 130, cx + 215, cy + 260], 200, 340, fill=hot, width=84); d.arc([cx - 200, cy - 112, cx + 200, cy + 262], 203, 337, fill=core, width=40)
        elif kind == "beg":                                                    # huge wet eyes, eyebrows of light, a mouth that shakes
            d.ellipse([cx - 235, cy - 215, cx + 235, cy + 235], fill=hot); d.ellipse([cx - 205, cy - 185, cx + 205, cy + 205], fill=core); d.ellipse([cx - 84, cy - 10, cx + 84, cy + 158], fill=(20, 4, 4, 255)); d.ellipse([cx - 60, cy + 8, cx - 4, cy + 64], fill=(255, 255, 255, 255)); d.line([cx - s * 230, cy - 250, cx + s * 170, cy - 390], fill=hot, width=46)
        elif kind in ("dread", "dread_talk"):                                    # proud, but afraid: the angry eyes torn wide open, tiny pupils, a small frown of light between them
            for g, c in ((1.0, hot), (.76, core)): d.polygon([(cx + s * px * g, cy - 20 + py * g) for px, py in [(-262, -215), (-60, -150), (205, -20), (222, 60), (150, 150), (-30, 176), (-190, 120), (-240, 0)]], fill=c)
            d.ellipse([cx - 38 + s * 24, cy - 28, cx + 38 + s * 24, cy + 48], fill=(20, 4, 4, 255)); d.line([cx - s * 290, cy - 330, cx + s * 210, cy - 150], fill=hot, width=44)
        else:
            k = 1.25 if kind == "shout" else 1
            for g, c in ((1.0, hot), (.66, core)):
                P = [(-250, -135), (215, 44), (190, 100), (-20, 108), (-195, 36)]; d.polygon([(cx + s * px * g, cy + py * g * k) for px, py in P], fill=c)
    if kind == "proud": d.chord([690, 1180, 1358, 1640], 8, 172, fill=hot); d.chord([740, 1240, 1308, 1600], 10, 170, fill=core)
    if kind == "shout":
        P = [(640, 1350), (1408, 1350), (1300, 1640), (748, 1640)]; d.polygon(P, fill=hot)
        for a in range(5): d.polygon([(660 + a * 152, 1346), (800 + a * 140, 1346), (732 + a * 146, 1470)], fill=(18, 14, 18, 255))
        for a in range(4): d.polygon([(770 + a * 130, 1644), (890 + a * 130, 1644), (830 + a * 130, 1540)], fill=(18, 14, 18, 255))
    if kind in ("dread", "dread_talk"):                                            # clenched teeth / open while he talks
        h = 1680 if kind == "dread_talk" else 1560; P = [(730, 1420), (1318, 1420), (1270, h), (778, h)]; d.polygon(P, fill=hot); n = 6
        for a in range(n): x0 = 752 + a * 92; d.polygon([(x0, 1440), (x0 + 84, 1440), (x0 + 42, 1440 + (h - 1420) * .42)], fill=core); d.polygon([(x0 + 10, h - 18), (x0 + 74, h - 18), (x0 + 42, h - 18 - (h - 1420) * .36)], fill=core)
    if kind == "shock": d.ellipse([930, 1450, 1118, 1680], fill=hot); d.ellipse([958, 1480, 1090, 1650], fill=(40, 6, 6, 255))
    if kind == "beg": d.line([(1024 + (a - 8) * 42, 1560 + 46 * math.sin(a * 1.55) + 5 * (a - 8) ** 2 * .22) for a in range(17)], fill=hot, width=44, joint="curve")
    save(im, name)
