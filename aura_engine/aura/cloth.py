"""Blender side of motion.cloth(): bends coats, capes, skirts and hair a little for every picture. The numbers come from the bake ("cloth" of each person)."""
import math
import bpy
import numpy as np
#            height where the cloth starts to swing (studs from the middle of the chest), cape on the back?
HEM = dict(nox=-1.05, rook=-1.0, tomas=-1.05, kiko=-1.0, king=-1.05, drip=-1.05, bram=-1.2)


class Cloth:
    def __init__(self, who, rig):
        self.parts = []; bpy.context.view_layer.update(); J = rig["joints"]
        for part in ("Torso", "Head"):
            stop = {o for q, j in J.items() if q != part for o in [j] + list(j.children_recursive)} if part == "Torso" else set(); inv = J[part].matrix_world.inverted()
            for o in J[part].children_recursive:
                if o.type != "MESH" or o in stop or not o.data.vertices: continue
                n = len(o.data.vertices); c = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", c); c = c.reshape(-1, 3); M = np.array(inv @ o.matrix_world, np.float32); p = c @ M[:3, :3].T + M[:3, 3]
                if part == "Torso":
                    d = np.clip(HEM.get(who, -1.05) - p[:, 2], 0, None)
                    if who == "rook": cape = p[:, 1] < -.62 - .11 * np.clip((.95 - p[:, 2]) / .53, 0, None) + .13; d = np.where(cape, np.clip(.75 - p[:, 2], 0, None) * .8, d)
                else:
                    if not o.name.lower().startswith("acc") and "access" not in o.name.lower(): continue
                    r = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2 + (p[:, 2] - .55) ** 2); d = np.clip((r - .74) / .6, 0, 1.3)
                if d.max() < .05: continue
                if o.data.users > 1: o.data = o.data.copy()
                hip = np.clip((-1.0 - p[:, 2]) / .35, 0, 1) if part == "Torso" else np.zeros(n)
                if part == "Torso" and who == "rook": hip = np.where(cape, 0, hip)
                self.parts.append((o, part, p, d, np.linalg.inv(M), p[:, 0] * 2.1 + p[:, 1] * 1.3, hip * hip * (3 - 2 * hip)))
        print("CLOTH", who, [(o.name, part, len(p), round(float(d.max()), 2)) for o, part, p, d, *_ in self.parts])

    def set(self, v, t):
        if not v: v = (0, 0, 0, 0, 0)
        f, s, air, hf, hs = v[:5]; lb, rb = v[5:7] if len(v) > 5 else (0, 0)
        for o, part, p, d, B, ph, hip in self.parts:
            q = p.copy()
            if part == "Torso":
                k = np.minimum(1, d / 1.0) ** .7; a, b = np.radians(f) * k, np.radians(s) * k; r = np.sqrt(p[:, 0] ** 2 + p[:, 1] ** 2) + 1e-4; wave = (.035 + .10 * air) * d * np.sin(ph * 2 + d * 2.2 - t * (5 + 5 * air)); out = d * .20 * air + wave
                q[:, 0] += np.sin(b) * d + p[:, 0] / r * out; q[:, 1] += np.sin(a) * d + p[:, 1] / r * out; q[:, 2] += d * (1 - np.cos(a) * np.cos(b)) + d * .10 * air
                if lb or rb:          # sitting, lying, kneeling: the coat goes round the hips with the legs (left leg = -x)
                    x = np.clip(p[:, 0] / .7 + .5, 0, 1); x = x * x * (3 - 2 * x); g = np.radians(lb + (rb - lb) * x) * hip; c, n = np.cos(g), np.sin(g); y, z = q[:, 1].copy(), q[:, 2] + 1.0
                    q[:, 1] = c * y - n * z; q[:, 2] = n * y + c * z - 1.0
            else: k = d * .55; q[:, 1] += np.radians(hf) * k + .018 * d * np.sin(ph * 2 - t * 3.1) + .05 * air * d; q[:, 0] += np.radians(hs) * k; q[:, 2] += .10 * air * d * (1 + .5 * np.sin(ph * 3 + t * 9))
            o.data.vertices.foreach_set("co", (q @ B[:3, :3].T + B[:3, 3]).astype(np.float32).ravel()); o.data.update()
