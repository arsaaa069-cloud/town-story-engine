"""Yellow_umbrella_v2 3-voice F5-TTS + Whisper + dual-music & multi-layer SFX pipeline.

Priority rules:
- Reads script.txt, storyboard.md, RULES.md, faces_manifest.md, and audio/* directly
  from Drive project dir (default: /content/drive/MyDrive/Yellow_umbrella_v2) without
  overwriting Drive sources with repo copies.
- Cleans ref_voice.wav / ref_maya.wav / ref_father.wav to 24 kHz mono WAV, trimming
  edge silence and capping Maya/Father refs (>10s or repeats) cleanly to 4-9s single phrase.
- Splits script into Narrator (hero), Maya (exact 4 lines @ 1.0x), and Father (exact 1 line @ 1.0x).
- Act 1 Narrator accelerated 1.15x (pauses <= 0.15s); Act 2 Narrator strictly 1.0x.
- [PAUSE 1.2s ...] markers are NOT spoken -> exact 1.2s silence in vo.wav.
- Normalizes vo.wav to -14 LUFS, then runs faster-whisper AFTER speedup & concatenation
  using soundfile/scipy 16 kHz float32 arrays (bypassing PyAV for Python 3.13).
- Mixes bg_music1.mp3 (-24 dB, acrossfade loop, 12ms hard cut at pause) + sfx_crash.wav (-11 dB)
  + Act 2 bg_music2.mp3 (-23 dB, starts at 40-120 Hz bass peak in last third / ~0:55 + acrossfade loop)
  + sfx_rain.wav (-20 dB) + sfx_clock.wav / sfx_shutter.wav (-18 dB) -> audio/final_audio.wav.
"""
import argparse
import inspect
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave

import numpy as np
import soundfile as sf

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

DEFAULT_DRIVE_DIR = "/content/drive/MyDrive/Yellow_umbrella_v2"
SR = 24000

MAYA_EXACT_LINES = (
    "no excuses i need to spot you from three blocks away",
    "stop being grumpy it's just rain",
    "proof i got you outside",
    "don't break the rest of it okay see you at the bus stop",
)
FATHER_EXACT_LINES = (
    "nine o'clock kid",
)
PAUSE_RE = re.compile(r"\[\s*PAUSE\s*([0-9]+(?:\.[0-9]+)?)s?(?:\s*\|\s*([^\]]+))?\s*\]", re.IGNORECASE)


def _norm_line(s):
    s = s.lower().strip()
    s = s.replace("’", "'").replace("“", '"').replace("”", '"').replace("—", " ").replace("–", " ")
    s = re.sub(r"[^a-z0-9'\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sync_from_drive(drive_dir, clip_dir):
    """Copy Drive Yellow_umbrella_v2 inputs into clip_dir without modifying Drive originals."""
    os.makedirs(clip_dir, exist_ok=True)
    os.makedirs(os.path.join(clip_dir, "audio"), exist_ok=True)
    copied = []
    if not drive_dir or not os.path.isdir(drive_dir):
        return copied
    for fn in ("script.txt", "storyboard.md", "RULES.md", "faces_manifest.md"):
        src = os.path.join(drive_dir, fn)
        if os.path.isfile(src):
            dst = os.path.join(clip_dir, fn)
            shutil.copy2(src, dst)
            copied.append(fn)
    d_aud = os.path.join(drive_dir, "audio")
    if os.path.isdir(d_aud):
        for fn in ("ref_voice.wav", "ref_maya.wav", "ref_father.wav", "bg_music1.mp3", "bg_music2.mp3"):
            src = os.path.join(d_aud, fn)
            if os.path.isfile(src):
                dst = os.path.join(clip_dir, "audio", fn)
                shutil.copy2(src, dst)
                copied.append(f"audio/{fn}")
    return copied


def clean_reference_wav(src_path, out_path, max_sec=10.0, target_min_sec=4.0, target_max_sec=9.0, sr=SR):
    """Convert ref audio to 24 kHz mono, trim edge silence, and cut clean 4-9s sentence if > max_sec."""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp_24k = out_path + ".tmp24k.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", src_path, "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", tmp_24k],
        check=True,
    )
    y, actual_sr = sf.read(tmp_24k, dtype="float32")
    if y.ndim > 1:
        y = np.mean(y, axis=1)
    try:
        os.remove(tmp_24k)
    except OSError:
        pass

    # Trim leading/trailing silence (frame RMS > 0.012 or 3% of peak)
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    thr = max(0.008, peak * 0.035)
    nz = np.where(np.abs(y) >= thr)[0]
    if len(nz):
        pad = int(0.04 * actual_sr)
        i0 = max(0, int(nz[0]) - pad)
        i1 = min(len(y), int(nz[-1]) + pad)
        y = y[i0:i1]

    dur = len(y) / float(actual_sr)
    if dur > max_sec:
        # Find cleanest internal pause between target_min_sec and target_max_sec
        win = int(0.05 * actual_sr)
        hop = int(0.02 * actual_sr)
        s_min = int(target_min_sec * actual_sr)
        s_max = min(len(y) - win, int(target_max_sec * actual_sr))
        best_cut = min(len(y), int(8.2 * actual_sr))
        if s_max > s_min:
            best_rms = 1e9
            for idx in range(s_min, s_max, hop):
                rms = float(np.sqrt(np.mean(y[idx:idx + win] ** 2)))
                if rms < best_rms:
                    best_rms = rms
                    best_cut = idx + win // 2
        y = y[:best_cut]
        fade = min(int(0.025 * actual_sr), len(y) // 4)
        if fade > 0:
            y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)

    sf.write(out_path, y, actual_sr, subtype="PCM_16")
    return len(y) / float(actual_sr)


