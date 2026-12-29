"""Unit tests for Engine v2 Stage 1: zipper fix, VO-gated subtitles, --tight-pacing, music_mode & foley."""
import os
import sys
import tempfile
import unittest
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "bounce", "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import story_render  # noqa: E402
import voice_clone  # noqa: E402


def _write_wave(path, samples_f32, sr=24000):
    pcm = np.clip(samples_f32, -1.0, 1.0)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((pcm * 32767.0).astype(np.int16).tobytes())


def _tone(dur_s, sr=24000, freq=260.0, amp=0.35):
    t = np.arange(int(round(dur_s * sr)), dtype=np.float32) / float(sr)
    return (amp * np.sin(2.0 * np.pi * freq * t)).astype(np.float32)


def _sil(dur_s, sr=24000):
    return np.zeros(int(round(dur_s * sr)), dtype=np.float32)


class TestZipperFixContract(unittest.TestCase):
    def test_blender_render_hides_inactive_dyn_props_and_omits_hero_bucket_zip(self):
        br_path = os.path.join(ROOT, "bounce", "render", "blender_render.py")
        with open(br_path, encoding="utf-8") as f:
            src = f.read()
        # 1) Pullover hero_bucket skips zipper creation entirely
        self.assertIn("is_pullover =", src)
        self.assertIn('"hero_bucket" in str(av)', src)
        # 2) Other jacket zippers start hidden in both render & viewport and are tagged is_zip
        self.assertIn('_zob["is_zip"] = True', src)
        self.assertIn("_zob.hide_render = True", src)
        self.assertIn("_zob.hide_viewport = True", src)
        # 3) _apply_frame hides ALL children (including dyn_prop like _spot1_jk_zip!) before continuing when not vis
        apply_fn = src.split("def _apply_frame(", 1)[1].split("\n\n", 1)[0]
        self.assertIn("if not vis:", apply_fn)
        self.assertLess(apply_fn.index("if not vis:"), apply_fn.index('if ob.get("dyn_prop"):'))


class TestPhantomSubtitleGate(unittest.TestCase):
    def test_phantom_stay_warm_in_silence_is_dropped_and_speech_trimmed(self):
        sr = 24000
        # 0.00-1.20 silence | 1.20-1.75 real speech | 1.75-3.00 silence finale
        wav = np.concatenate([_sil(1.20, sr), _tone(0.55, sr), _sil(1.25, sr)])
        with tempfile.TemporaryDirectory() as td:
            vp = os.path.join(td, "vo.wav")
            _write_wave(vp, wav, sr)
            words = ["Stay", "warm.", "Real", "line."]
            # First two words sit strictly in silence; last phrase starts early & lingers into finale silence
            times = [[0.20, 0.45], [0.46, 0.78], [1.00, 1.48], [1.50, 2.65]]
            phrases = story_render.build_phrase_captions(words, times, total_dur=3.0, vo_wav_path=vp)
            self.assertEqual(len(phrases), 1)
            t0, t1, wl = phrases[0]
            self.assertEqual(wl, ["Real", "line"])
            # Trimmed cleanly to voiced region [1.20 .. 1.76 + 0.06 tail cushion]
            self.assertGreaterEqual(t0, 1.18)
            self.assertLessEqual(t1, 1.84)

    def test_no_subtitle_when_entire_audio_is_silent(self):
        sr = 24000
        with tempfile.TemporaryDirectory() as td:
            vp = os.path.join(td, "silent.wav")
            _write_wave(vp, _sil(2.0, sr), sr)
            phrases = story_render.build_phrase_captions(["Stay", "warm."], [[0.2, 0.5], [0.55, 0.9]], 2.0, vo_wav_path=vp)
            self.assertEqual(phrases, [])


