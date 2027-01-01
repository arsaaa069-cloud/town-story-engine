"""MOTION: how people move. A move is an event at one moment:
hold - a small move the other way - snap in a third of a second - a bit too far - settle.

A person in a shot:   dict(at, yaw, pose, face, pow, ..., to={...}, when=film second, feel="snap", keys=[(film second, {...same keys..., "feel": "soft"}), ...])
    when   the moment of the move "to" (left out: soon after the start of the shot)
    keys   as many more moves as you like, in order
    feel   snap (normal) | soft (sad, careful) | heavy (the king) | hit (a blow, no wind-up) | slow (drifts, about 1.5 s) | sweep (one stroke of many)
    steps  (from, to) film seconds: walks only in this time, then stands      drop 1 = the crown moves with the hands (moment and feel of "to")
    walk   steps a second / 2: the place glides evenly, legs, hips, shoulders and head work, the step length fits the speed
    glide  True: the place goes evenly through the whole shot, without steps (floating, rising)
    fly    {"t": (thrown, lands), "land": (x, y, z), "up": height, "slide": (x, y), "hop": bounce}: a real throw instead of a move of "at"
    hop    [(film second, height)]      still 1 = no glances and little sway (power, shock)      laugh, shiver, say as before
Angles in degrees: (raise: + = forward / look up, side: + = to the own left, turn)."""
import math, os, random, zlib
H = os.path.dirname(os.path.abspath(__file__)); FACES = H + "/faces/"
JOINTS = ("Torso", "Head", "Left Arm", "Right Arm", "Left Leg", "Right Leg"); LEGS = JOINTS[4:]; ARMS = JOINTS[2:4]
BENDS = ("Left Elbow", "Right Elbow", "Left Knee", "Right Knee")          # in a pose just a number of degrees, always positive (elbows bend forward, knees backward); drawn for the people in film.BENDY
#            speed, damping, wind-up, its length
FEEL = dict(snap=(15, .56, .10, .17), soft=(6.5, .85, .04, .25), heavy=(9, .60, .10, .28), hit=(21, .55, 0, .1), slow=(3.0, 1.0, 0, .1), sweep=(12, .8, .03, .1), whip=(13, 1, 0, .1))
LAG = {"Head": -.05, "Torso": 0, "Left Arm": .05, "Right Arm": .04, "Left Leg": 0, "Right Leg": .02, "Left Elbow": .08, "Right Elbow": .07, "Left Knee": .01, "Right Knee": .03}          # the head leads, the arms come last
SKIP = ("to", "keys", "when", "feel", "walk", "glide", "hop", "still", "laugh", "shiver", "say", "face", "steps", "drop", "fly")


def spring(x, w, z):
    if x <= 0: return 0.0
    if z >= 1: return 1 - math.exp(-w * x) * (1 + w * x)
    d = w * math.sqrt(1 - z * z); return 1 - math.exp(-z * w * x) * (math.cos(d * x) + z * w / d * math.sin(d * x))


def go(x, feel, firm=False):
    """0 before the move, 1 long after it. firm = never too far (places, light)."""
    w, z, back, ln = FEEL[feel]
    if x <= 0: return 0.0 if firm or x < -ln or not back else -back * math.sin(math.pi / 2 * (1 + x / ln)) ** 2
    q = spring(x, w * (.8 if firm else 1), 1 if firm else z); return q if firm or not back else q - back * math.exp(-x * 26)


def ramp(x, pts):
    for (a, u), (b, v) in zip(pts, pts[1:]):
        if x <= b: return u + (v - u) * max(0, min(1, (x - a) / (b - a)))
    return pts[-1][1]


def reach(e):
    """How much a bent elbow swings the hand forward (degrees): taken off the shoulder, so the hand stays where the pose wants it."""
    e = math.radians(e); return math.degrees(math.atan2(1.08 * math.sin(e), .42 + 1.08 * math.cos(e)))


