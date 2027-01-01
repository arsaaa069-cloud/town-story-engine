"""Headless Google Colab runner for Aura Engine (Blender 4.2 + T4 GPU).

Usage in Google Colab:
    !python3 /content/town-story-engine/aura_engine/colab_aura.py --film test_demo --res 720x1280 --samples 16
    !python3 /content/town-story-engine/aura_engine/colab_aura.py --film test_demo --res 1080x1920 --samples 32 --final
"""

from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = ENGINE_ROOT.parent

# Lightweight package check mapping (pip_name -> import_name)
REQ_MAP = {
    "numpy": "numpy",
    "scipy": "scipy",
    "pillow": "PIL",
    "opencv-python-headless": "cv2",
    "soundfile": "soundfile",
    "imageio-ffmpeg": "imageio_ffmpeg",
}


def ensure_dependencies(install_voice: bool = False) -> None:
    missing: list[str] = []
    for pip_name, mod_name in REQ_MAP.items():
        if importlib.util.find_spec(mod_name) is None:
            missing.append(pip_name)
    if install_voice and importlib.util.find_spec("kokoro_onnx") is None:
        missing.append("kokoro-onnx>=0.4.9,<0.8")
    if missing:
        print(f"[SETUP] Installing missing packages: {', '.join(missing)}", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)
    else:
        print("[SETUP] All required Python dependencies already installed.", flush=True)


def find_blender_bin() -> str:
    for cand in (
        os.environ.get("BLENDER_BIN", ""),
        os.environ.get("BLENDER", ""),
        "/content/blender-4.2/blender",
        "/usr/local/bin/blender",
        shutil.which("blender") or "",
    ):
        if cand and Path(cand).is_file():
            return cand
    raise FileNotFoundError("Blender 4.2+ not found. Set BLENDER_BIN or install to /content/blender-4.2/blender.")


def check_blender_42(blender_bin: str) -> str:
    out = subprocess.run([blender_bin, "--version"], capture_output=True, text=True, timeout=60, check=True).stdout
    first = (out.splitlines() or [""])[0].strip()
    m = re.search(r"(\d+)\.(\d+)", first)
    if not m or (int(m.group(1)), int(m.group(2))) < (4, 2):
        raise RuntimeError(f"Blender 4.2+ required, found: {first}")
    print(f"[BLENDER] {first} ({blender_bin})", flush=True)
    return first


def build_env(blender_bin: str, raytracing: bool, watermark: str) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["BLENDER"] = blender_bin
    env["AURA_RAYTRACING"] = "1" if raytracing else "0"
    env["AURA_WATERMARK"] = watermark

    # Isolated headless NVIDIA EGL setup for Google Colab T4
    egl_dir = Path("/content/nvidia_gl")
    egl_only_dir = Path("/content/nvidia_egl_only")
    egl_json = egl_only_dir / "10_nvidia.json"
    if egl_dir.is_dir():
        env.pop("DISPLAY", None)
        env.pop("EGL_PLATFORM", None)
        env.pop("__GLX_VENDOR_LIBRARY_NAME", None)
        cur = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = f"{egl_dir}:{cur}" if cur else str(egl_dir)
        if not egl_json.is_file():
            egl_only_dir.mkdir(parents=True, exist_ok=True)
            egl_json.write_text(
                '{"file_format_version": "1.0.0", "ICD": {"library_path": "libEGL_nvidia.so.0"}}',
                encoding="utf-8",
            )
        env["__EGL_VENDOR_LIBRARY_DIRS"] = str(egl_only_dir)
        env["__EGL_VENDOR_LIBRARY_FILENAMES"] = str(egl_json)
        print(
            f"[EGL_ENV] nvidia_gl=True libEGL_nvidia={(egl_dir / 'libEGL_nvidia.so.0').exists()} "
            f"vendor_json={egl_json.is_file()}",
            flush=True,
        )
    else:
        print("[EGL_ENV] /content/nvidia_gl not found (using system EGL/OpenGL).", flush=True)
    return env


def _stream_cmd(cmd: list[str], cwd: Path, env: dict[str, str], label: str) -> int:
    print(f">>> [{label}] {' '.join(cmd)}", flush=True)
    tail: list[str] = []
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    frame_re = re.compile(r"Fra:\s*(\d+)")
    saved_re = re.compile(r"Saved:\s*'?([^'\n]+)'?")
    last_fra = -1
    for line in proc.stdout:
        tail.append(line)
        if len(tail) > 60:
            tail.pop(0)
        mf = frame_re.search(line)
        ms = saved_re.search(line)
        if ms:
            print(f"[FRAME] Saved {Path(ms.group(1)).name}", flush=True)
        elif mf:
            fr = int(mf.group(1))
            if fr != last_fra:
                last_fra = fr
                print(f"[PROGRESS] Rendering frame {fr}...", flush=True)
        elif any(tag in line for tag in ("[AURA]", "[SETUP]", "[BLENDER]", "done ->", "Error", "Traceback", "Exception", "PROBLEM:")):
            print(line, end="", flush=True)
    rc = proc.wait()
    if rc != 0:
        print("".join(tail), flush=True)
    return rc


