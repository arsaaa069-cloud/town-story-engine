"""Draws an Aura film with real cameras.   python aura/film.py aura/films/<name>.py [--stills 0.5,2.0] [--shots a,b] [--res 432x768] [--samples 16]

A film file has SHOTS = [dict(name, dur, cam=((x,y,z),(target),fov), cam2=the end camera (optional), ease="io|in|out|lin",
    who={"drip": dict(at=(x,y,z), yaw=180, pose={"Right Arm": (raise, twist, out)}, face="calm", scale=.9, umb={...}, to={same keys after a move}, when=, keys=, feel= ...)},   how people move: motion.py
    path=[(pos, target, fov), ...] a curved camera ride through 3 or more places (instead of cam/cam2), roll / roll2 = tilted camera, rolls=[...] one tilt for each place of the path,
    hand=.4 a person holds the camera, shake / shake2 = trembling, real="run" or ("run", .6) = the shake of a real camera: look close stand walk run car bike rocket zeek, punch=[(second, 1.0), ...] a hit: the camera jumps in and trembles,
    focus=(x,y,z) that stays sharp, aura=dict(sky=0, lift=0, rain=1), aura2=the end values)].   pow={...} = powers (aura/power.py). PROPS = [...] objects and hold= in the hand: aura/things.py. Ready camera moves: aura/camera.py. WORLD = a place from aura/places.py or "storm" | "dusk" | "night" | "square" | "square_night" | "graves" | "war" at the top of the file. Degrees, studs. The army stands at -y; yaw 180 looks at it, yaw 0 looks at us."""
import argparse, glob, hashlib, importlib.util, json, math, os, subprocess, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import motion as MO; ROOT = os.path.dirname(H); sys.path.insert(0, ROOT); FPS = 24
JOINTS = ("Torso", "Head", "Left Arm", "Right Arm", "Left Leg", "Right Leg")
E = dict(lin=lambda u: u, io=lambda u: u * u * (3 - 2 * u), out=lambda u: 1 - (1 - u) ** 3)
E["in"] = lambda u: u ** 3


def mix(a, b, u):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return a + (b - a) * u
    if isinstance(a, (list, tuple)): return [mix(x, y, u) for x, y in zip(a, b)]
    if isinstance(a, dict): return {k: mix(a.get(k, b.get(k)), b.get(k, a.get(k)), u) for k in {**a, **b}}
    return b if u >= .5 else a


def curve(P, u):
    """A smooth ride through all the camera places."""
    n = len(P) - 1; k = min(n - 1, int(u * n)); v = u * n - k; a, b, c, d = P[max(0, k - 1)], P[k], P[k + 1], P[min(n, k + 2)]
    f = lambda a, b, c, d: [f(*q) for q in zip(a, b, c, d)] if isinstance(b, (list, tuple)) else .5 * (2 * b + (c - a) * v + (2 * a - 5 * b + 4 * c - d) * v * v + (3 * b - a - 3 * c + d) * v ** 3)
    return f(a, b, c, d)


BENDY = ("nox", "rook", "kiko", "tomas", "king") + tuple(os.path.basename(os.path.dirname(p)) for p in glob.glob(H + "/people/*/card.json"))          # people with elbows and knees (bend.py)


def mine(v, w): return v.get(w) if isinstance(v, dict) else v          # a shot where two people talk: one mouth for each