def full(p):
    """Every joint, and feet that stay on the ground when the body leans (unless the pose moves the legs itself).
    A pose that says nothing about elbows and knees gets natural ones; the hands stay where they were."""
    j = {q: tuple(p.get(q, (0, 0, 0))) for q in JOINTS}; p = dict(p)
    for s in ("Left", "Right"):
        if s + " Elbow" not in p:
            r, sd, tn = j[s + " Arm"]; e = ramp(r, ((-60, 10), (-20, 13), (0, 15), (25, 30), (50, 46), (80, 38), (110, 34), (150, 30), (170, 24))); e = min(e, 22) if abs(sd) > 40 else e; p[s + " Elbow"] = e; j[s + " Arm"] = (r - reach(e), sd, tn)
        if s + " Knee" not in p:
            r = j[s + " Leg"][0]; k = p[s + " Knee"] = 5 if s + " Leg" not in p else max(5, min(40, -r * .6 if r < 0 else r * .3))
            if s + " Leg" in p: j[s + " Leg"] = (r + k * .5, *j[s + " Leg"][1:])
    if "Left Leg" not in p and "Right Leg" not in p: t = j["Torso"]; j["Left Leg"] = (-t[0] + 5, -t[1] + 3, -t[2] * .7 + 7); j["Right Leg"] = (-t[0] + 1, -t[1] - 3, -t[2] * .7 - 7)
    for q in BENDS: j[q] = (p.get(q, 0), 0, 0)
    return j


def add(a, b, u):
    """a + b * u for numbers, lists and dicts"""
    if isinstance(a, (int, float)): return a + b * u
    if isinstance(a, dict): return {k: add(a.get(k, 0), b.get(k, 0), u) if k in b else a[k] for k in {**a, **b}}
    return [add(x, y, u) for x, y in zip(a, b)]


def sub(b, a):
    if isinstance(b, (int, float)): return b - (a or 0)
    if isinstance(b, dict): return {k: sub(v, (a or {}).get(k, 0 if isinstance(v, (int, float)) else [0] * len(v))) for k, v in b.items()}
    return [sub(x, y) for x, y in zip(b, a)]


def noise(t, s): return sum(math.sin(t * w + s * p) * g for w, p, g in ((.63, 1.7, .5), (1.31, 4.1, .3), (2.2, 2.3, .2)))
_bl = {}
def blinks(who):
    if who not in _bl:
        r = random.Random(zlib.crc32(who.encode())); t, o = r.uniform(.3, 1.6), []
        while t < 400: o.append(t); r.random() < .18 and o.append(t + .26); t += r.uniform(1.5, 3.9)
        _bl[who] = o
    return _bl[who]
def glance(who, t):
    """Small looks to the side: the head jumps to a new place every one or two seconds and rests there."""
    r = random.Random(zlib.crc32(who.encode()) + 5); a, x, y, q = 0.0, 0.0, 0.0, []
    while a < t: n = (r.uniform(-7, 7), r.uniform(-3, 3)); u = spring(t - a, 13, .8); x += (n[0] - x) * u; y += (n[1] - y) * u; a += r.uniform(.9, 2.3)
    return x, y


