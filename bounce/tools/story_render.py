"""Render a segmented story clip end to end with a single-pass FFmpeg Step 7.

    python bounce/tools/story_render.py <clip_dir> [--res 1080x1920] [--samples 24] [--quality preview|final]
                                        [--segs 0,3,5] [--only-post]
                                        [--segments-dir /path/to/drive/segments]
                                        [--out /path/to/drive/out.mp4]
                                        [--grade night_vivid|vivid|vivid_v1|none]
                                        [--snow auto|on|off] [--music-db 21]

Fast Step 7 (zero per-frame Python over the full video):
  1. Builds sfx.json / amb.json and runs audio_tools/mix.py (once, unless --skip-mix).
  2. Writes captions.ass (Fredoka Bold, Shorts safe zone, keyword highlights, pop-in) in <0.1 s.
  3. Generates (once) a tiny seamless looping snow_loop.mp4 overlay (when --snow != off).
  4. Concatenates segment MP4s + color grade + snow + ASS captions + audio in ONE FFmpeg pass:
       -c:v h264_nvenc -preset p4 -rc vbr -cq 20 -pix_fmt yuv420p
     with automatic fallback to:
       -c:v libx264 -preset ultrafast -crf 20 -pix_fmt yuv420p
     if h264_nvenc is unavailable or fails.
"""
import argparse
import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(HERE)
ROOT = os.path.dirname(B)
sys.path.insert(0, HERE)
import foley  # noqa: E402
import snow  # noqa: E402


# Pure-FFmpeg equivalents of grade.py presets (zero per-frame Python overhead)
FFMPEG_GRADES = {
    "night_vivid": (
        "unsharp=5:5:0.45:5:5:0.0,"
        "curves=all='0/0.022 0.25/0.27 0.5/0.50 0.85/0.87 1/1'"
        ":b='0/0.04 0.35/0.35 1/0.98'"
        ":r='0/0.018 0.5/0.515 1/1',"
        "eq=contrast=1.08:saturation=1.24:gamma=1.14"
    ),
    "vivid": (
        "unsharp=5:5:0.45:5:5:0.0,"
        "curves=all='0/0 0.2/0.18 0.5/0.52 0.8/0.84 1/1',"
        "eq=contrast=1.12:saturation=1.25:gamma=1.07"
    ),
    "vivid_v1": (
        "unsharp=5:5:0.55:5:5:0.0,"
        "curves=all='0/0 0.2/0.16 0.5/0.52 0.8/0.86 1/1',"
        "eq=contrast=1.18:saturation=1.32:gamma=1.0"
    ),
}

MIN_SEG_BYTES = 10 * 1024  # 10 KB minimum sanity threshold for rendered segment files


def _ff_escape(path):
    """Escape a filesystem path for use inside FFmpeg filter arguments (ass=, fontsdir=)."""
    p = path.replace("\\", "/")
    p = p.replace(":", r"\:").replace("'", r"\'").replace(",", r"\,").replace("[", r"\[").replace("]", r"\]")
    return p


def _rgb_to_ass_bgr(rgb):
    r, g, b = rgb
    return f"&H00{b:02X}{g:02X}{r:02X}&"


def _ass_time(sec):
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60.0
    cs = int(round((s - int(s)) * 100))
    si = int(s)
    if cs >= 100:
        cs -= 100
        si += 1
    if si >= 60:
        si -= 60
        m += 1
    if m >= 60:
        m -= 60
        h += 1
    return f"{h}:{m:02d}:{si:02d}.{cs:02d}"


def _ass_escape(text):
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", r"\N")


# Mood keyword palette for top 3D-Shorts ASS subtitles (one uppercase accented word per chunk)
# Each entry: lowercase_word -> (priority, (R, G, B))
#   yellow #FFD426: main accents / numbers
#   red    #FF3B30: danger / negation / tension
#   blue   #4DC3FF: ice / magic / objects
#   green  #34C759: positive
_ASS_YELLOW = (255, 212, 38)   # #FFD426
_ASS_RED = (255, 59, 48)       # #FF3B30
_ASS_BLUE = (77, 195, 255)     # #4DC3FF
_ASS_GREEN = (52, 199, 89)     # #34C759

_ASS_KEYWORDS = {}
for _w, _pr in [
    ("gold", 3), ("golden", 3), ("warm", 3), ("warmth", 3), ("fireworks", 3),
    ("blessed", 3), ("perfect", 3), ("summer", 3), ("midnight", 3), ("promise", 3),
    ("thirty", 3), ("hundred", 3), ("thousand", 3), ("fifty", 3), ("countdown", 3),
    ("leo", 3), ("glow", 2), ("glows", 2), ("lights", 2), ("light", 2),
    ("year", 2), ("years", 2), ("days", 2), ("day", 2), ("ten", 2), ("nine", 2),
    ("eight", 2), ("five", 2), ("four", 2), ("first", 2), ("second", 2), ("one", 1), ("two", 1),
]:
    _ASS_KEYWORDS[_w] = (_pr, _ASS_YELLOW)

for _w, _pr in [
    ("never", 3), ("nobody", 3), ("slips", 3), ("slipped", 3), ("dark", 3),
    ("sorry", 3), ("crossed", 3), ("crack", 3), ("slammed", 3), ("shut", 3),
    ("numb", 3), ("hurt", 3), ("backward", 3), ("fell", 3), ("pulled", 3),
    ("pulls", 3), ("pull", 3), ("gripped", 3), ("gripping", 3), ("bad", 3),
    ("scratches", 3), ("scratched", 3), ("stopped", 3), ("forgot", 3),
    ("shivering", 3), ("steel", 2), ("nothing", 2), ("not", 1), ("no", 1),
    ("wasn't", 2), ("didn't", 2), ("don't", 2),
]:
    _ASS_KEYWORDS[_w] = (_pr, _ASS_RED)

for _w, _pr in [
    ("frost", 3), ("ice", 3), ("frozen", 3), ("freezing", 3), ("snow", 3),
    ("winter", 3), ("winters", 3), ("cold", 3), ("door", 2), ("doors", 2),
    ("glass", 2), ("wall", 2), ("walls", 2), ("lakes", 2), ("lake", 2),
    ("spiked", 2), ("boots", 2), ("skate", 2), ("cocoa", 2), ("collar", 2),
    ("scarf", 2), ("zipper", 2), ("rope", 2), ("clock", 2), ("breath", 2),
    ("fog", 2), ("melted", 2), ("ceiling", 2), ("floor", 2),
]:
    _ASS_KEYWORDS[_w] = (_pr, _ASS_BLUE)

