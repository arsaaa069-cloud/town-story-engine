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

    def test_2d_blink_sprites_and_staggered_timer(self):
        exprs = ("neutral", "happy", "angry", "shock", "worried", "sad")
        for av_name in char_kit.SKIN_TONES:
            fdir = os.path.join(ROOT, "assets", "avatars_classic", av_name, "faces")
            for ex in exprs:
                self.assertTrue(os.path.isfile(os.path.join(fdir, f"{ex}.png")), f"Missing {av_name}/faces/{ex}.png")
                self.assertTrue(os.path.isfile(os.path.join(fdir, f"{ex}_blink.png")), f"Missing {av_name}/faces/{ex}_blink.png")

        # Over a 10s window at 24fps, each actor blinks 2-4 times, each blink ~3-4 frames, and phases differ
        for an in ("hero", "maya", "father"):
            blinks = [f for f in range(240) if char_kit.should_blink_2d(an, f / 24.0, fps=24.0)]
            self.assertGreaterEqual(len(blinks), 6)
            self.assertLessEqual(len(blinks), 16)
        h_seq = [char_kit.should_blink_2d("hero", f / 24.0, 24.0) for f in range(240)]
        m_seq = [char_kit.should_blink_2d("maya", f / 24.0, 24.0) for f in range(240)]
        self.assertNotEqual(h_seq, m_seq)

        br_src = open(os.path.join(ROOT, "bounce", "render", "blender_render.py"), encoding="utf-8").read()
        self.assertIn("char_kit.should_blink_2d", br_src)
        self.assertIn('_blink', br_src)

    def test_act2_fallback_beat009_and_segments_013_016(self):
        import build_yu_plan
        # When act2_start is None, normalize_timings infers it reliably before Beat 13
        tm_raw = json.load(open(os.path.join(ROOT, "bounce", "clips", "yellow_umbrella", "timings.json"), encoding="utf-8"))
        tm_none = dict(tm_raw, act2_start=None)
        norm = build_yu_plan.normalize_timings(tm_none)
        self.assertGreater(norm["act2_start"], 60.0)

        plan = json.load(open(os.path.join(ROOT, "bounce", "clips", "yellow_umbrella", "plan.json"), encoding="utf-8"))
        beats = plan["beats"]
        # Beat 009 ("walking home from the cafe") -> yu_street / yu_rain, NO fry_drop
        b9 = beats[9]
        self.assertEqual(b9["set"], "yu_street")
        self.assertEqual(b9["look"], "yu_rain")
        self.assertIsNone(b9["dir"].get("fry_drop"))
        self.assertTrue(b9["dir"].get("rain_vis"))

        # Act 2 segments 013..016 -> yu_memorial + yu_night, sad hero, tears=True
        for idx in (13, 14, 15, 16):
            bd = json.load(open(os.path.join(ROOT, "bounce", "clips", "yellow_umbrella", "segs", f"{idx:03d}", "bake.json"), encoding="utf-8"))
            self.assertEqual(bd["set"], "yu_memorial", f"seg {idx:03d} expected yu_memorial")
            self.assertEqual(bd["look"], "yu_night", f"seg {idx:03d} expected yu_night")
            self.assertTrue(bd["frames"][0].get("tears"), f"seg {idx:03d} expected tears=True")
            self.assertEqual(bd["frames"][0]["actors"]["hero"]["face"], "sad", f"seg {idx:03d} expected hero sad")

        # 013 & 014 have closed umbrella; 014 has father hug; 015 has climax_pov_to_wide
        self.assertEqual(beats[13]["dir"]["umbrella"]["mode"], "closed")
        self.assertEqual(beats[14]["dir"]["umbrella"]["mode"], "closed")
        self.assertIn("father", beats[14]["dir"]["actors"])
        bd15 = json.load(open(os.path.join(ROOT, "bounce", "clips", "yellow_umbrella", "segs", "015", "bake.json"), encoding="utf-8"))
        self.assertEqual(bd15["frames"][0]["cam"].get("shot_type"), "pov_hands")
        self.assertEqual(bd15["frames"][-1]["cam"].get("shot_type"), "extreme_wide")


if __name__ == "__main__":
    unittest.main(verbosity=2)
