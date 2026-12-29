"""Build the 3 clean cartoon R6 characters for `yellow_umbrella` using reusable `blender/char_kit.py`:
  - hero_bucket_yu : Rounded-cylinder Head, beveled R6 body, unified natural skin (#E6B88A) on face/neck/hands,
                     dark-green hoodie w/ striped bucket-hat chest patch, white drawstrings & kangaroo pocket,
                     dark pants, green-black-white sneakers, 3D brown hair/bangs tucked under green-white bucket hat.
  - maya           : Rounded-cylinder Head, beveled R6 body, unified natural skin (#E8BA92) on face/neck/hands,
                     plum-burgundy 2D hoodie, indigo jeans, cream sneakers, chestnut wavy 3D hair & yellow clip
                     (ZERO shoulder headphone balls).
  - father         : Tall classic R6 (1.18), unified skin (#DBA87E), slate-gray 2D jacket, knit beanie, dark mustache.

Leaves all 33 built-in characters and original `hero_bucket` completely untouched.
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
SRC_HERO = os.path.join(BASE_AV, "hero_bucket")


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


ANIME_FACES_DIR = os.path.join(ROOT, "assets", "anime_faces")


def _install_anime_faces(target_dir):
    faces_out = os.path.join(target_dir, "faces")
    os.makedirs(faces_out, exist_ok=True)
    req = ("neutral", "happy", "angry", "shock", "worried", "sad", "blink")
    for fn in req:
        src = os.path.join(ANIME_FACES_DIR, f"{fn}.png")
        if not os.path.isfile(src):
            raise FileNotFoundError(f"Missing required anime face PNG: {src}")
        shutil.copy2(src, os.path.join(faces_out, f"{fn}.png"))
    shutil.copy2(os.path.join(ANIME_FACES_DIR, "neutral.png"), os.path.join(target_dir, "face.png"))
    blink_src = os.path.join(ANIME_FACES_DIR, "blink.png")
    for ex in ("neutral", "happy", "angry", "shock", "worried", "sad"):
        shutil.copy2(blink_src, os.path.join(faces_out, f"{ex}_blink.png"))


def build_all():
    src_data = json.load(open(os.path.join(SRC_HERO, "avatar.json"), encoding="utf-8"))
    os.makedirs(os.path.join(ROOT, "avatars_classic"), exist_ok=True)

    # 1) hero_bucket_yu
    hb_dir = os.path.join(BASE_AV, "hero_bucket_yu")
    os.makedirs(os.path.join(hb_dir, "faces"), exist_ok=True)
    hb_data = copy.deepcopy(src_data)
    hb_data["name"] = "hero_bucket_yu"
    hb_data["parts"]["Head"] = _assert_head_uv_clean(char_kit.ensure_rounded_head(hb_data["parts"]["Head"]), "hero_bucket_yu")
    hb_data["parts"]["Head"]["color"] = char_kit.hex_lin_list(char_kit.SKIN_TONES["hero_bucket_yu"])
    char_kit.rasterize_r6_atlas(
        hb_data["parts"],
        char_kit.make_hero_hoodie_painter(char_kit.SKIN_TONES["hero_bucket_yu"]),
        os.path.join(hb_dir, "body.png"),
        rough_path=os.path.join(hb_dir, "body_rough.png"),
        seed=101,
    )
    shutil.copy2(os.path.join(SRC_HERO, "acc_bucket_hat.png"), os.path.join(hb_dir, "acc_bucket_hat.png"))
    hb_data["accessories"] = list(hb_data.get("accessories") or []) + char_kit.build_hero_underhat_bangs(hb_dir)
    _install_anime_faces(hb_dir)
    json.dump(hb_data, open(os.path.join(hb_dir, "avatar.json"), "w", encoding="utf-8"))
    json.dump(
        {
            "name": "hero_bucket_yu",
            "role": "Channel hero: green hoodie w/ bucket-hat patch, dark pants, green-black-white sneakers, brown bangs under green-white bucket hat",
            "height": 1.0,
        },
        open(os.path.join(ROOT, "avatars_classic", "hero_bucket_yu.json"), "w", encoding="utf-8"),
        indent=2,
    )
    print("Built clean R6 hero_bucket_yu/ (unified skin #E6B88A + brown under-hat bangs + green-black-white sneakers + anime faces)")

    # 2) maya
    m_dir = os.path.join(BASE_AV, "maya")
    os.makedirs(os.path.join(m_dir, "faces"), exist_ok=True)
    m_data = copy.deepcopy(src_data)
    m_data["name"] = "maya"
    m_data["height"] = 0.96
    m_data["parts"]["Head"] = _assert_head_uv_clean(char_kit.ensure_rounded_head(m_data["parts"]["Head"]), "maya")
    m_data["parts"]["Head"]["color"] = char_kit.hex_lin_list(char_kit.SKIN_TONES["maya"])
    char_kit.rasterize_r6_atlas(
        m_data["parts"],
        char_kit.make_maya_hoodie_painter(char_kit.SKIN_TONES["maya"]),
        os.path.join(m_dir, "body.png"),
        rough_path=os.path.join(m_dir, "body_rough.png"),
        seed=202,
    )
    _install_anime_faces(m_dir)
    m_data["accessories"] = char_kit.build_maya_accessories(m_dir)
    old_hp = os.path.join(m_dir, "acc_maya_hp.png")
    if os.path.isfile(old_hp):
        os.remove(old_hp)
    json.dump(m_data, open(os.path.join(m_dir, "avatar.json"), "w", encoding="utf-8"))
    json.dump(
        {"name": "maya", "role": "Maya — clean cartoon R6, plum 2D hoodie, jeans, cream sneakers, chestnut hair, yellow cross clip (no shoulder balls)", "height": 0.96},
        open(os.path.join(ROOT, "avatars_classic", "maya.json"), "w", encoding="utf-8"),
        indent=2,
    )
    print("Built clean R6 maya/ (unified skin #E8BA92 + removed shoulder headphone balls + anime faces)")

    # 3) father
    f_dir = os.path.join(BASE_AV, "father")
    os.makedirs(os.path.join(f_dir, "faces"), exist_ok=True)
    f_data = copy.deepcopy(src_data)
    f_data["name"] = "father"
    f_data["height"] = 1.18
    f_data["parts"]["Head"] = _assert_head_uv_clean(char_kit.ensure_rounded_head(f_data["parts"]["Head"]), "father")
    f_data["parts"]["Head"]["color"] = char_kit.hex_lin_list(char_kit.SKIN_TONES["father"])
    char_kit.rasterize_r6_atlas(
        f_data["parts"],
        char_kit.make_father_jacket_painter(char_kit.SKIN_TONES["father"]),
        os.path.join(f_dir, "body.png"),
        rough_path=os.path.join(f_dir, "body_rough.png"),
        seed=303,
    )
    _install_anime_faces(f_dir)
    f_data["accessories"] = char_kit.build_father_accessories(f_dir)
    json.dump(f_data, open(os.path.join(f_dir, "avatar.json"), "w", encoding="utf-8"))
    json.dump(
        {"name": "father", "role": "Maya's father — tall clean cartoon R6, slate-gray 2D jacket, knit beanie, dark mustache", "height": 1.18},
        open(os.path.join(ROOT, "avatars_classic", "father.json"), "w", encoding="utf-8"),
        indent=2,
    )
    print("Built clean R6 father/ (unified skin #DBA87E + anime faces)")


if __name__ == "__main__":
    build_all()
