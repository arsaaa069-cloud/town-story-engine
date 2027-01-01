"""Gate 5: Pillow contact sheet + ASS subtitles + double exposure + FFmpeg final assembly.

Features:
  - ASS subtitles: strictly 1 word at a time (max 2 very short words), bold Montserrat-900,
    black outline, centered at chest height (~63% Y, NEVER over face), role-colored:
      [NARRATOR] white | [GIRL] pink/peach | [HERO] light blue/mint | accents yellow
  - Tiny translucent watermark just below subtitles (~70% Y)
  - Climax vignette on fridge reveal + 30-40% opacity double-exposure flashback in FFmpeg
  - Mixes vo_ep01.wav + sfx_bed.wav (warm piano enters strictly on "My turn.")
  - Final output: 1080x1920 @ 24 FPS MP4 on Google Drive
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Any

from ep01_v2 import config


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - math.floor(sec)) * 100))
    if cs >= 100:
        cs -= 100
        s += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass_subtitles(
    timings: dict[str, Any],
    out_ass: Path,
    split_window: tuple[float, float] | None = None,
) -> Path:
    """Generate ASS subtitle file: 1 word at a time (max 2 short), chest level, color-coded.

    During the 50/50 split-screen climax (`split_window`), words sit on the center divider line
    (Y = 0.50) so they never overlap hero's face in the lower half.
    """
    w_res, h_res = config.RES_X, config.RES_Y
    sub_x, sub_y = w_res // 2, int(round(h_res * config.SUBTITLE_Y_PCT))
    split_y = int(round(h_res * 0.50))
    wm_y = int(round(h_res * config.WATERMARK_Y_PCT))
    end_all = float(timings.get("duration", 10.0))

    header = f"""[Script Info]