for _w, _pr in [
    ("family", 3), ("home", 3), ("survives", 3), ("survive", 3), ("safe", 3),
    ("alive", 3), ("escape", 3), ("break", 2), ("happy", 3), ("together", 3),
    ("free", 2), ("hope", 3), ("save", 3), ("saved", 3), ("out", 1),
]:
    _ASS_KEYWORDS[_w] = (_pr, _ASS_GREEN)


def _clean_display_word(raw):
    # Preserve apostrophes and Sentence case; strip wrapper quotes and soft sentence punctuation
    w = str(raw).strip().strip('"“”„‟«»¿¡')
    w = w.strip(".,;:()[]{}")
    return w


def _lookup_keyword(disp_word):
    key = disp_word.strip("!?.,;:'\"“”").lower()
    return _ASS_KEYWORDS.get(key)


def compute_vo_speech_mask(vo_wav_path, frame_ms=20.0, silence_thresh_db=-42.0):
    """Return (bool_mask, frame_sec) indicating where vo.wav actually contains voiced speech energy."""
    import wave
    import numpy as np
    if not vo_wav_path or not os.path.isfile(vo_wav_path):
        return None, frame_ms / 1000.0
    try:
        with wave.open(vo_wav_path, "rb") as wf:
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
        if len(x) == 0 or sr <= 0:
            return None, frame_ms / 1000.0
        frame_n = max(1, int(round(sr * (frame_ms / 1000.0))))
        n_f = (len(x) + frame_n - 1) // frame_n
        xp = np.pad(x, (0, n_f * frame_n - len(x)))
        rms = np.sqrt(np.mean(xp.reshape(n_f, frame_n) ** 2, axis=1))
        thr = 10.0 ** (float(silence_thresh_db) / 20.0)
        return (rms >= thr), (frame_n / float(sr))
    except Exception:
        return None, frame_ms / 1000.0


