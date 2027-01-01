"""Blender side of elbows and knees. The clothes of an arm or a leg are one mesh; it is bent like a hose round a short arc, so nothing tears.
The numbers come from the bake: "bend" of a person = [left elbow, right elbow, left knee, right knee] in degrees (all positive; elbows bend forward, knees backward)."""
import math
import bmesh
import bpy
import numpy as np
LIMBS = ("Left Arm", "Right Arm", "Left Leg", "Right Leg"); HINGE = {"Arm": (.08, .20), "Leg": (.12, .25)}          # height of the joint from the middle of the limb, half length of the arc


def curve(p, deg, z0, w):
    """Points of a limb (n, 3) with the part below the joint turned by deg (+ = forward)."""
    if abs(deg) < .01: return p
    th = math.radians(deg); R = 2 * w / th; top = z0 + w; s = np.clip(top - p[:, 2], 0, None); f = np.minimum(s / (2 * w), 1) * th; rest = np.clip(s - 2 * w, 0, None); c, n = np.cos(f), np.sin(f); q = p.copy(); y = p[:, 1]
    q[:, 1] = R * (1 - c) + rest * n + y * c; q[:, 2] = np.where(s > 0, top - R * n - rest * c + y * n, p[:, 2]); return q


class Bend:
    def __init__(self, rig):
        self.limbs, self.last = [], None; bpy.context.view_layer.update()
        for i, part in enumerate(LIMBS):
            z0, w = HINGE[part[-3:]]; P = rig["parts"][part]; inv = P.matrix_world.inverted()
            hinge = bpy.data.objects.new("bend_a", None); hand = bpy.data.objects.new("bend_b", None); [rig["collection"].objects.link(o) for o in (hinge, hand)]; hinge.parent = P; hand.parent = hinge          # things in the hand hang on `hand`
            for o in [o for o in P.children if o.type == "MESH" and o.get("gear")]:
                M = inv @ o.matrix_world; bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(M)
                for z in np.linspace(z0 - w, z0 + w, 9): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, float(z)), plane_no=(0, 0, 1), dist=1e-4)
                bm.transform(M.inverted()); me = o.data.copy(); bm.to_mesh(me); bm.free(); o.data = me; n = len(me.vertices); c = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c); A = np.array(M, np.float64); self.limbs.append((i, part, o, c.reshape(-1, 3).astype(np.float64) @ A[:3, :3].T + A[:3, 3], np.linalg.inv(A), hinge, hand, z0, w))
        print("BEND", [(x[2].name, len(x[3])) for x in self.limbs])

    def set(self, v):
        v = tuple(v or (0, 0, 0, 0))
        if v == self.last: return
        self.last = v
        for i, part, o, p, B, hinge, hand, z0, w in self.limbs:
            a = v[i] * (1 if part.endswith("Arm") else -1); o.data.vertices.foreach_set("co", (curve(p, a, z0, w) @ B[:3, :3].T + B[:3, 3]).astype(np.float32).ravel()); o.data.update()
            e = curve(np.array([[0, 0, z0 - w]]), a, z0, w)[0]; hinge.location = e; hinge.rotation_euler = (math.radians(a), 0, 0); hand.location = (0, 0, w - z0)
