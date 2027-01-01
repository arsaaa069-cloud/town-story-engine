"""Everybody Bows. A short example of a whole film file: words, shots, music, sounds, effects."""
from base import *
WORLD = "square"
LINES = [("narrator", "In this town, everybody bows to the Iron King."),
         ("king", "Bow."),
         ("nox", "I can't."),
         ("king", "Bow!"),
         ("nox", "If I bow, | they wake up."),
         ("king", "Who... are they?"),
         ("nox", "Everyone you forgot."),
         ("narrator", "Now the king bows first.")]
V = lengths(__file__, LINES)
N = lambda **k: nox(**{**dict(at=(0, 5, 0)), **k}); K = king_steps; DARK = square(dim=.7, shades=40, eclipse=1)
SHOTS = [
    dict(name="town", dur=V[0] * .55 + .4, ease="io", hand=.25, path=[((-9, 30, 12), (0, -14, 6), 56), ((-4, 24, 6), (0, -14, 7), 54), ((-1.5, 17, 3.4), (0, -14, 7.5), 52)], who=dict(nox=N(), king=K()), aura=square()),
    dict(name="boy", dur=V[0] * .45 + .5, ease="lin", hand=.15, cam=((1.0, -2.4, 3.0), (.1, 5, 3.3), 40), cam2=((.6, -1.2, 3.2), (.1, 5, 3.5), 37), who=dict(nox=N(), king=K()), aura=square()),
    dict(name="bow", dur=V[1] + .7, ease="out", hand=.35, punch=[(.1, .9)], cam=((3.0, -5.0, 5.2), (0, -21, 11.0), 46), cam2=((1.8, -8.0, 6.4), (0, -21, 11.6), 42), who=dict(nox=N(), king=K(face="king_shout", to=dict(pose=POINT))), aura=square()),
    dict(name="cant", dur=V[2] + .9, ease="io", hand=.12, cam=((-1.0, .0, 3.8), (0, 5, 3.9), 34), cam2=((-.7, .6, 3.8), (0, 5, 3.95), 32), who=dict(nox=N(face="nox_talk", to=dict(face="nox_calm")), king=K()), aura=square()),
    dict(name="roar", dur=V[3] + 1.0, ease="out", hand=.7, shake=.08, shake2=.02, punch=[(.12, 1.6)], roll=-5, roll2=5, cam=((-2.5, -7.5, 5.0), (0, -21, 11.2), 48), cam2=((-1.4, -10.5, 7.0), (0, -21, 12.0), 50), who=dict(nox=N(), king=K(face="king_shout", to=dict(pose=ROAR))), aura=square()),
    dict(name="warn", dur=V[4] + 1.0, ease="lin", hand=.1, cam=((.9, -.2, 3.4), (0, 5, 3.7), 36), cam2=((.5, 1.0, 3.6), (0, 5, 3.9), 32), who=dict(nox=N(face="nox_talk", to=dict(face="nox_closed", pose=LOW))), aura=square(), aura2=square(dim=.45)),
    dict(name="wake", dur=3.0, ease="io", hand=.3, punch=[(.05, 2.0)], cam=((.4, -4.6, 1.4), (0, 5, 4.2), 50), cam2=((0, -9.5, 1.6), (0, 14, 6.6), 60), focus=(0, 5, 3), who=dict(nox=N(face="nox_power", pose=WIDE, pow=P(rim=1, eyes=1, flame=.8, rise=.8, bolt=.5), still=1)), aura=DARK),
    dict(name="kneel", dur=2.6, ease="io", hand=.2, cam=((-9.5, 9, 7.0), (1.5, -10, 2.6), 50), cam2=((-7.5, 12, 8.0), (1.5, -10, 3.6), 54), who=dict(nox=N(pose=WIDE, face="nox_power", pow=P(rim=1, flame=.7)), king=K(face="king_shock", pose=BACKOFF)), aura=dict(DARK, sword=0, kneel=0), aura2=dict(DARK, sword=1, kneel=1)),
    dict(name="who", dur=V[5] + .8, ease="lin", hand=.25, roll=-3, roll2=3, cam=((2.6, -8.5, 7.4), (0, -21, 11.4), 40), cam2=((1.6, -10.5, 7.8), (0, -21, 11.6), 38), who=dict(nox=N(), king=K(face="king_beg", pose=BACKOFF, shiver=.6)), aura=DARK),
    dict(name="forgot", dur=V[6] + 1.0, ease="io", hand=.1, cam=((-.9, .3, 3.7), (0, 5, 3.9), 34), cam2=((-.6, 1.0, 3.7), (0, 5, 3.95), 31), who=dict(nox=N(face="nox_power_talk", pow=P(rim=1, eyes=1, flame=.3))), aura=DARK),
    dict(name="first", dur=V[7] + 1.0, ease="lin", hand=.2, cam=((0, 16, 3.0), (0, -20, 8.0), 48), cam2=((0, 21, 5.0), (0, -20, 7.6), 50), focus=(0, 5, 3), who=dict(nox=N(pow=P(rim=.8, flame=.3)), king=K(face="king_beg", pose=REST, to=dict(pose=dict(LEAN, Torso=(-38, 0, 0), Head=(-26, 0, 0)), feel="heavy"))), aura=dict(DARK, kneel=1, sword=1)),
]
T, DUR = starts(SHOTS); X = T["wake"]
AURA = dict(duration=DUR, bright=1.12,
    lines=[line(LINES, 0, .25), line(LINES, 1, T["bow"] + .15, gain=1.3), line(LINES, 2, T["cant"] + .35), line(LINES, 3, T["roar"] + .1, fx="roar", gain=1.6), line(LINES, 4, T["warn"] + .3),
           line(LINES, 5, T["who"] + .2, fx="small", style="friend"), line(LINES, 6, T["forgot"] + .3, fx="dark"), line(LINES, 7, T["first"] + .3)],
    # the music turns exactly at these seconds, always in this order (words: story-file.md)
    score=dict(start=0, reveal=T["boy"], march=T["bow"], stops=[(T["cant"], T["roar"])], stabs=[T["bow"]], roar=T["roar"], quiet=T["warn"], okay=T["warn"] + .8, click=T["warn"] + 1.2, open=X - .5, sky=X, please=T["who"], fall=T["forgot"], crash=T["forgot"] + .1, walk=T["first"], sky_line=T["first"] + .4),
    sound=[S("boom", T["bow"] + .1, .6), S("metal_heavy", T["bow"], .4, pitch=.5, wet=.4), S("boom", T["roar"] + .1, 1.0), S("thunder_short", T["roar"] + .1, .7), S("suck", X, .8), S("boom", X + .02, 1.4, wet=.4), S("tear", X, .6, wet=.4),
           S("hum", X + .2, .4, len=6, fade=1.5, fadein=.8)] + [S("metal_heavy", T["kneel"] + a, .3, pitch=.6 + a * .1, wet=.4, pan=a - 1) for a in (.4, .8, 1.1, 1.6)],
    fx=[dict(kind="flash", at=T["roar"] + .1, dur=.12), dict(kind="ink", at=X - .12, dur=.12, center=[.5, .45]), dict(kind="flash", at=X, dur=.2), dict(kind="ring", at=X, dur=.7, center=[.5, .62], size=.9, color="#b99cff")])
