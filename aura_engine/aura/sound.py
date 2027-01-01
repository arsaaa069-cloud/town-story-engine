"""Voices, music and sounds of an Aura film, in stereo.   python aura/sound.py <film>

Reads from the film file:
AURA["lines"]  = [{"who": "king", "text": caption, "at": second, "file": "audio/l1.mp3", "fx": "small" (optional), "gain": 1}]
AURA["sound"]  = [{"name", "at", "gain": 1, "pan": -1..1, "wet": 0..1, "pitch": 1, "len": seconds, "fade": seconds}]    names: a file in aura/sound/fx (without .ogg), assets/sfx, or MADE below
AURA["score"]  = {cue name: second}: the music is written here so that it changes exactly on the pictures
AURA["rain"]   = [[second, loudness], ...]
Writes aura/out/<film>/audio/film.wav (picked up by finish.py), timings.json (captions), and music.wav / voice.wav / fx.wav to listen to one by one."""
import glob, json, os, subprocess, sys, wave
import numpy as np
import soundfile
from scipy.signal import butter, fftconvolve, sosfilt, resample_poly
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); SR = 48000; RS = np.random.RandomState(7)
ORCH, FX, SFX = H + "/sound/orchestra", H + "/sound/fx", ROOT + "/assets/sfx"
NOTE = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def flt(x, kind, f, n=2): return sosfilt(butter(n, f, kind, fs=SR, output="sos"), x, axis=0)
def db(v): return 10 ** (v / 20)


