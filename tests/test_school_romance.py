"""Tests for the `school_romance` pipeline (`ep01_warm_can`) without breaking `yellow_umbrella`."""
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for rel in ("blender", "scripts", os.path.join("bounce", "render")):
    p = os.path.join(ROOT, rel)
    if p not in sys.path:
        sys.path.insert(0, p)

import build_sr_characters  # noqa: E402
import char_kit  # noqa: E402
import post_sr_assemble  # noqa: E402


class TestSchoolRomancePipeline(unittest.TestCase):
    def test_style_notes_coexistence(self):
        sr_path = os.path.join(ROOT, "style_notes.md")
        yu_path = os.path.join(ROOT, "STYLE_NOTES.md")
        self.assertTrue(os.path.isfile(sr_path))
        self.assertTrue(os.path.isfile(yu_path))
        with open(sr_path, encoding="utf-8") as f:
            sr_txt = f.read()
        with open(yu_path, encoding="utf-8") as f:
            yu_txt = f.read()
        self.assertIn("Cycles", sr_txt)
        self.assertIn("OpenImageDenoise", sr_txt)
        self.assertIn("Soft R6", sr_txt)
        self.assertIn("BLENDER_EEVEE_NEXT", yu_txt)

    def test_layered_faces_1024_rgba(self):
        faces_root = os.path.join(ROOT, "assets", "faces_school_romance")
        for ch in ("ren", "hana"):
            cdir = os.path.join(faces_root, ch)
            rel_paths = [
                os.path.join("pupils", "pupils.png"),
                os.path.join("fx", "blush.png"),
                *(os.path.join("eyes", f"{e}.png") for e in ("neutral", "happy", "shy_half", "surprised", "blink")),
                *(os.path.join("mouth", f"{m}.png") for m in ("neutral", "soft_smile", "open_talk", "surprised_o")),
            ]
            for rp in rel_paths:
                fp = os.path.join(cdir, rp)
                self.assertTrue(os.path.isfile(fp), f"Missing {fp}")
                with Image.open(fp) as im:
                    self.assertEqual(im.size, (1024, 1024), f"Unexpected size for {fp}")
                    self.assertEqual(im.mode, "RGBA", f"Expected RGBA for {fp}")
                    arr = np.asarray(im)
                    self.assertGreater(int((arr[:, :, 3] > 20).sum()), 100, f"Empty alpha layer {fp}")

    def test_sr_characters_clean_uv_hair_and_2048_cloth(self):
        for av in ("sr_ren", "sr_hana"):
            av_dir = os.path.join(ROOT, "assets", "avatars_classic", av)
            av_json = os.path.join(av_dir, "avatar.json")
            top_json = os.path.join(ROOT, "avatars_classic", f"{av}.json")
            self.assertTrue(os.path.isfile(av_json))
            self.assertTrue(os.path.isfile(top_json))
            with open(av_json, encoding="utf-8") as f:
                data = json.load(f)
            self.assertGreaterEqual(len(data["parts"]["Head"]["verts"]), 100)
            build_sr_characters._assert_head_uv_clean(data["parts"]["Head"], av)

            ch_spec = data.get("curve_hair") or {}
            strands = ch_spec.get("strands") or []
            self.assertGreater(len(strands), 0, f"{av} missing curve_hair strands")
            front_bangs = [pt for st in strands for pt in st if abs(pt[0]) < 0.52 and pt[2] < -0.50]
            self.assertGreater(len(front_bangs), 0, f"{av} missing front bangs points")
            for pt in front_bangs:
                self.assertGreaterEqual(pt[1], 0.18, f"{av} bang point {pt} dips over eye sockets")

            with Image.open(os.path.join(av_dir, "body.png")) as bim:
                self.assertEqual(bim.size, (2048, 1024))
            with Image.open(os.path.join(av_dir, "body_rough.png")) as rim:
                self.assertEqual(rim.size, (2048, 1024))

    def test_mesh_builder_add_tube_outward_normals(self):
        mb = char_kit.MeshBuilder()
        mb.add_tube([(0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 2.0, 0.0)], [0.5, 0.5, 0.5], seg_c=12, cap_ends=False)
        verts = np.asarray(mb.verts, dtype=np.float64)
        outward_ok = 0
        for tri in mb.faces:
            p0, p1, p2 = verts[tri[0]], verts[tri[1]], verts[tri[2]]
            fn = np.cross(p1 - p0, p2 - p0)
            center = (p0 + p1 + p2) / 3.0
            radial = np.array([center[0], 0.0, center[2]])
            if np.dot(fn, radial) > 0:
                outward_ok += 1
        self.assertEqual(outward_ok, len(mb.faces), "MeshBuilder.add_tube produced inward-facing triangles")

    def test_sets_look_for_sr_bus_stop(self):
        bpy_stub = types.ModuleType("bpy")
        mathutils_stub = types.ModuleType("mathutils")
        mathutils_stub.Vector = lambda v=(0, 0, 0): tuple(v)
        with mock.patch.dict(sys.modules, {"bpy": bpy_stub, "mathutils": mathutils_stub}):
            sys.modules.pop("sets", None)
            import sets  # noqa: E402
            lk = sets.look_for("sr_bus_stop")
            self.assertEqual(lk["name"], "sr_winter_dusk")
            self.assertTrue(lk.get("night"))

    def test_ep01_warm_can_plan_timings_and_6_bakes(self):
        clip_dir = os.path.join(ROOT, "bounce", "clips", "ep01_warm_can")
        with open(os.path.join(clip_dir, "plan.json"), encoding="utf-8") as f:
            plan = json.load(f)
        with open(os.path.join(clip_dir, "timings.json"), encoding="utf-8") as f:
            timings = json.load(f)
        self.assertEqual(plan["fps"], 24)
        self.assertIn(plan.get("face_source"), ("svg", "soovwrld"))
        self.assertEqual(len(plan.get("beats") or []), 6)
        self.assertGreater(len(timings.get("words") or []), 10)
        self.assertEqual(len(timings.get("speech_segments") or []), 4)
        for i in range(6):
            bp = os.path.join(clip_dir, "segs", f"{i:03d}", "bake.json")
            self.assertTrue(os.path.isfile(bp), f"Missing {bp}")
            with open(bp, encoding="utf-8") as f:
                bk = json.load(f)
            self.assertEqual(bk.get("set"), "sr_bus_stop")
            self.assertIn(bk.get("face_source"), ("svg", "soovwrld"))

    def test_post_sr_assemble_build_ass(self):
        timings_p = os.path.join(ROOT, "bounce", "clips", "ep01_warm_can", "timings.json")
        with tempfile.TemporaryDirectory() as td:
            out_ass = os.path.join(td, "ep01.ass")
            res_p = post_sr_assemble.build_ass(timings_p, out_ass, res=(1080, 1920))
            self.assertTrue(os.path.isfile(res_p))
            with open(res_p, encoding="utf-8") as f:
                txt = f.read()
            self.assertIn("[Script Info]", txt)
            self.assertIn("[Events]", txt)
            self.assertIn(",480,1", txt)  # 25% of 1920 Shorts safe zone MarginV
            self.assertGreaterEqual(txt.count("Dialogue:"), 4)

    def test_colab_notebook_valid_json(self):
        nb_path = os.path.join(ROOT, "colab_school_romance_ep01.ipynb")
        self.assertTrue(os.path.isfile(nb_path))
        with open(nb_path, encoding="utf-8") as f:
            nb = json.load(f)
        self.assertIn("cells", nb)
        code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 4)
        joined = "\n".join("".join(c.get("source") or []) for c in code_cells)
        self.assertIn("ep01_warm_can", joined)
        self.assertIn("FACE_SOURCE", joined)
        self.assertIn("post_sr_assemble.py", joined)
        with open(os.path.join(ROOT, "bounce", "render", "blender_render.py"), encoding="utf-8") as f:
            self.assertIn("CYCLES_DEVICE=", f.read())


if __name__ == "__main__":
    unittest.main(verbosity=2)