Title: EP01 Food on a Rope
ScriptType: v4.00+
PlayResX: {w_res}
PlayResY: {h_res}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,Montserrat Black,92,&H00FFFFFF&,&H00FFFFFF&,&H00000000&,&H80000000&,1,0,0,0,100,100,1,0,1,7,3,5,40,40,40,1
Style: Watermark,Montserrat Black,28,&HA6FFFFFF&,&HA6FFFFFF&,&H80000000&,&H00000000&,0,0,0,0,100,100,2,0,1,2,0,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header.rstrip()]
    # Tiny translucent watermark just below subtitles
    lines.append(
        f"Dialogue: 0,{_fmt_ass_time(0.0)},{_fmt_ass_time(end_all)},Watermark,,0,0,0,,{{\\pos({sub_x},{wm_y})}}{config.WATERMARK_TEXT}"
    )

    raw_words = list(timings.get("words", []))
    # Group 1 word at a time (or pair 2 ultra-short words); emit sequential active-word karaoke states
    # so the current spoken word pops in warm golden-orange (#FFB830 -> ASS BGR &H0030B8FF&) while others stay white.
    active_col = "&H0030B8FF&"
    white_col = "&H00FFFFFF&"
    events: list[dict[str, Any]] = []
    i = 0
    while i < len(raw_words):
        cur = raw_words[i]
        t0 = str(cur["word"]).strip()
        ws = float(cur["start"])
        we = max(ws + 0.08, float(cur["end"]))
        role = str(cur.get("role", "NARRATOR"))
        if (
            i + 1 < len(raw_words)
            and raw_words[i + 1].get("role") == role
            and len(re.sub(r"[^\w]", "", t0)) <= 2
            and len(re.sub(r"[^\w]", "", str(raw_words[i + 1]["word"]))) <= 3
            and (float(raw_words[i + 1]["start"]) - we) <= 0.08
        ):
            nxt = raw_words[i + 1]
            t1 = str(nxt["word"]).strip()
            w1s = float(nxt["start"])
            w1e = max(w1s + 0.08, float(nxt["end"]))
            events.append({"tokens": [(t0, ws, max(ws + 0.06, w1s)), (t1, w1s, w1e)], "role": role})
            i += 2
        else:
            events.append({"tokens": [(t0, ws, we)], "role": role})
            i += 1

    emitted = 0
    for ev in events:
        toks = ev["tokens"]
        safe_toks = [t[0].replace("{", "").replace("}", "") for t in toks]
        for active_idx, (_, ts, te) in enumerate(toks):
            in_split = split_window is not None and split_window[0] <= ts <= split_window[1]
            wy = split_y if in_split else sub_y
            parts = []
            for j, stxt in enumerate(safe_toks):
                col = active_col if j == active_idx else white_col
                parts.append(f"{{\\c{col}}}{stxt}")
            pop = "{\\pos(" + f"{sub_x},{wy}" + ")\\fscx108\\fscy108\\t(0,85,\\fscx100\\fscy100)}"
            lines.append(
                f"Dialogue: 1,{_fmt_ass_time(ts)},{_fmt_ass_time(te)},Word,,0,0,0,,{pop}{' '.join(parts)}"
            )
            emitted += 1

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[ASS] Wrote {out_ass} ({emitted} karaoke word events, active=#FFB830, default_y={config.SUBTITLE_Y_PCT:.2f}, split_y=0.50)")
    return out_ass


def build_split_screen_still(
    top_png: Path,
    bot_png: Path,
    out_png: Path,
    divider_px: int = 6,
    divider_rgb: tuple[int, int, int] = (255, 244, 224),
) -> Path:
    """Compose a crisp 50/50 horizontal split-screen still (top half + thin warm-white line + bottom half)."""
    from PIL import Image, ImageDraw

    im_t = Image.open(top_png).convert("RGB")
    im_b = Image.open(bot_png).convert("RGB")
    W, H = im_t.size
    if im_b.size != (W, H):
        im_b = im_b.resize((W, H), Image.Resampling.LANCZOS)
    half_h = H // 2
    # Crop centered vertical band of each frame so faces/props sit cleanly in each half
    crop_t = im_t.crop((0, (H - half_h) // 2, W, (H - half_h) // 2 + half_h))
    crop_b = im_b.crop((0, (H - half_h) // 2, W, (H - half_h) // 2 + half_h))
    canvas = Image.new("RGB", (W, H), divider_rgb)
    canvas.paste(crop_t, (0, 0))
    canvas.paste(crop_b, (0, H - half_h))
    d = ImageDraw.Draw(canvas)
    y0 = half_h - max(2, divider_px // 2)
    y1 = y0 + max(2, divider_px)
    d.rectangle((0, y0, W, y1), fill=divider_rgb)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)
    print(f"[SPLIT] Composed 50/50 still {out_png} from {top_png.name} + {bot_png.name}")
    return out_png


def build_contact_sheet(
    images_dir: Path,
    out_png: Path,
    cols: int = 4,
    thumb_w: int = 360,
    exclude_split_parts: bool = False,
) -> Path:
    """Stitch Gate 1 / 2 / 3 / storyboard / hero3 stills into a clean inspection contact sheet."""
    from PIL import Image, ImageDraw

    # Auto-compose S22_FB_split.png whenever S22_FB_TOP & S22_FB_BOT stills are present
    top_hits = sorted(images_dir.glob("S22_FB_TOP*.png"))
    bot_hits = sorted(images_dir.glob("S22_FB_BOT*.png"))
    if top_hits and bot_hits:
        build_split_screen_still(top_hits[0], bot_hits[0], images_dir / "S22_FB_split.png")

    imgs = sorted(images_dir.glob("*.png"))
    if exclude_split_parts:
        imgs = [p for p in imgs if not (p.name.startswith("S22_FB_TOP") or p.name.startswith("S22_FB_BOT"))]
    if not imgs:
        raise FileNotFoundError(f"No PNG stills found in {images_dir}")
    thumb_h = int(round(thumb_w * (config.RES_Y / config.RES_X)))
    rows = math.ceil(len(imgs) / cols)
    sheet = Image.new("RGB", (cols * thumb_w, rows * thumb_h), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)

    for idx, p in enumerate(imgs):
        im = Image.open(p).convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        x, y = c * thumb_w, r * thumb_h
        sheet.paste(im, (x, y))
        draw.rectangle((x, y, x + thumb_w, y + 30), fill=(0, 0, 0))
        draw.text((x + 8, y + 8), p.stem, fill=(255, 255, 255))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"[SHEET] Wrote {out_png} ({len(imgs)} tiles)")
    return out_png


def assemble_final_mp4(
    shots_path: Path,
    timings_path: Path,
    segs_dir: Path,
    audio_dir: Path,
    cards_dir: Path,
    out_mp4: Path,
    nvenc: bool = True,
) -> Path:
    sb = json.loads(shots_path.read_text(encoding="utf-8"))
    timings = json.loads(timings_path.read_text(encoding="utf-8"))

    fb_meta = sb.get("flashback_double_exposure", {})
    split_win = (
        (float(fb_meta.get("start", 0.0)), float(fb_meta.get("end", 0.0)))
        if fb_meta.get("mode") == "split_screen_50_50"
        else None
    )
    ass_path = out_mp4.parent / "ep01_subtitles.ass"
    build_ass_subtitles(timings, ass_path, split_window=split_win)

    # 1) Encode each segment PNG sequence -> silent temp MP4
    tmp_dir = out_mp4.parent / "_tmp_segs"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    seg_mp4s: list[Path] = []
    for shot in sb["shots"]:
        sid = shot["id"]
        sdir = segs_dir / sid
        seg_mp4 = tmp_dir / f"{sid}.mp4"
        if not (sdir / "f_0001.png").is_file():
            raise FileNotFoundError(f"Missing rendered frames for {sid} in {sdir}")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-framerate", str(config.FPS),
                "-i", str(sdir / "f_%04d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                str(seg_mp4),
            ],
            check=True,
        )
        # Dedicated flashback shots (e.g. S22_FB) are overlaid via double exposure, not appended
        if not shot.get("is_flashback", False):
            seg_mp4s.append(seg_mp4)

    concat_list = tmp_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_mp4s), encoding="utf-8")
    base_video = tmp_dir / "base_concat.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(base_video)],
        check=True,
    )

    # 2) Build FFmpeg filtergraph: 35% double-exposure flashback + Shorts-safe 2D cards pop-in + climax vignette + ASS
    fb = sb.get("flashback_double_exposure", {})
    fb_s = float(fb.get("start", 0.0))
    fb_e = float(fb.get("end", 0.0))
    fb_op = float(fb.get("opacity", 1.0))
    fb_seg = tmp_dir / f"{fb.get('source_seg', 'S22_FB')}.mp4"
    if fb.get("mode") == "split_screen_50_50":
        top_mp4 = tmp_dir / f"{fb.get('top_seg', 'S22_FB_TOP')}.mp4"
        bot_mp4 = tmp_dir / f"{fb.get('bot_seg', 'S22_FB_BOT')}.mp4"
        if top_mp4.is_file() and bot_mp4.is_file():
            hh = config.RES_Y // 2
            div_px = max(2, int(fb.get("divider_px", 6)))
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-i", str(top_mp4), "-i", str(bot_mp4),
                    "-filter_complex",
                    f"[0:v]crop=iw:{hh}:0:(ih-{hh})/2[top];"
                    f"[1:v]crop=iw:{hh}:0:(ih-{hh})/2[bot];"
                    f"[top][bot]vstack=inputs=2,"
                    f"drawbox=x=0:y={hh - div_px // 2}:w=iw:h={div_px}:color=#FFF4E0:t=fill[out]",
                    "-map", "[out]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                    str(fb_seg),
                ],
                check=True,
            )
            print(f"[SPLIT] Built 50/50 video {fb_seg}")
    sil_s = float(sb.get("climax_silence_start", 0.0))
    piano_s = float(sb.get("piano_enter_my_turn", sil_s + 10.0))

    fonts_dir_path = config.FONT_DIR
    print(f"[SUBTITLE_FONT] path={config.FONT_PATH} exists={config.FONT_PATH.is_file()} fontsdir={fonts_dir_path}", flush=True)
    fonts_dir = str(fonts_dir_path).replace("\\", "/").replace(":", "\\:")
    ass_esc = str(ass_path).replace("\\", "/").replace(":", "\\:")

    inputs = ["-i", str(base_video)]
    vo_wav = audio_dir / "vo_ep01.wav"
    sfx_wav = audio_dir / "sfx_bed.wav"
    has_fb = fb_e > fb_s and fb_seg.is_file()
    idx_next = 1
    if has_fb:
        inputs += ["-stream_loop", "-1", "-i", str(fb_seg)]
        fb_idx = idx_next
        idx_next += 1

    print(
        f"[PRECHECK] font={config.FONT_PATH.name}(exists={config.FONT_PATH.is_file()}) "
        f"vo={(audio_dir / 'vo_ep01.wav').is_file()} sfx={(audio_dir / 'sfx_bed.wav').is_file()}"
    )

    # Stage 2D overlay cards inside YouTube Shorts Safe Zone (X:10%-82%, Y:15%-52%)
    # On closeup_*/macro_*/pov_* shots shift to UPPER free corner so cards NEVER cover eyes/faces!
    safe_x0 = int(round(config.RES_X * config.CARD_SAFE_X_RANGE[0]))  # 108
    safe_x1 = int(round(config.RES_X * config.CARD_SAFE_X_RANGE[1]))  # 885
    safe_y0 = int(round(config.RES_Y * config.CARD_SAFE_Y_RANGE[0]))  # 288
    safe_y1 = int(round(config.RES_Y * config.CARD_SAFE_Y_RANGE[1]))  # 998
    safe_cx = (safe_x0 + safe_x1) // 2
    safe_cy = (safe_y0 + safe_y1) // 2
    safe_max_w = safe_x1 - safe_x0
    safe_max_h = safe_y1 - safe_y0

    card_overlays: list[tuple[int, float, float, int, int]] = []
    from PIL import Image, ImageDraw, ImageFilter

    for shot in sb["shots"]:
        cname = shot.get("overlay_card")
        if not cname:
            continue
        cpath = cards_dir / cname
        if not cpath.is_file():
            continue
        stype = str(shot.get("shot_type", "")).lower()
        is_close = stype.startswith(("closeup", "macro", "pov"))
        # Ensure square sticky notes also get placed cleanly in Safe Zone with soft drop shadow
        im = Image.open(cpath).convert("RGBA")
        if im.size != (config.RES_X, config.RES_Y):
            framed = Image.new("RGBA", (config.RES_X, config.RES_Y), (0, 0, 0, 0))
            side = min(safe_max_w - 60, safe_max_h - 60, 410 if is_close else 560)
            sq = im.resize((side, side), Image.Resampling.LANCZOS)
            if is_close:
                # Upper-right inside Shorts Safe Zone — keeps center face 100% clear!
                px = safe_x1 - side - 12
                py = safe_y0 + 16
            else:
                px = safe_cx - side // 2
                py = safe_cy - side // 2
            sh = Image.new("RGBA", framed.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((px + 10, py + 16, px + side + 10, py + side + 16), radius=18, fill=(0, 0, 0, 140))
            sh = sh.filter(ImageFilter.GaussianBlur(radius=16))
            framed.alpha_composite(sh)
            framed.alpha_composite(sq, (px, py))
            staged_p = tmp_dir / f"card_{shot['id']}_{cname}"
            framed.save(staged_p)
            cpath = staged_p
        inputs += ["-loop", "1", "-t", f"{max(0.2, float(shot['duration'])):.3f}", "-i", str(cpath)]
        card_overlays.append((idx_next, float(shot["start"]), float(shot["end"]), safe_cx, safe_cy))
        idx_next += 1

    vo_idx = idx_next if vo_wav.is_file() else None
    if vo_idx is not None:
        inputs += ["-i", str(vo_wav)]
        idx_next += 1
    sfx_idx = idx_next if sfx_wav.is_file() else None
    if sfx_idx is not None:
        inputs += ["-i", str(sfx_wav)]
        idx_next += 1

    # Video chain
    v_filters: list[str] = []
    if has_fb:
        v_filters.append(f"[{fb_idx}:v]format=rgba,colorchannelmixer=aa={fb_op:.2f},setpts=PTS-STARTPTS[fb]")
        v_filters.append(f"[0:v][fb]overlay=0:0:enable='between(t,{fb_s:.2f},{fb_e:.2f})':shortest=1[v_de]")
        cur_v = "[v_de]"
    else:
        cur_v = "[0:v]"

    # Smooth scale pop-in (0.82 -> 1.0 over 0.18s) strictly within Shorts Safe Zone
    for k, (cidx, st, en, cx, cy) in enumerate(card_overlays):
        lbl_s = f"[cs{k}]"
        lbl_o = f"[vo{k}]"
        pop_expr = f"if(lt(t,{st + 0.18:.3f}),0.82+0.18*((t-{st:.3f})/0.18),1.0)"
        v_filters.append(
            f"[{cidx}:v]format=rgba,scale=w='trunc(iw*({pop_expr})/2)*2':h='trunc(ih*({pop_expr})/2)*2':eval=frame{lbl_s}"
        )
        v_filters.append(
            f"{cur_v}{lbl_s}overlay=x='(W-w)/2':y='(H-h)/2':enable='between(t,{st:.2f},{en:.2f})':shortest=0{lbl_o}"
        )
        cur_v = lbl_o

    # Soft climax vignette + subtle edge blur during fridge reveal until "My turn."
    v_filters.append(f"{cur_v}vignette=angle=PI/3.6:enable='between(t,{sil_s:.2f},{piano_s:.2f})'[v_vig0]")
    v_filters.append(f"[v_vig0]split=2[vc_sharp][vc_blur]")
    v_filters.append(f"[vc_blur]gblur=sigma=8:steps=1[v_bl]")
    v_filters.append(f"[vc_sharp][v_bl]blend=all_expr='if(between(T,{sil_s:.2f},{piano_s:.2f}),A*(1-0.28*min(1,pow(hypot((X-W/2)/(W/2),(Y-H/2)/(H/2))/0.95,2)))+B*(0.28*min(1,pow(hypot((X-W/2)/(W/2),(Y-H/2)/(H/2))/0.95,2))),A)'[v_vig]")
    v_filters.append(f"[v_vig]eq=contrast=1.05:saturation=1.16:gamma=0.98,vignette=angle=PI/5:eval=init,ass='{ass_esc}':fontsdir='{fonts_dir}'[v_out]")

    # Audio chain (seamless 0.00s loop edge trim!)
    a_map = []
    if vo_idx is not None and sfx_idx is not None:
        v_filters.append(
            f"[{vo_idx}:a][{sfx_idx}:a]amix=inputs=2:duration=first:dropout_transition=0,"
            "loudnorm=I=-14:TP=-1.0:LRA=9,"
            "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.0,"
            "areverse,silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.0,areverse[a_out]"
        )
        a_map = ["-map", "[a_out]"]
    elif vo_idx is not None:
        a_map = ["-map", f"{vo_idx}:a"]

    vcodec = ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "20"] if nvenc else ["-c:v", "libx264", "-crf", "18", "-preset", "medium"]
    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(v_filters),
        "-map", "[v_out]", *a_map,
        *vcodec,
        "-pix_fmt", "yuv420p",
        "-r", str(config.FPS),
        "-c:a", "aac", "-b:a", "192k",
        str(out_mp4),
    ]
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)
    print(f"[FINAL] Exported {out_mp4}")
    return out_mp4


