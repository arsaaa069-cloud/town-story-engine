"""Camera moves for any person in any place.   from base import *; import camera as C

    k = one("kai");  dict(name="a", dur=2.5, who=dict(kai=k), aura=dict(), **C.push(k))
The first word is the person (what one("name") gives back, or dict(at=, yaw=, scale=)). The camera finds the height and distance itself, for small people and giants.
size = how much you see: "eye" "face" "chest" "body" "far" "tiny", or a number (studs for a person of scale 1).   az = from which side: 0 front, 90 their left, -90 their right, 180 behind.   el = height in degrees (- = from below).
Anything else goes straight into the shot: C.push(k, roll=4, punch=[(.1, 1)]).

  calm      push slow step closer (a thought, a decision) | pull slow step away (alone) | hold almost still (before something big) | slide sideways, the background moves (a talk) | tilt from the shoes up to the face (who is this?)
  big       low from the ground, looks up (power) | high from above, looks down (small, lost) | top straight down | rise goes up over the head | scale from the face to a tiny figure under the sky | spiral round and up (the power comes out)
  round     circle round the person, any angle (the world turns round them) | turn quick half circle from behind to the face (reveal)
  fast      crash very fast into the eyes | snap the zoom jumps at second `at` | whip from one person to another in a blink | fly from far away and high, down to the face | vertigo dolly zoom: the face stays, the world behind grows or shrinks (shock)
  together  over over the shoulder of one at the other | eyes what one person sees | two both in one picture from the side | follow goes along with somebody who walks or runs (give the end place) | lead the same, but in front of them
  hidden    peek from behind something near (somebody watches)"""
import math
SIZES = dict(eye=.9, face=2.3, chest=4.0, body=7.0, far=14.0, tiny=36.0); LOOK = dict(eye=4.72, face=4.6, chest=3.9, body=2.9, far=3.2, tiny=4.5)


def _p(p): return tuple(p.get("at", (0, 0, 0))), p.get("yaw", 0), p.get("scale", 1.0)


def aim(p, size="chest", z=None):
    """The point the camera looks at."""
    (x, y, h), _, s = _p(p); z = z if z is not None else LOOK.get(size, 3.6); return (x, y, h + z * s)


def see(p, size="chest", az=0, el=4, fov=38, z=None, at=None):
    """-> (camera place, target, lens): the building block of every move."""
    q = dict(p, at=at) if at else p; t = aim(q, size, z); _, yaw, s = _p(q); d = SIZES.get(size, size) * s / (2 * math.tan(math.radians(fov) / 2)); a, e = math.radians(yaw + az), math.radians(el)
    return ((round(t[0] - math.sin(a) * math.cos(e) * d, 3), round(t[1] + math.cos(a) * math.cos(e) * d, 3), round(max(.35, t[2] + math.sin(e) * d), 3)), t, fov)


def _go(a, b, k, **d): return {**dict(cam=a, cam2=b, ease="io", hand=.15), **d, **k}
def _ride(P, k, **d): return {**dict(path=P, ease="io", hand=.15), **d, **k}


# ---- calm
def push(p, size="chest", to="face", az=12, el=3, **k): return _go(see(p, size, az, el), see(p, to, az * .5, el * .5, 34), k)
def pull(p, size="face", to="body", az=10, el=3, **k): return _go(see(p, size, az, el, 34), see(p, to, az, el + 3), k)
def hold(p, size="face", az=8, el=1, **k): return _go(see(p, size, az, el, 30), see(p, size, az - 2, el, 28.5), k, ease="lin", hand=.06)
def slide(p, size="chest", az=-28, to=28, el=2, **k): return _go(see(p, size, az, el), see(p, size, to, el), k, ease="lin")
def tilt(p, size="chest", az=10, **k): a = see(p, size, az, -14, 40, z=3.0); return _go((a[0], aim(p, size, .5), 40), (a[0], aim(p, size, 4.5), 36), k)


# ---- big
def low(p, size="body", to="chest", az=14, **k): a, b = see(p, size, az, -24, 48), see(p, to, az * .4, -26, 46); return _go(a, b, k, ease="out")
def high(p, size="far", to=9.0, az=20, el=48, **k): return _go(see(p, size, az, el, 42), see(p, to, az, el - 6, 42), k)
def top(p, size="far", to="body", **k): return _go(see(p, size, 4, 84, 44), see(p, to, 4, 82, 44), k, roll=-10, roll2=14)
def rise(p, size="body", to=20.0, az=10, **k): return _ride([see(p, size, az, 2, 42), see(p, (SIZES.get(size, size) + to) / 2, az, 18, 46), see(p, to, az, 40, 50)], k)
def scale(p, az=12, **k): return _ride([see(p, "face", az, 2, 36), see(p, "body", az, 4, 44), see(p, "far", az, 8, 52), see(p, 46.0, az, 14, 58)], k, ease="in")
def spiral(p, az=-60, turn=300, size="chest", to="far", **k): n = 7; a, b = SIZES.get(size, size), SIZES.get(to, to); return _ride([see(p, a + (b - a) * (i / (n - 1)) ** 1.5, az + turn * i / (n - 1), -12 + 30 * i / (n - 1), 46, z=3.4) for i in range(n)], k)


