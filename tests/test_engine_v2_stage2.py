"""Unit tests for Engine v2 — Stage 2 (directing, acting, lookdev, FX, QA checks)."""
import json
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "bounce", "tools")
RENDER = os.path.join(ROOT, "bounce", "render")
for p in (TOOLS, RENDER):
    if p not in sys.path:
        sys.path.insert(0, p)

import director  # noqa: E402
import qa_director  # noqa: E402
import story_render  # noqa: E402


def _make_dummy_bake(n_frames=61, fps=30):
    return {
        "fps": fps,
        "set": "ny_square",
        "actors": {"hero": "hero_bucket"},
        "frames": [
            {
                "cam": {"pos": [0.0, 10.0, 3.0], "target": [0.0, 0.0, 2.5], "fov": 48.0, "roll": 0.0},
                "actors": {},
            }
            for _ in range(n_frames)
        ],
    }


class TestTriggerWordAndKneesUp(unittest.TestCase):
    def test_resolve_trigger_u_exact_and_fallback(self):
        words = ["Then", "the", "door", "slammed!"]
        times = [[10.0, 10.2], [10.2, 10.4], [10.4, 10.8], [10.8, 11.3]]
        u = director.resolve_trigger_u("slammed", seg_t0=10.0, seg_dur=2.0, words=words, times=times)
        self.assertAlmostEqual(u, 0.4, places=3)

        u_off = director.resolve_trigger_u("door", seg_t0=10.0, seg_dur=2.0, words=words, times=times, offset_s=0.2)
        self.assertAlmostEqual(u_off, 0.3, places=3)

        u_miss = director.resolve_trigger_u("missing", seg_t0=10.0, seg_dur=2.0, words=words, times=times, default_u=0.62)
        self.assertAlmostEqual(u_miss, 0.62, places=3)

        # Out-of-window word must fall back cleanly instead of jumping to wrong beat
        u_far = director.resolve_trigger_u("slammed", seg_t0=0.0, seg_dur=2.0, words=words, times=times, default_u=0.35)
        self.assertAlmostEqual(u_far, 0.35, places=3)

    def test_knees_up_default_when_cams_omitted(self):
        bake = _make_dummy_bake(n_frames=31, fps=30)
        spec = {
            "actors": {"hero": {"loc": [1.0, -2.0, 0.0], "yaw": 0.0}},
        }
        out = director.apply_to_bake(bake, spec)
        c0 = out["frames"][0]["cam"]
        self.assertEqual(c0.get("shot_type"), "knees_up")
        dist = math.dist(c0["pos"], [1.0, -2.0, 3.05])
        self.assertGreater(dist, 5.0)
        self.assertLess(dist, 10.0)

        # Opt-out preserves original baked camera
        bake2 = _make_dummy_bake(n_frames=11, fps=30)
        out2 = director.apply_to_bake(bake2, {"actors": {"hero": {"loc": [0, 0, 0]}}, "default_knees_up": False})
        self.assertNotEqual(out2["frames"][0]["cam"].get("shot_type"), "knees_up")

    def test_apply_to_bake_trigger_shake(self):
        bake = _make_dummy_bake(n_frames=61, fps=30)  # dur = 2.0s
        tm = {"words": ["I", "dropped", "it."], "times": [[5.0, 5.1], [6.2, 6.5], [6.5, 6.8]]}
        out = director.apply_to_bake(
            bake,
            {"trigger_word": "dropped", "trigger_shake": 0.42, "actors": {"hero": {"loc": [0, 0, 0]}}},
            timings=tm,
            seg_t0=5.0,
        )
        self.assertAlmostEqual(out["trigger_u"], 0.6, places=3)
        self.assertEqual(out["trigger_word"], "dropped")
        self.assertAlmostEqual(out["shake"][0][0], 1.2, places=3)
        self.assertAlmostEqual(out["shake"][0][1], 0.42, places=3)


class TestClimaxAndReact3Step(unittest.TestCase):
    def test_climax_pov_to_wide_macro(self):
        cams = director.climax_pov_to_wide([0.0, 0.0, 0.0], hero_yaw=180.0, split_u=0.42, wide_dist=28.0)
        self.assertEqual(len(cams), 2)
        pov, wide = cams
        self.assertEqual(pov["shot_type"], "pov_hands")
        self.assertEqual(wide["shot_type"], "extreme_wide")
        self.assertAlmostEqual(wide["u"], 0.42, places=3)
        pov_d = math.dist(pov["pos"], [0.0, 0.0, 4.35])
        wide_d = math.dist(wide["pos"], [0.0, 0.0, 2.5])
        self.assertLess(pov_d, 2.0)
        self.assertGreater(wide_d, 20.0)

        # Wired via apply_to_bake with trigger_word overriding split_u
        bake = _make_dummy_bake(n_frames=61, fps=30)
        tm = {"words": ["silence", "broke"], "times": [[2.0, 2.5], [3.1, 3.6]]}
        out = director.apply_to_bake(
            bake,
            {
                "trigger_word": "broke",
                "climax_pov_to_wide": {"actor": "hero", "wide_dist": 25.0},
                "actors": {"hero": {"loc": [0.0, 0.0, 0.0], "yaw": 0.0}},
            },
            timings=tm,
            seg_t0=2.0,
        )
        self.assertEqual(out["frames"][0]["cam"]["shot_type"], "pov_hands")
        self.assertEqual(out["frames"][-1]["cam"]["shot_type"], "extreme_wide")

    def test_react_3step_progression_no_snap(self):
        spec = director.react_3step(start_u=0.10, base_face="neutral", target_face="shock", eye_shift=(0.4, 0.0), head_turn_deg=30.0, shoulder_drop_deg=12.0, step_dur=0.20)

        def eval_at(u):
            a = {"face": "neutral", "joints": {"Head": [0, 0, 0], "Torso": [0, 0, 0], "Left Arm": [0, 0, 0], "Right Arm": [0, 0, 0]}}
            director.apply_react_3step(a, spec, u)
            return a

        s0 = eval_at(0.02)   # before start -> neutral, stage 0
        s1 = eval_at(0.18)   # eyes shifted, head barely moved, torso still upright
        s2 = eval_at(0.36)   # head turned, torso not finished dropping
        s3 = eval_at(0.80)   # full drop + target emotion

        self.assertEqual(s0["react_stage"], 0)
        self.assertEqual(s0["face"], "neutral")
        self.assertEqual(s0["gaze"], [0.0, 0.0])

        self.assertEqual(s1["react_stage"], 1)
        self.assertGreater(abs(s1["gaze"][0]), 0.1)
        self.assertNotEqual(s1["face"], "shock")  # never snaps immediately to final shock!

        self.assertGreater(abs(s2["joints"]["Head"][2]), abs(s1["joints"]["Head"][2]))
        self.assertEqual(s2["react_stage"], 2)

        self.assertEqual(s3["react_stage"], 3)
        self.assertEqual(s3["face"], "shock")
        self.assertLess(s3["joints"]["Torso"][0], -0.15)