def apply_music_mode(music, sr, music_segments):
    """Apply per-beat music_mode ('normal' | 'cut_hard' | 'piano_delay') cleanly to a 1D/2D audio array."""
    import numpy as np
    out = np.array(music, dtype=np.float32, copy=True)
    n = out.shape[0]
    for seg in (music_segments or []):
        t0, t1 = float(seg[0]), float(seg[1])
        mode = str(seg[2]) if len(seg) > 2 else "normal"
        delay_s = float(seg[3]) if len(seg) > 3 else 0.45
        if mode == "normal":
            continue
        i0 = max(0, min(n, int(round(t0 * sr))))
        i1 = max(i0, min(n, int(round(t1 * sr))))
        if i1 <= i0:
            continue
        if mode == "cut_hard":
            fi = min(int(round(0.012 * sr)), (i1 - i0) // 2)
            if fi > 0:
                ramp = np.linspace(1.0, 0.0, fi, dtype=np.float32)
                out[i0:i0 + fi] *= ramp[:, None] if out.ndim > 1 else ramp
            out[i0 + fi:i1] = 0.0
        elif mode == "piano_delay":
            di = min(i1, i0 + int(round(max(0.0, delay_s) * sr)))
            fi = min(int(round(0.015 * sr)), max(0, di - i0))
            if fi > 0:
                ramp = np.linspace(1.0, 0.0, fi, dtype=np.float32)
                out[i0:i0 + fi] *= ramp[:, None] if out.ndim > 1 else ramp
            out[i0 + fi:di] = 0.0
            if i1 > di:
                fo = min(int(round(0.25 * sr)), i1 - di)
                ramp_in = np.linspace(0.0, 1.0, fo, dtype=np.float32)
                out[di:di + fo] *= ramp_in[:, None] if out.ndim > 1 else ramp_in
    return out


def resolve_beat_audio_cues(beats, seg_ranges, words, times):
    """Resolve beat-level music_mode, ambient beds ('rain'/'wind'), and word-anchored foley SFX from timings.json."""
    music_segments = []
    amb_events = []
    sfx_events = []
    norm_words = [str(w).strip(".,!?;:\"'“”()[]{}").lower() for w in (words or [])]

    for i, beat in enumerate(beats or []):
        if i >= len(seg_ranges):
            break
        t0, t1 = float(seg_ranges[i][0]), float(seg_ranges[i][1])
        d = beat.get("dir") or {}
        mmode = str(beat.get("music_mode") or d.get("music_mode") or "normal")
        mdelay = float(beat.get("music_delay") or d.get("music_delay") or 0.45)
        if mmode in ("cut_hard", "piano_delay"):
            music_segments.append([round(t0, 3), round(t1, 3), mmode, round(mdelay, 3)])

        amb_spec = beat.get("ambient") or d.get("ambient")
        if amb_spec:
            if isinstance(amb_spec, str):
                amb_events.append([round(t0, 3), round(t1, 3), amb_spec, 26])
            elif isinstance(amb_spec, dict):
                amb_events.append([round(t0, 3), round(t1, 3), str(amb_spec.get("name", "winter_wind")), float(amb_spec.get("db", 26))])

        foley_list = beat.get("foley") or d.get("foley") or []
        for fev in foley_list:
            if not isinstance(fev, dict) or not fev.get("name"):
                continue
            fname = str(fev["name"])
            fgain = float(fev.get("gain", 0.85))
            offset = float(fev.get("offset", 0.0))
            fdur = fev.get("dur")
            ev_t = None
            if fev.get("at_word"):
                target_w = str(fev["at_word"]).strip(".,!?;:\"'").lower()
                # Prefer match inside this beat's [t0 - 0.15, t1 + 0.15] window first
                for wi, nw in enumerate(norm_words):
                    if wi >= len(times):
                        break
                    wt0 = float(times[wi][0])
                    if nw == target_w and (t0 - 0.15 <= wt0 <= t1 + 0.15):
                        ev_t = wt0 + offset
                        break
                if ev_t is None:
                    for wi, nw in enumerate(norm_words):
                        if wi >= len(times):
                            break
                        if nw == target_w:
                            ev_t = float(times[wi][0]) + offset
                            break
            elif "at" in fev:
                ev_t = t0 + float(fev["at"])
            elif "at_frac" in fev:
                ev_t = t0 + (t1 - t0) * float(fev["at_frac"])
            if ev_t is None:
                ev_t = t0 + 0.5 * (t1 - t0)
            ev_t = max(0.0, ev_t)
            entry = [round(ev_t, 3), fname, fgain]
            if fdur is not None:
                entry.append(float(fdur))
            sfx_events.append(entry)

    return music_segments, amb_events, sfx_events


def build_fx_state_filters(fx_intervals, cur_label):
    """Build FFmpeg filter_complex fragments for per-beat fx_state ('glow' | 'shock' | 'cut_to_black').

    fx_intervals: list of (t0, t1, state_name)
    Returns (filter_fragments_list, new_label).
    """
    by_state = {"glow": [], "shock": [], "cut_to_black": []}
    for ent in (fx_intervals or []):
        t0, t1 = float(ent[0]), float(ent[1])
        st = ent[2].get("state") if isinstance(ent[2], dict) else str(ent[2])
        if st in by_state and t1 > t0:
            by_state[st].append((t0, t1))

    frags = []
    lbl = cur_label
    if by_state["glow"]:
        en = _enable_expr(_merge_intervals(by_state["glow"]))
        nxt = "vfx_glow"
        frags.append(
            f"[{lbl}]split=2[fg_a][fg_b];"
            f"[fg_b]gblur=sigma=14:steps=2[fg_bl];"
            f"[fg_a][fg_bl]blend=c0_mode=screen:c0_opacity=0.28:c1_mode=normal:c1_opacity=1:c2_mode=normal:c2_opacity=1:enable='{en}'[{nxt}]"
        )
        lbl = nxt
    if by_state["shock"]:
        en = _enable_expr(_merge_intervals(by_state["shock"]))
        nxt = "vfx_shock"
        frags.append(
            f"[{lbl}]vignette=angle=PI/3.2:eval=init:enable='{en}',"
            f"unsharp=5:5:-0.65:5:5:0.0:enable='{en}'[{nxt}]"
        )
        lbl = nxt
    if by_state["cut_to_black"]:
        en = _enable_expr(_merge_intervals(by_state["cut_to_black"]))
        nxt = "vfx_blk"
        frags.append(f"[{lbl}]drawbox=x=0:y=0:w=iw:h=ih:color=black@1.0:t=fill:enable='{en}'[{nxt}]")
        lbl = nxt
    return frags, lbl


def build_phrase_captions(words, times, total_dur, max_words=4, max_chars=22, vo_wav_path=None):
    """Group word timings strictly inside real spoken vo.wav boundaries (zero phantom phrases in silence!)."""
    dur_lim = max(0.0, float(total_dur))
    speech_mask, frame_sec = compute_vo_speech_mask(vo_wav_path) if vo_wav_path else (None, 0.02)

    def _gate_to_vo(a0, a1):
        """Trim leading/trailing pure silence using real vo.wav RMS mask; return None if entirely silent."""
        if speech_mask is None or len(speech_mask) == 0:
            return a0, a1
        i0 = max(0, min(len(speech_mask) - 1, int(a0 / frame_sec)))
        i1 = max(i0 + 1, min(len(speech_mask), int(math.ceil(a1 / frame_sec))))
        seg_m = speech_mask[i0:i1]
        if not seg_m.any():
            return None
        first_on = int(seg_m.argmax())
        last_on = len(seg_m) - 1 - int(seg_m[::-1].argmax())
        ga0 = max(a0, (i0 + first_on) * frame_sec)
        ga1 = min(a1, (i0 + last_on + 1) * frame_sec)
        return (ga0, ga1) if ga1 > ga0 + 0.02 else None

    tokens = []
    for k, raw in enumerate(words):
        if k >= len(times):
            break
        tm_ent = times[k]
        if not tm_ent or len(tm_ent) < 1:
            continue
        raw_s = str(raw).strip()
        disp = _clean_display_word(raw_s)
        if not disp:
            continue
        t0 = float(tm_ent[0])
        t1 = float(tm_ent[1]) if len(tm_ent) > 1 else t0 + 0.16
        # Drop any bogus/out-of-bounds word outside actual vo.wav duration
        if t0 >= dur_lim or t1 <= 0.0 or t1 < t0 - 1e-4:
            continue
        t0 = max(0.0, min(dur_lim, t0))
        t1 = max(t0 + 0.02, min(dur_lim, t1))
        # Reject any individual word that sits strictly inside silence in vo.wav
        gated = _gate_to_vo(t0, t1)
        if gated is None:
            continue
        t0, t1 = gated
        hard_break = raw_s.endswith((".", "!", "?", "—"))
        soft_break = raw_s.endswith((",", ";", ":"))
        tokens.append({"disp": disp, "t0": t0, "t1": t1, "hard": hard_break, "soft": soft_break})

    # Enforce monotonic token ordering so no overlapping/phantom subtitles occur
    tokens.sort(key=lambda x: (x["t0"], x["t1"]))
    for i in range(len(tokens) - 1):
        if tokens[i]["t1"] > tokens[i + 1]["t0"]:
            tokens[i]["t1"] = max(tokens[i]["t0"] + 0.02, tokens[i + 1]["t0"])

    # Split into sentence/clause runs first so chunks never jump across full stops or long silences (>0.32s)
    runs = []
    cur_run = []
    for i, tok in enumerate(tokens):
        if cur_run and (tok["t0"] - cur_run[-1]["t1"]) > 0.32:
            runs.append(cur_run)
            cur_run = []
        cur_run.append(tok)
        if tok["hard"] or tok["soft"]:
            runs.append(cur_run)
            cur_run = []
    if cur_run:
        runs.append(cur_run)

    # Chunk each run into balanced 2-4 word blocks (keep dramatic 1-word sentences & countdown numbers intact)
    chunks = []
    for run in runs:
        n = len(run)
        if n <= max_words:
            chunks.append(run)
            continue
        idx = 0
        while idx < n:
            rem = n - idx
            if rem <= max_words:
                chunks.append(run[idx:])
                break
            if rem in (5, 6):
                take = 3
            else:
                take = 3
                cand4 = run[idx:idx + 4]
                if sum(len(x["disp"]) for x in cand4) + 3 <= max_chars:
                    take = 4
            chunks.append(run[idx:idx + take])
            idx += take

    # Compute STRICT display windows locked to actual spoken word boundaries (never linger into silence/dropout!)
    out = []
    for ci, ch in enumerate(chunks):
        t0 = ch[0]["t0"]
        ch_end = ch[-1]["t1"]
        if t0 >= dur_lim:
            continue
        plain_low = " ".join(x["disp"].strip("!?.,;:'\"").lower() for x in ch)
        is_cd = (len(ch) == 1 and plain_low in _COUNTDOWN_MAP)
        # Only tiny visual tail cushion (40ms countdown / 60ms normal), strictly capped at next spoken word!
        hold = 0.04 if is_cd else 0.06
        if ci + 1 < len(chunks):
            next_t0 = chunks[ci + 1][0]["t0"]
            t1 = min(next_t0, ch_end + hold, dur_lim)
        else:
            t1 = min(dur_lim, ch_end + hold)
        if t1 <= t0 + 0.03:
            continue
        out.append((round(t0, 3), round(t1, 3), [x["disp"] for x in ch]))
    return out


def _format_phrase_ass(word_list):
    """Format a 2-4 word block: Sentence case white, up to 1 UPPERCASE mood-colored keyword, balanced 1-2 lines."""
    best_idx = -1
    best_score = (0, 0)
    best_rgb = None
    for idx, w in enumerate(word_list):
        hit = _lookup_keyword(w)
        if hit is not None:
            pr, rgb = hit
            # Tie-break: red > blue > yellow > green, then longer word
            mood_rank = { _ASS_RED: 4, _ASS_BLUE: 3, _ASS_YELLOW: 2, _ASS_GREEN: 1 }.get(rgb, 0)
            score = (pr, mood_rank, len(w))
            if score > best_score:
                best_score = score
                best_idx = idx
                best_rgb = rgb

    rendered = []
    for idx, w in enumerate(word_list):
        esc = _ass_escape(w)
        if idx == best_idx and best_rgb is not None:
            col = _rgb_to_ass_bgr(best_rgb)
            rendered.append(rf"{{\c{col}}}{esc.upper()}{{\c&H00FFFFFF&}}")
        else:
            rendered.append(esc)

    total_chars = sum(len(w) for w in word_list) + max(0, len(word_list) - 1)
    if len(rendered) >= 3 and total_chars > 17:
        mid = len(rendered) // 2
        if len(rendered) == 3:
            left_len = len(word_list[0]) + len(word_list[1])
            right_len = len(word_list[1]) + len(word_list[2])
            mid = 2 if left_len <= right_len + 2 else 1
        return " ".join(rendered[:mid]) + r"\N" + " ".join(rendered[mid:])
    return " ".join(rendered)


_COUNTDOWN_MAP = {
    "ten": "10", "nine": "9", "eight": "8", "five": "5", "four": "4", "one": "1",
    "10": "10", "9": "9", "8": "8", "5": "5", "4": "4", "1": "1",
}


def write_ass_captions(ass_path, phrases, width, height):
    """Generate BloxTwistAnimation-style ASS subtitles kept cleanly in the lower face-safe Shorts band."""
    sx = height / 1920.0
    font_size = max(24, int(round(90 * sx)))
    cd_size = max(38, int(round(132 * sx)))
    outline = max(3, int(round(9 * sx)))
    shadow = max(2, int(round(5 * sx)))
    # Lower face-safe band: above YouTube Shorts UI (~280px) and below character faces/chest!
    margin_v = max(36, int(round(300 * sx)))
    cd_margin_v = max(44, int(round(360 * sx)))
    margin_lr = max(36, int(round(115 * sx)))

    # Montserrat-900.ttf reports family "Montserrat Thin Black" to libass/fontconfig; Bold=0 avoids synthetic faux-bold
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Shorts,Montserrat Thin Black,{font_size},&H00FFFFFF&,&H00FFFFFF&,&H00000000&,&H00000000&,0,0,0,0,100,100,0,0,1,{outline},{shadow},2,{margin_lr},{margin_lr},{margin_v},1
Style: Count,Montserrat Thin Black,{cd_size},&H0026D4FF&,&H0026D4FF&,&H00000000&,&H00000000&,0,0,0,0,100,100,0,0,1,{outline + 2},{shadow + 1},2,{margin_lr},{margin_lr},{cd_margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    pop_tag = r"\an2\fscx88\fscy88\t(0,90,\fscx103\fscy103)\t(90,140,\fscx100\fscy100)"
    pop_big = r"\an2\fscx76\fscy76\t(0,95,\fscx114\fscy114)\t(95,160,\fscx100\fscy100)"
    pop_cd = r"\an2\fscx68\fscy68\t(0,90,\fscx116\fscy116)\t(90,160,\fscx100\fscy100)"
    for t0, t1, word_list in phrases:
        if not word_list or t1 <= t0 + 0.03:
            continue
        plain_low = " ".join(w.strip("!?.,;:'\"").lower() for w in word_list)
        if len(word_list) == 1 and plain_low in _COUNTDOWN_MAP:
            lines.append(
                f"Dialogue: 1,{_ass_time(t0)},{_ass_time(t1)},Count,,0,0,0,,{{{pop_cd}}}{_COUNTDOWN_MAP[plain_low]}\n"
            )
            continue
        # Emphasize the two signature plot twists ("LEO" and "STAY WARM") with stronger pop-in
        is_twist = ("stay warm" in plain_low) or (plain_low in ("leo", "was leo", "somebody was leo"))
        tag_use = pop_big if is_twist else pop_tag
        body = _format_phrase_ass(word_list)
        lines.append(
            f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},Shorts,,0,0,0,,{{{tag_use}}}{body}\n"
        )
    with open(ass_path, "w", encoding="utf-8") as f:
        f.writelines(lines)
    return len(lines) - 1


def generate_snow_loop(out_path, width, height, fps=24, loop_sec=4.0, seed=2026):
    """Create a tiny seamless looping black-background snow clip once (takes ~1 s total)."""
    import cv2
    import numpy as np

    # Generate at <=540x960 for speed and soft natural flake edges; FFmpeg scales cleanly to target res
    scale = min(1.0, 540.0 / float(width))
    gw = max(64, (int(round(width * scale)) // 2) * 2)
    gh = max(64, (int(round(height * scale)) // 2) * 2)
    n_frames = max(24, int(round(fps * loop_sec)))
    T = n_frames / float(fps)

    rng = np.random.default_rng(seed)
    # Quantized speeds/frequencies guarantee seamless wrapping at frame n_frames -> 0
    specs = [
        # (count, radius_frac_of_w, vy_cycles_min, vy_cycles_max, vx_cycles, sway_amp, sway_cycles, alpha, blur)
        (135, 0.0030, 1, 1, 0, 0.012, 1, 0.62, 0),
        (68,  0.0054, 1, 2, 1, 0.018, 2, 0.78, 1),
        (24,  0.0108, 2, 3, 1, 0.026, 2, 0.56, 5),
    ]
    layers = []
    for count, r_frac, vy_lo, vy_hi, vx_cyc, amp, sw_cyc, alpha, blur in specs:
        layers.append(dict(
            x0=rng.random(count).astype(np.float32),
            y0=rng.random(count).astype(np.float32),
            phase=rng.uniform(0, 2 * math.pi, count).astype(np.float32),
            size_k=rng.uniform(0.75, 1.35, count).astype(np.float32),
            vy_c=rng.integers(vy_lo, vy_hi + 1, count).astype(np.float32),
            vx_c=np.full(count, vx_cyc, dtype=np.float32),
            amp=amp,
            sw_c=sw_cyc,
            r_frac=r_frac,
            alpha=alpha,
            blur=blur,
        ))

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{gw}x{gh}", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for fi in range(n_frames):
            t_norm = fi / float(n_frames)
            frame = np.zeros((gh, gw), dtype=np.float32)
            for ly in layers:
                mask = np.zeros((gh, gw), dtype=np.float32)
                base_r = max(1.0, ly["r_frac"] * gw)
                w_ang = 2.0 * math.pi * ly["sw_c"] * t_norm
                for i in range(len(ly["x0"])):
                    sway = ly["amp"] * math.sin(w_ang + float(ly["phase"][i]))
                    xf = (float(ly["x0"][i]) + float(ly["vx_c"][i]) * t_norm + sway) % 1.0
                    yf = (float(ly["y0"][i]) + float(ly["vy_c"][i]) * t_norm) % 1.0
                    px = int(xf * gw)
                    py = int(yf * gh)
                    rad = max(1, int(round(base_r * float(ly["size_k"][i]))))
                    cv2.circle(mask, (px, py), rad, 1.0, -1, lineType=cv2.LINE_AA)
                if ly["blur"] > 0:
                    k = max(3, int(round(ly["blur"] * (gw / 540.0))) | 1)
                    mask = cv2.GaussianBlur(mask, (k, k), 0)
                frame += mask * ly["alpha"]
            gray = np.clip(frame * 255.0 + 0.5, 0, 255).astype(np.uint8)
            proc.stdin.write(gray.tobytes())
    finally:
        proc.stdin.close()
    rc = proc.wait()
    if rc != 0 or not os.path.isfile(out_path):
        raise RuntimeError(f"Failed to generate snow loop clip: {out_path} (exit={rc})")
    return T


def _merge_intervals(intervals):
    if not intervals:
        return []
    intervals = sorted(intervals)
    merged = [list(intervals[0])]
    for a, b in intervals[1:]:
        if a <= merged[-1][1] + 0.005:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in merged]


def _enable_expr(intervals):
    return "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in intervals)


def _probe_video(path):
    r = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,codec_name:format=duration",
        "-of", "json", path,
    ], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    info = json.loads(r.stdout)
    streams = info.get("streams") or []
    if not streams:
        return None
    st = streams[0]
    return dict(
        width=int(st.get("width", 0)),
        height=int(st.get("height", 0)),
        codec=st.get("codec_name", ""),
        duration=float((info.get("format") or {}).get("duration") or 0.0),
    )


def _find_segment_mp4(clip, seg_dir_arg, i, fps, expected_frames, tmp_dir):
    """Locate pre-rendered MP4 for segment i, or convert a PNG segment folder via FFmpeg once."""
    cands = []
    if seg_dir_arg:
        cands.append(os.path.join(seg_dir_arg, f"seg_{i:03d}.mp4"))
        cands.append(os.path.join(seg_dir_arg, f"{i}.mp4"))
        cands.append(os.path.join(seg_dir_arg, str(i), "segment.mp4"))
    cands.append(os.path.join(clip, "segs", str(i), "segment.mp4"))
    cands.append(os.path.join(clip, "segs", f"seg_{i:03d}.mp4"))
    for p in cands:
        if os.path.isfile(p) and os.path.getsize(p) > MIN_SEG_BYTES:
            return p

    # Backward compatibility: if PNG frames exist from an older render, wrap once via FFmpeg (no Python loop)
    png_dir = os.path.join(clip, "segs", str(i), "frames")
    pngs = sorted(glob.glob(os.path.join(png_dir, "*.png")))
    if pngs:
        tmp_mp4 = os.path.join(tmp_dir, f"png_seg_{i:03d}.mp4")
        pat = os.path.join(png_dir, "%04d.png")
        subprocess.run([
            "ffmpeg", "-v", "error", "-y",
            "-framerate", str(fps), "-i", pat,
            "-frames:v", str(min(len(pngs), expected_frames)),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "17", "-pix_fmt", "yuv420p",
            tmp_mp4,
        ], check=True)
        return tmp_mp4

    raise FileNotFoundError(
        f"Segment {i} MP4 not found (checked {cands} and PNG dir {png_dir})."
    )


def _has_nvenc():
    r = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True)
    return "h264_nvenc" in (r.stdout or "")


def _run_ffmpeg_encode(base_cmd, encoder_args, label):
    cmd = base_cmd + encoder_args
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True)
    dt = time.perf_counter() - t0
    if r.returncode == 0:
        return True, dt, ""
    tail = "\n".join((r.stderr or "").splitlines()[-25:])
    print(f"  [!] Encoder {label} failed (exit={r.returncode}):\n{tail}", flush=True)
    return False, dt, tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--res", default=None, help="Output WxH (default: auto-detect from first segment)")
    ap.add_argument("--samples", type=int, default=12)
    ap.add_argument("--quality", default=None)
    ap.add_argument("--segs", default=None)
    ap.add_argument("--only-post", action="store_true")
    ap.add_argument("--segments-dir", default=None, help="Folder containing seg_000.mp4..seg_NNN.mp4 (e.g. Google Drive)")
    ap.add_argument("--out", default=None, help="Final output MP4 path (default: <clip>/out.mp4)")
    ap.add_argument("--ambience", action="store_true", help="add per-set ambience beds (off by default)")
    ap.add_argument("--jobs", type=int, default=1, help="segments rendered at the same time (non --only-post)")
    ap.add_argument("--grade", default="vivid", help="colour grade preset (night_vivid, vivid, vivid_v1, none)")
    ap.add_argument("--snow", default="auto", choices=["auto", "on", "off"], help="3-layer snowfall loop overlay")
    ap.add_argument("--vignette", default="auto", choices=["auto", "on", "off"], help="fast FFmpeg soft vignette (replaces slow CPU Blender blur)")
    ap.add_argument("--music-db", default="21", help="music bed level under the voice, dB")
    ap.add_argument("--skip-mix", action="store_true", help="reuse existing audio/final_audio.wav if present")
    args = ap.parse_args()

    clip = os.path.abspath(args.clip)
    out_mp4 = os.path.abspath(args.out) if args.out else os.path.join(clip, "out.mp4")
    os.makedirs(os.path.dirname(out_mp4) or ".", exist_ok=True)

    spec = importlib.util.spec_from_file_location("story", os.path.join(clip, "story.py"))
    story = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(story)
    FPS = story.FPS
    segs = list(range(len(story.SEGMENTS))) if not args.segs else [int(s) for s in args.segs.split(",")]

    # ------------------------------------------------------------------ 1. render segments (if not --only-post)
    if not args.only_post:
        seg_out_root = os.path.abspath(args.segments_dir) if args.segments_dir else os.path.join(clip, "segs")
        os.makedirs(seg_out_root, exist_ok=True)
        res_arg = args.res or "540x960"
        run_py = os.path.join(B, "run.py")
        renderer_py = os.path.join(B, "render", "blender_render.py")
        blender_exe = json.load(open(os.path.join(ROOT, "settings.json"))).get("blender", "blender")
        for i in segs:
            name, t0_s, t1_s, set_name = story.SEGMENTS[i][:4]
            seg_dir = os.path.join(clip, "segs", str(i))
            bake_path = os.path.join(seg_dir, "bake.json")
            os.makedirs(seg_dir, exist_ok=True)
            if not os.path.isfile(bake_path):
                subprocess.run(
                    [sys.executable, run_py, os.path.join(clip, "story.py"), "--fps", str(FPS), "--out", seg_dir, "--curves"],
                    env=dict(os.environ, SEG=str(i)), check=True,
                )
            seg_mp4 = os.path.join(seg_out_root, f"seg_{i:03d}.mp4")
            cmd = [
                blender_exe, "-b", "--python", renderer_py, "--",
                bake_path, seg_mp4,
                "--res", res_arg, "--samples", str(args.samples),
                "--blur", "0.0", "--dof", "0", "--format", "mp4", "--fast-eevee",
            ]
            if args.quality:
                cmd += ["--quality", args.quality]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if "RENDERED" not in r.stdout or not os.path.isfile(seg_mp4):
                print(r.stdout[-2000:], r.stderr[-2000:], flush=True)
                raise RuntimeError(f"Segment {i} ({name}) failed")
            print(f"segment {i} {name} ok -> {seg_mp4}", flush=True)

    # ------------------------------------------------------------------ 2. Step 7 (single-pass FFmpeg)
    t_step7 = time.perf_counter()
    print("=== Step 7: single-pass FFmpeg assembly ===", flush=True)

    tmp_dir = tempfile.mkdtemp(prefix="tse_post_")
    try:
        sfx, amb = [], []
        seg_mp4s = []
        snow_full_iv, snow_dust_iv = [], []
        prev_set = None

        for i, seg in enumerate(story.SEGMENTS):
            name, t0, t1, set_name = seg[:4]
            f0, f1 = story.frames_of(t0, t1)
            expected = f1 - f0
            mp4 = _find_segment_mp4(clip, args.segments_dir, i, FPS, expected, tmp_dir)
            seg_mp4s.append(mp4)

            s_int = snow.intensity_for_set(set_name, args.snow)
            base = f0 / FPS
            seg_end = f1 / FPS
            if s_int >= 0.8:
                snow_full_iv.append((base, seg_end))
            elif s_int > 0.01:
                snow_dust_iv.append((base, seg_end))

            bake_path = os.path.join(clip, "segs", str(i), "bake.json")
            if os.path.isfile(bake_path):
                bake = json.load(open(bake_path))
                fx, bed = foley.segment(bake, base, set_name, prev_set)
                sfx += fx
                if bed and args.ambience:
                    amb.append(bed)
                elif args.snow != "off" and s_int >= 0.8:
                    amb.append([round(base, 3), round(seg_end, 3), "winter_wind", 27])
                for e in bake.get("effects", []):
                    if e["kind"] == "sfx":
                        sfx.append([round(base + e["t"], 3), e["name"], e.get("gain", 1.0), e.get("dur")])
            prev_set = set_name

        # Detect output resolution from first segment unless explicitly overridden
        probe0 = _probe_video(seg_mp4s[0])
        if args.res:
            out_w, out_h = [int(v) for v in args.res.lower().split("x")]
        elif probe0 and probe0["width"] > 0 and probe0["height"] > 0:
            out_w, out_h = probe0["width"], probe0["height"]
        else:
            out_w, out_h = 1080, 1920
        print(f"Segments: {len(seg_mp4s)} | Output res: {out_w}x{out_h} | Grade: {args.grade} | Snow: {args.snow}", flush=True)

        # Write concat manifest (escape single quotes for FFmpeg concat demuxer)
        concat_path = os.path.join(tmp_dir, "concat_list.txt")
        with open(concat_path, "w", encoding="utf-8") as f:
            for p in seg_mp4s:
                esc = os.path.abspath(p).replace("'", r"'\''")
                f.write(f"file '{esc}'\n")

        tm = json.load(open(os.path.join(clip, "timings.json")))
        plan_p = os.path.join(clip, "plan.json")
        plan_beats = (json.load(open(plan_p, encoding="utf-8")).get("beats") or []) if os.path.isfile(plan_p) else []
        seg_ranges = [(float(sg[1]), float(sg[2])) for sg in story.SEGMENTS]
        _m_segs, _b_amb, _b_sfx = resolve_beat_audio_cues(plan_beats, seg_ranges, tm.get("words", []), tm.get("times", []))
        if _b_amb:
            amb.extend(_b_amb)
        if _b_sfx:
            sfx.extend(_b_sfx)

        # Save SFX & ambience metadata and run audio mix once
        sfx.sort(key=lambda e: e[0])
        json.dump(sfx, open(os.path.join(clip, "sfx.json"), "w"))
        json.dump(amb, open(os.path.join(clip, "amb.json"), "w"))

        # Write dramatic mix cues (0.45s silence dropouts before twists + per-beat music_mode + cold prison music cut)
        _dropouts = []
        _hits = []
        _tw_words = [str(w).strip(".,!?;:\"'").lower() for w in tm.get("words", [])]
        _tw_times = tm.get("times", [])
        for _wi in range(len(_tw_words)):
            if _wi + 1 < len(_tw_words) and _tw_words[_wi] == "stay" and _tw_words[_wi + 1] == "warm" and _wi + 1 < len(_tw_times):
                _t_on = float(_tw_times[_wi][0])
                _t_end = float(_tw_times[_wi + 1][1]) if len(_tw_times[_wi + 1]) > 1 else _t_on + 0.55
                _dropouts.append([round(max(0.0, _t_on - 0.45), 3), round(_t_on, 3)])
                _hits.append([round(_t_end + 0.04, 3), "sub_boom", 0.90])
            if _wi + 2 < len(_tw_words) and _tw_words[_wi:_wi + 3] == ["somebody", "was", "leo"] and _wi + 2 < len(_tw_times):
                _t_on = float(_tw_times[_wi][0])
                _t_end = float(_tw_times[_wi + 2][1]) if len(_tw_times[_wi + 2]) > 1 else _t_on + 0.85
                _dropouts.append([round(max(0.0, _t_on - 0.45), 3), round(_t_on, 3)])
                _hits.append([round(_t_end + 0.04, 3), "sub_boom", 0.95])
        _dur_tot = float(tm.get("duration", 0.0))
        if _dur_tot > 2.0:
            _hits.append([round(max(0.0, _dur_tot - 0.28), 3), "door_slam", 0.95])
        _pr_ranges = _merge_intervals([
            (float(sg[1]), float(sg[2])) for sg in story.SEGMENTS
            if str(sg[3]) in ("ny_prison", "ny_abyss")
        ])
        json.dump(
            {"dropouts": _dropouts, "music_segments": _m_segs, "prison_ranges": _pr_ranges, "hits": _hits},
            open(os.path.join(clip, "mix_cues.json"), "w"),
        )

        final_wav = os.path.join(clip, "audio", "final_audio.wav")
        if args.skip_mix and os.path.isfile(final_wav) and os.path.getsize(final_wav) > 1024:
            print(f"Audio: reusing {final_wav}", flush=True)
        else:
            t_mix = time.perf_counter()
            subprocess.run(
                [sys.executable, os.path.join(ROOT, "audio_tools", "mix.py"), "%.3f" % tm["duration"]],
                cwd=clip, check=True, env=dict(os.environ, MUSIC_DB=str(args.music_db), NO_SYNTH_BED="1"),
            )
            print(f"Audio mix done in {time.perf_counter() - t_mix:.2f}s", flush=True)

        # Build BloxTwistAnimation-style 2-4 word ASS subtitles strictly gated by real vo.wav speech activity
        words, times = tm["words"], tm["times"]
        tm_path = os.path.join(clip, "timings.json")
        cp = os.path.join(clip, "captions.json")
        if os.path.exists(cp):
            c = json.load(open(cp, encoding="utf8"))
            c_dur = float(c.get("duration", tm.get("duration", 0.0)))
            is_stale = (os.path.getmtime(cp) + 1.0 < os.path.getmtime(tm_path)) or (abs(c_dur - float(tm.get("duration", 0.0))) > 0.25)
            if is_stale:
                print(f"[WARN] ignoring stale captions.json (dur={c_dur:.2f}s vs timings={float(tm.get('duration', 0.0)):.2f}s)", flush=True)
            else:
                words, times = c["words"], c["times"]
        vo_wav_p = os.path.join(clip, "audio", "vo.wav")
        phrases = build_phrase_captions(words, times, tm["duration"], vo_wav_path=vo_wav_p if os.path.isfile(vo_wav_p) else None)
        ass_path = os.path.join(tmp_dir, "captions.ass")
        n_caps = write_ass_captions(ass_path, phrases, out_w, out_h)
        print(f"ASS subtitles written: {n_caps} phrase blocks (Montserrat Thin Black, fontsdir=assets/fonts)", flush=True)

        # Optional seamless looping snow clip (generated ONCE, zero per-frame Python over full video)
        full_merged = _merge_intervals(snow_full_iv)
        dust_merged = _merge_intervals(snow_dust_iv)
        use_snow = (args.snow != "off") and bool(full_merged or dust_merged)
        snow_loop_path = None
        if use_snow:
            t_sn = time.perf_counter()
            snow_loop_path = os.path.join(clip, f"snow_loop_{out_w}x{out_h}_{FPS}.mp4")
            if not (os.path.isfile(snow_loop_path) and os.path.getsize(snow_loop_path) > 10 * 1024):
                generate_snow_loop(snow_loop_path, out_w, out_h, fps=FPS, loop_sec=4.0)
                print(f"Snow loop generated in {time.perf_counter() - t_sn:.2f}s -> {snow_loop_path}", flush=True)
            else:
                print(f"Snow loop reused -> {snow_loop_path}", flush=True)

        # Build ONE filter_complex graph: scale -> grade -> snow -> ASS subtitles
        inputs = [
            "-f", "concat", "-safe", "0", "-i", concat_path,
            "-i", final_wav,
        ]
        if use_snow:
            inputs += ["-stream_loop", "-1", "-i", snow_loop_path]

        base_chain = [f"scale={out_w}:{out_h}:flags=lanczos"]
        if probe0 and 0 < probe0.get("width", 0) < out_w and args.grade == "none":
            base_chain.append("unsharp=3:3:0.22:3:3:0.0")
        base_chain.append("format=yuv420p")
        grade_f = FFMPEG_GRADES.get(args.grade)
        if args.grade != "none" and grade_f:
            base_chain.append(grade_f)
        elif args.grade != "none":
            print(f"[!] Unknown FFmpeg grade preset '{args.grade}', skipping grade.", flush=True)

        filters = [f"[0:v]{','.join(base_chain)}[base]"]
        cur_label = "base"

        if use_snow:
            # Blend snow strictly on luma (c0=screen) while preserving 100% of base U/V chroma (c1_opacity=1, c2_opacity=1).
            # IMPORTANT: in FFmpeg blend, c1_mode=normal returns input A (base chroma) at c1_opacity=1; opacity=0 replaces chroma with gray snow!
            filters.append(
                f"[2:v]scale={out_w}:{out_h}:flags=bilinear,format=yuv420p,"
                f"lutyuv=y='clip((val-16)*255/219,0,255)'[sn]"
            )
            if full_merged and dust_merged:
                filters.append("[sn]split=2[sn_full][sn_dust]")
                f_en = _enable_expr(full_merged)
                d_en = _enable_expr(dust_merged)
                filters.append(
                    f"[{cur_label}][sn_full]blend=c0_mode=screen:c0_opacity=0.88:"
                    f"c1_mode=normal:c1_opacity=1:c2_mode=normal:c2_opacity=1:"
                    f"shortest=1:enable='{f_en}'[vsn1]"
                )
                filters.append(
                    f"[vsn1][sn_dust]blend=c0_mode=screen:c0_opacity=0.25:"
                    f"c1_mode=normal:c1_opacity=1:c2_mode=normal:c2_opacity=1:"
                    f"shortest=1:enable='{d_en}'[vsn]"
                )
                cur_label = "vsn"
            elif full_merged:
                f_en = _enable_expr(full_merged)
                filters.append(
                    f"[{cur_label}][sn]blend=c0_mode=screen:c0_opacity=0.88:"
                    f"c1_mode=normal:c1_opacity=1:c2_mode=normal:c2_opacity=1:"
                    f"shortest=1:enable='{f_en}'[vsn]"
                )
                cur_label = "vsn"
            else:
                d_en = _enable_expr(dust_merged)
                filters.append(
                    f"[{cur_label}][sn]blend=c0_mode=screen:c0_opacity=0.25:"
                    f"c1_mode=normal:c1_opacity=1:c2_mode=normal:c2_opacity=1:"
                    f"shortest=1:enable='{d_en}'[vsn]"
                )
                cur_label = "vsn"

        use_vig = (args.vignette == "on") or (args.vignette == "auto" and any(str(s[3]).startswith("ny_") for s in story.SEGMENTS))
        if use_vig:
            filters.append(f"[{cur_label}]vignette=angle=PI/5:eval=init[vvig]")
            cur_label = "vvig"

        fx_ivs = []
        for _bi, _b in enumerate(plan_beats):
            if _bi >= len(seg_ranges):
                break
            _fxs = _b.get("fx_state") or (_b.get("dir") or {}).get("fx_state")
            if _fxs:
                fx_ivs.append((seg_ranges[_bi][0], seg_ranges[_bi][1], _fxs))
        fx_frags, cur_label = build_fx_state_filters(fx_ivs, cur_label)
        filters.extend(fx_frags)

        fonts_dir = os.path.join(ROOT, "assets", "fonts")
        filters.append(
            f"[{cur_label}]ass='{_ff_escape(ass_path)}':fontsdir='{_ff_escape(fonts_dir)}'[vout]"
        )
        filter_complex = ";".join(filters)

        # Write to a temp local path only if target is same file as input; otherwise directly to out_mp4
        base_cmd = [
            "ffmpeg", "-v", "error", "-y",
        ] + inputs + [
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "1:a:0",
            "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
        ]

        nvenc_args = ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "20", "-pix_fmt", "yuv420p", out_mp4]
        x264_args = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p", out_mp4]

        used_enc = None
        ok = False
        if _has_nvenc():
            print("Encoding single-pass via NVIDIA h264_nvenc...", flush=True)
            ok, enc_dt, _ = _run_ffmpeg_encode(base_cmd, nvenc_args, "h264_nvenc")
            if ok:
                used_enc = "h264_nvenc"
            else:
                print("Falling back to libx264 ultrafast...", flush=True)
        else:
            print("h264_nvenc not available — using libx264 ultrafast fallback...", flush=True)

        if not ok:
            ok, enc_dt, _ = _run_ffmpeg_encode(base_cmd, x264_args, "libx264 ultrafast")
            if not ok:
                raise RuntimeError("Single-pass FFmpeg encode failed on both NVENC and libx264.")
            used_enc = "libx264 (ultrafast)"

        # Automatic RGB color check: guarantee output is NOT grayscale!
        chk_png = os.path.join(tmp_dir, "rgb_check.png")
        chk_t = max(0.2, min(2.0, float(tm.get("duration", 1.0)) * 0.25))
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-ss", f"{chk_t:.2f}", "-i", out_mp4, "-frames:v", "1", chk_png
        ], check=False)
        if os.path.isfile(chk_png):
            import numpy as _np
            from PIL import Image as _Im
            _arr = _np.asarray(_Im.open(chk_png).convert("RGB"), dtype=_np.float32)
            _mean_rgb = _arr.mean(axis=(0, 1))
            _sat = float((_arr.max(axis=2) - _arr.min(axis=2)).mean())
            print(f"RGB CHECK @{chk_t:.2f}s: mean=({_mean_rgb[0]:.1f}, {_mean_rgb[1]:.1f}, {_mean_rgb[2]:.1f}) sat={_sat:.1f}", flush=True)
            if _sat < 6.0:
                raise RuntimeError(f"Output video appears GRAYSCALE (sat={_sat:.1f}, mean={_mean_rgb.tolist()})!")

        step7_dt = time.perf_counter() - t_step7
        size_mb = os.path.getsize(out_mp4) / (1024 * 1024)
        print(
            f"STEP 7 DONE in {step7_dt:.2f}s (encode {enc_dt:.2f}s, encoder={used_enc}) -> {out_mp4} ({size_mb:.2f} MB)",
            flush=True,
        )
        print("done ->", out_mp4, flush=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
