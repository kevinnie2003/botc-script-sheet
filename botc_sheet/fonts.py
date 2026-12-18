"""Download and locate the open-licensed (SIL OFL) fonts the sheets use.

Fonts are not stored in the repository; `python -m botc_sheet fonts` fetches
them from github.com/google/fonts into ./fonts (or $BOTC_SHEET_FONTS).
"""
import os, sys, urllib.request, urllib.parse

BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
# key -> (path under google/fonts/ofl, short description)
FONTS = {
    "sans":      ("notosanssc/NotoSansSC[wght].ttf", "正文黑体（可变字重）"),
    "serif":     ("notoserifsc/NotoSerifSC[wght].ttf", "角色名/小标题宋体（可变字重）"),
    "kaisei":    ("kaiseidecol/KaiseiDecol-Bold.ttf", "装饰明朝体，缺部分简体字（如 对、证）"),
    "huangyou":  ("zcoolqingkehuangyou/ZCOOLQingKeHuangYou-Regular.ttf", "站酷庆科黄油体"),
    "xiaowei":   ("zcoolxiaowei/ZCOOLXiaoWei-Regular.ttf", "站酷小薇"),
    "kuaile":    ("zcoolkuaile/ZCOOLKuaiLe-Regular.ttf", "站酷快乐体"),
    "mashan":    ("mashanzheng/MaShanZheng-Regular.ttf", "马善政毛笔楷书"),
    "zhimang":   ("zhimangxing/ZhiMangXing-Regular.ttf", "志莽行书"),
    "longcang":  ("longcang/LongCang-Regular.ttf", "龙藏体"),
    "maocao":    ("liujianmaocao/LiuJianMaoCao-Regular.ttf", "刘建毛草（狂草，难认）"),
}


def font_dir():
    d = os.environ.get("BOTC_SHEET_FONTS") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
    os.makedirs(d, exist_ok=True)
    return d


def font_path(key):
    """Absolute path of a font by key (see FONTS) or the path itself if it is a file."""
    if os.path.isfile(key):
        return os.path.abspath(key)
    if key not in FONTS:
        raise SystemExit(f"未知字体 {key!r}；可用：{', '.join(FONTS)}，或直接给 .ttf/.otf 路径")
    p = os.path.join(font_dir(), os.path.basename(FONTS[key][0]))
    if not os.path.isfile(p):
        download([key])
    return p


def download(keys=None):
    for k in keys or FONTS:
        rel = FONTS[k][0]
        dst = os.path.join(font_dir(), os.path.basename(rel))
        if os.path.isfile(dst) and os.path.getsize(dst) > 10000:
            continue
        url = BASE + urllib.parse.quote(rel)
        print(f"下载字体 {k}: {url}", file=sys.stderr)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "botc-script-sheet"})
            data = urllib.request.urlopen(req, timeout=120).read()
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f"字体 {k} 下载失败（{e}）。可手动下载后放到 {font_dir()}/") from e
        with open(dst, "wb") as f:
            f.write(data)