def parse_yu_v2_script(script_path):
    """Parse script.txt into ordered units: speech lines (with speaker & act) and pause markers."""
    lines = open(script_path, encoding="utf-8", errors="replace").read().splitlines()
    units = []
    act = 1
    for raw in lines:
        ln = raw.strip()
        if not ln:
            continue
        pm = PAUSE_RE.search(ln)
        if pm:
            # Handle optional text before/after pause on same line
            before = ln[:pm.start()].strip()
            if before:
                units.append(_classify_speech_line(before, act))
            dur = float(pm.group(1))
            sfx_note = (pm.group(2) or "car_crash").strip()
            units.append({"kind": "pause", "duration": dur, "sfx": sfx_note, "act": act})
            act = 2
            after = ln[pm.end():].strip()
            if after:
                units.append(_classify_speech_line(after, act))
            continue
        units.append(_classify_speech_line(ln, act))
    return units


def _classify_speech_line(text, act):
    # Strip optional speaker prefix like "Maya:" or "Father:"
    m_sp = re.match(r"^(Maya|Father|Hero|Narrator)\s*:\s*(.+)$", text, flags=re.IGNORECASE)
    explicit_sp = None
    clean_text = text
    if m_sp:
        tag = m_sp.group(1).lower()
        clean_text = m_sp.group(2).strip()
        explicit_sp = "maya" if tag == "maya" else ("father" if tag == "father" else "hero")

    norm = _norm_line(clean_text.strip('"“”'))
    if explicit_sp == "maya" or any(norm == m or m in norm for m in MAYA_EXACT_LINES):
        speaker = "maya"
        speed = 1.0
    elif explicit_sp == "father" or any(norm == f or f in norm for f in FATHER_EXACT_LINES):
        speaker = "father"
        speed = 1.0
    else:
        speaker = "hero"
        speed = 1.15 if act == 1 else 1.0

    # Replace numeric standalone counts/years safely if needed only when spoken
    return {
        "kind": "speech",
        "text": clean_text,
        "speaker": speaker,
        "act": act,
        "speed": speed,
    }


def _atempo_chain(speed):
    """Build exact FFmpeg atempo filter chain for any positive ratio."""
    s = float(speed)
    if abs(s - 1.0) < 1e-3:
        return []
    parts = []
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    parts.append(f"atempo={s:.5f}")
    return parts


def _trim_silence_arr(y, sr=SR, lead_pad=0.04, tail_pad=0.05):
    if len(y) == 0:
        return y
    peak = float(np.max(np.abs(y)))
    thr = max(0.008, peak * 0.03)
    nz = np.where(np.abs(y) >= thr)[0]
    if not len(nz):
        return y
    i0 = max(0, int(nz[0]) - int(lead_pad * sr))
    i1 = min(len(y), int(nz[-1]) + int(tail_pad * sr))
    return y[i0:i1]


