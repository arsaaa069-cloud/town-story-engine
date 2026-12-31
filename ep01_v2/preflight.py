"""Gate 0: Recursive pre-flight asset discovery (no flat hardcoded paths)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ep01_v2 import config


def _index_files_ci(root: Path) -> dict[str, list[Path]]:
    """Build a case-insensitive filename -> paths index via Path.rglob."""
    index: dict[str, list[Path]] = {}
    if not root.exists():
        return index
    for p in root.rglob("*"):
        if p.is_file():
            key = p.name.lower()
            index.setdefault(key, []).append(p)
    # Deterministic ordering: shorter path / alphabetical first
    for paths in index.values():
        paths.sort(key=lambda item: (len(str(item)), str(item)))
    return index


def find_asset_recursive(root: Path, filename: str, index: dict[str, list[Path]] | None = None) -> Path | None:
    """Recursively locate an asset file inside root (case-insensitive fallback)."""
    if index is not None:
        hits = index.get(filename.lower(), [])
        return hits[0] if hits else None
    exact = sorted(root.rglob(filename), key=lambda item: (len(str(item)), str(item)))
    if exact:
        return exact[0]
    target = filename.lower()
    ci = sorted(
        (p for p in root.rglob("*") if p.is_file() and p.name.lower() == target),
        key=lambda item: (len(str(item)), str(item)),
    )
    return ci[0] if ci else None


def find_audio_ref_recursive(root: Path, filename: str, index: dict[str, list[Path]] | None = None) -> Path | None:
    """Match an audio reference accepting .wav, .mp3, and .m4a extensions."""
    stem = Path(filename).stem
    for ext in (Path(filename).suffix, ".wav", ".mp3", ".m4a"):
        if not ext:
            continue
        hit = find_asset_recursive(root, f"{stem}{ext}", index=index)
        if hit is not None:
            return hit
    return None


def find_girl_ref_any(root: Path, index: dict[str, list[Path]] | None = None) -> Path | None:
    """Fallback finder for any single Ref_GIRL* / voice_girl* (.wav/.mp3/.m4a) reference file."""
    idx = index if index is not None else _index_files_ci(root)
    matches: list[Path] = []
    for k, paths in idx.items():
        if (k.startswith("ref_girl") or k.startswith("voice_girl")) and k.endswith((".wav", ".mp3", ".m4a")):
            matches.extend(paths)
    matches.sort(key=lambda item: (len(str(item)), str(item)))
    return matches[0] if matches else None


def inspect_glb_landmarks(glb_path: Path) -> list[str]:
    """Read GLB JSON chunk (pure Python, zero Blender) to list key landmark node/mesh names."""
    import struct

    keywords = ("window", "desk", "table", "fridge", "refrigerator", "icebox", "door", "counter", "bed", "chair", "wall", "floor")
    try:
        data = glb_path.read_bytes()
        if len(data) < 20 or data[:4] != b"glTF":
            return []
        chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
        if chunk_type != 0x4E4F534A:  # JSON
            return []
        gltf = json.loads(data[20:20 + chunk_len].decode("utf-8", errors="ignore"))
        names = [str(n.get("name", "")) for n in (gltf.get("nodes") or []) + (gltf.get("meshes") or []) if n.get("name")]
        hits = []
        seen = set()
        for nm in names:
            low = nm.lower()
            if any(k in low for k in keywords) and nm not in seen:
                hits.append(nm)
                seen.add(nm)
        return hits[:16]
    except Exception:
        return []


def run_preflight(
    asset_root: Path | None = None,
    out_manifest: Path | None = None,
    script_path: Path | None = None,
) -> dict[str, Any]:
    root = Path(asset_root or config.ASSET_ROOT)
    manifest_path = Path(out_manifest or config.MANIFEST_PATH)
    s_path = Path(script_path or config.SCRIPT_PATH)

    index = _index_files_ci(root)
    assets_report: dict[str, dict[str, Any]] = {}
    missing_required: list[str] = []
    fallbacks_active: list[str] = []
    location_landmarks: dict[str, list[str]] = {}

    print("=" * 74)
    print(f"EP01 PRE-FLIGHT ASSET CHECK | ASSET_ROOT = {root}")
    print("=" * 74)
    print(f"Root exists: {root.exists()} | Indexed files: {sum(len(v) for v in index.values())}")
    print("-" * 74)
    print(f"{'KEY':<17} {'KIND':<10} {'FILE':<24} {'STATUS':<10} {'DETAILS'}")
    print("-" * 74)

    for key, spec in config.REQUIRED_ASSETS.items():
        fname = spec["filename"]
        found = find_asset_recursive(root, fname, index=index)
        if found is not None:
            size_mb = found.stat().st_size / (1024 * 1024)
            status = "FOUND"
            detail = f"{found.relative_to(root)} ({size_mb:.2f} MB)"
            path_str = str(found)
            if spec["category"] == "location":
                lms = inspect_glb_landmarks(found)
                location_landmarks[key] = lms
        else:
            status = "MISSING"
            detail = "REQUIRED — upload to ASSET_ROOT"
            path_str = ""
            missing_required.append(f"{key} ({fname})")
        assets_report[key] = {
            "filename": fname,
            "category": spec["category"],
            "required": True,
            "found": found is not None,
            "path": path_str,
            "fallback": None,
        }
        print(f"{key:<17} {spec['category']:<10} {fname:<24} {status:<10} {detail}")

    any_girl_ref = find_girl_ref_any(root, index=index)
    for key, spec in config.OPTIONAL_ASSETS.items():
        fname = spec["filename"]
        if spec["category"] == "audio_ref":
            found = find_audio_ref_recursive(root, fname, index=index)
            if found is None and key in ("voice_girl_sassy", "voice_girl_soft") and any_girl_ref is not None:
                found = any_girl_ref
        else:
            found = find_asset_recursive(root, fname, index=index)
        if found is not None:
            size_mb = found.stat().st_size / (1024 * 1024)
            status = "FOUND"
            detail = f"{found.relative_to(root)} ({size_mb:.2f} MB)"
            path_str = str(found)
            fb = None
        else:
            status = "FALLBACK"
            fb = spec["fallback"]
            detail = f"using {fb}"
            path_str = ""
            fallbacks_active.append(f"{key} -> {fb}")
        assets_report[key] = {
            "filename": fname,
            "category": spec["category"],
            "required": False,
            "found": found is not None,
            "path": path_str,
            "fallback": fb,
        }
        print(f"{key:<17} {spec['category']:<10} {fname:<24} {status:<10} {detail}")

    if location_landmarks:
        print("-" * 74)
        print("GLB LANDMARK NODES (exact world bboxes will print in Gate 1/2):")
        for lk, lms in location_landmarks.items():
            print(f"  {lk}: {lms if lms else '(no keyword matches — full mesh list in Gate 1)'}")

    script_lines = 0
    if s_path.is_file():
        script_lines = sum(
            1 for ln in s_path.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("[")
        )
    print("-" * 74)
    print(f"Script: {s_path} | exists={s_path.is_file()} | lines={script_lines}")
    print(f"Font:   {config.FONT_PATH} | exists={config.FONT_PATH.is_file()}")
    print(f"Missing required: {len(missing_required)} | Fallbacks active: {len(fallbacks_active)}")
    if missing_required:
        print("MISSING:", ", ".join(missing_required))
    if fallbacks_active:
        print("FALLBACKS:", ", ".join(fallbacks_active))
    print("=" * 74)

    manifest: dict[str, Any] = {
        "episode": "ep01_food_on_a_rope",
        "blender_engine": config.BLENDER_ENGINE,
        "resolution": [config.RES_X, config.RES_Y],
        "fps": config.FPS,
        "samples": config.SAMPLES,
        "asset_root": str(root),
        "asset_root_exists": root.exists(),
        "assets": assets_report,
        "missing_required": missing_required,
        "fallbacks_active": fallbacks_active,
        "procedural_props": [
            "rope",
            "plastic_basket",
            "rain_particles",
            "dust_particles",
            "digital_clock",
            "wall_frames",
            "paper_grocery_bag",
            "instant_noodle_pack_stack",
            "sticky_notes",
            "fridge_drawings",
            "tear_droplets",
            "procedural_cake_box_with_ribbon (fallback if cake-opt.glb missing)",
        ],
        "location_landmarks": location_landmarks,
        "script_path": str(s_path),
        "script_lines": script_lines,
        "ok": len(missing_required) == 0 and s_path.is_file(),
    }

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SAVED] {manifest_path}")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description="EP01 Gate 0 recursive pre-flight asset check")
    ap.add_argument("--asset-root", default=str(config.ASSET_ROOT))
    ap.add_argument("--out", default=str(config.MANIFEST_PATH))
    ap.add_argument("--script", default=str(config.SCRIPT_PATH))
    ap.add_argument("--strict", action="store_true", help="Exit 1 if required assets are missing")
    args = ap.parse_args()

    manifest = run_preflight(Path(args.asset_root), Path(args.out), Path(args.script))
    if args.strict and not manifest["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
