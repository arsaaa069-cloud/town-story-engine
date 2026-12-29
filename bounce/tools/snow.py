"""3-layer continuous parallax snowfall overlay (post-processing, no Blender re-render needed).

    python bounce/tools/snow.py <frames_dir> [--fps 24] [--intensity 1.0]

Draws directly onto rendered PNG frames using each frame's absolute index, so snowflakes stay
perfectly continuous across segment cuts. Designed for vertical Shorts (readable on a phone screen).
Layers:
  - far:  many small crisp flakes drifting slowly
  - mid:  medium flakes with gentle horizontal sway
  - near: fewer large soft-blurred flakes drifting faster for depth
"""
import argparse
import glob
import math
import os
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

# Set classification for automatic per-segment snow intensity in story_render.py
INDOOR_SETS = {
    "bedroom", "school_hall", "school_hall_night", "cafeteria",
    "dining_room", "doctor_office", "map_room",
    "maze_hall", "maze_deadend", "maze_exit",
}
SUBTLE_DUST_SETS = {"baseplate_night", "ny_prison"}


def intensity_for_set(set_name, mode="auto"):
    """Return snow intensity multiplier (0.0 = off, 0.22 = faint ice dust, 1.0 = full snowfall)."""
    if mode == "off":
        return 0.0
    if mode == "on":
        return 1.0
    # auto mode
    if set_name in INDOOR_SETS:
        return 0.0
    if set_name in SUBTLE_DUST_SETS:
        return 0.22
    return 1.0


def _build_layers(seed=2026):
    """Deterministic flake tables normalized to [0..1] screen coords."""
    rng = np.random.default_rng(seed)
    # (count, radius_frac_of_w, speed_y_per_sec, wind_x_per_sec, sway_amp, sway_freq, alpha, blur_px)
    specs = [
        (135, 0.0028, 0.14, 0.035, 0.012, 0.65, 0.58, 0),    # far crisp
        (68,  0.0052, 0.25, 0.060, 0.020, 0.90, 0.72, 1),    # mid
        (24,  0.0105, 0.42, 0.095, 0.030, 1.15, 0.52, 5),    # near soft bokeh
    ]
    layers = []
    for count, r_frac, vy, vx, amp, freq, alpha, blur in specs:
        layers.append(dict(
            x0=rng.random(count).astype(np.float32),
            y0=rng.random(count).astype(np.float32),
            phase=rng.uniform(0, 2 * math.pi, count).astype(np.float32),
            size_k=rng.uniform(0.75, 1.35, count).astype(np.float32),
            speed_k=rng.uniform(0.82, 1.22, count).astype(np.float32),
            r_frac=r_frac, vy=vy, vx=vx, amp=amp, freq=freq, alpha=alpha, blur=blur,
        ))
    return layers


_DEFAULT_LAYERS = _build_layers()


def apply_snow_to_image(im_bgr, t_sec, intensity=1.0, layers=_DEFAULT_LAYERS):
    """Composite 3-layer parallax snow onto a uint8 BGR image."""
    if intensity <= 0.01:
        return im_bgr
    h, w = im_bgr.shape[:2]
    out = im_bgr.astype(np.float32)
    # Use a single white alpha mask per layer (fast even at 1080x1920)
    for li, ly in enumerate(layers):
        # In faint dust mode keep only half the far/mid flakes and soften opacity
        n_total = len(ly["x0"])
        if intensity < 0.5:
            if li == 2:
                continue
            n_use = max(1, int(n_total * 0.45))
            alpha_scale = intensity * 1.45
        else:
            n_use = n_total
            alpha_scale = intensity
        mask = np.zeros((h, w), dtype=np.float32)
        base_r = max(1.0, ly["r_frac"] * w)
        for i in range(n_use):
            sk = float(ly["speed_k"][i])
            sway = ly["amp"] * math.sin(ly["freq"] * t_sec + float(ly["phase"][i]))
            xf = (float(ly["x0"][i]) + ly["vx"] * sk * t_sec + sway) % 1.0
            yf = (float(ly["y0"][i]) + ly["vy"] * sk * t_sec) % 1.0
            px = int(xf * w)
            py = int(yf * h)
            rad = max(1, int(round(base_r * float(ly["size_k"][i]))))
            cv2.circle(mask, (px, py), rad, 1.0, -1, lineType=cv2.LINE_AA)
        if ly["blur"] > 0:
            k = max(3, int(round(ly["blur"] * (w / 540.0))) | 1)
            mask = cv2.GaussianBlur(mask, (k, k), 0)
        a = np.clip(mask * ly["alpha"] * alpha_scale, 0.0, 0.92)[..., None]
        # Slightly cool white snow color (BGR)
        snow_col = np.array([255.0, 248.0, 240.0], dtype=np.float32)
        out = out * (1.0 - a) + snow_col * a
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def _one(job):
    path, frame_idx, fps, intensity = job
    if intensity <= 0.01:
        return
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if im is None:
        return
    res = apply_snow_to_image(im, frame_idx / float(fps), intensity=intensity)
    cv2.imwrite(path, res)


def apply_snow_dir(fdir, fps=24, frame_intensities=None, default_intensity=1.0, jobs=None):
    """Apply continuous snowfall in-place to all numbered PNGs in fdir."""
    files = sorted(glob.glob(os.path.join(fdir, "*.png")))
    work = []
    for f in files:
        stem = os.path.splitext(os.path.basename(f))[0]
        idx = (int(stem) - 1) if stem.isdigit() else 0
        inten = frame_intensities.get(idx, default_intensity) if frame_intensities is not None else default_intensity
        if inten > 0.01:
            work.append((f, idx, fps, inten))
    if not work:
        return 0
    with ThreadPoolExecutor(jobs or max(1, (os.cpu_count() or 2) - 1)) as ex:
        list(ex.map(_one, work))
    return len(work)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fdir")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--intensity", type=float, default=1.0)
    ap.add_argument("--jobs", type=int, default=None)
    a = ap.parse_args()
    n = apply_snow_dir(a.fdir, fps=a.fps, default_intensity=a.intensity, jobs=a.jobs)
    print(f"snow applied to {n} frames in {a.fdir}")