def _resolve_drive_out(project_name: str) -> Path:
    drive_root = Path("/content/drive/MyDrive")
    if drive_root.is_dir():
        d = drive_root / "aura_projects" / project_name
        d.mkdir(parents=True, exist_ok=True)
        return d
    local_d = ENGINE_ROOT / "aura" / "out" / project_name
    local_d.mkdir(parents=True, exist_ok=True)
    return local_d


def _sync_dir(src: Path, dst: Path) -> int:
    """Copy new PNGs from src -> dst without deleting completed frames."""
    dst.mkdir(parents=True, exist_ok=True)
    copied = 0
    for fp in sorted(src.glob("*.png")):
        target = dst / fp.name
        if not target.is_file() or target.stat().st_size != fp.stat().st_size:
            shutil.copy2(fp, target)
            copied += 1
    return copied


def run_aura(
    film: str,
    res: str = "720x1280",
    samples: int = 16,
    part: int = 240,
    final: bool = False,
    raytracing: bool | None = None,
    watermark: str = "@SakuTtaa",
    skip_pull: bool = False,
    with_sound: bool = False,
    project_name: str = "",
    audio: str = "",
    timings: str = "",
    no_bgm: bool = False,
    preview_sec: float = 0.0,
) -> int:
    if not skip_pull and (REPO_ROOT / ".git").is_dir():
        print(">>> [git] git pull --ff-only", flush=True)
        subprocess.run(["git", "-C", str(REPO_ROOT), "pull", "--ff-only"], check=True)

    ensure_dependencies(install_voice=with_sound)
    blender_bin = find_blender_bin()
    check_blender_42(blender_bin)

    film_py = ENGINE_ROOT / "aura" / "films" / f"{film}.py"
    if not film_py.is_file():
        avail = sorted(p.stem for p in (ENGINE_ROOT / "aura" / "films").glob("*.py"))
        raise FileNotFoundError(f"Film '{film}' not found. Available: {', '.join(avail)}")

    # Auto-resolve default EP01 VO & timings paths when running ep01_rope
    if film == "ep01_rope":
        if not audio:
            cand_a = "/content/drive/MyDrive/ep01_food_on_a_rope/audio/my_vo.wav"
            if Path(cand_a).is_file():
                audio = cand_a
        if not timings:
            cand_t = "/content/drive/MyDrive/ep01_food_on_a_rope/timings.json"
            if Path(cand_t).is_file():
                timings = cand_t
        if audio:
            no_bgm = True

    rt_enabled = final if raytracing is None else raytracing
    env = build_env(blender_bin=blender_bin, raytracing=rt_enabled, watermark=watermark)
    if audio:
        env["AURA_AUDIO_PATH"] = str(audio)
    if timings:
        env["AURA_TIMINGS_PATH"] = str(timings)

    proj = project_name or film
    out_dir = ENGINE_ROOT / "aura" / "out" / film
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    drive_dir = _resolve_drive_out(proj)
    drive_frames = drive_dir / "frames"
    drive_frames.mkdir(parents=True, exist_ok=True)

    # Resume any already rendered frames saved on Google Drive
    if drive_frames != frames_dir:
        restored = _sync_dir(drive_frames, frames_dir)
        if restored:
            print(f"[AURA] Restored {restored} cached frames from Drive -> {frames_dir}", flush=True)

    if with_sound and not no_bgm and not audio:
        rc = _stream_cmd([sys.executable, "-u", "aura/sound.py", film], ENGINE_ROOT, env, "sound")
        if rc != 0:
            print("[AURA] WARNING: sound step failed; continuing without generated audio.", flush=True)

    max_frames_cap = int(round(preview_sec * 24)) if (preview_sec and preview_sec > 0) else 0
    print(
        f"[AURA] film={film} res={res} samples={samples} part={part} raytracing={rt_enabled} "
        f"preview_sec={preview_sec} no_bgm={no_bgm} watermark={watermark} "
        f"audio={audio or 'NONE'} timings={timings or 'NONE'} drive_out={drive_dir}",
        flush=True,
    )

    # Render in resumable chunks (--part 240), capped cleanly when --preview-sec is set
    total_frames = None
    while True:
        before = len(list(frames_dir.glob("*.png")))
        if max_frames_cap and before >= max_frames_cap:
            print(f"[AURA] Preview cap reached ({before}/{max_frames_cap} frames).", flush=True)
            break
        chunk = min(part, max_frames_cap - before) if max_frames_cap else part
        cmd = [
            sys.executable, "-u", "aura/film.py",
            f"aura/films/{film}.py",
            "--res", res,
            "--samples", str(samples),
            "--part", str(chunk),
        ]
        rc = _stream_cmd(cmd, ENGINE_ROOT, env, f"render:{film}")
        now = len(list(frames_dir.glob("*.png")))

        bake_p = out_dir / "bake.json"
        if total_frames is None and bake_p.is_file():
            try:
                baked_len = len(json.loads(bake_p.read_text(encoding="utf-8")).get("frames", []))
                total_frames = min(baked_len, max_frames_cap) if max_frames_cap else baked_len
            except Exception:
                total_frames = max_frames_cap or None

        if drive_frames != frames_dir:
            pushed = _sync_dir(frames_dir, drive_frames)
            print(f"[AURA] Synced {pushed} new frames to Drive ({drive_frames})", flush=True)

        print(f"[AURA] Progress: {now}/{total_frames or '?'} frames ready.", flush=True)
        if rc == 1 and now == before and now > 0:
            break
        if rc != 0:
            raise RuntimeError(f"aura/film.py exited with {rc} at {now} frames (completed frames preserved on Drive).")
        if now == before and (total_frames is None or now < total_frames):
            raise RuntimeError(f"aura/film.py made no progress (0 new frames rendered at {now}/{total_frames or '?'}). Stopping to prevent infinite loop.")
        if total_frames is not None and now >= total_frames:
            break

    # Finish: lens + film_look + fx + 2-4 word karaoke subtitles + @SakuTtaa watermark -> MP4
    suffix = f"_preview{int(round(preview_sec))}s" if (preview_sec and preview_sec > 0) else ""
    final_mp4 = drive_dir / f"{proj}{suffix}.mp4"
    finish_cmd = [
        sys.executable, "-u", "aura/finish.py",
        "finish", film,
        "--watermark", watermark,
        "--out", str(final_mp4),
    ]
    if audio:
        finish_cmd += ["--audio", audio]
    if timings:
        finish_cmd += ["--timings", timings]
    if no_bgm:
        finish_cmd.append("--no-bgm")
    if preview_sec and preview_sec > 0:
        finish_cmd += ["--preview-sec", str(preview_sec)]
    rc = _stream_cmd(finish_cmd, ENGINE_ROOT, env, "finish")
    if rc != 0:
        raise RuntimeError(f"aura/finish.py failed with exit={rc}")

    # Copy contact sheets to Drive as well
    for sheet in sorted(out_dir.glob("sheet_*.jpg")):
        dst_s = drive_dir / sheet.name
        if dst_s != sheet:
            shutil.copy2(sheet, dst_s)

    print(f"[AURA] DONE -> {final_mp4}", flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Google Colab runner for Aura Engine (Blender 4.2 + T4 GPU)")
    ap.add_argument("--film", default="test_demo", help="Film module name under aura_engine/aura/films/")
    ap.add_argument("--project-name", default="", help="Folder name under /content/drive/MyDrive/aura_projects/")
    ap.add_argument("--res", default="720x1280", help="Render resolution (e.g. 720x1280, 1080x1920)")
    ap.add_argument("--samples", type=int, default=16, help="EEVEE Next samples (default: 16)")
    ap.add_argument("--part", type=int, default=240, help="Frames per resumable Blender chunk (default: 240)")
    ap.add_argument("--final", action="store_true", help="Final mode (enables raytracing unless --no-raytracing)")
    ap.add_argument("--raytracing", action="store_true", help="Force EEVEE raytracing ON")
    ap.add_argument("--no-raytracing", action="store_true", help="Force EEVEE raytracing OFF")
    ap.add_argument("--with-sound", action="store_true", help="Generate stereo audio bed via aura/sound.py")
    ap.add_argument("--no-bgm", action="store_true", help="Disable Aura orchestra BGM (custom VO + SFX accents only)")
    ap.add_argument("--audio", default="", help="Path to custom VO WAV/MP3 (e.g. my_vo.wav)")
    ap.add_argument("--timings", default="", help="Path to timings.json for lip-sync & 2-4 word karaoke subtitles")
    ap.add_argument("--preview-sec", type=float, default=0.0, help="Render only the first N seconds (e.g. 10 -> 240 frames)")
    ap.add_argument("--watermark", default="@SakuTtaa", help="Corner watermark text (default: @SakuTtaa)")
    ap.add_argument("--skip-pull", action="store_true", help="Skip git pull --ff-only")
    args = ap.parse_args()

    rt: bool | None = None
    if args.raytracing:
        rt = True
    elif args.no_raytracing:
        rt = False

    return run_aura(
        film=args.film,
        res=args.res,
        samples=args.samples,
        part=args.part,
        final=args.final,
        raytracing=rt,
        watermark=args.watermark,
        skip_pull=args.skip_pull,
        with_sound=args.with_sound,
        project_name=args.project_name,
        audio=args.audio,
        timings=args.timings,
        no_bgm=args.no_bgm,
        preview_sec=args.preview_sec,
    )


if __name__ == "__main__":
    raise SystemExit(main())