class TestTightPacing(unittest.TestCase):
    def test_compresses_long_gap_preserves_lead_and_dramatic_pause(self):
        sr = 24000
        # lead 0.35s | speech A 0.30s | normal gap 0.65s | speech B 0.30s | dramatic gap 0.55s | speech C 0.30s
        wav = np.concatenate([
            _sil(0.35, sr),
            _tone(0.30, sr),
            _sil(0.65, sr),
            _tone(0.30, sr),
            _sil(0.55, sr),
            _tone(0.30, sr),
            _sil(0.20, sr),
        ])
        with tempfile.TemporaryDirectory() as td:
            in_w = os.path.join(td, "in.wav")
            out_w = os.path.join(td, "out.wav")
            _write_wave(in_w, wav, sr)
            orig_dur = len(wav) / float(sr)
            # Protect the second gap (around 1.60..2.15s) as an explicit dramatic pause
            tmap, new_dur = voice_clone.tighten_pacing_wav(
                in_w, out_w, max_pause_s=0.10, silence_thresh_db=-40.0,
                lead_pad=0.04, protected_pauses=[(1.62, 2.13)],
            )
            self.assertLess(new_dur, orig_dur - 0.70)  # lead + normal gap compressed!
            # Check lead pad preserved (~0.04s) and speech C still intact after dramatic pause
            mask, fsec = story_render.compute_vo_speech_mask(out_w, frame_ms=10.0, silence_thresh_db=-40.0)
            on_idx = np.where(mask)[0]
            self.assertGreater(len(on_idx), 0)
            first_speech_s = on_idx[0] * fsec
            self.assertAlmostEqual(first_speech_s, 0.04, delta=0.025)
            # Measure gaps between 3 speech islands in output
            gaps = []
            prev = on_idx[0]
            for idx in on_idx[1:]:
                if idx - prev > 2:
                    gaps.append((idx - prev - 1) * fsec)
                prev = idx
            self.assertEqual(len(gaps), 2)
            self.assertGreaterEqual(gaps[0], 0.08)
            self.assertLessEqual(gaps[0], 0.13)  # compressed to ~100ms
            self.assertGreaterEqual(gaps[1], 0.48)  # dramatic pause preserved!

            # Verify timings remapping is strictly monotonic and within [0, new_dur]
            tm = {"words": ["A", "B", "C"], "times": [[0.35, 0.65], [1.30, 1.60], [2.15, 2.45]], "duration": orig_dur}
            rm = voice_clone.remap_timings(tm, tmap, new_dur)
            self.assertAlmostEqual(rm["duration"], new_dur, delta=0.005)
            self.assertLess(rm["times"][0][1], rm["times"][1][0])
            self.assertLess(rm["times"][1][1], rm["times"][2][0])
            self.assertLessEqual(rm["times"][2][1], new_dur + 0.001)


class TestMusicModeAndAudioLayers(unittest.TestCase):
    def test_music_mode_cut_hard_and_piano_delay(self):
        sr = 1000
        music = np.ones(4000, dtype=np.float32)
        segs = [
            [0.0, 1.0, "normal", 0.0],
            [1.0, 2.0, "cut_hard", 0.0],
            [2.0, 3.5, "piano_delay", 0.5],
        ]
        out = story_render.apply_music_mode(music, sr, segs)
        # normal stays 1.0
        self.assertAlmostEqual(float(out[500]), 1.0, places=4)
        # cut_hard drops cleanly to 0.0 across middle of beat
        self.assertAlmostEqual(float(np.abs(out[1100:1950]).max()), 0.0, places=5)
        # piano_delay is silent for 0.5s then returns smoothly back to 1.0
        self.assertAlmostEqual(float(np.abs(out[2100:2450]).max()), 0.0, places=5)
        self.assertGreater(float(out[2650]), 0.4)
        self.assertAlmostEqual(float(out[3000]), 1.0, places=4)

    def test_resolve_beat_ambient_and_word_anchored_foley(self):
        beats = [
            {
                "text": "I gripped his collar.",
                "music_mode": "cut_hard",
                "ambient": {"name": "rain", "db": 24},
                "foley": [
                    {"name": "heartbeat", "at_word": "collar", "offset": -0.05, "gain": 0.9},
                    {"name": "door_slam", "at": 0.2, "gain": 0.8},
                ],
            },
            {
                "text": "Then silence returned.",
                "music_mode": "piano_delay",
                "music_delay": 0.6,
                "ambient": "winter_wind",
                "foley": [{"name": "footsteps", "at_frac": 0.5, "gain": 0.5}],
            },
        ]
        ranges = [(10.0, 12.0), (12.0, 14.0)]
        words = ["I", "gripped", "his", "collar.", "Then", "silence", "returned."]
        times = [[10.1, 10.2], [10.25, 10.6], [10.65, 10.8], [10.85, 11.3], [12.1, 12.4], [12.45, 12.9], [12.95, 13.4]]
        m_segs, amb, sfx = story_render.resolve_beat_audio_cues(beats, ranges, words, times)
        self.assertEqual(m_segs, [[10.0, 12.0, "cut_hard", 0.45], [12.0, 14.0, "piano_delay", 0.6]])
        self.assertEqual(amb, [[10.0, 12.0, "rain", 24.0], [12.0, 14.0, "winter_wind", 26]])
        self.assertEqual(sfx[0], [10.8, "heartbeat", 0.9])   # 10.85 - 0.05 offset
        self.assertEqual(sfx[1], [10.2, "door_slam", 0.8])   # 10.0 + 0.2
        self.assertEqual(sfx[2], [13.0, "footsteps", 0.5])   # 12.0 + 0.5 * 2.0


if __name__ == "__main__":
    unittest.main(verbosity=2)
