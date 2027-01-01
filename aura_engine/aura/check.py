"""Finds mistakes that can be counted. Whether a film is good: that takes eyes.   check.py <film>"""
import glob, importlib, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, H + "/films"]
m = importlib.import_module(sys.argv[1]); S, A, bad, tips, t, T = m.SHOTS, m.AURA, [], [], 0.0, []
faces = {os.path.basename(p)[:-4] for p in glob.glob(H + "/faces/*.png")}; people = set(os.listdir(H + "/people"))
for s in S: T.append((t, t + s["dur"], s)); t += max(1, round(s["dur"] * 24)) / 24
if len({s["name"] for s in S}) < len(S): bad.append("two shots have the same name")
if not S[0]["who"]: bad.append("picture 1 has no person in it")
if t < 25: tips.append("%.0f s long: a story usually needs 30 to 70" % t)
if t > 180: bad.append("%.0f s long: Shorts end at 3 minutes" % t)
for a, b, s in T:
    if s["dur"] > 6: tips.append("shot %s is %.1f s long" % (s["name"], s["dur"]))
    if "cam2" not in s and "path" not in s and s["dur"] > 1.6: bad.append("shot %s: the camera stands still" % s["name"])
    for w, p in s["who"].items():
        if w not in people: bad.append("shot %s: nobody is called %s (%s)" % (s["name"], w, ", ".join(sorted(people))))
        for f in {p.get("face"), p.get("to", {}).get("face"), *(p.get("say") or ()), *(k.get("face") for _, k in p.get("keys", []))} - {None}:
            if f not in faces: bad.append("shot %s: there is no face %s" % (s["name"], f))
WORLDS = ("storm", "dusk", "night", "square", "square_night", "graves", "war"); W_ = getattr(m, "WORLD", "storm"); import places, things; STAND, HOLD = things.names(); base = places.split(W_)[0]
if W_ not in WORLDS and not places.known(W_): bad.append("there is no world %s (%s)" % (W_, ", ".join(WORLDS + places.NAMES)))
for p in getattr(m, "PROPS", ()):
    if p["prop"].split("@")[0].split(":")[0] not in STAND: bad.append("there is no object %s (all names: python aura/things.py)" % p["prop"])
for s in S:
    for w, p in s["who"].items():
        if p.get("hold") and p["hold"].split("@")[0].split(":")[0] not in HOLD: bad.append("shot %s: a hand cannot hold %s (%s)" % (s["name"], p["hold"], ", ".join(HOLD)))
        if W_ not in WORLDS and base in places.ROOMS:
            x, y = places.CLEAR[base]; q = p.get("at", (0, 0, 0))
            if abs(q[0]) > x or abs(q[1]) > y: bad.append("shot %s: %s stands in the wall of the %s" % (s["name"], w, base))
            if p.get("scale", 1) > 1.8: bad.append("shot %s: %s is too big for the %s (scale up to 1.8)" % (s["name"], w, base))
if W_ != "war" and any(k in s.get("aura", {}) for s in S for k in ("slide", "chain", "throw")): bad.append('the hand, the chains and the big army need WORLD = "war"')
import sound                                                    # noqa: E402
for e in A.get("sound", []):
    try: sound.made(e["name"])
    except SystemExit as x: bad.append(str(x))
from base import lengths                                        # noqa: E402
V = lengths(m.__file__, m.LINES); L = sorted(A["lines"], key=lambda l: l["at"]); ln = {"audio/l%d.wav" % i: v for i, v in enumerate(V)}
if len(L) < len(m.LINES): bad.append("%d lines are never spoken" % (len(m.LINES) - len(L)))
for a, b in zip(L, L[1:] + [dict(at=t, text="the end")]):
    over = a["at"] + ln[a["file"]] - b["at"]
    if over > .02: bad.append('"%s" runs %.1f s into "%s"' % (a["text"], over, b["text"]))
if abs(A["duration"] - t) > .1: bad.append("AURA says %.1f s, the shots are %.1f s" % (A["duration"], t))
C = A.get("score")
if C:
    q = [k for k in ("start", "reveal", "march", "roar", "quiet", "okay", "click", "open", "sky", "please", "fall", "crash", "walk", "sky_line")]
    if [k for k in q if k not in C]: bad.append("the music needs: " + ", ".join(k for k in q if k not in C))
    else: bad += ["music: %s must come before %s" % (a, b) for a, b in zip(q, q[1:]) if C[a] > C[b]]
if not any((p.get("pow") or {}).get("flame", 0) > .3 or (p.get("pow") or {}).get("beam", 0) > .3 for s in S for p in s["who"].values()) and not any({**s.get("aura", {}), **s.get("aura2", {})}.get("sky", 0) > .05 for s in S): tips.append("nobody uses a power: that is the best part of an Aura film")
print("%.1f s, %d shots" % (t, len(S))); [print("PROBLEM", b) for b in bad]; [print("tip:", b) for b in tips]; print(len(bad), "problems"); sys.exit(bool(bad))
