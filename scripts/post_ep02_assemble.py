#!/usr/bin/env python3
"""Assemble ep02_hear_truth PNG sequence + final_audio.wav + Tsumazi 1-2 word pop ASS subtitles into 9:16 MP4.

Subtitle style (Montserrat Black from assets/fonts/Montserrat-900.ttf):
  - [REN]: white with bold black outline (bright green accents on "Interesting." and "Nah, I'm fine.")
  - [HANA — OUT LOUD]: light pink with bold black outline
  - [HANA — TRUTH]: bright neon pink italic with 💭
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CLIP = ROOT / "bounce" / "clips" / "ep02_hear_truth"
FONTS_DIR = ROOT / "assets" / "fonts"


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60.0
    return f"{h}:{m:02d}:{s:05.2f}"


def _clean_word(w: str) -> str:
    return re.sub(r"[^a-z']", "", w.lower())


def _is_green_accent(chunk_text: str) -> bool:
    low = chunk_text.lower()
    return ("interesting" in low) or ("nah," in low) or ("i'm fine" in low)


def build_ass(timings: dict, out_ass: Path, res_w: int = 1080, res_h: int = 1920) -> Path:
    words = timings.get("words") or []
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {res_w}
PlayResY: {res_h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Ren,Montserrat Black,86,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,1,0,1,9,4,5,60,60,0,1
Style: RenGreen,Montserrat Black,92,&H006EFF4C,&H006EFF4C,&H00000000,&H64000000,-1,0,0,0,100,100,1,0,1,9,4,5,60,60,0,1
Style: HanaOut,Montserrat Black,86,&H00D6C4FF,&H00D6C4FF,&H00000000,&H64000000,-1,0,0,0,100,100,1,0,1,9,4,5,60,60,0,1
Style: HanaTruth,Montserrat Black,84,&H00B34FFF,&H00B34FFF,&H00000000,&H64000000,-1,-1,0,0,100,100,1,0,1,9,4,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # Group into 1-2 word punchy center chunks
    lines = []
    i = 0
    while i < len(words):
        role = words[i].get("role", "ren")
        take = 1 if (i + 1 >= len(words) or words[i + 1].get("role", "ren") != role) else 2
        # Keep punchy single word on "Interesting." or "YES!"
        cw0 = words[i]["word"]
        if cw0.lower().startswith("interesting") or cw0.upper().startswith("YES"):
            take = 1
        grp = words[i:i + take]
        t0 = float(grp[0]["start"])
        t1 = float(grp[-1]["end"])
        txt = " ".join(g["word"] for g in grp)
        if role == "hana_truth":
            style = "HanaTruth"
            txt = f"💭 {txt}"
        elif role == "hana_out":
            style = "HanaOut"
        else:
            style = "RenGreen" if _is_green_accent(txt) else "Ren"
        # Subtle Tsumazi pop animation (88% -> 108% -> 100%)
        pop = r"{\fscx88\fscy88\t(0,75,\fscx108\fscy108)\t(75,140,\fscx100\fscy100)}"
        safe_txt = txt.replace("{", "").replace("}", "")
        lines.append(f"Dialogue: 0,{_fmt_ass_time(t0)},{_fmt_ass_time(t1)},{style},,0,0,0,,{pop}{safe_txt}")
        i += take

    out_ass.parent.mkdir(parents=True, exist_ok=True)
    out_ass.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return out_ass


def assemble(frames_dir: Path, audio_wav: Path, ass_path: Path, out_mp4: Path, fps: int = 24, out_res: str = "1080x1920", use_nvenc: bool = False, timings: dict | None = None) -> None:
    w, h = [int(v) for v in out_res.lower().split("x")]
    fonts_esc = str(FONTS_DIR).replace(":", r"\:")
    ass_esc = str(ass_path).replace(":", r"\:")
    # Optional micro chromatic aberration (2-3px for 0.3s) on [HANA — TRUTH] entry & cocoa drop
    aberr_parts = []
    if timings:
        for lr in timings.get("line_ranges", []):
            if lr.get("role") == "hana_truth" or "dropped her cocoa" in lr.get("text", ""):
                t0 = float(lr["start"])
                aberr_parts.append(f"between(t,{t0:.2f},{t0 + 0.30:.2f})")
    vf_chain = [
        f"scale={w}:{h}:flags=lanczos",
        # Subtle winter Teal & Orange color grade (cooler shadows, warmer amber highlights/faces)
        "colorbalance=rs=-0.03:gs=-0.01:bs=0.05:rm=0.02:gm=0.01:bm=-0.02:rh=0.05:gh=0.02:bh=-0.04",
        # Minimal live film grain to remove OIDN plastic smoothness
        "noise=alls=3:allf=t",
    ]
    if aberr_parts:
        expr = "+".join(aberr_parts[:10])
        vf_chain.append(f"rgbashift=rh=3:bh=-3:enable='{expr}'")
    vf_chain.append(f"ass='{ass_esc}':fontsdir='{fonts_esc}'")
    vf = ",".join(vf_chain)
    vcodec = ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "19"] if use_nvenc else ["-c:v", "libx264", "-preset", "medium", "-crf", "18"]
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-i", str(frames_dir / "%04d.png"),
        "-i", str(audio_wav),
        "-vf", vf,
        *vcodec,
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_mp4),
    ]
    print("[FFMPEG]", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip-dir", default=str(DEFAULT_CLIP))
    ap.add_argument("--frames-dir", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--res", default="1080x1920")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--nvenc", action="store_true")
    ap.add_argument("--ass-only", action="store_true")
    args = ap.parse_args()

    clip_dir = Path(args.clip_dir)
    timings = json.loads((clip_dir / "timings.json").read_text(encoding="utf-8"))
    w, h = [int(v) for v in args.res.lower().split("x")]
    ass_path = build_ass(timings, clip_dir / "subtitles.ass", res_w=w, res_h=h)
    print(f"[ASS] Wrote {ass_path} ({len(ass_path.read_text(encoding='utf-8').splitlines())} lines)", flush=True)
    if args.ass_only:
        return 0
    frames_dir = Path(args.frames_dir) if args.frames_dir else (clip_dir / "frames")
    audio_wav = clip_dir / "audio" / "final_audio.wav"
    out_mp4 = Path(args.out) if args.out else (clip_dir / "out.mp4")
    assemble(frames_dir, audio_wav, ass_path, out_mp4, fps=args.fps, out_res=args.res, use_nvenc=args.nvenc, timings=timings)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
