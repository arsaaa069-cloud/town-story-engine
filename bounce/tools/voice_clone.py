"""Open-source voice cloning (F5-TTS / XTTS-v2) + chunked ASR retry + FFmpeg mastering + timing alignment.

Cinema defaults for new_year_door:
  - VOICE_SPEED = 1.07 (natural cinematic pacing, no rushing)
  - VOICE_PITCH_PCT = 0.0 (deep natural voice, no chipmunk shift)
  - Dramatic pauses (0.35-0.45s) on countdowns, abyss fall, "Somebody was Leo.", and before "Stay warm."
  - Per-chunk synthesis + automatic faster-whisper ASR audit & retry on any mispronounced word
    (specifically guards the 8 tricky phrases: "every year", "ice", "shouted", "wiped the frost",
    "promise", "breath", "red coat", "New Year's Eve").
  - Crisp seamless-loop ending (tail_pad=0.08s right after the final Frost Door slam).
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

# Phrases that previously slurred in long single-shot F5-TTS runs
WATCH_PHRASES = [
    "every year",
    "ice",
    "shouted",
    "wiped the frost",
    "promise",
    "breath",
    "red coat",
    "new year's eve",
]


def _split_sentences(text):
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _probe_duration(path):
    r = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ], capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def _trim_ref_audio(ref_path, out_ref):
    """Prepare a clean 8-12s mono 24kHz WAV reference slice for reliable F5-TTS / XTTS-v2 cloning."""
    dur = _probe_duration(ref_path)
    trim = min(12.0, dur)
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", ref_path,
        "-ac", "1", "-ar", "24000",
        "-af", "highpass=f=70,silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.10,loudnorm=I=-18:TP=-2.0:LRA=11",
        "-t", f"{trim:.2f}",
        out_ref,
    ], check=True)
    return out_ref


def _log_onset_rms(wav_path, label):
    try:
        import wave
        import numpy as np
        with wave.open(wav_path, "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            raw = wf.readframes(min(wf.getnframes(), int(sr * 2.0)))
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if ch > 1:
            x = x[::ch]
        slices = []
        for a, b in ((0.0, 0.12), (0.12, 0.35), (0.35, 0.70), (0.70, 1.20)):
            seg = x[int(a * sr):int(b * sr)]
            rms = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
            slices.append(f"{a:.2f}-{b:.2f}s:{rms:.3f}")
        print(f"  [onset {label}] " + " | ".join(slices), flush=True)
    except Exception:
        pass


def _dramatic_pause_after(line):
    """Return extra silence (seconds) AFTER a line for cinematic rhythm & abyss hold."""
    low = line.strip().lower()
    if low in ("ten. nine. eight.", "five. four."):
        return 0.35
    if "i fell into the dark" in low:
        return 0.45  # extends ny_abyss falling beat cleanly to ~1.3-1.5s!
    if "somebody was leo" in low:
        return 0.45
    if "reached out and gripped" in low or "i remembered the dark" in low:
        return 0.18
    if "his coat collar from behind" in low:
        return 0.40  # silent breath right before "Stay warm."
    if low.startswith("stay warm"):
        return 0.38
    return 0.12


_ONES = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen",
]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _int_to_words(n):
    if n < 20:
        return _ONES[n]
    if n < 100:
        q, r = divmod(n, 10)
        return _TENS[q] + ("" if r == 0 else f" {_ONES[r]}")
    if n < 1000:
        q, r = divmod(n, 100)
        return f"{_ONES[q]} hundred" + ("" if r == 0 else f" {_int_to_words(r)}")
    return str(n)


def numbers_to_words(text):
    """Convert short numeric tokens/countdowns (e.g. '10, 9, 8' -> 'ten, nine, eight', '365' -> 'three hundred sixty five') before TTS."""
    def _rep(m):
        val = int(m.group(0))
        if 0 <= val <= 999:
            return _int_to_words(val)
        return m.group(0)

    return re.sub(r"\b\d{1,3}\b", _rep, str(text))


def _validate_raw_wav(path, min_bytes=10 * 1024):
    """Verify raw WAV exists, meets min_bytes (10 KB), and has a readable non-empty audio header."""
    if not path or not os.path.isfile(path):
        return False, "file missing"
    size = os.path.getsize(path)
    if size < int(min_bytes):
        return False, f"file too small ({size} bytes < {int(min_bytes)})"
    try:
        import wave
        with wave.open(path, "rb") as wf:
            sr = wf.getframerate()
            nf = wf.getnframes()
            if sr <= 0 or nf <= 0 or (nf / float(sr)) < 0.2:
                return False, f"empty/truncated wav (frames={nf}, sr={sr})"
        return True, f"valid wav ({size} bytes, {nf / float(sr):.2f}s)"
    except Exception:
        # Try ffprobe as fallback for non-PCM containers
        try:
            dur = _probe_duration(path)
            if dur >= 0.2:
                return True, f"valid audio ({size} bytes, {dur:.2f}s)"
            return False, f"duration too short ({dur:.2f}s)"
        except Exception as e:
            return False, f"corrupt audio header ({e})"


def _group_chunks(lines, max_words=24):
    """Group short lines into crisp 1-2 sentence chunks, converting digits to words and isolating dramatic/watch lines."""
    chunks = []
    cur = []
    cur_w = 0
    for raw_ln in lines:
        ln = numbers_to_words(raw_ln)
        low = ln.lower()
        is_special = any(p in low for p in WATCH_PHRASES) or any(k in low for k in (
            "ten. nine. eight.", "five. four.", "somebody was leo", "stay warm",
            "i fell into the dark", "on day three hundred sixty five",
        ))
        lw = len(ln.split())
        if is_special:
            if cur:
                chunks.append((" ".join(cur), _dramatic_pause_after(cur[-1])))
                cur, cur_w = [], 0
            # Keep countdown numbers cleanly spaced for natural pauses
            gen = (
                ln.replace("Ten. Nine. Eight.", "Ten... Nine... Eight.")
                .replace("ten. nine. eight.", "ten... nine... eight.")
                .replace("Five. Four.", "Five... Four.")
                .replace("five. four.", "five... four.")
            )
            chunks.append((gen, _dramatic_pause_after(ln)))
            continue
        if cur and (cur_w + lw > max_words):
            chunks.append((" ".join(cur), _dramatic_pause_after(cur[-1])))
            cur, cur_w = [], 0
        cur.append(ln)
        cur_w += lw
    if cur:
        chunks.append((" ".join(cur), 0.0))
    return chunks


def _load_f5_api():
    """Load F5-TTS ONCE into GPU VRAM via Python API so 52 chunks finish in ~1-3 min on T4."""
    try:
        import torch
        from f5_tts.api import F5TTS
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"  [F5-TTS] loading F5TTS_v1_Base ONCE on {dev}...", flush=True)
        t0 = time.perf_counter()
        try:
            model = F5TTS(model="F5TTS_v1_Base", device=dev)
        except TypeError:
            try:
                model = F5TTS(model_type="F5-TTS_v1", device=dev)
            except TypeError:
                model = F5TTS(device=dev)
        print(f"  [F5-TTS] loaded in {time.perf_counter() - t0:.1f}s (resident in VRAM for all chunks)", flush=True)
        return model
    except Exception as e:
        print(f"  [F5-TTS] Python API unavailable ({e}); will fall back to CLI/XTTS.", flush=True)
        return None


def _clone_f5_api(f5_model, ref_wav, gen_text, out_raw, ref_text="", speed=1.0, seed=None):
    """Run in-memory F5-TTS inference (zero model reload, never passes remove_silence=True)."""
    if f5_model is None:
        return False, "F5-TTS API model not loaded"
    kwargs = {
        "ref_file": ref_wav,
        "ref_text": ref_text,
        "gen_text": gen_text,
        "file_wave": out_raw,
        "speed": float(speed),
        "remove_silence": False,
    }
    if seed is not None:
        kwargs["seed"] = int(seed)
    res = None
    try:
        res = f5_model.infer(**kwargs)
    except TypeError:
        # Fallback for older/newer f5-tts signatures omitting remove_silence or seed
        kwargs.pop("remove_silence", None)
        try:
            res = f5_model.infer(**kwargs)
        except TypeError:
            kwargs.pop("seed", None)
            try:
                res = f5_model.infer(**kwargs)
            except Exception as e:
                return False, str(e)
    except Exception as e:
        return False, str(e)

    if not os.path.isfile(out_raw) and isinstance(res, tuple) and len(res) >= 2:
        try:
            import soundfile as sf
            wav_arr, sr = res[0], int(res[1])
            sf.write(out_raw, wav_arr, sr)
        except Exception as e:
            return False, f"Failed writing F5-TTS output WAV: {e}"
    return os.path.isfile(out_raw) and os.path.getsize(out_raw) > 256, ""


def _clone_f5(ref_wav, gen_text, out_raw, ref_text="", speed=1.0, seed=None):
    """Fallback F5-TTS CLI runner (used ONLY if Python API failed to load)."""
    if shutil.which("f5-tts_infer-cli") is None:
        return False, "f5-tts_infer-cli not found"
    tmp_dir = tempfile.mkdtemp(prefix="f5_out_")
    cmd = [
        "f5-tts_infer-cli",
        "--model", "F5TTS_v1_Base",
        "--ref_audio", ref_wav,
        "--ref_text", ref_text,
        "--gen_text", gen_text,
        "--output_dir", tmp_dir,
        "--output_file", os.path.basename(out_raw),
        "--speed", f"{float(speed):.2f}",
    ]
    if seed is not None:
        cmd += ["--seed", str(int(seed))]
    r = subprocess.run(cmd, capture_output=True, text=True)
    cand = os.path.join(tmp_dir, os.path.basename(out_raw))
    if r.returncode != 0 or not os.path.isfile(cand):
        cmd2 = [
            "f5-tts_infer-cli",
            "--model", "F5TTS_v1_Base",
            "--ref_audio", ref_wav,
            "--ref_text", ref_text,
            "--gen_text", gen_text,
            "--output_dir", tmp_dir,
            "--output_file", os.path.basename(out_raw),
        ]
        r2 = subprocess.run(cmd2, capture_output=True, text=True)
        if r2.returncode != 0 or not os.path.isfile(cand):
            err = ((r.stderr or "") + "\n" + (r2.stderr or ""))[-1200:]
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return False, err
    shutil.copy2(cand, out_raw)
    shutil.rmtree(tmp_dir, ignore_errors=True)
    return True, ""


def _load_xtts_api():
    """Load XTTS-v2 ONCE on fallback so it never reloads per chunk."""
    try:
        import torch
        from TTS.api import TTS
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"  [XTTS-v2] loading fallback model ONCE on {device}...", flush=True)
        return TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
    except Exception as e:
        print(f"  [XTTS-v2] unavailable ({e})", flush=True)
        return None


def _clone_xtts(xtts_model, ref_wav, gen_text, out_raw):
    """Fallback XTTS-v2 cloning via resident Coqui TTS model."""
    if xtts_model is None:
        return False, "XTTS-v2 model not loaded"
    try:
        xtts_model.tts_to_file(text=gen_text, speaker_wav=ref_wav, language="en", file_path=out_raw)
        return os.path.isfile(out_raw), ""
    except Exception as e:
        return False, str(e)


def _norm_words(txt):
    return re.findall(r"[a-z0-9']+", txt.lower())


def _probe_cuda12_cublas():
    """Return True if libcublas.so.12 is loadable (preloading nvidia-cublas wheel path if present)."""
    import ctypes
    import glob
    try:
        ctypes.CDLL("libcublas.so.12", mode=ctypes.RTLD_GLOBAL)
        return True
    except OSError:
        pass
    for p in glob.glob("/usr/local/lib/python*/dist-packages/nvidia/cublas/lib/libcublas.so.12*"):
        try:
            ctypes.CDLL(p, mode=ctypes.RTLD_GLOBAL)
            return True
        except OSError:
            pass
    return False


def _load_whisper(force_cpu=False):
    try:
        from faster_whisper import WhisperModel
        import torch
        use_cuda = (not force_cpu) and torch.cuda.is_available() and _probe_cuda12_cublas()
        dev = "cuda" if use_cuda else "cpu"
        ctype = "float16" if dev == "cuda" else "int8"
        if (not force_cpu) and torch.cuda.is_available() and not use_cuda:
            print("  [ASR] libcublas.so.12 not found (CUDA 13 env) -> using fast CPU int8 for faster-whisper!", flush=True)
        print(f"  [ASR] loading faster-whisper small.en on {dev} ({ctype})...", flush=True)
        t0 = time.perf_counter()
        kw = {"device": dev, "compute_type": ctype}
        if dev == "cpu":
            kw["cpu_threads"] = max(2, min(8, os.cpu_count() or 2))
        wm = WhisperModel("small.en", **kw)
        print(f"  [ASR] loaded in {time.perf_counter() - t0:.1f}s (using soundfile/scipy 16kHz, bypassing PyAV)", flush=True)
        return wm
    except Exception as e:
        print(f"  [ASR] faster-whisper unavailable ({e}); skipping auto-ASR retry.", flush=True)
        return None


def _load_audio_16k_mono(wav_path):
    """Read WAV via soundfile/scipy into contiguous float32 16kHz mono numpy array (bypasses av.open!)."""
    import numpy as np
    audio = None
    sr = None
    try:
        import soundfile as sf
        audio, sr = sf.read(wav_path, dtype="float32", always_2d=False)
    except Exception:
        from scipy.io import wavfile
        sr, raw = wavfile.read(wav_path)
        if raw.dtype == np.int16:
            audio = raw.astype(np.float32) / 32768.0
        elif raw.dtype == np.int32:
            audio = raw.astype(np.float32) / 2147483648.0
        elif raw.dtype == np.uint8:
            audio = (raw.astype(np.float32) - 128.0) / 128.0
        else:
            audio = raw.astype(np.float32)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    sr = int(sr)
    if sr != 16000 and len(audio) > 0:
        try:
            from scipy.signal import resample_poly
            g = math.gcd(16000, sr)
            audio = resample_poly(audio, 16000 // g, sr // g).astype(np.float32)
        except Exception:
            n_out = max(1, int(round(len(audio) * 16000.0 / sr)))
            audio = np.interp(
                np.linspace(0.0, len(audio) - 1, n_out, dtype=np.float64),
                np.arange(len(audio), dtype=np.float64),
                audio.astype(np.float64),
            ).astype(np.float32)
    return np.ascontiguousarray(audio, dtype=np.float32)


def _transcribe_wav(wm, wav_path):
    audio_np = _load_audio_16k_mono(wav_path)
    segs, _info = wm.transcribe(audio_np, language="en", beam_size=3, vad_filter=False)
    return " ".join(s.text.strip() for s in segs).strip()


def _check_watch_phrases(expected, actual):
    exp_l = " ".join(_norm_words(numbers_to_words(expected)))
    act_l = " ".join(_norm_words(numbers_to_words(actual)))
    bad = []
    for p in WATCH_PHRASES:
        pn = " ".join(_norm_words(p))
        if pn in exp_l and pn not in act_l:
            bad.append(p)
    return bad


def _check_first_word(expected, actual):
    """Return True if the first normalized word of expected is present near the start of actual ASR output."""
    ew = _norm_words(numbers_to_words(expected))
    aw = _norm_words(numbers_to_words(actual))
    if not ew:
        return True
    if not aw:
        return False
    return ew[0] in aw[:2]


def _concat_wavs_with_pauses(chunk_pairs, out_raw):
    """Concatenate [(wav_path, pause_after_sec), ...] cleanly at 24kHz mono PCM."""
    inputs = []
    fparts = []
    for idx, (wp, pause_s) in enumerate(chunk_pairs):
        inputs += ["-i", wp]
        fparts.append(f"[{idx}:a]aresample=24000,aformat=sample_fmts=s16:channel_layouts=mono[a{idx}]")
        if pause_s > 0.01 and idx + 1 < len(chunk_pairs):
            pad_lbl = f"p{idx}"
            fparts.append(f"aevalsrc=0:d={pause_s:.3f}:s=24000[{pad_lbl}]")
    order = []
    for idx, (_wp, pause_s) in enumerate(chunk_pairs):
        order.append(f"[a{idx}]")
        if pause_s > 0.01 and idx + 1 < len(chunk_pairs):
            order.append(f"[p{idx}]")
    total_streams = len(order)
    fgraph = ";".join(fparts) + ";" + "".join(order) + f"concat=n={total_streams}:v=0:a=1[outa]"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", *inputs,
        "-filter_complex", fgraph, "-map", "[outa]",
        "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", out_raw,
    ], check=True)
    return out_raw


def _clone_chunked(engine, ref_wav, lines, out_raw, ref_text="", asr_check=True):
    chunks = _group_chunks(lines)
    n_ch = len(chunks)
    print(f"  [chunked TTS] {n_ch} clean chunks (dramatic pauses + watch-phrase isolation, max 2 attempts/chunk)", flush=True)

    f5_model = _load_f5_api() if engine in ("auto", "f5") else None
    xtts_model = None
    if engine == "xtts":
        xtts_model = _load_xtts_api()
    wm = _load_whisper() if asr_check else None
    wm_cpu_fallback = False

    def _safe_asr(wav_p):
        nonlocal wm, wm_cpu_fallback
        if wm is None:
            return None
        try:
            return _transcribe_wav(wm, wav_p)
        except Exception as e:
            if not wm_cpu_fallback:
                wm_cpu_fallback = True
                print(f"  [ASR] CUDA runtime error ({e}); switching faster-whisper to CPU int8...", flush=True)
                wm = _load_whisper(force_cpu=True)
                if wm is not None:
                    try:
                        return _transcribe_wav(wm, wav_p)
                    except Exception as e2:
                        print(f"  [ASR] CPU fallback failed ({e2}); disabling ASR retry.", flush=True)
            else:
                print(f"  [ASR] transcribe failed ({e}); disabling ASR retry.", flush=True)
            wm = None
            return None

    # Pre-transcribe ref_wav ONCE with faster-whisper so F5-TTS doesn't spin up a 2nd transformers Whisper model!
    if (not ref_text.strip()) and wm is not None:
        rt_est = _safe_asr(ref_wav)
        if rt_est:
            ref_text = rt_est
            print(f"  [ref_text cached] {ref_text!r}", flush=True)

    tmp_dir = tempfile.mkdtemp(prefix="nyd_chunks_")
    stitched = []
    t_all = time.perf_counter()
    try:
        for ci, (ctext, pause_s) in enumerate(chunks):
            t_c0 = time.perf_counter()
            best_wav = None
            best_bad = None
            best_asr = ""
            attempts = 2 if wm is not None else 1
            used_att = 0
            for att in range(attempts):
                used_att = att + 1
                cand = os.path.join(tmp_dir, f"c_{ci:02d}_a{att}.wav")
                seed = 1000 + ci * 17 + att * 131
                ok = False
                err = ""
                if engine in ("auto", "f5"):
                    if f5_model is not None:
                        ok, err = _clone_f5_api(f5_model, ref_wav, ctext, cand, ref_text=ref_text, speed=1.0, seed=seed)
                    else:
                        ok, err = _clone_f5(ref_wav, ctext, cand, ref_text=ref_text, speed=1.0, seed=seed)
                if not ok and engine in ("auto", "xtts"):
                    if xtts_model is None:
                        xtts_model = _load_xtts_api()
                    ok, err = _clone_xtts(xtts_model, ref_wav, ctext, cand)
                if not ok or not os.path.isfile(cand):
                    raise RuntimeError(f"Chunk {ci} TTS failed: {err}")
                if wm is None:
                    best_wav = cand
                    break
                asr_txt = _safe_asr(cand)
                if asr_txt is None:
                    best_wav = cand
                    best_bad = []
                    break
                bad = _check_watch_phrases(ctext, asr_txt)
                if not _check_first_word(ctext, asr_txt):
                    fw_exp = _norm_words(numbers_to_words(ctext))[0]
                    bad.append(f"FIRST_WORD({fw_exp})")
                if best_wav is None or len(bad) < len(best_bad):
                    best_wav, best_bad, best_asr = cand, bad, asr_txt
                if not bad:
                    break
                if att + 1 < attempts:
                    print(f"    [retry {att+1}/{attempts}] chunk {ci+1}/{n_ch} missed {bad} | asr={asr_txt!r}", flush=True)
            dt_c = time.perf_counter() - t_c0
            if wm is None:
                status = "NO ASR"
            elif not best_bad:
                status = "ASR OK" if used_att == 1 else f"ASR OK (try {used_att})"
            else:
                status = f"FLAGGED {best_bad} | asr={best_asr!r}"
            print(f"  [{ci + 1:02d}/{n_ch}] {dt_c:.2f}s | {status}", flush=True)
            stitched.append((best_wav, pause_s))

        print(f"  [chunked TTS] synthesized {n_ch} chunks in {time.perf_counter() - t_all:.1f}s — concatenating...", flush=True)
        _concat_wavs_with_pauses(stitched, out_raw)
        _log_onset_rms(out_raw, "raw")
        if wm is not None:
            t_asr = time.perf_counter()
            full_asr = _safe_asr(out_raw)
            if full_asr is not None:
                missed = _check_watch_phrases(" ".join(lines), full_asr)
                fw_ok = _check_first_word(lines[0] if lines else "", full_asr)
                print(f"\n=== ASR AUDIT (FULL CLONED VOICE, {time.perf_counter() - t_asr:.1f}s) ===", flush=True)
                print(f"  First word check: {'OK ✓' if fw_ok else 'WARNING (check onset!)'}", flush=True)
                print(f"  Flagged watch phrases ({len(missed)}/8): {missed if missed else 'NONE ✓ (ALL 8 CLEAN!)'}", flush=True)
                print(f"  Head: {full_asr[:160]!r}", flush=True)
                print(f"  Tail: {full_asr[-160:]!r}", flush=True)
                print("=====================================\n", flush=True)
        return True
    finally:
        # Release resident GPU models cleanly so Blender has full T4 VRAM afterward
        del f5_model, xtts_model, wm
        try:
            import gc
            import torch
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
        shutil.rmtree(tmp_dir, ignore_errors=True)


def master_voice_ffmpeg(raw_wav, out_vo, speed=1.07, pitch_pct=0.0, tail_pad=0.08, lead_pad=0.04):
    """Apply soft 40ms lead-in pad + natural speed + optional pitch + clean EQ/comp/loudnorm + crisp seamless-loop tail."""
    speed = max(0.95, min(1.30, float(speed)))
    pitch_k = 1.0 + (float(pitch_pct) / 100.0)
    atempo_comp = speed / pitch_k
    if not (0.5 <= atempo_comp <= 2.0):
        raise ValueError(f"Compensated atempo out of bounds: {atempo_comp}")
    lead_ms = max(0, int(round(float(lead_pad) * 1000)))

    # Gentle dead-silence trim + 40ms lead-in pad so opening words never clip; trim trailing dead silence for tight Shorts loop!
    af_parts = [
        "aresample=48000",
        "highpass=f=75",
        "equalizer=f=220:width_type=o:width=1.2:g=1.6",
        "equalizer=f=3200:width_type=o:width=1.5:g=2.0",
        "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3",
    ]
    if abs(pitch_pct) > 0.05:
        af_parts.append(f"asetrate={int(round(48000 * pitch_k))},aresample=48000,atempo={atempo_comp:.6f}")
    else:
        af_parts.append(f"atempo={speed:.6f}")
    af_parts += [
        "loudnorm=I=-16:TP=-1.5:LRA=9",
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.01",
        "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,areverse",
        f"adelay={lead_ms}",
    ]
    if tail_pad > 0.005:
        af_parts.append(f"apad=pad_dur={tail_pad:.3f}")
    af = ",".join(af_parts)
    os.makedirs(os.path.dirname(os.path.abspath(out_vo)) or ".", exist_ok=True)
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", raw_wav,
        "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
        "-af", af,
        out_vo,
    ], check=True)
    _log_onset_rms(out_vo, "mastered")
    return _probe_duration(out_vo)


def _read_mono_f32(wav_path):
    """Read WAV file as (mono float32 numpy array, sample_rate)."""
    import numpy as np
    try:
        import soundfile as sf
        x, sr = sf.read(wav_path, dtype="float32", always_2d=False)
        if x.ndim > 1:
            x = x.mean(axis=1)
        return np.ascontiguousarray(x, dtype=np.float32), int(sr)
    except Exception:
        import wave
        with wave.open(wav_path, "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            raw = wf.readframes(wf.getnframes())
        if sw == 2:
            x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        elif sw == 4:
            x = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
        else:
            x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        if ch > 1:
            x = x.reshape(-1, ch).mean(axis=1)
        return np.ascontiguousarray(x, dtype=np.float32), int(sr)


def _write_mono_pcm16(wav_path, x, sr):
    import wave
    import numpy as np
    pcm = np.clip(x, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm16.tobytes())


def tighten_pacing_wav(wav_path, out_wav, max_pause_s=0.10, silence_thresh_db=-40.0, lead_pad=0.04, protected_pauses=None):
    """Compress long non-dramatic silent gaps down to 80-120ms while preserving lead_pad=0.04s and dramatic pauses.

    Returns (time_map, new_duration_sec) where time_map is [(old_t0, old_t1, new_t0, new_t1), ...].
    """
    import numpy as np
    x, sr = _read_mono_f32(wav_path)
    n = len(x)
    if n == 0:
        _write_mono_pcm16(out_wav, x, sr)
        return [], 0.0

    target_gap_s = max(0.08, min(0.12, float(max_pause_s)))
    win = max(1, int(round(0.010 * sr)))  # 10ms RMS frames
    n_win = max(1, (n + win - 1) // win)
    pad_n = n_win * win - n
    xp = np.pad(x, (0, pad_n)) if pad_n > 0 else x
    rms = np.sqrt(np.mean(xp.reshape(n_win, win) ** 2, axis=1))
    thr = 10.0 ** (float(silence_thresh_db) / 20.0)
    active = rms >= thr

    if not np.any(active):
        _write_mono_pcm16(out_wav, x, sr)
        dur = n / float(sr)
        return [(0.0, dur, 0.0, dur)], dur

    # Build contiguous silence runs
    first_act = int(np.argmax(active))
    last_act = int(n_win - 1 - np.argmax(active[::-1]))
    prot = [(float(a), float(b)) for a, b in (protected_pauses or [])]

    def _is_protected(s0, s1):
        for pa, pb in prot:
            if min(s1, pb) > max(s0, pa):
                return True
        return False

    keep_ranges = []  # list of (start_sample, end_sample)
    lead_n = int(round(max(0.0, float(lead_pad)) * sr))
    start_s = max(0, first_act * win - lead_n)
    end_limit = min(n, (last_act + 1) * win + int(round(0.08 * sr)))

    # If lead_pad was larger than existing air before first_act, prepend clean zero pad
    prepend_n = max(0, lead_n - first_act * win)

    cur_w = first_act
    seg_start = start_s
    while cur_w <= last_act:
        if not active[cur_w]:
            g_start_w = cur_w
            while cur_w <= last_act and not active[cur_w]:
                cur_w += 1
            g_end_w = cur_w
            gs = g_start_w * win
            ge = min(end_limit, g_end_w * win)
            gap_dur = (ge - gs) / float(sr)
            if gap_dur > target_gap_s + 0.02 and not _is_protected(gs / float(sr), ge / float(sr)):
                half_keep = int(round((target_gap_s * 0.5) * sr))
                keep_ranges.append((seg_start, min(n, gs + half_keep)))
                seg_start = max(0, ge - half_keep)
        else:
            cur_w += 1
    keep_ranges.append((seg_start, end_limit))

    # Concatenate kept slices with tiny 4ms anti-click taper at splice edges
    pieces = []
    time_map = []
    out_pos = 0
    if prepend_n > 0:
        pieces.append(np.zeros(prepend_n, dtype=np.float32))
        out_pos += prepend_n
    fade_n = max(1, int(round(0.004 * sr)))
    for ki, (s0, s1) in enumerate(keep_ranges):
        if s1 <= s0:
            continue
        sl = x[s0:s1].copy()
        fn = min(fade_n, len(sl) // 4)
        if fn > 1:
            if ki > 0:
                sl[:fn] *= np.linspace(0.0, 1.0, fn, dtype=np.float32)
            if ki + 1 < len(keep_ranges):
                sl[-fn:] *= np.linspace(1.0, 0.0, fn, dtype=np.float32)
        pieces.append(sl)
        time_map.append((s0 / float(sr), s1 / float(sr), out_pos / float(sr), (out_pos + len(sl)) / float(sr)))
        out_pos += len(sl)

    y = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
    _write_mono_pcm16(out_wav, y, sr)
    return time_map, round(len(y) / float(sr), 4)


def map_time(t_old, time_map, new_dur):
    """Map an old timestamp strictly monotonically through tighten_pacing_wav()'s time_map."""
    if not time_map:
        return max(0.0, min(float(new_dur), float(t_old)))
    t = float(t_old)
    if t <= time_map[0][0]:
        return time_map[0][2]
    for a0, a1, b0, b1 in time_map:
        if t <= a1:
            if a1 <= a0:
                return b0
            u = max(0.0, min(1.0, (t - a0) / (a1 - a0)))
            return b0 + u * (b1 - b0)
        if t < a0:
            return b0
    return float(new_dur)


