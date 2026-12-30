"""Generate calm winter narration VO, cozy ambient winter piano + SFX mix, and timings.json for `ep01_warm_can`.

Voice priority:
  1) ElevenLabs (`ELEVENLABS_API_KEY` env var -> high-quality narration, optional `ELEVENLABS_VOICE_ID`)
  2) `edge-tts` (`en-US-AndrewNeural`)
  3) `espeak-ng` / `espeak`
  4) Resilient timing fallback (never crashes offline)

Segment durations adapt automatically to `line_dur + 0.40s` pause (minimum 3.5s) so lines never clip.
"""
import argparse
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import urllib.request
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CLIP = os.path.join(ROOT, "bounce", "clips", "ep01_warm_can")

SR = 24000
BASE_SEG_DUR = 3.5
LEAD_IN_S = 0.20
TAIL_PAUSE_S = 0.40

# (seg_idx, voice_text)
LINES = [
    (0, "December 30th. She forgot her gloves again."),
    (1, "I'm terrible at starting conversations..."),
    (2, "...so I let a warm can do it for me."),
    (4, "Turns out, winter isn't that cold after all."),
]


async def _tts_line(text, mp3_path, voice="en-US-AndrewNeural", rate="-5%", pitch="-2Hz"):
    import edge_tts
    comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(mp3_path)


def _read_wav_mono(path):
    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    return arr, sr


def _write_wav_mono(path, arr, sr=SR):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    clamped = np.clip(arr, -0.98, 0.98)
    pcm = (clamped * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm.tobytes())


def _trim_silence(arr, thresh=0.015, pad_s=0.04):
    idx = np.where(np.abs(arr) > thresh)[0]
    if len(idx) == 0:
        return arr
    pad = int(pad_s * SR)
    i0 = max(0, int(idx[0]) - pad)
    i1 = min(len(arr), int(idx[-1]) + pad)
    return arr[i0:i1]


def _synth_elevenlabs(text, mp3_path, wav_path):
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        return None
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB").strip() or "pNInz6obpgDQGcFmaJgB"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = json.dumps({
        "text": text,
        "model_id": os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2"),
        "voice_settings": {"stability": 0.55, "similarity_boost": 0.78},
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        if len(data) < 512:
            return None
        with open(mp3_path, "wb") as f:
            f.write(data)
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", mp3_path, "-ar", str(SR), "-ac", "1", wav_path],
            check=True,
        )
        return _read_wav_mono(wav_path)[0]
    except Exception:
        return None


def _synth_tts_to_wav(text, wav_path, mp3_path, voice="en-US-AndrewNeural"):
    """Try ElevenLabs (if ELEVENLABS_API_KEY), then edge-tts, then espeak-ng/espeak, else None."""
    el_arr = _synth_elevenlabs(text, mp3_path, wav_path)
    if el_arr is not None and len(el_arr) > 0:
        return el_arr, "elevenlabs"

    voices = []
    for v in (voice, "en-US-GuyNeural", "en-US-BrianNeural", "en-US-AriaNeural"):
        if v and v not in voices:
            voices.append(v)
    for vc in voices:
        try:
            asyncio.run(_tts_line(text, mp3_path, voice=vc))
            if os.path.isfile(mp3_path) and os.path.getsize(mp3_path) > 512:
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", mp3_path, "-ar", str(SR), "-ac", "1", wav_path],
                    check=True,
                )
                return _read_wav_mono(wav_path)[0], "edge_tts"
        except Exception:
            continue

    for espeak_cmd in ("espeak-ng", "espeak"):
        if shutil.which(espeak_cmd):
            try:
                tmp_es = wav_path + ".es.wav"
                subprocess.run([espeak_cmd, "-s", "152", "-p", "42", "-w", tmp_es, text], check=True)
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", tmp_es, "-ar", str(SR), "-ac", "1", wav_path],
                    check=True,
                )
                return _read_wav_mono(wav_path)[0], "espeak"
            except Exception:
                continue
    return None, "timing_fallback"


