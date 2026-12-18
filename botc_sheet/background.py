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
# 经典风格：深色波纹底 + 米色纸面 + 两侧夜晚条，全部用 SVG 画出来，不需要任何图片素材。
PAPER = "#ece3d0"          # 钟楼百科剧本图的纸面米色；纸面底色统一用它（平涂，保证颜色准确）
THEMES = {
    #           page base   wave line   strip fill  gold line
    "navy":    ("#0a1a31", "#1d4470", "#0a1930", "#b9a06a"),
    "crimson": ("#260b0e", "#5c1c22", "#210a0c", "#c2a56a"),
    "forest":  ("#0b2118", "#1f5038", "#0a1d15", "#b9a86a"),
    "plum":    ("#1c1029", "#45296a", "#190e25", "#bda67a"),
    "ink":     ("#141416", "#3a3a40", "#121214", "#a99a78"),
}

CLASSIC_SIZE = (1024, 1448)
CLASSIC_LAYOUT = {
    "main": [106, 176, 812, 1182],
    "left": [10, 190, 66, 1046],
    "right": [948, 190, 66, 1046],
    "title": [512, 76, 640, 132],
    "byline": [512, 150],
    "footer": [512, 1408],
}
# 经典风格下与图片模板不同的默认样式
CLASSIC_STYLE = {"mark": "", "token": "circle", "strip": "packed", "rules": "bottom", "byline_px": 15,
                 "players_in_header": True, "footer_big": True}
CLASSIC_FOOTER = ["*代表", "非首个夜晚"]


def _panel(x, y, w, h, r):
    """Rectangle whose corners are scooped inwards (concave quarter circles)."""
    return (f"M{x + r} {y} H{x + w - r} A{r} {r} 0 0 0 {x + w} {y + r} V{y + h - r} A{r} {r} 0 0 0 {x + w - r} {y + h} "
            f"H{x + r} A{r} {r} 0 0 0 {x} {y + h - r} V{y + r} A{r} {r} 0 0 0 {x + r} {y} Z")


def _strip(x, y, w, h, tip=22):
    """Tall panel with a pointed top and bottom."""
    c = x + w / 2
    return (f"M{x} {y + tip} Q{x + w * .3} {y + tip * .7} {c} {y} Q{x + w * .7} {y + tip * .7} {x + w} {y + tip} V{y + h - tip} "
            f"Q{x + w * .7} {y + h - tip * .7} {c} {y + h} Q{x + w * .3} {y + h - tip * .7} {x} {y + h - tip} Z")


def classic_svg(theme="navy"):
    if isinstance(theme, str):
        if theme not in THEMES:
            raise SystemExit(f"未知主题 {theme!r}；可用：{', '.join(THEMES)}")
        theme = THEMES[theme]
    base, wave, strip, gold = theme
    W, H = CLASSIC_SIZE
    mx, my, mw, mh = CLASSIC_LAYOUT["main"]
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
        x, y, w, h = CLASSIC_LAYOUT[key]
        out.append(f'<path d="{_strip(x - 2, y - 26, w + 4, h + 52)}" fill="{strip}" stroke="{gold}" stroke-width="1.6"/>'
                   f'<path d="{_strip(x + 3, y - 19, w - 6, h + 38, 18)}" fill="none" stroke="{gold}" stroke-width=".6" opacity=".55"/>')
    fx, fy = CLASSIC_LAYOUT["footer"]
    out.append(f'<path d="M{fx - 130} {H + 4} C{fx - 118} {fy - 34} {fx - 60} {fy - 40} {fx} {fy - 42} C{fx + 60} {fy - 40} {fx + 118} {fy - 34} {fx + 130} {H + 4} Z" '
               f'fill="{strip}" stroke="{gold}" stroke-width="1.6"/>')
    out.append("</svg>")
    return "".join(out)