def remap_timings(tm, time_map, new_dur):
    """Strictly recalculate word timings.json against tightened audio duration."""
    out = dict(tm)
    new_times = []
    for pair in tm.get("times", []):
        t0 = map_time(pair[0], time_map, new_dur)
        t1 = map_time(pair[1] if len(pair) > 1 else pair[0] + 0.05, time_map, new_dur)
        t0 = max(0.0, min(float(new_dur), t0))
        t1 = max(t0 + 0.01, min(float(new_dur), t1)) if t0 < float(new_dur) else float(new_dur)
        new_times.append([round(t0, 3), round(t1, 3)])
    out["times"] = new_times
    out["duration"] = round(float(new_dur), 3)
    return out


def _proportional_timings(lines, total_dur, tail_pad=0.08, lead_pad=0.04):
    """Clean fallback word-level timings proportional to spoken word lengths, honoring lead_pad and tail_pad."""
    speech_dur = max(0.5, total_dur - tail_pad - lead_pad)
    words = []
    weights = []
    line_ranges = []
    idx = 0
    for ln in lines:
        toks = [w for w in ln.split() if w.strip()]
        if not toks:
            continue
        start_i = idx
        for w in toks:
            clean = re.sub(r"[^A-Za-z0-9']+", "", w)
            wt = max(1.5, len(clean) * 0.85 + 1.0)
            if w.endswith((".", "!", "?")):
                wt += 2.8
            elif w.endswith((",", ":", ";")):
                wt += 1.2
            words.append(w)
            weights.append(wt)
            idx += 1
        line_ranges.append([start_i, idx])
    wsum = sum(weights) or 1.0
    cur = lead_pad
    avail = max(0.4, speech_dur)
    times = []
    for wt in weights:
        dt = avail * (wt / wsum)
        times.append([round(cur, 3), round(cur + dt * 0.92, 3)])
        cur += dt
    return {
        "duration": round(total_dur, 3),
        "words": words,
        "times": times,
        "lines": lines,
        "line_ranges": line_ranges,
        "speed": 1.0,
    }


