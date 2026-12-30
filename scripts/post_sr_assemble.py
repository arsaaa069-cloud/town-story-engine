"""Clean FFmpeg assembly & soft anime subtitles for `ep01_warm_can` (`school_romance`)."""
import argparse
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _fmt_ass_time(sec):
    s = max(0.0, float(sec))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    ss = s % 60.0
    return f"{h}:{m:02d}:{ss:05.2f}"


def _ff_escape(path):
    p = path.replace("\\", "/")
    return p.replace(":", r"\:").replace("'", r"\'").replace(",", r"\,").replace("[", r"\[").replace("]", r"\]")


def build_ass(timings_path, out_ass, res=(1080, 1920)):
    tm = json.load(open(timings_path, encoding="utf-8"))
    spans = tm.get("speech_segments") or []
    w_res, h_res = int(res[0]), int(res[1])

    has_mont = any(
        os.path.isfile(cand)
        for cand in (
            os.path.join(ROOT, "assets", "fonts", "Montserrat-900.ttf"),
            os.path.join(ROOT, "bounce", "assets", "fonts", "Montserrat-900.ttf"),
        )
    )
    font_name = "Montserrat Thin Black" if has_mont else "DejaVu Sans"
    bold_flag = 0 if has_mont else -1
    fsize = max(36, int(round(56 * (w_res / 1080.0))))
    margin_v = max(210, int(round(0.25 * h_res)))  # 25% from bottom -> safe zone above YouTube Shorts UI (22-28%)
    outline = max(3, int(round(6 * (w_res / 1080.0))))

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w_res}
PlayResY: {h_res}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{fsize},&H00FAF6F0,&H00FFFFFF,&H001B2233,&H88000000,{bold_flag},0,0,0,100,100,1,0,1,{outline},3,2,72,72,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    blocks = []
    for sp in spans:
        txt = str(sp.get("text", "")).strip()
        if not txt:
            continue
        t0 = float(sp.get("t0", 0.0))
        t1 = max(t0 + 0.35, float(sp.get("t1", t0 + 2.5)))
        safe_txt = txt.replace("{", "").replace("}", "")
        blocks.append(
            f"Dialogue: 0,{_fmt_ass_time(t0)},{_fmt_ass_time(t1)},Default,ren,0,0,0,,{{\\fad(160,160)}}{safe_txt}"
        )
    os.makedirs(os.path.dirname(os.path.abspath(out_ass)), exist_ok=True)
    with open(out_ass, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(blocks) + "\n")
    return out_ass


def _probe_dur(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True,
    )
    try:
        return float(r.stdout.strip())
    except Exception:
        return 21.0


def assemble(segments_dir, timings_path, audio_path, out_mp4, res="1080x1920", fps=24, crf=18, fonts_dir=""):
    segs = sorted(glob.glob(os.path.join(segments_dir, "seg_*.mp4")))
    if not segs:
        raise FileNotFoundError(f"No seg_*.mp4 in {segments_dir}")
    w_res, h_res = [int(v) for v in res.split("x")]
    work_dir = os.path.dirname(os.path.abspath(out_mp4))
    os.makedirs(work_dir, exist_ok=True)

    concat_txt = os.path.join(work_dir, "_sr_concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for s in segs:
            f.write(f"file '{os.path.abspath(s)}'\n")
    raw_mp4 = os.path.join(work_dir, "_sr_raw_concat.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", raw_mp4],
        check=True,
    )

    dur_v = _probe_dur(raw_mp4)
    ass_path = os.path.join(work_dir, "ep01_captions.ass")
    build_ass(timings_path, ass_path, res=(w_res, h_res))

    fdir_opt = f":fontsdir='{_ff_escape(fonts_dir)}'" if (fonts_dir and os.path.isdir(fonts_dir)) else ""
    fade_st = max(1.0, dur_v - 1.15)
    vf = (
        f"scale={w_res}:{h_res}:flags=lanczos,"
        f"fps={int(fps)},"
        f"fade=t=in:st=0:d=0.35,"
        f"fade=t=out:st={fade_st:.3f}:d=1.10,"
        f"ass='{_ff_escape(ass_path)}'{fdir_opt}"
    )

    for vcodec_args in (
        ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", str(crf), "-pix_fmt", "yuv420p"],
        ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p"],
    ):
        cmd = [
            "ffmpeg", "-y",
            "-i", raw_mp4,
            "-i", audio_path,
            "-vf", vf,
            "-map", "0:v:0", "-map", "1:a:0",
            *vcodec_args,
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            out_mp4,
        ]
        r = subprocess.run(cmd)
        if r.returncode == 0 and os.path.isfile(out_mp4):
            print(f"Assembled {out_mp4} ({os.path.getsize(out_mp4) / (1024*1024):.2f} MB)", flush=True)
            return out_mp4
    raise RuntimeError("FFmpeg assembly failed for both h264_nvenc and libx264")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--segments-dir", required=True)
    ap.add_argument("--timings", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--fonts-dir", default="")
    args = ap.parse_args()
    assemble(args.segments_dir, args.timings, args.audio, args.out, res=args.res, fps=args.fps, crf=args.crf, fonts_dir=args.fonts_dir)
