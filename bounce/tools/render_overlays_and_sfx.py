"""Render 1080x1920 RGBA transparent 2D overlays (HTML/CSS + Playwright) & SFX WAV bank.

Outputs:
  - <out_dir>/ui_gallery.png  (iOS Recents: 12 blurred umbrella selfies composed from umbrella render,
                               hero_neutral.png, maya_happy.png, and 2D heart/raindrop SVG stickers; NO 'Zzz')
  - <out_dir>/ui_imessage.png (iMessage card: Maya "Did you make it home dry?" + SVG umbrella/rain icon,
                               Hero reply "Barely, shoes are soaked"; zero raw emoji)
  - <sfx_dir>/{sfx_crash.wav, sfx_rain.wav, sfx_clock.wav, sfx_shutter.wav}
"""
import argparse
import base64
import os
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import yu_v2_audio  # noqa: E402


def _b64_uri(path):
    if path and os.path.isfile(path):
        ext = os.path.splitext(path)[1].lower().lstrip(".") or "png"
        if ext == "jpg":
            ext = "jpeg"
        raw = open(path, "rb").read()
        return f"data:image/{ext};base64,{base64.b64encode(raw).decode('ascii')}"
    return ""


def _face_badge_uri(avatars_root, av_name, expr, bg_hex):
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    anime_p = os.path.join(root_dir, "assets", "anime_faces", f"{expr}.png")
    face_p = anime_p if os.path.isfile(anime_p) else os.path.join(avatars_root, av_name, "faces", f"{expr}.png")
    if not os.path.isfile(face_p):
        return ""
    try:
        import io
        from PIL import Image
        h = bg_hex.lstrip("#")
        rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        base = Image.new("RGBA", (512, 512), rgb + (255,))
        fg = Image.open(face_p).convert("RGBA").resize((512, 512), Image.LANCZOS)
        out = Image.alpha_composite(base, fg).convert("RGB")
        buf = io.BytesIO()
        out.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return _b64_uri(face_p)