class Person:
    """One person in one shot. at(q, T0) = everything the drawing program needs, q seconds after the start of the shot."""
    def __init__(self, who, a, dur, ease, level=None, mouth=None):
        self.who, self.a, self.dur, self.ease, self.level, self.mouth = who, a, dur, ease, level, mouth; self.sc = a.get("scale", 1.0); self.king = self.sc > 1.5
        base = {k: v for k, v in a.items() if k not in SKIP}; self.base = dict(base, pose=full(a.get("pose", {}))); d0 = min(.75, .10 + .24 * dur); self.keys = []; self.faces = [(-1, a["face"])]; cur = self.base; raw = dict(a.get("pose", {})); self.even = {}
        ks = ([(a.get("when", d0), dict(a["to"], feel=a.get("feel", "heavy" if self.king else "snap")))] if a.get("to") else []) + [(t, dict(dict(feel="heavy" if self.king else "snap"), **k)) for t, k in a.get("keys", [])]
        for t, k in sorted(ks, key=lambda x: x[0]):
            if "face" in k: self.faces.append((t - .03, k["face"]))
            new, dl = dict(cur), {}
            for x, v in k.items():
                if x in ("face", "feel"): continue
                if x == "pose": v = full(v)
                elif isinstance(v, dict): v = {**(cur.get(x) or {}), **v}
                if (x == "at" and (a.get("walk") or a.get("glide"))) or (x == "crown" and not a.get("drop")) or (x in ("broom", "umb", "cat")): self.even[x] = (cur.get(x) or v, v); new[x] = v; continue
                dl[x] = sub(v, cur.get(x)); new[x] = v
            self.keys.append((t, k["feel"], dl)); cur = new
        p, q = self.even.get("at", (0, 0)); self.steps = a.get("steps", (0, dur)); self.speed = math.dist(p[:2], q[:2]) / (self.steps[1] - self.steps[0]) if "at" in self.even else 0

    def at(self, q, t):
        a, w, sc, u = self.a, self.who, self.sc, self.ease(min(1, q / max(.01, self.dur - 1 / 24))); st = {k: v for k, v in self.base.items()}; st["pose"] = {k: list(v) for k, v in st["pose"].items()}
        for k, (p, z) in self.even.items(): st[k] = add(p, sub(z, p), u if k != "at" or "steps" not in a else max(0, min(1, (q - self.steps[0]) / (self.steps[1] - self.steps[0]))))
        wk = 1.0 if "steps" not in a else max(0, min(1, (q - self.steps[0]) / .12)) * max(0, min(1, (self.steps[1] - q) / .12 + .3))
        for t0, feel, dl in self.keys:
            for k, d in dl.items():
                if k == "pose":
                    for j, v in d.items():
                        m = go(q - t0 - LAG[j] * (.4 if feel == "hit" else 1), feel); st["pose"][j] = [x + y * m for x, y in zip(st["pose"][j], v)]
                else: st[k] = add(st.get(k) or ({} if isinstance(d, dict) else 0), d, go(q - t0, feel, True))
        if st.get("pow"): st["pow"] = {k: max(0, v) for k, v in st["pow"].items()}
        j = st["pose"]; still = a.get("still", 0); al = (.35 if still else 1.0) * (.7 if self.king else 1); s = len(w) + ord(w[0]); down = abs(j["Torso"][0]) > 30 or abs(j["Left Leg"][0]) > 45                       # lying, sitting, flying
        at = list(st["at"]); T, Hd, LA, RA, LL, RL = (j[k] for k in JOINTS); LE, RE, LK, RK = (j[k] for k in BENDS)
        # breathing, weight from one foot to the other, looking about
        b = math.sin(t * (1.5 if self.king else 2.1) + s); T[0] += .9 * b; Hd[0] -= .5 * b; LA[1] += 1.6 + 1.3 * b; RA[1] -= 1.6 + 1.3 * b; rl, tw = 1.7 * al * noise(t, s), 2.4 * al * noise(t, s + 9)
        if not down and not a.get("walk"): T[1] += rl; T[2] += tw; [self.plant(x, .9 * b, rl, tw) for x in (LL, RL)]; Hd[1] -= rl * .8
        for x, e in ((LA, 1), (RA, 2)): x[0] += 2.2 * al * noise(t - .25, s + e)
        fl = a.get("fly")
        if fl and q >= fl["t"][0]:          # thrown: even speed over the ground, one gravity, then a small bounce and a slide that dies away
            t0, t1 = fl["t"]; A_, B_, sl = self.base["at"], fl["land"], fl.get("slide", (0, 0)); x = (q - t0) / (t1 - t0); s_ = max(0, q - t1); e = 1 - math.exp(-6 * s_); at = [A_[k] + (B_[k] - A_[k]) * min(1, x) + (sl[k] * e if k < 2 else 0) for k in range(3)]; hp = fl.get("hop", .3); y = s_ / .20
            at[2] += 4 * fl["up"] * x * (1 - x) if x < 1 else hp * 4 * y * (1 - y) if y < 1 else 0
        gx, gy = glance(w, t); Hd[2] += gx * al; Hd[0] += gy * al
        if a.get("walk"):
            f = a["walk"]; ph = t * f * 2 * math.pi; L = 2 * sc; am = math.degrees(math.asin(min(.6, self.speed / (4 * f * L)))) if self.speed else 0; am = max(17, min(34, am)) * wk; z = am * math.sin(ph); T[0] -= 3 * wk; r_, t_ = 2.6 * wk * math.cos(ph), -.24 * z; T[1] += r_; T[2] += t_; Hd[1] -= r_ * .7; Hd[2] -= t_ * .9; Hd[0] += 2 + 1.6 * math.cos(2 * ph)
            LL[0] += z + 3 * wk; RL[0] += -z + 3 * wk; self.plant(LL, 0, r_, t_); self.plant(RL, 0, r_, t_); at[2] -= L * (1 - math.cos(math.radians(z))) * 1.0 + (.05 * sc * max(0, math.cos(2 * ph + .5)) ** 3); y = am * .75 * math.sin(ph - .35)
            if abs(LA[0]) < 40: LA[0] -= y; LE[0] += (10 - .5 * y) * wk
            if abs(RA[0]) < 40: RA[0] += y; RE[0] += (10 + .5 * y) * wk
            for leg, kn, c_ in ((LL, LK, math.cos(ph)), (RL, RK, -math.cos(ph))): k_ = 1.5 * am * max(0, c_) ** 1.3; kn[0] += k_; leg[0] += .5 * k_          # the leg that swings forward folds, so the foot does not scrape
        for h in a.get("hop", []):
            x = (q - h[0]) / .36
            if 0 < x < 1: y = math.sin(math.pi * x); at[2] += h[1] * 4 * x * (1 - x); LL[0] += 26 * y; LK[0] += 42 * y; RL[0] += 2 * y; RK[0] += 34 * y
            elif -.4 < x <= 0 or 1 <= x < 1.4: y = math.sin(math.pi * ((x + .4) if x <= 0 else (x - 1)) / .4); T[0] -= 9 * y; at[2] -= .13 * sc * y; [(l_.__setitem__(0, l_[0] + 29 * y), k_.__setitem__(0, k_[0] + 40 * y)) for l_, k_ in ((LL, LK), (RL, RK))]
        if a.get("laugh"):
            g = a["laugh"] * (.62 + .38 * math.sin(t * 2.6)); x = g * abs(math.sin(t * 13.5)); T[0] += 4 * g + 5 * x; LL[0] -= 4 * g + 5 * x; RL[0] -= 4 * g + 5 * x; Hd[0] += 5 * g + 8 * x; Hd[2] += 5 * g * math.sin(t * 2.1); LA[0] += 5 * x; RA[0] += 5 * x; LE[0] += 14 * x; RE[0] += 14 * x; LA[1] += 3 * x; RA[1] -= 3 * x
        if a.get("shiver"): g = a["shiver"]; [j[l].__setitem__(k_, j[l][k_] + g * 1.6 * math.sin(t * w_ + k_)) for l, k_, w_ in (("Head", 2, 47), ("Left Arm", 0, 53), ("Right Arm", 0, 59), ("Torso", 2, 43))]
        face = [f for t0, f in self.faces if q >= t0][-1]
        if a.get("say") and self.mouth:
            face = a["say"][0] if self.mouth(q) else a["say"][1]; v = min(1, self.level(q)) if self.level else 0; g = 1.5 if self.king else 1; Hd[0] += 7 * v * g; T[0] -= 3 * v * g; LL[0] += 3 * v * g; RL[0] += 3 * v * g; LA[0] += 5 * v * g; RA[0] += 6 * v * g; LE[0] += 10 * v * g; RE[0] += 18 * v * g; RA[1] -= 5 * v * g; Hd[2] += 3 * v * math.sin(t * 5)          # the body speaks along
        shut = any(-.02 <= t - x < .11 for x in blinks(w)) or any(t0 > 0 and -.09 <= q - t0 < .03 for t0, _ in self.faces)
        if shut and os.path.exists(FACES + face + "_b.png"): face += "_b"
        return st, at, j, face

    @staticmethod
    def plant(leg, x, y, z): leg[0] -= x; leg[1] -= y; leg[2] -= z * .8


