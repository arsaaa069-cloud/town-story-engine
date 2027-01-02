"""One-button Colab launcher for EP01 'Food on a Rope' (no long copy-paste cells needed).

Usage in Google Colab:
    !python3 /content/town-story-engine/ep01_v2/colab_run.py --stage storyboard
    !python3 /content/town-story-engine/ep01_v2/colab_run.py --stage full
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
KEY_LOG_TAGS = (
    "[PRECHECK]",
    "[PRECHECK:BGM_PATH]",
    "[TTS]",
    "[AUDIO_MIX]",
    "[ROOM_TEX]",
    "[FACE_CUSTOM:",
    "[FACE_TEX:",
    "[NIGHT_WIN]",
    "[HOOK:S01]",
    "[HAIR_PARENT:",
    "[SB_CHECK:",
    "[FACING_CHECK",
    "[SB_SCENE]",
    "[STORYBOARD_FRAME]",
    "[STORYBOARD]",
    "[SPLIT]",
    "[SHEET]",
    "[SUBTITLE_FONT]",
    "[PREVIEW_MP4]",
    "[RESUME]",
    "[ASS]",
    "[FINAL]",
    "[SEG ",
    "[GATE 4]",
    "[CAM_DYN]",
    "[ATMO]",
    "[SFX_ACCENTS]",
    "[GIRL_RARM_",
    "[NIGHT_RIM]",
    "[GPU_BACKEND]",
    "[RENDER_OVERRIDE]",
    "[SKIP]",
    "[UPSCALE]",
    "Error",
    "Traceback",
    "Exception",
)


def _find_blender_bin() -> str:
    for cand in (
        os.environ.get("BLENDER_BIN", ""),
        "/content/blender-4.2/blender",
        "/usr/local/bin/blender",
        "blender",
    ):
        if cand and (Path(cand).is_file() or cand == "blender"):
            return cand
    return "/content/blender-4.2/blender"


def _build_env(engine: str = "f5", trim_start: str = "0.5") -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env.setdefault("TTS_ENGINE", engine)
    env.setdefault("GIRL_SASSY_TRIM_START", trim_start)
    # Isolated headless NVIDIA EGL on Colab T4 (prevents EGL_BAD_MATCH / CPU llvmpipe fallback!)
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
        print("[EGL_ENV] WARNING: /content/nvidia_gl not found!", flush=True)
    # Ensure repo root is importable
    py_path = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{REPO_ROOT}:{py_path}" if py_path else str(REPO_ROOT)
    return env


def _run_py(module: str, args: list[str], env: dict[str, str], label: str) -> None:
    cmd = [sys.executable, "-u", "-m", module, *args]
    print(f">>> [{label}] {' '.join(cmd)}", flush=True)
    tail: list[str] = []
    proc = subprocess.Popen(
        cmd, cwd=str(REPO_ROOT), env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        tail.append(line)
        if len(tail) > 50:
            tail.pop(0)
        if label == "tts_pipeline" or any(tag in line for tag in KEY_LOG_TAGS):
            print(line, end="", flush=True)
    rc = proc.wait()
    if rc != 0:
        print("".join(tail), flush=True)
        raise RuntimeError(f"{label} failed with exit={rc}")


def _run_blender_gate(
    gate: str,
    env: dict[str, str],
    only_segs: str = "",
    samples: int = 0,
    res: str = "",
) -> str:
    blender_bin = _find_blender_bin()
    cmd = [
        blender_bin, "-b", "--python-exit-code", "1", "--gpu-backend", "opengl",
        "--python", str(REPO_ROOT / "ep01_v2" / "blender_scene.py"),
        "--", "--gate", gate,
    ]
    if only_segs:
        cmd += ["--only-segs", only_segs]
    if int(samples or 0) > 0:
        cmd += ["--samples", str(int(samples))]
    if res:
        cmd += ["--res", res]
    print(f">>> [blender:{gate}] {' '.join(cmd)}", flush=True)
    tail: list[str] = []
    facing_summary = ""
    proc = subprocess.Popen(
        cmd, cwd=str(REPO_ROOT), env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        tail.append(line)
        if len(tail) > 50:
            tail.pop(0)
        if line.startswith("[FACING_CHECK: "):
            facing_summary = line.strip()
        if any(tag in line for tag in KEY_LOG_TAGS):
            print(line, end="", flush=True)
    rc = proc.wait()
    if rc != 0:
        print("".join(tail), flush=True)
        raise RuntimeError(f"blender --gate {gate} failed with exit={rc}")
    return facing_summary


def _maybe_display_colab(sheet_png: Path, vo_wav: Path) -> None:
    """Auto-display storyboard sheet & playable voice audio inside Jupyter/Colab."""
    try:
        from IPython import get_ipython
        from IPython.display import Audio, Image, display

        if get_ipython() is None:
            return
        if sheet_png.is_file():
            print(f"=== {sheet_png.name} ===", flush=True)
            display(Image(str(sheet_png), width=1020))
        if vo_wav.is_file():
            print(f"=== {vo_wav.name} ===", flush=True)
            display(Audio(str(vo_wav)))
    except Exception as exc:
        print(f"[DISPLAY_SKIP] {exc}", flush=True)


def run_stage(
    stage: str,
    engine: str = "f5",
    trim_start: str = "0.5",
    skip_pull: bool = False,
    only_segs: str = "",
    force_tts: bool = False,
    force_storyboard: bool = False,
    custom_vo: str = "",
    no_bgm: bool = False,
    watermark: str = "@SakuTtaa",
    samples: int = 0,
    res: str = "",
) -> int:
    env = _build_env(engine=engine, trim_start=trim_start)
    env["EP01_WATERMARK"] = watermark
    if not skip_pull:
        print(">>> [git] git pull --ff-only", flush=True)
        subprocess.run(["git", "-C", str(REPO_ROOT), "pull", "--ff-only"], check=True)

    # Import config AFTER git pull paths are resolved
    sys.path.insert(0, str(REPO_ROOT))
    from ep01_v2 import config

    # Stage-appropriate fast defaults (never modifies locked presets/cast_style_v1_locked.json!)
    eff_samples = int(samples) if int(samples or 0) > 0 else (12 if stage == "preview_mp4" else (16 if stage == "full" else 0))
    eff_res = res.strip() if res.strip() else ("720x1280" if stage in ("preview_mp4", "full") else "")

    # 1) Prepare textures, custom-PNG emotion states, audio & storyboard
    _run_py("ep01_v2.room_textures", [], env, "room_textures")
    _run_py("ep01_v2.faces_gen", [], env, "faces_gen")

    vo_wav = config.AUDIO_DIR / "vo_ep01.wav"
    preview_mix_wav = config.AUDIO_DIR / "audio_preview_mix.wav"
    if custom_vo:
        cv_path = Path(custom_vo)
        try:
            st = cv_path.stat()
            cv_fp = f"{cv_path.resolve()}|{st.st_size}|{int(st.st_mtime)}"
        except Exception:
            cv_fp = str(cv_path)
        fp_file = config.SEGS_DIR / "_custom_vo_id.txt"
        prev_fp = fp_file.read_text(encoding="utf-8").strip() if fp_file.is_file() else ""
        if not force_tts and prev_fp == cv_fp and vo_wav.is_file() and config.TIMINGS_PATH.is_file() and config.WORD_ACTION_PATH.is_file():
            print(f"[RESUME] Same --custom-vo ({cv_path.name}); keeping existing vo_ep01.wav + _DONE caches!", flush=True)
        else:
            tts_args = ["--custom-vo", str(custom_vo)]
            if no_bgm:
                tts_args.append("--no-bgm")
            _run_py("ep01_v2.tts_pipeline", tts_args, env, "tts_pipeline")
            # Clear stale _DONE segment caches ONLY when custom VO actually changed or --force-tts was passed
            cleared = 0
            if config.SEGS_DIR.is_dir():
                for dm in config.SEGS_DIR.glob("*/_DONE"):
                    dm.unlink(missing_ok=True)
                    cleared += 1
            config.SEGS_DIR.mkdir(parents=True, exist_ok=True)
            fp_file.write_text(cv_fp + "\n", encoding="utf-8")
            print(f"[CUSTOM_VO] New VO fingerprint saved; cleared {cleared} stale _DONE markers in {config.SEGS_DIR}", flush=True)
    elif not force_tts and vo_wav.is_file() and config.TIMINGS_PATH.is_file() and config.WORD_ACTION_PATH.is_file():
        print(f"[RESUME] Reusing existing {vo_wav.name} + timings.json (pass --force-tts to regenerate)", flush=True)
    else:
        _run_py("ep01_v2.tts_pipeline", ["--engine", env["TTS_ENGINE"]], env, "tts_pipeline")
    _run_py("ep01_v2.storyboard", [], env, "storyboard")

    tts_mode_used = "unknown"
    music_mode_used = ""
    if config.TIMINGS_PATH.is_file():
        import json

        try:
            tm = json.loads(config.TIMINGS_PATH.read_text(encoding="utf-8"))
            tts_mode_used = str(tm.get("mode", "unknown"))
            music_mode_used = str(tm.get("music_mode", ""))
            if tm.get("no_bgm"):
                no_bgm = True
        except Exception:
            pass

    audio_preview = vo_wav if (no_bgm or not preview_mix_wav.is_file()) else preview_mix_wav

    if stage == "contact_sheet":
        import json as _json

        sb_data = _json.loads(config.SHOTS_PATH.read_text(encoding="utf-8"))
        all_sh = sb_data.get("shots", [])
        picked: list[str] = []
        want_types = (
            "medium_hook",
            "pov_rope_basket",
            "pov_sticky_note",
            "pov_cake_hands",
            "pov_fridge",
            "pov_noodles",
            "macro_insert",
            "medium_door",
            "closeup_reveal",
            "closeup_hero",
            "closeup_girl",
            "ots_hero",
            "ots_girl",
            "emotional_peak_wide",
            "closeup_peak",
            "warm_dinner_wide",
            "outro_loop",
            "split_top_girl_alone",
            "split_bot_hero_eating",
        )
        seen_types: set[str] = set()
        for sh in all_sh:
            st = str(sh.get("shot_type", ""))
            if st in want_types and st not in seen_types:
                picked.append(sh["id"])
                seen_types.add(st)
        # Ensure first shot and split pair are always included
        if all_sh and all_sh[0]["id"] not in picked:
            picked.insert(0, all_sh[0]["id"])
        for sfx in ("S22_FB_TOP", "S22_FB_BOT"):
            if any(s["id"] == sfx for s in all_sh) and sfx not in picked:
                picked.append(sfx)
        picked = picked[:20]
        cs_dir = config.GATES_DIR / "storyboard_frames"
        cs_sheet = config.GATES_DIR / "contact_sheet.png"
        if force_storyboard and cs_dir.is_dir():
            for fp in cs_dir.glob("*.png"):
                fp.unlink(missing_ok=True)
        cs_samples = int(samples) if int(samples or 0) > 0 else 8
        cs_res = res.strip() if res.strip() else "360x640"
        print(f"[CONTACT_SHEET] Rendering {len(picked)} key shots at {cs_res} @ {cs_samples} samples: {','.join(picked)}", flush=True)
        facing_summary = _run_blender_gate("storyboard", env, only_segs=",".join(picked), samples=cs_samples, res=cs_res)
        _run_py(
            "ep01_v2.post_assemble",
            ["--sheet-dir", str(cs_dir), "--sheet-out", str(cs_sheet), "--sheet-cols", "4", "--sheet-thumb-w", "360"],
            env,
            "contact_sheet",
        )
        _maybe_display_colab(cs_sheet, audio_preview)
        print(facing_summary or "[FACING_CHECK: SKIPPED]", flush=True)
        print(f"[DONE:contact_sheet] sheet={cs_sheet} ({len(picked)} key shots)", flush=True)
        return 0

    if stage == "storyboard":
        sb_dir = config.GATES_DIR / "storyboard_frames"
        if force_storyboard and sb_dir.is_dir():
            removed = 0
            for fp in sb_dir.glob("*.png"):
                fp.unlink(missing_ok=True)
                removed += 1
            print(f"[FORCE_STORYBOARD] Cleared {removed} cached PNGs in {sb_dir}", flush=True)
        facing_summary = _run_blender_gate("storyboard", env, only_segs=only_segs, samples=eff_samples, res=eff_res)
        sb_sheet = config.GATES_DIR / "ep01_storyboard_sheet.png"
        _run_py(
            "ep01_v2.post_assemble",
            ["--sheet-dir", str(sb_dir), "--sheet-out", str(sb_sheet)],
            env,
            "sheet",
        )
        _maybe_display_colab(sb_sheet, audio_preview)
        print(f"[TTS_ENGINE_USED] mode={tts_mode_used} | music={music_mode_used}", flush=True)
        print(facing_summary or "[FACING_CHECK: SKIPPED] (cached frames reused)", flush=True)
        print(f"[DONE:storyboard] sheet={sb_sheet} | audio={audio_preview}", flush=True)
        return 0

    if stage == "hero3":
        h3_dir = config.GATES_DIR / "hero3_frames"
        h3_sheet = config.GATES_DIR / "ep01_hero3_sheet.png"
        facing_summary = _run_blender_gate("hero3", env, samples=eff_samples, res=eff_res)
        _run_py(
            "ep01_v2.post_assemble",
            [
                "--sheet-dir", str(h3_dir),
                "--sheet-out", str(h3_sheet),
                "--sheet-cols", "3",
                "--sheet-thumb-w", "540",
                "--exclude-split-parts",
            ],
            env,
            "hero3_sheet",
        )
        _maybe_display_colab(h3_sheet, audio_preview)
        print(f"[TTS_ENGINE_USED] mode={tts_mode_used} | music={music_mode_used}", flush=True)
        print(facing_summary or "[FACING_CHECK: SKIPPED]", flush=True)
        print(f"[DONE:hero3] sheet={h3_sheet} | audio={audio_preview}", flush=True)
        return 0

    if stage == "preview_mp4":
        import json as _json

        sb_data = _json.loads(config.SHOTS_PATH.read_text(encoding="utf-8"))
        prev_ids = [
            s["id"]
            for s in sb_data.get("shots", [])
            if not s.get("is_flashback") and float(s.get("start", 0.0)) < 10.0
        ]
        prev_segs = ",".join(prev_ids)
        print(f"[PREVIEW_MP4] Rendering first ~10s ({len(prev_ids)} cuts) res={eff_res} samples={eff_samples}: {prev_segs}", flush=True)
        _run_blender_gate("4", env, only_segs=prev_segs, samples=eff_samples, res=eff_res)
        pa_args = ["--preview-mp4", "--watermark", watermark] + (["--no-bgm"] if no_bgm else [])
        _run_py("ep01_v2.post_assemble", pa_args, env, "preview_mp4")
        out_prev = config.GATES_DIR / "ep01_preview_10s.mp4"
        print(f"[TTS_ENGINE_USED] mode={tts_mode_used} | music={music_mode_used}", flush=True)
        print(f"[DONE:preview_mp4] mp4={out_prev} (segments cached in {config.SEGS_DIR} for Gate 4 resume)", flush=True)
        return 0

    if stage == "full":
        print(f"[FULL] Rendering res={eff_res} samples={eff_samples} (resuming completed shots on Drive)", flush=True)
        _run_blender_gate("4", env, only_segs=only_segs, samples=eff_samples, res=eff_res)
        pa_args = ["--watermark", watermark] + (["--no-bgm"] if no_bgm else [])
        _run_py("ep01_v2.post_assemble", pa_args, env, "post_assemble")
        print(f"[TTS_ENGINE_USED] mode={tts_mode_used} | music={music_mode_used}", flush=True)
        print(f"[DONE:full] final={config.FINAL_MP4}", flush=True)
        return 0

    raise ValueError(f"Unknown stage: {stage}")


def main() -> int:
    ap = argparse.ArgumentParser(description="One-button EP01 Colab runner")
    ap.add_argument("--stage", choices=["contact_sheet", "storyboard", "hero3", "preview_mp4", "full"], default="storyboard")
    ap.add_argument("--engine", choices=["f5", "edge"], default="f5")
    ap.add_argument("--sassy-trim", default="0.5")
    ap.add_argument("--skip-pull", action="store_true")
    ap.add_argument("--only-segs", default="")
    ap.add_argument("--force-tts", action="store_true")
    ap.add_argument("--force-storyboard", action="store_true")
    ap.add_argument("--custom-vo", default="", help="Path to user-provided full VO (.wav/.mp3/.m4a)")
    ap.add_argument("--no-bgm", action="store_true", help="Skip BGM mixing (music already embedded in custom VO)")
    ap.add_argument("--watermark", default="@SakuTtaa", help="Watermark text (default: @SakuTtaa)")
    ap.add_argument("--samples", type=int, default=0, help="EEVEE samples override (default: 12 preview_mp4, 16 full)")
    ap.add_argument("--res", default="", help="Render resolution WxH override (default: 720x1280 for preview_mp4/full)")
    args = ap.parse_args()
    return run_stage(
        stage=args.stage,
        engine=args.engine,
        trim_start=args.sassy_trim,
        skip_pull=args.skip_pull,
        only_segs=args.only_segs,
        force_tts=args.force_tts,
        force_storyboard=args.force_storyboard,
        custom_vo=args.custom_vo,
        no_bgm=args.no_bgm,
        watermark=args.watermark,
        samples=args.samples,
        res=args.res,
    )


if __name__ == "__main__":
    raise SystemExit(main())