def assemble_preview_mp4(
    shots_path: Path,
    timings_path: Path,
    segs_dir: Path,
    audio_dir: Path,
    out_mp4: Path,
) -> Path:
    """Assemble fast 3-shot HD test video (S01, S13, S22_FB) using audio_preview_mix.wav + Montserrat Black ASS."""
    sb = json.loads(shots_path.read_text(encoding="utf-8"))
    timings = json.loads(timings_path.read_text(encoding="utf-8"))
    shot_map = {s["id"]: s for s in sb["shots"]}

    # Log exact subtitle font resolved for libass
    font_ok = config.FONT_PATH.is_file()
    print(f"[SUBTITLE_FONT] path={config.FONT_PATH} exists={font_ok} fontsdir={config.FONT_DIR}", flush=True)

    tmp_dir = out_mp4.parent / "_tmp_preview3"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    def _encode_seg(sid: str) -> tuple[Path, float]:
        sdir = segs_dir / sid
        if not (sdir / "f_0001.png").is_file():
            raise FileNotFoundError(f"Missing rendered frames for {sid} in {sdir}")
        mp4_p = tmp_dir / f"{sid}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-framerate", str(config.FPS),
                "-i", str(sdir / "f_%04d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                str(mp4_p),
            ],
            check=True,
        )
        n_f = len(list(sdir.glob("f_*.png")))
        return mp4_p, max(0.5, n_f / float(config.FPS))

    s01_mp4, d01 = _encode_seg("S01")
    s13_mp4, d13 = _encode_seg("S13")
    top_mp4, d_top = _encode_seg("S22_FB_TOP")
    bot_mp4, _ = _encode_seg("S22_FB_BOT")
    split_mp4 = tmp_dir / "S22_FB.mp4"
    hh = config.RES_Y // 2
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(top_mp4), "-i", str(bot_mp4),
            "-filter_complex",
            f"[0:v]crop=iw:{hh}:0:(ih-{hh})/2[top];"
            f"[1:v]crop=iw:{hh}:0:(ih-{hh})/2[bot];"
            f"[top][bot]vstack=inputs=2,"
            f"drawbox=x=0:y={hh - 3}:w=iw:h=6:color=#FFF4E0:t=fill[out]",
            "-map", "[out]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            str(split_mp4),
        ],
        check=True,
    )

    concat_list = tmp_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in (s01_mp4, s13_mp4, split_mp4)),
        encoding="utf-8",
    )
    base_v = tmp_dir / "base_preview.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(base_v)],
        check=True,
    )

    # Remap spoken words from S01, S13, and S18 (for S22_FB split) onto the preview timeline
    all_words = list(timings.get("words", []))
    prev_words: list[dict[str, Any]] = []
    for sid, t_dest, dur in (("S01", 0.0, d01), ("S13", d01, d13), ("S22", d01 + d13, d_top)):
        sh = shot_map.get(sid)
        if not sh:
            continue
        st, en = float(sh["start"]), float(sh["end"])
        for w in all_words:
            ws = float(w["start"])
            if st - 0.05 <= ws < min(en, st + dur):
                prev_words.append({
                    "word": w["word"],
                    "role": w.get("role", "NARRATOR"),
                    "start": round(t_dest + max(0.0, ws - st), 3),
                    "end": round(t_dest + min(dur, float(w["end"]) - st), 3),
                })

    total_prev = d01 + d13 + d_top
    ass_path = tmp_dir / "preview_3shots.ass"
    build_ass_subtitles(
        {"duration": total_prev, "words": prev_words},
        ass_path,
        split_window=(d01 + d13, total_prev),
    )

    mix_wav = audio_dir / "audio_preview_mix.wav"
    audio_src = mix_wav if mix_wav.is_file() else (audio_dir / "vo_ep01.wav")
    if not audio_src.is_file():
        raise FileNotFoundError(f"Missing audio preview source: {audio_src}")

    ass_esc = ass_path.as_posix().replace(":", r"\:")
    fdir_esc = config.FONT_DIR.as_posix().replace(":", r"\:")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(base_v), "-i", str(audio_src),
            "-filter_complex", f"[0:v]eq=contrast=1.05:saturation=1.16:gamma=0.98,vignette=angle=PI/5:eval=init,ass='{ass_esc}':fontsdir='{fdir_esc}'[vout]",
            "-map", "[vout]", "-map", "1:a:0",
            "-t", f"{total_prev:.3f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    print(f"[PREVIEW_MP4] Wrote {out_mp4} ({total_prev:.2f}s) | audio={audio_src.name} | font={config.FONT_PATH.name}(exists={font_ok})", flush=True)
    return out_mp4