def _print_head_words(tm, n=5):
    pairs = []
    for w, (t0, t1) in zip(tm.get("words", [])[:n], tm.get("times", [])[:n]):
        pairs.append(f"{w!r}@{t0:.2f}-{t1:.2f}s")
    if pairs:
        print("  [align head] " + " ".join(pairs), flush=True)


def align_timings(vo_wav, lines, out_timings, tail_pad=0.08, lead_pad=0.04):
    """Try pocketsphinx alignment first; fall back cleanly to proportional timings."""
    dur = _probe_duration(vo_wav)
    try:
        import pocketsphinx  # noqa: F401
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        align_py = os.path.join(root, "audio_tools", "align.py")
        if os.path.isfile(align_py):
            with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
                tf.write("\n".join(lines) + "\n")
                txt_p = tf.name
            try:
                r = subprocess.run([sys.executable, align_py, vo_wav, txt_p, out_timings], capture_output=True, text=True)
                if r.returncode == 0 and os.path.isfile(out_timings):
                    tm = json.load(open(out_timings, encoding="utf-8"))
                    tm["duration"] = round(dur, 3)
                    json.dump(tm, open(out_timings, "w", encoding="utf-8"), indent=2)
                    print(f"  [align] pocketsphinx aligned {len(tm.get('words', []))} words (dur={dur:.2f}s)", flush=True)
                    _print_head_words(tm)
                    return tm
            finally:
                if os.path.exists(txt_p):
                    os.remove(txt_p)
    except Exception:
        pass
    tm = _proportional_timings(lines, dur, tail_pad=tail_pad, lead_pad=lead_pad)
    json.dump(tm, open(out_timings, "w", encoding="utf-8"), indent=2)
    print(f"  [align] proportional timings written for {len(tm['words'])} words (dur={dur:.2f}s)", flush=True)
    _print_head_words(tm)
    return tm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True, help="Path to ref_voice.wav (voice timbre reference)")
    ap.add_argument("--script", required=True, help="Path to script.txt")
    ap.add_argument("--sentences", type=int, default=0, help="If >0, clone only first N lines (DEMO mode)")
    ap.add_argument("--out-raw", required=True, help="Path to cache raw cloned WAV")
    ap.add_argument("--out-vo", required=True, help="Path to mastered vo.wav")
    ap.add_argument("--timings", default=None, help="Optional timings.json output path")
    ap.add_argument("--engine", default="auto", choices=["auto", "f5", "xtts"])
    ap.add_argument("--speed", type=float, default=1.07, help="Speedup factor (default 1.07x natural cinematic)")
    ap.add_argument("--pitch-pct", type=float, default=0.0, help="Pitch shift percent (default 0.0%% natural)")
    ap.add_argument("--tail-pad", type=float, default=0.08, help="Tiny loop-end pad after final slam (seconds)")
    ap.add_argument("--reuse-raw", action="store_true", help="Skip cloning if --out-raw is valid and >=10KB (auto-regenerates otherwise)")
    ap.add_argument("--asr-check", action="store_true", help="Audit/retry pronunciation via faster-whisper")
    ap.add_argument("--tight-pacing", action="store_true", help="Compress long empty pauses down to 80-120ms (keeps lead_pad=0.04s & dramatic pauses)")
    ap.add_argument("--max-pause", type=float, default=0.10, help="Target max non-dramatic pause in seconds for --tight-pacing (clamped 0.08..0.12)")
    ap.add_argument("--ref-text", default="", help="Optional transcript of ref_voice.wav for F5-TTS")
    args = ap.parse_args()

    with open(args.script, encoding="utf-8") as _sf:
        all_lines = _split_sentences(_sf.read())
    lines = all_lines[: args.sentences] if args.sentences > 0 else all_lines
    gen_text = " ".join(lines)
    print(f"Voice clone target: {len(lines)} lines, {len(gen_text.split())} words (speed={args.speed}, pitch={args.pitch_pct:+.1f}%)", flush=True)

    os.makedirs(os.path.dirname(os.path.abspath(args.out_raw)) or ".", exist_ok=True)
    reuse_ok = False
    if args.reuse_raw:
        reuse_ok, reason = _validate_raw_wav(args.out_raw, min_bytes=10 * 1024)
        if reuse_ok:
            print(f"  [cache] reusing existing raw clone: {args.out_raw} ({reason})", flush=True)
        else:
            print(f"  [WARN] --reuse-raw invalid for {args.out_raw}: {reason} -> regenerating fresh raw clone!", flush=True)
    if not reuse_ok:
        tmp_ref = os.path.join(tempfile.gettempdir(), "nyd_ref_clean.wav")
        _trim_ref_audio(args.ref, tmp_ref)
        _clone_chunked(args.engine, tmp_ref, lines, args.out_raw, ref_text=args.ref_text, asr_check=args.asr_check)

    dur = master_voice_ffmpeg(args.out_raw, args.out_vo, speed=args.speed, pitch_pct=args.pitch_pct, tail_pad=args.tail_pad, lead_pad=0.04)
    print(f"Mastered voice ready: {args.out_vo} ({dur:.2f}s)", flush=True)

    protected = []
    if args.tight_pacing:
        # Derive protected dramatic pause windows from optional pre-existing timings.json or script cues
        if args.timings and os.path.isfile(args.timings):
            try:
                _old_tm = json.load(open(args.timings, encoding="utf-8"))
                _ow = [str(w).lower() for w in _old_tm.get("words", [])]
                _ot = _old_tm.get("times", [])
                for _i in range(len(_ow) - 1):
                    if _i + 1 >= len(_ot):
                        break
                    _ctx = " ".join(_ow[max(0, _i - 3):_i + 1])
                    if _dramatic_pause_after(_ctx) >= 0.30:
                        protected.append((float(_ot[_i][1]), float(_ot[_i + 1][0]) + 0.02))
            except Exception:
                pass
        _tp_tmp = args.out_vo + ".tp.wav"
        _tmap, _new_dur = tighten_pacing_wav(
            args.out_vo, _tp_tmp,
            max_pause_s=args.max_pause,
            lead_pad=0.04,
            protected_pauses=protected,
        )
        os.replace(_tp_tmp, args.out_vo)
        print(f"  [tight-pacing] {dur:.2f}s -> {_new_dur:.2f}s (max_pause={max(0.08, min(0.12, args.max_pause)):.2f}s, protected={len(protected)})", flush=True)
        dur = _new_dur
        if args.timings and os.path.isfile(args.timings):
            try:
                _old_tm = json.load(open(args.timings, encoding="utf-8"))
                _remapped = remap_timings(_old_tm, _tmap, _new_dur)
                json.dump(_remapped, open(args.timings, "w", encoding="utf-8"), indent=2)
            except Exception:
                pass

    if args.timings:
        align_timings(args.out_vo, lines, args.timings, tail_pad=args.tail_pad, lead_pad=0.04)


if __name__ == "__main__":
    main()