def synthesize_3voice_vo(script_path, refs, out_vo, tmp_dir, engine="auto"):
    """Synthesize 3-voice vo.wav (F5-TTS loaded ONCE), applying Act 1 1.15x speedup & -14 LUFS."""
    os.makedirs(tmp_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(out_vo)), exist_ok=True)
    units = parse_yu_v2_script(script_path)

    # Clean refs into tmp_dir
    clean_refs = {}
    for sp, src in refs.items():
        if src and os.path.isfile(src):
            dst = os.path.join(tmp_dir, f"clean_{sp}.wav")
            dur_r = clean_reference_wav(src, dst, max_sec=(10.0 if sp in ("maya", "father") else 14.0))
            clean_refs[sp] = dst
            print(f"[ref:{sp}] cleaned -> {dur_r:.2f}s ({dst})", flush=True)
    if "hero" not in clean_refs:
        raise FileNotFoundError("Missing narrator reference audio ref_voice.wav")
    for sp in ("maya", "father"):
        clean_refs.setdefault(sp, clean_refs["hero"])

    from f5_tts.api import F5TTS
    print("[F5-TTS] loading F5TTS_v1_Base ONCE...", flush=True)
    tts = F5TTS(model="F5TTS_v1_Base")

    # Transcribe each ref once for F5-TTS prompt stability
    ref_texts = {}
    for sp, rpath in clean_refs.items():
        if rpath not in ref_texts:
            try:
                ref_texts[rpath] = tts.transcribe(rpath) or ""
            except Exception:
                ref_texts[rpath] = ""

    timeline_units = []
    audio_chunks = []
    cur_t = 0.0
    speech_idx = 0

    try:
        _infer_params = inspect.signature(tts.infer).parameters
    except Exception:
        _infer_params = {}
    _has_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in _infer_params.values())

    for uidx, u in enumerate(units):
        if u["kind"] == "pause":
            dur = float(u["duration"])
            sil = np.zeros(int(round(dur * SR)), dtype=np.float32)
            audio_chunks.append(sil)
            timeline_units.append({
                "kind": "pause",
                "act": u["act"],
                "sfx": u["sfx"],
                "t0": round(cur_t, 4),
                "t1": round(cur_t + dur, 4),
            })
            cur_t += dur
            continue

        speech_idx += 1
        sp = u["speaker"]
        rpath = clean_refs[sp]
        raw_wav = os.path.join(tmp_dir, f"line_{speech_idx:03d}_{sp}_raw.wav")
        spd_wav = os.path.join(tmp_dir, f"line_{speech_idx:03d}_{sp}_spd.wav")
        infer_kw = {
            "ref_file": rpath,
            "ref_text": ref_texts.get(rpath, ""),
            "gen_text": u["text"],
        }
        if "file_wave" in _infer_params or _has_varkw:
            infer_kw["file_wave"] = raw_wav
        if "remove_silence" in _infer_params or _has_varkw:
            infer_kw["remove_silence"] = False
        infer_res = tts.infer(**infer_kw)
        if (not os.path.isfile(raw_wav) or os.path.getsize(raw_wav) < 64) and isinstance(infer_res, (tuple, list)) and len(infer_res) >= 2:
            wav_arr, out_sr = infer_res[0], int(infer_res[1])
            sf.write(raw_wav, np.asarray(wav_arr, dtype=np.float32), out_sr, subtype="PCM_16")
        # Apply speed via FFmpeg atempo (1.15x on Act 1 narrator, strictly 1.0x on Maya, Father, Act 2)
        flt = _atempo_chain(u["speed"])
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", raw_wav, "-ac", "1", "-ar", str(SR)]
        if flt:
            cmd += ["-af", ",".join(flt)]
        cmd += ["-c:a", "pcm_s16le", spd_wav]
        subprocess.run(cmd, check=True)

        y, _ = sf.read(spd_wav, dtype="float32")
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        y = _trim_silence_arr(y, sr=SR, lead_pad=0.04, tail_pad=0.05)

        t0 = cur_t
        dur_line = len(y) / float(SR)
        audio_chunks.append(y)
        cur_t += dur_line

        timeline_units.append({
            "kind": "speech",
            "speaker": sp,
            "act": u["act"],
            "speed": u["speed"],
            "text": u["text"],
            "t0": round(t0, 4),
            "t1": round(cur_t, 4),
        })
        print(f"[{speech_idx:02d}] {sp:6s} act={u['act']} {u['speed']:.2f}x {dur_line:.2f}s | {u['text'][:48]}", flush=True)

        # Keep Act 1 pauses strictly <= 0.15s (0.09s tight gap) if next unit is speech
        nxt = units[uidx + 1] if uidx + 1 < len(units) else None
        if nxt and nxt["kind"] == "speech":
            gap = 0.09 if u["act"] == 1 else 0.14
            audio_chunks.append(np.zeros(int(round(gap * SR)), dtype=np.float32))
            cur_t += gap

    merged = np.concatenate(audio_chunks) if audio_chunks else np.zeros(SR, dtype=np.float32)
    tmp_merged = os.path.join(tmp_dir, "vo_unnorm.wav")
    sf.write(tmp_merged, merged, SR, subtype="PCM_16")

    # Normalize concatenated VO to -14 LUFS
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", tmp_merged,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le",
            out_vo,
        ],
        check=True,
    )
    return timeline_units, cur_t