def cloth(track, fps=24):
    """Coats, capes and hair come late. track = [(place, turn in radians, torso angles, head angles, power)] of one person in one shot -> [(coat forward, coat side, blown out, hair forward, hair side)] in degrees."""
    out, dt = [], 1 / fps / 4; lim = lambda v, m: max(-m, min(m, v)); s = None; pv = None
    for i, (p, yaw, T, hd, pw) in enumerate(track):
        a, b = track[max(0, i - 1)], track[min(len(track) - 1, i + 1)]; n = max(1, min(len(track) - 1, i + 1) - max(0, i - 1)) / fps; v = [(y - x) / n for x, y in zip(a[0], b[0])]; f = -math.sin(yaw) * v[0] + math.cos(yaw) * v[1]; sd = math.cos(yaw) * v[0] + math.sin(yaw) * v[1]; ty = (b[2][2] - a[2][2]) / n + math.degrees(b[1] - a[1]) / n
        hx, hz = (b[3][0] + b[2][0] - a[3][0] - a[2][0]) / n, (b[3][2] + b[2][2] - a[3][2] - a[2][2]) / n
        aim = [lim(-f * 3.4, 32) + lim(-T[0], 40), lim(sd * 3.4, 30) + lim(-T[1], 25) + lim(ty * .05, 14), lim(-hx * .09 - f * 1.6, 22), lim(hz * .08 + sd * 1.6, 22)]
        s = s or [[x, 0.0] for x in aim]
        for _ in range(4):
            for (k, (w, z)), x in zip(enumerate(((8, .26), (8, .26), (13, .24), (13, .24))), aim): s[k][1] += (w * w * (x - s[k][0]) - 2 * z * w * s[k][1]) * dt; s[k][0] += s[k][1] * dt
        air = min(1.0, .55 * pw.get("flame", 0) + .35 * pw.get("rise", 0)) + lim(-v[2] * .05, .5) * (v[2] < 0); out.append([round(x, 2) for x in (lim(s[0][0], 50), lim(s[1][0], 40), air, lim(s[2][0], 28), lim(s[3][0], 28))])
    return out


