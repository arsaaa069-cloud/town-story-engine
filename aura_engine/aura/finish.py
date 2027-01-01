"""Captions and picture effects, and the finished mp4.  finish.py finish <film>   |   still <film> <second>
lines   " | " starts a new caption part. style: narrator (white) | hero (white) | friend (cream
        italic) | shout (big gold capitals) | whisper (small italic). "top": true puts it at the top. "file": the voice for
        this line ("say" = how to speak it, if that differs from the caption); without a file the line is silent until there is one (--temp makes free stand-in voices).
fx      times in seconds; places are 0..1 of the picture (x right, y down); colours "#rrggbb".
        ink     black-and-paper drawing with burst lines; "center" = where the lines start, "keep" [x, y, rx, ry] stays in
                colour, "invert": true = black paper, "accent" = colour of the lines
        speed   burst lines only              ring   shock ring on the floor: "center", "size", "color", "flat" (0.3)
        drain   colour leaves the world: "amount", "keep"      beam   light from "x","y" up to the top: "color", "width"
        flash   one white picture, fades      shake  "size" (0.02)    glint  star on an eye: "center", "size"
        dark    darker edges and sky: "amount"
lens    False = no glow and no fine light lines round bright things
bright  1.25 lifts dark pictures so faces read on a phone (1.0 = as drawn)
"""
import argparse, glob, importlib.util, json, math, os, random, subprocess, sys, wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SR = 48000
WINF = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
FONT = dict(bold=["palab.ttf", "georgiab.ttf", "timesbd.ttf"], italic=["palabi.ttf", "georgiaz.ttf", "timesbi.ttf"])
STYLE = dict(narrator=("bold", .040, (255, 255, 255), None), hero=("bold", .044, (255, 255, 255), None),
             friend=("italic", .042, (255, 240, 205), None), whisper=("italic", .034, (240, 240, 245), None),
             shout=("bold", .062, (255, 246, 214), (236, 186, 92)))


