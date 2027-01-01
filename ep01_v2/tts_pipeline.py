"""Gate 3A: Voice cloning (F5-TTS) + faster-whisper alignment + real BGM (bgm_finale.mp3).

Default in Google Colab (GPU T4):
  - TTS_ENGINE = "f5": F5-TTS voice cloning loaded ONCE in VRAM + faster-whisper word timestamps
  - Fallback: TTS_ENGINE = "edge" (edge-tts with WordBoundary events)

Reference audio (searched recursively under audio_refs/ and ASSET_ROOT):
  - voice_hero.wav       -> [NARRATOR] and [HERO] (same male voice)
  - voice_girl_sassy.wav -> normal/sassy [GIRL] lines (trimmed by GIRL_SASSY_TRIM_START)
  - voice_girl_soft.wav  -> emotional [GIRL] free-staff-meal line (fallback: sassy)
  - bgm_finale.mp3       -> trimmed from 00:03, ducked -20 dB under speech, muted on
                            fridge reveal, smoothly faded in strictly on "My turn."
                            (procedural piano kept strictly as fallback)
"""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import math
import re
import subprocess
import wave
from pathlib import Path
from typing import Any

from ep01_v2 import config
from ep01_v2.preflight import find_audio_ref_recursive, find_girl_ref_any

LINE_RE = re.compile(r"^\[([A-Z_]+)\]\s*(.+?)\s*$")

ACTION_TRIGGERS: list[tuple[str, str]] = [
    ("rope", "rope_basket_sfx"),
    ("tapped on my glass", "rain_window_tap"),
    ("opened the window", "window_open"),
    ("Victorian ghost", "sticky_note_ghost_card"),
    ("one dollar and forty cents", "bank_card_140"),
    ("Eat the carrots", "sticky_note_carrots_card"),
    ("Thanks, Grandma", "sticky_note_thanks_card"),
    ("Sixty days", "calendar_60_card"),
    ("first real paycheck", "paycheck_450_card"),
    ("climb up", "climb_stairs_sfx"),
    ("knocked", "door_knock_sfx"),
    ("door opened", "door_open_4b"),
    ("fridge", "climax_silence_start"),
    ("Two whole months", "flashback_double_exposure_start"),
    ("needed it more", "flashback_double_exposure_end"),
    ("My turn", "piano_enter_my_turn"),
    ("backpack", "sticky_note_lunch_card"),
]


def parse_script(script_path: Path | None = None) -> list[dict[str, Any]]:
    p = Path(script_path or config.SCRIPT_PATH)
    items: list[dict[str, Any]] = []
    idx = 0
    for raw in p.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = LINE_RE.match(s)
        if not m:
            continue
        role, text = m.group(1), m.group(2)
        if role not in config.VOICE_MAP:
            role = "NARRATOR"
        ref_key = "voice_hero"
        if role == "GIRL":
            if config.GIRL_SOFT_PHRASE in text.lower():
                ref_key = "voice_girl_soft"
            else:
                ref_key = "voice_girl_sassy"
        items.append({
            "id": idx,
            "role": role,
            "ref_key": ref_key,
            "voice": config.VOICE_MAP[role],
            "text": text,
        })
        idx += 1
    return items


def discover_audio_refs(
    asset_root: Path | None = None,
    manifest_path: Path | None = None,
) -> dict[str, Path | None]:
    """Recursively locate .mp3/.wav audio refs (incl. bgm_act1 & single Ref_GIRL* fallback)."""
    search_roots = []
    for cand in (
        config.AUDIO_REFS_ROOT,
        Path(asset_root or config.ASSET_ROOT),
        config.WORK_ROOT / "audio_refs",
        config.REPO_ROOT / "audio_refs",
    ):
        if cand.exists() and cand not in search_roots:
            search_roots.append(cand)

    manifest_assets: dict[str, Any] = {}
    mp = Path(manifest_path or config.MANIFEST_PATH)
    if mp.is_file():
        try:
            manifest_assets = json.loads(mp.read_text(encoding="utf-8")).get("assets", {})
        except Exception:
            manifest_assets = {}

    targets = {
        "voice_hero": "voice_hero.wav",
        "voice_girl_sassy": "voice_girl_sassy.wav",
        "voice_girl_soft": "voice_girl_soft.wav",
        "bgm_act1": "bgm_act1.mp3",
        "bgm_finale": "bgm_finale.mp3",
    }
    found: dict[str, Path | None] = {}
    for key, fname in targets.items():
        p: Path | None = None
        m_info = manifest_assets.get(key, {})
        if m_info.get("found") and m_info.get("path") and Path(m_info["path"]).is_file():
            p = Path(m_info["path"])
        else:
            for r in search_roots:
                hit = find_audio_ref_recursive(r, fname)
                if hit is not None:
                    p = hit
                    break
        found[key] = p

    # Cross-fallback for female voice: NEVER drop to edge-tts if ANY female ref exists!
    any_girl = found["voice_girl_sassy"] or found["voice_girl_soft"]
    if any_girl is None:
        for r in search_roots:
            hit = find_girl_ref_any(r)
            if hit is not None:
                any_girl = hit
                break
    if any_girl is not None:
        if found["voice_girl_sassy"] is None:
            found["voice_girl_sassy"] = any_girl
        if found["voice_girl_soft"] is None:
            found["voice_girl_soft"] = any_girl
    return found


