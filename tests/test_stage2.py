"""Unit tests for Stage 2 hardening: voice_clone.py + strict timings.json subtitles."""
import importlib
import os
import struct
import sys
import tempfile
import types
import unittest
import wave
from unittest import mock

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "bounce", "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import story_render  # noqa: E402
import voice_clone  # noqa: E402


def _write_pcm_wav(path, dur_s=0.5, sr=24000, amp=1200):
    n = int(round(dur_s * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    sig = (amp * np.sin(2.0 * np.pi * 220.0 * t)).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(sig.tobytes())


class TestVoiceCloneHardening(unittest.TestCase):
    def test_numbers_to_words_and_countdowns(self):
        self.assertEqual(voice_clone.numbers_to_words("10, 9, 8"), "ten, nine, eight")
        self.assertEqual(voice_clone.numbers_to_words("5. 4."), "five. four.")
        self.assertEqual(voice_clone.numbers_to_words("Day 365"), "Day three hundred sixty five")
        self.assertEqual(voice_clone.numbers_to_words("100"), "one hundred")
        self.assertEqual(voice_clone.numbers_to_words("52 weeks, 30 kids"), "fifty two weeks, thirty kids")
        self.assertEqual(voice_clone.numbers_to_words("0"), "zero")
        self.assertEqual(voice_clone.numbers_to_words("Stay warm."), "Stay warm.")

    def test_group_chunks_converts_numeric_countdowns(self):
        chunks = voice_clone._group_chunks(["10. 9. 8.", "I fell into the dark."])
        self.assertEqual(chunks[0][0], "ten... nine... eight.")
        self.assertAlmostEqual(chunks[0][1], 0.35)
        self.assertAlmostEqual(chunks[1][1], 0.45)

    def test_validate_raw_wav_cases(self):
        with tempfile.TemporaryDirectory() as td:
            # 1) Missing
            ok, reason = voice_clone._validate_raw_wav(os.path.join(td, "missing.wav"))
            self.assertFalse(ok)
            self.assertIn("missing", reason)

            # 2) Too small (< 10 KB)
            tiny = os.path.join(td, "tiny.wav")
            _write_pcm_wav(tiny, dur_s=0.1, sr=8000)
            self.assertLess(os.path.getsize(tiny), 10 * 1024)
            ok, reason = voice_clone._validate_raw_wav(tiny)
            self.assertFalse(ok)
            self.assertIn("small", reason)

            # 3) Corrupt garbage (> 10 KB)
            bad = os.path.join(td, "corrupt.wav")
            with open(bad, "wb") as f:
                f.write(b"NOT_A_WAV" * 2000)
            ok, reason = voice_clone._validate_raw_wav(bad)
            self.assertFalse(ok)
            self.assertIn("corrupt", reason)

            # 4) Empty frames WAV header padded > 10 KB
            zero = os.path.join(td, "zero.wav")
            with wave.open(zero, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(24000)
                wf.writeframes(struct.pack("<h", 0) * 100)  # < 0.2s
            with open(zero, "ab") as f:
                f.write(b"\x00" * 12000)
            ok, _reason = voice_clone._validate_raw_wav(zero)
            self.assertFalse(ok)

            # 5) Valid WAV >= 10 KB
            good = os.path.join(td, "good.wav")
            _write_pcm_wav(good, dur_s=0.6, sr=24000)
            self.assertGreaterEqual(os.path.getsize(good), 10 * 1024)
            ok, reason = voice_clone._validate_raw_wav(good)
            self.assertTrue(ok, reason)

    def test_main_reuse_raw_regenerates_on_corrupt_cache(self):
        with tempfile.TemporaryDirectory() as td:
            ref = os.path.join(td, "ref.wav")
            raw = os.path.join(td, "raw.wav")
            vo = os.path.join(td, "vo.wav")
            sc = os.path.join(td, "script.txt")
            _write_pcm_wav(ref, dur_s=0.6, sr=24000)
            with open(raw, "wb") as f:
                f.write(b"BROKEN" * 3000)
            open(sc, "w", encoding="utf-8").write("In this town, snow falls.\n")

            with (
                mock.patch.object(voice_clone, "_trim_ref_audio", return_value=ref),
                mock.patch.object(voice_clone, "_clone_chunked", return_value=True) as m_clone,
                mock.patch.object(voice_clone, "master_voice_ffmpeg", return_value=1.2) as m_mast,
                mock.patch.object(sys, "argv", ["voice_clone.py", "--ref", ref, "--script", sc, "--out-raw", raw, "--out-vo", vo, "--reuse-raw"]),
            ):
                voice_clone.main()
                self.assertEqual(m_clone.call_count, 1)
                self.assertAlmostEqual(m_mast.call_args.kwargs["lead_pad"], 0.04)

    def test_first_word_check_in_asr(self):
        self.assertTrue(voice_clone._check_first_word("In this town", "in this town snow"))
        self.assertFalse(voice_clone._check_first_word("In this town", "this town snow"))
        self.assertTrue(voice_clone._check_first_word("10. 9. 8.", "ten nine eight"))
        self.assertFalse(voice_clone._check_first_word("10. 9. 8.", "nine eight"))

    def test_lead_pad_default_is_40ms(self):
        import inspect
        for fn in (voice_clone.master_voice_ffmpeg, voice_clone._proportional_timings, voice_clone.align_timings):
            self.assertAlmostEqual(inspect.signature(fn).parameters["lead_pad"].default, 0.04)

    def test_load_audio_without_pyav(self):
        with tempfile.TemporaryDirectory() as td:
            wp = os.path.join(td, "sample.wav")
            _write_pcm_wav(wp, dur_s=0.5, sr=24000)
            # Simulate missing/broken PyAV completely
            with mock.patch.dict(sys.modules, {"av": None}):
                arr = voice_clone._load_audio_16k_mono(wp)
                self.assertEqual(arr.dtype, np.float32)
                self.assertEqual(arr.ndim, 1)
                self.assertAlmostEqual(len(arr), 8000, delta=64)

    def test_libcublas12_missing_switches_whisper_to_cpu_int8(self):
        created = []

        class FakeWhisperModel:
            def __init__(self, name, **kw):
                created.append((name, kw))

        fake_fw = types.SimpleNamespace(WhisperModel=FakeWhisperModel)
        fake_torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: True))
        with (
            mock.patch.dict(sys.modules, {"faster_whisper": fake_fw, "torch": fake_torch}),
            mock.patch.object(voice_clone, "_probe_cuda12_cublas", return_value=False),
        ):
            wm = voice_clone._load_whisper()
            self.assertIsNotNone(wm)
            self.assertEqual(created[0][1]["device"], "cpu")
            self.assertEqual(created[0][1]["compute_type"], "int8")

    def test_runtime_libcublas_error_falls_back_to_cpu_int8(self):
        # Simulate first transcribe() raising libcublas.so.12 RuntimeError -> reloads CPU int8 & succeeds!
        class FakeSeg:
            def __init__(self, text):
                self.text = text

        class BadCudaWM:
            def transcribe(self, *_a, **_kw):
                raise RuntimeError("Library libcublas.so.12 is not found or cannot be loaded")

        class GoodCpuWM:
            def transcribe(self, *_a, **_kw):
                return [FakeSeg("In this town")], None

        with tempfile.TemporaryDirectory() as td:
            wp = os.path.join(td, "chunk.wav")
            _write_pcm_wav(wp, dur_s=0.5, sr=24000)
            load_calls = []

            def fake_load(force_cpu=False):
                load_calls.append(force_cpu)
                return GoodCpuWM() if force_cpu else BadCudaWM()

            def fake_tts(_m, _r, _t, out_p, **_kw):
                _write_pcm_wav(out_p, dur_s=0.4, sr=24000)
                return True, ""

            with (
                mock.patch.object(voice_clone, "_load_f5_api", return_value=object()),
                mock.patch.object(voice_clone, "_clone_f5_api", side_effect=fake_tts),
                mock.patch.object(voice_clone, "_load_whisper", side_effect=fake_load),
                mock.patch.object(voice_clone, "_concat_wavs_with_pauses", side_effect=lambda pairs, out: _write_pcm_wav(out, 0.5)),
            ):
                ok = voice_clone._clone_chunked("f5", wp, ["In this town."], os.path.join(td, "out.wav"), ref_text="ref", asr_check=True)
                self.assertTrue(ok)
                self.assertIn(True, load_calls)  # force_cpu=True fallback triggered!


class TestStrictSubtitles(unittest.TestCase):
    def test_no_phantom_phrase_during_silence_pause(self):
        words = ["Stay", "warm.", "In", "this", "town."]
        # Long 1.2s dramatic pause between "warm." (ends 1.00) and "In" (starts 2.20)
        times = [[0.50, 0.72], [0.74, 1.00], [2.20, 2.35], [2.36, 2.55], [2.56, 2.85]]
        phrases = story_render.build_phrase_captions(words, times, total_dur=3.0)
        self.assertEqual(len(phrases), 2)
        t0, t1, wl = phrases[0]
        self.assertEqual(wl, ["Stay", "warm"])
        self.assertAlmostEqual(t0, 0.50)
        # Must end strictly within 60ms of real speech end (NOT stretched across the 1.2s silence!)
        self.assertLessEqual(t1, 1.06 + 1e-6)
        self.assertGreaterEqual(phrases[1][0], 2.20)

    def test_out_of_bounds_words_dropped_and_countdown_exact(self):
        words = ["Ten.", "Nine.", "Eight.", "Phantom"]
        times = [[0.10, 0.35], [0.80, 1.05], [1.50, 1.75], [5.50, 6.00]]
        phrases = story_render.build_phrase_captions(words, times, total_dur=2.0)
        self.assertEqual(len(phrases), 3)  # "Phantom" past 2.0s dropped!
        self.assertEqual(phrases[0][2], ["Ten"])
        self.assertLessEqual(phrases[0][1], 0.39 + 1e-6)
        with tempfile.TemporaryDirectory() as td:
            ass_p = os.path.join(td, "test.ass")
            n = story_render.write_ass_captions(ass_p, phrases, 1080, 1920)
            self.assertEqual(n, 3)
            with open(ass_p, encoding="utf-8") as f:
                txt = f.read()
            self.assertIn("}10\n", txt)
            self.assertIn("}9\n", txt)
            self.assertIn("}8\n", txt)
            # Count style must use bottom face-safe Alignment=2, NOT center Alignment=5!
            for line in txt.splitlines():
                if line.startswith("Style: Count,"):
                    fields = line.split(",")
                    self.assertEqual(fields[18], "2")


if __name__ == "__main__":
    importlib.invalidate_caches()
    unittest.main(verbosity=2)