def lens(img):
    """What a real cinema lens does: a warm glow round lights, a thin blue line through very bright ones, a little more contrast."""
    h, w = img.shape[:2]; f = img.astype(np.float32) / 255; s = 4; small = cv2.resize(f * np.clip((f.max(2) - .80) / .20, 0, 1)[..., None], (w // s, h // s), interpolation=cv2.INTER_AREA)
    halo = cv2.resize(cv2.GaussianBlur(small, (0, 0), w / s * .030), (w, h)) * np.array((.45, .70, 1.0), np.float32); core = np.clip(small - .55, 0, 1); line = cv2.blur(cv2.blur(core, (int(w / s * .55) | 1, 1)), (int(w / s * .25) | 1, 3)); line = cv2.resize(line.mean(2), (w, h))[..., None] * np.array((1.0, .55, .38), np.float32)
    f = 1 - (1 - np.clip(f, 0, 1)) * (1 - np.clip(halo * .30, 0, 1)) * (1 - np.clip(line * 1.5, 0, .5)); f = np.clip(f, 0, 1); f = f + .10 * (f - .5) * (1 - np.abs(2 * f - 1)) * 2; return np.uint8(np.clip(f, 0, 1) * 255 + .5)


def words_of(text):
    return [w for w in text.replace("|", " ").split() if w]


# ---------------------------------------------------------------------------------------------- sound
def read(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def write(path, x):
    with wave.open(path, "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def trim(x, th=.012):
    k = np.flatnonzero(np.abs(x) > th)
    return x[max(0, k[0] - 480):k[-1] + 1900] if len(k) else x


def rgb(c): c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (4, 2, 0))          # -> BGR


def ell(shape, k, soft=.12):
    h, w = shape[:2]; y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((x / w - k[0]) / k[2]) ** 2 + ((y / h - k[1]) / k[3]) ** 2)
    return np.clip((1 + soft - d) / (2 * soft), 0, 1)[..., None]


def lines(shape, c, seed, n=70, inner=.30):
    """burst lines from c to the edges -> mask 0..1"""
    h, w = shape[:2]; rn = random.Random(seed); m = np.zeros((h, w), np.uint8); cx, cy, R = c[0] * w, c[1] * h, math.hypot(w, h)
    for _ in range(n):
        a = rn.uniform(0, 2 * math.pi); r0 = w * inner * rn.uniform(1.0, 2.2); wd = rn.uniform(.002, .016)
        p = [(cx + math.cos(a) * r0, cy + math.sin(a) * r0)] + [(cx + math.cos(a + s * wd) * R, cy + math.sin(a + s * wd) * R) for s in (-1, 1)]
        cv2.fillPoly(m, [np.int32(p)], 255, cv2.LINE_AA)
    return (m / 255.0)[..., None].astype(np.float32)


def add(img, glow, col): return 255 - (255 - img) * (1 - np.clip(glow, 0, 1) * np.array(col, np.float32) / 255)       # "screen"


def ink(img, e, seed):
    h, w = img.shape[:2]; s = w / 540
    g = cv2.bilateralFilter(cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2GRAY), 7, 40, 7).astype(np.float32)
    lo, hi = np.percentile(g, (3, 97)); g = np.clip((g - lo) / max(12, hi - lo), 0, 1)
    bl = cv2.GaussianBlur(g, (0, 0), 26 * s)
    dark = np.clip((.62 * bl + .12 - g) * 9 + .5, 0, 1)                                  # solid black where darker than around
    fine = cv2.GaussianBlur(g, (0, 0), .9 * s); edge = np.clip(np.abs(fine - cv2.GaussianBlur(g, (0, 0), 2.6 * s)) * 13 - .22, 0, 1)
    a = np.maximum(dark, edge)[..., None]
    L = lines(img.shape, e.get("center", [.5, .5]), seed, 60)
    if e.get("invert"): a = 1 - a
    paper, black = np.array((226, 240, 247), np.float32), np.array((26, 14, 18), np.float32)
    out = paper * (1 - a) + black * a
    lc = np.array(rgb(e["accent"]) if e.get("accent") else ((226, 240, 247) if e.get("invert") else (26, 14, 18)), np.float32)
    out = out * (1 - L) + lc * L
    if e.get("keep"): k = ell(img.shape, e["keep"]); out = out * (1 - k) + img * k
    return out


def effects(img, t, fx, f):
    h, w = img.shape[:2]; img = img.astype(np.float32)
    order = dict(drain=0, dark=1, beam=2, ring=3, glint=4, speed=5, ink=6, flash=7, shake=8)
    for e in sorted(fx, key=lambda e: order[e["kind"]]):
        k, d = e["kind"], e.get("dur", .4); u = (t - e["at"]) / d
        if not 0 <= u < 1: continue
        seed = f // 2; c = e.get("center", [.5, .5]); col = rgb(e.get("color", "#ffffff"))
        ease = min(1, u * d / .25, (1 - u) * d / .3)
        if k in ("drain", "dark"):
            a = e.get("amount", .85) * max(0, ease)
            if k == "drain":
                g = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_BGR2GRAY)[..., None].astype(np.float32) * np.array((1.05, .93, .86), np.float32) * .85
                m = a * (1 - ell(img.shape, e["keep"], .25)) if e.get("keep") else a
                img = img * (1 - m) + g * m
            else:
                y, x = np.mgrid[0:h, 0:w].astype(np.float32); v = np.clip(((x / w - .5) ** 2 * 1.6 + (y / h - .55) ** 2 * 1.5) * 2.2 + .25, 0, 1)[..., None]
                img = img * (1 - a * v)
        elif k == "beam":
            y, x = np.mgrid[0:h, 0:w].astype(np.float32); wd = e.get("width", .05) * w * (1 + .12 * math.sin(t * 40)); top = e["y"] * h * (1 - min(1, u * d / .22))
            on = ((y < e["y"] * h) & (y > top)).astype(np.float32); q = np.abs(x - e["x"] * w)
            img = add(img, (on * np.exp(-(q / (wd * 2.4)) ** 2) * .8 * max(0, ease))[..., None], col); img = add(img, (on * np.exp(-(q / wd) ** 4) * max(0, ease))[..., None], (255, 255, 255))
        elif k == "ring":
            r = e.get("size", .9) * w * (1 - (1 - u) ** 3); m = np.zeros((h, w), np.uint8); fl = e.get("flat", .3)
            for q, th in ((1, .03), (.8, .012), (.62, .006)):
                cv2.ellipse(m, (int(c[0] * w), int(c[1] * h)), (int(r * q), int(r * q * fl)), 0, 0, 360, 255, max(1, int(w * th * (1 - u))), cv2.LINE_AA)
            m = m.astype(np.float32) / 255; gl = np.clip(m + 1.6 * cv2.GaussianBlur(m, (0, 0), w * .03), 0, 1) * (1 - u) ** .6
            img = add(add(img, gl[..., None], col), (m * (1 - u))[..., None], (255, 255, 255))
        elif k == "glint":
            m = np.zeros((h, w), np.uint8); r = e.get("size", .08) * w * math.sin(math.pi * min(1, u * 1.15)); x, y = c[0] * w, c[1] * h
            for a in (0, 90, 180, 270):
                q = math.radians(a); o = (math.cos(q), math.sin(q)); p = [(x + o[0] * r, y + o[1] * r), (x - o[1] * r * .1, y + o[0] * r * .1), (x + o[1] * r * .1, y - o[0] * r * .1)]
                cv2.fillPoly(m, [np.int32(p)], 255, cv2.LINE_AA)
            m = m.astype(np.float32) / 255; img = add(img, np.clip(m + cv2.GaussianBlur(m, (0, 0), w * .012), 0, 1)[..., None], col)
        elif k == "speed": img = img * (1 - .8 * (L := lines(img.shape, c, seed))) + np.array(col, np.float32) * .8 * L
        elif k == "ink": img = ink(img, e, seed)
        elif k == "flash": img = img + (255 - img) * .5 ** (u * d * 30 / 2.5)
        elif k == "shake":
            rn = random.Random(f); q = e.get("size", .02) * w * (1 - u); z = 1 + 2.2 * q / w
            M = np.float32([[z, 0, (1 - z) * w / 2 + rn.uniform(-q, q)], [0, z, (1 - z) * h / 2 + rn.uniform(-q, q)]]); img = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REFLECT)
    return np.clip(img, 0, 255).astype(np.uint8)


