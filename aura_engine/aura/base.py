"""The cast and small helpers for film files.  In a film:  from base import *      Example: aura/films/example.py"""
import json, os
from castmoves import *                                        # poses
H = os.path.dirname(os.path.abspath(__file__))


def P(**k):
    """Power of one person, all 0-1: rim, eyes, flame, rise, ring, crack, beam, bolt, sign, gate."""
    return {**dict(rim=0, eyes=0, flame=0, rise=0, ring=0, crack=0, beam=0, bolt=0, sign=0, gate=0), **k}


FULL = P(rim=1, eyes=1, flame=1, rise=.8, crack=.6, bolt=.5, sign=1)
CLOSED = dict(pos=(1.5, .62, 2.35), tilt=(-146, 0), open=0.0); OPEN = dict(pos=(1.5, .75, 4.72), tilt=(4, -11), open=1.0, glow=1.0)
def _who(d, k): return {**d, **k}
def nox(**k): return _who(dict(at=(0, 6, 0), yaw=180, scale=.9, face="nox_calm", pose=REST, pow=P(rim=.4)), k)
def drip(**k): return _who(dict(at=(0, 6, 0), yaw=180, scale=.8, face="calm", pose=HOLD, umb=CLOSED, pow=P()), k)
def kiko(**k): return _who(dict(at=(0, 6, 0), yaw=180, scale=.8, face="kiko_calm", pose=REST, pow=P()), k)
def bram(**k): return _who(dict(at=(0, 6, 0), yaw=180, scale=1.02, face="bram_calm", pose=REST, pow=P()), k)
def rook(**k): return _who(dict(at=(0, 4, 0), yaw=180, scale=.92, face="prince_calm", pose=REST, pow=P(rim=.25)), k)
def tomas(**k): return _who(dict(at=(0, 2.4, 0), yaw=0, scale=.98, face="tomas_calm", pose=REST, pow=P(rim=.6, flame=.4)), k)
def king(**k): return _who(dict(at=(0, -20, 0), yaw=0, scale=3.6, face="king_glare", pose=KREST, pow=P()), k)                      # on the plain: a giant
def king_steps(**k): return king(**{**dict(at=(0, -21, 2.45), scale=2.1, face="king_proud", pow=P(rim=.3)), **k})                    # in the town square, on his steps


def one(name, **k):
    """Anybody from a character card. Heroes stand like Nox, villains like the king (far away and huge)."""
    d = json.load(open(H + "/people/%s/card.json" % name, encoding="utf8")); bad = d["role"] == "villain"
    return _who(dict(at=(0, -20, 0) if bad and d["size"] > 2 else (0, -3, 0) if bad else (0, 6, 0), yaw=0 if bad else 180, scale=d["size"] if bad else d["size"] * .9, face=name + "_calm", pose=KREST if bad and d["size"] > 2 else REST, pow=P() if bad else P(rim=.35)), k)


def is_villain(who):
    p = H + "/people/%s/card.json" % who; return json.load(open(p, encoding="utf8"))["role"] == "villain" if os.path.exists(p) else who == "king"


def cues(start, threat, roar, quiet, hit, after, end):
    """The music in seven words (seconds): first tiny notes at `start`, the villain's march at `threat`, loudest at `roar`, nothing at `quiet`,
    everything at `hit`, soft again at `after`, over at `end`. The tune at the end runs into the tune at the start."""
    g = max(.6, hit - quiet); return dict(start=start, reveal=threat, march=threat + .01, stops=[], stabs=[], roar=roar, quiet=quiet, okay=quiet + g * .2, click=quiet + g * .3, open=hit - min(.5, g * .3), sky=hit, please=after, fall=after + (end - after) * .30, crash=after + (end - after) * .32, walk=after + (end - after) * .38, sky_line=after + (end - after) * .7)


def square(**k): return {**dict(rain=2, dim=0, shade=0, pool=(0, 6), stone=0, num=0, glow=0, people=1, guards=1), **k}              # aura= values of the town square


def lengths(film_file, lines):
    """Seconds of every spoken line: from the recorded voice, or a guess before it exists."""
    p = os.path.join(H, "out", os.path.splitext(os.path.basename(film_file))[0], "lengths.json"); L = json.load(open(p, encoding="utf8")) if os.path.exists(p) else {}
    return [L.get("%s|%s" % (w, t), .45 + .34 * len(t.replace("|", " ").split())) for w, t, *_ in lines]


def starts(shots):
    """-> ({shot name: the second it starts}, length of the film)"""
    T, t = {}, 0.0
    for s in shots: T[s["name"]] = round(t, 3); t += max(1, round(s["dur"] * 24)) / 24
    return T, round(t, 3)


def line(lines, i, at, **k):
    """One spoken line with its caption. fx: roar | small | soft for the king, dark for heroes."""
    who, text = lines[i][:2]; return {**dict(who=who, text=text, at=at, file="audio/l%d.wav" % i, style="narrator" if who == "narrator" else "shout" if is_villain(who) else "hero"), **k}


def S(name, at, gain=1.0, **k): return dict(name=name, at=at, gain=gain, **k)
