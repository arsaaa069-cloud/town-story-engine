"""Synthesize yellow_umbrella voiceover (edge-tts local fallback), insert exact 1.2s dramatic pause,
run Engine v2 voice_clone.tighten_pacing_wav(max_pause_s=0.10, lead_pad=0.04),
and emit strictly aligned timings.json + captions.json.

On Colab T4, swap ref_voice.wav in via:
  python3 -u bounce/tools/voice_clone.py --ref .../ref_voice.wav \
      --script bounce/clips/yellow_umbrella/script.txt \
      --out-raw .../yu_raw.wav --out-vo bounce/clips/yellow_umbrella/audio/vo.wav \
      --timings bounce/clips/yellow_umbrella/timings.json \
      --tight-pacing --max-pause 0.10 --lead-pad 0.04 --asr-check
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "bounce", "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import story_render  # noqa: E402
import voice_clone  # noqa: E402

CLIP = os.path.join(ROOT, "bounce", "clips", "yellow_umbrella")
SCRIPT_PATH = os.path.join(CLIP, "script.txt")
AUDIO_DIR = os.path.join(CLIP, "audio")
VO_RAW = os.path.join(AUDIO_DIR, "vo_raw.wav")
VO_OUT = os.path.join(AUDIO_DIR, "vo.wav")
TIMINGS_OUT = os.path.join(CLIP, "timings.json")
CAPTIONS_OUT = os.path.join(CLIP, "captions.json")

VOICE = "en-US-BrianNeural"
FALLBACK_VOICES = ("en-US-BrianNeural", "en-US-GuyNeural", "en-US-ChristopherNeural")
RATE = "+6%"
TWIST_MARKER = "[PAUSE 1.2s]"
DRAMATIC_PAUSE_S = 1.20
SR = 24000


async def _synth_part(text, out_mp3):
    import edge_tts
    last_err = None
    for voice in FALLBACK_VOICES:
        try:
            comm = edge_tts.Communicate(text, voice, rate=RATE, boundary="WordBoundary")
            w_bounds = []
            with open(out_mp3, "wb") as f:
                async for ev in comm.stream():
                    if ev["type"] == "audio":
                        f.write(ev["data"])
                    elif ev["type"] == "WordBoundary":
                        t0 = ev["offset"] / 1e7
                        dur = ev["duration"] / 1e7
                        w_bounds.append((ev["text"], t0, t0 + max(0.03, dur)))
            if os.path.getsize(out_mp3) > 1024:
                return w_bounds, voice
        except Exception as e:
            last_err = e
    raise last_err


def _mp3_to_f32(mp3_path, tmp_wav):
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", mp3_path,
        "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", tmp_wav,
    ], check=True)
    x, sr = voice_clone._read_mono_f32(tmp_wav)
    return x, sr


def main():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    all_lines = [ln.strip() for ln in open(SCRIPT_PATH, encoding="utf-8").read().splitlines() if ln.strip()]
    marker_idx = next(i for i, ln in enumerate(all_lines) if TWIST_MARKER in ln)
    p1_lines = [ln for ln in all_lines[:marker_idx] if ln]
    p2_lines = [ln for ln in all_lines[marker_idx + 1:] if ln]
    raw_lines = p1_lines + p2_lines
    twist_idx = len(p1_lines)
    p1_text = " ".join(p1_lines)
    p2_text = " ".join(p2_lines)

    with tempfile.TemporaryDirectory(prefix="yu_vo_") as td:
        mp3_1, wav_1 = os.path.join(td, "p1.mp3"), os.path.join(td, "p1.wav")
        mp3_2, wav_2 = os.path.join(td, "p2.mp3"), os.path.join(td, "p2.wav")
        wb1, used_v1 = asyncio.run(_synth_part(p1_text, mp3_1))
        wb2, _used_v2 = asyncio.run(_synth_part(p2_text, mp3_2))
        global VOICE
        VOICE = used_v1
        x1, _ = _mp3_to_f32(mp3_1, wav_1)
        x2, _ = _mp3_to_f32(mp3_2, wav_2)

        # Stitch part 1 + exact 1.20s dramatic silence + part 2
        sil = np.zeros(int(round(DRAMATIC_PAUSE_S * SR)), dtype=np.float32)
        combined = np.concatenate([x1, sil, x2])
        voice_clone._write_mono_pcm16(VO_RAW, combined, SR)
        raw_dur = len(combined) / float(SR)

        pause_t0 = len(x1) / float(SR) - 0.05
        pause_t1 = (len(x1) + len(sil)) / float(SR) + 0.05
        offset_2 = (len(x1) + len(sil)) / float(SR)

        # Combine raw word timings preserving exact punctuation tokens from script.txt
        script_tokens = [w for ln in raw_lines for w in ln.split() if w.strip()]
        raw_wb = [(w, t0, t1) for (w, t0, t1) in wb1] + [(w, t0 + offset_2, t1 + offset_2) for (w, t0, t1) in wb2]

        # Align edge-tts word boundaries cleanly back to script tokens (count matches or simple linear fallback per word)
        words = []
        times = []
        if len(raw_wb) == len(script_tokens):
            for tok, (_, t0, t1) in zip(script_tokens, raw_wb):
                words.append(tok)
                times.append([round(t0, 3), round(t1, 3)])
        else:
            # Match greedily by alphanumeric prefix
            j = 0
            for tok in script_tokens:
                tc = "".join(c for c in tok.lower() if c.isalnum())
                matched = None
                for k in range(j, min(len(raw_wb), j + 4)):
                    wc = "".join(c for c in raw_wb[k][0].lower() if c.isalnum())
                    if wc == tc or (tc and wc and (wc.startswith(tc[:3]) or tc.startswith(wc[:3]))):
                        matched = k
                        break
                if matched is not None:
                    _, t0, t1 = raw_wb[matched]
                    j = matched + 1
                    words.append(tok)
                    times.append([round(t0, 3), round(t1, 3)])
                else:
                    prev_end = times[-1][1] if times else 0.04
                    words.append(tok)
                    times.append([round(prev_end, 3), round(prev_end + 0.16, 3)])

        # Build line_ranges for downstream tools
        line_ranges = []
        pos = 0
        for ln in raw_lines:
            nt = len([w for w in ln.split() if w.strip()])
            line_ranges.append([pos, pos + nt])
            pos += nt

        raw_tm = {"words": words, "times": times, "duration": round(raw_dur, 3), "line_ranges": line_ranges, "lines": raw_lines}

        # Apply Engine v2 --tight-pacing (max_pause=0.10s, lead_pad=0.04s, preserving 1.2s dramatic pause!)
        tmap, new_dur = voice_clone.tighten_pacing_wav(
            VO_RAW, VO_OUT,
            max_pause_s=0.10,
            silence_thresh_db=-40.0,
            lead_pad=0.04,
            protected_pauses=[(pause_t0, pause_t1)],
        )
        tight_tm = voice_clone.remap_timings(raw_tm, tmap, new_dur)
        tight_tm["tight_pacing"] = {"max_pause_s": 0.10, "lead_pad": 0.04, "dramatic_pause_s": DRAMATIC_PAUSE_S, "raw_duration": round(raw_dur, 3)}
        tight_tm["voice_engine"] = f"edge-tts ({VOICE}, rate={RATE}) + voice_clone.tighten_pacing_wav"

        # Compute exact pause gap after tightening for report verification
        w_before = line_ranges[twist_idx - 1][1] - 1
        w_after = line_ranges[twist_idx][0]
        actual_gap = tight_tm["times"][w_after][0] - tight_tm["times"][w_before][1]
        tight_tm["dramatic_pause_actual_s"] = round(actual_gap, 3)

        json.dump(tight_tm, open(TIMINGS_OUT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

        # Build strict vo.wav-gated captions.json (zero phantom phrases in silence!)
        caps = story_render.build_phrase_captions(
            tight_tm["words"], tight_tm["times"], new_dur,
            max_words=4, max_chars=22, vo_wav_path=VO_OUT,
        )
        json.dump({"duration": round(new_dur, 3), "captions": caps}, open(CAPTIONS_OUT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

        print(f"raw_dur={raw_dur:.2f}s -> tight_dur={new_dur:.2f}s (saved {raw_dur - new_dur:.2f}s)")
        print(f"words={len(tight_tm['words'])} | lines={len(raw_lines)} | captions={len(caps)} | dramatic_pause={actual_gap:.3f}s")
        print(f"first_word={tight_tm['words'][0]} @ {tight_tm['times'][0]} | twist={tight_tm['words'][w_after]} @ {tight_tm['times'][w_after]}")
        print(f"last_word={tight_tm['words'][-1]} @ {tight_tm['times'][-1]}")


if __name__ == "__main__":
    main()
