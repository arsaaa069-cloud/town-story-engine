"""The look sheet of one character: front, close, side, back, and with the aura on.   (kit.py character NAME draws it)"""
import os
from base import *
WHO = os.environ.get("LOOK", "nox"); D = json.load(open(H + "/people/%s/card.json" % WHO, encoding="utf8")); BAD = D["role"] == "villain"; Z = D["size"] * (1.0 if BAD else .9); WORLD = "dusk" if BAD else "night"
LEG = dict(slim=1.2, normal=1.06, wide=1.0)[D["build"]] * 2; FACE = (LEG + 2.62) * Z; TOP = FACE + (3.1 if "antlers" in D["head"] else 2.2 if {"horns", "crown", "halo"} & set(D["head"]) else 1.3) * Z; MID = TOP * .5; B = max(10.5, TOP / Z * 2.0); F = "_shout" if BAD else "_smirk"; A = dict(rain=2, num=0, people=0)
C = lambda **k: {WHO: one(WHO, **{**dict(at=(0, 6, 0), yaw=180, scale=Z, pow=P(rim=.3)), **k})}
def cam(d, z, aim, fov, x=0): return dict(cam=((x * Z, 6 - d * Z, z), (0, 6, aim), fov), cam2=((x * Z, 6 - d * Z * .99, z), (0, 6, aim), fov))
SHOTS = [dict(name="front", dur=1, who=C(), aura=A, **cam(B, MID * .95, MID, 36)), dict(name="close", dur=1, who=C(face=WHO + ("_calm" if not BAD else F)), aura=A, **cam(5.0, FACE * .98, FACE * .99, 32, .9)),
         dict(name="side", dur=1, who=C(yaw=128), aura=A, **cam(B, MID * .95, MID, 36)), dict(name="back", dur=1, who=C(yaw=18), aura=A, **cam(B, MID * .95, MID, 36)),
         dict(name="talk", dur=1, who=C(face=WHO + "_talk", yaw=160), aura=A, **cam(4.4, FACE, FACE, 28, -.5)), dict(name="aura", dur=1, who=C(face=WHO + "_power", pose=WIDE, pow=P(rim=1, eyes=1, flame=.8, rise=.9, crack=.5, bolt=.6, sign=1)), aura={**A, "dim": .85}, **cam(B * 1.2, MID * .5, MID * 1.12, 44))]