def transcribe_vo_timings(vo_path, timeline_units, out_timings, model_size="small.en"):
    """Run faster-whisper strictly AFTER Act 1 speedup & concatenation (Python 3.13 soundfile safe)."""
    from faster_whisper import WhisperModel
    import scipy.signal as _sig

    y, sr = sf.read(vo_path, dtype="float32")
    if y.ndim > 1:
        y = np.mean(y, axis=1)
    if sr != 16000:
        g = math.gcd(int(sr), 16000)
        y16 = _sig.resample_poly(y, 16000 // g, int(sr) // g).astype(np.float32)
    else:
        y16 = y.astype(np.float32)

    def _run_whisper(device_name, compute_type):
        wm = WhisperModel(model_size, device=device_name, compute_type=compute_type)
        segs_iter, _ = wm.transcribe(y16, language="en", word_timestamps=True, vad_filter=False)
        return list(segs_iter)

    try:
        segs = _run_whisper("cuda", "float16")
    except (RuntimeError, OSError, ValueError, Exception) as exc:
        print(f"[ASR] CUDA failed ({exc}); switching faster-whisper to CPU int8...", flush=True)
        segs = _run_whisper("cpu", "int8")
    words, times, word_speakers = [], [], []
    speech_spans = [u for u in timeline_units if u["kind"] == "speech"]
    pause_spans = [u for u in timeline_units if u["kind"] == "pause"]

    def _speaker_and_line_for_t(t_mid):
        best_idx = 0
        best_dist = 1e9
        for lidx, sp in enumerate(speech_spans):
            if sp["t0"] - 0.08 <= t_mid <= sp["t1"] + 0.08:
                return sp["speaker"], sp["act"], lidx
            d = min(abs(t_mid - sp["t0"]), abs(t_mid - sp["t1"]))
            if d < best_dist:
                best_dist = d
                best_idx = lidx
        if speech_spans:
            return speech_spans[best_idx]["speaker"], speech_spans[best_idx]["act"], best_idx
        return "hero", (2 if (pause_spans and t_mid >= pause_spans[0]["t1"]) else 1), 0

    word_line_idx = []
    for seg in segs:
        for w in (seg.words or []):
            wt = (w.word or "").strip()
            if not wt:
                continue
            ws, we = float(w.start), float(w.end)
            # Never emit phantom words inside pause silence
            if any(ps["t0"] + 0.05 <= 0.5 * (ws + we) <= ps["t1"] - 0.05 for ps in pause_spans):
                continue
            sp_tag, _act, lidx = _speaker_and_line_for_t(0.5 * (ws + we))
            words.append(wt)
            times.append([round(ws, 4), round(we, 4)])
            word_speakers.append(sp_tag)
            word_line_idx.append(lidx)

    # Build contiguous [w0, w1] line_ranges aligned to each speech line
    line_ranges = []
    last_w = 0
    n_words = len(words)
    enriched_lines = []
    for lidx, sp in enumerate(speech_spans):
        hits = [wi for wi, li in enumerate(word_line_idx) if li == lidx]
        if hits:
            w0, w1 = hits[0], hits[-1] + 1
            last_w = w1
        else:
            w0 = min(last_w, max(0, n_words - 1)) if n_words else 0
            w1 = min(n_words, w0 + 1) if n_words else 0
        line_ranges.append([int(w0), int(w1)])
        enriched_lines.append({**sp, "w0": int(w0), "w1": int(w1)})

    pause_win = [pause_spans[0]["t0"], pause_spans[0]["t1"]] if pause_spans else None
    act2_t = float(pause_spans[0]["t1"]) if pause_spans else 0.0
    if act2_t <= 0.1 and enriched_lines:
        for sp in enriched_lines:
            low_t = str(sp.get("text", "")).lower()
            if any(k in low_t for k in ("god, i miss", "i miss her", "funeral", "three years", "save me a seat, okay")):
                act2_t = float(sp.get("t0", 0.0))
                break
        if act2_t <= 0.1 and len(enriched_lines) > 13:
            act2_t = float(enriched_lines[13].get("t0", 0.0))
    timings = {
        "duration": round(len(y) / float(sr), 4),
        "words": words,
        "times": times,
        "word_speakers": word_speakers,
        "lines": [sp["text"] for sp in speech_spans],
        "line_ranges": line_ranges,
        "speech_lines": enriched_lines,
        "segments": enriched_lines,
        "pauses": pause_spans,
        "pause_window": pause_win,
        "act2_start": act2_t,
    }
    os.makedirs(os.path.dirname(os.path.abspath(out_timings)), exist_ok=True)
    with open(out_timings, "w", encoding="utf-8") as f:
        json.dump(timings, f, indent=2, ensure_ascii=False)
    return timings


def _safe_norm(arr, headroom=1.05):
    arr = np.nan_to_num(np.asarray(arr, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    pk = float(np.max(np.abs(arr))) if len(arr) else 0.0
    if pk > 1e-6:
        arr = arr / (pk * float(headroom))
    return arr


def _write_wav(path, y, sr=SR):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    y_clean = np.nan_to_num(np.asarray(y, dtype=np.float32), nan=0.0, posinf=0.99, neginf=-0.99)
    y_clip = np.clip(y_clean, -0.99, 0.99)
    pcm = np.nan_to_num(y_clip * 32767.0, nan=0.0, posinf=32767.0, neginf=-32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def generate_sfx_bank(out_dir, total_dur=120.0):
    """Synthesize sfx_crash.wav (multi-layer 1.9s), sfx_rain.wav, sfx_clock.wav, sfx_shutter.wav without NaNs."""
    os.makedirs(out_dir, exist_ok=True)
    rng = np.random.default_rng(2026)

    # 1) Multi-layer sfx_crash.wav (1.9s): car horn -> tire screech -> sub-bass impact+crash -> glass shatter
    dur_c = 1.90
    n_c = int(round(dur_c * SR))
    tc = np.arange(n_c, dtype=np.float32) / SR
    crash = np.zeros(n_c, dtype=np.float32)

    # Layer 1: Car horn (0.00 - 0.48s), dual dissonant brass tones 392 Hz + 494 Hz
    m1 = (tc >= 0.0) & (tc <= 0.48)
    s1 = np.maximum(0.0, np.sin(np.pi * np.clip(tc / 0.48, 0.0, 1.0)))
    env1 = np.where(m1, np.power(s1, 0.35), 0.0)
    horn = 0.55 * np.tanh(2.4 * (np.sin(2 * np.pi * 392.0 * tc) + 0.85 * np.sin(2 * np.pi * 493.9 * tc)))
    crash += 0.42 * env1 * horn

    # Layer 2: Tire screech (0.34 - 0.86s), pitch-dropping FM squeal + filtered skid noise
    t2 = np.clip((tc - 0.34) / 0.52, 0.0, 1.0)
    m2 = (tc >= 0.34) & (tc <= 0.86)
    s2 = np.maximum(0.0, np.sin(np.pi * t2))
    env2 = np.where(m2, np.power(s2, 0.5), 0.0)
    f_skid = 2150.0 - 520.0 * t2 + 95.0 * np.sin(2 * np.pi * 24.0 * tc)
    screech = np.sin(2 * np.pi * np.cumsum(f_skid) / SR) + 0.4 * rng.normal(0.0, 0.35, n_c).astype(np.float32)
    crash += 0.34 * env2 * screech

    # Layer 3: Deep sub-bass impact + metallic crunch (0.76 - 1.65s)
    t3 = np.maximum(0.0, tc - 0.76)
    m3 = tc >= 0.76
    env3 = np.where(m3, np.exp(-t3 * 4.2), 0.0)
    sub = np.sin(2 * np.pi * (46.0 + 90.0 * np.exp(-t3 * 22.0)) * t3)
    crunch_n = np.convolve(rng.normal(0.0, 1.0, n_c).astype(np.float32), np.ones(11, dtype=np.float32) / 11.0, mode="same")
    crash += np.where(m3, 0.85 * np.exp(-t3 * 6.0) * sub + 0.55 * env3 * crunch_n, 0.0)

    # Layer 4: Glass shatter (1.12 - 1.88s), crisp high-frequency sparkle bursts
    t4 = np.maximum(0.0, tc - 1.12)
    m4 = tc >= 1.12
    wn = rng.normal(0.0, 1.0, n_c).astype(np.float32)
    hp = wn - np.convolve(wn, np.ones(9, dtype=np.float32) / 9.0, mode="same")
    shatter_env = np.where(m4, np.exp(-t4 * 5.2) * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 17.0 * t4))), 0.0)
    crash += 0.48 * shatter_env * hp
    crash = _safe_norm(crash, headroom=1.05)
    p_crash = os.path.join(out_dir, "sfx_crash.wav")
    _write_wav(p_crash, crash)

    # 2) Steady atmospheric rain loop (sfx_rain.wav)
    dur_r = max(12.0, min(90.0, float(total_dur)))
    n_r = int(round(dur_r * SR))
    raw_n = rng.normal(0.0, 1.0, n_r).astype(np.float32)
    rain = 0.6 * np.convolve(raw_n, np.hanning(15).astype(np.float32) / 7.5, mode="same")
    rain += 0.25 * (raw_n - np.convolve(raw_n, np.ones(7, dtype=np.float32) / 7.0, mode="same"))
    for _ in range(int(dur_r * 18)):
        idx = int(rng.integers(0, max(1, n_r - 300)))
        tt = np.arange(300, dtype=np.float32) / SR
        rain[idx:idx + 300] += 0.22 * np.exp(-tt * 35.0) * np.sin(2 * np.pi * rng.uniform(900, 2600) * tt)
    rain = _safe_norm(rain, headroom=1.25)
    p_rain = os.path.join(out_dir, "sfx_rain.wav")
    _write_wav(p_rain, rain)

    # 3) Wall/porch clock tick (sfx_clock.wav, 0.55s crisp mechanical tick-tock)
    dur_k = 0.55
    n_k = int(round(dur_k * SR))
    tk = np.arange(n_k, dtype=np.float32) / SR
    clk = np.zeros(n_k, dtype=np.float32)
    for t_hit, f_hit in ((0.03, 1850.0), (0.31, 1480.0)):
        dt = np.maximum(0.0, tk - t_hit)
        mk = tk >= t_hit
        clk += np.where(mk, np.exp(-dt * 75.0) * np.sin(2 * np.pi * f_hit * dt), 0.0)
    clk = _safe_norm(clk, headroom=1.10)
    p_clock = os.path.join(out_dir, "sfx_clock.wav")
    _write_wav(p_clock, clk)

    # 4) Camera shutter click (sfx_shutter.wav, 0.28s double mechanical leaf click)
    dur_s = 0.28
    n_s = int(round(dur_s * SR))
    ts = np.arange(n_s, dtype=np.float32) / SR
    sh = np.zeros(n_s, dtype=np.float32)
    noise_s = rng.normal(0.0, 1.0, n_s).astype(np.float32)
    for t_hit, f_hit, amp in ((0.015, 2900.0, 0.9), (0.075, 2100.0, 0.7)):
        dt = np.maximum(0.0, ts - t_hit)
        ms = ts >= t_hit
        sh += amp * np.where(ms, np.exp(-dt * 110.0) * (np.sin(2 * np.pi * f_hit * dt) + 0.55 * noise_s), 0.0)
    sh = _safe_norm(sh, headroom=1.10)
    p_shutter = os.path.join(out_dir, "sfx_shutter.wav")
    _write_wav(p_shutter, sh)

    return {"crash": p_crash, "rain": p_rain, "clock": p_clock, "shutter": p_shutter}


def find_last_third_bass_peak(audio_path):
    """Detect timestamp of the strongest 40-120 Hz bass peak inside the last third of bg_music2.mp3."""
    import scipy.signal as _sig

    tmp_w = audio_path + ".bass_probe.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", audio_path, "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", tmp_w],
        check=True,
    )
    y, sr = sf.read(tmp_w, dtype="float32")
    try:
        os.remove(tmp_w)
    except OSError:
        pass
    dur = len(y) / float(sr)
    if dur < 6.0:
        return 0.0
    sos = _sig.butter(3, [40.0 / (0.5 * sr), 120.0 / (0.5 * sr)], btype="bandpass", output="sos")
    low = _sig.sosfiltfilt(sos, y)
    hop = int(0.10 * sr)
    win = int(0.50 * sr)
    s0 = int(0.64 * len(y))
    s1 = max(s0 + hop, int(0.92 * len(y)) - win)
    best_t = min(55.0, dur * 0.67)
    best_e = -1.0
    for idx in range(s0, s1, hop):
        e = float(np.mean(low[idx:idx + win] ** 2))
        if e > best_e:
            best_e = e
            best_t = idx / float(sr)
    return round(float(best_t), 3)