# ---- round
def circle(p, size="chest", az=-90, turn=180, el=3, fov=40, **k): n = max(4, int(abs(turn) / 40) + 2); return _ride([see(p, size, az + turn * i / (n - 1), el, fov) for i in range(n)], k, ease="lin")
def turn(p, size="chest", to="face", side=1, **k): a, b = SIZES.get(size, size), SIZES.get(to, to); return _ride([see(p, a + (b - a) * i / 4, side * (172 - 166 * i / 4), 4, 40, z=4.1) for i in range(5)], k)


# ---- fast
def crash(p, size="body", to="eye", az=4, **k): return _go(see(p, size, az, 2, 50), see(p, to, az, 0, 40), k, ease="in", hand=.3)
def snap(p, at=.5, size="body", to="face", az=8, el=2, **k): a, b = see(p, size, az, el, 46), see(p, to, az, el, 46); d = math.dist(a[0], a[1]); h = SIZES.get(to, to) * _p(p)[2]; return _go(a, (a[0], b[1], round(2 * math.degrees(math.atan(h / 2 / d)), 2)), k, whip=at, hand=.25)
def whip(a, b, at=.6, size="face", az=35, **k): x = see(a, size, az, 2, 40); t = aim(b, "face"); return _go(x, (x[0], t, max(12, min(55, 2 * math.degrees(math.atan(SIZES["chest"] * _p(b)[2] / 2 / math.dist(x[0], t)))))), k, whip=at, hand=.25)
def fly(p, to="face", az=40, **k): return _ride([see(p, 90.0, az, 34, 54), see(p, 42.0, az * .8, 26, 54), see(p, 16.0, az * .4, 10, 50), see(p, "chest", az * .1, 3, 42), see(p, to, 4, 1, 36)], k, ease="out", rolls=[-10, 6, -5, 2, 0], hand=.3)
def vertigo(p, size="face", az=4, wide=True, **k): f = (18, 26, 40, 62); return _ride([see(p, size, az, 0, x) for x in (f if wide else f[::-1])], k, hand=.05)


# ---- together
def over(a, b, side=1, near=3.2, **k):
    """Over the shoulder of a at b."""
    (x, y, h), _, s = _p(a); t = aim(b, "chest"); w = math.atan2(t[1] - y, t[0] - x); f = lambda n, u: (round(x - math.cos(w) * n * s + math.sin(w) * side * u * s, 3), round(y - math.sin(w) * n * s - math.cos(w) * side * u * s, 3), round(h + 5.1 * s, 3)); big = _p(b)[2] * 9 / max(1, math.dist((x, y), t[:2])); v = max(24, min(58, 2 * math.degrees(math.atan(big / 2))))
    return _go((f(near + 1.6, 1.7), t, v + 3), (f(near, 1.5), t, v), k, focus=t)
def eyes(a, b, **k): x = aim(a, "eye"); t = aim(b, "face"); w = math.atan2(t[1] - x[1], t[0] - x[0]); g = (x[0] + math.cos(w) * .9 * _p(a)[2], x[1] + math.sin(w) * .9 * _p(a)[2], x[2]); return _go((g, aim(b, "body"), 50), (g, t, 42), k, hand=.5)
def two(a, b, side=1, el=3, **k):
    p, q = aim(a, "chest"), aim(b, "chest"); m = [(u + v) / 2 for u, v in zip(p, q)]; w = math.atan2(q[1] - p[1], q[0] - p[0]) + side * math.pi / 2; wide = math.dist(p, q) + 4 * max(_p(a)[2], _p(b)[2]); d = wide / (2 * math.tan(math.radians(50) / 2) * 9 / 16)
    f = lambda n: (round(m[0] + math.cos(w) * n, 3), round(m[1] + math.sin(w) * n, 3), round(max(1, m[2] + math.sin(math.radians(el)) * n), 3)); return _go((f(d * 1.08), tuple(m), 50), (f(d), tuple(m), 50), k)
def follow(p, to, size="body", az=150, el=8, **k): return _go(see(p, size, az, el, 44), see(p, size, az, el, 44, at=to), k, ease="lin", hand=.45)
def lead(p, to, size="chest", az=14, el=2, **k): return _go(see(p, size, az, el, 42), see(p, size, az, el, 42, at=to), k, ease="lin", hand=.35)


# ---- hidden
def peek(p, size="far", az=35, **k): a, b = see(p, size, az, 2, 34), see(p, size, az - 7, 2, 32); return _go(a, b, k, ease="lin", hand=.55)
MOVES = "push pull hold slide tilt low high top rise scale spiral circle turn crash snap whip fly vertigo over eyes two follow lead peek".split()
