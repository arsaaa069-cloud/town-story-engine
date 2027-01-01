"""5-second (120 frames @ 24 FPS) city smoke-test for the Aura Engine Tsumazi dynamics stack:
  Shot 1 (40f / 1.667s): drone flythrough C.fly() with tilt rolls onto Nox on the city street
  Shot 2 (40f / 1.667s): snappy whip-pan dialogue C.whip() with bendable elbows (bend.py) + LAG
  Shot 3 (40f / 1.666s): orbiting C.circle() around Kiko with real shakes.json shake + lens + film_look
"""
from base import *
import camera as C

WORLD = "street"
LINES = []

# Two pre-built BENDY characters (bend.py automatically bends elbows & knees!)
N_BASE = nox(at=(-1.4, 5.2, 0.0), yaw=158, scale=0.92, face="nox_calm", pose=REST, pow=P(rim=0.55))
K_BASE = kiko(at=(1.6, 3.8, 0.0), yaw=-152, scale=0.86, face="kiko_calm", pose=REST, pow=P(rim=0.35))

SHOTS = [
    # Shot 1: 40 frames — FPV-style drone flythrough with dynamic rolls descending into the street
    dict(
        name="fly_in",
        dur=40 / 24,
        who=dict(
            nox=N_BASE,
            kiko=K_BASE,
        ),
        aura=dict(rain=2, dim=0.12),
        **C.fly(N_BASE, to="chest", az=36, hand=0.22),
    ),
    # Shot 2: 40 frames — snappy whip-pan between Nox & Kiko with bendable elbows, POINT gesture & LAG
    dict(
        name="whip_talk",
        dur=40 / 24,
        who=dict(
            nox=nox(
                at=(-1.4, 5.2, 0.0),
                yaw=158,
                scale=0.92,
                face="nox_talk",
                pose=REST,
                pow=P(rim=0.65, eyes=0.35),
                to=dict(pose=POINT, face="nox_smirk"),
                when=0.18,
                feel="snap",
            ),
            kiko=kiko(
                at=(1.6, 3.8, 0.0),
                yaw=-152,
                scale=0.86,
                face="kiko_calm",
                pose=REST,
                pow=P(rim=0.45),
                to=dict(pose=WIDE, face="kiko_wow"),
                when=0.58,
                feel="snap",
            ),
        ),
        aura=dict(rain=2, dim=0.18),
        **C.whip(N_BASE, K_BASE, at=0.45, size="face", az=30),
    ),
    # Shot 3: 40 frames — orbiting circle + real recorded shake from shakes.json ("walk")
    dict(
        name="circle_shake",
        dur=40 / 24,
        who=dict(
            nox=nox(
                at=(-1.4, 5.2, 0.0),
                yaw=158,
                scale=0.92,
                face="nox_smirk",
                pose=POINT,
                pow=P(rim=0.55),
            ),
            kiko=kiko(
                at=(1.6, 3.8, 0.0),
                yaw=-152,
                scale=0.86,
                face="kiko_wow",
                pose=WIDE,
                pow=P(rim=0.85, eyes=0.45),
            ),
        ),
        aura=dict(rain=2, dim=0.22),
        **C.circle(K_BASE, size="chest", az=-28, turn=85, el=4, real=("walk", 0.75)),
    ),
]

T, DUR = starts(SHOTS)
AURA = dict(
    duration=DUR,
    bright=1.15,
    lens=True,
    lines=[],
    fx=[
        dict(kind="glint", at=T["whip_talk"] + 0.16, dur=0.26, center=[0.42, 0.38], size=0.08, color="#b89cff"),
        dict(kind="flash", at=T["circle_shake"], dur=0.12),
    ],
)
