"""Self-verification tests for STYLE_NOTES.md, char_kit, unified skin, Maya no shoulder balls,
env_kit, blender_render CPU compositor / fallback flags, and colab_yellow_umbrella_v2.ipynb.
"""
import json
import math
import os
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
BLENDER_DIR = os.path.join(ROOT, "blender")
SCRIPTS_DIR = os.path.join(ROOT, "scripts")
for p in (BLENDER_DIR, SCRIPTS_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

import char_kit  # noqa: E402
import roblox_assets  # noqa: E402


class TestStyleNotesAndAssets(unittest.TestCase):
    def test_style_notes_present_with_required_rules(self):
        p = os.path.join(ROOT, "STYLE_NOTES.md")
        self.assertTrue(os.path.isfile(p))
        txt = open(p, encoding="utf-8").read()
        for tok in ("10_nvidia.json", "compositor_device = 'CPU'", "EGL_BAD_ALLOC", "Bevel", "RENDER_ONLY_SEGS"):
            self.assertIn(tok, txt)

    def test_characters_unified_skin_no_maya_shoulder_balls_and_hero_bangs(self):
        for av_name, expected_hex in char_kit.SKIN_TONES.items():
            av_dir = os.path.join(ROOT, "assets", "avatars_classic", av_name)
            data = json.load(open(os.path.join(av_dir, "avatar.json"), encoding="utf-8"))
            # 1) Rounded cylinder Head (>= 100 verts, not an 8-vert cube)
            self.assertGreaterEqual(len(data["parts"]["Head"]["verts"]), 100)
            # 2) Unified skin color matches char_kit.SKIN_TONES
            self.assertEqual(data["parts"]["Head"]["color"], char_kit.hex_lin_list(expected_hex))
            # 3) body.png & body_rough.png exist and contain expected skin RGB (and NO LEGO yellow on hero hands!)
            body = np.asarray(Image.open(os.path.join(av_dir, "body.png")).convert("RGB"))
            exp_rgb = np.array(char_kit.hex_rgb(expected_hex), dtype=np.int16)
            dists = np.abs(body.astype(np.int16) - exp_rgb[None, None, :]).sum(axis=2)
            self.assertGreater(int((dists <= 6).sum()), 500, f"Unified skin {expected_hex} missing in {av_name}/body.png")
            self.assertTrue(os.path.isfile(os.path.join(av_dir, "body_rough.png")))

            if av_name == "hero_bucket_yu":
                # Verify bright LEGO yellow (#f5cd30 / #ffcc00) is NOT in hero body.png
                lego_yel = np.array([245, 205, 48], dtype=np.int16)
                ydist = np.abs(body.astype(np.int16) - lego_yel[None, None, :]).sum(axis=2)
                self.assertEqual(int((ydist <= 18).sum()), 0)
                # Verify fitted brown bangs under hat exist AND survive rules validator
                acc_ids = {a["id"] for a in data["accessories"]}
                self.assertIn("hero_bangs", acc_ids)
                validated, _ = roblox_assets.validate_rules_and_assets(data, av_name, use_2d_face=True)
                self.assertIn("hero_bangs", {a["id"] for a in validated["accessories"]})

            if av_name == "maya":
                acc_ids = {a["id"] for a in data["accessories"]}
                self.assertNotIn("maya_hp", acc_ids)
                self.assertIn("maya_hair", acc_ids)
                self.assertIn("maya_clip", acc_ids)

    def test_plan_actors_no_arm_clipping_and_clear_bus_stop(self):
        plan = json.load(open(os.path.join(ROOT, "bounce", "clips", "yellow_umbrella", "plan.json"), encoding="utf-8"))
        for b in plan["beats"]:
            actors = (b.get("dir") or {}).get("actors") or {}
            if "hero" in actors and "maya" in actors:
                hl = actors["hero"]["loc"]
                ml = actors["maya"]["loc"]
                dist = math.hypot(hl[0] - ml[0], hl[1] - ml[1])
                self.assertGreaterEqual(dist, 3.8, f"Beat {b['idx']} hero/maya too close ({dist:.2f} < 3.8)")

    def test_blender_render_cpu_compositor_and_fallbacks(self):
        src = open(os.path.join(ROOT, "bounce", "render", "blender_render.py"), encoding="utf-8").read()
        self.assertIn('os.environ.get("COMP_GPU", "0")', src)
        self.assertIn('scene.render.compositor_device = "CPU"', src)
        self.assertIn("--safe-eevee", src)
        self.assertIn("--engine", src)
        self.assertIn("--cycles-device", src)
        self.assertIn("rto.denoise_temporal = False", src)

    def test_colab_notebook_json_and_nvidia_egl_and_fallback(self):
        nb = json.load(open(os.path.join(ROOT, "colab_yellow_umbrella_v2.ipynb"), encoding="utf-8"))
        self.assertEqual(nb.get("nbformat"), 4)
        all_src = "\n".join("".join(c.get("source", [])) for c in nb["cells"])
        self.assertIn("__EGL_VENDOR_LIBRARY_FILENAMES", all_src)
        self.assertIn("/usr/share/glvnd/egl_vendor.d/10_nvidia.json", all_src)
        self.assertIn("*nvidia*.json", all_src)
        self.assertIn("run_blender_with_fallback", all_src)
        self.assertIn("cycles_cuda", all_src)
        self.assertIn("style_test_01.png", all_src)
        self.assertIn("lookdev_grid.png", all_src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
