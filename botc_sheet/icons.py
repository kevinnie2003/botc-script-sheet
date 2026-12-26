"""Role icons: load from a JSON `image` field, cut GPT icon sheets apart, shrink embedded icons."""
import base64
import hashlib
import io
import json
import os
import re
import sys
import urllib.request

from PIL import Image

UA = "Mozilla/5.0 (script-sheet)"      # 名字里别带 “bot”：钟楼百科会拒绝（403）
_FAILED = set()


def _from_data_uri(s):
    return Image.open(io.BytesIO(base64.b64decode(s.split(",", 1)[1]))).convert("RGBA")


def load(image, cache_dir, official_dir=None, offline=False, local_dirs=()):
    """Return an RGBA PIL image for a role's `image` value, or None.

    Order: data URI → local file → download cache → download → `official_dir/<name>.png`
    (a folder of official icons named by English id, e.g. a clone of a townsquare repo's icons).
    """
    if isinstance(image, list):
        image = image[0] if image else ""
    if not image:
        return None
    if image.startswith("data:"):
        return _from_data_uri(image)
    if not re.match(r"https?://", image):
        for d in ("",) + tuple(local_dirs):
            p = os.path.join(d, image)
            if os.path.isfile(p):
                return Image.open(p).convert("RGBA")
        return None
    os.makedirs(cache_dir, exist_ok=True)
    cp = os.path.join(cache_dir, hashlib.sha1(image.encode()).hexdigest()[:16] + ".img")
    if not os.path.isfile(cp) and not offline and image not in _FAILED:
        try:
            req = urllib.request.Request(image, headers={"User-Agent": UA})
            data = urllib.request.urlopen(req, timeout=30).read()
            Image.open(io.BytesIO(data))        # 确认真的是图片
            with open(cp, "wb") as f:
                f.write(data)
        except Exception as e:  # noqa: BLE001
            _FAILED.add(image)
            if os.environ.get("BOTC_SHEET_VERBOSE"):
                print(f"  图标下载失败：{image}（{type(e).__name__}）", file=sys.stderr)
    if os.path.isfile(cp):
        return Image.open(cp).convert("RGBA")
    if official_dir:
        stem = os.path.splitext(os.path.basename(image))[0].lower()
        for cand in (stem, re.sub(r"[^a-z]", "", stem)):
            p = os.path.join(official_dir, cand + ".png")
            if os.path.isfile(p):
                return Image.open(p).convert("RGBA")
    return None


def trim(img, pad=0.04):
    """Crop transparent margins and centre on a square canvas."""
    bb = img.getbbox()
    if not bb:
        return img
    img = img.crop(bb)
    side = int(max(img.size) * (1 + 2 * pad))
    out = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    out.alpha_composite(img, ((side - img.width) // 2, (side - img.height) // 2))
    return out


def data_uri(img, px=160, gray=False):
    img = trim(img).resize((px, px), Image.LANCZOS)
    if gray:
        a = img.getchannel("A")
        img = Image.merge("RGBA", (*[img.convert("L")] * 3, a))
    b = io.BytesIO()
    img.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def split_sheet(path, grid, names, out_dir, tol=26):
    """Cut a GPT-generated icon sheet (icons on a plain light background, laid out in a grid)
    into transparent square PNGs.  grid = "列x行", names = left-to-right, top-to-bottom."""
    import cv2
    import numpy as np
    cols, rows = (int(v) for v in grid.lower().split("x"))
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if im is None:
        raise SystemExit(f"读不了图片：{path}")
    H, W = im.shape[:2]
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for i, name in enumerate(names):
        if not name or name == "-":
            continue
        r, c = divmod(i, cols)
        cell = im[r * H // rows:(r + 1) * H // rows, c * W // cols:(c + 1) * W // cols].copy()
        h, w = cell.shape[:2]
        mask = np.zeros((h + 2, w + 2), np.uint8)
        for seed in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)):
            if mask[seed[1] + 1, seed[0] + 1] == 0:      # 从四周向内漫水，去掉背景但保留图标内部的浅色
                cv2.floodFill(cell, mask, seed, (0, 0, 0), (tol,) * 3, (tol,) * 3, 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8))
        alpha = cv2.GaussianBlur(255 - mask[1:-1, 1:-1], (0, 0), 0.8)
        rgba = np.dstack([cv2.cvtColor(cell, cv2.COLOR_BGR2RGB), alpha])
        out = trim(Image.fromarray(rgba, "RGBA"))
        dst = os.path.join(out_dir, name + ".png")
        out.save(dst)
        made.append(dst)
    return made


MAX_ICON_CHARS = 10_000     # trident-botc 等魔典工具：内嵌图标超过 1 万字就不会传到玩家手机上


def embed(img, px=128, colors=64, limit=MAX_ICON_CHARS):
    """Small palette PNG as a data URI — keeps script JSON files light enough for grimoire tools.
    Keeps the edge at `px` if it can and drops colours first; only then makes the icon smaller."""
    img = trim(img)
    tries = [(px, colors)] + [t for t in ((px, 32), (px, 16), (96, 32), (96, 16), (80, 16), (64, 16), (48, 16)) if t[0] <= px and t != (px, colors)]
    uri = ""
    for size, cols in tries:
        b = io.BytesIO()
        img.resize((size, size), Image.LANCZOS).quantize(cols, method=Image.Quantize.FASTOCTREE).save(b, "PNG", optimize=False)
        uri = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
        if len(uri) <= limit:
            break
    return uri


def shrink_json(path, out=None, px=128, colors=64, logo_w=360):
    """Re-encode every embedded icon (and the _meta logo) at a small size."""
    data = json.load(open(path, encoding="utf-8"))
    n = 0
    for r in data:
        if not isinstance(r, dict):
            continue
        im = r.get("image")
        if isinstance(im, str) and im.startswith("data:"):
            r["image"] = embed(_from_data_uri(im), px, colors)
            n += 1
        lg = r.get("logo")
        if isinstance(lg, str) and lg.startswith("data:"):
            r["logo"] = logo_uri(_from_data_uri(lg), logo_w)
    with open(out or path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return n, os.path.getsize(out or path)


def logo_uri(img, width=360, colors=96):
    img = img.crop(img.getbbox())
    img = img.resize((width, max(1, round(img.height * width / img.width))), Image.LANCZOS)
    b = io.BytesIO()
    img.quantize(colors, method=Image.Quantize.FASTOCTREE).save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