def ff(path, af=None):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path] + (["-af", af] if af else []) + ["-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True, check=True); return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)


def save(path, x):
    with wave.open(path, "w") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


_c = {}


def wav(p):
    if p not in _c: x = soundfile.read(p, dtype="float32", always_2d=True)[0]; _c[p] = np.repeat(x, 2, 1) if x.shape[1] == 1 else x
    return _c[p]


def speed(x, k):
    """k times faster and higher"""
    if abs(k - 1) < 1e-4: return x
    i = np.arange(0, len(x) - 1, k); return np.stack([np.interp(i, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)


def put(buf, x, t, g=1.0, pan=0.0):
    a = int(t * SR); x = x[max(0, -a):]; a = max(0, a); m = min(len(x), len(buf) - a)
    if m > 0: buf[a:a + m] += x[:m] * g * np.array([min(1, 1 - pan), min(1, 1 + pan)])


def room(sec, bright, seed):
    n = int(sec * SR); r = np.random.RandomState(seed); q = np.arange(n) / SR; x = r.randn(n, 2) * np.exp(-q * 6.9 / sec)[:, None]; lo = flt(x, "low", bright); hi = flt(x, "low", bright * 2.5) * np.exp(-q * 6)[:, None]; x = lo + .6 * hi; x[:int(.018 * SR)] *= .2; return x / np.sqrt((x ** 2).sum(0).mean())


HALL, CAVE, NEAR = room(3.4, 3800, 1), room(2.2, 2200, 2), room(.5, 5000, 3)
def verb(x, ir): return np.stack([fftconvolve(x[:, c], ir[:, c]) for c in (0, 1)], 1)


# ------------------------------------------------------------------------------------------------ the orchestra
MAP = {}
for p in glob.glob(ORCH + "/*.ogg"):
    ins, n = os.path.basename(p)[:-4].split("_", 1)
    if n[:-1] in NOTE: MAP.setdefault(ins, {})[NOTE[n[:-1]] + 12 * (int(n[-1]) + (1 if ins == "harp" else 2)) - (12 if (ins, n) == ("horn", "C3") else 0)] = p
    elif n.startswith("Man3"): MAP.setdefault("organ", {})[int(n[-2:]) + 23] = p
    elif n.startswith("Pedal"): MAP.setdefault("pedal", {})[int(n[-2:]) + 11] = p
_rms = {}


def note(buf, ins, m, t, dur, g=1.0, att=.05, rel=.4, pan=0.0, swell=None):
    """One note on a real instrument. swell=(start, end) loudness."""
    k = min(MAP[ins], key=lambda q: abs(q - m) + (.1 if q > m else 0)); x = wav(MAP[ins][k])
    if (ins, k) not in _rms: y = x[:SR * 2]; on = int(np.argmax(np.abs(y).max(1) > .12 * np.abs(y).max())); _rms[ins, k] = (max(0, on - 300), np.sqrt((x[on:on + SR] ** 2).mean()) + 1e-6)
    on, r = _rms[ins, k]; x = speed(x[on:on + int((dur + rel + .1) * SR * 2 ** ((m - k) / 12)) + 9], 2 ** ((m - k) / 12)); n = min(len(x), int((dur + rel) * SR)); x = x[:n].copy(); q = np.arange(n) / SR
    e = np.minimum(1, q / max(att, .002)) * np.clip((n / SR - q) / max(rel, .01), 0, 1) ** 1.5
    if swell: e *= swell[0] + (swell[1] - swell[0]) * np.clip(q / dur, 0, 1) ** 1.6
    put(buf, x * e[:, None] / r * .1, t, g, pan)


def hit(buf, name, t, g=1.0, k=1.0, cut=None):
    x = speed(wav("%s/perc_%s.ogg" % (ORCH, name)), k); x = x / np.abs(x).max() * .8
    if cut: x = x[:int(cut * SR)].copy(); f = min(len(x), int(.3 * SR)); x[-f:] *= np.linspace(1, 0, f)[:, None]
    put(buf, x, t, g)


def rising(buf, name, t, g=1.0, k=1.0):
    """A roll that is loudest exactly at t."""
    x = speed(wav("%s/perc_%s.ogg" % (ORCH, name)), k); p = int(np.argmax(np.convolve(np.abs(x).max(1)[::48], np.ones(60), "same"))) * 48; x = x[:p + 2400] / np.abs(x).max() * .8; x[-2400:] *= np.linspace(1, 0, 2400)[:, None]; put(buf, x, t - len(x) / SR, g)


def choir(buf, notes, t, dur, g=1.0, att=.8, rel=1.2, vowel="ah"):
    """Singers made from voice-shaped sound: six for every note, each a little different."""
    n = int((dur + rel) * SR); q = np.arange(n) / SR; F = dict(ah=((700, 110, 1), (1150, 120, .55), (2800, 200, .22), (3500, 250, .12)), oo=((330, 70, 1), (750, 90, .3), (2500, 200, .04)))[vowel]
    e = np.minimum(1, q / att) ** 1.4 * np.clip((n / SR - q) / rel, 0, 1) ** 1.5
    for m in notes:
        for s in range(6):
            f0 = 440 * 2 ** ((m - 69 + RS.uniform(-.11, .11)) / 12); ph = 2 * np.pi * np.cumsum(f0 * (1 + .0055 * np.minimum(1, q / 1.0) * np.sin(2 * np.pi * RS.uniform(4.7, 5.8) * q + RS.uniform(0, 6)) + .002 * np.sin(2 * np.pi * RS.uniform(.3, .9) * q + RS.uniform(0, 6)))) / SR + RS.uniform(0, 6); x = np.zeros(n); sh = 2 ** (RS.uniform(-1, 1) / 12)
            for h in range(1, int(min(36, 6000 / f0)) + 1):
                a = sum(w * np.exp(-((f0 * h - c * sh) / b) ** 2 / 2.2) for c, b, w in F) + .02 / h
                if a > .004: x += a * np.sin(ph * h + RS.uniform(0, 6))
            put(buf, np.repeat((x * e)[:, None], 2, 1), t + RS.uniform(0, .06), g * .016, RS.uniform(-.8, .8))


def score(C, dur):
    """The music. C = the seconds where the story turns."""
    D, W = np.zeros((int((dur + 4) * SR), 2)), None; B = np.zeros_like(D)                                   # D = orchestra, B = drums
    bell = lambda m, t, g=1.0: (note(D, "glock", m, t, 1.6, .55 * g, .002, 1.4, .25), note(D, "harp", m - 12, t + .01, 1.8, .5 * g, .002, 1.2, -.25))
    motif = (74, 81, 77, 76, 74, 81, 82, 81)
    # 1. Alone in the rain: a tiny tune that sounds like drops, over one deep note
    for i, m in enumerate(motif[:6]): bell(m, C["start"] + .15 + i * .58, (1, .8, .85, .7, .8, .6)[i])
    for m, ins, g in ((38, "cellosoft", .7), (45, "cellosoft", .45), (26, "bass", .6)): note(D, ins, m, 0, C["reveal"] + .3, g, .25, .5, swell=(.5, 1.0))
    # 2. The army: everything low at once
    r = C["reveal"]; rising(B, "susp_hit_softmall_roll2_cresc", r, .5); hit(B, "bdrum_fff_1", r, 1.0); hit(B, "gong_hit_f", r, .5, .8); hit(B, "Timpani1_Hit_v3_rr1_Sum", r, .6)
    for m, ins, g, p in ((26, "tuba", 1, 0), (38, "trombone", 1.0, .3), (45, "trombone", .8, .4), (50, "horn", .7, -.4), (53, "horn", .6, -.4), (38, "cello", .8, .2), (26, "bass", 1, .1)): note(D, ins, m, r, 2.6, g, .03, 1.2, p, swell=(1, .55))
    # 3. The king talks: marching strings. They stop dead whenever Drip talks (that is the joke)
    beat, stops = .25, C["stops"]; pat = (38, 38, 50, 38, 41, 38, 50, 40, 38, 38, 50, 38, 45, 43, 41, 40); t, i = C["march"], 0
    while t < C["quiet"] - .02:
        if not any(a <= t < b for a, b in stops):
            u = (t - C["march"]) / (C["quiet"] - C["march"]); loud = t >= C["roar"]; g = .55 + .35 * u + (.35 if loud else 0); note(D, "spic", pat[i % 16], t, .16, g * (1.25 if i % 4 == 0 else .85), .002, .25, .2)
            if loud: note(D, "spic", pat[i % 16] + 12, t, .16, g * .8, .002, .25, -.3)
            if i % 4 == 0: hit(B, "bdrum_mp_1" if not loud else "bdrum_fff_2", t, .4 if not loud else .75)
            if loud and i % 4 in (2, 3): hit(B, "EthnicLargeMallet_hit_ff_%d" % (1 + i % 2), t, .5, .8)
        t += beat; i += 1
    for t in C["stabs"]:
        hit(B, "Timpani2_Hit_v4_rr1_Sum", t, .7)
        for m, ins, g, p in ((26, "tuba", 1, 0), (38, "trombone", .9, .3), (44, "trombone", .8, .4), (50, "horn", .6, -.4)): note(D, ins, m, t, .45, g, .01, .5, p)
    r = C["roar"]; L = C["quiet"] - r; rising(B, "Timpani2_Roll_v5_rr1_Sum", C["quiet"], .55)
    for m, ins, g, p in ((38, "trem", 1, .2), (50, "trem", .9, -.2), (57, "trem", .7, -.4), (38, "trombone", 1, .3), (45, "trombone", 1, .4), (51, "horn", .9, -.4), (26, "tuba", 1, 0)): note(D, ins, m, r, L - .05, g, .05, .07, p, swell=(.5, 1.5))
    # 4. A sneeze: nothing. Then one soft bell for each look
    q = C["okay"]; bell(74, C["quiet"] + 1.3, .55); bell(81, C["quiet"] + 2.5, .5); bell(77, q - .4, .5)
    # 5. Click. The world holds its breath, and a high line starts to climb
    k = C["click"]; o = C["open"]; s = C["sky"]
    for j in range(int((o - k) / .8)): hit(B, "bdrum_mp_1", k + .5 + j * .8, .55, .8); hit(B, "bdrum_mp_1", k + .72 + j * .8, .35, .8)
    note(D, "violin", 81, k + .4, s - k - .45, .55, 1.0, .08, -.3, swell=(.15, 1.5)); note(D, "violin", 76, o - .6, s - o + .55, .5, .8, .08, .1, swell=(.2, 1.5)); note(D, "trem", 45, o - .4, s - o + .35, .8, .6, .08, .2, swell=(.2, 1.6)); choir(D, (69,), k + .8, s - k - .9, .5, 1.2, .1, "oo")
    for j, m in enumerate((62, 65, 69, 74, 77, 81, 86, 89, 93)): note(D, "harp", m, s - .72 + j * .08, .5, .8, .002, .6, -.6 + j * .15)
    rising(B, "susp_hit_softmall_roll4_fff_long", s, .8); rising(B, "bdrum_roll_long1", s, .6)
    # 6. The sky: the whole orchestra, a choir and an organ. Then the tune from the rain comes back, huge
    e = C["please"]; ch = ((34, (58, 62, 65, 70), 86, 82), (29, (57, 60, 65, 69), 84, 81), (36, (55, 60, 64, 67), 79, 88), (38, (57, 62, 66, 69), 86, 90)); cl = (e - s) / 4
    hit(B, "bdrum_fff_1", s, 1.2, .8); hit(B, "gong_hit_f", s, .9, .7); hit(B, "susp_hit_hardmall_fff", s, .5)
    for j, (b, c, m1, m2) in enumerate(ch):
        t = s + j * cl; w = 1 + .12 * j; l = cl + (.0 if j < 3 else .3); rl = .5 if j < 3 else 1.6
        if j: hit(B, "bdrum_fff_2", t, .8); hit(B, "Timpani%d_Hit_v4_rr1_Sum" % (2 + j % 2), t, .5)
        if j == 2: rising(B, "susp_hit_softmall_roll2_cresc", s + 3 * cl, .7)
        for m, ins, g, p in ((b, "bass", 1, .1), (b + 12, "cello", 1, .3), (b, "tuba", .9, 0), (b + 7 if b + 7 < 44 else b, "trombone", .7, .3), (c[0], "horn", .9, -.4), (c[1], "horn", .8, -.5), (c[2], "viola", .8, .15), (c[3], "viola", .8, .25), (c[1] + 12, "violin", .7, -.5)): note(D, ins, m, t, l, g * w, .09, rl, p)
        note(D, "organ", c[0], t, min(l, 3.2), .5 * w, .1, rl); note(D, "organ", c[2], t, min(l, 3.2), .4 * w, .1, rl); note(D, "pedal", b if b < 36 else b - 12, t, min(l, 3.4), .7, .1, rl)
        note(D, "violin", m1, t, l * .5, 1.25 * w, .06, .3, -.35); note(D, "violin", m2, t + l * .5, l * .5, 1.35 * w, .06, rl, -.35); note(D, "horn", m1 - 24, t, l * .5, 1 * w, .05, .3, -.2); note(D, "horn", m2 - 24, t + l * .5, l * .5, 1 * w, .05, rl, -.2)
        choir(D, c + (m1,), t, l, 1.15 * w, .35 if j else .12, rl)
        for i in range(int(l / .15)): note(D, "harp", (c + tuple(x + 12 for x in c))[(i * 3) % 8] + 12, t + i * .15, .3, .38, .002, .5, .5 * np.sin(i))
    # 7. "Please": only the soft choir and the bells of the tune
    f = C["fall"]; choir(D, (62, 69), e + .3, f - e - .5, .5, .8, .5, "oo"); note(D, "cellosoft", 38, e + .2, f - e - .3, .6, .6, .3)
    for i, m in enumerate((74, 81, 78, 76, 74, 81, 83, 81)):
        if e + .5 + i * .9 < f - .5: bell(m, e + .5 + i * .9, .6)
    # 8. They fall. One low hit. Then the tune again, so that the end runs into the beginning
    g = C["crash"]; hit(B, "bdrum_fff_1", g, 1.2, .75); hit(B, "gong_hit_p", g, .7, .7); note(D, "tuba", 26, g, 1.2, .9, .01, 1.5); note(D, "trombone", 38, g, 1.0, .8, .01, 1.5)
    z = C["walk"]; note(D, "cellosoft", 38, z, dur - z + .3, .6, .9, .6, swell=(.4, 1)); note(D, "bass", 26, z, dur - z + .3, .5, .9, .6, swell=(.4, 1))
    for i, m in enumerate(motif):
        if z + .3 + i * .9 < dur - .7: bell(m, z + .3 + i * .9, .7)
    for m, ins in ((50, "horn"), (57, "horn"), (65, "viola"), (69, "viola")): note(D, ins, m, C["sky_line"] + .2, 1.8, .5, .7, 1.0, swell=(.3, 1))
    n = int(dur * SR); return D[:n] * .72 + verb(D, HALL)[:n] * .34 + B[:n] * .8 + verb(B, HALL)[:n] * .16


# ------------------------------------------------------------------------------------------------ sounds
def made(name):
    q = lambda d: np.arange(int(d * SR)) / SR; st = lambda x: np.repeat(np.asarray(x)[:, None], 2, 1); nz = lambda n: RS.randn(n, 2)
    if name == "boom": t = q(3); return st(np.sin(2 * np.pi * np.cumsum(30 + 75 * np.exp(-t * 9)) / SR) * np.exp(-t * 1.5)) + flt(nz(len(t)), "low", 400) * np.exp(-t * 6)[:, None] * 1.6
    if name == "riser": t = q(2.4); u = t / 2.4; x = nz(len(t)); return (flt(x, "band", (300, 1200)) * (1 - u)[:, None] + flt(x, "band", (1500, 7000)) * u[:, None]) * (u ** 3)[:, None] * .7 + st(np.sin(2 * np.pi * np.cumsum(60 + 500 * u ** 3) / SR) * u ** 3 * .25)
    if name == "suck": t = q(.9); u = t / .9; return flt(nz(len(t)), "band", (200, 5000)) * (u ** 4)[:, None] * .8
    if name == "hum": t = q(12); return st(sum(np.sin(2 * np.pi * f * t + p) * (1 + .5 * np.sin(2 * np.pi * r * t + p)) for f, r, p in ((55, .21, 0), (82.5, .33, 1), (110.4, .17, 2), (165, .41, 3), (221, .29, 4))) * .12) + flt(nz(len(t)), "band", (90, 240)) * .3
    if name == "tear": t = q(2.6); u = t / 2.6; g = (RS.rand(len(t)) < .0016 * (1 - u)) * RS.uniform(-1, 1, len(t)); return flt(nz(len(t)), "band", (500, 4000)) * (np.exp(-t * 2.2) * np.minimum(1, t / .05))[:, None] * .7 + st(np.convolve(g, np.exp(-np.arange(900) / 90) * RS.randn(900), "same")) * .9
    if name == "heart":                                           # two soft drum beats, again and again (9 s)
        x = np.zeros((9 * SR, 2)); b = wav(ORCH + "/perc_bdrum_mp_1.ogg"); b = flt(speed(b / np.abs(b).max(), .72), "low", 170)[:SR]; b = b / np.abs(b).max() * np.exp(-np.arange(len(b)) / SR * 7)[:, None]; [(put(x, b, i * .95, 1.0), put(x, b, i * .95 + .27, .6)) for i in range(9)]; return x
    if name == "chain":                                           # iron rattles and pulls tight
        x = np.zeros((int(1.5 * SR), 2)); [put(x, speed(wav("%s/metal_%d.ogg" % (SFX, i % 5)), .55 + .05 * (i % 4)), .07 * i + .02 * (i % 3), .8 - .05 * i, (-.5, .5)[i % 2]) for i in range(9)]; put(x, speed(wav(SFX + "/metal_heavy_1.ogg"), .5), .62, 1.3); return x
    if name == "army":                                            # many feet, one heavy step after the other (4 s)
        x = np.zeros((4 * SR, 2)); [put(x, speed(made("stomp"), .8 + .04 * (i % 3)), i * .5, .7 + .3 * (i % 2)) for i in range(7)]; return x
    if name == "drop": t = q(.12); return st(np.sin(2 * np.pi * np.cumsum(900 + 1500 * t / .12) / SR) * np.exp(-t * 45) * .5)
    if name == "stomp": x = np.zeros((int(1.4 * SR), 2)); [put(x, wav("%s/perc_EthnicLargeMallet_hit_ff_%d.ogg" % (ORCH, 1 + i % 2)), RS.uniform(0, .05), .8, RS.uniform(-.8, .8)) for i in range(5)]; [put(x, speed(wav("%s/metal_heavy_%d.ogg" % (SFX, i)), RS.uniform(.6, .9)), RS.uniform(0, .07), .35, RS.uniform(-1, 1)) for i in range(5)]; return speed(x, .8)
    if name == "sneeze":                                          # ah ... tchi! made from a real kitten
        k = wav(FX + "/meow.ogg"); k = k / np.abs(k).max(); a = speed(k, 1.75)[:int(.16 * SR)] * .3; b = speed(k, 2.3)[:int(.13 * SR)].copy(); t = np.arange(int(.17 * SR)) / SR; s = flt(RS.randn(len(t), 2), "band", (2600, 9500)) * (np.minimum(1, t / .008) * np.exp(-t * 26))[:, None]; x = np.zeros((int(.75 * SR), 2)); a[-1500:] *= np.linspace(1, 0, 1500)[:, None]; b *= np.exp(-np.arange(len(b)) / SR * 16)[:, None]; put(x, a, 0); put(x, s, .3, .75); put(x, b, .33, .9); return x
    if name == "glint": t = q(1.4); return st(sum(np.sin(2 * np.pi * f * t) * np.exp(-t * (4 + i)) for i, f in enumerate((2349, 3520, 4699, 7040))) * .14)
    if name == "step": x = wav("%s/step_concrete_%d.ogg" % (SFX, RS.randint(5))); y = np.zeros((int(.5 * SR), 2)); put(y, x, 0, .7); put(y, speed(wav(FX + "/splash_small_a.ogg"), 1.7)[:int(.45 * SR)], 0, .35); y[-4800:] *= np.linspace(1, 0, 4800)[:, None]; return y
    f = sorted(glob.glob("%s/%s.ogg" % (FX, name)) or glob.glob("%s/%s_[0-9]*.ogg" % (SFX, name)) or glob.glob("%s/%s.ogg" % (SFX, name)))
    return wav(f[RS.randint(len(f))]) if f else sys.exit("no sound called " + name)


# ------------------------------------------------------------------------------------------------ voices
def squeeze(x, gap):
    """Trim the ends, and make long silences between the words 'gap' seconds long."""
    e = np.convolve(np.abs(x).max(1), np.ones(960) / 960, "same") > .010 * np.abs(x).max() * 1.6; k = np.flatnonzero(e); x, e = x[k[0]:k[-1] + 1200], e[k[0]:k[-1] + 1200]; keep = np.ones(len(x), bool); i = 0
    while i < len(x):
        if e[i]: i += 1; continue
        j = i
        while j < len(x) and not e[j]: j += 1
        if j - i > gap * SR and j < len(x): keep[i + int(gap * SR / 2):j - int(gap * SR / 2)] = False
        i = j
    return x[keep]


KIND = dict(king="giant", nox="hero", kiko="bright", bram="deep", rook="plain", tomas="old", drip="small")
def kind(who):
    """How a voice sounds in the end: giant (huge, iron, a cave) | hero (low and near) | deep | plain | bright | old | small (flat, close) | narrator."""
    p = "%s/people/%s/card.json" % (H, who); return json.load(open(p, encoding="utf8"))["voice"]["sound"] if os.path.exists(p) else KIND.get(who, "narrator")


def voice(l, path):
    who, fx = kind(l["who"]), l.get("fx"); x = squeeze(ff(path), l.get("gap", .28)); x = x / np.sqrt((x ** 2).mean()) * .1
    if who == "giant":                                            # huge: lower, with a second voice an octave down, iron in the throat, a cave around him
        k = dict(small=.93, soft=.80).get(fx, .74); a = speed(x, k); m = min(len(a), int(len(a))); lo = speed(ff_pitch(x, .5), k); lo = np.pad(lo, ((0, max(0, m - len(lo))), (0, 0)))[:m]; y = a + (.15 if fx == "small" else .6) * flt(lo, "low", 900)
        if fx != "small": y = np.tanh(y * (5 if fx == "roar" else 3.2)) * .22 + a * .35
        y = y + .5 * flt(y, "low", 180); y = np.pad(y, ((0, int(1.6 * SR)), (0, 0))); return y + verb(y, CAVE)[:len(y)] * (.12 if fx == "small" else .30), len(a) / SR
    if who in ("hero", "bright", "deep", "plain", "old"):                            # nox: low, near, a little dark room around him
        k = dict(hero=.95, bright=1.03, deep=.92, plain=1.0, old=.9)[who]; y = speed(x, k); y = flt(y, "high", 80); y = y + (.45 if who != "bright" else 0) * flt(y, "low", 200); L = len(y) / SR; y = np.pad(y, ((0, SR), (0, 0))); return y + verb(y, HALL if fx == "dark" else NEAR)[:len(y)] * (.16 if fx == "dark" else .07), L
    if who == "small": y = speed(x, .97); y = flt(y, "high", 110); L = len(y) / SR; y = np.pad(y, ((0, SR // 2), (0, 0))); return y * 1.02 + verb(y, NEAR)[:len(y)] * .07, L          # small, flat, close to your ear
    y = speed(x, .94); y = y + .35 * flt(y, "low", 220); L = len(y) / SR; y = np.pad(y, ((0, SR), (0, 0))); return y + verb(y, HALL)[:len(y)] * .06, L                              # storyteller: warm and near


def ff_pitch(x, k):
    """Same length, other pitch."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "asetrate=%d,aresample=%d,atempo=%.4f" % (SR * k, SR, 1 / k), "-f", "f32le", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True); return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)


def loud(p, ch="I:"): r = subprocess.run(["ffmpeg", "-hide_banner", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, errors="replace").stderr; return float(r.split(ch)[-1].split()[0])


def main(film):
    sys.path.insert(0, H + "/films"); A = __import__(film).AURA; out = "%s/out/%s" % (H, film); os.makedirs(out + "/audio", exist_ok=True); dur = A["duration"]; n = int(dur * SR); vo, fx = np.zeros((n, 2)), np.zeros((n, 2)); W, T, talk = [], [], []
    for i, l in enumerate(A["lines"]):
        y, L = voice(l, "%s/%s" % (out, l["file"])); y = y / np.sqrt((y[:int(L * SR)] ** 2).mean()) * .13 * l.get("gain", 1.0); put(vo, y, l["at"]); talk.append((l["at"], l["at"] + L)); ws = l["text"].replace("|", " ").split(); c = np.cumsum([0] + [len(w) + 1.5 for w in ws]); c = c / c[-1] * L; W += ws; T += [[round(l["at"] + c[k], 3), round(l["at"] + c[k + 1], 3)] for k in range(len(ws))]
        if i + 1 < len(A["lines"]) and l["at"] + L > A["lines"][i + 1]["at"]: print("line %d runs into the next one" % i)
        print("%5.2f-%5.2f %-5s %s" % (l["at"], l["at"] + L, l["who"], l["text"]))
    json.dump(dict(words=W, times=T, duration=dur), open(out + "/timings.json", "w"))
    wet = np.zeros((n, 2)); q = np.arange(n) / SR
    for e in A.get("sound", []):
        x = speed(made(e["name"]), e.get("pitch", 1.0)); x = x[int(e.get("skip", 0) * SR):]; x = x / (np.abs(x).max() + 1e-6) * .6
        if "len" in e: x = x[:int(e["len"] * SR)].copy()
        f = min(len(x), int(e.get("fade", .02) * SR)); x = x.copy(); x[-f:] *= np.linspace(1, 0, f)[:, None]
        if e.get("fadein"): f = min(len(x), int(e["fadein"] * SR)); x[:f] *= np.linspace(0, 1, f)[:, None]
        t = e["at"] - (len(x) / SR if e["name"] in ("riser", "suck") else 0); put(fx, x, t, e.get("gain", 1.0), e.get("pan", 0)); put(wet, x, t, e.get("gain", 1.0) * e.get("wet", .15), e.get("pan", 0))
    fx += verb(wet, HALL)[:n]; rn = A.get("rain", []); bed = np.zeros((n, 2))
    if rn:
        for nm, g in (("rain_big", 1), ("rain_puddle", .8)): x = wav(FX + "/%s.ogg" % nm)[SR * 2:]; x = x / np.sqrt((x ** 2).mean()) * .045 * g; put(bed, np.tile(x, (n // len(x) + 1, 1))[:n], 0)
        bed *= np.interp(q, [a for a, _ in rn], [b for _, b in rn])[:, None]
    own = sorted(glob.glob(out + "/audio/music.mp3") + glob.glob(H + "/films/%s.mp3" % film))
    if own: mu = ff(own[0]); mu = np.tile(mu, (n // len(mu) + 1, 1))[:n]                       # your own music file
    elif not A.get("score"): mu = np.zeros((n, 2))
    else: mu = score(A["score"], dur)
    mu = mu / np.sqrt((mu ** 2).mean() + 1e-12) * .075; duck = np.ones(n)
    for a, b in talk: duck[int(max(0, a - .08) * SR):int((b + .1) * SR)] = db(-7)
    duck = np.convolve(np.pad(duck, 4800, "edge"), np.hanning(9600) / np.hanning(9600).sum(), "same")[4800:4800 + n][:, None]; music = mu * duck * db(A.get("music_db", 0)); f = fx * duck ** .7 + bed * (.4 + .6 * duck); full = np.tanh((vo * 1.15 + music + f) * .9)
    for nm, x in (("voice", vo), ("music", music), ("fx", f)): save("%s/audio/%s.wav" % (out, nm), x)
    save(out + "/audio/_a.wav", full * .7); g = -14 - loud(out + "/audio/_a.wav"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + "/audio/_a.wav", "-af", "volume=%.2fdB,alimiter=limit=0.72:level=false:attack=3:release=80" % g, "-ar", str(SR), out + "/audio/film.wav"], check=True); os.remove(out + "/audio/_a.wav")
    v, b = vo, music + f                                         # numbers, because Claude can't hear
    for l, (a, c) in zip(A["lines"], talk): s = slice(int(a * SR), int(c * SR)); print("voice over the rest: %+5.1f dB  %s" % (20 * np.log10(np.sqrt((v[s] ** 2).mean()) / (np.sqrt((b[s] ** 2).mean()) + 1e-6)), l["text"][:30]))
    print("loudness %.1f LUFS, peak %.1f dB" % (loud(out + "/audio/film.wav"), loud(out + "/audio/film.wav", "Peak:"))); print("loudness every 2 s:", " ".join("%.0f" % (20 * np.log10(np.sqrt((full[int(s * SR):int((s + 2) * SR)] ** 2).mean()) + 1e-6)) for s in range(0, int(dur), 2)))


if __name__ == "__main__": main(sys.argv[1])