def seat(pose, scale, lift=0):
    """The height ("at" z) at which a sitting, kneeling or lying pose just touches the ground."""
    import numpy as np
    j = {k: [math.radians(x) for x in v] for k, v in full(pose).items()}; X = lambda a: np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); Y = lambda a: np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]); Zr = lambda a: np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    t = j["Torso"]; T = Zr(t[2]) @ Y(t[1]) @ X(t[0]); low = min((T @ np.array([a * .8, b * .45, -1.0]))[2] for a in (-1, 1) for b in (-1, 1))
    for i, q in enumerate(JOINTS[2:]):
        arm = i < 2; s = -1 if i % 2 == 0 else 1; M = Y(j[q][1]) @ Zr(j[q][2]) @ X(j[q][0]); K = X(j[BENDS[i]][0] * (1 if arm else -1)); z0 = .08 if arm else .12; piv, off = (np.array([s, 0, .5]), np.array([s * .5, 0, -.5])) if arm else (np.array([s * .5, 0, -1.0]), np.array([0, 0, -1.0]))
        for a in (-1, 1):
            for b in (-1, 1):
                for z, r in ((z0, .40), (-1.0, .40)): v = np.array([a * r, b * r, 0]) + np.array([0, 0, z0]); v = v if z == z0 else np.array([0, 0, z0]) + K @ np.array([a * r, b * r, z - z0]); low = min(low, (T @ (piv + M @ (v + off)))[2])
    return round(-(3 + low) * scale + lift, 3)


def legs(L, R, kl=0, kr=0):
    """How far the coat goes along with raised legs (degrees left, right). Nothing for a step or a lean, everything from about 60 degrees on."""
    o = [v * (lambda x: x * x * (3 - 2 * x))(max(0, min(1, (abs(v) - 28) / 30))) for v in (a - k * (.55 - .35 * max(0, min(1, (a - 20) / 40))) for a, k in ((L, kl), (R, kr)))]; m = sum(o) / 2; return [round(max(m - 32, min(m + 32, v)), 2) for v in o]