def main() -> int:
    ap = argparse.ArgumentParser(description="EP01 Gate 5 post-assembly (ASS + double exposure + FFmpeg)")
    ap.add_argument("--shots", default=str(config.SHOTS_PATH))
    ap.add_argument("--timings", default=str(config.TIMINGS_PATH))
    ap.add_argument("--segs-dir", default=str(config.SEGS_DIR))
    ap.add_argument("--audio-dir", default=str(config.AUDIO_DIR))
    ap.add_argument("--cards-dir", default=str(config.CARDS_DIR))
    ap.add_argument("--out", default=str(config.FINAL_MP4))
    ap.add_argument("--ass-only", action="store_true")
    ap.add_argument("--preview-mp4", action="store_true", help="Assemble 3-shot HD test MP4 (S01, S13, S22_FB)")
    ap.add_argument("--sheet-dir", default="", help="Build contact sheet PNG from directory of stills")
    ap.add_argument("--sheet-out", default="")
    ap.add_argument("--sheet-cols", type=int, default=4)
    ap.add_argument("--sheet-thumb-w", type=int, default=360)
    ap.add_argument("--exclude-split-parts", action="store_true")
    ap.add_argument("--cpu", action="store_true", help="Use libx264 instead of h264_nvenc")
    args = ap.parse_args()

    if args.sheet_dir:
        out_p = Path(args.sheet_out) if args.sheet_out else Path(args.sheet_dir) / "_contact_sheet.png"
        build_contact_sheet(
            Path(args.sheet_dir),
            out_p,
            cols=args.sheet_cols,
            thumb_w=args.sheet_thumb_w,
            exclude_split_parts=args.exclude_split_parts,
        )
        return 0
    if args.preview_mp4:
        out_p = Path(args.out) if args.out != str(config.FINAL_MP4) else (config.GATES_DIR / "ep01_preview_3shots.mp4")
        assemble_preview_mp4(
            Path(args.shots),
            Path(args.timings),
            Path(args.segs_dir),
            Path(args.audio_dir),
            out_p,
        )
        return 0
    if args.ass_only:
        tm = json.loads(Path(args.timings).read_text(encoding="utf-8"))
        out_ass = Path(args.out).parent / "ep01_subtitles.ass"
        build_ass_subtitles(tm, out_ass)
        return 0

    assemble_final_mp4(
        Path(args.shots),
        Path(args.timings),
        Path(args.segs_dir),
        Path(args.audio_dir),
        Path(args.cards_dir),
        Path(args.out),
        nvenc=not args.cpu,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