def _build_gallery_html(avatars_root="", umbrella_render=""):
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    av_root = avatars_root or os.path.join(root_dir, "assets", "avatars_classic")
    hero_uri = _face_badge_uri(av_root, "hero_bucket_yu", "neutral", "#E6B88A")
    maya_uri = _face_badge_uri(av_root, "maya", "happy", "#E8BA92")
    bg_uri = _b64_uri(umbrella_render)

    heart_svg = (
        '<svg viewBox="0 0 32 32" width="34" height="34">'
        '<path d="M16 28s-11-7.2-11-15a6.5 6.5 0 0 1 11-4.5A6.5 6.5 0 0 1 27 13c0 7.8-11 15-11 15z" '
        'fill="#ff5c7c" stroke="#ffffff" stroke-width="2"/></svg>'
    )
    drop_svg = (
        '<svg viewBox="0 0 32 32" width="30" height="30">'
        '<path d="M16 3C16 3 7 14.5 7 20.5A9 9 0 0 0 25 20.5C25 14.5 16 3 16 3z" '
        'fill="#56c7ff" stroke="#ffffff" stroke-width="2"/></svg>'
    )
    umb_svg = (
        '<svg viewBox="0 0 64 64" width="64" height="64">'
        '<path d="M6 34 C12 14, 52 14, 58 34 Z" fill="#ffd426" stroke="#222" stroke-width="2.5"/>'
        '<path d="M32 34 L32 52 C32 56, 25 56, 25 52" fill="none" stroke="#472919" stroke-width="3.2" stroke-linecap="round"/>'
        '</svg>'
    )

    tiles = []
    bgs = [
        "linear-gradient(155deg,#5a7496,#88a6c7)",
        "linear-gradient(155deg,#786b8f,#a38fae)",
        "linear-gradient(155deg,#4f6f78,#7da3aa)",
        "linear-gradient(155deg,#8d6d66,#bfa294)",
    ]
    for idx in range(12):
        rot = ((idx * 7) % 9) - 4
        sticker = heart_svg if (idx % 2 == 0) else drop_svg
        bg_layer = (
            f'<img class="bgimg" src="{bg_uri}" />' if bg_uri
            else f'<div class="umb-fallback">{umb_svg}</div>'
        )
        h_img = f'<img class="av hero" src="{hero_uri}" />' if hero_uri else '<div class="av-dot hdot"></div>'
        m_img = f'<img class="av maya" src="{maya_uri}" />' if maya_uri else '<div class="av-dot mdot"></div>'
        tiles.append(
            f'<div class="tile" style="background:{bgs[idx % len(bgs)]};transform:rotate({rot * 0.4:.1f}deg)">'
            f'<div class="blur-layer">{bg_layer}'
            f'<div class="couple">{h_img}{m_img}</div></div>'
            f'<div class="sticker">{sticker}</div>'
            f'</div>'
        )

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",sans-serif;}}
html,body{{width:1080px;height:1920px;background:transparent;overflow:hidden;}}
.stage{{width:1080px;height:1920px;display:flex;align-items:center;justify-content:center;padding:80px 56px;}}
.phone{{width:920px;background:rgba(248,249,252,0.96);border-radius:54px;box-shadow:0 36px 90px rgba(0,0,0,0.48);overflow:hidden;border:4px solid rgba(255,255,255,0.85);}}
.header{{display:flex;align-items:center;justify-content:space-between;padding:34px 40px 22px;background:#ffffff;border-bottom:2px solid #e7eaf0;}}
.back{{color:#007aff;font-size:30px;font-weight:600;}}
.title{{font-size:34px;font-weight:800;color:#111827;letter-spacing:-0.4px;}}
.count{{font-size:26px;font-weight:600;color:#6b7280;}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;padding:24px 28px 36px;}}
.tile{{position:relative;aspect-ratio:1/1.18;border-radius:22px;overflow:hidden;box-shadow:0 8px 18px rgba(0,0,0,0.16);}}
.blur-layer{{width:100%;height:100%;position:relative;filter:blur(1.4px) saturate(1.12);}}
.bgimg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0.78;}}
.umb-fallback{{position:absolute;top:16px;left:50%;transform:translateX(-50%);opacity:0.95;}}
.couple{{position:absolute;bottom:14px;left:0;right:0;display:flex;justify-content:center;gap:14px;align-items:flex-end;}}
.av{{width:92px;height:92px;border-radius:18px;object-fit:cover;background:#e5b488;border:3px solid rgba(255,255,255,0.85);box-shadow:0 4px 10px rgba(0,0,0,0.22);}}
.av-dot{{width:86px;height:86px;border-radius:18px;border:3px solid #fff;}}
.hdot{{background:#256644;}}.mdot{{background:#872c4d;}}
.sticker{{position:absolute;top:12px;right:12px;filter:drop-shadow(0 3px 6px rgba(0,0,0,0.28));}}
</style></head><body>
<div class="stage"><div class="phone">
  <div class="header"><span class="back">&lsaquo; Albums</span><span class="title">Recents</span><span class="count">12 Photos</span></div>
  <div class="grid">{''.join(tiles)}</div>
</div></div>
</body></html>"""


def _build_imessage_html():
    umb_rain_svg = (
        '<svg viewBox="0 0 48 48" width="38" height="38" style="vertical-align:middle;margin-left:8px">'
        '<path d="M8 25 C12 11, 36 11, 40 25 Z" fill="#ffd426" stroke="#1f2937" stroke-width="2.4"/>'
        '<path d="M24 25 L24 38 C24 41, 19 41, 19 38" fill="none" stroke="#472919" stroke-width="2.6" stroke-linecap="round"/>'
        '<path d="M13 8 L11 13 M24 5 L22 10 M36 8 L34 13" stroke="#38bdf8" stroke-width="2.5" stroke-linecap="round"/>'
        '</svg>'
    )
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",sans-serif;}}
html,body{{width:1080px;height:1920px;background:transparent;overflow:hidden;}}
.wrap{{width:1080px;height:1920px;display:flex;flex-direction:column;justify-content:flex-end;padding:0 74px 410px;}}
.card{{background:rgba(255,255,255,0.95);border-radius:42px;padding:34px 36px 38px;box-shadow:0 28px 65px rgba(0,0,0,0.42);border:2px solid rgba(255,255,255,0.9);display:flex;flex-direction:column;gap:22px;}}
.top{{display:flex;align-items:center;gap:18px;padding-bottom:16px;border-bottom:2px solid #edf0f5;}}
.avatar{{width:64px;height:64px;border-radius:50%;background:linear-gradient(135deg,#9f355b,#611d36);color:#fff;font-size:30px;font-weight:800;display:flex;align-items:center;justify-content:center;}}
.name{{font-size:32px;font-weight:800;color:#111827;}}
.sub{{font-size:22px;color:#6b7280;font-weight:600;}}
.row{{display:flex;width:100%;}}
.row.in{{justify-content:flex-start;}}
.row.out{{justify-content:flex-end;}}
.bubble{{max-width:78%;padding:22px 28px;border-radius:30px;font-size:36px;line-height:1.25;font-weight:600;display:inline-flex;align-items:center;flex-wrap:wrap;}}
.bubble.in{{background:#e9e9eb;color:#111827;border-bottom-left-radius:10px;}}
.bubble.out{{background:#007aff;color:#ffffff;border-bottom-right-radius:10px;}}
</style></head><body>
<div class="wrap"><div class="card">
  <div class="top">
    <div class="avatar">M</div>
    <div><div class="name">Maya</div><div class="sub">iMessage &bull; 9:14 PM</div></div>
  </div>
  <div class="row in"><div class="bubble in"><span>Did you make it home dry?</span>{umb_rain_svg}</div></div>
  <div class="row out"><div class="bubble out"><span>Barely, shoes are soaked</span></div></div>
</div></div>
</body></html>"""


def render_html_rgba(html_str, out_png, width=1080, height=1920):
    """Render HTML/CSS string to 1080x1920 RGBA transparent PNG via Playwright Chromium."""
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.set_content(html_str, wait_until="load")
        page.screenshot(path=out_png, omit_background=True, full_page=False)
        browser.close()
    return out_png


def _valid_file(path, min_bytes=512):
    return bool(path and os.path.isfile(path) and os.path.getsize(path) >= min_bytes)


def main():
    import shutil
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--avatars-root", default="")
    ap.add_argument("--faces-dir", default="")
    ap.add_argument("--umbrella-render", default="")
    ap.add_argument("--sfx-dir", default="")
    ap.add_argument("--cache-dir", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--skip-sfx", action="store_true")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    gal_p = os.path.join(args.out_dir, "ui_gallery.png")
    img_p = os.path.join(args.out_dir, "ui_imessage.png")
    cache_d = args.cache_dir or ("/content/drive/MyDrive/Yellow_umbrella_v2/cache_overlays" if os.path.isdir("/content/drive/MyDrive/Yellow_umbrella_v2") else "")
    if cache_d:
        os.makedirs(cache_d, exist_ok=True)
        for nm, dst in (("ui_gallery.png", gal_p), ("ui_imessage.png", img_p)):
            cp = os.path.join(cache_d, nm)
            if (not args.force) and (not _valid_file(dst, 1024)) and _valid_file(cp, 1024):
                shutil.copy2(cp, dst)

    if args.force or not _valid_file(gal_p, 1024):
        render_html_rgba(_build_gallery_html(args.avatars_root, args.umbrella_render), gal_p)
        print(f"[overlay] rendered -> {gal_p}", flush=True)
    else:
        print(f"[overlay cache hit] -> {gal_p}", flush=True)

    if args.force or not _valid_file(img_p, 1024):
        render_html_rgba(_build_imessage_html(), img_p)
        print(f"[overlay] rendered -> {img_p}", flush=True)
    else:
        print(f"[overlay cache hit] -> {img_p}", flush=True)

    if cache_d:
        for nm, src in (("ui_gallery.png", gal_p), ("ui_imessage.png", img_p)):
            if _valid_file(src, 1024):
                shutil.copy2(src, os.path.join(cache_d, nm))

    if not args.skip_sfx:
        sfx_d = args.sfx_dir or os.path.join(os.path.dirname(os.path.abspath(args.out_dir)), "audio", "sfx")
        sfx_names = ("sfx_crash.wav", "sfx_rain.wav", "sfx_clock.wav", "sfx_shutter.wav")
        if cache_d and not args.force:
            sfx_cache = os.path.join(cache_d, "sfx")
            os.makedirs(sfx_cache, exist_ok=True)
            os.makedirs(sfx_d, exist_ok=True)
            for sn in sfx_names:
                sp_local = os.path.join(sfx_d, sn)
                sp_cache = os.path.join(sfx_cache, sn)
                if (not _valid_file(sp_local, 512)) and _valid_file(sp_cache, 512):
                    shutil.copy2(sp_cache, sp_local)
        if args.force or not all(_valid_file(os.path.join(sfx_d, sn), 512) for sn in sfx_names):
            res = yu_v2_audio.generate_sfx_bank(sfx_d)
            print(f"[sfx] generated {len(res)} WAVs -> {sfx_d}", flush=True)
        else:
            print(f"[sfx cache hit] -> {sfx_d}", flush=True)
        if cache_d:
            sfx_cache = os.path.join(cache_d, "sfx")
            os.makedirs(sfx_cache, exist_ok=True)
            for sn in sfx_names:
                sp_local = os.path.join(sfx_d, sn)
                if _valid_file(sp_local, 512):
                    shutil.copy2(sp_local, os.path.join(sfx_cache, sn))


if __name__ == "__main__":
    main()