def _prepare_ref_wav(src: Path, dst: Path, trim_start_s: float = 0.0) -> Path:
    """Convert reference audio to clean 24kHz mono WAV, optionally trimming initial gasp."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    if trim_start_s > 0.0:
        cmd += ["-ss", f"{trim_start_s:.3f}"]
    cmd += ["-i", str(src), "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(dst)]
    subprocess.run(cmd, check=True)
    return dst


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def _trim_silence_wav(src_wav: Path, dst_wav: Path, sr: int = 44100) -> float:
    """Resample to 44.1kHz mono PCM WAV, trim dead air (0.06s tail pad), and normalize loudness per line."""
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_wav),
            "-af", "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.025,areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.060,areverse,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav),
        ],
        check=True,
    )
    return _wav_duration(dst_wav)


def _f5_synth_line(tts_model: Any, ref_wav: Path, text: str, out_raw_wav: Path) -> None:
    """Call F5TTS.infer safely across f5-tts versions (file_wave vs returned ndarray)."""
    sig = inspect.signature(tts_model.infer)
    kwargs: dict[str, Any] = {
        "ref_file": str(ref_wav),
        "ref_text": "",
        "gen_text": text,
    }
    if "file_wave" in sig.parameters:
        kwargs["file_wave"] = str(out_raw_wav)
    res = tts_model.infer(**kwargs)
    if not out_raw_wav.is_file() and isinstance(res, tuple) and len(res) >= 2:
        import soundfile as sf
        sf.write(str(out_raw_wav), res[0], int(res[1]))


async def _edge_synth_line(text: str, voice: str, out_mp3: Path, rate: str = "+6%") -> list[dict[str, Any]]:
    import edge_tts

    words: list[dict[str, Any]] = []
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, boundary="WordBoundary")
    with out_mp3.open("wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                offset_s = float(chunk["offset"]) / 10_000_000.0
                dur_s = float(chunk["duration"]) / 10_000_000.0
                words.append({
                    "word": str(chunk["text"]),
                    "start": round(offset_s, 3),
                    "end": round(offset_s + max(0.04, dur_s), 3),
                })
    return words


def _load_whisper_model() -> Any:
    """Load faster-whisper on CUDA float16 with automatic CPU int8 fallback."""
    from faster_whisper import WhisperModel

    try:
        return WhisperModel("small.en", device="cuda", compute_type="float16")
    except Exception as exc:
        print(f"[WHISPER] CUDA unavailable ({exc}); falling back to CPU int8.")
        return WhisperModel("small.en", device="cpu", compute_type="int8")


def _whisper_align_wav(model: Any, wav_path: Path, t_offset: float, role: str) -> list[dict[str, Any]]:
    """Decode WAV via soundfile/scipy to float32 16kHz numpy array (safe on Python 3.13 / PyAV)."""
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly

    audio, sr = sf.read(str(wav_path), dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    if sr != 16000:
        g = math.gcd(sr, 16000)
        audio = resample_poly(audio, 16000 // g, sr // g).astype(np.float32)
    segments, _ = model.transcribe(audio, word_timestamps=True, language="en")
    out: list[dict[str, Any]] = []
    for seg in segments:
        for w in seg.words or []:
            tok = w.word.strip()
            if tok:
                out.append({
                    "word": tok,
                    "role": role,
                    "start": round(t_offset + float(w.start), 3),
                    "end": round(t_offset + max(float(w.start) + 0.04, float(w.end)), 3),
                })
    return out


def _estimate_words(text: str, t0: float, t1: float, role: str) -> list[dict[str, Any]]:
    tokens = text.split()
    if not tokens:
        return []
    weights = [max(1.0, len(re.sub(r"[^\w]", "", tok)) * 0.75 + 1.0) for tok in tokens]
    total_w = sum(weights)
    dur = max(0.1, t1 - t0)
    cur = t0
    out: list[dict[str, Any]] = []
    for tok, w in zip(tokens, weights):
        wd = dur * (w / total_w)
        out.append({"word": tok, "role": role, "start": round(cur, 3), "end": round(cur + wd, 3)})
        cur += wd
    return out


def build_word_to_action(line_ranges: list[dict[str, Any]], words: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute exact 0.0s action timestamps matched directly to script phrases & words."""
    actions: dict[str, float] = {}
    for lr in line_ranges:
        txt_low = lr["text"].lower()
        for phrase, key in ACTION_TRIGGERS:
            if key in actions:
                continue
            p_low = phrase.lower()
            pos = txt_low.find(p_low)
            if pos >= 0:
                first_tok = re.sub(r"[^\w']", "", p_low.split()[0])
                hit_t = None
                for w in words:
                    if lr["start"] - 0.05 <= w["start"] <= lr["end"] + 0.05:
                        wt = re.sub(r"[^\w']", "", w["word"].lower())
                        if wt == first_tok:
                            hit_t = w["start"]
                            break
                if hit_t is None:
                    frac = pos / max(1, len(txt_low))
                    hit_t = lr["start"] + (lr["end"] - lr["start"]) * frac
                actions[key] = round(float(hit_t), 3)
    if "climax_silence_start" in actions and "piano_enter_my_turn" in actions:
        actions["climax_silence_end"] = actions["piano_enter_my_turn"]
    return actions