_F = {}


def font(kind, px):
    if (kind, px) not in _F:
        p = next((os.path.join(WINF, f) for f in FONT[kind] if os.path.exists(os.path.join(WINF, f))), os.path.join(ROOT, "assets", "fonts", "Montserrat-800.ttf"))
        _F[kind, px] = ImageFont.truetype(p, px)
    return _F[kind, px]


def parts(A):
    out = []
    for i, l in enumerate(A["lines"]):
        ps = [p.strip() for p in l["text"].split("|")]; n = [len(words_of(p)) for p in ps]; k = l["_w0"]
        for j, p in enumerate(ps):
            a = A["_T"][k][0]; k += n[j]
            b = A["_T"][k][0] if j + 1 < len(ps) else A["_T"][k - 1][1] + .45
            nxt = A["lines"][i + 1]["at"] if i + 1 < len(A["lines"]) else 1e9
            out.append((a, min(b, nxt), p, l.get("style", "narrator"), l.get("top", False)))
    return out


def caption(img, t, caps):
    for a, b, text, style, top in caps:
        if not a <= t < b: continue
        kind, size, c1, c2 = STYLE[style]; H, W = img.shape[:2]; u = min(1, (t - a) * 24 / 3); size *= .86 + .14 * u
        text = text.upper() if style == "shout" else text; ft = font(kind, max(8, int(W * size * 2.1))); rows, cur = [], ""
        for w in text.split():
            q = (cur + " " + w).strip()
            if cur and ft.getlength(q) > W * .82: rows.append(cur); cur = w
            else: cur = q
        rows.append(cur); lh = int(ft.size * 1.12); y0 = int(H * (.15 if top else .70)) - lh * (len(rows) - 1) // 2
        im = Image.fromarray(img[..., ::-1]).convert("RGBA"); sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(sh); sw = max(1, int(W * .0045))
        for i, r in enumerate(rows): d.text((W / 2, y0 + i * lh + sw * 1.5), r, font=ft, anchor="mm", fill=(0, 0, 0, 215), stroke_width=sw * 2, stroke_fill=(0, 0, 0, 215))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(sw * 1.4)))
        m = Image.new("L", im.size, 0); dm = ImageDraw.Draw(m); d = ImageDraw.Draw(im)
        for i, r in enumerate(rows):
            d.text((W / 2, y0 + i * lh), r, font=ft, anchor="mm", fill=(20, 16, 24, 255), stroke_width=sw, stroke_fill=(20, 16, 24, 255)); dm.text((W / 2, y0 + i * lh), r, font=ft, anchor="mm", fill=255)
        fill = np.zeros((H, W, 3), np.uint8); fill[:] = c1
        if c2:                                                             # gold: light at the top of each row, darker below
            for y in range(max(0, y0 - lh), min(H, y0 + lh * len(rows))):
                v = ((y - (y0 - lh / 2)) % lh) / lh; fill[y] = [int(p + (q - p) * min(1, max(0, v * 1.5 - .3))) for p, q in zip(c1, c2)]
        im.paste(Image.fromarray(fill), (0, 0), m); img = np.asarray(im.convert("RGB"))[..., ::-1].copy()
    return img


def raw_frames(clip):
    """(24, {picture number: file}, [])"""
    src = sorted(glob.glob(os.path.join(clip, "frames", "*.png"))); sp = os.path.join(clip, "speed.json"); return json.load(open(sp))["fps"] if os.path.exists(sp) else 24, dict(enumerate(src)), []


def load(film):
    sys.path.insert(0, os.path.join(ROOT, "aura", "films")); A = json.loads(json.dumps(importlib.import_module(film).AURA)); clip = os.path.join(ROOT, "aura", "out", film); k = 0
    os.makedirs(clip, exist_ok=True); json.dump(A, open(os.path.join(clip, "aura.json"), "w"))
    for l in A["lines"]: l["_w0"] = k; k += len(words_of(l["text"]))
    tp = os.path.join(clip, "timings.json"); A["_T"] = json.load(open(tp))["times"] if os.path.exists(tp) else []; return A