def _loop_with_acrossfade(src_path, target_dur, out_wav, start_sec=0.0, fade_sec=1.8):
    """Slice from start_sec and seamlessly loop with FFmpeg acrossfade (1.5-2.0s) to cover target_dur."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", src_path],
        capture_output=True, text=True, check=True,
    )
    src_dur = float(probe.stdout.strip() or 0.0)
    avail = max(1.0, src_dur - float(start_sec))
    tmp_seg = out_wav + ".seg.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start_sec:.3f}", "-i", src_path, "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", tmp_seg],
        check=True,
    )
    if avail >= target_dur + 0.1:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", tmp_seg, "-t", f"{target_dur:.3f}", "-c:a", "pcm_s16le", out_wav],
            check=True,
        )
        os.remove(tmp_seg)
        return out_wav

    cf = min(float(fade_sec), max(0.4, avail * 0.25))
    step = max(0.5, avail - cf)
    reps = max(2, int(math.ceil((target_dur + cf) / step)))
    inputs = []
    for _ in range(reps):
        inputs += ["-i", tmp_seg]
    # Chain acrossfade across repeated slices
    flt_parts = []
    prev = "[0:a]"
    for k in range(1, reps):
        nxt_out = f"[cf{k}]"
        flt_parts.append(f"{prev}[{k}:a]acrossfade=d={cf:.2f}:c1=tri:c2=tri{nxt_out}")
        prev = nxt_out
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs,
         "-filter_complex", ";".join(flt_parts), "-map", prev,
         "-t", f"{target_dur:.3f}", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", out_wav],
        check=True,
    )
    try:
        os.remove(tmp_seg)
    except OSError:
        pass
    return out_wav


def mix_yu_v2_audio(vo_path, timings_path, audio_dir, out_final_wav):
    """Build audio/final_audio.wav following Act 1 / Pause Crash / Act 2 music & SFX rules."""
    tm = json.load(open(timings_path, encoding="utf-8"))
    total_dur = float(tm.get("duration") or 0.0)
    vo, _ = sf.read(vo_path, dtype="float32")
    if vo.ndim > 1:
        vo = np.mean(vo, axis=1)
    total_dur = max(total_dur, len(vo) / float(SR))
    n_tot = len(vo)

    pause_win = tm.get("pause_window") or [total_dur * 0.5, total_dur * 0.5 + 1.2]
    p_start = float(pause_win[0])
    p_end = float(pause_win[1])
    act2_dur = max(1.0, total_dur - p_end)

    sfx_dir = os.path.join(audio_dir, "sfx")
    sfx = generate_sfx_bank(sfx_dir, total_dur=act2_dur + 4.0)
    tmp_mix = os.path.join(audio_dir, "_tmp_mix")
    os.makedirs(tmp_mix, exist_ok=True)

    mix = vo.copy().astype(np.float32)

    def _overlay(wav_p, start_s, gain_db, max_dur_s=None):
        if not os.path.isfile(wav_p):
            return
        y, _ = sf.read(wav_p, dtype="float32")
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        if max_dur_s is not None:
            y = y[:int(round(max_dur_s * SR))]
        gain = 10.0 ** (float(gain_db) / 20.0)
        i0 = max(0, int(round(start_s * SR)))
        n = min(len(y), n_tot - i0)
        if n > 0:
            mix[i0:i0 + n] += y[:n] * gain

    # Act 1 bg_music1.mp3 at -24 dB, acrossfade loop if short, 12 ms hard cut to 0 at [PAUSE 1.2s]
    bg1_src = os.path.join(audio_dir, "bg_music1.mp3")
    if os.path.isfile(bg1_src):
        bg1_wav = os.path.join(tmp_mix, "bg1_loop.wav")
        _loop_with_acrossfade(bg1_src, p_start + 0.02, bg1_wav, start_sec=0.0, fade_sec=1.8)
        y1, _ = sf.read(bg1_wav, dtype="float32")
        if y1.ndim > 1:
            y1 = np.mean(y1, axis=1)
        cut_n = min(len(y1), int(round(p_start * SR)))
        fade_12ms = min(cut_n, int(round(0.012 * SR)))
        if fade_12ms > 0:
            y1[cut_n - fade_12ms:cut_n] *= np.linspace(1.0, 0.0, fade_12ms, dtype=np.float32)
        y1 = y1[:cut_n]
        g1 = 10.0 ** (-24.0 / 20.0)
        n1 = min(len(y1), n_tot)
        mix[:n1] += y1[:n1] * g1

    # Pause crash sfx_crash.wav at -11 dB (1.5-2.5s)
    _overlay(sfx["crash"], p_start, gain_db=-11.0)

    # Act 2 bg_music2.mp3 (-23 dB) starting from last-third bass peak + acrossfade loop
    bg2_src = os.path.join(audio_dir, "bg_music2.mp3")
    if os.path.isfile(bg2_src):
        peak_sec = find_last_third_bass_peak(bg2_src)
        print(f"[bg_music2] detected last-third bass peak at {peak_sec:.2f}s", flush=True)
        bg2_wav = os.path.join(tmp_mix, "bg2_loop.wav")
        _loop_with_acrossfade(bg2_src, act2_dur + 0.5, bg2_wav, start_sec=peak_sec, fade_sec=1.8)
        y2, _ = sf.read(bg2_wav, dtype="float32")
        if y2.ndim > 1:
            y2 = np.mean(y2, axis=1)
        fin_n = min(len(y2), int(round(0.25 * SR)))
        if fin_n > 0:
            y2[:fin_n] *= np.linspace(0.0, 1.0, fin_n, dtype=np.float32)
        g2 = 10.0 ** (-23.0 / 20.0)
        i2 = int(round(p_end * SR))
        n2 = min(len(y2), n_tot - i2)
        if n2 > 0:
            mix[i2:i2 + n2] += y2[:n2] * g2

    # Steady rain in Act 2 (-20 dB) + subtle storm rain on "Three Octobers ago"
    _overlay(sfx["rain"], p_end, gain_db=-20.0, max_dur_s=act2_dur)

    # Trigger sfx_clock.wav (-18 dB) & sfx_shutter.wav (-18 dB) on spoken cue words
    words = tm.get("words") or []
    times = tm.get("times") or []
    for wi, w in enumerate(words):
        if wi >= len(times):
            break
        wl = str(w).strip(".,!?;:\"'“”()[]{}").lower()
        wt = float(times[wi][0])
        if wl in ("o'clock", "nine", "years"):
            _overlay(sfx["clock"], wt, gain_db=-18.0)
        elif wl in ("proof", "photo", "selfie", "outside"):
            _overlay(sfx["shutter"], wt, gain_db=-18.0)

    # Peak protection soft limiter
    mix = np.nan_to_num(mix, nan=0.0, posinf=0.99, neginf=-0.99)
    pk = float(np.max(np.abs(mix))) if len(mix) else 0.0
    if pk > 0.96:
        mix = np.tanh(mix / pk * 1.15) * 0.94
    _write_wav(out_final_wav, mix)
    return out_final_wav


def _is_nonempty(path, min_bytes=64):
    return bool(path and os.path.isfile(path) and os.path.getsize(path) >= min_bytes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip-dir", required=True)
    ap.add_argument("--drive-dir", default=DEFAULT_DRIVE_DIR)
    ap.add_argument("--cache-dir", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--skip-tts", action="store_true")
    ap.add_argument("--model-size", default="small.en")
    args = ap.parse_args()

    synced = sync_from_drive(args.drive_dir, args.clip_dir)
    if synced:
        print(f"[Drive sync] {args.drive_dir} -> {synced}", flush=True)

    script_p = os.path.join(args.clip_dir, "script.txt")
    aud_dir = os.path.join(args.clip_dir, "audio")
    vo_p = os.path.join(aud_dir, "vo.wav")
    tm_p = os.path.join(args.clip_dir, "timings.json")
    fin_p = os.path.join(aud_dir, "final_audio.wav")

    cache_dir = args.cache_dir or (os.path.join(args.drive_dir, "cache_audio") if (args.drive_dir and os.path.isdir(args.drive_dir)) else "")
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        c_vo = os.path.join(cache_dir, "vo.wav")
        c_tm = os.path.join(cache_dir, "timings.json")
        c_fin = os.path.join(cache_dir, "final_audio.wav")
        if not args.force:
            if (not _is_nonempty(vo_p, 1024)) and _is_nonempty(c_vo, 1024):
                shutil.copy2(c_vo, vo_p)
            if (not _is_nonempty(tm_p, 64)) and _is_nonempty(c_tm, 64):
                shutil.copy2(c_tm, tm_p)
            if (not _is_nonempty(fin_p, 1024)) and _is_nonempty(c_fin, 1024):
                shutil.copy2(c_fin, fin_p)

    if (not args.force) and _is_nonempty(vo_p, 1024) and _is_nonempty(tm_p, 64) and _is_nonempty(fin_p, 1024):
        print("[audio cache hit] Skipping F5-TTS/Whisper/mix (cached vo.wav + timings.json + final_audio.wav)", flush=True)
        if cache_dir:
            for src, dst in ((vo_p, os.path.join(cache_dir, "vo.wav")), (tm_p, os.path.join(cache_dir, "timings.json")), (fin_p, os.path.join(cache_dir, "final_audio.wav"))):
                if _is_nonempty(src, 64) and not _is_nonempty(dst, 64):
                    shutil.copy2(src, dst)
        return

    need_tts = (not args.skip_tts) and (args.force or not (_is_nonempty(vo_p, 1024) and _is_nonempty(tm_p, 64)))
    if need_tts:
        refs = {
            "hero": os.path.join(aud_dir, "ref_voice.wav"),
            "maya": os.path.join(aud_dir, "ref_maya.wav"),
            "father": os.path.join(aud_dir, "ref_father.wav"),
        }
        units, dur = synthesize_3voice_vo(script_p, refs, vo_p, os.path.join(aud_dir, "_tmp_tts"))
        transcribe_vo_timings(vo_p, units, tm_p, model_size=args.model_size)
        print(f"[vo+timings] ready: {dur:.2f}s -> {vo_p}, {tm_p}", flush=True)
    else:
        print(f"[vo+timings] using existing {vo_p} & {tm_p}", flush=True)

    mix_yu_v2_audio(vo_p, tm_p, aud_dir, fin_p)
    print(f"[final_audio] ready -> {fin_p}", flush=True)

    if cache_dir:
        for src, name in ((vo_p, "vo.wav"), (tm_p, "timings.json"), (fin_p, "final_audio.wav")):
            if _is_nonempty(src, 64):
                shutil.copy2(src, os.path.join(cache_dir, name))
        print(f"[cache_audio] backed up vo.wav, timings.json, final_audio.wav -> {cache_dir}", flush=True)


if __name__ == "__main__":
    main()
