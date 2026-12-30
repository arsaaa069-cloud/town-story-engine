"""Build Soft R6 characters `sr_ren` and `sr_hana` for the `school_romance` series.

Uses `blender/char_kit.py`:
  - Rounded cylinder Head w/ clean unmirrored front UV (`_assert_head_uv_clean`)
  - 1024x1024 PBR R6 clothing texture (`body.png`) + `body_rough.png`
  - Layered face shaders pointing to `assets/faces_school_romance/{ren,hana}`
  - 3D details (Ren's blazer collar & neck headphones; Hana's knit scarf, skirt trim & hair clip)
  - Smooth tapered Bezier-curve hair strands (`curve_hair` spec, bangs strictly above eyebrows)

Leaves `hero_bucket_yu`, `maya`, `father`, and all 33 built-in characters untouched.
"""
import copy
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER_DIR = os.path.join(ROOT, "blender")
if BLENDER_DIR not in sys.path:
    sys.path.insert(0, BLENDER_DIR)

import char_kit  # noqa: E402

BASE_AV = os.path.join(ROOT, "assets", "avatars_classic")
SRC_BASE = os.path.join(BASE_AV, "hero_bucket")
FACES_ROOT = os.path.join(ROOT, "assets", "faces_school_romance")


def _assert_head_uv_clean(head_part, av_name):
    vs = head_part.get("verts") or []
    uvs = head_part.get("uvs") or []
    fs = head_part.get("faces") or []
    for a, b, c in fs:
        tu = (uvs[a], uvs[b], uvs[c])
        nz = [u for u in tu if u != [0.0, 0.0]]
        z = [u for u in tu if u == [0.0, 0.0]]
        assert not (nz and z), f"{av_name} Head has seam-mixing triangle"
    left_pts = [uv[0] for v, uv in zip(vs, uvs) if uv != [0.0, 0.0] and v[0] > 0.25 and v[2] < -0.3]
    right_pts = [uv[0] for v, uv in zip(vs, uvs) if uv != [0.0, 0.0] and v[0] < -0.25 and v[2] < -0.3]
    assert left_pts and right_pts and (sum(left_pts) / len(left_pts)) < (sum(right_pts) / len(right_pts)), (
        f"{av_name} Head UV horizontal orientation invalid"
    )
    return head_part


def _ensure_faces_exist(char_key):
    cdir = os.path.join(FACES_ROOT, char_key)
    req = (
        os.path.join(cdir, "pupils", "pupils.png"),
        os.path.join(cdir, "fx", "blush.png"),
        *(os.path.join(cdir, "eyes", f"{e}.png") for e in ("neutral", "happy", "shy_half", "surprised", "blink")),
        *(os.path.join(cdir, "mouth", f"{m}.png") for m in ("neutral", "soft_smile", "open_talk", "surprised_o")),
    )
    if not all(os.path.isfile(p) for p in req):
        import build_sr_faces
        build_sr_faces.build_all()


def build_all():
    src_data = json.load(open(os.path.join(SRC_BASE, "avatar.json"), encoding="utf-8"))
    os.makedirs(os.path.join(ROOT, "avatars_classic"), exist_ok=True)

    for av_name, char_key, height, painter_fn, details_fn, hair_fn, role_desc, seed in (
        (
            "sr_ren",
            "ren",
            1.02,
            char_kit.make_ren_school_painter,
            char_kit.build_ren_3d_details,
            char_kit.build_ren_curve_hair_spec,
            "Ren — Soft R6 school romance lead: open navy blazer, cream knit sweater, loose tie, headphones, Bezier dark hair",
            401,
        ),
        (
            "sr_hana",
            "hana",
            0.96,
            char_kit.make_hana_school_painter,
            char_kit.build_hana_3d_details,
            char_kit.build_hana_curve_hair_spec,
            "Hana — Soft R6 school romance lead: white shirt, dusty-pink cardigan, navy plaid skirt, knit scarf, hair clip, Bezier bob",
            402,
        ),
    ):
        _ensure_faces_exist(char_key)
        av_dir = os.path.join(BASE_AV, av_name)
        os.makedirs(av_dir, exist_ok=True)

        av_data = copy.deepcopy(src_data)
        av_data["name"] = av_name
        av_data["height"] = height
        av_data["school_romance"] = True
        av_data["sr_char"] = char_key
        av_data["parts"]["Head"] = _assert_head_uv_clean(
            char_kit.ensure_rounded_head(av_data["parts"]["Head"]), av_name
        )
        skin_hex = char_kit.SR_SKIN_TONES[av_name]
        av_data["parts"]["Head"]["color"] = char_kit.hex_lin_list(skin_hex)
        av_data["parts"]["Head"]["texture"] = "face.png"
        shutil.copy2(
            os.path.join(FACES_ROOT, char_key, "eyes", "neutral.png"),
            os.path.join(av_dir, "face.png"),
        )

        # 2048x1024 crisp PBR clothing atlas + roughness map (eliminates tie/button aliasing in closeups)
        char_kit.rasterize_r6_atlas(
            av_data["parts"],
            painter_fn(skin_hex),
            os.path.join(av_dir, "body.png"),
            rough_path=os.path.join(av_dir, "body_rough.png"),
            seed=seed,
            atlas_size=(2048, 1024),
        )
        av_data["accessories"] = details_fn(av_dir)
        av_data["curve_hair"] = hair_fn()
        # Sanity: verify all front bangs over the eye zone (|x| < 0.52, z < -0.50) stay above eye sockets (y >= 0.18)
        for st in av_data["curve_hair"]["strands"]:
            for pt in st:
                if abs(pt[0]) < 0.52 and pt[2] < -0.50:
                    assert pt[1] >= 0.18, f"{av_name} bang drops over eye sockets: {pt}"

        json.dump(av_data, open(os.path.join(av_dir, "avatar.json"), "w", encoding="utf-8"))
        json.dump(
            {"name": av_name, "role": role_desc, "height": height, "school_romance": True},
            open(os.path.join(ROOT, "avatars_classic", f"{av_name}.json"), "w", encoding="utf-8"),
            indent=2,
        )
        print(f"Built Soft R6 {av_name}/ (2048x1024 cloth + layered faces + voluminous Bezier hair)", flush=True)


if __name__ == "__main__":
    build_all()
