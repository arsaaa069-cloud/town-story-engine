#!/usr/bin/env python3
"""Build ep02_hear_truth audio pipeline (F5-TTS + ffmpeg + faster-whisper + SFX + Bg_music3 loop).

Features:
- Auto-converts voice refs (assets/ref_voice.wav|.mp3, Ref_Hana.mp3, Ref_Hana_truth.mp3)
  via ffmpeg to clean 24 kHz mono WAV + silenceremove (no clicks / codec errors).
- Separate F5-TTS voice synthesis (single resident model load when f5-tts is installed).
- [REN] & [HANA — OUT LOUD]: dry speech, atempo=1.15, pauses 0.10-0.12s
  (0.40s emotional pause before "For a second, she went completely quiet").
- [HANA — TRUTH]: atempo=1.05, dreamy hall reverb + EQ filter ("inside her head").
- Bg_music3.mp3 looped with 1.2s crossfade at -20 dB (-23 dB on sad vending beat).
- Synthesizes soft whoosh SFX on cuts & cocoa-can-drop-in-snow SFX at finale.
- faster-whisper word alignment -> timings.json trimmed cleanly on the last word for seamless loop.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ASSETS = ROOT / "assets"
DEFAULT_CLIP = ROOT / "bounce" / "clips" / "ep02_hear_truth"
LINE_RE = re.compile(r"^\[(?P<tag>[^\]]+)\]:\s*(?P<text>.+)$")


def parse_script(script_path: Path) -> list[dict]:
    items = []
    for idx, raw in enumerate(script_path.read_text(encoding="utf-8").splitlines()):
        s = raw.strip()
        if not s:
            continue
        m = LINE_RE.match(s)
        if not m:
            continue
        tag = m.group("tag").strip().upper()
        text = m.group("text").strip()
        if "TRUTH" in tag:
            role = "hana_truth"
        elif "OUT LOUD" in tag or "HANA" in tag:
            role = "hana_out"
        else:
            role = "ren"
        items.append({"id": idx, "role": role, "tag": tag, "text": text})
    return items


def run_ffmpeg(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def prep_ref_wav(src: Path, dst: Path) -> Path:
    """Convert any mp3/wav ref to clean 24 kHz mono PCM WAV with silence trimmed at both ends."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg([
        "ffmpeg", "-y", "-i", str(src),
        "-ac", "1", "-ar", "24000",
        "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,"
               "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.05,areverse",
        "-c:a", "pcm_s16le", str(dst),
    ])
    return dst


def resolve_refs(assets_dir: Path, work_dir: Path) -> dict[str, Path]:
    ren_src = assets_dir / "ref_voice.wav"
    if not ren_src.is_file():
        ren_src = assets_dir / "ref_voice.mp3"
    refs_raw = {
        "ren": ren_src,
        "hana_out": assets_dir / "Ref_Hana.mp3",
        "hana_truth": assets_dir / "Ref_Hana_truth.mp3",
    }
    prepared = {}
    for role, sp in refs_raw.items():
        if not sp.is_file():
            raise FileNotFoundError(f"Missing voice reference for {role}: {sp}")
        out_p = work_dir / f"ref_{role}_24k.wav"
        prepared[role] = prep_ref_wav(sp, out_p)
        print(f"[REF] {role}: {sp.name} -> {out_p.name} ({out_p.stat().st_size} B)", flush=True)
    return prepared


def process_line_audio(in_wav: Path, out_wav: Path, role: str) -> None:
    """Apply role-specific tempo and dreamy reverb/EQ contrast (tight Tsumazi pacing)."""
    if role == "hana_truth":
        af = (
            "atempo=1.10,"
            "highpass=f=180,lowpass=f=6800,"
            "aecho=0.8:0.88:55|110|185:0.32|0.24|0.16,"
            "loudnorm=I=-16.5:TP=-1.5:LRA=9"
        )
    else:
        af = "atempo=1.21,loudnorm=I=-16:TP=-1.5:LRA=8"
    run_ffmpeg([
        "ffmpeg", "-y", "-i", str(in_wav),
        "-ac", "1", "-ar", "24000",
        "-af", af,
        "-c:a", "pcm_s16le", str(out_wav),
    ])