def _synth_winter_piano_bed(seg_windows, sr=SR):
    """Generate a gentle warm Rhodes/winter lo-fi piano progression + soft winter breeze (100% original)."""
    dur = float(seg_windows[-1][1]) if seg_windows else 21.0
    n = int(round(dur * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    bed = np.zeros(n, dtype=np.float32)

    chord_voicings = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [164.81, 196.00, 246.94, 293.66],  # Em7
        [146.83, 174.61, 220.00, 261.63],  # Dm7
        [130.81, 196.00, 246.94, 329.63],  # Cmaj7
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [130.81, 196.00, 246.94, 329.63],  # Cmaj7 resolve
    ]
    for win, freqs in zip(seg_windows, chord_voicings):
        c0 = float(win[0])
        seg_mask = t >= c0
        dt = np.maximum(0.0, t - c0)
        env = np.exp(-dt * 0.62) * (1.0 - np.exp(-dt * 28.0))
        note_sum = np.zeros(n, dtype=np.float32)
        for fi, f in enumerate(freqs):
            arp = np.maximum(0.0, dt - fi * 0.09)
            a_env = np.exp(-arp * 0.68) * (1.0 - np.exp(-arp * 34.0)) * (dt >= fi * 0.09)
            tone = (
                0.70 * np.sin(2.0 * math.pi * f * dt)
                + 0.22 * np.sin(2.0 * math.pi * 2.0 * f * dt) * np.exp(-dt * 1.4)
                + 0.08 * np.sin(2.0 * math.pi * 3.0 * f * dt) * np.exp(-dt * 2.5)
            )
            note_sum += tone * a_env
        bed[seg_mask] += 0.14 * note_sum[seg_mask] * env[seg_mask]

    rng = np.random.default_rng(30)
    wn = rng.normal(0.0, 1.0, n).astype(np.float32)
    k = 28
    kernel = np.ones(k, dtype=np.float32) / float(k)
    wind = np.convolve(wn, kernel, mode="same")
    wind = np.convolve(wind, kernel, mode="same")
    wind *= (0.045 + 0.015 * np.sin(2.0 * math.pi * 0.18 * t))
    bed += wind

    s1_t0 = float(seg_windows[1][0]) if len(seg_windows) > 1 else 3.5
    s3_t0 = float(seg_windows[3][0]) if len(seg_windows) > 3 else 10.5
    for click_t, f0, dur_c, amp in (
        (s1_t0 + 1.15, 1180.0, 0.06, 0.18),
        (s1_t0 + 1.75, 420.0, 0.14, 0.22),
        (s3_t0 + 2.10, 880.0, 0.45, 0.09),
    ):
        m = (t >= click_t) & (t < click_t + dur_c)
        dt_c = t[m] - click_t
        bed[m] += amp * np.sin(2.0 * math.pi * f0 * dt_c) * np.exp(-dt_c / (dur_c * 0.25))

    fade_in = np.minimum(1.0, t / 0.30)
    fade_out = np.minimum(1.0, np.maximum(0.0, (dur - t) / 1.20))
    return bed * fade_in * fade_out


def build_audio(clip_dir=DEFAULT_CLIP, voice="en-US-AndrewNeural"):
    audio_dir = os.path.join(clip_dir, "audio")
    tmp_dir = os.path.join(audio_dir, "_tts_tmp")
    os.makedirs(tmp_dir, exist_ok=True)

    synth_lines = {}
    used_engines = set()
    seg_durs = [BASE_SEG_DUR] * 6

    for li, (seg_idx, txt) in enumerate(LINES):
        mp3_p = os.path.join(tmp_dir, f"line_{li:02d}.mp3")
        wav_p = os.path.join(tmp_dir, f"line_{li:02d}.wav")
        arr, eng = _synth_tts_to_wav(txt, wav_p, mp3_p, voice=voice)
        used_engines.add(eng)
        if arr is not None and len(arr) > 0:
            arr = _trim_silence(arr, thresh=0.012, pad_s=0.03)
            pk = float(np.max(np.abs(arr))) if len(arr) else 1.0
            if pk > 1e-4:
                arr = arr * (0.72 / pk)
            line_dur = len(arr) / float(SR)
        else:
            line_dur = max(1.6, 0.34 * len(txt.split()))
        # Auto-extend segment duration when speech needs more than BASE_SEG_DUR so speech + 0.4s tail never clips
        seg_durs[seg_idx] = max(BASE_SEG_DUR, round(LEAD_IN_S + line_dur + TAIL_PAUSE_S, 2))
        synth_lines[seg_idx] = (txt, arr, line_dur)

    seg_windows = []
    cur_start = 0.0
    for d in seg_durs:
        seg_windows.append([round(cur_start, 3), round(cur_start + d, 3)])
        cur_start += d
    total_dur = round(cur_start, 3)

    vo = np.zeros(int(round(total_dur * SR)), dtype=np.float32)
    words_all = []
    times_all = []
    line_ranges = []
    line_spans = []
    speech_segments = []

    for seg_idx, _ in LINES:
        txt, arr, line_dur = synth_lines[seg_idx]
        t_start = round(seg_windows[seg_idx][0] + LEAD_IN_S, 3)
        if arr is not None and len(arr) > 0:
            i0 = int(round(t_start * SR))
            i1 = min(len(vo), i0 + len(arr))
            vo[i0:i1] = np.maximum(-0.95, np.minimum(0.95, vo[i0:i1] + arr[: i1 - i0]))
            t_end = round(i1 / float(SR), 3)
        else:
            t_end = round(min(seg_windows[seg_idx][1] - TAIL_PAUSE_S, t_start + line_dur), 3)

        tokens = [tok for tok in txt.strip().split() if tok]
        weights = [max(2.0, float(len(re.sub(r"[^a-zA-Z0-9]", "", w))) + 1.2) for w in tokens]
        tot_w = sum(weights) or 1.0
        w0_idx = len(words_all)
        cur_t = float(t_start)
        span_dur = max(0.2, t_end - t_start)
        for tok, wt in zip(tokens, weights):
            wdur = span_dur * (wt / tot_w)
            words_all.append(tok)
            times_all.append([round(cur_t, 3), round(cur_t + wdur, 3)])
            cur_t += wdur
        w1_idx = len(words_all)
        line_ranges.append([w0_idx, w1_idx])
        line_spans.append([t_start, t_end])
        speech_segments.append({"seg_idx": seg_idx, "text": txt, "t0": t_start, "t1": t_end})

    vo_path = os.path.join(audio_dir, "vo.wav")
    _write_wav_mono(vo_path, vo, SR)

    bed = _synth_winter_piano_bed(seg_windows, SR)
    speech_mask = np.convolve((np.abs(vo) > 0.025).astype(np.float32), np.ones(int(0.25 * SR)) / (0.25 * SR), mode="same")
    duck = 1.0 - 0.42 * np.clip(speech_mask * 3.0, 0.0, 1.0)
    mix = np.clip(vo + bed * duck, -0.96, 0.96)
    final_audio_path = os.path.join(audio_dir, "final_audio.wav")
    _write_wav_mono(final_audio_path, mix, SR)

    timings_path = os.path.join(clip_dir, "timings.json")
    timings_data = {
        "duration": total_dur,
        "fps": 24,
        "tts_engine": "+".join(sorted(used_engines)),
        "seg_windows": seg_windows,
        "lines": [x[1] for x in LINES],
        "line_ranges": line_ranges,
        "line_spans": line_spans,
        "speech_segments": speech_segments,
        "words": words_all,
        "times": times_all,
        "word_speakers": ["ren"] * len(words_all),
    }
    with open(timings_path, "w", encoding="utf-8") as f:
        json.dump(timings_data, f, indent=2)
    print(
        f"Generated ep01_warm_can audio & timings ({timings_data['tts_engine']}): "
        f"{vo_path}, {final_audio_path}, {timings_path} ({len(words_all)} words, {total_dur}s)",
        flush=True,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip-dir", default=DEFAULT_CLIP)
    ap.add_argument("--voice", default="en-US-AndrewNeural")
    args = ap.parse_args()
    build_audio(args.clip_dir, args.voice)