def _load_bgm_array(bgm_path: Path, total_dur: float, trim_start_s: float = 0.0, sr: int = 44100):
    """Trim BGM from trim_start_s, loop seamlessly via -stream_loop -1, and apply mono float32 array matching total_dur."""
    import numpy as np

    tmp_wav = bgm_path.parent / f"_bgm_{bgm_path.stem}_trimmed.wav"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1"]
    if trim_start_s > 0.0:
        cmd += ["-ss", f"{trim_start_s:.3f}"]
    cmd += ["-i", str(bgm_path), "-t", f"{total_dur + 1.0:.3f}", "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(tmp_wav)]
    subprocess.run(cmd, check=True)
    with wave.open(str(tmp_wav), "rb") as wf:
        raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    tmp_wav.unlink(missing_ok=True)
    n = int(round(total_dur * sr))
    if len(raw) < n:
        reps = int(math.ceil(n / max(1, len(raw))))
        raw = np.tile(raw, reps)
    return raw[:n]


def synthesize_sfx_bed(
    out_wav: Path,
    total_dur: float,
    actions: dict[str, float],
    bgm_act1_path: Path | None = None,
    bgm_path: Path | None = None,
    sr: int = 44100,
) -> tuple[Path, str]:
    """Use bgm_finale.mp3 across the entire video (looped, ss=3.0s):
      - Act 1 & start of Act 2: soft -19 dB under voice
      - Fridge reveal (S18-S21 -> 'My turn.'): smooth 0.8s fade to complete silence + heartbeat
      - 'My turn.' -> end: warm re-entry at -15.5 dB from main chord (3.0s), 0.35s tail fade for clean Loop
    """
    import numpy as np

    n = max(sr, int(round(total_dur * sr)))
    rng = np.random.default_rng(42)
    act1_gain = float(10.0 ** (-19.0 / 20.0))   # -19 dB under Act 1 speech
    fin_gain = float(10.0 ** (-15.5 / 20.0))    # -15.5 dB warm finale support

    # 1) Soft low-passed rainy Tuesday ambience (-4 dB quieter, no harsh hiss)
    noise = rng.standard_normal(n).astype(np.float32)
    # Apply gentle lowpass=f=4500 approximation (2-pass moving average) + -4 dB attenuation
    k1 = np.ones(14, dtype=np.float32) / 14.0
    k2 = np.ones(22, dtype=np.float32) / 22.0
    rain = np.convolve(np.convolve(noise, k1, mode="same"), k2, mode="same") * 0.028

    sil_start = actions.get("climax_silence_start")
    piano_t = actions.get("piano_enter_my_turn")
    rain_exit = actions.get("climb_stairs_sfx") or sil_start
    if rain_exit is not None:
        fade = int(1.2 * sr) if "climb_stairs_sfx" in actions else int(0.8 * sr)
        i0 = max(0, int(rain_exit * sr))
        if i0 > fade:
            rain[i0 - fade:i0] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        rain[i0:] = 0.0
    if sil_start is not None:
        end_sil = piano_t if piano_t is not None else min(total_dur, sil_start + 12.0)
        i0 = max(0, int(sil_start * sr))
        i1 = min(n, int(end_sil * sr))
        rain[i0:i1] = 0.0

    bed = rain.copy()

    # 1b) Act 1 & early Act 2 music: dedicated bgm_act1.mp3 OR seamlessly looped bgm_finale.mp3 (ss=3.0s)
    act1_src = bgm_act1_path if (bgm_act1_path is not None and bgm_act1_path.is_file()) else bgm_path
    act1_trim = 0.0 if (bgm_act1_path is not None and bgm_act1_path.is_file()) else config.BGM_TRIM_START_SEC
    act1_mode = "ambient_rain"
    if act1_src is not None and act1_src.is_file():
        act1_mode = f"{act1_src.name} (ss={act1_trim:.1f}s, -19dB)"
        b1 = _load_bgm_array(act1_src, total_dur, trim_start_s=act1_trim, sr=sr)
        env1 = np.full(n, act1_gain, dtype=np.float32)
        if sil_start is not None:
            i0 = max(0, int(sil_start * sr))
            fade_out = int(0.8 * sr)  # smooth 0.8s drop to silence at fridge reveal
            if i0 > fade_out:
                env1[i0 - fade_out:i0] = np.linspace(act1_gain, 0.0, fade_out, dtype=np.float32)
            env1[i0:] = 0.0
        bed += b1[:n] * env1

    # 2) Subtle synchronized everyday SFX (clean procedural, soft under voice!)
    def _mix_at(t_sec: float | None, sig_arr: np.ndarray, gain: float = 1.0) -> None:
        if t_sec is None:
            return
        idx = int(max(0.0, t_sec) * sr)
        ln = min(len(sig_arr), n - idx)
        if ln > 0 and idx < n:
            bed[idx:idx + ln] += sig_arr[:ln] * gain

    # 2a) Glass tap (2 crisp light taps)
    tap_t = actions.get("rain_window_tap")
    if tap_t is not None:
        for dt in (0.0, 0.16):
            kt = np.arange(int(0.06 * sr), dtype=np.float32) / sr
            tap = (np.sin(2.0 * math.pi * 1650.0 * kt) + 0.5 * np.sin(2.0 * math.pi * 2420.0 * kt)) * np.exp(-kt * 68.0)
            _mix_at(tap_t + dt, tap, 0.12)

    # 2b) Window slide open (soft airy whoosh)
    win_t = actions.get("window_open")
    if win_t is not None:
        wl = int(0.32 * sr)
        wn = rng.standard_normal(wl).astype(np.float32)
        wk = np.ones(28, dtype=np.float32) / 28.0
        whoosh = np.convolve(wn, wk, mode="same") * np.sin(np.linspace(0.0, math.pi, wl, dtype=np.float32))
        _mix_at(win_t, whoosh, 0.22)

    # 2c) Soft rope / basket creak
    rope_t = actions.get("rope_basket_sfx")
    if rope_t is not None:
        rt = np.arange(int(0.28 * sr), dtype=np.float32) / sr
        f_sweep = np.linspace(260.0, 195.0, len(rt), dtype=np.float32)
        creak = np.sin(2.0 * math.pi * np.cumsum(f_sweep) / sr) * np.sin(np.linspace(0.0, math.pi, len(rt), dtype=np.float32))
        _mix_at(rope_t, creak, 0.065)

    # 2d) Quiet paper rustle on sticky-note card pop-ins
    for skey in ("sticky_note_ghost_card", "sticky_note_carrots_card", "sticky_note_thanks_card", "sticky_note_lunch_card"):
        st = actions.get(skey)
        if st is not None:
            pl = int(0.14 * sr)
            pn = rng.standard_normal(pl).astype(np.float32)
            penv = np.sin(np.linspace(0.0, math.pi, pl, dtype=np.float32)) ** 0.7
            rustle = np.diff(pn, prepend=0.0) * penv
            _mix_at(st, rustle, 0.055)

    # 2e) Footsteps climbing stairs
    stair_t = actions.get("climb_stairs_sfx")
    if stair_t is not None:
        for i in range(4):
            kt = np.arange(int(0.08 * sr), dtype=np.float32) / sr
            step = np.sin(2.0 * math.pi * (95.0 + (i % 2) * 14.0) * kt) * np.exp(-kt * 36.0)
            _mix_at(stair_t + i * 0.28, step, 0.14)

    # 2f) Door knock (3 crisp muffled wooden knocks)
    knock_t = actions.get("door_knock_sfx")
    if knock_t is not None:
        for dt in (0.0, 0.24, 0.48):
            kt = np.arange(int(0.09 * sr), dtype=np.float32) / sr
            kn = np.sin(2.0 * math.pi * 145.0 * kt) * np.exp(-kt * 42.0)
            _mix_at(knock_t + dt, kn, 0.28)

    # 2g) Subtle wooden door creak
    door_t = actions.get("door_open_4b")
    if door_t is not None:
        dt_arr = np.arange(int(0.38 * sr), dtype=np.float32) / sr
        df_sw = 210.0 + 45.0 * np.sin(2.0 * math.pi * 4.5 * dt_arr)
        dcreak = np.sin(2.0 * math.pi * np.cumsum(df_sw) / sr) * np.sin(np.linspace(0.0, math.pi, len(dt_arr), dtype=np.float32))
        _mix_at(door_t, dcreak, 0.05)

    # 2h) Soft muffled heartbeat pulse right into fridge silence (clears before "My turn." piano)
    if sil_start is not None:
        for beat in (0.0, 0.52):
            kt = np.arange(int(0.16 * sr), dtype=np.float32) / sr
            pulse = np.sin(2.0 * math.pi * 58.0 * kt) * np.exp(-kt * 16.0)
            _mix_at(max(0.0, sil_start - 0.15) + beat, pulse, 0.18)

    # 3) Finale music track: real bgm_finale.mp3 entering strictly on "My turn." at -15.5 dB from main chord (3.0s)
    fin_mode = "procedural_piano_fallback"
    if bgm_path is not None and bgm_path.is_file():
        fin_mode = f"{bgm_path.name} (ss={config.BGM_TRIM_START_SEC:.1f}s, -15.5dB)"
        enter_t = piano_t if piano_t is not None else (sil_start + 3.0 if sil_start is not None else 0.0)
        i_p = max(0, min(n, int(enter_t * sr)))
        rem_n = max(1, n - i_p)
        rem_dur = rem_n / float(sr)
        bgm_fin = _load_bgm_array(bgm_path, rem_dur, trim_start_s=config.BGM_TRIM_START_SEC, sr=sr)
        env2 = np.full(rem_n, fin_gain, dtype=np.float32)
        fade_in = min(int(0.8 * sr), rem_n)
        if fade_in > 0:
            env2[:fade_in] = np.linspace(0.0, fin_gain, fade_in, dtype=np.float32)
        tail_fade = min(int(0.35 * sr), rem_n)
        if tail_fade > 0:
            env2[-tail_fade:] *= np.linspace(1.0, 0.0, tail_fade, dtype=np.float32)
        bed[i_p:i_p + rem_n] += bgm_fin[:rem_n] * env2
    elif piano_t is not None:
        chords = [
            (0.0, (261.63, 329.63, 392.00, 493.88)),
            (3.2, (220.00, 261.63, 329.63, 392.00)),
            (6.4, (174.61, 220.00, 261.63, 329.63)),
            (9.6, (196.00, 246.94, 293.66, 392.00)),
            (12.8, (261.63, 329.63, 392.00, 523.25)),
        ]
        for off, freqs in chords:
            st = int((piano_t + off) * sr)
            ln = int(3.8 * sr)
            if st >= n:
                break
            actual = min(ln, n - st)
            pt = np.arange(actual, dtype=np.float32) / sr
            env_c = (1.0 - np.exp(-pt * 35.0)) * np.exp(-pt * 0.85)
            sig = np.zeros(actual, dtype=np.float32)
            for fq in freqs:
                sig += 0.5 * np.sin(2.0 * math.pi * fq * pt)
                sig += 0.16 * np.sin(2.0 * math.pi * (fq * 2.0) * pt) * np.exp(-pt * 2.2)
            bed[st:st + actual] += (sig / len(freqs)) * env_c * 0.22

    # Clean 0.35s tail fade on the bed for seamless loop seam
    bed_tail = min(int(0.35 * sr), n)
    if bed_tail > 0:
        bed[-bed_tail:] *= np.linspace(1.0, 0.0, bed_tail, dtype=np.float32)

    music_mode = f"{act1_mode} -> SILENCE(0.8s) -> {fin_mode}"
    bed = np.clip(bed, -0.92, 0.92)
    pcm = (bed * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav, music_mode


def run_tts_pipeline(
    script_path: Path | None = None,
    audio_dir: Path | None = None,
    timings_path: Path | None = None,
    word_action_path: Path | None = None,
    asset_root: Path | None = None,
    engine: str | None = None,
    use_whisper: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    s_path = Path(script_path or config.SCRIPT_PATH)
    a_dir = Path(audio_dir or config.AUDIO_DIR)
    tm_path = Path(timings_path or config.TIMINGS_PATH)
    wa_path = Path(word_action_path or config.WORD_ACTION_PATH)
    chosen_engine = (engine or config.TTS_ENGINE).strip().lower()
    a_dir.mkdir(parents=True, exist_ok=True)
    work = a_dir / "lines"
    work.mkdir(parents=True, exist_ok=True)

    refs = discover_audio_refs(asset_root=asset_root)
    print(
        "[REFS]",
        {k: (str(v) if v else "MISSING") for k, v in refs.items()},
        f"| engine={chosen_engine} | sassy_trim_start={config.GIRL_SASSY_TRIM_START}s",
    )
    print(
        f"[PRECHECK] F5_hero={bool(refs.get('voice_hero'))} F5_girl={bool(refs.get('voice_girl_sassy') or refs.get('voice_girl_soft'))} "
        f"bgm_act1={bool(refs.get('bgm_act1'))} bgm_finale={bool(refs.get('bgm_finale'))} "
        f"font={config.FONT_PATH.name}(exists={config.FONT_PATH.is_file()})"
    )
    missing_bgm = [k for k in ("bgm_act1", "bgm_finale") if not refs.get(k)]
    if missing_bgm:
        print(
            f"[PRECHECK:BGM_PATH] Upload {', '.join(k + '.mp3' for k in missing_bgm)} -> "
            f"{config.AUDIO_REFS_ROOT}/ (using soft rain/procedural fallback until present)"
        )

    items = parse_script(s_path)
    line_ranges: list[dict[str, Any]] = []
    all_words: list[dict[str, Any]] = []
    wav_parts: list[Path] = []
    gap_after_list: list[float] = []
    cur_t = 0.0

    def _gap_after_line(lid: int) -> float:
        if lid == 9:
            return 0.35  # "The door opened."
        if lid == 18:
            return 0.50  # dramatic beat BEFORE "My turn." (line 19)
        if lid == 19:
            return 0.40  # beat AFTER "My turn."
        if lid in (11, 12, 13, 14, 16, 17):
            return 0.22  # dialogue ping-pong / soft lines
        return 0.08

    emotional_hero_ids = {11, 13, 16, 19}

    # Load F5-TTS & Whisper once when running real F5 synthesis
    tts_model = None
    whisper_model = None
    prep_refs: dict[str, Path] = {}
    actual_mode = "dry_run" if dry_run else chosen_engine

    if not dry_run and chosen_engine == "f5":
        try:
            from f5_tts.api import F5TTS

            print("[F5-TTS] Loading resident model once...")
            tts_model = F5TTS()
            # Prepare 24kHz mono reference WAVs (auto-converting .mp3/.m4a/.wav via FFmpeg).
            # CRITICAL: Only apply GIRL_SASSY_TRIM_START when the resolved file is actually *sassy*.
            # If using voice_girl_soft or a single Ref_GIRL* file for all 4 [GIRL] lines -> trim_start = 0.0!
            def _girl_trim_for(p: Path) -> float:
                return config.GIRL_SASSY_TRIM_START if "sassy" in p.name.lower() else 0.0

            if refs["voice_hero"]:
                prep_refs["voice_hero"] = _prepare_ref_wav(refs["voice_hero"], work / "_ref_hero.wav", 0.0)
            if refs["voice_girl_sassy"]:
                t_sassy = _girl_trim_for(refs["voice_girl_sassy"])
                print(f"[REF:GIRL_MAIN] {refs['voice_girl_sassy'].name} | trim_start={t_sassy:.2f}s")
                prep_refs["voice_girl_sassy"] = _prepare_ref_wav(
                    refs["voice_girl_sassy"], work / "_ref_girl_sassy.wav", t_sassy
                )
            if refs["voice_girl_soft"]:
                t_soft = _girl_trim_for(refs["voice_girl_soft"])
                print(f"[REF:GIRL_SOFT] {refs['voice_girl_soft'].name} | trim_start={t_soft:.2f}s")
                prep_refs["voice_girl_soft"] = _prepare_ref_wav(
                    refs["voice_girl_soft"], work / "_ref_girl_soft.wav", t_soft
                )
        except Exception as exc:
            print(f"[WARN] F5-TTS unavailable ({exc}); falling back to edge-tts.")
            actual_mode = "edge"
            tts_model = None

    if not dry_run and use_whisper and (actual_mode == "f5" or tts_model is not None):
        try:
            whisper_model = _load_whisper_model()
            print("[WHISPER] Loaded faster-whisper for exact word_timestamps=True")
        except Exception as exc:
            print(f"[WARN] faster-whisper unavailable ({exc}); will estimate word timings.")

    for item in items:
        lid = item["id"]
        role = item["role"]
        ref_key = item["ref_key"]
        voice = item["voice"]
        text = item["text"]
        # Natural short pause for TTS synthesis only on line 21 ("backpack: ... Still skinny.")
        tts_text = text.replace("backpack: Still skinny.", "backpack: ... Still skinny.") if lid == 21 else text
        line_gap = _gap_after_line(lid)

        if dry_run:
            est = max(1.1, len(text.split()) / 2.95)
            t0, t1 = cur_t, cur_t + est
            all_words.extend(_estimate_words(text, t0, t1, role))
            line_ranges.append({
                "id": lid, "role": role, "ref_key": ref_key, "voice": voice,
                "text": text, "start": round(t0, 3), "end": round(t1, 3),
                "gap_after_s": line_gap,
            })
            cur_t = t1 + line_gap
            continue

        raw_p = work / f"line_{lid:02d}_{role}_raw.wav"
        mp3_p = work / f"line_{lid:02d}_{role}.mp3"
        wav_p = work / f"line_{lid:02d}_{role}.wav"
        t0 = cur_t
        line_words: list[dict[str, Any]] = []

        if actual_mode == "f5" and tts_model is not None and ref_key in prep_refs:
            _f5_synth_line(tts_model, prep_refs[ref_key], tts_text, raw_p)
            dur = _trim_silence_wav(raw_p, wav_p)
        else:
            edge_words = asyncio.run(_edge_synth_line(tts_text, voice, mp3_p))
            dur = _trim_silence_wav(mp3_p, wav_p)
            if edge_words:
                line_words = [
                    {"word": w["word"], "role": role, "start": round(t0 + w["start"], 3), "end": round(min(t0 + dur, t0 + w["end"]), 3)}
                    for w in edge_words
                ]

        # Apply brisk atempo=1.12 STRICTLY to [NARRATOR] lines; HERO/GIRL & dramatic pauses stay untouched!
        if role == "NARRATOR":
            narr_tempo = 1.12
            fast_p = work / f"line_{lid:02d}_{role}_fast.wav"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_p),
                    "-af", f"atempo={narr_tempo:.3f}",
                    "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(fast_p),
                ],
                check=True,
            )
            fast_p.replace(wav_p)
            dur = _wav_duration(wav_p)
            if line_words:
                for w in line_words:
                    w["start"] = round(t0 + (w["start"] - t0) / narr_tempo, 3)
                    w["end"] = round(min(t0 + dur, t0 + (w["end"] - t0) / narr_tempo), 3)

        if not line_words and whisper_model is not None:
            try:
                line_words = _whisper_align_wav(whisper_model, wav_p, t0, role)
            except Exception as exc:
                print(f"[WHISPER] CUDA runtime error ({exc}); switching to CPU int8 once.")
                from faster_whisper import WhisperModel
                whisper_model = WhisperModel("small.en", device="cpu", compute_type="int8")
                line_words = _whisper_align_wav(whisper_model, wav_p, t0, role)

        t1 = cur_t + dur
        print(f"[TTS:LINE] {lid + 1:02d}/{len(items):02d} {role} dur={dur:.2f}s gap={line_gap:.2f}s", flush=True)
        all_words.extend(line_words if line_words else _estimate_words(text, t0, t1, role))
        line_ranges.append({
            "id": lid, "role": role, "ref_key": ref_key, "voice": voice,
            "text": text, "start": round(t0, 3), "end": round(t1, 3),
            "gap_after_s": line_gap,
        })
        wav_parts.append(wav_p)
        gap_after_list.append(line_gap)
        cur_t = t1 + line_gap

    last_gap = gap_after_list[-1] if gap_after_list else 0.08
    total_dur = max(0.5, cur_t - last_gap)
    vo_wav = a_dir / "vo_ep01.wav"
    if not dry_run and wav_parts:
        concat_txt = work / "concat.txt"
        gap_cache: dict[float, Path] = {}

        def _get_gap_wav(dur_s: float) -> Path:
            key = round(float(dur_s), 3)
            if key not in gap_cache:
                gw = work / f"_gap_{int(round(key * 1000)):03d}ms.wav"
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{key:.3f}", "-c:a", "pcm_s16le", str(gw)],
                    check=True,
                )
                gap_cache[key] = gw
            return gap_cache[key]

        lines_txt = []
        for idx, wp in enumerate(wav_parts):
            lines_txt.append(f"file '{wp.as_posix()}'")
            if idx < len(wav_parts) - 1:
                lines_txt.append(f"file '{_get_gap_wav(gap_after_list[idx]).as_posix()}'")
        concat_txt.write_text("\n".join(lines_txt), encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
             "-af", "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.0,areverse,silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.0,areverse",
             "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(vo_wav)],
            check=True,
        )
        total_dur = _wav_duration(vo_wav)

    actions = build_word_to_action(line_ranges, all_words)
    # Lip-sync words strictly for [HERO] and [GIRL] ([NARRATOR] keeps hero mouth closed!)
    lip_sync_words = {
        "hero": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in all_words if w.get("role") == "HERO"],
        "girl": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in all_words if w.get("role") == "GIRL"],
    }
    sfx_wav = a_dir / "sfx_bed.wav"
    preview_mix_wav = a_dir / "audio_preview_mix.wav"
    music_mode = "dry_run"
    if not dry_run:
        _, music_mode = synthesize_sfx_bed(
            sfx_wav, total_dur, actions,
            bgm_act1_path=refs.get("bgm_act1"),
            bgm_path=refs.get("bgm_finale"),
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(vo_wav), "-i", str(sfx_wav),
                "-filter_complex", "[1:a]lowpass=f=4500[bed];[0:a][bed]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]",
                "-map", "[aout]", "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le",
                str(preview_mix_wav),
            ],
            check=True,
        )
        print(f"[AUDIO_MIX] Saved {preview_mix_wav} (voice + music + SFX + silence drop)")

    timings = {
        "episode": "ep01_food_on_a_rope",
        "mode": actual_mode,
        "music_mode": music_mode,
        "narrator_atempo": 1.12,
        "loop_edge_trim_sec": 0.0,
        "girl_sassy_trim_start": config.GIRL_SASSY_TRIM_START,
        "girl_ref_resolved": str(refs["voice_girl_sassy"]) if refs.get("voice_girl_sassy") else "",
        "girl_soft_ref_resolved": str(refs["voice_girl_soft"]) if refs.get("voice_girl_soft") else "",
        "voice_hero_male": config.VOICE_HERO_MALE,
        "voice_girl_female": config.VOICE_GIRL_FEMALE,
        "duration": round(total_dur, 3),
        "line_ranges": line_ranges,
        "words": all_words,
        "lip_sync_words": lip_sync_words,
        "vo_wav": str(vo_wav) if not dry_run else "",
        "sfx_wav": str(sfx_wav) if not dry_run else "",
        "preview_mix_wav": str(preview_mix_wav) if not dry_run else "",
        "bgm_act1_path": str(refs["bgm_act1"]) if refs.get("bgm_act1") else "",
        "bgm_finale_path": str(refs["bgm_finale"]) if refs.get("bgm_finale") else "",
    }
    tm_path.parent.mkdir(parents=True, exist_ok=True)
    tm_path.write_text(json.dumps(timings, indent=2, ensure_ascii=False), encoding="utf-8")
    wa_payload = {
        "duration": round(total_dur, 3),
        "actions": actions,
        "lip_sync_words": lip_sync_words,
    }
    wa_path.write_text(json.dumps(wa_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[TTS] mode={actual_mode} music={music_mode} lines={len(line_ranges)} words={len(all_words)} dur={total_dur:.2f}s")
    print(f"[TTS] lip_sync hero={len(lip_sync_words['hero'])} girl={len(lip_sync_words['girl'])} (NARRATOR=closed mouth)")
    print(f"[TTS] Saved {tm_path} and {wa_path} ({len(actions)} action triggers)")
    return timings


def _norm_tok(tok: str) -> str:
    return re.sub(r"[^\w']", "", str(tok).lower()).strip("'")


def align_words_to_script(
    script_items: list[dict[str, Any]],
    recognized_words: list[dict[str, Any]],
    total_dur: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Align Whisper word timestamps to EP01 script lines via SequenceMatcher.

    Returns (line_ranges, role_tagged_words) matching the exact timings.json schema
    expected by storyboard.py and post_assemble.py.
    """
    import difflib

    flat_script: list[tuple[int, str, str, str]] = []  # (line_idx, norm, raw, role)
    line_script_spans: list[tuple[int, int]] = []
    for li, item in enumerate(script_items):
        s_idx = len(flat_script)
        for raw_tok in str(item["text"]).split():
            nt = _norm_tok(raw_tok)
            if nt:
                flat_script.append((li, nt, raw_tok, str(item["role"])))
        line_script_spans.append((s_idx, len(flat_script)))

    rec_clean: list[dict[str, Any]] = []
    rec_norms: list[str] = []
    for w in recognized_words:
        txt = str(w.get("word", "")).strip()
        if not txt:
            continue
        ws = max(0.0, float(w.get("start", 0.0)))
        we = max(ws + 0.02, float(w.get("end", ws + 0.08)))
        rec_clean.append({"word": txt, "start": round(ws, 3), "end": round(we, 3)})
        rec_norms.append(_norm_tok(txt))

    if not rec_clean:
        # Pure fallback if ASR returned nothing: proportional spread across total_dur
        n_lines = max(1, len(script_items))
        total_w = max(1, len(flat_script))
        cur_t = 0.0
        line_ranges: list[dict[str, Any]] = []
        est_words: list[dict[str, Any]] = []
        for li, item in enumerate(script_items):
            s0, s1 = line_script_spans[li]
            cnt = max(1, s1 - s0)
            dur_l = (total_dur * cnt / float(total_w)) if flat_script else (total_dur / float(n_lines))
            t0, t1 = cur_t, min(total_dur, cur_t + dur_l)
            est_words.extend(_estimate_words(item["text"], t0, t1, item["role"]))
            line_ranges.append({
                "id": int(item.get("id", li)),
                "index": int(item.get("id", li)),
                "role": item["role"],
                "ref_key": item.get("ref_key", "voice_hero"),
                "voice": item.get("voice", config.VOICE_MAP.get(item["role"], "")),
                "text": item["text"],
                "start": round(t0, 3),
                "end": round(max(t0 + 0.1, t1), 3),
                "gap_after_s": 0.0,
            })
            cur_t = t1
        return line_ranges, est_words

    script_norms = [x[1] for x in flat_script]
    sm = difflib.SequenceMatcher(a=script_norms, b=rec_norms, autojunk=False)

    # Map each recognized word index -> matched script line index
    rec_to_line: list[int | None] = [None] * len(rec_clean)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                rec_to_line[j1 + k] = flat_script[i1 + k][0]
        elif tag == "replace" and (i2 - i1) > 0 and (j2 - j1) > 0:
            s_len = i2 - i1
            r_len = j2 - j1
            for k in range(r_len):
                s_pos = i1 + min(s_len - 1, int(k * s_len / float(r_len)))
                rec_to_line[j1 + k] = flat_script[s_pos][0]

    # Forward/backward fill any unmatched recognized tokens so every word gets a valid line index
    last_li: int | None = None
    for j in range(len(rec_to_line)):
        if rec_to_line[j] is not None:
            last_li = rec_to_line[j]
        elif last_li is not None:
            rec_to_line[j] = last_li
    next_li: int | None = None
    for j in range(len(rec_to_line) - 1, -1, -1):
        if rec_to_line[j] is not None:
            next_li = rec_to_line[j]
        elif next_li is not None:
            rec_to_line[j] = next_li

    # Tag every recognized word with its matched script role
    role_words: list[dict[str, Any]] = []
    line_word_buckets: dict[int, list[dict[str, Any]]] = {li: [] for li in range(len(script_items))}
    for j, rw in enumerate(rec_clean):
        li = rec_to_line[j] if rec_to_line[j] is not None else 0
        role = str(script_items[li]["role"])
        tagged = {"word": rw["word"], "role": role, "start": rw["start"], "end": rw["end"]}
        role_words.append(tagged)
        line_word_buckets[li].append(tagged)

    # Build monotonic line_ranges for all script lines
    line_ranges = []
    prev_end = 0.0
    for li, item in enumerate(script_items):
        bucket = line_word_buckets.get(li, [])
        if bucket:
            t0 = max(prev_end, bucket[0]["start"])
            t1 = max(t0 + 0.08, bucket[-1]["end"])
        else:
            # Interpolate between prev_end and next line that has words
            nxt_start = total_dur
            for nl in range(li + 1, len(script_items)):
                nb = line_word_buckets.get(nl, [])
                if nb:
                    nxt_start = max(prev_end + 0.1, nb[0]["start"])
                    break
            t0 = prev_end
            t1 = max(t0 + 0.08, min(nxt_start, t0 + max(0.35, len(item["text"].split()) / 3.2)))
        line_ranges.append({
            "id": int(item.get("id", li)),
            "index": int(item.get("id", li)),
            "role": item["role"],
            "ref_key": item.get("ref_key", "voice_hero"),
            "voice": item.get("voice", config.VOICE_MAP.get(item["role"], "")),
            "text": item["text"],
            "start": round(t0, 3),
            "end": round(min(total_dur, t1) if total_dur > t0 else t1, 3),
            "gap_after_s": 0.0,
        })
        prev_end = t1

    # Ensure last line does not exceed total_dur
    if line_ranges:
        line_ranges[-1]["end"] = round(max(line_ranges[-1]["start"] + 0.08, total_dur), 3)
    return line_ranges, role_words


def _transcribe_full_vo_whisper(wav_path: Path, model_size: str = "small") -> list[dict[str, Any]]:
    """Transcribe custom full VO with word_timestamps=True (faster-whisper preferred, openai-whisper fallback)."""
    # 1) Try faster-whisper (auto-install only if neither package is available)
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        try:
            import whisper  # noqa: F401
            WhisperModel = None  # type: ignore[assignment]
        except ImportError:
            import sys
            print("[CUSTOM_VO] Installing faster-whisper for word-level timestamps...", flush=True)
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper"], check=True)
            from faster_whisper import WhisperModel

    if WhisperModel is not None:
        import numpy as np

        # Decode via ffmpeg to 16kHz mono float32 PCM to bypass PyAV metadata_errors bug in faster-whisper
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(wav_path),
                "-ar", "16000", "-ac", "1", "-f", "f32le", "-",
            ],
            stdout=subprocess.PIPE,
            check=True,
        )
        audio_np = np.frombuffer(proc.stdout, dtype=np.float32)

        def _run_fw(device: str, compute_type: str) -> list[dict[str, Any]]:
            model = WhisperModel(model_size, device=device, compute_type=compute_type)
            segments, _ = model.transcribe(audio_np, language="en", word_timestamps=True, vad_filter=False)
            words: list[dict[str, Any]] = []
            for seg in segments:
                for w in (seg.words or []):
                    tok = (w.word or "").strip()
                    if tok:
                        words.append({"word": tok, "start": float(w.start), "end": float(w.end)})
            return words

        try:
            out = _run_fw("cuda", "float16")
            print(f"[CUSTOM_VO] faster-whisper ({model_size}, cuda) recognized {len(out)} words", flush=True)
        except Exception as exc:
            print(f"[CUSTOM_VO] CUDA faster-whisper unavailable ({exc}); falling back to CPU int8...", flush=True)
            out = _run_fw("cpu", "int8")
            print(f"[CUSTOM_VO] faster-whisper ({model_size}, cpu int8) recognized {len(out)} words", flush=True)
        return out

    import whisper
    model = whisper.load_model(model_size)
    res = model.transcribe(str(wav_path), language="en", word_timestamps=True)
    out = []
    for seg in res.get("segments", []):
        for w in seg.get("words", []):
            tok = str(w.get("word", "")).strip()
            if tok:
                out.append({"word": tok, "start": float(w["start"]), "end": float(w["end"])})
    print(f"[CUSTOM_VO] openai-whisper ({model_size}) recognized {len(out)} words", flush=True)
    return out


def import_custom_vo(
    custom_audio_path: Path | str,
    out_wav: Path | str,
    out_timings: Path | str,
    script_path: Path | None = None,
    word_action_path: Path | None = None,
    model_size: str = "small",
    no_bgm: bool = False,
) -> dict[str, Any]:
    """Import a user-provided full VO file (.wav/.mp3/.m4a), convert to 48kHz PCM WAV,
    run Whisper word_timestamps=True, align to EP01 script lines, and write timings.json + word_to_action.json.
    """
    src = Path(custom_audio_path)
    if not src.is_file():
        raise FileNotFoundError(f"Custom VO file not found: {src}")
    dst_wav = Path(out_wav)
    dst_tm = Path(out_timings)
    dst_wa = Path(word_action_path or (dst_tm.parent / "word_to_action.json"))
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    dst_tm.parent.mkdir(parents=True, exist_ok=True)

    # Convert input audio (.wav/.mp3/.m4a) to clean 48000 Hz mono PCM WAV
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(src),
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
            str(dst_wav),
        ],
        check=True,
    )
    total_dur = _wav_duration(dst_wav)
    print(f"[CUSTOM_VO] Converted {src.name} -> {dst_wav} (48000Hz PCM, dur={total_dur:.2f}s)", flush=True)

    items = parse_script(script_path)
    raw_words = _transcribe_full_vo_whisper(dst_wav, model_size=model_size)
    line_ranges, aligned_words = align_words_to_script(items, raw_words, total_dur)
    actions = build_word_to_action(line_ranges, aligned_words)
    lip_sync_words = {
        "hero": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in aligned_words if w.get("role") == "HERO"],
        "girl": [{"start": w["start"], "end": w["end"], "word": w["word"]} for w in aligned_words if w.get("role") == "GIRL"],
    }
    music_mode = "custom_vo_no_bgm" if no_bgm else "custom_vo_with_sfx"
    timings = {
        "episode": "ep01_food_on_a_rope",
        "mode": "custom_vo",
        "music_mode": music_mode,
        "custom_vo_source": str(src),
        "no_bgm": bool(no_bgm),
        "duration": round(total_dur, 3),
        "line_ranges": line_ranges,
        "words": aligned_words,
        "lip_sync_words": lip_sync_words,
        "vo_wav": str(dst_wav),
        "sfx_wav": "",
        "preview_mix_wav": str(dst_wav),
    }
    dst_tm.write_text(json.dumps(timings, indent=2, ensure_ascii=False), encoding="utf-8")
    dst_wa.write_text(
        json.dumps({"duration": round(total_dur, 3), "actions": actions, "lip_sync_words": lip_sync_words}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[TTS] mode=custom_vo music={music_mode} lines={len(line_ranges)} words={len(aligned_words)} dur={total_dur:.2f}s", flush=True)
    print(f"[TTS] Saved {dst_tm} and {dst_wa} ({len(actions)} action triggers)", flush=True)
    return timings


def main() -> int:
    ap = argparse.ArgumentParser(description="EP01 F5-TTS / edge-tts / custom-vo pipeline + faster-whisper")
    ap.add_argument("--script", default=str(config.SCRIPT_PATH))
    ap.add_argument("--audio-dir", default=str(config.AUDIO_DIR))
    ap.add_argument("--timings", default=str(config.TIMINGS_PATH))
    ap.add_argument("--word-action", default=str(config.WORD_ACTION_PATH))
    ap.add_argument("--asset-root", default=str(config.ASSET_ROOT))
    ap.add_argument("--engine", default=config.TTS_ENGINE, choices=["f5", "edge"])
    ap.add_argument("--custom-vo", default="", help="Path to user-provided full VO (.wav/.mp3/.m4a)")
    ap.add_argument("--no-bgm", action="store_true", help="Do not mix BGM (music already embedded in custom VO)")
    ap.add_argument("--whisper-model", default="small", help="Whisper model size for custom VO (default: small)")
    ap.add_argument("--no-whisper", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="Estimate timings without calling TTS/FFmpeg")
    args = ap.parse_args()
    if args.custom_vo:
        import_custom_vo(
            custom_audio_path=Path(args.custom_vo),
            out_wav=Path(args.audio_dir) / "vo_ep01.wav",
            out_timings=Path(args.timings),
            script_path=Path(args.script),
            word_action_path=Path(args.word_action),
            model_size=args.whisper_model,
            no_bgm=bool(args.no_bgm),
        )
        return 0
    run_tts_pipeline(
        Path(args.script),
        Path(args.audio_dir),
        Path(args.timings),
        Path(args.word_action),
        asset_root=Path(args.asset_root),
        engine=args.engine,
        use_whisper=not args.no_whisper,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