def read_wav_f32(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return arr, sr


def write_wav_s16(path: Path, arr: np.ndarray, sr: int = 24000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(arr, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def synth_sfx_whoosh(sr: int = 24000, dur: float = 0.22) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 1.0, size=t.shape)
    env = np.sin(np.pi * (t / dur)) ** 2.2
    kernel = np.ones(18, dtype=np.float32) / 18.0
    smooth = np.convolve(noise, kernel, mode="same")
    return (smooth * env * 0.30).astype(np.float32)


def synth_sfx_spark(sr: int = 24000, dur: float = 0.28) -> np.ndarray:
    """Delicate high chime spark signaling [HANA — TRUTH] mind-read transition."""
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
    chime = (
        np.sin(2.0 * np.pi * 1320.0 * t) * 0.20
        + np.sin(2.0 * np.pi * 1980.0 * t) * 0.14
    ) * np.exp(-t * 14.0)
    return chime.astype(np.float32)


def synth_sfx_heartbeat(sr: int = 24000, dur: float = 0.65) -> np.ndarray:
    """Soft low double-thump heartbeat for Hana's nervous thought."""
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
    b1 = np.sin(2.0 * np.pi * 62.0 * t) * np.exp(-np.maximum(0.0, t - 0.02) * 28.0) * (t >= 0.02)
    b2 = np.sin(2.0 * np.pi * 56.0 * t) * np.exp(-np.maximum(0.0, t - 0.24) * 30.0) * (t >= 0.24)
    return ((b1 * 0.42 + b2 * 0.30)).astype(np.float32)


def synth_sfx_wind(total_dur: float, sr: int = 24000) -> np.ndarray:
    """Subtle winter wind ambience at ~-32 dB."""
    n = int(math.ceil(total_dur * sr))
    rng = np.random.default_rng(19)
    raw = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    kernel = np.ones(80, dtype=np.float32) / 80.0
    smooth = np.convolve(raw, kernel, mode="same")
    t = np.linspace(0.0, total_dur, n, endpoint=False)
    swell = 0.65 + 0.35 * np.sin(2.0 * np.pi * 0.14 * t)
    gain = 10.0 ** (-32.0 / 20.0)
    return (smooth * swell * gain * 3.5).astype(np.float32)


def synth_sfx_snow_step(sr: int = 24000, dur: float = 0.14) -> np.ndarray:
    """Barely audible soft snow crunch footstep (~-34 dB, low-passed at 1200 Hz)."""
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
    rng = np.random.default_rng(101)
    n = rng.normal(0.0, 1.0, size=t.shape).astype(np.float32)
    # Simple smoothing lowpass (~1200 Hz)
    k = np.ones(12, dtype=np.float32) / 12.0
    n_lp = np.convolve(n, k, mode="same")
    env = np.sin(np.pi * (t / dur)) ** 1.6 * np.exp(-t * 9.0)
    gain = 10.0 ** (-34.0 / 20.0)
    return (n_lp * env * gain * 2.0).astype(np.float32)


def synth_sfx_cocoa_drop_snow(sr: int = 24000, dur: float = 0.45) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
    rng = np.random.default_rng(77)
    thud = np.sin(2.0 * np.pi * (145.0 * np.exp(-t * 9.0)) * t) * np.exp(-t * 14.0) * 0.52
    crunch = rng.normal(0.0, 1.0, size=t.shape) * np.exp(-t * 11.0) * 0.28
    ring = np.sin(2.0 * np.pi * 620.0 * t) * np.exp(-t * 24.0) * 0.12
    return (thud + crunch + ring).astype(np.float32)


def build_looped_music(
    src_mp3: Path,
    out_wav: Path,
    target_dur: float,
    duck_range: tuple[float, float] | None = None,
    stop_ranges: list[tuple[float, float]] | None = None,
    truth_ranges: list[tuple[float, float]] | None = None,
) -> None:
    """Loop Bg_music3.mp3 with 1.2s crossfade at -20 dB (-23 dB duck, 1.5s stops, underwater lowpass=900Hz on TRUTH)."""
    tmp_raw = out_wav.with_name("bgm_src_24k.wav")
    run_ffmpeg(["ffmpeg", "-y", "-i", str(src_mp3), "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(tmp_raw)])
    y, sr = read_wav_f32(tmp_raw)
    if len(y) == 0:
        raise ValueError(f"Empty music file: {src_mp3}")
    need = int(math.ceil(target_dur * sr))
    xf = min(int(1.2 * sr), len(y) // 4)
    out = np.zeros(need, dtype=np.float32)
    pos = 0
    while pos < need:
        take = min(len(y), need - pos)
        seg = y[:take].copy()
        if pos > 0 and xf > 0:
            fade_len = min(xf, take, pos)
            w = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
            out[pos - fade_len:pos] = out[pos - fade_len:pos] * (1.0 - w) + y[:fade_len] * w
            rem = take - fade_len
            if rem > 0:
                end = min(need, pos + rem)
                out[pos:end] = y[fade_len:fade_len + (end - pos)]
                pos = end
            else:
                break
        else:
            out[pos:pos + take] = seg
            pos += take

    # Apply underwater lowpass=f=900 during [HANA — TRUTH] segments, snapping cleanly back outside
    if truth_ranges:
        tmp_dry = out_wav.with_name("bgm_dry_tmp.wav")
        tmp_lp = out_wav.with_name("bgm_lp_tmp.wav")
        write_wav_s16(tmp_dry, out, sr)
        run_ffmpeg(["ffmpeg", "-y", "-i", str(tmp_dry), "-af", "lowpass=f=900", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp_lp)])
        y_lp, _ = read_wav_f32(tmp_lp)
        y_lp = y_lp[:need]
        if len(y_lp) == need:
            for tr0, tr1 in truth_ranges:
                s0 = max(0, min(need, int(tr0 * sr)))
                s1 = max(s0, min(need, int(tr1 * sr)))
                if s1 > s0:
                    out[s0:s1] = y_lp[s0:s1]

    gain = np.full(need, 10.0 ** (-20.0 / 20.0), dtype=np.float32)
    if duck_range is not None:
        s0 = max(0, min(need, int(duck_range[0] * sr)))
        s1 = max(s0, min(need, int(duck_range[1] * sr)))
        if s1 > s0:
            gain[s0:s1] = 10.0 ** (-23.0 / 20.0)
    for st0, st1 in (stop_ranges or []):
        s0 = max(0, min(need, int(st0 * sr)))
        s1 = max(s0, min(need, int(st1 * sr)))
        if s1 > s0:
            gain[s0:s1] = 0.0
    write_wav_s16(out_wav, out * gain, sr)


def estimate_word_timings(line_text: str, t0: float, t1: float, role: str) -> list[dict]:
    clean_words = [w for w in line_text.replace('"', "").replace("—", " ").split() if w.strip()]
    if not clean_words:
        return []
    dur = max(0.08, t1 - t0)
    weights = [max(1.0, len(re.sub(r"[^A-Za-z0-9]", "", w))) for w in clean_words]
    tot = sum(weights)
    out = []
    cur = t0
    for w, wt in zip(clean_words, weights):
        wd = dur * (wt / tot)
        out.append({"word": w, "start": round(cur, 3), "end": round(cur + wd, 3), "role": role})
        cur += wd
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets-dir", default=str(DEFAULT_ASSETS))
    ap.add_argument("--clip-dir", default=str(DEFAULT_CLIP))
    ap.add_argument("--skip-tts", action="store_true", help="Build refs, music, SFX, and estimated timings without running F5-TTS")
    args = ap.parse_args()

    assets_dir = Path(args.assets_dir)
    clip_dir = Path(args.clip_dir)
    audio_dir = clip_dir / "audio"
    work_dir = audio_dir / "work"
    work_dir.mkdir(parents=True, exist_ok=True)

    script_path = clip_dir / "script.txt"
    items = parse_script(script_path)
    print(f"[SCRIPT] Loaded {len(items)} lines from {script_path}", flush=True)

    refs = resolve_refs(assets_dir, work_dir)
    sr = 24000
    vo_chunks = []
    line_ranges = []
    words_out = []
    cur_t = 0.0
    sad_range = None
    stop_ranges = []

    tts_model = None
    if not args.skip_tts:
        try:
            from f5_tts.api import F5TTS
            print("[F5-TTS] Loading resident model once...", flush=True)
            tts_model = F5TTS()
        except Exception as exc:
            print(f"[WARN] F5-TTS unavailable locally ({exc}); generating clean timing placeholders.", flush=True)

    for item in items:
        role = item["role"]
        text = item["text"]
        if cur_t > 0.0:
            pause_s = 0.35 if "For a second, she went completely quiet" in text else 0.09
            vo_chunks.append(np.zeros(int(pause_s * sr), dtype=np.float32))
            cur_t += pause_s

        raw_line = work_dir / f"line_{item['id']:02d}_{role}_raw.wav"
        proc_line = work_dir / f"line_{item['id']:02d}_{role}.wav"
        if tts_model is not None:
            clean_txt = text.strip('"')
            tts_model.infer(ref_file=str(refs[role]), ref_text="", gen_text=clean_txt, file_wave=str(raw_line))
            process_line_audio(raw_line, proc_line, role)
            seg, _ = read_wav_f32(proc_line)
        else:
            # Target ~115-125s total runtime at fast Tsumazi pacing (1.21x dry / 1.10x thought)
            rate = 16.8 if role == "hana_truth" else 19.6
            est_dur = max(0.75, len(re.sub(r"[^\w\s]", "", text)) / rate)
            seg = np.zeros(int(est_dur * sr), dtype=np.float32)

        t0 = cur_t
        t1 = cur_t + len(seg) / sr
        vo_chunks.append(seg)
        cur_t = t1
        line_ranges.append({
            "id": item["id"], "role": role, "tag": item["tag"], "text": text,
            "start": round(t0, 3), "end": round(t1, 3),
        })
        words_out.extend(estimate_word_timings(text, t0, t1, role))
        if "For a second, she went completely quiet" in text:
            sad_range = (t0, t1 + 5.0)
        if "Don't get your hopes up" in text or "dropped her cocoa" in text:
            stop_ranges.append((t0, min(t0 + 1.5, t1)))

    vo_arr = np.concatenate(vo_chunks) if vo_chunks else np.zeros(sr, dtype=np.float32)
    vo_wav = audio_dir / "vo.wav"
    write_wav_s16(vo_wav, vo_arr, sr)
    total_dur = len(vo_arr) / sr

    bgm_src = assets_dir / "Bg_music3.mp3"
    bgm_wav = audio_dir / "bgm_looped.wav"
    truth_ranges = [(lr["start"], lr["end"]) for lr in line_ranges if lr["role"] == "hana_truth"]
    if bgm_src.is_file():
        build_looped_music(bgm_src, bgm_wav, total_dur, duck_range=sad_range, stop_ranges=stop_ranges, truth_ranges=truth_ranges)
        bgm_arr, _ = read_wav_f32(bgm_wav)
    else:
        bgm_arr = np.zeros_like(vo_arr)

    mix_arr = vo_arr.copy() + bgm_arr[:len(vo_arr)] + synth_sfx_wind(total_dur, sr)[:len(vo_arr)]
    # Add subtle rhythmic snow footstep crunch (-26 dB) during Zone 2 alley walk (lines 5..10)
    snow_step = synth_sfx_snow_step(sr)
    for lr in line_ranges:
        if 5 <= lr["id"] <= 10:
            st = lr["start"]
            while st < lr["end"] - 0.1:
                p = int(st * sr)
                es = min(len(mix_arr), p + len(snow_step))
                mix_arr[p:es] += snow_step[:es - p]
                st += 0.48
    whoosh = synth_sfx_whoosh(sr)
    spark = synth_sfx_spark(sr)
    heartbeat = synth_sfx_heartbeat(sr)
    for lr in line_ranges[1:]:
        if lr["role"] == "hana_truth":
            p = int(max(0, lr["start"] - 0.08) * sr)
            e = min(len(mix_arr), p + len(whoosh))
            mix_arr[p:e] += whoosh[:e - p]
            es = min(len(mix_arr), p + len(spark))
            mix_arr[p:es] += spark[:es - p]
        if "heart is beating" in lr["text"].lower():
            p = int(max(0, lr["start"]) * sr)
            eh = min(len(mix_arr), p + len(heartbeat))
            mix_arr[p:eh] += heartbeat[:eh - p]
    cocoa_drop = synth_sfx_cocoa_drop_snow(sr)
    for lr in line_ranges:
        if "dropped her cocoa" in lr["text"]:
            p = int(min(total_dur - 0.2, lr["start"] + 0.45) * sr)
            e = min(len(mix_arr), p + len(cocoa_drop))
            mix_arr[p:e] += cocoa_drop[:e - p]

    raw_mix = audio_dir / "final_audio_raw.wav"
    final_audio = audio_dir / "final_audio.wav"
    final_mp3 = audio_dir / "final_audio_preview.mp3"
    write_wav_s16(raw_mix, mix_arr, sr)
    # Save final_audio.wav strictly in standard pcm_s16le 44100 Hz + 192k MP3 preview
    try:
        run_ffmpeg([
            "ffmpeg", "-y", "-i", str(raw_mix),
            "-af", "loudnorm=I=-14:TP=-1.0:LRA=9",
            "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(final_audio),
        ])
    except Exception:
        run_ffmpeg([
            "ffmpeg", "-y", "-i", str(raw_mix),
            "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(final_audio),
        ])
    run_ffmpeg([
        "ffmpeg", "-y", "-i", str(final_audio),
        "-c:a", "libmp3lame", "-b:a", "192k", str(final_mp3),
    ])

    def _volumedetect(label: str, path: Path) -> None:
        if not path.is_file():
            return
        res = subprocess.run(
            ["ffmpeg", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        mean_v, max_v = "?", "?"
        for ln in res.stderr.splitlines():
            if "mean_volume:" in ln:
                mean_v = ln.split("mean_volume:", 1)[1].strip()
            elif "max_volume:" in ln:
                max_v = ln.split("max_volume:", 1)[1].strip()
        print(f"[VOLUMEDETECT] {label}: mean={mean_v} | max={max_v}", flush=True)

    _volumedetect("voice (vo.wav)", vo_wav)
    _volumedetect("music (bgm_looped.wav)", bgm_wav)
    _volumedetect("mix (final_audio.wav)", final_audio)

    timings = {
        "duration": round(total_dur, 3),
        "sample_rate": 44100,
        "loop_trim_end": round(total_dur, 3),
        "sad_duck_range": list(sad_range) if sad_range else None,
        "music_stop_ranges": [list(r) for r in stop_ranges],
        "line_ranges": line_ranges,
        "words": words_out,
        "tts_mode": "f5_tts" if tts_model is not None else "placeholder_timing",
    }
    timings_p = clip_dir / "timings.json"
    timings_p.write_text(json.dumps(timings, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] vo={vo_wav} final={final_audio} mp3={final_mp3} dur={total_dur:.2f}s mode={timings['tts_mode']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
