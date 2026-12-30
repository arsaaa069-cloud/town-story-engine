"""Blender side of the bounce engine: renders a baked scene (JSON from core/anim.py Scene.bake) to PNG frames or MP4.

    blender -b --python bounce/render/blender_render.py -- <bake.json> <outdir_or_mp4>
            [--res 1080x1920] [--samples 24] [--frames a-b] [--blur 0.0] [--dof 0]
            [--quality auto|preview|final] [--look day|night|interior]
            [--format png|mp4] [--fast-eevee]

Cinematic Purple-Hat upgrades (enabled by default for ny_* sets or CINEMATIC=1):
  - AgX + "AgX - High Contrast" color management (strictly full-color!)
  - Compositor: Glare (Fog Glow) + saturation boost + subtle soft Vignette
  - Dynamic mandatory Hero Rim Light positioned behind the hero on every frame
  - Articulated 3D facial rigs on every actor (blinking every 2-4s, gaze/pupil tracking,
    animated eyebrows & emotions, amplitude-driven lip-sync from audio/vo.wav)
  - Living procedural body animation (breathing, sway, arm/head micro-motion, cold shiver in prison)
  - Subtle live handheld camera shake + auto Depth of Field
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BOUNCE = os.path.dirname(HERE)
ROOT = os.path.dirname(BOUNCE)
sys.path.insert(0, os.path.join(ROOT, "blender"))
sys.path.insert(0, HERE)
import char_kit  # noqa: E402
import rbx_import  # noqa: E402
import sets as bsets  # noqa: E402  (bounce/render/sets.py)

argv = sys.argv[sys.argv.index("--") + 1:]
BATCH_MODE = (len(argv) >= 2 and argv[0] == "--batch")
if BATCH_MODE:
    BATCH_MANIFEST = json.load(open(os.path.abspath(argv[1]), encoding="utf-8"))
    BATCH_SEGMENTS = list(BATCH_MANIFEST["segments"])
    if not BATCH_SEGMENTS:
        raise ValueError("Empty batch manifest segments")
    bake_path = os.path.abspath(BATCH_SEGMENTS[0]["bake_path"])
    outdir = os.path.dirname(os.path.abspath(BATCH_SEGMENTS[0]["out_mp4"]))
else:
    BATCH_MANIFEST = None
    BATCH_SEGMENTS = None
    bake_path, outdir = os.path.abspath(argv[0]), os.path.abspath(argv[1])


def opt(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


RES = [int(v) for v in opt("--res", "540x960").split("x")]
SAMPLES = int(opt("--samples", 16))
BLUR = float(opt("--blur", 0.5))
DOF = float(opt("--dof", 0))          # 0 = auto from the look, >0 fixed f-stop, <0 off
FR = opt("--frames", None)
START_FRAME = int(opt("--start-frame", 0))
END_FRAME = int(opt("--end-frame", 0))
SKIP_EXISTING = ("--skip-existing" in argv) or (os.environ.get("SKIP_EXISTING_FRAMES", "0").strip().lower() in ("1", "true", "yes", "on"))
OUT_FORMAT = opt("--format", "mp4" if (BATCH_MODE or outdir.lower().endswith(".mp4")) else "png").lower()
CINEMATIC_EEVEE = ("--cinematic-eevee" in argv) or (os.environ.get("CINEMATIC_EEVEE", "0").strip().lower() in ("1", "true", "yes", "on"))
SAFE_EEVEE = ("--safe-eevee" in argv) or (os.environ.get("SAFE_EEVEE", "0").strip().lower() in ("1", "true", "yes", "on"))
ENGINE_OVERRIDE = opt("--engine", os.environ.get("BLENDER_ENGINE", "")).strip().upper()
CYCLES_DEVICE = opt("--cycles-device", os.environ.get("CYCLES_DEVICE", "AUTO")).strip().upper()
FAST_EEVEE = (("--fast-eevee" in argv) or (os.environ.get("FAST_EEVEE", "0") == "1")) and (not CINEMATIC_EEVEE)
QUALITY = opt("--quality", "auto")
if QUALITY == "auto":
    QUALITY = "final" if (RES[0] >= 1080 or SAMPLES >= 32) else "preview"
FACES = os.path.join(ROOT, "assets", "generated", "faces")
ANIME_FACES = os.path.join(ROOT, "assets", "anime_faces")

data = json.load(open(bake_path, encoding="utf-8"))
frames = data["frames"]
JOINT_ORDER = data.get("joint_order", {})
SET_NAME = (BATCH_MANIFEST.get("set") if BATCH_MODE else None) or data.get("set", "baseplate")
_LOOK_ARG = (BATCH_MANIFEST.get("look") if (BATCH_MODE and BATCH_MANIFEST.get("look") is not None) else (opt("--look", None) or data.get("look")))
LOOK = bsets.look_for(SET_NAME, _LOOK_ARG)
IS_NY_SET = str(SET_NAME).startswith("ny_")
IS_YU_SET = str(SET_NAME).startswith("yu_")
IS_EP02_SET = str(SET_NAME).startswith("ep02_") or bool(data.get("ep02"))
IS_SR_SET = str(SET_NAME).startswith("sr_") or str(SET_NAME) == "env_winter_bus_stop" or IS_EP02_SET
if IS_EP02_SET:
    os.environ["EP02_MODE"] = "1"
IS_CINE_SET = IS_NY_SET or IS_YU_SET or IS_SR_SET
CINEMATIC = IS_NY_SET or IS_YU_SET or IS_SR_SET or CINEMATIC_EEVEE or (os.environ.get("CINEMATIC", "0").strip().lower() in ("1", "true", "yes", "on"))
FACE_3D = False if IS_YU_SET else (IS_NY_SET or (os.environ.get("FACE_3D", "0").strip().lower() in ("1", "true", "yes", "on")))
if IS_SR_SET:
    FACE_3D = False
SR_FACE_SOURCE = str((BATCH_MANIFEST.get("face_source") if BATCH_MODE else None) or data.get("face_source") or os.environ.get("FACE_SOURCE", "svg")).strip().lower()
LIVING_ANIM = IS_CINE_SET or (os.environ.get("LIVING_ANIM", "0").strip().lower() in ("1", "true", "yes", "on"))
if IS_SR_SET and not ENGINE_OVERRIDE:
    ENGINE_OVERRIDE = "CYCLES"
if BATCH_MODE:
    ALL_ACTORS = {}
    for _a, _av in (BATCH_MANIFEST.get("actors") or {}).items():
        ALL_ACTORS[_a] = _av
    for _seg in BATCH_SEGMENTS:
        _sd = json.load(open(os.path.abspath(_seg["bake_path"]), encoding="utf-8"))
        for _a, _av in (_sd.get("actors") or {}).items():
            ALL_ACTORS.setdefault(_a, _av)
else:
    ALL_ACTORS = dict(data["actors"])
HERO_NAME = "hero" if "hero" in ALL_ACTORS else (next(iter(ALL_ACTORS), None))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
if ENGINE_OVERRIDE == "CYCLES":
    scene.render.engine = "CYCLES"
    scene.render.use_motion_blur = False
    scene.render.use_persistent_data = True
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    for _c_attr, _c_val in (
        ("use_adaptive_sampling", True),
        ("adaptive_threshold", 0.045),
        ("adaptive_min_samples", 4),
        ("sample_clamp_indirect", 6.0),
        ("caustics_reflective", False),
        ("caustics_refractive", False),
        ("max_bounces", 6),
        ("diffuse_bounces", 2),
        ("glossy_bounces", 2),
        ("transmission_bounces", 4),
        ("transparent_max_bounces", 8),
        ("denoising_input_passes", "RGB_ALBEDO_NORMAL"),
    ):
        try:
            setattr(scene.cycles, _c_attr, _c_val)
        except Exception:
            pass
    has_gpu = False
    chosen_backend = "CPU"
    chosen_denoiser = "OPENIMAGEDENOISE"
    chosen_devs = []
    if CYCLES_DEVICE in ("AUTO", "OPTIX", "CUDA"):
        try:
            cprefs = bpy.context.preferences.addons["cycles"].preferences
            pref_order = ("OPTIX", "CUDA") if CYCLES_DEVICE in ("AUTO", "OPTIX") else ("CUDA",)
            for _backend in pref_order:
                try:
                    cprefs.compute_device_type = _backend
                    cprefs.get_devices()
                    _devs = [d for d in cprefs.devices if d.type in ("CUDA", "OPTIX")]
                    if _devs:
                        for _d in cprefs.devices:
                            _d.use = (_d.type == _backend) or (_backend == "OPTIX" and _d.type == "OPTIX")
                        if not any(d.use for d in _devs):
                            for _d in _devs:
                                _d.use = True
                        has_gpu = True
                        chosen_backend = _backend
                        chosen_devs = [d.name for d in _devs if d.use]
                        break
                except Exception:
                    continue
        except Exception:
            has_gpu = False
    scene.cycles.device = "GPU" if has_gpu else "CPU"
    # Try OptiX denoiser when on OPTIX backend; auto-fallback to OIDN if unavailable
    if has_gpu and chosen_backend == "OPTIX":
        try:
            scene.cycles.denoiser = "OPTIX"
            chosen_denoiser = "OPTIX"
        except Exception:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            chosen_denoiser = "OPENIMAGEDENOISE"
    else:
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
        chosen_denoiser = "OPENIMAGEDENOISE"
    print(f"CYCLES_DEVICE={scene.cycles.device} backend={chosen_backend} denoiser={chosen_denoiser} gpus={chosen_devs}", flush=True)
else:
    for _ee_eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):  # strictly EEVEE Next / EEVEE
        try:
            scene.render.engine = _ee_eng
            break
        except Exception:
            continue
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.render.fps = data["fps"]
scene.frame_start, scene.frame_end = 1, len(frames)
if FR and not BATCH_MODE:
    a, b = FR.split("-")
    scene.frame_start, scene.frame_end = int(a), int(b)
try:
    scene.render.use_persistent_data = True
except Exception:
    pass
ee = scene.eevee
ee.taa_render_samples = SAMPLES
final = (QUALITY == "final") and (not FAST_EEVEE) and (not SAFE_EEVEE)
FORCE_RT = os.environ.get("FORCE_RT", "0").strip().lower() in ("1", "true", "yes", "on")
DISABLE_RT = SAFE_EEVEE or (os.environ.get("DISABLE_RAYTRACING", "0").strip().lower() in ("1", "true", "yes", "on"))
FORCE_GI = os.environ.get("FORCE_GI", "0").strip().lower() in ("1", "true", "yes", "on")
if SAFE_EEVEE:
    ee_cfg = (
        ("use_shadows", True),
        ("shadow_ray_count", 1),
        ("shadow_step_count", 4),
        ("shadow_resolution_scale", 0.5),
        ("shadow_pool_size", "128"),
        ("use_raytracing", False),
        ("use_fast_gi", False),
        ("gi_diffuse_bounces", 1),
        ("volumetric_tile_size", "16"),
        ("volumetric_samples", 4),
        ("use_volumetric_shadows", False),
        ("bokeh_max_size", 16.0),
    )
elif CINEMATIC_EEVEE:
    _want_rt = (not DISABLE_RT) and (FORCE_RT or (SET_NAME not in ("ny_prison", "ny_abyss")))
    ee_cfg = (
        ("use_shadows", True),
        ("shadow_ray_count", 1),
        ("shadow_step_count", 4),
        ("shadow_resolution_scale", 0.5),
        ("shadow_pool_size", "128"),
        ("use_raytracing", _want_rt),
        ("ray_tracing_method", "SCREEN"),
        ("use_fast_gi", FORCE_GI or IS_YU_SET),
        ("fast_gi_method", "AMBIENT_OCCLUSION_ONLY"),
        ("fast_gi_resolution", "4"),
        ("fast_gi_ray_count", 1),
        ("fast_gi_step_count", 4),
        ("fast_gi_distance", 3.5),
        ("fast_gi_quality", 0.25),
        ("gi_diffuse_bounces", 1),
        ("gi_cubemap_resolution", "128"),
        ("gi_visibility_resolution", "16"),
        ("volumetric_tile_size", "16"),
        ("volumetric_samples", 8),
        ("use_volumetric_shadows", False),
        ("volumetric_start", 0.2),
        ("volumetric_end", 48.0),
        ("bokeh_max_size", 28.0),
    )
elif FAST_EEVEE:
    ee_cfg = (
        ("use_shadows", True),
        ("use_raytracing", False),
        ("shadow_ray_count", 1),
        ("shadow_step_count", 4),
        ("shadow_pool_size", "128"),
        ("use_fast_gi", False),
        ("use_volumetric_shadows", False),
        ("shadow_resolution_scale", 0.5),
        ("bokeh_max_size", 24.0),
        ("gi_diffuse_bounces", 1),
        ("gi_cubemap_resolution", "128"),
        ("gi_visibility_resolution", "16"),
        ("volumetric_tile_size", "16"),
        ("volumetric_samples", 8),
    )
else:
    ee_cfg = (
        ("use_shadows", True),
        ("use_raytracing", (not DISABLE_RT) and final),
        ("shadow_ray_count", 3 if final else 1),
        ("shadow_step_count", 12 if final else 6),
        ("use_fast_gi", True),
        ("fast_gi_distance", 6.0),
        ("shadow_resolution_scale", 1.0 if final else 0.5),
        ("bokeh_max_size", 40.0),
        ("gi_diffuse_bounces", 2),
        ("volumetric_tile_size", "4"),
        ("volumetric_samples", 32),
    )
for attr, val in ee_cfg:
    try:
        setattr(ee, attr, val)
    except Exception:
        pass
if CINEMATIC_EEVEE and (not DISABLE_RT) and (not SAFE_EEVEE):
    try:
        rto = ee.ray_tracing_options
        rto.resolution_scale = "4"
        rto.trace_max_roughness = 0.48
        rto.screen_trace_quality = 0.15
        rto.use_backface_hit = False
        rto.use_denoise = True
        rto.denoise_spatial = True
        # Disable temporal RT denoiser in headless EGL to avoid EGL_BAD_ALLOC on T4
        rto.denoise_temporal = False
        rto.denoise_bilateral = False
    except Exception:
        pass
elif (not FAST_EEVEE) and (not DISABLE_RT) and (not SAFE_EEVEE):
    try:
        ee.ray_tracing_options.resolution_scale = "2"
    except Exception:
        pass

# Color management: AgX (with safe Filmic fallback) for CINEMATIC, Standard for legacy clips
if CINEMATIC:
    _vt_ok = False
    for _vt in ("AgX", "Filmic", "Standard"):
        try:
            scene.view_settings.view_transform = _vt
            _vt_ok = True
            break
        except Exception:
            continue
    if _vt_ok and scene.view_settings.view_transform == "AgX":
        _looks = ("AgX - Medium High Contrast", "AgX - High Contrast", "AgX - Punchy", "None") if (IS_YU_SET or IS_SR_SET) else ("AgX - High Contrast", "AgX - Medium High Contrast", "AgX - Punchy", "None")
    elif _vt_ok and scene.view_settings.view_transform == "Filmic":
        _looks = ("Filmic - Medium High Contrast", "Filmic - High Contrast", "None")
    else:
        _looks = ("None",)
    for _lk in _looks:
        try:
            scene.view_settings.look = _lk
            break
        except Exception:
            continue
    scene.view_settings.exposure = float(LOOK.get("agx_exposure", 0.0 if (IS_YU_SET or IS_SR_SET) else 0.38))
else:
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

scene.render.use_motion_blur = (BLUR > 0) and (not SAFE_EEVEE)
if scene.render.use_motion_blur:
    scene.render.motion_blur_shutter = BLUR
    try:
        ee.motion_blur_steps = 2
    except Exception:
        pass

if OUT_FORMAT == "mp4":
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "REALTIME"
    scene.render.ffmpeg.gopsize = 24
    scene.render.ffmpeg.audio_codec = "NONE"
else:
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.compression = 0
try:
    bpy.context.preferences.system.anisotropic_filter = "FILTER_16"
except Exception:
    pass
scene.render.film_transparent = False

# ------------------------------------------------------------------ camera
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.sensor_fit = "VERTICAL"
cam.data.sensor_height = 24.0
cam.data.clip_start = 0.1
cam.data.clip_end = 5000
cam.rotation_mode = "QUATERNION"

# ------------------------------------------------------------------ set
SET = bsets.build(SET_NAME, scene, LOOK)
for p in data.get("props", []):
    bsets.prop(p, data["fps"])
bsets.finish(LOOK)

# Remove outdoor SUN lights inside strictly enclosed caves/shafts so zero daylight/moonlight leaks through walls
if SET_NAME in ("ny_prison", "ny_abyss"):
    for ob in list(bpy.data.objects):
        if ob.type == "LIGHT" and ob.data.type == "SUN":
            bpy.data.objects.remove(ob, do_unlink=True)
elif LOOK.get("name") == "night" or LOOK.get("night"):
    def _night_sun(name, energy, elev_deg, az_deg, color):
        ld = bpy.data.lights.new(name, type="SUN")
        ld.energy = energy
        ld.color = rbx_import.lin(tuple(int(color.lstrip("#")[j:j + 2], 16) / 255.0 for j in (0, 2, 4)))
        ld.angle = math.radians(18.0)
        try:
            ld.use_shadow = False
        except Exception:
            pass
        ob = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(ob)
        el = math.radians(elev_deg)
        az = math.radians(az_deg)
        src = Vector((math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)))
        ob.rotation_euler = (-src).to_track_quat("-Z", "Y").to_euler()
        return ob

    _night_sun("night_fill_front", 0.50 if CINEMATIC else 0.45, 22.0, 16.0, "#a0bcff")
    _night_sun("night_rim_back", 0.95 if CINEMATIC else 0.85, 32.0, 155.0, "#8ecaff")

# Mandatory dynamic Hero Rim Light (tracks behind hero opposite camera on every single frame!)
HERO_RIM = None
if CINEMATIC and HERO_NAME is not None:
    _rld = bpy.data.lights.new("hero_rim_light", type="POINT")
    _is_yu_act2 = IS_YU_SET and (LOOK.get("name") == "overcast" or SET_NAME == "yu_memorial" or LOOK.get("night"))
    _rld.energy = (180.0 if IS_SR_SET else (440.0 if IS_YU_SET else (380.0 if SET_NAME != "ny_prison" else 420.0)))
    if IS_SR_SET:
        _rim_col = "#9bc2ff"
    elif IS_YU_SET:
        _rim_col = "#9ac8ff" if _is_yu_act2 else "#ffd08a"
    else:
        _rim_col = "#ffd58a" if (SET_NAME == "ny_prison" and float(LOOK.get("beam", 0.0)) > 0.1) else "#9bd8ff"
    _rld.color = rbx_import.lin(tuple(int(_rim_col.lstrip("#")[j:j + 2], 16) / 255.0 for j in (0, 2, 4)))
    _rld.shadow_soft_size = 1.1 if IS_SR_SET else 0.85
    try:
        _rld.use_shadow = False
    except Exception:
        pass
    HERO_RIM = bpy.data.objects.new("hero_rim_light", _rld)
    scene.collection.objects.link(HERO_RIM)

# Soft front Fill Light for 3-point cinematic balance on yu_* & sr_* sets
HERO_FILL = None
if (IS_YU_SET or IS_SR_SET) and HERO_NAME is not None:
    _fld = bpy.data.lights.new("hero_fill_light", type="POINT")
    if IS_SR_SET:
        _fld.energy = 125.0
        _fld.color = rbx_import.lin((1.0, 0.90, 0.78))
    else:
        _fld.energy = 155.0 if (LOOK.get("name") in ("overcast", "rain", "night")) else 135.0
        _fld.color = rbx_import.lin((0.76, 0.87, 1.0))
    _fld.shadow_soft_size = 1.8 if IS_SR_SET else 1.6
    try:
        _fld.use_shadow = False
    except Exception:
        pass
    HERO_FILL = bpy.data.objects.new("hero_fill_light", _fld)
    scene.collection.objects.link(HERO_FILL)

# Engine v2: Single-side contrasting Key Light (dark cool ambient + directional key on hero)
SIDE_KEY_LIGHT = None
if LOOK.get("side_key") or os.environ.get("KEY_LIGHT_DIR"):
    _sk_cfg = dict(LOOK.get("side_key") or {"energy": 1150.0, "color": "#ffd8a8", "side": 1.0, "dist": 7.5})
    _skd = bpy.data.lights.new("v2_side_key_light", type="SPOT")
    _skd.energy = float(_sk_cfg.get("energy", 1150.0))
    _skc = str(_sk_cfg.get("color", "#ffd8a8")).lstrip("#")
    _skd.color = rbx_import.lin(tuple(int(_skc[j:j + 2], 16) / 255.0 for j in (0, 2, 4)))
    _skd.spot_size = math.radians(58.0)
    _skd.spot_blend = 0.55
    _skd.shadow_soft_size = 0.65
    SIDE_KEY_LIGHT = bpy.data.objects.new("v2_side_key_light", _skd)
    scene.collection.objects.link(SIDE_KEY_LIGHT)

# ------------------------------------------------------------------ actors
if IS_YU_SET:
    os.environ.setdefault("SHIRO_STYLE", "1")
    os.environ.setdefault("SHIRO_ACT", "2" if (LOOK.get("name") == "overcast" or SET_NAME == "yu_memorial") else "1")
rigs = {}
avatar_dirs = {}
for name, avatar in ALL_ACTORS.items():
    cdir = os.path.join(ROOT, "assets", "avatars_classic", avatar)
    adir = cdir if os.path.isdir(cdir) and not os.environ.get("PAINTED") else os.path.join(ROOT, "assets", "avatars", avatar)
    rig = rbx_import.import_avatar(adir, name, shiro_style=IS_YU_SET, school_romance=IS_SR_SET, face_source=SR_FACE_SOURCE)
    rig["root"].rotation_mode = "XYZ"
    rigs[name] = rig
    avatar_dirs[name] = adir
    for ob in rig["collection"].objects:
        if ob.type in ("MESH", "CURVE"):
            ob.visible_shadow = True

# Optional volumetric winter puffer jackets over R6 torso + arms (OFF on yu_* clean cartoon R6 style!)
WINTER_JACKET = (not IS_YU_SET) and (os.environ.get("WINTER_JACKET", "").strip().lower() in ("1", "true", "yes", "on"))
if WINTER_JACKET:
    def _jk_palette(actor_name, avatar_name):
        if avatar_name in ("hero_bucket", "hero_bucket_yu") or actor_name == "hero":
            return ("#1b452d", "#24593b", "#133120", "#163824")
        if avatar_name == "maya" or actor_name == "maya":
            return ("#521e35", "#6d2a47", "#efe6dc", "#3a1425")
        if avatar_name == "father" or actor_name == "father":
            return ("#343a42", "#434b56", "#7a7368", "#23272d")
        if actor_name == "kid" or avatar_name == "red":
            return ("#b5262e", "#d13840", "#f2f0eb", "#7e1920")
        if actor_name == "leo" or avatar_name == "kai":
            return ("#23406b", "#2f5388", "#d7dde6", "#192d4d")
        if actor_name == "shadow_leo":
            return ("#0c101a", "#141c2c", "#242e42", "#07090f")
        if actor_name == "mom" or avatar_name == "mom":
            return ("#732944", "#8e3556", "#efeae1", "#521c30")
        if actor_name == "dad" or avatar_name == "dad":
            return ("#3f3a36", "#544d47", "#d9ccb8", "#2b2724")
        if actor_name == "elder" or avatar_name == "grandma":
            return ("#2d5d66", "#3a7580", "#f0eee8", "#1f4249")
        if actor_name == "teacher" or avatar_name == "teacher":
            return ("#66502e", "#82663c", "#ede6d8", "#47371e")
        pool = [
            ("#2d4a6e", "#3a5f8c", "#dfe4ec", "#1f3550"),
            ("#6e2e36", "#8c3c46", "#efe8e6", "#4d1f25"),
            ("#375447", "#486e5d", "#e4ece7", "#263b31"),
            ("#5c4632", "#755a41", "#ece3d5", "#3f3021"),
            ("#48415c", "#5d5577", "#e6e3ec", "#322d40"),
        ]
        return pool[sum(ord(c) for c in actor_name) % len(pool)]

    def _jk_box(name, parent, col, size, loc, color, rough=0.68, bevel=0.07):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        if bevel > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.35), segments=2, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(me)
        bm.free()
        for poly in me.polygons:
            poly.use_smooth = True
        me.materials.append(bsets.mat(name + "_mat", color, rough))
        ob = bpy.data.objects.new(name, me)
        col.objects.link(ob)
        ob.parent = parent
        ob.location = loc
        ob.visible_shadow = True
        return ob

    for aname, rig in rigs.items():
        av = ALL_ACTORS.get(aname, "")
        c_body, c_rib, c_fur, c_cuff = _jk_palette(aname, av)
        col = rig["collection"]
        tor = rig["parts"].get("Torso")
        if tor is not None:
            _jk_box(f"{aname}_jk_core", tor, col, (2.05, 1.13 if IS_YU_SET else 1.16, 1.94 if IS_YU_SET else 1.92), (0.0, 0.0, 0.03), c_body, rough=0.74 if IS_YU_SET else 0.64, bevel=0.06 if IS_YU_SET else 0.09)
            if not IS_YU_SET:
                for rz in (-0.54, 0.02, 0.54):
                    _jk_box(f"{aname}_jk_rib", tor, col, (2.10, 1.22, 0.36), (0.0, 0.0, rz), c_rib, rough=0.60, bevel=0.08)
            # hero_bucket wears a pullover hoodie (drawstrings, no zipper); never spawn a vertical gray rod on him!
            is_pullover = ("hero_bucket" in str(av)) or (aname == "hero" and "hero_bucket" in str(ALL_ACTORS.get("hero", "")))
            if not is_pullover:
                _zob = _jk_box(f"{aname}_jk_zip", tor, col, (0.032, 0.020, 1.48), (0.0, 0.575, -0.14), "#303842", rough=0.45, bevel=0.005)
                _zob["dyn_prop"] = True
                _zob["is_zip"] = True
                _zob.hide_render = True
                _zob.hide_viewport = True
            _jk_box(f"{aname}_jk_hem", tor, col, (2.06, 1.15, 0.16 if IS_YU_SET else 0.20), (0.0, 0.0, -0.89), c_cuff, rough=0.84, bevel=0.03)
            _c_sz = (1.16, 1.06, 0.16) if (str(av) == "maya") else (1.46, 1.24, 0.22)
            _cob = _jk_box(f"{aname}_jk_collar", tor, col, _c_sz, (0.0, -0.02, 1.00), c_fur, rough=0.94, bevel=0.07)
            if aname == "hero":
                _cob["is_hero_collar"] = True
                _cob["dyn_prop"] = True
        for side_lbl in ("Left Arm", "Right Arm"):
            arm = rig["parts"].get(side_lbl)
            if arm is None:
                continue
            sx = 0.03 if side_lbl == "Right Arm" else -0.03
            _jk_box(f"{aname}_jk_{side_lbl}_main", arm, col, (1.04, 1.08 if IS_YU_SET else 1.12, 1.48 if IS_YU_SET else 1.46), (sx, 0.0, 0.28), c_body, rough=0.74 if IS_YU_SET else 0.64, bevel=0.05 if IS_YU_SET else 0.08)
            if not IS_YU_SET:
                for rz in (-0.18, 0.30, 0.72):
                    _jk_box(f"{aname}_jk_{side_lbl}_rib", arm, col, (1.09, 1.16, 0.30), (sx, 0.0, rz), c_rib, rough=0.60, bevel=0.07)
            _jk_box(f"{aname}_jk_{side_lbl}_cuff", arm, col, (1.05, 1.09, 0.14 if IS_YU_SET else 0.18), (sx, 0.0, -0.44), c_cuff if ("hero_bucket" in str(av)) else c_fur, rough=0.90, bevel=0.04)
    print(f"WINTER_JACKET enabled for {len(rigs)} actors")


def _toon_outline_mat():
    nm = "_yu_toon_ink"
    if nm in bpy.data.materials:
        return bpy.data.materials[nm]
    m = bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.012, 0.010, 0.012, 1.0)
    em.inputs["Strength"].default_value = 1.0
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    m.use_backface_culling = True
    try:
        m.use_backface_culling_shadow = True
    except Exception:
        pass
    return m


OUTLINE_ENABLED = os.environ.get("OUTLINE_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")


def _apply_toon_outline(ob, thickness=0.015):
    if not OUTLINE_ENABLED:
        return
    if ob is None or ob.type != "MESH" or ob.data is None:
        return
    if ob.get("no_outline") or ob.get("dyn_rain"):
        return
    if "ToonOutline" in ob.modifiers:
        return
    ink = _toon_outline_mat()
    if ink.name not in [ms.material.name for ms in ob.material_slots if ms.material]:
        ob.data.materials.append(ink)
    ink_idx = len(ob.material_slots) - 1
    mod = ob.modifiers.new("ToonOutline", "SOLIDIFY")
    mod.thickness = abs(float(thickness))
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.material_offset = ink_idx
    mod.use_rim = False


if IS_YU_SET and OUTLINE_ENABLED:
    _n_out = 0
    for _an, _rig in rigs.items():
        for _ob in _rig["collection"].objects:
            if _ob.type != "MESH":
                continue
            _nl = _ob.name.lower()
            _th = 0.015 if any(k in _nl for k in ("hair", "clip", "mustache", "hp", "beanie")) else 0.018
            _apply_toon_outline(_ob, _th)
            _n_out += 1
    print(f"TOON_OUTLINE (Solidify) applied to {_n_out} character meshes", flush=True)
elif IS_YU_SET:
    print("TOON_OUTLINE disabled (OUTLINE_ENABLED=False)", flush=True)

# ------------------------------------------------------------------ dynamic scene props, cocoa mug, scarf & cold breath puffs
GD_HINGE_L = bpy.data.objects.get("gd_hinge_l")
GD_HINGE_R = bpy.data.objects.get("gd_hinge_r")
FD_HINGE = bpy.data.objects.get("fd_hinge")
DYN_ROPE_OBJS = [o for o in bpy.data.objects if o.get("dyn_rope")]
DYN_WALL_V1 = [o for o in bpy.data.objects if o.get("dyn_wall") == 1]
DYN_WALL_V2 = [o for o in bpy.data.objects if o.get("dyn_wall") == 2]
DYN_BEAM_OBJS = [o for o in bpy.data.objects if o.get("dyn_beam")]
DYN_FW_OBJS = [o for o in bpy.data.objects if o.name.startswith(("ny_sq_fw", "ny_ed_fw"))]
DYN_MIST_OBJS = [o for o in bpy.data.objects if o.get("dyn_mist")]
PR_COLD_LIGHTS = []
for _ln in ("pr_cold_key", "pr_wall_fill", "pr_low_bounce", "pr_left_rim", "pr_right_rim"):
    _lo = bpy.data.objects.get(_ln)
    if _lo and _lo.type == "LIGHT":
        PR_COLD_LIGHTS.append((_lo, float(_lo.data.energy), tuple(_lo.data.color)))
GD_SPILL = bpy.data.objects.get("gd_spill")
FD_SPILL = bpy.data.objects.get("fd_spill")
GD_PORTAL_LT = bpy.data.objects.get("gd_portal_lt")
FD_PORTAL_LT = bpy.data.objects.get("fd_portal_lt")
HERO_ZIPS = [o for o in bpy.data.objects if o.name.startswith("hero_") and (o.get("is_zip") or o.name.endswith("_jk_zip"))]
HERO_COLLARS = [o for o in bpy.data.objects if o.get("is_hero_collar") or o.name == "hero_jk_collar"]

# Engine v2 (yellow_umbrella): Anchor yellow umbrella (open & closed w/ crooked marker smiley) + porch/fry/rain/tear handles
DYN_PORCH_LT = [o for o in bpy.data.objects if o.get("dyn_porch_lt")]
DYN_FRY_DROP = [o for o in bpy.data.objects if o.get("dyn_fry_drop")]
DYN_RAIN_OBJS = [o for o in bpy.data.objects if o.get("dyn_rain")]
YU_DOOR_HINGE = bpy.data.objects.get("yu_door_hinge")
YU_UMB_OPEN = None
YU_UMB_CLOSED = None
YU_UMB_ROOT = None
FATHER_TEARS = []
HERO_TEARS = []
SR_CAN_ROOT = bpy.data.objects.get("sr_cocoa_can")
SR_CAN_STEAM = [o for o in bpy.data.objects if o.name.startswith("sr_can_steam_")]
SR_BUS_ROOT = bpy.data.objects.get("sr_bus_approach")
SR_BUS_LIGHTS = [(o, float(o.data.energy)) for o in bpy.data.objects if o.name.startswith("sr_bus_spot_") and o.type == "LIGHT"]
SR_SNOW_GRP = bpy.data.objects.get("sr_snow_grp")
SR_SNOW_BATCHES = [o for o in bpy.data.objects if o.name.startswith("sr_snow_batch_")]

if IS_YU_SET:
    _umb_tex = os.path.join(ROOT, "assets", "props", "yellow_umbrella_canopy.png")
    _umb_m = bpy.data.materials.new("yu_umb_canopy_m")
    _umb_m.use_nodes = True
    _unt = _umb_m.node_tree
    _ubs = next(n for n in _unt.nodes if n.type == "BSDF_PRINCIPLED")
    _ubs.inputs["Roughness"].default_value = 0.28
    try:
        _ubs.inputs["Coat Weight"].default_value = 0.45
        _ubs.inputs["Coat Roughness"].default_value = 0.16
    except Exception:
        pass
    if os.path.isfile(_umb_tex):
        _utx = _unt.nodes.new("ShaderNodeTexImage")
        _utx.image = bpy.data.images.load(_umb_tex, check_existing=True)
        _unt.links.new(_utx.outputs["Color"], _ubs.inputs["Base Color"])
        try:
            _unt.links.new(_utx.outputs["Color"], _ubs.inputs["Emission Color"])
            _ubs.inputs["Emission Strength"].default_value = 0.24
        except Exception:
            pass
    else:
        _ubs.inputs["Base Color"].default_value = (1.0, 0.78, 0.08, 1.0)
    _umb_m.use_backface_culling = False
    _shaft_m = bsets.mat("yu_umb_shaft_m", "#c8cdd4", 0.25)
    _wood_m = bsets.mat("yu_umb_wood_m", "#472919", 0.36)
    _band_m = bsets.mat("yu_umb_band_m", "#1f2024", 0.65)

    YU_UMB_ROOT = bpy.data.objects.new("yu_umb_root", None)
    scene.collection.objects.link(YU_UMB_ROOT)
    YU_UMB_ROOT["dyn_prop"] = True

    def _umb_part(nm, bm_obj, mat_obj, par, loc=(0, 0, 0), rot=(0, 0, 0)):
        me = bpy.data.meshes.new(nm)
        bm_obj.to_mesh(me)
        bm_obj.free()
        for _p in me.polygons:
            _p.use_smooth = True
        me.materials.append(mat_obj)
        ob = bpy.data.objects.new(nm, me)
        scene.collection.objects.link(ob)
        ob.parent = par
        ob.location = loc
        ob.rotation_euler = rot
        ob["dyn_prop"] = True
        if nm.startswith(("yu_umb_canopy", "yu_umb_fold", "yu_umb_shaft", "yu_umb_handle", "yu_umb_hook", "yu_umb_chd", "yu_umb_jhook", "yu_umb_tip", "yu_umb_strap")):
            _apply_toon_outline(ob, 0.020)
        return ob

    # Open umbrella group (curved 16-segment bright yellow dome w/ planar top-down UV mapping!)
    YU_UMB_OPEN = bpy.data.objects.new("yu_umb_open", None)
    scene.collection.objects.link(YU_UMB_OPEN)
    YU_UMB_OPEN.parent = YU_UMB_ROOT
    YU_UMB_OPEN["dyn_prop"] = True
    _bm_c = bmesh.new()
    _uv_l = _bm_c.loops.layers.uv.new("UVMap")
    _segs, _rings, _R = 16, 4, 3.10
    _v_top = _bm_c.verts.new((0.0, 0.0, 0.92))
    _ring_vs = []
    for _ri in range(1, _rings + 1):
        _t = _ri / float(_rings)
        _rr = _R * _t
        _zz = 0.92 - 1.08 * (_t ** 1.55)
        _ring = []
        for _si in range(_segs):
            _a = 2.0 * math.pi * _si / _segs
            _ring.append(_bm_c.verts.new((math.cos(_a) * _rr, math.sin(_a) * _rr, _zz)))
        _ring_vs.append(_ring)
    for _si in range(_segs):
        _sn = (_si + 1) % _segs
        _bm_c.faces.new((_v_top, _ring_vs[0][_si], _ring_vs[0][_sn]))
    for _ri in range(_rings - 1):
        for _si in range(_segs):
            _sn = (_si + 1) % _segs
            _bm_c.faces.new((_ring_vs[_ri][_si], _ring_vs[_ri + 1][_si], _ring_vs[_ri + 1][_sn], _ring_vs[_ri][_sn]))
    for _f in _bm_c.faces:
        for _lp in _f.loops:
            _co = _lp.vert.co
            _lp[_uv_l].uv = (0.5 + _co.x / (_R * 2.1), 0.5 - _co.y / (_R * 2.1))
    _o_can = _umb_part("yu_umb_canopy", _bm_c, _umb_m, YU_UMB_OPEN, (0.0, 0.0, 3.8))
    _o_can.visible_shadow = True
    # Crooked / bent spoke visible during the storm ("Three Octobers ago") and all of Act 2
    _bm_cr = bmesh.new()
    bmesh.ops.create_cone(_bm_cr, cap_ends=True, segments=8, radius1=0.045, radius2=0.025, depth=1.35)
    _o_crk = _umb_part("yu_umb_crooked_rib", _bm_cr, _shaft_m, YU_UMB_OPEN, (2.68, -0.78, 3.22), (0.58, 0.42, -0.35))
    _o_crk.hide_render = True
    _o_crk.hide_viewport = True

    _bm_sh = bmesh.new()
    bmesh.ops.create_cone(_bm_sh, cap_ends=True, segments=10, radius1=0.06, radius2=0.055, depth=4.9)
    _umb_part("yu_umb_shaft", _bm_sh, _shaft_m, YU_UMB_OPEN, (0.0, 0.0, 2.45))
    _bm_hd = bmesh.new()
    bmesh.ops.create_cone(_bm_hd, cap_ends=True, segments=10, radius1=0.10, radius2=0.10, depth=0.68)
    _umb_part("yu_umb_handle", _bm_hd, _wood_m, YU_UMB_OPEN, (0.0, 0.0, 0.25))
    _bm_hk = bmesh.new()
    bmesh.ops.create_cube(_bm_hk, size=1.0)
    bmesh.ops.scale(_bm_hk, vec=(0.14, 0.42, 0.14), verts=_bm_hk.verts)
    bmesh.ops.bevel(_bm_hk, geom=list(_bm_hk.edges), offset=0.04, segments=2, affect="EDGES", clamp_overlap=True)
    _umb_part("yu_umb_hook", _bm_hk, _wood_m, YU_UMB_OPEN, (0.0, 0.16, -0.05))
    # Subtle warm yellow bounce under canopy so faces glow softly under the umbrella!
    _uld = bpy.data.lights.new("yu_umb_glow", type="POINT")
    _uld.energy = 115.0
    _uld.color = rbx_import.lin((1.0, 0.88, 0.42))
    _uld.shadow_soft_size = 1.1
    try:
        _uld.use_shadow = False
    except Exception:
        pass
    _ulob = bpy.data.objects.new("yu_umb_glow", _uld)
    scene.collection.objects.link(_ulob)
    _ulob.parent = YU_UMB_OPEN
    _ulob.location = (0.0, 0.0, 3.25)
    _ulob["dyn_prop"] = True

    # Closed folded umbrella group (sleek realistic slim folded umbrella + thin curved J-handle + steel tip)
    YU_UMB_CLOSED = bpy.data.objects.new("yu_umb_closed", None)
    scene.collection.objects.link(YU_UMB_CLOSED)
    YU_UMB_CLOSED.parent = YU_UMB_ROOT
    YU_UMB_CLOSED["dyn_prop"] = True
    _bm_cl = bmesh.new()
    bmesh.ops.create_cone(_bm_cl, cap_ends=True, segments=14, radius1=0.052, radius2=0.155, depth=2.55)
    _uv_cl = _bm_cl.loops.layers.uv.new("UVMap")
    for _f in _bm_cl.faces:
        for _lp in _f.loops:
            _co = _lp.vert.co
            _lp[_uv_cl].uv = (0.5 + _co.x * 0.65, 0.72 + _co.z * 0.14)
    _umb_part("yu_umb_fold", _bm_cl, _umb_m, YU_UMB_CLOSED, (0.0, 0.0, 1.82))
    # Slim steel tip ferrule at top
    _bm_tip = bmesh.new()
    bmesh.ops.create_cone(_bm_tip, cap_ends=True, segments=10, radius1=0.042, radius2=0.015, depth=0.34)
    _umb_part("yu_umb_tip", _bm_tip, _shaft_m, YU_UMB_CLOSED, (0.0, 0.0, 3.24))
    # Neat thin black velcro strap band around middle
    _bm_st = bmesh.new()
    bmesh.ops.create_cone(_bm_st, cap_ends=True, segments=14, radius1=0.118, radius2=0.118, depth=0.14)
    _umb_part("yu_umb_strap", _bm_st, _band_m, YU_UMB_CLOSED, (0.0, 0.0, 1.65))
    # Thin wooden stem + real curved J-hook handle (7 smooth arc segments!)
    _bm_ch = bmesh.new()
    bmesh.ops.create_cone(_bm_ch, cap_ends=True, segments=10, radius1=0.045, radius2=0.045, depth=0.62)
    _umb_part("yu_umb_chd", _bm_ch, _wood_m, YU_UMB_CLOSED, (0.0, 0.0, 0.25))
    _bm_jh = bmesh.new()
    for _hk_i in range(7):
        _a0 = math.pi * (_hk_i / 6.0)
        _px = math.cos(_a0) * 0.18 - 0.18
        _pz = -0.05 - math.sin(_a0) * 0.19
        _res = bmesh.ops.create_uvsphere(_bm_jh, u_segments=8, v_segments=6, radius=0.048)
        bmesh.ops.translate(_bm_jh, vec=(_px, 0.0, _pz), verts=_res["verts"])
    _umb_part("yu_umb_jhook", _bm_jh, _wood_m, YU_UMB_CLOSED, (0.0, 0.0, 0.0))
    # Crisp flush crooked black marker smiley on the folded yellow fabric
    _sm_blk = bsets.mat("yu_umb_ink", "#141210", 0.55)
    for _snm, _sloc, _ssz, _srot in (
        ("yu_umb_se_l", (-0.042, 0.132, 2.08), (0.028, 0.016, 0.042), (0, 0, 0)),
        ("yu_umb_se_r", (0.042, 0.132, 2.11),  (0.028, 0.016, 0.042), (0, 0, 0)),
        ("yu_umb_sm",   (0.0, 0.136, 1.97),    (0.118, 0.016, 0.028), (0, 0.18, 0)),
    ):
        _bs = bmesh.new()
        bmesh.ops.create_cube(_bs, size=1.0)
        bmesh.ops.scale(_bs, vec=_ssz, verts=_bs.verts)
        _umb_part(_snm, _bs, _sm_blk, YU_UMB_CLOSED, _sloc, _srot)

    YU_UMB_OPEN.hide_render = True
    YU_UMB_OPEN.hide_viewport = True
    YU_UMB_CLOSED.hide_render = True
    YU_UMB_CLOSED.hide_viewport = True

    # Glossy emissive 3D tear drops (shown ONLY at memorial when tears=True!)
    _tm = bsets.emit_mat("yu_tear_m", "#bfe8ff", 1.35, alpha=0.85)
    for _actor_key, _tear_list, _base_z in (("father", FATHER_TEARS, -0.02), (HERO_NAME or "hero", HERO_TEARS, -0.04)):
        if _actor_key in rigs and rigs[_actor_key]["parts"].get("Head") is not None:
            _ahd = rigs[_actor_key]["parts"]["Head"]
            for _side, _sx in (("L", -0.22), ("R", 0.22)):
                _tb = bmesh.new()
                bmesh.ops.create_uvsphere(_tb, u_segments=8, v_segments=6, radius=0.048)
                bmesh.ops.scale(_tb, vec=(0.8, 0.65, 1.45), verts=_tb.verts)
                _tob = _umb_part(f"{_actor_key}_tear_{_side}", _tb, _tm, _ahd, (_sx, 0.59, _base_z))
                _tob.hide_render = True
                _tob.hide_viewport = True
                _tear_list.append(_tob)

# Engine v2: Optional 3-layer foreground DoF props placed strictly at camera edge (never blocks center!)
FG_LAYER_OBJS = {}
if cam is not None:
    _fg_specs = {
        "branch":    ("v2_fg_branch",    "#1f2b22", (0.14, 0.14, 2.2), (-1.18, -0.58, -2.1), (0.15, 0.35, -0.82), 0.78),
        "door_edge": ("v2_fg_door_edge", "#261f1b", (0.52, 0.24, 3.6), (-1.12, 0.0, -2.0),   (0.0, 0.0, 0.0),     0.65),
        "railing":   ("v2_fg_railing",   "#2d3744", (2.6, 0.12, 0.14), (0.0, -1.08, -2.0),   (0.0, 0.0, 0.0),     0.50),
        "particles": ("v2_fg_particles", "#bfe6ff", (0.14, 0.14, 0.14), (0.95, 0.45, -1.9),  (0.0, 0.0, 0.0),     0.20),
    }
    for _fk, (_fnm, _fcol, _fsz, _floc, _frot, _frg) in _fg_specs.items():
        _fme = bpy.data.meshes.new(_fnm)
        _fbm = bmesh.new()
        if _fk == "particles":
            for _px, _py, _pz in ((0.0, 0.0, 0.0), (-1.75, -0.35, -0.2), (-0.45, 0.55, 0.3)):
                bmesh.ops.create_icosphere(_fbm, subdivisions=1, radius=0.075, matrix=Matrix.Translation((_px, _py, _pz)))
        else:
            bmesh.ops.create_cube(_fbm, size=1.0)
            bmesh.ops.scale(_fbm, vec=_fsz, verts=_fbm.verts)
        _fbm.to_mesh(_fme)
        _fbm.free()
        _fm = bsets.emit_mat(_fnm + "_m", _fcol, 0.9, alpha=0.55) if _fk == "particles" else bsets.mat(_fnm + "_m", _fcol, _frg)
        _fme.materials.append(_fm)
        _fob = bpy.data.objects.new(_fnm, _fme)
        scene.collection.objects.link(_fob)
        _fob.parent = cam
        _fob.location = _floc
        _fob.rotation_euler = _frot
        _fob.visible_shadow = False
        _fob.hide_render = True
        _fob.hide_viewport = True
        _fob["dyn_prop"] = True
        FG_LAYER_OBJS[_fk] = _fob

# Held hot cocoa mug on mom's right hand (cream cup + brown cocoa + warm steam puff)
COCOA_MUGS = {}
for _an, _rig in rigs.items():
    if _an not in ("mom", "dad", "hero"):
        continue
    _arm = _rig["parts"].get("Right Arm")
    if _arm is None:
        continue
    _col = _rig["collection"]
    _grp = []
    _m_cup = bsets.mat("hc_cup", "#f6f3ee", 0.30)
    _m_liq = bsets.mat("hc_choco", "#4b2b18", 0.28)
    _m_st = bsets.emit_mat("hc_steam", "#eef6ff", 0.20, alpha=0.14)
    try:
        _m_st.surface_render_method = "BLENDED"
    except Exception:
        pass
    for _nm, _sz, _lc, _mt, _sh in (
        (f"{_an}_mug_cup", (0.50, 0.50, 0.60), (0.0, 0.66, -0.84), _m_cup, True),
        (f"{_an}_mug_liq", (0.42, 0.42, 0.10), (0.0, 0.66, -0.56), _m_liq, False),
        (f"{_an}_mug_stm", (0.12, 0.12, 0.16), (0.0, 0.66, -0.34), _m_st, False),
    ):
        _me = bpy.data.meshes.new(_nm)
        _bm = bmesh.new()
        bmesh.ops.create_uvsphere(_bm, u_segments=10, v_segments=8, radius=0.5) if "stm" in _nm else bmesh.ops.create_cone(_bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.45, radius2=0.5, depth=1.0)
        bmesh.ops.scale(_bm, vec=_sz, verts=_bm.verts)
        _bm.to_mesh(_me)
        _bm.free()
        for _p in _me.polygons:
            _p.use_smooth = True
        _me.materials.append(_mt)
        _ob = bpy.data.objects.new(_nm, _me)
        _col.objects.link(_ob)
        _ob.parent = _arm
        _ob.location = _lc
        _ob.visible_shadow = _sh
        _ob.hide_render = True
        _ob["dyn_prop"] = True
        _grp.append(_ob)
    COCOA_MUGS[_an] = _grp

# Raised knit scarf for hero (enlarged slightly forward so zero zipper clipping; zip auto-hides when scarf_up!)
HERO_SCARF = []
if "hero" in rigs and rigs["hero"]["parts"].get("Head") is not None:
    _hd = rigs["hero"]["parts"]["Head"]
    _hcol = rigs["hero"]["collection"]
    _sm = bsets.mat("hero_scarf_m", "#9e2532", 0.86)
    _me = bpy.data.meshes.new("hero_scarf_up")
    _bm = bmesh.new()
    bmesh.ops.create_cone(_bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.78, radius2=0.74, depth=0.60)
    _bm.to_mesh(_me)
    _bm.free()
    for _p in _me.polygons:
        _p.use_smooth = True
    _me.materials.append(_sm)
    _sob = bpy.data.objects.new("hero_scarf_up", _me)
    _hcol.objects.link(_sob)
    _sob.parent = _hd
    _sob.location = (0.0, 0.03, -0.32)
    _sob.visible_shadow = False
    _sob.hide_render = True
    _sob["dyn_prop"] = True
    HERO_SCARF.append(_sob)

# Hero frost accumulation caps (Day 100 thin frost -> Day 200 medium -> Day 300 heavy frosted shoulders/hat!)
HERO_FROST_OBJS = []
if "hero" in rigs:
    _hrig = rigs["hero"]
    _hcol = _hrig["collection"]
    _fr_m = bsets.emit_mat("hero_frost_m", "#bfe8ff", 0.06, alpha=0.22)
    try:
        _fr_m.surface_render_method = "BLENDED"
    except Exception:
        pass
    _htor = _hrig["parts"].get("Torso")
    _hhd = _hrig["parts"].get("Head")
    for _fnm, _par, _fsz, _floc, _fmin in (
        ("hero_fr_sh_l", _htor, (0.94, 1.12, 0.09), (-0.58, 0.0, 1.06), 0.35),
        ("hero_fr_sh_r", _htor, (0.94, 1.12, 0.09), (0.58, 0.0, 1.06), 0.35),
        ("hero_fr_hat", _hhd, (1.50, 1.50, 0.08), (0.0, 0.0, 0.62), 0.35),
    ):
        if _par is None:
            continue
        _fme = bpy.data.meshes.new(_fnm)
        _fbm = bmesh.new()
        bmesh.ops.create_cube(_fbm, size=1.0)
        bmesh.ops.scale(_fbm, vec=_fsz, verts=_fbm.verts)
        bmesh.ops.bevel(_fbm, geom=list(_fbm.edges), offset=0.04, segments=1, affect="EDGES", clamp_overlap=True)
        _fbm.to_mesh(_fme)
        _fbm.free()
        _fme.materials.append(_fr_m)
        _fob = bpy.data.objects.new(_fnm, _fme)
        _hcol.objects.link(_fob)
        _fob.parent = _par
        _fob.location = _floc
        _fob.visible_shadow = False
        _fob.hide_render = True
        _fob["dyn_prop"] = True
        _fob["frost_min"] = _fmin
        HERO_FROST_OBJS.append(_fob)

# Metallic crampon boot spikes for hero (low-angle skating shot on ny_lake!)
HERO_SPIKES = []
if "hero" in rigs:
    _hrig = rigs["hero"]
    _hcol = _hrig["collection"]
    _sp_m = bsets.mat("hero_spike_m", "#f2f8ff", 0.12)
    if _sp_m.use_nodes and _sp_m.node_tree:
        for _nd in _sp_m.node_tree.nodes:
            if _nd.type == "BSDF_PRINCIPLED":
                _nd.inputs["Metallic"].default_value = 0.94
                _nd.inputs["Roughness"].default_value = 0.12
                if "Emission Color" in _nd.inputs:
                    _nd.inputs["Emission Color"].default_value = (0.78, 0.90, 1.0, 1.0)
                    _nd.inputs["Emission Strength"].default_value = 0.24
                break
    for _lleg in ("Left Leg", "Right Leg"):
        _lp = _hrig["parts"].get(_lleg)
        if _lp is None:
            continue
        for _si, (_sx, _sy) in enumerate(((-0.28, 0.38), (0.28, 0.38), (-0.28, -0.34), (0.28, -0.34), (0.0, 0.48))):
            _sme = bpy.data.meshes.new(f"hero_sp_{_lleg}_{_si}")
            _sbm = bmesh.new()
            bmesh.ops.create_cone(_sbm, cap_ends=True, cap_tris=False, segments=6, radius1=0.09, radius2=0.01, depth=0.22)
            _sbm.to_mesh(_sme)
            _sbm.free()
            _sme.materials.append(_sp_m)
            _spob = bpy.data.objects.new(f"hero_sp_{_lleg}_{_si}", _sme)
            _hcol.objects.link(_spob)
            _spob.parent = _lp
            _spob.location = (_sx, _sy, -1.04)
            _spob.rotation_euler = (math.pi, 0.0, 0.0)
            _spob.visible_shadow = True
            _spob.hide_render = True
            _spob["dyn_prop"] = True
            HERO_SPIKES.append(_spob)

# Delicate translucent cold breath wisp (shifted off mouth so NEVER blocks eyes/face!)
BREATH_PUFFS = {}
_br_mat = bsets.emit_mat("ny_breath_m", "#eef8ff", 0.34 if IS_EP02_SET else 0.16, alpha=0.15 if IS_EP02_SET else 0.10)
try:
    _br_mat.surface_render_method = "BLENDED"
except Exception:
    pass
for _an in ("hero", "leo", "kid", "ren", "hana"):
    if _an not in rigs or rigs[_an]["parts"].get("Head") is None:
        continue
    _use_joint = (_an in ("ren", "hana")) and (rigs[_an]["joints"].get("Head") is not None)
    _hd = rigs[_an]["joints"]["Head"] if _use_joint else rigs[_an]["parts"]["Head"]
    _col = rigs[_an]["collection"]
    _me = bpy.data.meshes.new(f"{_an}_breath")
    _bm = bmesh.new()
    bmesh.ops.create_uvsphere(_bm, u_segments=8, v_segments=6, radius=0.075 if _use_joint else 0.068)
    _bm.to_mesh(_me)
    _bm.free()
    for _p in _me.polygons:
        _p.use_smooth = True
    _me.materials.append(_br_mat)
    _bob = bpy.data.objects.new(f"{_an}_breath", _me)
    _col.objects.link(_bob)
    _bob.parent = _hd
    _bob.location = (0.04, 0.62, 0.24) if _use_joint else (0.22, 0.96, -0.34)
    _bob.visible_shadow = False
    _bob.hide_render = True
    _bob["dyn_prop"] = True
    BREATH_PUFFS[_an] = _bob

# ep02: exact approved classic R6 scale, scarf drop, hidden cardigan nub, 0.91x Head X/Y, rigid hair-to-Head_joint lock
if IS_EP02_SET:
    _ep02_ren_sc = 1.75 / 5.305
    _ep02_hana_sc = _ep02_ren_sc * 0.89
    for _an in ("ren", "hana"):
        if _an not in rigs:
            continue
        _rig = rigs[_an]
        _sc = _ep02_ren_sc if _an == "ren" else _ep02_hana_sc
        _rig["root"].scale = (_sc, _sc, _sc)
        for _ln in ("Left Leg", "Right Leg"):
            if _ln in _rig["joints"]:
                _rig["joints"][_ln].location.z += 0.04
        _hj = _rig["joints"].get("Head")
        _saved_rr = tuple(_rig["root"].rotation_euler)
        _saved_hr = tuple(_hj.rotation_euler) if _hj is not None else (0.0, 0.0, 0.0)
        _rig["root"].rotation_euler = (0.0, 0.0, 0.0)
        if _hj is not None:
            _hj.rotation_euler = (0.0, 0.0, 0.0)
        _hair_anc = None
        _hair_me = None
        for _ho in _rig["collection"].objects:
            _nl = _ho.name.lower()
            if _an == "ren":
                if "headphone" in _nl:
                    _ho.location.z += 0.14
                    _ho.location.y += 0.08
                    _ho.scale = (0.80, 0.84, 0.82)
                elif "collar" in _nl:
                    _ho.scale = (0.94, 0.94, 1.0)
            else:
                if "hana_scarf" in _nl:
                    _ho.location.z -= 0.16
                elif "skirt" in _nl or "hem" in _nl:
                    _ho.hide_render = True
                    _ho.hide_viewport = True
                    _ho.scale = (0.001, 0.001, 0.001)
            if "glb_head_anchor" in _nl or "ep02_face_cap" in _nl:
                _ho.scale = (0.91, 0.91, 1.0)
            if "glb_hair_anchor" in _nl:
                _hair_anc = _ho
            elif "hair" in _nl and _ho.type == "MESH":
                _hair_me = _ho
        if _hj is not None and _hair_anc is not None and _hair_me is not None:
            for _ob_c in (_hair_anc, _hair_me):
                try:
                    _ob_c.animation_data_clear()
                except Exception:
                    pass
                _ad_c = getattr(_ob_c, "animation_data", None)
                if _ad_c and getattr(_ad_c, "drivers", None):
                    for _dr in list(_ad_c.drivers):
                        _ad_c.drivers.remove(_dr)
            _base_hs = 0.90 if _an == "ren" else 0.74
            _hair_anc.scale = (_base_hs, _base_hs, _base_hs)
            if _an == "hana":
                _inv_sc = 1.0 / max(1e-4, _rig["root"].scale.x)
                _hair_anc.location.x = -0.038 * _inv_sc
                _hair_anc.location.z = 0.26 + (0.010 * _inv_sc)
            bpy.context.view_layer.update()
            _mw = _hair_anc.matrix_world.copy()
            _hair_anc.parent = _hj
            _hair_anc.matrix_parent_inverse = _hj.matrix_world.inverted()
            _hair_anc.matrix_world = _mw
            print(
                f"[EP02_HAIR_LOCK:{_an}] parent={_hair_anc.parent.name} "
                f"loc={tuple(round(v, 3) for v in _hair_anc.location)} "
                f"scale={tuple(round(v, 3) for v in _hair_anc.scale)}",
                flush=True,
            )
        _rig["root"].rotation_euler = _saved_rr
        if _hj is not None:
            _hj.rotation_euler = _saved_hr
        bpy.context.view_layer.update()

EP02_FACE_NODES = {}
if IS_EP02_SET:
    for _an, _rig in rigs.items():
        _hd = _rig["parts"].get("Head")
        if _hd is None:
            continue
        for _sl in _hd.material_slots:
            if not (_sl.material and _sl.material.node_tree):
                continue
            _ns = _sl.material.node_tree.nodes
            _ex = _ns.get("ep02_expr_tex")
            _bf = _ns.get("ep02_blink_fac")
            if _ex is not None or _bf is not None:
                _sr_char = _an if _an in ("ren", "hana") else _an.replace("sr_", "")
                EP02_FACE_NODES[_an] = {
                    "dir": os.path.join(ROOT, "assets", "faces_ep02", _sr_char),
                    "expr": _ex,
                    "blink_fac": _bf,
                    "orig": _ex.image if _ex else None,
                }
                break

# ------------------------------------------------------------------ audio envelope for lip-sync
def _load_vo_envelope(bake_file, fps, n_frames, vo_path_arg="", t0_arg=None):
    """Compute normalized [0..1] per-frame RMS amplitude from audio/vo.wav for mouth lip-sync."""
    vo_path = vo_path_arg or os.environ.get("VO_PATH", "")
    if not vo_path:
        # Auto-discover <clip>/audio/vo.wav from <clip>/segs/<i>/bake.json
        cand = os.path.normpath(os.path.join(os.path.dirname(bake_file), "..", "..", "audio", "vo.wav"))
        if os.path.isfile(cand):
            vo_path = cand
    if not vo_path or not os.path.isfile(vo_path):
        return [0.0] * n_frames
    try:
        import wave
        import struct
        t0 = float(t0_arg) if t0_arg is not None else float(os.environ.get("SEG_T0", data.get("t0", 0.0)))
        with wave.open(vo_path, "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            if sw != 2:
                return [0.0] * n_frames
            start_s = int(max(0.0, t0) * sr)
            wf.setpos(min(start_s, max(0, wf.getnframes() - 1)))
            env = []
            hop = max(1, int(sr / float(fps)))
            for _ in range(n_frames):
                raw = wf.readframes(hop)
                if not raw:
                    env.append(0.0)
                    continue
                vals = struct.unpack(f"<{len(raw)//2}h", raw)
                if ch > 1:
                    vals = vals[::ch]
                if not vals:
                    env.append(0.0)
                    continue
                rms = math.sqrt(sum(v * v for v in vals) / float(len(vals))) / 32768.0
                env.append(rms)
            pk = max(env) if env else 0.0
            norm = max(pk, 0.09)
            return [min(1.0, max(0.0, (e / norm - 0.08) / 0.72)) for e in env]
    except Exception:
        return [0.0] * n_frames


VO_ENV = _load_vo_envelope(bake_path, data["fps"], len(frames))

# ------------------------------------------------------------------ articulated 3D facial rigs
FACE_RIGS = {}
face_nodes = {}
SR_FACE_NODES = {}
_SR_IMG_CACHE = {}


def _sr_load_face_layer(faces_dir, layer, name_stem):
    key = (faces_dir, layer, str(name_stem))
    if key not in _SR_IMG_CACHE:
        p = os.path.join(faces_dir, layer, f"{name_stem}.png")
        _SR_IMG_CACHE[key] = bpy.data.images.load(p, check_existing=True) if os.path.isfile(p) else None
    return _SR_IMG_CACHE[key]


for name, rig in rigs.items():
    head = rig["parts"]["Head"]
    if rig.get("school_romance") and rig.get("sr_faces_dir"):
        for slot in head.material_slots:
            if not (slot.material and slot.material.node_tree):
                continue
            nodes = slot.material.node_tree.nodes
            ey_n = nodes.get("sr_eyes_tex")
            mo_n = nodes.get("sr_mouth_tex")
            bl_n = nodes.get("sr_blush_alpha")
            pm_n = nodes.get("sr_pupil_map")
            if ey_n or mo_n:
                SR_FACE_NODES[name] = {
                    "dir": rig["sr_faces_dir"],
                    "eyes": ey_n,
                    "eyes_orig": ey_n.image if ey_n else None,
                    "mouth": mo_n,
                    "mouth_orig": mo_n.image if mo_n else None,
                    "blush": bl_n,
                    "pupil_map": pm_n,
                }
        continue
    for slot in head.material_slots:
        for n in slot.material.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                face_nodes[name] = (n, n.image)


def _sample_skin_color(orig_img):
    """Read corner skin pixel from original face.png (fallback warm yellow)."""
    try:
        if orig_img and orig_img.size[0] >= 4 and orig_img.size[1] >= 4:
            px = list(orig_img.pixels[:4])
            if px[3] > 0.5:
                return (px[0], px[1], px[2], 1.0)
    except Exception:
        pass
    return (0.96, 0.80, 0.19, 1.0)


def _blank_skin_image(name, rgba):
    img = bpy.data.images.new(f"{name}_blank_skin", width=16, height=16, alpha=True)
    img.pixels = list(rgba) * (16 * 16)
    img.pack()
    return img


def _face_part(name, parent, col, shape, size, loc, material, smooth=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    if shape == "sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.5)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    else:
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * 0.30, segments=2, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.visible_shadow = False
    return ob


def _build_3d_face(aname, rig, avatar_name):
    head = rig["parts"]["Head"]
    col = rig["collection"]
    # Replace painted static smile texture with clean matching solid skin color
    skin_rgba = (0.96, 0.80, 0.19, 1.0)
    if aname in face_nodes:
        node, orig = face_nodes[aname]
        skin_rgba = _sample_skin_color(orig)
        node.image = _blank_skin_image(aname, skin_rgba)

    def _srgb_hex(rgba):
        # Convert linear or sRGB tuple safely to approximate hex for eyelid matching
        vals = [max(0, min(255, int(round(c * 255)))) for c in rgba[:3]]
        return "#{:02x}{:02x}{:02x}".format(*vals)

    skin_m = bpy.data.materials.new(f"{aname}_lid_mat")
    skin_m.use_nodes = True
    b = next(n for n in skin_m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = skin_rgba
    b.inputs["Roughness"].default_value = 0.48

    white_m = bsets.mat(f"{aname}_sclera", "#f7fbff", 0.25)
    pupil_m = bsets.mat(f"{aname}_pupil", "#11161f", 0.12)
    glint_m = bsets.emit_mat(f"{aname}_glint", "#ffffff", 2.0)
    brow_m = bsets.mat(f"{aname}_brow", "#1a1e26", 0.45)
    mouth_m = bsets.mat(f"{aname}_mouth", "#1e0d12", 0.65)
    tooth_m = bsets.mat(f"{aname}_teeth", "#f8fafc", 0.30)

    # Slight downward shift for hero_bucket / hero_bucket_yu so animated brows/eyes clear the bucket hat brim!
    dz = -0.095 if (avatar_name in ("hero_bucket", "hero_bucket_yu") or aname == "hero") else -0.005
    # R6 head cylinder radius = 0.5989 -> seat base at 0.595 so back half embeds cleanly inside head
    # with ZERO air gap even in strict 90-degree side profiles!
    R_SURF = 0.595

    def _surf_y(x):
        return math.sqrt(max(0.05, R_SURF * R_SURF - x * x))

    root = bpy.data.objects.new(f"{aname}_facerig", None)
    col.objects.link(root)
    root.parent = head
    root.location = (0.0, 0.0, dz)

    eyes = []
    for side, sx in (("L", -0.185), ("R", 0.185)):
        ey_y = _surf_y(sx)
        yaw = -math.asin(max(-0.8, min(0.8, sx / R_SURF)))
        epiv = bpy.data.objects.new(f"{aname}_eye_{side}", None)
        col.objects.link(epiv)
        epiv.parent = root
        epiv.location = (sx, ey_y, 0.095)
        epiv.rotation_euler = (0.0, 0.0, yaw)

        sclera = _face_part(f"{aname}_scl_{side}", epiv, col, "sphere", (0.20, 0.022, 0.23), (0.0, 0.005, 0.0), white_m)
        pupil_piv = bpy.data.objects.new(f"{aname}_pup_{side}", None)
        col.objects.link(pupil_piv)
        pupil_piv.parent = epiv
        pupil_piv.location = (0.0, 0.011, 0.0)
        pupil = _face_part(f"{aname}_pdot_{side}", pupil_piv, col, "sphere", (0.105, 0.018, 0.135), (0.0, 0.0, 0.0), pupil_m)
        glint = _face_part(f"{aname}_gl_{side}", pupil_piv, col, "sphere", (0.036, 0.012, 0.036), (0.028, 0.006, 0.035), glint_m)
        # Eyelid cap hugs the sclera closely (no hover gap from side angles)
        lid = _face_part(f"{aname}_lid_{side}", epiv, col, "box", (0.215, 0.024, 0.24), (0.0, 0.008, 0.13), skin_m)
        brow = _face_part(f"{aname}_br_{side}", epiv, col, "box", (0.23, 0.024, 0.056), (0.0, 0.011, 0.165), brow_m)
        eyes.append(dict(sx=sx, sclera=sclera, pupil_piv=pupil_piv, pupil=pupil, glint=glint, lid=lid, brow=brow, sign=-1 if side == "L" else 1))

    # 3D articulated mouth + tooth strip flush onto front cylinder surface (no air gap in profile!)
    mpiv = bpy.data.objects.new(f"{aname}_mpiv", None)
    col.objects.link(mpiv)
    mpiv.parent = root
    mpiv.location = (0.0, _surf_y(0.0) + 0.004, -0.175)
    mouth_bg = _face_part(f"{aname}_mbg", mpiv, col, "sphere", (0.29, 0.024, 0.11), (0.0, 0.004, 0.0), mouth_m)
    teeth = _face_part(f"{aname}_mth", mpiv, col, "box", (0.19, 0.014, 0.038), (0.0, 0.009, 0.026), tooth_m)

    # Random deterministic blink phase per actor (blinks every 2.2 - 3.9 s!)
    rng_a = random.Random(sum(ord(c) for c in aname) * 131 + 17)
    FACE_RIGS[aname] = dict(
        eyes=eyes,
        mpiv=mpiv,
        mouth_bg=mouth_bg,
        teeth=teeth,
        blink_period=rng_a.uniform(2.3, 3.8),
        blink_offset=rng_a.uniform(0.0, 2.2),
        gaze_phase=rng_a.uniform(0.0, 6.28),
        is_hero=(aname == HERO_NAME),
    )


if FACE_3D:
    for aname, rig in rigs.items():
        _build_3d_face(aname, rig, ALL_ACTORS.get(aname, ""))
    print(f"FACE_3D articulated rigs built for {len(FACE_RIGS)} actors")

# ------------------------------------------------------------------ hand props, belly, bugs, holes
HELD = {}
BELLY = {}
HOLES = {}
HOLE_Z = {}


def _hand_item(kind, arm):
    def bx(name, size, loc, color, emit=0.0):
        me = bpy.data.meshes.new(name)
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        me.materials.append(bsets.emit_mat(name, color, emit) if emit else bsets.mat(name, color, 0.35))
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        ob.parent = arm
        ob.location = loc
        return ob
    if kind not in ("phone", "camera"):
        import proplib
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "core"))
        import propinfo
        loc, rot = propinfo.grip(kind)
        root = proplib.build(kind, parent=arm)
        root.location = loc
        root.rotation_euler = tuple(math.radians(a) for a in rot)
        return [root] + list(root.children_recursive)
    if kind == "phone":
        return [bx("phone", (0.55, 0.12, 0.95), (0, 0.18, -1.2), "#15161a"),
                bx("phone_screen", (0.45, 0.03, 0.8), (0, 0.11, -1.2), "#7dd3fc", 1.2),
                bx("phone_case", (0.58, 0.06, 0.98), (0, 0.26, -1.2), "#f472b6")]
    return [bx("camera_body", (1.0, 0.6, 0.65), (-0.3, 0.45, -1.15), "#2b2d33"),
            bx("camera_lens", (0.45, 0.45, 0.45), (-0.3, 0.9, -1.15), "#111111"),
            bx("camera_ring", (0.5, 0.06, 0.5), (-0.3, 1.12, -1.15), "#c0c4cc"),
            bx("camera_flash", (0.3, 0.1, 0.18), (-0.55, 0.78, -0.8), "#f8fafc", 0.6)]


def _build_segment_extras():
    HELD.clear()
    BELLY.clear()
    HOLES.clear()
    for aname, items in (data.get("held") or {}).items():
        if aname not in rigs:
            continue
        arm = rigs[aname]["parts"].get("Right Arm")
        if arm is None:
            continue
        for kind, t0, t1 in items:
            HELD.setdefault(aname, []).append((_hand_item(kind, arm), t0, t1))

    for aname, rig in rigs.items():
        if any("girth" in fr["actors"].get(aname, {}) for fr in frames[:: max(1, len(frames) // 40)] + frames[-1:]):
            tor = rig["parts"]["Torso"]
            shell = bpy.data.objects.new(tor.name + "_belly", tor.data)
            scene.collection.objects.link(shell)
            shell.parent = rig["joints"]["Torso"]
            shell.location = tor.location
            shell.rotation_euler = tor.rotation_euler
            shell.hide_render = True
            BELLY[aname] = shell
            if shell.name not in rig["collection"].objects:
                rig["collection"].objects.link(shell)

    if (not IS_SR_SET) and SET_NAME not in ("ny_abyss",):
        for aname in rigs:
            if any(fr["actors"].get(aname, {}).get("loc", (0, 0, 0))[2] < -0.08 for fr in frames):
                _make_hole(aname)


def _make_hole(aname):
    rng = random.Random(hash(aname) & 0xffff)
    root = bpy.data.objects.new(aname + "_hole", None)
    scene.collection.objects.link(root)
    pit = bpy.data.meshes.new("pit")
    n, R = 20, 1.0
    vs = [(0.0, 0.0, 0.0)] + [(R * math.cos(2 * math.pi * k / n) * rng.uniform(0.9, 1.1),
                                R * math.sin(2 * math.pi * k / n) * rng.uniform(0.9, 1.1), 0.0) for k in range(n)]
    fs = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    pit.from_pydata(vs, [], fs)
    pit.materials.append(bsets.mat("pit", "#1b1512", 0.95))
    po = bpy.data.objects.new("pit", pit)
    scene.collection.objects.link(po)
    po.parent = root
    po.location = (0, 0, 0.03)
    objs = [po]
    rim = [bsets.mat("rim_a", "#8a7f78", 0.85), bsets.mat("rim_b", "#5c534d", 0.85)]
    for k in range(14):
        a = 2 * math.pi * k / 14 + rng.uniform(-0.15, 0.15)
        me = bpy.data.meshes.new("chunk")
        sx, sy, sz = rng.uniform(0.18, 0.32), rng.uniform(0.12, 0.22), rng.uniform(0.06, 0.12)
        v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
        f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(v, [], f)
        me.materials.append(rng.choice(rim))
        c = bpy.data.objects.new("chunk", me)
        scene.collection.objects.link(c)
        c.parent = root
        r = 1.05 + rng.uniform(-0.05, 0.12)
        c.location = (r * math.cos(a), r * math.sin(a), 0.07)
        c.rotation_euler = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), a)
        objs.append(c)
    HOLES[aname] = (root, objs)

GROUND = {}


def _ground_z(x, y):
    key = (round(x * 4), round(y * 4))
    if key in GROUND:
        return GROUND[key]
    dg = bpy.context.evaluated_depsgraph_get()
    rig_objs = {o.name for r in rigs.values() for o in r["collection"].objects}
    best = 0.0
    for dx, dy in ((1.9, 0), (-1.9, 0), (0, 1.9), (0, -1.9)):
        ok, loc, _n, _i, ob, _m = scene.ray_cast(dg, (x + dx, y + dy, 0.6), (0, 0, -1), distance=1.2)
        if ok and ob is not None and ob.name not in rig_objs and not ob.name.startswith(("pit", "chunk")):
            best = max(best, loc[2])
    GROUND[key] = best
    return best


face_imgs = {}


def face_image(fname, avatar_dir=None):
    if not fname:
        return None
    norm_av = os.path.normpath(avatar_dir).replace("\\", "/") if avatar_dir else ""
    if "/clips/" in norm_av:
        norm_av = ""
        avatar_dir = None
    av_base = os.path.basename(norm_av) if norm_av else ""
    use_anime = IS_YU_SET or (IS_SR_SET and SR_FACE_SOURCE == "soovwrld") or (av_base in ("hero_bucket_yu", "maya", "father"))
    key = (av_base if use_anime else (avatar_dir or ""), fname)
    if key not in face_imgs:
        p = ""
        if use_anime and os.path.isdir(ANIME_FACES):
            stem = "blink" if str(fname).endswith("_blink") else str(fname)
            cand = os.path.join(ANIME_FACES, stem + ".png")
            if os.path.exists(cand):
                p = cand
        if not p and avatar_dir:
            cand = os.path.join(avatar_dir, "faces", str(fname) + ".png")
            if os.path.exists(cand):
                p = cand
        if not p:
            p = os.path.join(FACES, str(fname) + ".png")
        face_imgs[key] = bpy.data.images.load(p, check_existing=True) if os.path.exists(p) else None
    return face_imgs[key]


# ------------------------------------------------------------------ compositor: Fog Glow + full-color grade + Vignette
def build_compositor(lk):
    mist_cfg = lk.get("mist") if (IS_YU_SET or IS_SR_SET) else None
    if mist_cfg:
        try:
            scene.view_layers[0].use_pass_mist = True
        except Exception:
            pass

    use_scene_tree = hasattr(scene, "use_nodes") and hasattr(scene, "node_tree")
    if use_scene_tree:
        scene.use_nodes = True
        ng = scene.node_tree
        ng.nodes.clear()
        out_node_type = "CompositorNodeComposite"
    else:
        ng = bpy.data.node_groups.new("bounce_comp", "CompositorNodeTree")
        try:
            ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        except Exception:
            pass
        out_node_type = "NodeGroupOutput"

    N, L = ng.nodes, ng.links.new
    rl = N.new("CompositorNodeRLayers")
    cur = rl.outputs["Image"]

    # Fast Mist Pass replacing slow Principled Volume / Volume Scatter on yu_* & sr_* sets
    if mist_cfg and "Mist" in rl.outputs:
        try:
            scene.view_layers[0].use_pass_mist = True
            if scene.world is not None:
                scene.world.mist_settings.use_mist = True
                scene.world.mist_settings.start = float(mist_cfg.get("start", 14.0))
                scene.world.mist_settings.depth = float(mist_cfg.get("depth", 46.0))
                scene.world.mist_settings.falloff = "QUADRATIC"
            mc = rbx_import.lin(tuple(int(str(mist_cfg.get("color", "#c8d6e8")).lstrip("#")[j:j + 2], 16) / 255.0 for j in (0, 2, 4)))
            try:
                m_fac = N.new("CompositorNodeMath")
            except Exception:
                m_fac = N.new("ShaderNodeMath")
            m_fac.operation = "MULTIPLY"
            m_fac.inputs[1].default_value = float(mist_cfg.get("fac", 0.24))
            L(rl.outputs["Mist"], m_fac.inputs[0])

            try:
                m_mix = N.new("CompositorNodeMixRGB")
                m_mix.blend_type = "MIX"
                m_mix.inputs[2].default_value = (mc[0], mc[1], mc[2], 1.0)
                L(m_fac.outputs[0], m_mix.inputs["Fac"])
                L(cur, m_mix.inputs[1])
                cur = m_mix.outputs["Image"]
            except Exception:
                m_mix = N.new("ShaderNodeMix")
                m_mix.data_type = "RGBA"
                m_mix.blend_type = "MIX"
                m_mix.inputs[7].default_value = (mc[0], mc[1], mc[2], 1.0)
                L(m_fac.outputs[0], m_mix.inputs[0])
                L(cur, m_mix.inputs[6])
                cur = m_mix.outputs[2]
        except Exception as _me:
            print(f"[!] Mist compositor pass skipped: {_me}", flush=True)

    if (IS_YU_SET or IS_SR_SET) and scene.world is not None and scene.world.use_nodes:
        # Guarantee zero heavy Principled Volume / Volume Scatter shaders in World
        for _wn in list(scene.world.node_tree.nodes):
            if _wn.type in ("VOLUME_SCATTER", "VOLUME_ABSORPTION", "VOLUME_PRINCIPLED"):
                scene.world.node_tree.nodes.remove(_wn)

    if lk.get("exposure") and not CINEMATIC:
        ex = N.new("CompositorNodeExposure")
        ex.inputs["Exposure"].default_value = lk["exposure"]
        L(cur, ex.inputs["Image"])
        cur = ex.outputs["Image"]

    # Bloom / Fog Glow (lamps, windows, vending glow, headlights, yellow umbrella)
    bloom_str = lk.get("bloom", 0.30) if (IS_YU_SET or IS_SR_SET) else (0.38 if CINEMATIC else lk.get("bloom", 0.0))
    if bloom_str > 0.0:
        g = N.new("CompositorNodeGlare")
        thresh = lk.get("bloom_threshold", 0.84) if (IS_YU_SET or IS_SR_SET) else (0.82 if CINEMATIC else lk.get("bloom_threshold", 0.9))
        size_f = lk.get("bloom_size", 0.56) if (IS_YU_SET or IS_SR_SET) else (0.62 if CINEMATIC else lk.get("bloom_size", 0.55))
        qual_title = "Low" if CINEMATIC_EEVEE else ("High" if final else "Medium")
        if "Type" in g.inputs:
            # Blender 5.x socket-based CompositorNodeGlare
            g.inputs["Type"].default_value = "Fog Glow" if CINEMATIC else "Bloom"
            try:
                g.inputs["Quality"].default_value = qual_title
            except Exception:
                pass
            g.inputs["Threshold"].default_value = thresh
            g.inputs["Smoothness"].default_value = 0.35
            g.inputs["Strength"].default_value = bloom_str
            g.inputs["Size"].default_value = size_f
        else:
            # Blender 4.x attribute-based CompositorNodeGlare
            try:
                g.glare_type = "FOG_GLOW" if CINEMATIC else "BLOOM"
            except Exception:
                g.glare_type = "FOG_GLOW"
            try:
                g.quality = qual_title.upper()
            except Exception:
                pass
            g.threshold = float(thresh)
            g.size = int(max(1, min(9, round(float(size_f) * 9.0))))
            g.mix = max(-1.0, min(1.0, float(bloom_str) * 2.0 - 1.0))
        L(cur, g.inputs["Image"])
        cur = g.outputs["Image"]

    if CINEMATIC:
        # Keep rich full-color vibrancy under AgX High Contrast (never B&W!)
        # Note: Vignette was moved out of Blender's CPU CompositorNodeBlur (158x230 / 237x345 kernel
        # cost ~30% of every frame!) into single-pass FFmpeg Step 7 where it costs ~0 ms.
        hs = N.new("CompositorNodeHueSat")
        hs.inputs["Saturation"].default_value = 1.08 if IS_SR_SET else (1.14 if IS_YU_SET else 1.20)
        hs.inputs["Value"].default_value = 1.04 if IS_SR_SET else (1.06 if IS_YU_SET else 1.08)
        L(cur, hs.inputs["Image"])
        cur = hs.outputs["Image"]
    else:
        to = N.new("CompositorNodeConvertColorSpace")
        to.from_color_space, to.to_color_space = "Linear Rec.709", "sRGB"
        L(cur, to.inputs["Image"])
        cur = to.outputs["Image"]
        if abs(lk.get("sat", 1.0) - 1.0) > 1e-3:
            hs = N.new("CompositorNodeHueSat")
            hs.inputs["Saturation"].default_value = lk["sat"]
            L(cur, hs.inputs["Image"])
            cur = hs.outputs["Image"]
        if abs(lk.get("contrast", 0.0)) > 1e-3:
            bc = N.new("CompositorNodeBrightContrast")
            bc.inputs["Contrast"].default_value = 100.0 * lk["contrast"]
            L(cur, bc.inputs["Image"])
            cur = bc.outputs["Image"]
        lift = lk.get("lift") or (0, 0, 0)
        if any(abs(v) > 1e-4 for v in lift):
            try:
                if use_scene_tree:
                    raise RuntimeError("prefer CompositorNodeMixRGB in 4.x compositor")
                mx = N.new("ShaderNodeMix")
                mx.data_type = "RGBA"
                mx.blend_type = "ADD"
                mx.inputs[0].default_value = 1.0
                L(cur, mx.inputs[6])
                mx.inputs[7].default_value = (lift[0], lift[1], lift[2], 1.0)
                cur = mx.outputs[2]
            except Exception:
                mx = N.new("CompositorNodeMixRGB")
                mx.blend_type = "ADD"
                mx.inputs["Fac"].default_value = 1.0
                L(cur, mx.inputs[1])
                mx.inputs[2].default_value = (lift[0], lift[1], lift[2], 1.0)
                cur = mx.outputs["Image"]
        back = N.new("CompositorNodeConvertColorSpace")
        back.from_color_space, back.to_color_space = "sRGB", "Linear Rec.709"
        L(cur, back.inputs["Image"])
        cur = back.outputs["Image"]

    out = N.new(out_node_type)
    L(cur, out.inputs[0])
    if not use_scene_tree:
        scene.compositing_node_group = ng
    try:
        scene.render.use_compositing = True
    except Exception:
        pass
    if (not SAFE_EEVEE) and (os.environ.get("COMP_GPU", "0").strip().lower() in ("1", "true", "yes", "on")):
        try:
            scene.render.compositor_device = "GPU"
        except Exception:
            pass
    else:
        try:
            scene.render.compositor_device = "CPU"
        except Exception:
            pass


build_compositor(LOOK)


# ------------------------------------------------------------------ DOF & Camera
def cam_quat(pos, target, roll):
    d = Vector(target) - Vector(pos)
    q = d.to_track_quat("-Z", "Y")
    q = q @ Euler((0, 0, math.radians(roll))).to_quaternion()
    return q


def _interp(table, h):
    if h >= table[0][0]:
        return table[0][1]
    for (h0, p0), (h1, p1) in zip(table, table[1:]):
        if h >= h1:
            u = (h0 - h) / (h0 - h1)
            return p0 + (p1 - p0) * u
    return table[-1][1]


def auto_fstop(D, fov_deg, px540, behind=12.0):
    if px540 <= 0.05:
        return 0.0
    f = 12.0 / math.tan(math.radians(fov_deg) / 2)
    Dm, Db = D * 1000.0, (D + behind) * 1000.0
    coc_mm = px540 * (RES[0] / 540.0) / RES[1] * 24.0
    N = f * f * (Db - Dm) / (coc_mm * Db * max(Dm - f, 1.0))
    return max(0.02, min(64.0, N))


dof_table = LOOK.get("dof")
use_dof = DOF > 0 or (DOF == 0 and bool(dof_table))
cam.data.dof.use_dof = use_dof
if DOF > 0:
    cam.data.dof.aperture_fstop = DOF

# ------------------------------------------------------------------ keyframes & persistent batch runner
_ACTOR_PHASE = {an: (sum(ord(c) for c in an) % 19) * 0.37 for an in rigs}
_COLD_SET = SET_NAME in ("ny_prison", "ny_abyss")


def _update_3d_face(name, st, t_now, f_idx, cam_pos):
    frg = FACE_RIGS[name]
    em = str(st.get("face") or "neutral").lower()
    EMOTION_CFG = {
        "neutral": (0.172, 0.0,   0.208, 0.85, 0.45, -0.175),
        "happy":   (0.192, -8.0,  0.218, 1.22, 0.82, -0.168),
        "worried": (0.188, 16.0,  0.188, 0.88, 0.72, -0.182),
        "shock":   (0.232, 10.0,  0.255, 0.82, 1.72, -0.185),
        "angry":   (0.132, -22.0, 0.165, 0.96, 0.62, -0.185),
        "sad":     (0.182, 22.0,  0.162, 0.88, 0.54, -0.192),
        "tired":   (0.168, 18.0,  0.068, 0.78, 0.42, -0.192),
        "squint":  (0.180, -6.0,  0.088, 1.02, 0.62, -0.174),
    }
    bz, bt, lz_base, mw, mh, mz = EMOTION_CFG.get(em, EMOTION_CFG["neutral"])

    u_blink = ((t_now + frg["blink_offset"]) % frg["blink_period"])
    blink_k = math.sin(math.pi * u_blink / 0.16) if u_blink < 0.16 else 0.0
    lz = lz_base - blink_k * (lz_base + 0.015)

    gx = 0.026 * math.sin(t_now * 0.95 + frg["gaze_phase"]) + 0.012 * math.sin(t_now * 2.4 + frg["gaze_phase"])
    gz = 0.016 * math.cos(t_now * 0.72 + frg["gaze_phase"])
    if em == "shock":
        gx *= 0.35
        gz *= 0.35
    if frg["is_hero"] and cam_pos is not None:
        hp = st["loc"]
        dx_c = cam_pos[0] - hp[0]
        dy_c = cam_pos[1] - hp[1]
        yaw_to_cam = math.atan2(-dx_c, dy_c) - st["yaw"]
        rel = max(-0.55, min(0.55, math.atan2(math.sin(yaw_to_cam), math.cos(yaw_to_cam))))
        gx += rel * 0.065

    amp = VO_ENV[f_idx] if (frg["is_hero"] and f_idx < len(VO_ENV)) else 0.0
    if em == "shock":
        m_open_h = max(mh, 1.35 + amp * 0.65)
        m_open_w = mw
    else:
        m_open_h = mh + amp * 1.15
        m_open_w = mw * (1.0 - amp * 0.12)

    vis = st.get("vis", True)
    for e in frg["eyes"]:
        e["pupil_piv"].location = (gx, 0.011, gz)
        e["lid"].location = (0.0, 0.008, lz)
        e["brow"].location = (0.0, 0.011, bz)
        _bt = 0.0 if (IS_YU_SET and em == "happy") else bt
        _b_sgn = e["sign"] if IS_YU_SET else -e["sign"]
        e["brow"].rotation_euler = (0.0, math.radians(_b_sgn * _bt), 0.0)
        sc_z = 1.16 if em == "shock" else 1.0
        e["sclera"].scale = (1.0, 1.0, max(0.2, sc_z * (1.0 - blink_k * 0.85)))
        e["pupil"].hide_render = (not vis) or blink_k > 0.72
        e["glint"].hide_render = (not vis) or blink_k > 0.72

    frg["mpiv"].location = (0.0, 0.599, mz)
    frg["mouth_bg"].scale = (m_open_w, 1.0, m_open_h)
    frg["teeth"].hide_render = (not vis) or (m_open_h < 0.72)


def _apply_dynamic_state(fr, t_now):
    # 1) Hinged Gold & Frost doors + low red velvet rope
    doors = fr.get("doors") or data.get("doors") or {}
    g_open = max(0.0, min(1.0, float(doors.get("gold", 0.0))))
    f_open = max(0.0, min(1.0, float(doors.get("frost", 0.0))))
    rope_on = bool(doors.get("rope", 0))
    if GD_HINGE_L is not None:
        GD_HINGE_L.rotation_euler = (0.0, 0.0, float(GD_HINGE_L.get("base_yaw", 0.0)) - math.radians(96.0 * g_open))
    if GD_HINGE_R is not None:
        GD_HINGE_R.rotation_euler = (0.0, 0.0, float(GD_HINGE_R.get("base_yaw", 0.0)) + math.radians(96.0 * g_open))
    if FD_HINGE is not None:
        FD_HINGE.rotation_euler = (0.0, 0.0, float(FD_HINGE.get("base_yaw", 0.0)) + math.radians(102.0 * f_open))
    if GD_PORTAL_LT is not None and GD_PORTAL_LT.type == "LIGHT":
        GD_PORTAL_LT.data.energy = 120.0 + 1300.0 * g_open
    if GD_SPILL is not None and GD_SPILL.type == "LIGHT":
        GD_SPILL.data.energy = 960.0 + 680.0 * g_open
    if FD_PORTAL_LT is not None and FD_PORTAL_LT.type == "LIGHT":
        FD_PORTAL_LT.data.energy = 140.0 + 1350.0 * f_open
    if FD_SPILL is not None and FD_SPILL.type == "LIGHT":
        FD_SPILL.data.energy = 860.0 + 620.0 * f_open
    for ro in DYN_ROPE_OBJS:
        ro.hide_render = not rope_on

    # 2) Dynamic prison wall v1 (30. LEO) vs v2 (31. SAM)
    wall_v = int(fr.get("wall_v", data.get("wall_v", 1)))
    for wo in DYN_WALL_V1:
        wo.hide_render = (wall_v != 1)
    for wo in DYN_WALL_V2:
        wo.hide_render = (wall_v != 2)

    # 3) Dynamic ceiling crack & soft golden shafts (Day 365)
    beam_val = float(fr.get("beam", data.get("beam", LOOK.get("beam", 0.0))))
    beam_on = beam_val > 0.1
    for bo in DYN_BEAM_OBJS:
        bo.hide_render = not beam_on
        if bo.type == "LIGHT":
            bo.data.energy = float(bo.get("base_energy", 900.0)) * min(1.3, beam_val)
    if HERO_RIM is not None and SET_NAME == "ny_prison":
        _rc = "#ffd58a" if beam_on else "#9bd8ff"
        HERO_RIM.data.color = rbx_import.lin(tuple(int(_rc.lstrip("#")[j:j + 2], 16) / 255.0 for j in (0, 2, 4)))

    # 4) Gradual prison cold/dark arc across Day 1 -> Day 300
    if PR_COLD_LIGHTS:
        dp = max(0.0, min(1.0, float(fr.get("day_prog", data.get("day_prog", 0.0)))))
        dim_k = 1.0 - 0.56 * dp
        for lo, base_e, base_c in PR_COLD_LIGHTS:
            lo.data.energy = base_e * dim_k
            lo.data.color = (base_c[0] * (1.0 - 0.35 * dp), base_c[1] * (1.0 - 0.18 * dp), min(1.0, base_c[2] * (1.0 + 0.08 * dp)))

    # 5) Toggleable fireworks (1 batch launch for ALL ny_square beats!)
    fw_on = float(fr.get("fw", data.get("fw", LOOK.get("fireworks", 1.0)))) > 0.1
    for fo in DYN_FW_OBJS:
        fo.hide_render = not fw_on

    # 6) Hero raised scarf (+ auto-hide white jacket zipper so zero clipping!), frost, spikes, mist, cocoa, delicate breath
    scarf_on = bool(fr.get("scarf_up", data.get("scarf_up", False)))
    hero_vis = bool((fr.get("actors") or {}).get("hero", {}).get("vis", True)) and ("hero" in (fr.get("actors") or {}))
    for so in HERO_SCARF:
        so.hide_render = not (scarf_on and hero_vis)
        so.hide_viewport = not (scarf_on and hero_vis)
    for zo in HERO_ZIPS:
        zo.hide_render = scarf_on or (not hero_vis)
        zo.hide_viewport = scarf_on or (not hero_vis)
    for co in HERO_COLLARS:
        co.hide_render = scarf_on or (not hero_vis)
        co.hide_viewport = scarf_on or (not hero_vis)

    frost_lvl = float(fr.get("frost", data.get("frost", 0.0)))
    for fob in HERO_FROST_OBJS:
        fmin = float(fob.get("frost_min", 0.4))
        fob.hide_render = not (hero_vis and frost_lvl >= fmin)

    spikes_on = bool(fr.get("spikes", data.get("spikes", False)))
    for spob in HERO_SPIKES:
        spob.hide_render = not (hero_vis and spikes_on)

    for mo in DYN_MIST_OBJS:
        mo.hide_render = (f_open <= 0.12)

    fg_req = fr.get("fg_layer", data.get("fg_layer"))
    fg_key = fg_req.get("preset") if isinstance(fg_req, dict) else (str(fg_req) if fg_req else "")
    for _fk, _fob in FG_LAYER_OBJS.items():
        _show_fg = (_fk == fg_key)
        _fob.hide_render = not _show_fg
        _fob.hide_viewport = not _show_fg

    if SIDE_KEY_LIGHT is not None and HERO_NAME in (fr.get("actors") or {}):
        _kl = fr.get("key_light", data.get("key_light")) or {}
        _side = float(_kl.get("side", 1.0)) if isinstance(_kl, dict) else (-1.0 if str(_kl) == "left" else 1.0)
        _hp = Vector(fr["actors"][HERO_NAME]["loc"]) + Vector((0.0, 0.0, 3.0))
        _cp = Vector(fr["cam"]["pos"])
        _to_cam = _cp - _hp
        _to_cam.z = 0.0
        _fwd = _to_cam.normalized() if _to_cam.length > 0.05 else Vector((0.0, 1.0, 0.0))
        _right = Vector((_fwd.y, -_fwd.x, 0.0))
        _kl_pos = _hp + _fwd * 3.8 + _right * (5.8 * _side) + Vector((0.0, 0.0, 3.2))
        SIDE_KEY_LIGHT.location = _kl_pos
        SIDE_KEY_LIGHT.rotation_euler = (_hp - _kl_pos).to_track_quat("-Z", "Y").to_euler()
        if isinstance(_kl, dict) and "energy" in _kl:
            SIDE_KEY_LIGHT.data.energy = float(_kl["energy"])

    g_flash = float(fr.get("gold_flash", 0.0))
    if g_flash > 0.01 and GD_PORTAL_LT is not None and GD_PORTAL_LT.type == "LIGHT":
        GD_PORTAL_LT.data.energy += 2200.0 * g_flash
    if g_flash > 0.01 and GD_SPILL is not None and GD_SPILL.type == "LIGHT":
        GD_SPILL.data.energy += 1400.0 * g_flash

    held_mugs = set(fr.get("mugs", data.get("mugs", [])))
    for an, grp in COCOA_MUGS.items():
        avis = bool((fr.get("actors") or {}).get(an, {}).get("vis", True)) and (an in (fr.get("actors") or {}))
        show_m = avis and (an in held_mugs)
        for mo in grp:
            mo.hide_render = not show_m

    if IS_YU_SET:
        # 1) Yellow umbrella anchor prop (open canopy w/ crooked smiley OR closed folded bundle in hand)
        umb_cfg = fr.get("umbrella", data.get("umbrella"))
        if YU_UMB_ROOT is not None and YU_UMB_OPEN is not None and YU_UMB_CLOSED is not None:
            show_u = bool(umb_cfg) and umb_cfg.get("vis", True) if isinstance(umb_cfg, dict) else bool(umb_cfg)
            if show_u:
                uc = umb_cfg if isinstance(umb_cfg, dict) else {"mode": "open", "holder": "hero"}
                umode = str(uc.get("mode", "open"))
                is_open = (umode == "open") or (float(uc.get("open", 1.0 if umode == "open" else 0.0)) > 0.5)
                if "pos" in uc:
                    YU_UMB_ROOT.location = uc["pos"]
                    YU_UMB_ROOT.rotation_euler = tuple(math.radians(a) for a in uc.get("rot", (0.0, 0.0, 0.0)))
                else:
                    hname = uc.get("holder", "hero")
                    hst = (fr.get("actors") or {}).get(hname)
                    if hst is not None:
                        hx, hy, hz = hst["loc"]
                        hyaw = float(hst.get("yaw", 0.0))
                        off = uc.get("offset", (0.65, 0.35, 3.05) if is_open else (0.95, 0.65, 1.85))
                        sy_w, cy_w = math.sin(hyaw), math.cos(hyaw)
                        wx = hx + off[0] * cy_w - off[1] * sy_w
                        wy = hy + off[0] * sy_w + off[1] * cy_w
                        wz = hz + off[2]
                        YU_UMB_ROOT.location = (wx, wy, wz)
                        er = uc.get("rot", (6.0, -8.0, 0.0) if is_open else (-52.0, 8.0, 12.0))
                        YU_UMB_ROOT.rotation_euler = (math.radians(er[0]), math.radians(er[1]), hyaw + math.radians(er[2]))
                YU_UMB_OPEN.hide_render = not is_open
                YU_UMB_OPEN.hide_viewport = not is_open
                is_crooked = bool(uc.get("crooked", fr.get("umbrella_crooked", False)))
                for ch in YU_UMB_OPEN.children_recursive:
                    if ch.name == "yu_umb_crooked_rib":
                        hide_ch = not (is_open and is_crooked)
                    else:
                        hide_ch = not is_open
                    ch.hide_render = hide_ch
                    ch.hide_viewport = hide_ch
                YU_UMB_CLOSED.hide_render = is_open
                YU_UMB_CLOSED.hide_viewport = is_open
                for ch in YU_UMB_CLOSED.children_recursive:
                    ch.hide_render = is_open
                    ch.hide_viewport = is_open
            else:
                for grp_o in (YU_UMB_OPEN, YU_UMB_CLOSED):
                    grp_o.hide_render = True
                    grp_o.hide_viewport = True
                    for ch in grp_o.children_recursive:
                        ch.hide_render = True
                        ch.hide_viewport = True
        # 2) Blinking porch light & hinged front door
        pl_on = float(fr.get("porch_light", data.get("porch_light", 1.0)))
        for plo in DYN_PORCH_LT:
            if plo.type == "LIGHT":
                plo.data.energy = float(plo.get("base_energy", 760.0)) * max(0.0, pl_on)
            else:
                plo.hide_render = (pl_on <= 0.08)
                plo.hide_viewport = (pl_on <= 0.08)
        if YU_DOOR_HINGE is not None:
            d_open = max(0.0, min(1.0, float(fr.get("porch_door", data.get("porch_door", 0.0)))))
            YU_DOOR_HINGE.rotation_euler = (0.0, 0.0, float(YU_DOOR_HINGE.get("base_yaw", 0.0)) - math.radians(78.0 * d_open))
        # 3) Falling/stolen cafe fry keyed to trigger_word (hidden when not active!)
        fry_raw = fr.get("fry_drop", data.get("fry_drop"))
        fry_on = fry_raw is not None
        fry_t = float(fry_raw or 0.0)
        for fro in DYN_FRY_DROP:
            fro.hide_render = not fry_on
            fro.hide_viewport = not fry_on
            if fry_on:
                fro.location = (0.08 + fry_t * 0.25, -1.42 + fry_t * 0.18, 3.65 - fry_t * 1.18)
                fro.rotation_euler = (math.radians(25.0 + fry_t * 95.0), math.radians(18.0 + fry_t * 45.0), 0.0)
        # 4) Rain drift & visibility
        rain_on = bool(fr.get("rain_vis", data.get("rain_vis", True)))
        for rno in DYN_RAIN_OBJS:
            rno.hide_render = not rain_on
            rno.hide_viewport = not rain_on
            if rain_on:
                rno.location = (0.0, 0.0, -((t_now * 5.2) % 2.4))
        # 5) 3D glowing tears ONLY at memorial (RULES.md: never in street/cafe!)
        cry_req = bool(fr.get("tears", fr.get("cry", data.get("tears", data.get("cry", False)))))
        cry_on = cry_req and (SET_NAME == "yu_memorial")
        f_vis = bool((fr.get("actors") or {}).get("father", {}).get("vis", True)) and ("father" in (fr.get("actors") or {}))
        for tro in FATHER_TEARS:
            tro.hide_render = not (cry_on and f_vis)
            tro.hide_viewport = not (cry_on and f_vis)
            if cry_on and f_vis:
                drop = (t_now * 0.18) % 0.16
                tro.location = (tro.location.x, tro.location.y, -0.02 - drop)
        h_vis = bool((fr.get("actors") or {}).get(HERO_NAME or "hero", {}).get("vis", True)) and ((HERO_NAME or "hero") in (fr.get("actors") or {}))
        for tro in HERO_TEARS:
            tro.hide_render = not (cry_on and h_vis)
            tro.hide_viewport = not (cry_on and h_vis)
            if cry_on and h_vis:
                drop = (t_now * 0.18) % 0.16
                tro.location = (tro.location.x, tro.location.y, -0.04 - drop)

    if IS_SR_SET:
        # 1) Warm cocoa can + rising subtle steam wisps
        can_cfg = fr.get("cocoa_can", data.get("cocoa_can"))
        if SR_CAN_ROOT is not None:
            can_vis = bool(can_cfg.get("vis", True)) if isinstance(can_cfg, dict) else bool(can_cfg)
            SR_CAN_ROOT.hide_render = not can_vis
            SR_CAN_ROOT.hide_viewport = not can_vis
            for _ch in SR_CAN_ROOT.children_recursive:
                _is_st = _ch.get("steam_idx") is not None
                _show_st = can_vis and ((not _is_st) or bool(can_cfg.get("steam", True) if isinstance(can_cfg, dict) else True))
                _ch.hide_render = not _show_st
                _ch.hide_viewport = not _show_st
            if can_vis and isinstance(can_cfg, dict):
                try:
                    bpy.context.view_layer.update()
                except Exception:
                    pass
                cmode = str(can_cfg.get("mode", "hand"))
                if "pos" in can_cfg:
                    SR_CAN_ROOT.location = tuple(float(v) for v in can_cfg["pos"])
                    SR_CAN_ROOT.rotation_euler = tuple(math.radians(float(v)) for v in can_cfg.get("rot", (0, 0, 0)))
                elif cmode == "cheek" and "hana" in rigs and rigs["hana"]["parts"].get("Head") is not None:
                    hhd = rigs["hana"]["parts"]["Head"]
                    # Press right beside Hana's right cheek gently
                    wpos = hhd.matrix_world @ Vector((0.68, 0.20, -0.04))
                    SR_CAN_ROOT.location = wpos
                    SR_CAN_ROOT.rotation_euler = (math.radians(14.0), math.radians(-18.0), 0.0)
                elif cmode == "hana_hands" and "hana" in rigs:
                    _hparts = rigs["hana"]["parts"]
                    _la = _hparts.get("Left Arm")
                    _ra = _hparts.get("Right Arm")
                    if _la is not None and _ra is not None:
                        _p_l = _la.matrix_world @ Vector((0.0, 0.0, -0.76))
                        _p_r = _ra.matrix_world @ Vector((0.0, 0.0, -0.76))
                        SR_CAN_ROOT.location = 0.5 * (_p_l + _p_r) + Vector((0.0, 0.0, -0.02))
                        SR_CAN_ROOT.rotation_euler = (math.radians(6.0), 0.0, 0.0)
                    elif _hparts.get("Torso") is not None:
                        SR_CAN_ROOT.location = _hparts["Torso"].matrix_world @ Vector((0.0, 1.35, -0.10))
                        SR_CAN_ROOT.rotation_euler = (math.radians(8.0), 0.0, 0.0)
                else:
                    hname = str(can_cfg.get("holder", "ren"))
                    if hname in rigs and rigs[hname]["parts"].get("Right Arm") is not None:
                        arm_ob = rigs[hname]["parts"]["Right Arm"]
                        off = Vector(tuple(float(v) for v in can_cfg.get("offset", (0.04, 0.34, -0.78))))
                        SR_CAN_ROOT.location = arm_ob.matrix_world @ off
                        SR_CAN_ROOT.rotation_euler = tuple(math.radians(float(v)) for v in can_cfg.get("rot", (12.0, 0.0, 0.0)))
                for sob in SR_CAN_STEAM:
                    si = int(sob.get("steam_idx", 0))
                    ph_s = ((t_now * 0.65 + si * 0.33) % 1.0)
                    sob.location = (0.04 * math.sin(t_now * 2.4 + si), 0.03 * math.cos(t_now * 1.9 + si), 0.28 + ph_s * 0.55)
                    sc_s = 0.55 + 0.65 * math.sin(ph_s * math.pi)
                    sob.scale = (sc_s, sc_s, sc_s * 1.25)

        # 2) Distant approaching bus + warm headlights in Seg 05
        bus_cfg = fr.get("bus_approach", data.get("bus_approach"))
        if SR_BUS_ROOT is not None:
            bvis = bool(bus_cfg.get("vis", False)) if isinstance(bus_cfg, dict) else bool(bus_cfg)
            SR_BUS_ROOT.hide_render = not bvis
            SR_BUS_ROOT.hide_viewport = not bvis
            for _ch in SR_BUS_ROOT.children_recursive:
                _ch.hide_render = not bvis
                _ch.hide_viewport = not bvis
            if bvis and isinstance(bus_cfg, dict):
                SR_BUS_ROOT.location = (float(bus_cfg.get("x", -34.0)), float(bus_cfg.get("y", 4.2)), 0.0)
                ek = float(bus_cfg.get("energy", 1.0))
                for blo, base_e in SR_BUS_LIGHTS:
                    blo.data.energy = base_e * ek

        # 3) Gentle drifting 3D snow particles
        for sn_ob in SR_SNOW_BATCHES:
            bi = int(sn_ob.get("snow_batch", 0))
            dz = -((t_now * 1.35 + bi * 3.0) % 6.0) + 1.5
            dx = 0.35 * math.sin(t_now * 0.8 + bi * 2.1)
            sn_ob.location = (dx, 0.0, dz)

    breath_actors = set(fr.get("breath", data.get("breath", [])))
    for an, bob in BREATH_PUFFS.items():
        avis = bool((fr.get("actors") or {}).get(an, {}).get("vis", True)) and (an in (fr.get("actors") or {}))
        if not (avis and an in breath_actors):
            bob.hide_render = True
            continue
        cyc = (t_now + _ACTOR_PHASE.get(an, 0.0)) % 2.8
        if cyc < 1.0:
            u = cyc / 1.0
            bob.hide_render = False
            sc = 0.45 + 0.55 * math.sin(u * math.pi)
            bob.scale = (sc, sc * 1.15, sc * 0.8)
            bob.location = (0.24 + u * 0.34, 0.94 + u * 0.52, -0.34 + u * 0.12)
        else:
            bob.hide_render = True


def _apply_frame(scn, *_):
    i = max(0, min(len(frames) - 1, scn.frame_current - 1))
    fr = frames[i]
    t_now = i / float(data["fps"])
    cpos = fr["cam"]["pos"]
    fr_actors = fr["actors"]
    scarf_on = bool(fr.get("scarf_up", data.get("scarf_up", False)))
    for name, rig in rigs.items():
        st = fr_actors.get(name)
        vis = bool(st is not None and st.get("vis", True))
        for ob in rig["collection"].objects:
            if not vis:
                ob.hide_render = True
                ob.hide_viewport = True
                continue
            if ob.get("is_zip"):
                hide_z = (name == "hero" and scarf_on)
                ob.hide_render = hide_z
                ob.hide_viewport = hide_z
                continue
            if IS_EP02_SET and name == "hana" and ("skirt" in ob.name.lower() or "hem" in ob.name.lower()):
                ob.hide_render = True
                ob.hide_viewport = True
                continue
            if ob.get("dyn_prop"):
                continue
            ob.hide_render = False
            ob.hide_viewport = False
        for objs, t0, t1 in HELD.get(name, []):
            show = vis and t0 <= t_now <= t1
            for o in objs:
                o.hide_render = not show
        if st is None:
            continue
        if name in HOLES:
            root, objs = HOLES[name]
            depth = -st["loc"][2]
            show = vis and depth > 0.08
            for o in objs:
                o.hide_render = not show
            if show:
                rad = 1.35 + 0.25 * min(1.0, depth / 2.0) + 0.25 * st.get("girth", 0.0)
                root.location = (st["loc"][0], st["loc"][1], HOLE_Z.get((name, scn.frame_current), 0.0))
                root.scale = (rad, rad, 1.0)
        if name in BELLY:
            g = st.get("girth", 0.0)
            BELLY[name].hide_render = (not vis) or g < 0.03
            BELLY[name].scale = (1.0 + 0.22 * g, 1.0 + 1.25 * g, 0.92 - 0.05 * g)
        if name in EP02_FACE_NODES:
            _ef = EP02_FACE_NODES[name]
            _expr_n = str((fr.get("faces") or {}).get(name) or st.get("face") or ("tired_calm" if name == "ren" else "neutral"))
            _ex_node = _ef.get("expr")
            if _ex_node is not None and _ef.get("dir"):
                _ep = os.path.join(_ef["dir"], f"{_expr_n}.png")
                if os.path.isfile(_ep):
                    _cur_img = _ex_node.image
                    if _cur_img is None or os.path.abspath(bpy.path.abspath(_cur_img.filepath)) != os.path.abspath(_ep):
                        _ex_node.image = bpy.data.images.load(_ep, check_existing=True)
        elif name in FACE_RIGS:
            _update_3d_face(name, st, t_now, i, cpos)
        elif name in SR_FACE_NODES:
            sr_f = SR_FACE_NODES[name]
            fn = st.get("face")
            _SR_MAP = {
                "neutral": ("neutral", "neutral", 0.25),
                "happy": ("happy", "soft_smile", 0.65),
                "shy": ("shy_half", "soft_smile", 0.75),
                "shy_half": ("shy_half", "soft_smile", 0.75),
                "surprised": ("surprised", "surprised_o", 0.35),
                "shock": ("surprised", "surprised_o", 0.20),
                "blink": ("blink", "neutral", 0.25),
            }
            if isinstance(fn, dict):
                ey_name = str(fn.get("eyes", "neutral"))
                mo_name = str(fn.get("mouth", "neutral"))
                bl_val = float(fn.get("blush", st.get("blush_alpha", 0.30)))
                pup_off = fn.get("pupil", st.get("pupil_offset", (0.0, 0.0)))
            else:
                ey_name, mo_name, def_bl = _SR_MAP.get(str(fn or "neutral").lower(), ("neutral", "neutral", 0.25))
                bl_val = float(st.get("blush_alpha", def_bl))
                pup_off = st.get("pupil_offset", (0.0, 0.0))
            if char_kit.should_blink_2d(name, t_now, fps=float(data.get("fps", 24))):
                ey_name = "blink"
            if sr_f["eyes"] is not None:
                sr_f["eyes"].image = _sr_load_face_layer(sr_f["dir"], "eyes", ey_name) or sr_f["eyes_orig"]
            if sr_f["mouth"] is not None:
                sr_f["mouth"].image = _sr_load_face_layer(sr_f["dir"], "mouth", mo_name) or sr_f["mouth_orig"]
            if sr_f["blush"] is not None:
                sr_f["blush"].outputs[0].default_value = max(0.0, min(1.0, float(bl_val)))
            if sr_f["pupil_map"] is not None:
                px, py = float(pup_off[0]), float(pup_off[1])
                sr_f["pupil_map"].inputs["Location"].default_value = (-px, -py, 0.0)
        else:
            fn = st.get("face")
            if name in face_nodes:
                node, orig = face_nodes[name]
                _raw_fn = fn.get("eyes", "neutral") if isinstance(fn, dict) else (fn or "neutral")
                _soov_map = {"shy_half": "worried", "shy": "worried", "surprised": "shock"}
                base_expr = _soov_map.get(str(_raw_fn).lower(), str(_raw_fn))
                blink_img = None
                if char_kit.should_blink_2d(name, t_now, fps=float(data.get("fps", 24))):
                    blink_img = face_image("blink", avatar_dirs.get(name)) or face_image(f"{base_expr}_blink", avatar_dirs.get(name))
                node.image = blink_img or (face_image(base_expr, avatar_dirs.get(name)) if base_expr else None) or orig
    _apply_dynamic_state(fr, t_now)
    bsets.update_effects(scn.frame_current, data, fr)
    bsets.update_cutaways(cpos, fr["cam"].get("target"))
    bsets.apply_shot_hides(fr.get("cut", 0), t_now)


def _is_los_blocker(ob):
    if ob is None or ob.type != "MESH" or ob.hide_render:
        return False
    nm = ob.name.lower()
    if any(k in nm for k in ("ground", "floor", "cobble", "plaza", "surface", "sky", "vol", "aurora", "fw", "portal", "hinge", "leaf", "glass_wall", "pr_back", "pr_front", "pr_left", "pr_right", "pr_ceil", "drift", "crack")):
        return False
    if ob.get("dyn_door") or ob.get("dyn_rope") or ob.get("dyn_wall") or ob.get("dyn_beam") or ob.get("dyn_prop") or ob.get("dyn_porch_lt") or ob.get("dyn_fry_drop") or ob.get("dyn_rain"):
        return False
    for rig in rigs.values():
        if ob.name in rig["collection"].objects:
            return False
    if nm.startswith("static_env_"):
        return False
    return any(k in nm for k in ("tree", "pine", "lamp", "sm", "snowm", "bench", "cc_", "stall", "bould", "ic_"))


def _ensure_clear_los(cpos, target):
    """Raycast from camera to target; nudge cleanly aside/up if any static prop blocks the line of sight."""
    if SET_NAME in ("ny_prison", "ny_abyss") or IS_EP02_SET:
        return cpos
    deps = bpy.context.evaluated_depsgraph_get()
    orig = Vector(cpos)
    tg = Vector(target)
    dv = tg - orig
    dist = dv.length
    if dist < 1.0:
        return cpos
    dir_v = dv / dist
    hit, _loc, _n, _f, ob, _m = scene.ray_cast(deps, orig, dir_v, distance=dist * 0.88)
    if not hit or not _is_los_blocker(ob):
        return cpos
    right = dir_v.cross(Vector((0.0, 0.0, 1.0)))
    if right.length < 0.05:
        right = Vector((1.0, 0.0, 0.0))
    else:
        right.normalize()
    for dx, dz in ((2.4, 0.5), (-2.4, 0.5), (0.0, 2.2), (4.0, 0.9), (-4.0, 0.9), (0.0, 3.8)):
        cand = orig + right * dx + Vector((0.0, 0.0, dz))
        cdv = tg - cand
        cd = cdv.length
        h2, _l2, _n2, _f2, o2, _m2 = scene.ray_cast(deps, cand, cdv / max(cd, 1e-4), distance=cd * 0.88)
        if not h2 or not _is_los_blocker(o2):
            print(f"LOS_FIX: blocked by {ob.name}, shifted ({dx:+.1f},{dz:+.1f})", flush=True)
            return (cand.x, cand.y, cand.z)
    return cpos


def _set_linear_interp(target_objs):
    for ob in target_objs:
        ad = getattr(ob, "animation_data", None)
        if ad and ad.action:
            try:
                for fc in ad.action.fcurves:
                    if fc.data_path == "hide_render":
                        for kp in fc.keyframe_points:
                            kp.interpolation = "CONSTANT"
                        continue
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
            except AttributeError:
                for layer in ad.action.layers:
                    for strip in layer.strips:
                        for bag in strip.channelbags:
                            for fc in bag.fcurves:
                                if fc.data_path == "hide_render":
                                    for kp in fc.keyframe_points:
                                        kp.interpolation = "CONSTANT"
                                    continue
                                for kp in fc.keyframe_points:
                                    kp.interpolation = "LINEAR"


def _iter_fcurves(ad):
    if not (ad and ad.action):
        return
    try:
        for fc in ad.action.fcurves:
            yield fc
    except AttributeError:
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        yield fc


def _apply_ep02_blink_and_cam_noise(seg_frames, fps):
    """Apply ep02 CONSTANT 3-frame blink keyframes (every 3-5s, off on Hana shock) and subtle camera NOISE rotation."""
    n_f = len(seg_frames)
    if n_f <= 0:
        return
    fps_f = max(12.0, float(fps or 24))
    # 1) Keyframe ep02_expr_tex image & ep02_blink_fac (ShaderNodeMix) with CONSTANT interpolation
    t0_seg = float(data.get("t0", 0.0))
    for _an, _info in EP02_FACE_NODES.items():
        _bf = _info.get("blink_fac")
        if _bf is None:
            continue
        _sock = _bf.outputs[0]
        _sock.default_value = 0.0
        _seed = 71 if _an == "ren" else 137
        _rng = random.Random(_seed + int(round(t0_seg * 10)))
        _blink_frames = set()
        # 3-frame closed blink every 3.2..4.8 seconds, suppressed strictly on shock frames!
        _cur = int(round(fps_f * _rng.uniform(1.0, 2.6)))
        while _cur + 2 <= n_f:
            for _k in range(3):
                _idx = _cur + _k - 1
                _fr_face = str((seg_frames[_idx].get("faces") or {}).get(_an) or "").lower()
                if not (_an == "hana" and "shock" in _fr_face):
                    _blink_frames.add(_cur + _k)
            _cur += int(round(fps_f * _rng.uniform(3.2, 4.8)))
        for _fi in range(1, n_f + 1):
            _v = 1.0 if _fi in _blink_frames else 0.0
            _prev_v = 1.0 if (_fi - 1) in _blink_frames else 0.0
            if _fi == 1 or _v != _prev_v:
                _sock.default_value = _v
                _sock.keyframe_insert(data_path="default_value", frame=_fi)
        _nt = _bf.id_data
        for _fc in _iter_fcurves(getattr(_nt, "animation_data", None)):
            if _bf.name in _fc.data_path:
                for _kp in _fc.keyframe_points:
                    _kp.interpolation = "CONSTANT"

    # 2) Subtle handheld camera NOISE modifier on rotation_euler (skip when disable_cam_noise is True)
    if not bool(data.get("disable_cam_noise", False)):
        for _fc in _iter_fcurves(getattr(cam, "animation_data", None)):
            if _fc.data_path == "rotation_euler":
                for _m in list(_fc.modifiers):
                    if _m.type == "NOISE":
                        _fc.modifiers.remove(_m)
                _nm = _fc.modifiers.new(type="NOISE")
                _nm.scale = 22.0 + (_fc.array_index * 4.0)
                _nm.strength = 0.010 if _fc.array_index != 2 else 0.006
                _nm.phase = 1.7 * (_fc.array_index + 1) + t0_seg


def _keyframe_segment():
    dof_log = []
    shakes = data.get("shake") or []
    los_cache = {}
    for i, fr in enumerate(frames):
        f = i + 1
        t_sec = i / float(data["fps"])
        c = fr["cam"]
        cut_id = int(fr.get("cut", 0))
        raw_cpos = c["pos"]
        if cut_id not in los_cache:
            los_cache[cut_id] = _ensure_clear_los(raw_cpos, c["target"])
        if CINEMATIC and not bool(data.get("disable_cam_noise", False)):
            dist_c = (Vector(raw_cpos) - Vector(c["target"])).length
            is_close = dist_c < 9.0
            sh_amp = 0.14 if SET_NAME == "ny_abyss" else (0.028 if is_close else 0.042)
            sh_roll = 0.85 if SET_NAME == "ny_abyss" else (0.22 if is_close else 0.30)
            sx_off = sh_amp * (math.sin(t_sec * 1.9 + 0.3) * 0.65 + math.sin(t_sec * 4.1) * 0.35)
            sz_off = sh_amp * (math.cos(t_sec * 1.6 + 1.1) * 0.65 + math.sin(t_sec * 3.7) * 0.35)
            rl_off = sh_roll * math.sin(t_sec * 1.3 + 0.7)
            for sh_ev in shakes:
                st_t = float(sh_ev[0])
                st_a = float(sh_ev[1]) if len(sh_ev) > 1 else 0.28
                dt = t_sec - st_t
                if 0.0 <= dt <= 0.30:
                    decay = (1.0 - dt / 0.30) ** 2
                    sx_off += st_a * decay * math.sin(dt * 85.0)
                    sz_off += st_a * 0.75 * decay * math.cos(dt * 72.0)
                    rl_off += st_a * 4.5 * decay * math.sin(dt * 95.0)
            base_off = los_cache[cut_id]
            if base_off != raw_cpos:
                cpos = (base_off[0] + sx_off, base_off[1], base_off[2] + sz_off)
            else:
                cpos = (raw_cpos[0] + sx_off, raw_cpos[1], raw_cpos[2] + sz_off)
            croll = c["roll"] + rl_off
        else:
            cpos = los_cache[cut_id]
            croll = c["roll"]

        cam.location = cpos
        cam.rotation_quaternion = cam_quat(cpos, c["target"], croll)
        cam.data.angle = math.radians(c["fov"])
        cam.data.shift_x, cam.data.shift_y = c["sx"], c["sy"]
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        cam.data.keyframe_insert("shift_x", frame=f)
        cam.data.keyframe_insert("shift_y", frame=f)
        if use_dof:
            D = (Vector(cpos) - Vector(c["target"])).length
            cam.data.dof.focus_distance = D
            cam.data.dof.keyframe_insert("focus_distance", frame=f)
            if DOF == 0:
                h = 2 * D * math.tan(math.radians(c["fov"]) / 2)
                px = _interp(dof_table, h)
                N = auto_fstop(D, c["fov"], px)
                cam.data.dof.aperture_fstop = N if N > 0 else 64.0
                cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
                dof_log.append((f, round(h, 1), round(px, 1), round(N, 2)))

        if HERO_RIM is not None and HERO_NAME in fr["actors"]:
            hst = fr["actors"][HERO_NAME]
            hp = Vector(hst["loc"]) + Vector((0.0, 0.0, 3.8))
            cp = Vector(cpos)
            away = hp - cp
            away.z = 0.0
            if away.length < 0.1:
                away = Vector((0.0, -1.0, 0.0))
            else:
                away.normalize()
            side = Vector((-away.y, away.x, 0.0))
            HERO_RIM.location = hp + away * 3.8 + side * 1.4 + Vector((0.0, 0.0, 2.2))
            HERO_RIM.keyframe_insert("location", frame=f)
            if HERO_FILL is not None:
                HERO_FILL.location = hp - away * 4.4 + side * 2.8 + Vector((0.0, 0.0, 0.8))
                HERO_FILL.keyframe_insert("location", frame=f)

        fr_actors = fr["actors"]
        actor_scales = data.get("actor_scales") or {}
        for name, rig in rigs.items():
            r = rig["root"]
            st = fr_actors.get(name)
            if st is None:
                r.hide_render = True
                r.keyframe_insert("hide_render", frame=f)
                continue
            sc = float(st.get("scale", actor_scales.get(name, 1.0)))
            r.scale = (sc, sc, sc)
            r.keyframe_insert("scale", frame=f)
            ph = _ACTOR_PHASE[name]
            loc = list(st["loc"])
            if LIVING_ANIM and not st.get("lock_pos"):
                loc[2] += 0.028 * math.sin(t_sec * 1.9 + ph)
                if _COLD_SET:
                    loc[0] += 0.022 * math.sin(t_sec * 24.0 + ph)
            r.location = loc
            r.rotation_euler = (0, 0, st["yaw"])
            r.keyframe_insert("location", frame=f)
            r.keyframe_insert("rotation_euler", frame=f)
            r.hide_render = not st.get("vis", True)
            r.keyframe_insert("hide_render", frame=f)

            for part, e in st["joints"].items():
                j = rig["joints"][part]
                j.rotation_mode = JOINT_ORDER.get(part, "XYZ")
                ex, ey, ez = float(e[0]), float(e[1]), float(e[2])
                if LIVING_ANIM:
                    if part == "Torso":
                        ex += math.radians(1.6 * math.sin(t_sec * 1.85 + ph))
                        ey += math.radians(1.3 * math.sin(t_sec * 1.15 + ph * 1.3))
                        if _COLD_SET:
                            ex += math.radians(5.0)
                    elif part == "Head":
                        ex += math.radians(2.2 * math.sin(t_sec * 1.45 + ph))
                        ez += math.radians(3.4 * math.sin(t_sec * 0.85 + ph * 2.1))
                        if _COLD_SET:
                            ez += math.radians(1.4 * math.sin(t_sec * 26.0 + ph))
                    elif part in ("Left Arm", "Right Arm"):
                        sgn = 1.0 if part == "Left Arm" else -1.0
                        ex += math.radians(2.6 * math.sin(t_sec * 1.85 + ph + (0.6 if sgn > 0 else 2.2)))
                        ey += math.radians(sgn * 1.8 * math.sin(t_sec * 1.2 + ph))
                        if _COLD_SET:
                            ey += math.radians(sgn * (-5.0))
                            ex += math.radians(1.5 * math.sin(t_sec * 28.0 + ph))
                j.rotation_euler = (ex, ey, ez)
                j.keyframe_insert("rotation_euler", frame=f)
    if dof_log:
        print("DOF (frame, framed h, px, f-stop):", dof_log[:: max(1, len(dof_log) // 8)])


def _optimize_static_scene():
    skip_names = set()
    for a in rigs.values():
        for o in a["collection"].objects:
            skip_names.add(o.name)
    for v in HELD.values():
        for objs, _, _ in v:
            for o in objs:
                skip_names.add(o.name)
    for _reg in ("CUTAWAYS", "OCCLUDERS", "MOVERS"):
        for g in getattr(bsets, _reg, []):
            for o in g.get("objs", []):
                if o is not None:
                    for ch in bsets._all_children(o) if hasattr(bsets, "_all_children") else [o]:
                        skip_names.add(ch.name)
    n_before = len(bpy.data.objects)
    joined_total = 0
    for sh in (True, False):
        group = []
        for o in list(bpy.data.objects):
            if o.type != "MESH" or o.hide_render:
                continue
            if o.name in skip_names or o.parent is not None or o.get("is_volume_box") or o.modifiers:
                continue
            if o.get("dyn_door") or o.get("dyn_rope") or o.get("dyn_wall") or o.get("dyn_beam") or o.get("dyn_prop") or o.get("dyn_porch_lt") or o.get("dyn_fry_drop") or o.get("dyn_rain") or o.get("dyn_sr_can") or o.get("dyn_sr_bus") or o.get("dyn_sr_snow"):
                continue
            if o.name.startswith(("pit", "chunk", "hole", "belly", "ny_sq_fw", "ny_ed_fw", "gd_hinge", "fd_hinge", "fd_rope", "yu_door_hinge", "yu_porch_bulb", "yu_fry_drop", "sr_can_", "sr_bus_", "sr_snow_")):
                continue
            if o.animation_data and o.animation_data.action:
                continue
            if any(m and getattr(m, "surface_render_method", "") == "BLENDED" for m in (o.data.materials if o.data else ())):
                continue
            if bool(o.visible_shadow) == sh and o.data and len(o.data.polygons) > 0:
                group.append(o)
        if len(group) > 1:
            try:
                # Put UV-mapped meshes first so joined mesh retains active UV/render layer
                group.sort(key=lambda ob: (0 if (ob.data and ob.data.uv_layers) else 1, ob.name))
                bpy.ops.object.select_all(action="DESELECT")
                for o in group:
                    o.select_set(True)
                bpy.context.view_layer.objects.active = group[0]
                bpy.ops.object.join()
                joined = bpy.context.view_layer.objects.active
                joined.name = f"static_env_sh{int(sh)}"
                if joined.data and joined.data.uv_layers:
                    if joined.data.uv_layers.active is None:
                        joined.data.uv_layers[0].active = True
                    if not any(u.active_render for u in joined.data.uv_layers):
                        joined.data.uv_layers[0].active_render = True
                joined_total += len(group) - 1
            except Exception as ex:
                print("STATIC_JOIN_SKIP", ex)
    if joined_total > 0:
        print(f"STATIC_JOIN: {n_before} -> {len(bpy.data.objects)} objs (merged {joined_total})", flush=True)


# Optimize static set geometry ONCE before building per-segment extras/effects
_optimize_static_scene()
BASE_OBJ_NAMES = {o.name for o in bpy.data.objects}
ANIM_RESET_OBJS = [cam, cam.data] + ([HERO_RIM] if HERO_RIM is not None else []) + ([HERO_FILL] if HERO_FILL is not None else [])
for _rig in rigs.values():
    ANIM_RESET_OBJS.append(_rig["root"])
    ANIM_RESET_OBJS.extend(_rig["joints"].values())

bpy.app.handlers.frame_change_pre.append(_apply_frame)


def _clear_segment_state():
    # Remove any temporary held props, holes, bellies, dust/sparkle/impact objects created for the previous segment
    for o in list(bpy.data.objects):
        if o.name not in BASE_OBJ_NAMES:
            bpy.data.objects.remove(o, do_unlink=True)
    for o in ANIM_RESET_OBJS:
        try:
            if o.animation_data:
                o.animation_data_clear()
        except Exception:
            pass
    if hasattr(bsets, "SHOT_HIDE") and isinstance(bsets.SHOT_HIDE, dict):
        bsets.SHOT_HIDE.clear()
    HELD.clear()
    BELLY.clear()
    HOLES.clear()
    HOLE_Z.clear()


def _render_one_segment(seg_bake_path, seg_out_target, seg_idx=None, vo_path_arg="", t0_arg=None, use_fr_override=False):
    global data, frames, JOINT_ORDER, VO_ENV
    import time as _t
    t_seg0 = _t.perf_counter()
    _clear_segment_state()
    data = json.load(open(seg_bake_path, encoding="utf-8"))
    frames = data["frames"]
    JOINT_ORDER = data.get("joint_order", {})
    scene.render.fps = data["fps"]
    scene.frame_start, scene.frame_end = 1, len(frames)
    if use_fr_override and FR:
        a, b = FR.split("-")
        scene.frame_start, scene.frame_end = int(a), int(b)
    VO_ENV = _load_vo_envelope(seg_bake_path, data["fps"], len(frames), vo_path_arg=vo_path_arg, t0_arg=t0_arg)
    _build_segment_extras()
    _keyframe_segment()
    bsets.build_effects(data)
    bsets.precompute_shot_hides(frames, data["fps"])
    for _fi, _fr in enumerate(frames):
        for _n in HOLES:
            _st = _fr["actors"].get(_n)
            if _st and _st["loc"][2] < -0.08:
                HOLE_Z[(_n, _fi + 1)] = _ground_z(_st["loc"][0], _st["loc"][1])
    _new_objs = [o for o in bpy.data.objects if o.name not in BASE_OBJ_NAMES]
    _set_linear_interp(ANIM_RESET_OBJS + _new_objs)
    if IS_EP02_SET:
        _apply_ep02_blink_and_cam_noise(frames, data.get("fps", 24))

    if OUT_FORMAT == "mp4":
        out_mp4 = seg_out_target if seg_out_target.lower().endswith(".mp4") else os.path.join(seg_out_target, "segment.mp4")
        os.makedirs(os.path.dirname(out_mp4) or ".", exist_ok=True)
        if os.path.exists(out_mp4):
            os.remove(out_mp4)
        scene.render.filepath = out_mp4
        scene.render.use_file_extension = False
        final_target = out_mp4
    else:
        os.makedirs(seg_out_target, exist_ok=True)
        scene.render.filepath = os.path.join(seg_out_target, "")
        scene.render.use_file_extension = True
        final_target = seg_out_target

    if START_FRAME > 0:
        scene.frame_start = max(scene.frame_start, START_FRAME)
    if END_FRAME > 0:
        scene.frame_end = min(scene.frame_end, END_FRAME)
    n_rend = max(1, scene.frame_end - scene.frame_start + 1)
    t_ren0 = _t.perf_counter()
    if OUT_FORMAT != "mp4" and SKIP_EXISTING:
        skipped = 0
        rendered_cnt = 0
        for _fi in range(scene.frame_start, scene.frame_end + 1):
            _out_p = os.path.join(seg_out_target, f"{_fi:04d}.png")
            if os.path.isfile(_out_p) and os.path.getsize(_out_p) > 1024:
                skipped += 1
                continue
            scene.frame_set(_fi)
            scene.render.filepath = _out_p
            scene.render.use_file_extension = False
            bpy.ops.render.render(write_still=True)
            rendered_cnt += 1
        print(f"SKIP_EXISTING_STATS rendered={rendered_cnt} skipped={skipped}", flush=True)
    else:
        bpy.ops.render.render(animation=True)
    dt_ren = _t.perf_counter() - t_ren0
    dt = _t.perf_counter() - t_seg0
    if seg_idx is not None:
        print(f"BATCH_SEG_DONE {seg_idx} {final_target} {n_rend} {dt:.2f} RENDER_FRAME_SEC {dt_ren / n_rend:.3f}", flush=True)
    else:
        print("RENDERED", scene.frame_start, scene.frame_end, "->", final_target, f"RENDER_FRAME_SEC {dt_ren / n_rend:.3f}", flush=True)


print(
    "LOOK", LOOK["name"],
    "set", SET_NAME,
    "mode", "batch" if BATCH_MODE else "single",
    "engine", scene.render.engine,
    "fps", scene.render.fps,
    "agx", CINEMATIC,
    "cinematic_eevee", CINEMATIC_EEVEE,
    "face3d", FACE_3D,
    "living", LIVING_ANIM,
    "quality", QUALITY,
    "fast_eevee", FAST_EEVEE,
    "format", OUT_FORMAT,
    "res", f"{RES[0]}x{RES[1]}",
    "samples", SAMPLES,
    "raytracing", getattr(ee, "use_raytracing", None),
    "rt_scale", getattr(getattr(ee, "ray_tracing_options", None), "resolution_scale", None),
    "fast_gi", getattr(ee, "use_fast_gi", None),
    "shadow_pool", getattr(ee, "shadow_pool_size", None),
    "vol_tile", getattr(ee, "volumetric_tile_size", None),
    "vol_samples", getattr(ee, "volumetric_samples", None),
    "vol_shadows", getattr(ee, "use_volumetric_shadows", None),
    "comp_dev", getattr(scene.render, "compositor_device", None),
    "motion_blur", scene.render.use_motion_blur,
    "persistent_data", getattr(scene.render, "use_persistent_data", None),
    "dof", "auto" if DOF == 0 else DOF,
    flush=True,
)

if BATCH_MODE:
    print(f"BATCH_START set={SET_NAME} segs={len(BATCH_SEGMENTS)} actors={len(rigs)}", flush=True)
    for _seg in BATCH_SEGMENTS:
        _render_one_segment(
            os.path.abspath(_seg["bake_path"]),
            os.path.abspath(_seg["out_mp4"]),
            seg_idx=int(_seg["seg_idx"]),
            vo_path_arg=str(_seg.get("vo_path", "")),
            t0_arg=_seg.get("t0"),
            use_fr_override=False,
        )
    print(f"BATCH_DONE set={SET_NAME} segs={len(BATCH_SEGMENTS)}", flush=True)
else:
    _render_one_segment(bake_path, outdir, seg_idx=None, use_fr_override=True)