_V = {}


def film_look(img, f):
    """Darker corners and a little grain: a film, not a game."""
    h, w = img.shape[:2]
    if (h, w) not in _V:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32); d = ((x / w - .5) / .62) ** 2 + ((y / h - .5) / .72) ** 2; _V[(h, w)] = (1 - .42 * np.clip(d - .25, 0, 1))[..., None]
    g = np.random.default_rng(f).normal(0, 3.2, (h, w, 1)).astype(np.float32); return np.clip(img.astype(np.float32) * _V[(h, w)] + g, 0, 255).astype(np.uint8)


def draw_watermark(img, text="@SakuTtaa"):
    """Subtle translucent corner watermark (default: @SakuTtaa)."""
    if not text:
        return img
    H, W = img.shape[:2]
    ft = font("bold", max(12, int(W * 0.026)))
    im = Image.fromarray(img[..., ::-1]).convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    pad_x, pad_y = int(W * 0.035), int(H * 0.025)
    x, y = W - pad_x, H - pad_y
    d.text((x + 1, y + 2), text, font=ft, anchor="rd", fill=(0, 0, 0, 145))
    d.text((x, y), text, font=ft, anchor="rd", fill=(255, 255, 255, 165))
    im.alpha_composite(ov)
    return np.asarray(im.convert("RGB"))[..., ::-1].copy()


def picture(path, f, fps, A, caps, watermark="@SakuTtaa"):
    img = cv2.LUT(cv2.imread(path), np.uint8(255 * (np.arange(256) / 255) ** (1 / A.get("bright", 1.12)) + .5))
    img = lens(img) if A.get("lens", True) else img
    img = caption(effects(film_look(img, f), f / fps, A.get("fx", []), f), f / fps, caps)
    return draw_watermark(img, watermark)


def cmd_finish(clip, A, watermark="@SakuTtaa", out_mp4=None):
    from concurrent.futures import ThreadPoolExecutor
    fps, fr, miss = raw_frames(clip); caps = parts(A) if A.get("_T") else []
    for m in miss: print(m)
    if not fr: sys.exit("nothing drawn yet")
    od = os.path.join(clip, "finished"); os.makedirs(od, exist_ok=True)
    for p in glob.glob(os.path.join(od, "*.jpg")): os.remove(p)
    ks = sorted(fr); font("bold", 20)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda q: cv2.imwrite(os.path.join(od, "%05d.jpg" % (q[0] + 1)), picture(fr[q[1]], q[1], fps, A, caps, watermark), [1, 97]), enumerate(ks)))
    out = out_mp4 or os.path.join(clip, "film.mp4"); fw = os.path.join(clip, "audio", "film.wav")
    dur = len(ks) / fps
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", os.path.join(od, "%05d.jpg")]
    if os.path.isfile(fw):
        cmd += ["-i", fw, "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-c:a", "aac", "-b:a", "128k"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium", "-t", "%.3f" % dur, out]
    subprocess.run(cmd, check=True)
    th = [cv2.resize(cv2.imread(os.path.join(od, "%05d.jpg" % (i + 1))), (150, 267), interpolation=cv2.INTER_AREA) for i in range(0, len(ks), max(1, round(fps / 4)))]
    for i, im in enumerate(th): cv2.putText(im, "%.2f" % (ks[i * max(1, round(fps / 4))] / fps), (4, 14), 0, .45, (0, 255, 255), 1, cv2.LINE_AA)
    for s in range(0, len(th), 36):
        c = th[s:s + 36] + [np.zeros_like(th[0])] * (-len(th[s:s + 36]) % 12)
        cv2.imwrite(os.path.join(clip, "sheet_%d.jpg" % (s // 36 + 1)), np.vstack([np.hstack(c[i:i + 12]) for i in range(0, len(c), 12)]), [1, 85])
    print("done ->", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["finish", "still"]); ap.add_argument("film"); ap.add_argument("sec", nargs="?", type=float)
    ap.add_argument("--watermark", default=os.environ.get("AURA_WATERMARK", "@SakuTtaa"), help="Corner watermark text (default: @SakuTtaa)")
    ap.add_argument("--out", default="", help="Optional output MP4 path")
    a = ap.parse_args(); A = load(a.film); clip = os.path.join(ROOT, "aura", "out", a.film)
    if a.cmd == "finish": cmd_finish(clip, A, watermark=a.watermark, out_mp4=a.out or None)
    else:
        fps, fr, _ = raw_frames(clip); f = int(round(a.sec * fps)); p = os.path.join(clip, "still_%.2f.jpg" % a.sec); cv2.imwrite(p, picture(fr[f], f, fps, A, parts(A) if A.get("_T") else [], watermark=a.watermark)); print(p)
