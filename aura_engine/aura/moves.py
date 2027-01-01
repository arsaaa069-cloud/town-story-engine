"""Ready-made shots, taken from the finished Nox film. They fit every hero and villain.

    from base import *; from moves import *
    M = Moves("kai", "morrow");  SHOTS = [M.drone(5), M.hero(2.2), M.order(V[1] + .8), M.answer(V[2] + 1), ...]

Hero at (0, 6, 0), villain at (0, -20, 0). Every move gives one shot (a dict): change anything afterwards, M.hero(2, roll=4, aura=M.air(sun=.2)).
Moves marked * need WORLD = "war" (the army on the hills). The other ones also work on "dusk", "night" and "storm".
  the start      drone* high over the army down to the villain's face | hero who is this? calm, slow, close | back the small hero from behind, the giant in front
  the demand     order the villain points and hits | answer the hero's face, one or two words | force* burning chains fly at the hero | pull* the hero holds against them
  the turn       hand* very close: the closed hand opens | still eyes shut, nothing moves | hit the power comes out
  the big part   flight* through the hero's own army that rises | reveal* both armies from above | wide the hero under the own sign, each picture wider
  the end        fear the villain's face, trembling | calm back to quiet, the last look"""
from base import *
from hills import hill
FIST = {"Right Arm": (6, 0, -8), "Right Elbow": 14, "Left Arm": (6, 0, 8), "Left Elbow": 14}; LOOM = {"Torso": (-9, 0, 0), "Head": (7, 0, 0), "Right Arm": (20, 0, -26), "Left Arm": (20, 0, 26)}
ORDER = {"Torso": (-11, -8, 0), "Head": (8, 5, 0), "Right Arm": (84, 0, -6), "Right Elbow": 10, "Left Arm": (-6, 0, 24), "Left Elbow": 30}; SLAM = {"Torso": (-15, 6, 0), "Head": (10, 0, 0), "Right Arm": (58, 0, 20), "Right Elbow": 62, "Left Arm": (30, 0, 34), "Left Elbow": 40}
YANK = {"Torso": (6, 22, 0), "Head": (2, -14, 0), "Right Arm": (74, 0, -16), "Right Elbow": 74, "Left Arm": (24, 0, 34), "Left Elbow": 60}; BRACE = [{**FIST, "Torso": (-10, 3, 0), "Head": (9, 0, 0)}, {**FIST, "Torso": (-14, 6, 0), "Head": (13, -3, 0)}, {**FIST, "Torso": (-17, -6, 0), "Head": (16, 4, 0)}]
SHOW = {"Right Arm": (44, 0, -10), "Right Elbow": 98, "Left Arm": (8, 0, 8), "Left Elbow": 14, "Torso": (2, 0, 0), "Head": (8, -8, 0)}; RISE = {"Right Arm": (40, 0, -24), "Right Elbow": 104, "Left Arm": (40, 0, 24), "Left Elbow": 104, "Torso": (8, 0, 0), "Head": (2, 0, 0)}; LIFT = {"Right Arm": (66, 0, -62), "Right Elbow": 34, "Left Arm": (66, 0, 62), "Left Elbow": 34, "Torso": (8, 0, 0), "Head": (6, 0, 0)}
REEL = {"Torso": (14, 8, 0), "Head": (2, -6, 0), "Right Arm": (52, 0, -40), "Right Elbow": 60, "Left Arm": (64, 0, 30), "Left Elbow": 70}; AFRAID = {"Torso": (13, -6, 0), "Head": (-2, 6, 0), "Left Arm": (64, 0, 8), "Left Elbow": 34, "Right Arm": (40, 0, -34), "Right Elbow": 70}


def tremble(t0, t1, pose, n=.11):
    return [(round(t0 + i * n, 3), dict(pose=dict(pose, **{"Left Arm": (pose["Left Arm"][0] + (2.6 if i % 2 else -2.6), 0, pose["Left Arm"][2] + (1.5 if i % 3 else -2)), "Head": (pose["Head"][0], pose["Head"][1] + (1.2 if i % 2 else -1.2), 0)}), feel="soft")) for i in range(max(0, int((t1 - t0) / n)))]