class TestFxStateFilters(unittest.TestCase):
    def test_build_fx_state_filters(self):
        frags, lbl = story_render.build_fx_state_filters(
            [
                (1.0, 2.0, "glow"),
                (2.0, 3.0, "glow"),
                (4.0, 5.2, {"state": "shock"}),
                (6.0, 6.5, "cut_to_black"),
            ],
            "vbase",
        )
        joined = ";".join(frags)
        self.assertEqual(lbl, "vfx_blk")
        self.assertIn("gblur=", joined)
        self.assertIn("blend=c0_mode=screen", joined)
        self.assertIn("vignette=", joined)
        self.assertIn("unsharp=", joined)
        self.assertIn("drawbox=", joined)
        self.assertIn("between(t,1.000,3.000)", joined)

        empty_frags, same_lbl = story_render.build_fx_state_filters([], "vin")
        self.assertEqual(empty_frags, [])
        self.assertEqual(same_lbl, "vin")


class TestQaDirectorStage2(unittest.TestCase):
    def test_check_subtitle_over_face(self):
        self.assertTrue(qa_director.check_subtitle_over_face(0.5, 0.18, 5.0))
        self.assertFalse(qa_director.check_subtitle_over_face(0.5, 0.62, 5.0))
        self.assertFalse(qa_director.check_subtitle_over_face(0.5, 0.18, 0.05))  # behind camera
        self.assertFalse(qa_director.check_subtitle_over_face(0.05, 0.18, 5.0))  # far edge
        self.assertTrue(qa_director.check_subtitle_over_face(0.5, 0.27, 5.0, is_ecu=True))

    def test_detect_camera_sticking(self):
        cams = [
            {"seg_idx": 0, "set": "ny_square", "pos": [0, 12, 3], "target": [0, 0, 2], "fov": 48},
            {"seg_idx": 1, "set": "ny_square", "pos": [0.3, 11.8, 3], "target": [0, 0, 2], "fov": 48},
            {"seg_idx": 2, "set": "ny_square", "pos": [0.5, 11.7, 3.1], "target": [0, 0, 2], "fov": 49},
            # Angle shift breaks run
            {"seg_idx": 3, "set": "ny_square", "pos": [8, 4, 2], "target": [0, 0, 2], "fov": 40},
            # Same pos/target across different sets must NOT warn
            {"seg_idx": 4, "set": "ny_lake", "pos": [0, 12, 3], "target": [0, 0, 2], "fov": 48},
            {"seg_idx": 5, "set": "ny_school", "pos": [0, 12, 3], "target": [0, 0, 2], "fov": 48},
            {"seg_idx": 6, "set": "ny_prison", "pos": [0, 12, 3], "target": [0, 0, 2], "fov": 48},
        ]
        warns = qa_director.detect_camera_sticking(cams)
        self.assertEqual(len(warns), 1)
        self.assertEqual(warns[0]["code"], "CAMERA_STUCK")
        self.assertEqual(warns[0]["segs"], [0, 1, 2])

    def test_pick_lookdev_segments_from_nyd(self):
        plan_p = os.path.join(ROOT, "bounce", "clips", "new_year_door", "plan.json")
        segs_root = os.path.join(ROOT, "bounce", "clips", "new_year_door", "segs")
        if not os.path.isfile(plan_p):
            self.skipTest("new_year_door clip not present")
        beats = json.load(open(plan_p, encoding="utf-8")).get("beats") or []
        picks = qa_director.pick_lookdev_segments(beats, segs_root, max_shots=6)
        self.assertGreaterEqual(len(picks), 4)
        self.assertLessEqual(len(picks), 6)
        set_names = {p[1] for p in picks}
        self.assertGreaterEqual(len(set_names), 4)
        self.assertEqual([p[0] for p in picks], sorted(p[0] for p in picks))


class TestDramaticLooksPreset(unittest.TestCase):
    def test_dramatic_looks_in_sets_source(self):
        # sets.py imports bpy at runtime; parse source directly for unit test speed
        sets_src = open(os.path.join(RENDER, "sets.py"), encoding="utf-8").read()
        self.assertIn('LOOKS["dramatic_night"]', sets_src)
        self.assertIn('LOOKS["dramatic_warm"]', sets_src)
        self.assertIn("side_key=dict(", sets_src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
