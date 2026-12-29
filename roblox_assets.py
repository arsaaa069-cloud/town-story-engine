"""Fetch real 3D Roblox UGC accessories via public Catalog & 3D Thumbnail APIs.

Usage:
    python3 roblox_assets.py search "brown layered hair" --subcategory 20 --limit 10
    python3 roblox_assets.py download <asset_id> --out assets/roblox_ugc/<name>
    python3 roblox_assets.py test-access

CDN hash URL formula:
    i = 31
    for c in h: i ^= ord(c)
    f"https://t{i % 8}.rbxcdn.com/{h}"

Does NOT silently fall back to placeholder geometry on API/network failures:
raises/exits non-zero with exact HTTP status / error message.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def cdn_url(h):
    """Convert Roblox thumbnail 3D hash string into t0..t7.rbxcdn.com URL."""
    i = 31
    for c in h:
        i ^= ord(c)
    return f"https://t{i % 8}.rbxcdn.com/{h}"


def _http_get(url, timeout=20, as_json=False, max_retries=5):
    headers = {
        "User-Agent": UA,
        "Accept": "application/json, image/png, */*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    last_err = None
    for attempt in range(max_retries):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                return json.loads(data.decode("utf-8")) if as_json else data
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            last_err = RuntimeError(f"HTTP {e.code} {e.reason} for {url} | body={body}")
            if e.code in (429, 500, 502, 503, 504) and attempt + 1 < max_retries:
                backoff = 3.0 * (2 ** attempt)  # 3s, 6s, 12s, 24s
                ra = e.headers.get("Retry-After") if e.headers else None
                if ra:
                    try:
                        backoff = max(backoff, min(60.0, float(ra)))
                    except Exception:
                        pass
                print(f"  [retry {attempt + 1}/{max_retries - 1}] HTTP {e.code} -> sleep {backoff:.1f}s ({url[:80]})", flush=True)
                time.sleep(backoff)
                continue
            raise last_err from e
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = RuntimeError(f"Network/URL error for {url}: {getattr(e, 'reason', e)}")
            if attempt + 1 < max_retries:
                backoff = 3.0 * (2 ** attempt)
                print(f"  [retry {attempt + 1}/{max_retries - 1}] Network error -> sleep {backoff:.1f}s", flush=True)
                time.sleep(backoff)
                continue
            raise last_err from e
    raise last_err


def search_catalog(keyword, category=11, subcategory=20, limit=10):
    """Search public Roblox Catalog API (category 11=Accessories, subcategory 20=Hair, 19=Accessories/Head, etc.)."""
    params = urllib.parse.urlencode({
        "Category": str(category),
        "Subcategory": str(subcategory),
        "Keyword": keyword,
        "Limit": str(limit),
    })
    url = f"https://catalog.roblox.com/v1/search/items/details?{params}"
    res = _http_get(url, as_json=True)
    return res.get("data") or []


def fetch_3d_metadata(asset_id, retries=5, delay=2.0):
    """Poll thumbnails.roblox.com/v1/assets-thumbnail-3d until Completed, returning inner 3D descriptor dict."""
    url = f"https://thumbnails.roblox.com/v1/assets-thumbnail-3d?assetId={int(asset_id)}"
    last_state = None
    for attempt in range(1, retries + 1):
        res = _http_get(url, as_json=True)
        state = res.get("state")
        last_state = state
        if state == "Completed" and res.get("imageUrl"):
            inner = _http_get(res["imageUrl"], as_json=True)
            return inner
        if state in ("Error", "Blocked", "InReview"):
            raise RuntimeError(f"Thumbnail 3D failed for assetId={asset_id}: state={state} raw={res}")
        if attempt < retries:
            print(f"  [3D poll {attempt}/{retries}] assetId={asset_id} state={state} -> sleeping {delay:.1f}s...", flush=True)
            time.sleep(delay)
    raise RuntimeError(f"Thumbnail 3D stayed state={last_state} after {retries} retries for assetId={asset_id}")


def download_asset_3d(asset_id, out_dir):
    """Download .obj, .mtl, and all referenced texture hashes, rewriting .mtl paths to local filenames."""
    os.makedirs(out_dir, exist_ok=True)
    meta = fetch_3d_metadata(asset_id)
    obj_h = meta.get("obj")
    mtl_h = meta.get("mtl")
    tex_hs = list(meta.get("textures") or [])
    if not obj_h or not mtl_h:
        raise RuntimeError(f"Missing obj/mtl hashes in 3D descriptor for assetId={asset_id}: {meta}")

    obj_bytes = _http_get(cdn_url(obj_h))
    mtl_bytes = _http_get(cdn_url(mtl_h))

    tex_map = {}
    for idx, th in enumerate(tex_hs):
        raw = _http_get(cdn_url(th))
        ext = ".png"
        if raw[:3] == b"\xff\xd8\xff":
            ext = ".jpg"
        fn = f"tex_{idx}{ext}"
        with open(os.path.join(out_dir, fn), "wb") as f:
            f.write(raw)
        tex_map[th] = fn

    # Rewrite hash references inside .mtl to local downloaded filenames
    mtl_text = mtl_bytes.decode("utf-8", errors="replace")
    for th, local_fn in tex_map.items():
        mtl_text = mtl_text.replace(th, local_fn)
    # Also rewrite any stray map_Kd hash lines matching a known downloaded texture
    if tex_map:
        first_tex = next(iter(tex_map.values()))
        mtl_text = re.sub(
            r"^(map_Kd|map_Ks|map_Bump|bump|map_d)\s+([0-9a-fA-F]{24,})\s*$",
            lambda m: f"{m.group(1)} {tex_map.get(m.group(2), first_tex)}",
            mtl_text,
            flags=re.MULTILINE,
        )

    obj_text = obj_bytes.decode("utf-8", errors="replace")
    obj_text = re.sub(r"^mtllib\s+.*$", "mtllib model.mtl", obj_text, flags=re.MULTILINE)
    if "mtllib " not in obj_text:
        obj_text = "mtllib model.mtl\n" + obj_text

    obj_path = os.path.join(out_dir, "model.obj")
    mtl_path = os.path.join(out_dir, "model.mtl")
    with open(obj_path, "w", encoding="utf-8") as f:
        f.write(obj_text)
    with open(mtl_path, "w", encoding="utf-8") as f:
        f.write(mtl_text)
    meta_out = {
        "asset_id": int(asset_id),
        "obj": obj_path,
        "mtl": mtl_path,
        "textures": list(tex_map.values()),
        "camera": meta.get("camera"),
        "aabb": meta.get("aabb"),
    }
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta_out, f, indent=2)
    return meta_out


MAYA_3D_BROW_ID = "78302897503742"


def validate_rules_and_assets(avatar_data, avatar_name, use_2d_face=True, rules_path=None):
    """Enforce RULES.md geometry/asset hygiene:
    1) Maya double-eyebrow prevention: remove 3D brow ID 78302897503742 when using 2D faces.
    2) Hero bucket-hat vs hair collision guard & Classic R6 clothing check.
    """
    notes = []
    an = str(avatar_name or "").lower()
    accs = list(avatar_data.get("accessories") or [])
    filtered = []
    has_bucket_hat = any("bucket" in str(a.get("name", "")).lower() or "hat" in str(a.get("id", "")).lower() for a in accs)

    for a in accs:
        aid = str(a.get("id", "")).strip()
        aname = str(a.get("name", "")).lower()
        # Rule 1: Maya must NOT carry 3D brow accessory 78302897503742 over 2D face decals
        if ("maya" in an) and use_2d_face and (aid == MAYA_3D_BROW_ID or "eyebrow" in aname or "3d_brow" in aname):
            notes.append(f"stripped Maya 3D brow {aid or a.get('name')} to prevent double eyebrows over 2D face")
            continue
        # Rule 2: Hero bucket hat must not collide with an un-fitted catalog hair accessory (allow fitted under-hat bangs)
        is_fitted_bangs = (aid == "hero_bangs") or ("bangs" in aname) or ("under hat" in aname) or ("under_hat" in aname)
        if ("hero" in an) and has_bucket_hat and ("hair" in aname) and ("bucket" not in aname) and (not is_fitted_bangs):
            notes.append(f"stripped Hero colliding hair accessory '{a.get('name')}' under bucket hat")
            continue
        filtered.append(a)
    avatar_data["accessories"] = filtered

    # Classic vs Layered hoodie check (ensure Classic R6 body atlas, not layered wrap clothing)
    parts = avatar_data.get("parts") or {}
    torso_tex = str((parts.get("Torso") or {}).get("texture", ""))
    if ("hero" in an) and torso_tex and torso_tex != "body.png":
        notes.append(f"warning: expected Classic R6 body.png for {avatar_name}, got {torso_tex}")

    if rules_path and os.path.isfile(rules_path):
        notes.append(f"checked against {os.path.basename(rules_path)}")
    return avatar_data, notes


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp_s = sub.add_parser("search")
    sp_s.add_argument("keyword")
    sp_s.add_argument("--category", type=int, default=11)
    sp_s.add_argument("--subcategory", type=int, default=20)
    sp_s.add_argument("--limit", type=int, default=10)

    sp_d = sub.add_parser("download")
    sp_d.add_argument("asset_id", type=int)
    sp_d.add_argument("--out", required=True)

    sub.add_parser("test-access")
    args = ap.parse_args()

    try:
        if args.cmd == "test-access":
            items = search_catalog("brown layered hair", category=11, subcategory=20, limit=5)
            print(f"CATALOG OK: {len(items)} items")
            for it in items:
                print(f"  ID={it.get('id')} | {it.get('name')} | creator={it.get('creatorName')} | fav={it.get('favoriteCount')}")
        elif args.cmd == "search":
            items = search_catalog(args.keyword, category=args.category, subcategory=args.subcategory, limit=args.limit)
            print(json.dumps([
                {
                    "id": it.get("id"),
                    "name": it.get("name"),
                    "creator": it.get("creatorName"),
                    "favorites": it.get("favoriteCount"),
                }
                for it in items
            ], indent=2, ensure_ascii=False))
        elif args.cmd == "download":
            info = download_asset_3d(args.asset_id, args.out)
            print(json.dumps(info, indent=2, ensure_ascii=False))
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()

