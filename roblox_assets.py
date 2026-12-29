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

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"


def cdn_url(h):
    """Convert Roblox thumbnail 3D hash string into t0..t7.rbxcdn.com URL."""
    i = 31
    for c in h:
        i ^= ord(c)
    return f"https://t{i % 8}.rbxcdn.com/{h}"


def _http_get(url, timeout=20, as_json=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, */*"})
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
        raise RuntimeError(f"HTTP {e.code} {e.reason} for {url} | body={body}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Network/URL error for {url}: {e.reason}") from e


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
