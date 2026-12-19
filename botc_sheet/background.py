"""Backgrounds: prepare an AI-generated template image, or draw a simple one in code."""
import base64

import cv2
import numpy as np


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def recolor_rects(im, rects, target="#ECE3D0", tol=38):
    """Shift the paper colour inside the given rects (template px) to `target`.
    AI templates often come back with paper that is too yellow or too grey."""
    tb, tg, tr = _hex(target)[::-1]
    for x, y, w, h in rects:
        x, y, w, h = (int(v) for v in (x, y, w, h))
        roi = im[y:y + h, x:x + w]
        core = roi[h // 5:h * 4 // 5, w // 5:w * 4 // 5].reshape(-1, 3)
        med = np.median(core, axis=0)
        dist = np.abs(roi.astype(np.int16) - med.astype(np.int16)).max(axis=2).astype(np.uint8)
        mask = cv2.GaussianBlur(np.where(dist < tol, 255, 0).astype(np.uint8), (0, 0), 2)
        gain = np.array([tb, tg, tr], np.float32) / np.maximum(med, 1)
        shifted = np.clip(roi.astype(np.float32) * gain, 0, 255).astype(np.uint8)
        m = (mask.astype(np.float32) / 255)[..., None]
        im[y:y + h, x:x + w] = (shifted * m + roi * (1 - m)).astype(np.uint8)
    return im


def prepare(path, width=1024, scale=3, recolor=None):
    """Load a template, bring it to `width` px wide, optionally recolour the paper,
    then upscale ×scale with a light unsharp mask.  Returns (data_uri, W, H) in template px."""
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if im is None:
        raise SystemExit(f"读不了背景图：{path}")
    h0, w0 = im.shape[:2]
    H = round(h0 * width / w0)
    if w0 != width:
        im = cv2.resize(im, (width, H), interpolation=cv2.INTER_AREA if w0 > width else cv2.INTER_LANCZOS4)
    if recolor:
        im = recolor_rects(im, recolor["rects"], recolor.get("target", "#ECE3D0"), recolor.get("tolerance", 38))
    if scale != 1:
        big = cv2.resize(im, (width * scale, H * scale), interpolation=cv2.INTER_LANCZOS4)
        blur = cv2.GaussianBlur(big, (0, 0), 1.6)
        im = cv2.addWeighted(big, 1.45, blur, -0.45, 0)
    ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode(), width, H


def detect_layout(path, width=1024):
    """Guess the layout rects of a template: the big light paper panel, the two side strips
    beside it, and (roughly) the header.  Always check the result with `render --debug`."""
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    h0, w0 = im.shape[:2]
    H = round(h0 * width / w0)
    im = cv2.resize(im, (width, H), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    light = ((hsv[..., 2] > 170) & (hsv[..., 1] < 90)).astype(np.uint8) * 255
    light = cv2.morphologyEx(light, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(light, 8)
    if n < 2:
        return None
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = (int(stats[i, k]) for k in (cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
    # 取面板中部各行/列的浅色覆盖率，收掉不规则的边角
    cols = (lab[y + h // 4:y + h * 3 // 4, x:x + w] == i).mean(axis=0)
    rows = (lab[y:y + h, x + w // 4:x + w * 3 // 4] == i).mean(axis=1)
    xs, ys = np.where(cols > .9)[0], np.where(rows > .9)[0]
    if len(xs) and len(ys):
        x, w, y, h = x + int(xs[0]), int(xs[-1] - xs[0]) + 1, y + int(ys[0]), int(ys[-1] - ys[0]) + 1
    m = 14
    main = [x + m, y + m, w - 2 * m, h - 2 * m]
    sw = max(40, min(x - 30, 84))
    lay = {
        "main": main,
        "left": [max(8, x - sw - 12), y + 14, sw, h - 28],
        "right": [min(width - sw - 8, x + w + 12), y + 14, sw, h - 28],
        "title": [width * .34, max(60, y * .48), width * .52, max(80, y * .62)],
        "byline": [width * .34, max(40, y - 34)],
        "footer": [width / 2, min(H - 24, y + h + 62)],
    }
    return {"size": [width, H], "layout": {k: [round(v) for v in val] for k, val in lay.items()}}


# ---------------------------------------------------------------------- classic (code-drawn) background
# 经典风格：照钟楼剧本博物馆常见的排法——整页纸面、两侧深色窄条和一道红线、四角枝叶、底部一块墨迹。
# 全部用 SVG 画出来，不需要任何图片素材；枝叶是自己画的，不含别人的美术、logo、水印。
CLASSIC_PAPER = "#e8decd"
THEMES = {
    #           side band   line        accent 1    accent 2    outline
    "olive":   ("#1f282d", "#ac3735", "#c3bf58", "#8f9840", "#2b2a17"),
    "crimson": ("#2a1c1e", "#a8302c", "#b8332e", "#7c1a1a", "#2a1010"),
    "navy":    ("#18243a", "#3f6f9c", "#7fa8cf", "#2f5c93", "#14233a"),
    "autumn":  ("#2a2320", "#b0452c", "#d9a441", "#b06a2c", "#3a2412"),
    "forest":  ("#18281f", "#5c7a3a", "#8fae5a", "#4f7a3a", "#16261a"),
    "plum":    ("#261f2c", "#8c3a6a", "#c9b06a", "#80608f", "#2a1d30"),
    "ink":     ("#1e1e20", "#7a2a28", "#b23a32", "#2a2a2c", "#1a1a1c"),
}

CLASSIC_SIZE = (1024, 1384)
CLASSIC_LAYOUT = {
    "main": [72, 116, 880, 1180],
    "left": [3, 236, 54, 900],
    "right": [967, 236, 54, 900],
    "title": [500, 55, 600, 104], "byline": [690, 106], "footer": [512, 1350],
}
# 经典风格下与图片模板不同的默认样式
# 有额外规则时：标题靠左，规则放右上角的纸卷里（博物馆的排法）；规则太长放不下才回到正文末尾
CLASSIC_LAYOUT_RULES = {"title": [258, 53, 372, 98], "byline": [384, 106], "topnote": [462, 9, 494, 96]}
CLASSIC_STYLE = {
    "mark": "", "token": "ring", "strip": "packed", "rules": "auto", "players_in_header": True, "footer_big": True,
    "byline_px": 13, "byline": "#2a2522", "byline_shadow": "none", "byline_plain": True, "header_line": "#3a3632",
    "good": "#1f6f9c", "evil": "#8c2a26", "kw_good": "#1f5f8c", "kw_evil": "#9c2f2a", "text": "#26221f", "body_weight": 500, "name_px": 18.5, "body_px": 13.5, "body_lh": 1.22, "body_ls": .04, "icon": 54, "museum_marks": True, "solo_center": True, "glossary": "auto",
    "footer": "#ffffff", "strip_label": "#ffffff", "max_scale": 1.1,
}
CLASSIC_FOOTER = ["*代表", "非首个夜晚"]
# 经典风格多上色的词（博物馆的习惯：好事蓝、坏事红、说书人裁定的棕）
CLASSIC_KEYWORDS = {
    "good": [b + s for b in ("镇民", "外来者", "善良") for s in ("角色", "玩家", "阵营")] + ["存活", "不会死亡", "正确", "魔典", "复活"],
    "evil": [b + s for b in ("爪牙", "恶魔", "邪恶") for s in ("角色", "玩家", "阵营")] + ["死于处决", "被处决", "已死亡", "即将死亡", "自杀", "阵营落败", "落败", "错误信息", "错误"],
    "gold": ["说书人", "失去能力"],
}
# 底部名词解释：(标题, 能力里出现哪些词才放, 解释, 标题颜色)
GLOSSARY = [
    ("疯狂", ["疯狂"], "当你“疯狂”地证明某件事时，你要尽力让其他玩家相信它是真的。如果说书人认为你没有这么做，可能会受到惩罚。", "#7b3fa0"),
    ("复活 / 起死回生", ["起死回生", "复活"], "已死亡的玩家再次变为存活玩家。他视为重新进场，会重新获得能力。", "good"),
    ("可能", ["可能"], "某件事“可能”发生，代表由说书人来决定它是否发生。", "evil"),
    ("中毒 / 醉酒", ["中毒", "醉酒"], "中毒或醉酒的玩家会失去能力，但他自己不会得知，说书人会让他以为能力仍在生效。他因能力得到的信息可能是错误信息。", "evil"),
]
def classic_titles(theme="olive"):
    """经典风格的标题备选：字体、排法、配色各不相同，颜色跟着主题走。不写 title 时按剧本名挑一个，
    所以不同剧本的标题不会长得一样；作者可以用 titles 命令看全部，再写 "title": 编号。"""
    from .title import _mix
    band, line, a1, a2, _ = THEMES[theme] if isinstance(theme, str) else theme
    ink = _mix(band, "#5a5560", .28)                 # 窄条色提亮一点当墨色
    hot = _mix(line, "#000000", .08)
    base = {"style": "gradient", "drips": False, "shadow": .32, "outline": .034, "inline": 0}
    return [
        ("毛笔楷书 · 前墨后彩", {**base, "font": "mashan", "scheme": ink, "schemes": "half:" + hot, "size": 190, "rough": 5, "spacing": -6, "bold": .035, "shadow": False}),
        ("粗宋错落 · 首字彩色", {**base, "font": "serif", "weight": 900, "scheme": ink, "schemes": {"0": hot}, "sizes": {"0": 1.28}, "jitter": .8, "spacing": -4}),
        ("小薇 · 整体一色", {**base, "font": "xiaowei", "scheme": _mix(band, a2, .35), "jitter": .7, "sizes": {"0": 1.15, "-1": 1.15}, "bold": .02}),
        ("粗宋 · 逐字过渡", {**base, "font": "serif", "weight": 900, "scheme": ink, "schemes": f"blend:{_mix(a2, '#000000', .25)}>{hot}", "jitter": 1, "spacing": -2}),
        ("行书 · 末字彩色", {**base, "font": "zhimang", "scheme": ink, "schemes": {"-1": hot}, "size": 200, "bold": .03, "spacing": -10, "rough": 3}),
        ("黄油体 · 逐字过渡", {**base, "font": "huangyou", "scheme": ink, "schemes": f"blend:{hot}>{_mix(a2, '#000000', .3)}", "jitter": 1}),
        ("龙藏体 · 首尾彩色", {**base, "font": "longcang", "scheme": ink, "schemes": {"0": hot, "-1": hot}, "size": 200, "bold": .035, "spacing": -8}),
        ("快乐体 · 前彩后墨", {**base, "font": "kuaile", "scheme": hot, "schemes": "half:" + ink, "jitter": 1}),
        ("粗宋整齐 · 一色", {**base, "font": "serif", "weight": 900, "scheme": ink, "jitter": 0, "spacing": 10}),
    ]


def classic_title(name, theme="olive", pick=None):
    """pick: 1 起的编号；不给就按剧本名定一个（同一个剧本每次一样，不同剧本不一样）。"""
    import zlib
    opts = classic_titles(theme)
    k = (pick - 1) if pick else zlib.crc32(name.encode("utf-8"))
    return opts[k % len(opts)][1]


def _leaf(length, width):
    """One pointed leaf along +x, with a midrib."""
    return (f"M0 0 C{length * .25:.1f} {-width:.1f} {length * .7:.1f} {-width * .9:.1f} {length:.1f} 0 "
            f"C{length * .7:.1f} {width * .9:.1f} {length * .25:.1f} {width:.1f} 0 0 Z")


def _branch(x, y, rot, scale, light, dark, line, flip=1, n=7, seed=0):
    """A drawn leafy branch: a curved stem with alternating leaves, each outlined with a midrib."""
    import random
    rnd = random.Random(seed)
    parts = [f'<path d="M0 0 Q90 -10 190 -46" fill="none" stroke="{line}" stroke-width="3.2" stroke-linecap="round"/>']
    for i in range(n):
        t = (i + 1) / n
        px, py = 190 * t, -46 * t * t - 10 * t * (1 - t) * 2
        side = 1 if i % 2 == 0 else -1
        ang = -14 + side * rnd.uniform(38, 62) if i < n - 1 else -22
        ln, wd = rnd.uniform(62, 84) * (1 - .25 * t), rnd.uniform(15, 20) * (1 - .2 * t)
        col = light if rnd.random() < .6 else dark
        parts.append(f'<g transform="translate({px:.1f} {py:.1f}) rotate({ang:.1f})"><path d="{_leaf(ln, wd)}" fill="{col}" stroke="{line}" stroke-width="1.6" stroke-linejoin="round"/>'
                     f'<path d="M3 0 H{ln - 6:.1f}" stroke="{line}" stroke-width="1" opacity=".55"/>'
                     f'<path d="M{ln * .3:.1f} 0 l{ln * .12:.1f} {-wd * .45:.1f} M{ln * .5:.1f} 0 l{ln * .1:.1f} {wd * .42:.1f} M{ln * .66:.1f} 0 l{ln * .08:.1f} {-wd * .32:.1f}" '
                     f'stroke="{line}" stroke-width=".7" opacity=".4" fill="none"/></g>')
    return f'<g transform="translate({x} {y}) rotate({rot}) scale({scale * flip} {scale})">{"".join(parts)}</g>'


def _ghost(x, y, rot, scale, flip=1):
    """Large pale leaf fan printed faintly into the paper."""
    leaves = "".join(f'<path d="{_leaf(230, 34)}" transform="rotate({a})"/>' for a in (-64, -40, -18, 4, 26, 50))
    return f'<g transform="translate({x} {y}) rotate({rot}) scale({scale * flip} {scale})" fill="#8d7f63" opacity=".06">{leaves}</g>'


# ---- 四角装饰：不同剧本主题不一样，由作者和剧本决定，默认不画。都只占四个角，不压正文。
def _corners(draw, W, H):
    """Place one corner drawing (made for the top-left corner) in all four corners."""
    return (draw(0) + f'<g transform="translate({W} 0) scale(-1 1)">{draw(1)}</g>'
            + f'<g transform="translate(0 {H}) scale(1 -1)">{draw(2)}</g>' + f'<g transform="translate({W} {H}) scale(-1 -1)">{draw(3)}</g>')


def _decor_leaves(W, H, a1, a2, line):
    return (_ghost(250, 10, 20, 1.0) + _ghost(W - 250, 10, -20, 1.0, -1) + _ghost(380, H - 6, -22, 1.05) + _ghost(W - 380, H - 6, 22, 1.05, -1)
            + _branch(2, 22, 14, .72, a1, a2, line, n=6, seed=1) + _branch(0, 40, 72, .5, a1, a2, line, n=4, seed=2)
            + _branch(W - 2, 22, -14, .7, a1, a2, line, flip=-1, n=6, seed=3) + _branch(W, 40, -72, .5, a1, a2, line, flip=-1, n=4, seed=4)
            + _branch(0, H - 10, -58, .62, a1, a2, line, n=5, seed=5) + _branch(10, H - 2, -16, .6, a1, a2, line, n=5, seed=6)
            + _branch(W, H - 10, 58, .64, a1, a2, line, flip=-1, n=5, seed=7) + _branch(W - 10, H - 2, 16, .62, a1, a2, line, flip=-1, n=5, seed=8))


def _decor_stars(W, H, a1, a2, line):
    import random

    def star(x, y, r, c):
        return (f'<path d="M{x} {y - r} Q{x + r * .16:.1f} {y - r * .16:.1f} {x + r} {y} Q{x + r * .16:.1f} {y + r * .16:.1f} {x} {y + r} '
                f'Q{x - r * .16:.1f} {y + r * .16:.1f} {x - r} {y} Q{x - r * .16:.1f} {y - r * .16:.1f} {x} {y - r} Z" fill="{c}" stroke="{line}" stroke-width="1"/>')

    def draw(k):
        rnd = random.Random(20 + k)
        out = "".join(star(rnd.uniform(6, 170 - d * 1.1), rnd.uniform(8, 20 + d), rnd.uniform(6, 15), a1 if rnd.random() < .6 else a2)
                      for d in (0, 20, 45, 70, 95, 120, 140))
        if k == 1:                                   # 一弯月亮
            out += f'<path d="M150 34 A30 30 0 1 0 176 78 A24 24 0 1 1 150 34 Z" fill="{a1}" stroke="{line}" stroke-width="1.4"/>'
        return out
    return _corners(draw, W, H)


def _decor_suits(W, H, a1, a2, line):
    from .title import suit
    import random

    def draw(k):
        rnd = random.Random(60 + k)
        syms = "♠♥♣♦"
        out = ""
        for i, (x, y, sz) in enumerate([(34, 34, 54), (104, 26, 34), (24, 104, 36), (150, 50, 24), (64, 82, 22)]):
            sy = syms[(i + k) % 4]
            out += suit(sy, x, y, sz, a1 if sy in "♥♦" else a2, rot=rnd.uniform(-28, 28))
        return f'<g opacity=".9">{out}</g>'
    return _corners(draw, W, H)


# 内置的只有几种简单图案，够用就用；要贴合主题的装饰，让作者出图（透明底 PNG），用 overlays 放上去
DECORS = {"none": None, "leaves": _decor_leaves, "stars": _decor_stars, "suits": _decor_suits}


def classic_svg(theme="olive", decor="none", overlays=(), base_dir=""):
    """theme: a name from THEMES or [band, line, accent1, accent2, outline].
    decor: corner decoration, chosen per script (see DECORS); "none" by default.
    overlays: the author's own art laid over the page, [{"file", "x", "y", "w", "rot", "opacity"}]."""
    if isinstance(theme, str):
        if theme not in THEMES:
            raise SystemExit(f"未知主题 {theme!r}；可用：{', '.join(THEMES)}，或给 [窄条色, 线色, 装饰色1, 装饰色2, 描边色]")
        theme = THEMES[theme]
    band, red, a1, a2, line = theme
    if decor not in DECORS:
        raise SystemExit(f"未知装饰 {decor!r}；可用：{', '.join(DECORS)}")
    W, H = CLASSIC_SIZE
    bw = 58
    fx, fy = CLASSIC_LAYOUT["footer"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}" style="position:absolute;left:0;top:0">',
           '<defs><filter id="bgrough" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="2" seed="2" result="n"/>'
           '<feDisplacementMap in="SourceGraphic" in2="n" scale="7"/></filter>'
           '<filter id="bgchalk" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".5" numOctaves="2" seed="8" result="n"/>'
           '<feColorMatrix in="n" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .12 -.05" result="g"/>'
           '<feComposite in="g" in2="SourceGraphic" operator="in" result="gg"/><feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="gg"/></feMerge></filter></defs>',
           f'<rect width="{W}" height="{H}" fill="{CLASSIC_PAPER}"/>',
           f'<g filter="url(#bgchalk)"><g filter="url(#bgrough)"><rect x="-14" y="-14" width="{bw + 14}" height="{H + 28}" fill="{band}"/>'
           f'<rect x="{W - bw}" y="-14" width="{bw + 14}" height="{H + 28}" fill="{band}"/>'
           f'<path d="M{fx - 118} {H + 14} C{fx - 126} {fy - 6} {fx - 92} {fy - 44} {fx - 40} {fy - 46} C{fx - 10} {fy - 62} {fx + 22} {fy - 40} {fx + 52} {fy - 44} '
           f'C{fx + 100} {fy - 40} {fx + 128} {fy - 4} {fx + 118} {H + 14} Z" fill="{band}"/></g></g>',
           f'<rect x="{bw + 1.5}" y="0" width="5" height="{H}" fill="{red}"/><rect x="{W - bw - 6.5}" y="0" width="5" height="{H}" fill="{red}"/>']
    if DECORS[decor]:
        out.append(DECORS[decor](W, H, a1, a2, line))
    for o in overlays or ():                         # 作者自己的装饰图（比如让图像模型画的透明底小图）
        import os
        fp = o["file"] if os.path.isabs(o["file"]) else os.path.join(base_dir, o["file"])
        with open(fp, "rb") as f:
            uri = "data:image/png;base64," + base64.b64encode(f.read()).decode()
        w = o.get("w", 160)
        cx, cy = o["x"] + w / 2, o["y"] + w / 2
        out.append(f'<image href="{uri}" x="{o["x"]}" y="{o["y"]}" width="{w}" opacity="{o.get("opacity", 1)}" transform="rotate({o.get("rot", 0)} {cx} {cy})"/>')
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------------- wave (code-drawn) background
# 波纹风格：深色波纹底 + 米色纸面 + 两侧夜晚条，全部用 SVG 画出来。
PAPER = "#ece3d0"          # 钟楼百科剧本图的纸面米色；纸面底色统一用它（平涂，保证颜色准确）
WAVE_THEMES = {
    #           page base   wave line   strip fill  gold line
    "navy":    ("#0a1a31", "#1d4470", "#0a1930", "#b9a06a"),
    "crimson": ("#260b0e", "#5c1c22", "#210a0c", "#c2a56a"),
    "forest":  ("#0b2118", "#1f5038", "#0a1d15", "#b9a86a"),
    "plum":    ("#1c1029", "#45296a", "#190e25", "#bda67a"),
    "ink":     ("#141416", "#3a3a40", "#121214", "#a99a78"),
}

WAVE_SIZE = (1024, 1448)
WAVE_LAYOUT = {
    "main": [106, 176, 812, 1182],
    "left": [10, 190, 66, 1046],
    "right": [948, 190, 66, 1046],
    "title": [512, 76, 640, 132],
    "byline": [512, 150],
    "footer": [512, 1408],
}
# 经典风格下与图片模板不同的默认样式
WAVE_STYLE = {"mark": "", "token": "circle", "strip": "lined", "rules": "bottom", "byline_px": 15,
                 }
WAVE_FOOTER = ["* 代表非首个夜晚", "非官方玩家自制剧本"]


def _panel(x, y, w, h, r):
    """Rectangle whose corners are scooped inwards (concave quarter circles)."""
    return (f"M{x + r} {y} H{x + w - r} A{r} {r} 0 0 0 {x + w} {y + r} V{y + h - r} A{r} {r} 0 0 0 {x + w - r} {y + h} "
            f"H{x + r} A{r} {r} 0 0 0 {x} {y + h - r} V{y + r} A{r} {r} 0 0 0 {x + r} {y} Z")


def _strip(x, y, w, h, tip=22):
    """Tall panel with a pointed top and bottom."""
    c = x + w / 2
    return (f"M{x} {y + tip} Q{x + w * .3} {y + tip * .7} {c} {y} Q{x + w * .7} {y + tip * .7} {x + w} {y + tip} V{y + h - tip} "
            f"Q{x + w * .7} {y + h - tip * .7} {c} {y + h} Q{x + w * .3} {y + h - tip * .7} {x} {y + h - tip} Z")


def wave_svg(theme="navy"):
    if isinstance(theme, str):
        if theme not in WAVE_THEMES:
            raise SystemExit(f"未知主题 {theme!r}；可用：{', '.join(WAVE_THEMES)}")
        theme = WAVE_THEMES[theme]
    base, wave, strip, gold = theme
    W, H = WAVE_SIZE
    mx, my, mw, mh = WAVE_LAYOUT["main"]
    px, py, pw, ph = mx - 14, my - 12, mw + 28, mh + 24
    # 青海波纹：一排排同心圆，后一排盖住前一排的下半
    R, rings = 58, 4
    circles = []
    row = 0
    yy = -R * .5
    while yy < H + R:
        off = (row % 2) * R
        xx = -R + off
        while xx < W + R:
            for k in range(rings):
                circles.append(f'<circle cx="{xx:.0f}" cy="{yy:.0f}" r="{R * (1 - k / rings):.1f}"/>')
            xx += 2 * R
        yy += R * .5
        row += 1
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" style="position:absolute;left:0;top:0">',
           '<defs><filter id="bgpaper" x="0" y="0" width="100%" height="100%">'
           '<feTurbulence type="fractalNoise" baseFrequency=".75" numOctaves="2" seed="5" result="n"/>'
           '<feColorMatrix in="n" type="matrix" values="0 0 0 0 .35  0 0 0 0 .3  0 0 0 0 .2  0 0 0 .05 0" result="g"/>'
           '<feComposite in="g" in2="SourceGraphic" operator="in" result="gg"/>'
           '<feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="gg"/></feMerge></filter>'
           '<radialGradient id="bgv" cx="50%" cy="45%" r="75%"><stop offset=".55" stop-color="#000" stop-opacity="0"/>'
           '<stop offset="1" stop-color="#000" stop-opacity=".55"/></radialGradient>'
           f'<linearGradient id="bgtop" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{base}" stop-opacity=".0"/>'
           f'<stop offset="1" stop-color="{base}" stop-opacity="0"/></linearGradient></defs>',
           f'<rect width="{W}" height="{H}" fill="{base}"/>',
           f'<g fill="{base}" stroke="{wave}" stroke-width="2.2">{"".join(circles)}</g>',
           f'<rect width="{W}" height="{H}" fill="url(#bgv)"/>',
           f'<path d="{_panel(px + 3, py + 4, pw, ph, 16)}" fill="#000" opacity=".45"/>',
           f'<path d="{_panel(px, py, pw, ph, 16)}" fill="{PAPER}"/>',
           f'<path d="{_panel(px + 8, py + 8, pw - 16, ph - 16, 12)}" fill="none" stroke="#b8ac93" stroke-width="1.1"/>']
    for key in ("left", "right"):
        x, y, w, h = WAVE_LAYOUT[key]
        out.append(f'<path d="{_strip(x - 2, y - 26, w + 4, h + 52)}" fill="{strip}" stroke="{gold}" stroke-width="1.6"/>'
                   f'<path d="{_strip(x + 3, y - 19, w - 6, h + 38, 18)}" fill="none" stroke="{gold}" stroke-width=".6" opacity=".55"/>')
    fx, fy = WAVE_LAYOUT["footer"]
    out.append(f'<path d="M{fx - 130} {H + 4} C{fx - 118} {fy - 34} {fx - 60} {fy - 40} {fx} {fy - 42} C{fx + 60} {fy - 40} {fx + 118} {fy - 34} {fx + 130} {H + 4} Z" '
               f'fill="{strip}" stroke="{gold}" stroke-width="1.6"/>')
    out.append("</svg>")
    return "".join(out)