def mouths(m, film, shots):
    """Everybody with say=(open face, shut face) moves the mouth exactly to the recorded words."""
    A = getattr(m, "AURA", None); out = os.path.join(H, "out", film)
    if not A or not any(p.get("say") for s in shots for p in s["who"].values()): return
    import numpy as np; import sound; t0 = 0.0; E_ = []
    for l in A["lines"]:
        p = os.path.join(out, l["file"])
        if os.path.exists(p): x, L = sound.voice(l, p); x = np.abs(x[:int(L * sound.SR)]).max(1); k = sound.SR // FPS; x = np.pad(x, (0, k)); x = x[:len(x) // k * k].reshape(-1, k).mean(1); e = x / (x.max() + 1e-9)
        else: L = .45 + .34 * len(l["text"].split()); e = np.array([.9 if i % 5 < 3 else .1 for i in range(int(L * FPS))])          # no voice yet: a guess
        E_.append((l["who"], l["at"], e))
    for s in m.SHOTS:
        s0, t0 = t0, t0 + max(1, round(s["dur"] * FPS)) / FPS
        if "mouth" in s: continue
        s["mouth"], s["level"] = {}, {}
        for w, p in s["who"].items():
            if not p.get("say"): continue
            def val(q, w=w, s0=s0):
                for who, at, e in E_:
                    i = int((s0 + q - at) * FPS)
                    if who == w and 0 <= i < len(e): return float(e[i]), float(e[i - 1]) if i else 0.0
                return 0.0, 0.0
            s["mouth"][w] = lambda q, v=val: v(q)[0] > .11 and not v(q)[0] < v(q)[1] * .55; s["level"][w] = lambda q, v=val: v(q)[0]


def human(t, s): return sum(math.sin(t * w + s * p) * g for w, p, g in ((1.3, 1.7, .5), (2.9, 4.1, .3), (5.3, 2.3, .14), (9.1, 5.9, .06)))       # a hand is never still