class Moves:
    def __init__(self, hero, villain, power=None):
        f = lambda n, *e: next((x for x in (n + "_" + q for q in e) if os.path.exists(H + "/faces/%s.png" % x)), n + "_calm"); self.h, self.v = hero, villain
        mk = lambda n, old: (lambda **k: one(n, **k)) if os.path.exists(H + "/people/%s/card.json" % n) else old; self._h, self._v = mk(hero, globals().get(hero)), mk(villain, globals().get(villain)); self.power = power or P(rim=1, eyes=1, flame=.75, rise=1, crack=1, bolt=.6)
        self.F = dict(calm=f(hero, "calm"), talk=f(hero, "talk", "calm_talk"), look=f(hero, "look", "awake"), closed=f(hero, "closed"), smirk=f(hero, "smirk", "smile"), power=f(hero, "power")); self.G = dict(calm=f(villain, "calm", "glare"), talk=f(villain, "shout"), glare=f(villain, "angry", "glare"), shock=f(villain, "shocked", "scared", "shock"), dread=f(villain, "afraid", "dread"), dread_talk=f(villain, "afraid_talk", "dread_talk")); self.hand_ = {}

    def H_(self, **k): return {self.h: self._h(**{**dict(pose=FIST, pow=P(rim=.12), face=self.F["calm"], say=(self.F["talk"], k.get("face", self.F["calm"]))), **k})}
    def V_(self, **k): return {self.v: self._v(**{**dict(pose=LOOM, pow=P(rim=.05), face=self.G["glare"], say=(self.G["talk"], self.G["glare"])), **k})}
    def air(self, **k): return {**dict(rain=2, dust=1, embers=1, beams=1), **self.hand_, **k}
    def _s(self, name, dur, k, **d): return {**dict(d, name=name, dur=dur), **k}

    # ---- the start
    def drone(self, dur=5.0, **k):
        g = lambda x, y, z: (x, y, hill(x, y) + z)
        return self._s("drone", dur, k, ease="lin", hand=.35, path=[(g(36, -372, 58), g(2, -222, 0), 56), (g(27, -300, 34), g(4, -150, 0), 57), (g(13, -222, 13), g(9, -130, 3), 58), (g(9.2, -160, 5), g(9, -84, 5.5), 62), (g(8.8, -104, 3.9), g(9, -40, 6), 64), (g(10, -56, 4.8), g(6, -18, 12), 62), ((17, -25, 13), (1, -19, 14.8), 58), ((16.5, -1.5, 20.5), (0, -21, 14.6), 56), ((3.2, 3.6, 18.4), (0, -19.6, 15.9), 43)],
                       rolls=[-4, -9, -3, 3, -4, -14, -16, -7, 0], punch=[(dur * .85, .5)], who={**self.H_(), **self.V_(pose=KREST, keys=[(dur * .78, dict(pose=LOOM, feel="heavy"))])}, aura=self.air(kkey=1, nkey=.6), still=.97)
    def hero(self, dur=2.2, **k): return self._s("hero", dur, k, ease="io", hand=.3, cam=((3.0, .2, 2.2), (.55, 6, 2.5), 33), cam2=((1.1, -1.4, 3.4), (0, 6, 3.7), 40), who=self.H_(keys=[(dur * .65, dict(face=self.F["look"], feel="soft"))]), aura=self.air(nkey=1, dust=.8, sun=.32), still=.8)
    def back(self, dur=2.5, **k): return self._s("back", dur, k, ease="io", hand=.25, cam=((2.6, 20, 4.2), (-.4, -20, 8.6), 46), cam2=((2.0, 17.5, 4.6), (-.4, -20, 9.0), 43), focus=(0, 6, 4), who={**self.H_(), **self.V_()}, aura=self.air(kkey=1, nkey=.5))

    # ---- the demand
    def order(self, dur=3.0, **k): return self._s("order", dur, k, ease="out", hand=.5, cam=((-12, 8, 18.5), (.8, -20, 13.4), 58), cam2=((-4.4, 2.8, 18), (0, -19.6, 15), 50), roll=-5, roll2=2, punch=[(dur * .43, 1.0), (dur * .6, .5)], who=self.V_(keys=[(.10, dict(pose=ORDER, feel="heavy")), (dur * .38, dict(pose=SLAM, feel="hit"))]), aura=self.air(kkey=1.1), still=.62)
    def answer(self, dur=1.6, **k): return self._s("answer", dur, k, ease="io", hand=.22, cam=((-1.9, .3, 4.7), (.05, 6, 4.5), 30), cam2=((-1.5, .9, 4.7), (.05, 6, 4.55), 27), who=self.H_(keys=[(.3, dict(pose=dict(FIST, Head=(6, 5, 0)), feel="soft"))]), aura=self.air(nkey=1, dust=.8, sun=.32), still=.45)
    def force(self, dur=2.2, at=1.08, t0=0.0, **k):
        """t0 = the film second when this shot starts: the chains leave the villain's fist `at` seconds later."""
        a = self.air(kkey=1.1, nkey=.5, throw=round(t0 + at, 3)); return self._s("force", dur, k, ease="out", hand=.5, cam=((2.3, 19.5, 5.6), (-.4, -20, 8.4), 46), cam2=((1.9, 17, 5), (-.4, -20, 8.8), 43), roll=3, roll2=-3, punch=[(at + .02, 1.3)], who={**self.H_(keys=[(at + .32, dict(pose=BRACE[0], feel="hit"))]), **self.V_(keys=[(.10, dict(pose=SLAM, feel="heavy")), (at - .1, dict(pose=ORDER, feel="hit", pow=P(rim=.4, eyes=1, rise=.6, bolt=.3)))])}, aura=a, still=.8)
    def pull(self, dur=2.0, **k): return self._s("pull", dur, k, ease="out", hand=.6, shake=.10, shake2=.22, cam=((-6, .2, 1.5), (.5, 5.2, 3.3), 46), cam2=((-4.9, .9, 1.8), (.4, 5.4, 3.5), 42), roll=-4, roll2=4, punch=[(.02, .8), (dur * .31, .8), (dur * .62, 1.1)], who={**self.H_(pose=BRACE[0], pow=P(rim=.2), keys=[(dur * .3, dict(pose=BRACE[1], feel="hit")), (dur * .61, dict(pose=BRACE[2], feel="hit", pow=P(rim=.4, crack=.3), face=self.F["look"]))]), **self.V_(pose=YANK)}, aura=self.air(nkey=.9, sun=.32, chain=1, tight=.7), aura2=self.air(nkey=.9, sun=.3, chain=1, tight=1), still=.6)

    # ---- the turn
    def hand(self, dur=3.2, t0=0.0, chained=False, **k):
        """t0 = the film second when this shot starts. The hand comes up at a third of the shot and opens at two thirds."""
        up, op = dur * .22, dur * .62; self.hand_ = dict(slide=round(t0 + up, 3), open=round(t0 + op, 3), roll=62); ch = dict(chain=1, tight=1) if chained else {}
        return self._s("hand", dur, k, ease="io", hand=.15, path=[((3.3, 1.0, 2.5), (1.25, 6, 2.3), 27), ((3.0, .8, 3.0), (1.2, 5.6, 2.8), 25), ((2.8, .4, 3.9), (1.15, 5.2, 3.5), 26), ((2.5, -.2, 4.6), (1.05, 5.0, 4.0), 30)], who=self.H_(face=self.F["closed"], pow=P(rim=.35), keys=[(up, dict(pose=SHOW, feel="soft", pow=P(rim=.45))), (op, dict(pow=P(rim=.6), face=self.F["look"], feel="soft"))]), aura=self.air(nkey=.75, sun=.22, rain=1 if k.get("rain") else 2, **(dict(ch, melt=-.35) if ch else {})), aura2=self.air(nkey=.6, sun=.1, **(dict(ch, melt=1.6) if ch else {})), still=.85)
    def still(self, dur=1.0, **k): return self._s("still", dur, k, ease="lin", hand=.05, cam=((.25, 1.2, 4.55), (0, 6, 4.5), 22), cam2=((.2, 1.5, 4.55), (0, 6, 4.5), 20.5), who=self.H_(face=self.F["closed"], still=1, pow=P(rim=.3)), aura=self.air(nkey=.6, sun=.12, dust=.3, dim=.6))
    def hit(self, dur=1.0, **k): return self._s("hit", dur, k, ease="out", hand=.3, shake=.20, shake2=.05, punch=[(.02, 2.0)], cam=((.9, -2.6, 2.7), (0, 6, 3.9), 44), cam2=((.35, -.2, 3.9), (0, 6, 4.45), 34), who=self.H_(pose=RISE, face=self.F["power"], say=None, still=1, pow=dict(self.power, ring=.02), keys=[(.08, dict(feel="soft", pow=dict(self.power, ring=.8)))]), aura=self.air(sun=.08, nkey=.9, dim=.5), still=.9)

    # ---- the big part
    def flight(self, dur=4.4, t0=0.0, **k):
        """t0 = the film second when this shot starts: the army rises then and stays (M.hand_ remembers it) until sink=second."""
        self.hand_ = dict(self.hand_, shades=round(t0 + .02, 3)); a = dict(sun=.16, nkey=.7, embers=.4, dust=0)
        return self._s("flight", dur, k, ease="lin", hand=.35, shake=.16, shake2=.06, punch=[(.02, 1.6), (.9, .7), (1.7, .7), (2.6, .9), (3.1, .9)], rolls=[-3, 4, 7, -6, 5, -2, 0], path=[((3.2, -4, 2), (-.2, 8, 4), 50), ((2.9, 4, 5.9), (.3, 15, 4.2), 52), ((.6, 13, 2.7), (-.5, 26, 4), 54), ((-.55, 25, 1.7), (.6, 38, 4.3), 54), ((.5, 38, 1.7), (-.5, 51, 4.5), 54), ((0, 51, 3), (0, 70, 7.5), 56), ((0, 62, 8), (1, 104, 17), 58)],
                       who=self.H_(pose=RISE, face=self.F["power"], say=None, pow=self.power, still=1, keys=[(.02, dict(pose=LIFT, feel="heavy"))]), aura=self.air(fly=-.15, **a), aura2=self.air(fly=1.7, **a), still=.95)
    def reveal(self, dur=2.4, **k): return self._s("reveal", dur, k, ease="io", hand=.35, shake=.10, shake2=.04, punch=[(.02, .8)], cam=((-17, -50, 43), (8, 42, 9), 57), cam2=((-17, -58, 51), (8, 46, 8), 57), who={**self.H_(pose=LIFT, face=self.F["power"], say=None, still=1, pow=self.power), **self.V_(pose=REEL, face=self.G["dread"], say=(self.G["dread_talk"], self.G["dread"]))}, aura=self.air(sun=.16, nkey=.7, kkey=.8, embers=.4, dust=0), still=.8)
    def wide(self, dur=2.4, **k): return self._s("wide", dur, k, ease="io", hand=.3, cam=((.4, -4.6, 1.4), (0, 6, 4.2), 50), cam2=((0, -10.5, 1.6), (0, 14, 7.5), 62), focus=(0, 6, 3), who=self.H_(pose=RISE, face=self.F["power"], say=None, still=1, pow=dict(self.power, sign=1)), aura=self.air(dim=.8, nkey=.5, sun=.2), still=.8)

    # ---- the end
    def fear(self, dur=2.2, **k): return self._s("fear", dur, k, ease="out", hand=.6, shake=.24, shake2=.03, cam=((3.2, -3, 11.8), (0, -21.5, 14.9), 46), cam2=((1.9, -5, 13.4), (0, -23.6, 15.7), 37), roll=5, roll2=-2, punch=[(.02, 1.2)], who=self.V_(at=(0, -21, 0), pose=LOOM, pow=P(rim=.12), face=self.G["shock"], say=(self.G["dread_talk"], self.G["dread"]), keys=[(.03, dict(at=(0, -23.6, 0), pose=AFRAID, feel="hit")), (.24, dict(face=self.G["dread"]))] + tremble(.75, dur - .1, AFRAID)), aura=self.air(kkey=.9, sun=.3), still=.5)
    def calm(self, dur=3.0, t0=0.0, **k):
        """t0 = the film second when this shot starts. Army and hand go back, the face is as calm as before, one last flash in the eyes."""
        a = dict(sink=round(t0 + dur * .38, 3), back=round(t0 + dur * .2, 3)) if "shades" in self.hand_ else {}
        return self._s("calm", dur, k, ease="io", hand=.3, cam=((-2.7, -7.6, 2.6), (.2, 8, 5), 47), cam2=((-1.3, -2.4, 3.9), (.05, 6, 4.2), 36), who=self.H_(pose=RISE, face=self.F["power"], pow=P(rim=.8, eyes=1, rise=.5, crack=.6), keys=[(dur * .25, dict(pose=FIST, feel="slow", face=self.F["calm"], pow=P(rim=.15))), (dur * .68, dict(face=self.F["smirk"], feel="soft")), (dur * .88, dict(face=self.F["power"], pow=P(rim=.9, eyes=1), feel="snap"))], say=None), aura=self.air(sun=.14, nkey=.7, dust=0, embers=.4, **a), aura2=self.air(sun=.3, nkey=.7, dust=0, embers=.4, **a), still=.3)
