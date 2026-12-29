"""Post-assembly FFmpeg pipeline for Yellow_umbrella_v2:
- .ass subtitles (1-2 words, bold + thick outline, white Hero / soft pink Maya / light blue Father)
- Fade-in + slide-up 2D RGBA overlays (ui_gallery.png, ui_imessage.png)
- Black screen on [PAUSE 1.2s]
- 3 x 0.4s micro-flashbacks at start of Act 2
- Act 2 desaturation via FFmpeg `colorhold` keeping the yellow umbrella vibrant yellow
- Smooth zoom into yellow umbrella on "...I just tell them" + seamless loop to 0:00
- H.264 `-crf 18`, 24 fps, 1080x1920 -> out.mp4
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(TOOLS_DIR))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

SPEAKER_ASS_COLOR = {
    "hero": "&H00FFFFFF",    # white
    "maya": "&H00B48CFF",    # soft pink (#FF8CB4 in BGR)
    "father": "&H00FFC885",  # light blue (#85C8FF in BGR)
}


def _fmt_ass_time(sec):
    s = max(0.0, float(sec))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    ss = s % 60.0
    return f"{h}:{m:02d}:{ss:05.2f}"


def build_ass_from_timings(timings_path, out_ass, res=(1080, 1920)):
    """Generate speaker-colored 1-2 word .ass subtitles strictly from spoken words in timings.json."""
    tm = json.load(open(timings_path, encoding="utf-8"))
    words = tm.get("words") or []
    times = tm.get("times") or []
    speakers = tm.get("word_speakers") or []
    pause_win = tm.get("pause_window")
    w_res, h_res = int(res[0]), int(res[1])

    has_mont900 = any(
        os.path.isfile(cand)
        for cand in (
            os.path.join(ROOT_DIR, "assets", "fonts", "Montserrat-900.ttf"),
            os.path.join(ROOT_DIR, "bounce", "assets", "fonts", "Montserrat-900.ttf"),
        )
    )
    font_name = "Montserrat Thin Black" if has_mont900 else "DejaVu Sans"
    bold_flag = 0 if has_mont900 else -1

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w_res}
PlayResY: {h_res}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},74,&H00FFFFFF,&H00FFFFFF,&H000A0A0C,&H90000000,{bold_flag},0,0,0,100,100,0,0,1,9,4,2,70,70,380,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # Group 1-2 words at a time per speaker & pause boundary
    blocks = []
    i = 0
    n = min(len(words), len(times))
    while i < n:
        w0 = str(words[i]).strip()
        t0 = float(times[i][0])
        t1 = float(times[i][1])
        sp0 = speakers[i] if i < len(speakers) else "hero"

        # Skip if inside pause silence window
        if pause_win and (float(pause_win[0]) + 0.04 <= 0.5 * (t0 + t1) <= float(pause_win[1]) - 0.04):
            i += 1
            continue

        chunk_words = [w0]
        if i + 1 < n:
            w1 = str(words[i + 1]).strip()
            t1_n0, t1_n1 = float(times[i + 1][0]), float(times[i + 1][1])
            sp1 = speakers[i + 1] if (i + 1) < len(speakers) else sp0
            gap = t1_n0 - t1
            ends_sent = w0.endswith((".", "!", "?", "—"))
            combined_len = len(w0) + 1 + len(w1)
            in_pause = pause_win and (float(pause_win[0]) + 0.04 <= 0.5 * (t1_n0 + t1_n1) <= float(pause_win[1]) - 0.04)
            if (not ends_sent) and (not in_pause) and sp1 == sp0 and gap < 0.25 and combined_len <= 15:
                chunk_words.append(w1)
                t1 = t1_n1
                i += 2
            else:
                i += 1
        else:
            i += 1

        if t1 <= t0:
            t1 = t0 + 0.18
        col_tag = SPEAKER_ASS_COLOR.get(sp0, SPEAKER_ASS_COLOR["hero"])
        txt = " ".join(chunk_words).replace("{", "").replace("}", "")
        blocks.append(
            f"Dialogue: 0,{_fmt_ass_time(t0)},{_fmt_ass_time(t1)},Default,{sp0},0,0,0,,{{\\c{col_tag}}}{txt}"
        )

    os.makedirs(os.path.dirname(os.path.abspath(out_ass)), exist_ok=True)
    with open(out_ass, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(blocks) + "\n")
    return out_ass


def _find_phrase_time(tm, keywords, default_t):
    words = tm.get("words") or []
    times = tm.get("times") or []
    norm_w = [re.sub(r"[^a-z0-9']", "", str(w).lower()) for w in words]
    for kw in keywords:
        parts = [p for p in kw.lower().split() if p]
        for idx in range(len(norm_w) - len(parts) + 1):
            if idx + len(parts) - 1 < len(times) and norm_w[idx:idx + len(parts)] == parts:
                return float(times[idx][0])
    return float(default_t)


def _auto_fonts_dir(explicit=""):
    if explicit and os.path.isdir(explicit):
        return explicit
    for cand in (
        os.path.join(ROOT_DIR, "assets", "fonts"),
        os.path.join(ROOT_DIR, "bounce", "assets", "fonts"),
    ):
        if os.path.isdir(cand):
            return cand
    return ""


def build_ffmpeg_command(
    raw_video,
    audio_path,
    tm,
    vid_dur,
    ass_path,
    overlays_dir,
    out_mp4,
    fps=24,
    res=(1080, 1920),
    crf=18,
    fonts_dir="",
):
    """Build single-pass deadlock-free FFmpeg filtergraph + CLI args."""
    w_res, h_res = int(res[0]), int(res[1])
    dur_total = max(float(tm.get("duration") or 0.0), float(vid_dur or 0.0), 1.0)
    pause_win = tm.get("pause_window") or [max(1.0, dur_total * 0.50), max(2.2, dur_total * 0.50 + 1.2)]
    p0 = max(0.2, min(dur_total - 1.5, float(pause_win[0])))
    p1 = max(p0 + 0.2, min(dur_total - 0.5, float(pause_win[1])))

    gal_png = os.path.join(overlays_dir, "ui_gallery.png") if overlays_dir else ""
    img_png = os.path.join(overlays_dir, "ui_imessage.png") if overlays_dir else ""
    has_gal = bool(gal_png and os.path.isfile(gal_png))
    has_img = bool(img_png and os.path.isfile(img_png))

    t_gal = min(max(0.4, p0 - 2.6), _find_phrase_time(tm, ["proof", "recents", "camera roll", "hundred", "outside"], max(0.8, p0 * 0.42)))
    t_img = min(max(0.4, p0 - 2.6), _find_phrase_time(tm, ["make it home", "home dry", "soaked", "barely"], max(0.8, p0 * 0.72)))
    t_zoom = max(p1 + 0.5, min(dur_total - 1.2, _find_phrase_time(tm, ["just tell them", "tell them"], max(p1 + 1.5, dur_total - 2.4))))

    inputs = ["-i", raw_video]
    aud_idx = 1
    inputs += ["-i", audio_path]
    next_idx = 2

    flt = []
    # Pad tail cleanly if concatenated video is shorter than final_audio.wav (e.g. 68-70s timing drift)
    if vid_dur + 0.05 < dur_total:
        pad_s = dur_total - vid_dur + 0.15
        flt.append(f"[0:v]tpad=stop_mode=clone:stop_duration={pad_s:.3f}[v_base]")
        base_lbl = "[v_base]"
    else:
        base_lbl = "[0:v]"

    # 1) Base Act 1 vs Act 2 colorhold (Act 2 desaturated, keeping yellow umbrella yellow)
    flt.append(
        f"{base_lbl}split=2[v_a1][v_a2_src];"
        f"[v_a2_src]colorhold=color=0xFFD020:similarity=0.34:blend=0.18[v_a2];"
        f"[v_a1][v_a2]overlay=0:0:eof_action=pass:enable='gte(t,{p1:.3f})'[v_col]"
    )
    cur = "[v_col]"

    # 2) Three 0.4s micro-flashbacks right at start of Act 2 (separate input slices -> zero split deadlock!)
    fb_times = [max(0.3, p0 * 0.18), max(0.6, p0 * 0.48), max(0.9, p0 * 0.78)]
    for fi, fb_src in enumerate(fb_times):
        fb_dst = p1 + 0.08 + fi * 0.72
        if fb_src + 0.40 < p0 and fb_dst + 0.40 < dur_total - 0.5 and fb_src + 0.40 <= vid_dur:
            inputs += ["-ss", f"{fb_src:.3f}", "-t", "0.40", "-i", raw_video]
            fb_idx = next_idx
            next_idx += 1
            flt.append(
                f"[{fb_idx}:v]setpts=PTS-STARTPTS+{fb_dst:.3f}/TB,eq=saturation=1.18:brightness=0.05[v_fb{fi}];"
                f"{cur}[v_fb{fi}]overlay=0:0:eof_action=pass:enable='between(t,{fb_dst:.3f},{fb_dst + 0.40:.3f})'[v_after_fb{fi}]"
            )
            cur = f"[v_after_fb{fi}]"

    # 3) Black screen during [PAUSE 1.2s]
    flt.append(f"{cur}drawbox=x=0:y=0:w=iw:h=ih:color=black@1.0:t=fill:enable='between(t,{p0:.3f},{p1:.3f})'[v_blk]")
    cur = "[v_blk]"

    # 4) Zoom into yellow umbrella on "...I just tell them" (eval=frame per-frame scale + fixed crop!)
    z_end = min(dur_total, t_zoom + 2.2)
    z_dur = max(0.5, z_end - t_zoom)
    z_expr = f"(1+0.34*min(1,max(0,(t-{t_zoom:.3f})/{z_dur:.3f})))"
    flt.append(
        f"{cur}scale=w='trunc({w_res}*{z_expr}/2)*2':h='trunc({h_res}*{z_expr}/2)*2':eval=frame:flags=lanczos,"
        f"crop={w_res}:{h_res}:(iw-{w_res})/2:(ih-{h_res})/2[v_zm]"
    )
    cur = "[v_zm]"

    # 5) Seamless loop to 0:00 (0.25s opening-frame cross-blend at tail)
    if dur_total >= 4.0 and vid_dur >= 0.4:
        loop_st = dur_total - 0.25
        inputs += ["-ss", "0", "-t", "0.25", "-i", raw_video]
        lp_idx = next_idx
        next_idx += 1
        flt.append(
            f"[{lp_idx}:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,setpts=PTS-STARTPTS+{loop_st:.3f}/TB[v_lp];"
            f"{cur}[v_lp]overlay=0:0:eof_action=pass:enable='gte(t,{loop_st:.3f})'[v_looped]"
        )
        cur = "[v_looped]"

    # 6) 2D overlays (fade-in + slide-up, eof_action=pass)
    if has_gal and p0 > 1.2:
        g_t0 = t_gal
        g_t1 = max(g_t0 + 0.5, min(p0 - 0.08, g_t0 + 2.4))
        ov_dur = g_t1 - g_t0
        inputs += ["-loop", "1", "-t", f"{ov_dur + 0.2:.2f}", "-i", gal_png]
        g_idx = next_idx
        next_idx += 1
        flt.append(
            f"[{g_idx}:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={max(0.25, ov_dur - 0.25):.2f}:d=0.25:alpha=1,"
            f"setpts=PTS-STARTPTS+{g_t0:.3f}/TB[ov_gal];"
            f"{cur}[ov_gal]overlay=x=0:y='if(lt(t-{g_t0:.3f},0.30),360*(1-(t-{g_t0:.3f})/0.30),0)':"
            f"eof_action=pass:enable='between(t,{g_t0:.3f},{g_t1:.3f})'[v_ov1]"
        )
        cur = "[v_ov1]"

    if has_img and p0 > 1.2:
        m_t0 = t_img
        m_t1 = max(m_t0 + 0.5, min(p0 - 0.08, m_t0 + 2.4))
        ov_dur = m_t1 - m_t0
        inputs += ["-loop", "1", "-t", f"{ov_dur + 0.2:.2f}", "-i", img_png]
        m_idx = next_idx
        next_idx += 1
        flt.append(
            f"[{m_idx}:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={max(0.25, ov_dur - 0.25):.2f}:d=0.25:alpha=1,"
            f"setpts=PTS-STARTPTS+{m_t0:.3f}/TB[ov_msg];"
            f"{cur}[ov_msg]overlay=x=0:y='if(lt(t-{m_t0:.3f},0.30),320*(1-(t-{m_t0:.3f})/0.30),0)':"
            f"eof_action=pass:enable='between(t,{m_t0:.3f},{m_t1:.3f})'[v_ov2]"
        )
        cur = "[v_ov2]"

    # 7) ASS subtitles burn-in
    fdir = _auto_fonts_dir(fonts_dir)
    esc_ass = ass_path.replace("\\", "/").replace(":", "\\:")
    if fdir:
        esc_fdir = fdir.replace("\\", "/").replace(":", "\\:")
        flt.append(f"{cur}ass='{esc_ass}':fontsdir='{esc_fdir}'[v_sub]")
    else:
        flt.append(f"{cur}ass='{esc_ass}'[v_sub]")
    cur = "[v_sub]"

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        *inputs,
        "-filter_complex", ";".join(flt),
        "-map", cur,
        "-map", f"{aud_idx}:a",
        "-t", f"{dur_total:.3f}",
        "-r", str(int(fps)),
        "-c:v", "libx264", "-preset", "medium", "-crf", str(int(crf)), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        out_mp4,
    ]
    return cmd


def assemble_video(
    segments_dir,
    timings_path,
    audio_path,
    overlays_dir,
    out_mp4,
    fps=24,
    res=(1080, 1920),
    crf=18,
    fonts_dir="",
):
    """Concatenate rendered segments and run single-pass FFmpeg assembly (-crf 18, 24 fps)."""
    seg_files = sorted(glob.glob(os.path.join(segments_dir, "seg_*.mp4")))
    if not seg_files:
        raise FileNotFoundError(f"No seg_*.mp4 files found in {segments_dir}")
    if not os.path.isfile(audio_path):
        raise FileNotFoundError(f"Missing audio file: {audio_path}")

    tm = json.load(open(timings_path, encoding="utf-8"))
    w_res, h_res = int(res[0]), int(res[1])

    work_dir = os.path.dirname(os.path.abspath(out_mp4))
    os.makedirs(work_dir, exist_ok=True)
    concat_txt = os.path.join(work_dir, "_concat_list.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for sp in seg_files:
            safe = os.path.abspath(sp).replace("'", "'\\''")
            f.write(f"file '{safe}'\n")

    ass_path = os.path.join(work_dir, "captions_v2.ass")
    build_ass_from_timings(timings_path, ass_path, res=res)

    raw_concat = os.path.join(work_dir, "_raw_concat.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", concat_txt,
            "-vf", f"scale={w_res}:{h_res}:flags=lanczos,fps={int(fps)},setsar=1",
            "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-an", raw_concat,
        ],
        check=True,
    )
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", raw_concat],
        capture_output=True, text=True, check=True,
    )
    vid_dur = float(pr.stdout.strip() or tm.get("duration") or 60.0)

    cmd = build_ffmpeg_command(
        raw_video=raw_concat,
        audio_path=audio_path,
        tm=tm,
        vid_dur=vid_dur,
        ass_path=ass_path,
        overlays_dir=overlays_dir,
        out_mp4=out_mp4,
        fps=fps,
        res=res,
        crf=crf,
        fonts_dir=fonts_dir,
    )
    subprocess.run(cmd, check=True)
    try:
        os.remove(raw_concat)
        os.remove(concat_txt)
    except OSError:
        pass
    return out_mp4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--segments-dir", required=True)
    ap.add_argument("--timings", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--overlays-dir", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--fonts-dir", default="")
    args = ap.parse_args()

    w, h = [int(x) for x in args.res.lower().split("x")]
    out = assemble_video(
        segments_dir=args.segments_dir,
        timings_path=args.timings,
        audio_path=args.audio,
        overlays_dir=args.overlays_dir,
        out_mp4=args.out,
        fps=args.fps,
        res=(w, h),
        crf=args.crf,
        fonts_dir=args.fonts_dir,
    )
    print(f"[out.mp4] ready -> {out}", flush=True)


if __name__ == "__main__":
    main()