def bake(shots, rain=1, things=()):
    frames, cast, T, held = [], {}, 0.0, {}
    for c, s in enumerate(shots):
        T = s.get("t0", T)
        n = max(1, round(s["dur"] * FPS)); ez = E[s.get("ease", "io")]; ppl = {w: MO.Person(w, a, s["dur"], ez, mine(s.get("level"), w), mine(s.get("mouth"), w)) for w, a in s["who"].items()}; trk = {w: [] for w in ppl}; F0 = len(frames)
        for w, a in s["who"].items():
            if a.get("hold"): held.setdefault(w, []).append((a["hold"], (F0 - .5) / FPS, (F0 + n - .5) / FPS))
        for i in range(n):
            u = ez(i / max(1, n - 1)); t = T + i / FPS
            if "whip" in s: u = .08 * i / max(1, n - 1) + .92 * MO.go(i / FPS - s["whip"], "whip", True)          # the camera waits for the blow, then flies after it
            pos, tg, fov = curve(s["path"], u) if "path" in s else mix(s["cam"], s.get("cam2", s["cam"]), u); acts = {}; k = mix(s.get("shake", 0), s.get("shake2", s.get("shake", 0)), u); q = i / FPS; hit = sum(g * math.exp(-(q - a) * 7) for a, g in s.get("punch", []) if q >= a); hd = s.get("hand", .12); roll = mix(s.get("roll", 0), s.get("roll2", s.get("roll", 0)), u) + hd * human(t, 3) * 1.2 + hit * 1.6 * math.sin(q * 47); fo = s.get("focus"); dd = math.dist(pos, tg); tg = [p + (q - p) / dd * math.dist(pos, fo) for p, q in zip(pos, tg)] if fo else tg; dd = math.dist(pos, tg); tg = [p + dd * .022 * (hd * human(t, 7 + j) + hit * .9 * math.sin(q * (51 + 9 * j) + j)) for j, p in enumerate(tg)]; pos = [pos[0] + k * math.sin(t * 41), pos[1], pos[2] + k * math.sin(t * 53 + 1)]; fov *= 1 - .10 * hit
            if "rolls" in s: roll += curve(s["rolls"], u)          # a drone leans into its curves
            for w, a in s["who"].items():
                cast[w] = w; hq = q
                for a0, ln in s.get("stop", []): hq = hq if hq < a0 else a0 if hq < a0 + ln else hq - ln * max(0, 1 - (hq - a0 - ln) / .25)          # the picture stands still for a blink when a blow lands
                st, at, j, face = ppl[w].at(hq, t); bd = [round(max(0, j.pop(b)[0]), 2) for b in MO.BENDS]; ct = dict(st.get("cat") or {}); sn = q - ct.get("sneeze", 1e9)
                if ct.get("sneeze") is not None: ct["nod"] = 13 * max(0, 1 + sn / .4) if sn < 0 else -30 * math.exp(-sn * 6) * math.cos(sn * 16)
                acts[w] = dict(loc=at, yaw=math.radians(st.get("yaw", 0)), joints={k_: [math.radians(v) for v in x] for k_, x in j.items()}, face="../../../aura/faces/" + face, vis=True, scale=st.get("scale", 1.0), umb=st.get("umb", {}), cat=ct or None, pow=st.get("pow"), crown=st.get("crown"), broom=st.get("broom"))
                if w in BENDY and any(x > .5 for x in bd): acts[w]["bend"] = bd
                trk[w].append((at, math.radians(st.get("yaw", 0)), [list(x) for x in (j["Torso"],)][0], list(j["Head"]), st.get("pow") or {}))
            frames.append(dict(cam=dict(pos=pos, target=tg, fov=fov, roll=roll, sx=0, sy=0), cut=c, t=t, actors=acts, aura={"sky": 0, "lift": 0, "rain": rain, "fall": t, **mix(s.get("aura", {}), s.get("aura2", s.get("aura", {})), u)}))
        if s.get("real"):                                     # the shake of a real camera (shakes.json)
            nm, g = s["real"] if isinstance(s["real"], (tuple, list)) else (s["real"], 1.0); R = json.load(open(H + "/shakes.json"))[nm]
            for i, f in enumerate(frames[F0:]):
                K = f["cam"]; v = [r[(i + 37 * c) % len(r)] * g for r in R]; p, q = list(K["pos"]), list(K["target"]); d = [b - a for a, b in zip(p, q)]; L = math.hypot(d[0], d[1]) or 1e-6; rt = (d[1] / L, -d[0] / L, 0); D_ = math.dist(p, q)
                K["pos"] = [a + 2 * (v[0] * r + v[1] * u) for a, r, u in zip(p, rt, (0, 0, 1))]; K["target"] = [a + D_ * (-v[4] * r + v[3] * u) for a, r, u in zip(q, rt, (0, 0, 1))]; K["roll"] += math.degrees(v[5])
        for w, tr in trk.items():
            for f, x in zip(frames[F0:], MO.cloth(tr, FPS)): j_ = f["actors"][w]["joints"]; b_ = MO.legs(*(math.degrees(j_[l_][0]) for l_ in ("Left Leg", "Right Leg")), *f["actors"][w].get("bend", (0, 0, 0, 0))[2:]); h_ = 1 - min(1, max(map(abs, b_)) / 50); f["actors"][w]["cloth"] = [round(x[0] * h_, 2), round(x[1] * h_, 2), *x[2:], *b_] if any(b_) else x
        T = s["t0"] + n / FPS if "t0" in s else T + n / FPS
    for f in frames:                                          # everybody exists in every picture; hidden when not in the shot
        for w in cast: f["actors"].setdefault(w, dict(loc=[0, 0, -60], yaw=0, joints={q: [0, 0, 0] for q in JOINTS}, face=None, vis=False, scale=1.0))
    return dict(name="aura", fps=FPS, set="aura", look="aura_storm", frames=frames, joint_order={q: "XZY" for q in JOINTS[2:]}, actors=cast, captions=[], effects=[], props=[prop(p) for p in things], events=[], sinks=[], held=held)


def prop(p):
    """An object of the film file in the words of the drawing program."""
    d = dict(kind="lib", prop=p["prop"], pos=list(p.get("at", (0, 0, 0))), yaw=p.get("yaw", 0), scale=p.get("scale", 1.0))
    if p.get("path"): d["path"] = [[t, x, y, yaw, z] for t, x, y, z, yaw in p["path"]]
    if p.get("show") and p["prop"].startswith("flip/"): d["prop"] += "@s%.2f" % p["show"][0]
    if p.get("grow"): (a, b), (g0, g1), (x, y, z) = p.get("show", (0, 1)), p["grow"], p.get("at", (0, 0, 0)); d["path"] = [[a + (b - a) * u, x, y, p.get("yaw", 0), z, 0, g0 + (g1 - g0) * (1 - (1 - u) ** 2)] for u in (0, .25, .5, .75, 1)]
    if p.get("show"): a, b = p["show"]; d["vis"] = [[0, a <= 0], [a, True], [b, False]]
    return d


def wait_free(limit=300):
    """This computer can only take one Blender. Wait for others; never stop them."""
    if os.name != "nt": return
    t0, free = time.time(), 0
    while time.time() - t0 < limit:
        busy = b"blender.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq blender.exe"], capture_output=True).stdout.lower(); free = 0 if busy else free + 1
        if free >= 2: return
        time.sleep(1)
    sys.exit("another Blender is still drawing; try again later")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("film"); ap.add_argument("--stills"); ap.add_argument("--shots"); ap.add_argument("--res", default="432x768"); ap.add_argument("--samples", default="16"); ap.add_argument("--wait", type=int, default=300, help="seconds to wait for another Blender"); ap.add_argument("--every", type=int, default=1, help="2 = every second picture: a quick rough film"); ap.add_argument("--part", type=int, default=100000, help="draw at most so many pictures now"); a = ap.parse_args()
    sp = importlib.util.spec_from_file_location("film", a.film); m = importlib.util.module_from_spec(sp); sys.path.insert(0, os.path.dirname(os.path.abspath(a.film))); sp.loader.exec_module(m); shots = [s for s in m.SHOTS if not a.shots or s["name"] in a.shots.split(",")]; mouths(m, os.path.splitext(os.path.basename(a.film))[0], shots)
    out = os.path.join(H, "out", os.path.splitext(os.path.basename(a.film))[0]); os.makedirs(out + "/frames", exist_ok=True); import places; W_ = getattr(m, "WORLD", "storm"); d = bake(shots, 2 if places.known(W_) else 1, getattr(m, "PROPS", ())); d["world"] = getattr(m, "WORLD", "storm"); d["hero"], d["villain"] = getattr(m, "HERO", None), getattr(m, "VILLAIN", None); json.dump(d, open(out + "/bake.json", "w")); import settings
    gpu = settings.load().get("gpu_backend"); cmd = [settings.blender_exe(), "-b"] + (["--gpu-backend", gpu] if gpu else []) + ["--python", H + "/aura_render.py", "--", out + "/bake.json", out + "/frames", "--res", a.res, "--samples", a.samples, "--blur", "0"]
    if a.stills:                                              # the middle of every shot, or given seconds
        fr, k = [], 0
        for s in shots: n = max(1, round(s["dur"] * FPS)); fr.append(k + int(n * s.get("still", .5)) + 1); k += n
        cmd += ["--stills", ",".join(map(str, fr if a.stills == "each" else [int(float(x) * FPS) + 1 for x in a.stills.split(",")]))]
    elif a.every > 1: cmd += ["--stills", ",".join(str(i + 1) for i in range(0, len(d["frames"]), a.every))]
    sig = hashlib.md5((json.dumps(d, sort_keys=True) + a.res + a.samples).encode()).hexdigest(); sf = out + "/frames.sig"          # the same film again: go on where it stopped
    if a.stills or a.every > 1 or not (os.path.exists(sf) and open(sf).read() == sig):
        for f in glob.glob(out + "/frames/*.png"): os.remove(f)
        open(sf, "w").write("" if a.stills or a.every > 1 else sig)
    if not a.stills and a.every == 1:
        miss = [i + 1 for i in range(len(d["frames"])) if not os.path.exists(out + "/frames/%04d.png" % (i + 1))]
        if not miss: sys.exit("all pictures are there already")
        cmd += ["--stills", ",".join(map(str, miss[:a.part]))]; print("%d of %d pictures still to draw" % (len(miss), len(d["frames"])), flush=True)
    json.dump(dict(fps=FPS / a.every), open(out + "/speed.json", "w"))
    wait_free(a.wait); t = time.time(); r = subprocess.run(cmd, capture_output=True, text=True, errors="replace"); print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if any(w in l for w in ("RENDERED", "Error", "error", "line ", "Traceback")))[-3000:]); print("%.0f s, %d pictures" % (time.time() - t, len(glob.glob(out + "/frames/*.png"))), out); sys.exit(r.returncode)
