"""Title lettering: turns a script name into an SVG fragment built from glyph outlines.

Everything is drawn from font outlines (fontTools), so the result does not depend on
which fonts the browser has, and each character can get its own size, tilt and colour.

    build(text, spec) -> {"svg": "<g>…</g>", "w": float, "h": float}

`spec` is the "title" object of sheet.json.  Styles:

    gradient  per-character gradient fill + light/dark outlines, optional blood drips
    cards     one playing card per character
    chips     one casino chip per character
    neon      neon-tube outlines
    seal      brush lettering, last character as a red seal
"""
import math
import os
import random
import re

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from . import fonts

_CACHE = {}

# name -> (gradient stops top→bottom, light inner outline or None, dark outer outline)
SCHEMES = {
    "G": ([("0", "#fff3bf"), (".45", "#ecc45e"), ("1", "#a06f17")], None, "#1b1004"),          # 鎏金
    "R": ([("0", "#f23a40"), (".55", "#b40f18"), ("1", "#6b060c")], "#fff0d2", "#140303"),     # 血红
    "I": ([("0", "#fffbf1"), (".55", "#efe3c6"), ("1", "#c4b085")], None, "#0d0a06"),          # 象牙白
    "K": ([("0", "#34322e"), (".5", "#141312"), ("1", "#000000")], "#d9b45a", "#0a0703"),      # 黑金
    "E": ([("0", "#dcffd2"), (".5", "#57e07c"), ("1", "#0f7a3d")], None, "#03170b"),           # 幽绿
    "S": ([("0", "#f5fbff"), (".5", "#a9c8e6"), ("1", "#4f77a8")], None, "#06101e"),           # 银蓝
    "N": ([("0", "#3f72b8"), (".55", "#173a78"), ("1", "#0a1c44")], "#e2efff", "#020814"),     # 深蓝
    "B": ([("0", "#c6eeff"), (".5", "#39a9f0"), ("1", "#1562c2")], "#ffffff", "#04183a"),      # 亮蓝
    "P": ([("0", "#eef2ff"), (".5", "#9aa2f5"), ("1", "#6a4fd0")], None, "#0b0f2c"),           # 蓝紫
    "T": ([("0", "#56505a"), (".5", "#463f47"), ("1", "#363039")], None, "#efe7d6"),           # 墨灰（经典风格，浅色描边）
    "C": ([("0", "#b8584a"), (".5", "#a44a3f"), ("1", "#8c3a32")], None, "#efe7d6"),           # 砖红（经典风格，浅色描边）
    "D": ([("0", "#8e1a1f"), (".55", "#4a0b10"), ("1", "#1c0406")], "#f6e2d6", "#000000"),     # 黑红
}


def _font(key, weight=None):
    """Load a font; variable fonts are instanced once at `weight` (default 900)."""
    path = fonts.font_path(key)
    ck = (path, weight)
    if ck in _CACHE:
        return _CACHE[ck]
    f = TTFont(path, fontNumber=0)
    if "fvar" in f:
        from fontTools.varLib import instancer
        w = weight or 900
        inst = os.path.join(os.path.dirname(path), f".inst-{os.path.basename(path)}-{w}.ttf")
        if not os.path.isfile(inst):
            instancer.instantiateVariableFont(f, {"wght": w}).save(inst)
        f = TTFont(inst)
    _CACHE[ck] = (f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm)
    return _CACHE[ck]


def has_glyphs(key, text):
    """Characters of `text` the font cannot draw (Japanese display fonts miss some 简体字)."""
    cmap = _font(key)[2]
    return [c for c in text if ord(c) not in cmap]


def _mat(scale, rot_deg, tx, ty):
    """font units -> SVG px: scale, flip y, rotate about the origin, translate."""
    r = math.radians(rot_deg)
    c, s = math.cos(r), math.sin(r)
    return (scale * c, scale * s, scale * s, -scale * c, tx, ty)


def _glyph(ch, key, weight=None):
    f, gs, cmap, upm = _font(key, weight)
    if ord(ch) not in cmap:
        raise SystemExit(f"字体 {key} 没有“{ch}”这个字，换一个字体（python -m botc_sheet fonts 可看列表）")
    return gs[cmap[ord(ch)]], gs, upm


def _bounds(g, gs, m):
    bp = BoundsPen(gs)
    g.draw(TransformPen(bp, m))
    return bp.bounds or (0, 0, 0, 0)


def glyph_path(ch, key, cx, cy, size, rot=0, weight=None):
    """SVG path data for `ch`, its ink centred on (cx, cy), about `size` px per em."""
    g, gs, upm = _glyph(ch, key, weight)
    m = _mat(size / upm, rot, 0, 0)
    x0, y0, x1, y1 = _bounds(g, gs, m)
    m = _mat(size / upm, rot, cx - (x0 + x1) / 2, cy - (y0 + y1) / 2)
    sp = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}")
    g.draw(TransformPen(sp, m))
    return sp.getCommands()


def _points(g, gs, m):
    rp = RecordingPen()
    g.draw(TransformPen(rp, m))
    return [p for _, args in rp.value for p in args]


def _drip(x, y, length, w):
    """A teardrop hanging from (x, y)."""
    r = w * 0.95
    return (f"M{x - w / 2:.1f} {y:.1f} L{x - w / 2:.1f} {y + length:.1f} "
            f"A{r:.1f} {r:.1f} 0 1 0 {x + w / 2:.1f} {y + length:.1f} L{x + w / 2:.1f} {y:.1f} Z")


def _grad(gid, stops):
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")


def _hex(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def _mix(a, b, t):
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(_hex(a), _hex(b)))


def scheme(name):
    """A named scheme, or a colour of your own: "#2b5b6a"（纸面上用，浅色描边）."""
    if name in SCHEMES:
        return SCHEMES[name]
    if isinstance(name, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", name):
        return ([("0", _mix(name, "#ffffff", .2)), (".5", name), ("1", _mix(name, "#000000", .3))], None, "#f1e9d8")
    raise SystemExit(f"未知配色 {name!r}；可用：{', '.join(SCHEMES)}，或 #rrggbb")


def _shadow(uid, dy=6, blur=5, op=.8):
    return (f'<filter id="{uid}sh" x="-20%" y="-30%" width="140%" height="180%">'
            f'<feDropShadow dx="0" dy="{dy}" stdDeviation="{blur}" flood-color="#000" flood-opacity="{op}"/></filter>')


def _per_char(val, i, default, n=0):
    """Per-character option: a single value, a list, or {"下标": 值}（"-1" = 最后一个字）."""
    if val is None:
        return default
    if isinstance(val, dict):
        return val.get(str(i), val.get(str(i - n), default))
    if isinstance(val, (list, tuple)):
        return val[i] if i < len(val) and val[i] is not None else default
    return val


# --------------------------------------------------------------------------- gradient
def _gradient(text, spec, uid):
    key = spec.get("font", "huangyou")
    size = spec.get("size", 170)
    jitter = spec.get("jitter", 1.0)          # 0 = 整齐排列, 1 = 大小/角度错落
    spacing = spec.get("spacing", 6)
    rough = spec.get("rough", 0)              # 边缘毛糙程度（0 关闭，3~5 较明显）
    default = spec.get("scheme", "G")
    rnd = random.Random(spec.get("seed", 7))
    n = len(text)
    drips = spec.get("drips", "red")          # "red" = 只给 R/D 配色的字滴血；true/false；或下标列表
    x = 0.0
    chars = []
    for i, ch in enumerate(text):
        sch_spec = spec.get("schemes")
        if isinstance(sch_spec, str) and sch_spec.startswith("half:"):      # "half:C" = 后一半的字用 C 配色
            sch = sch_spec[5:] if i >= (n + 1) // 2 else default
        elif isinstance(sch_spec, str) and sch_spec.startswith("blend:"):   # "blend:#1f6f7a>#c2632b" = 逐字从一个颜色过渡到另一个
            c1, c2 = sch_spec[6:].split(">")
            sch = _mix(c1, c2, i / max(1, n - 1))
        else:
            sch = _per_char(sch_spec, i, default, n)
        k = _per_char(spec.get("sizes"), i, 1 + jitter * (0.10 if i == 0 else rnd.uniform(-.07, .05)))
        rot = _per_char(spec.get("rots"), i, jitter * rnd.uniform(-5, 5))
        dy = _per_char(spec.get("dys"), i, jitter * rnd.uniform(-7, 7))
        g, gs, upm = _glyph(ch, key, spec.get("weight"))
        s = size * k / upm
        b = _bounds(g, gs, _mat(s, rot, 0, 0))
        m = _mat(s, rot, x - b[0], dy)
        sp = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}")
        g.draw(TransformPen(sp, m))
        d = sp.getCommands()
        bb = _bounds(g, gs, m)
        want = (drips is True) or (drips == "red" and sch in ("R", "D")) or (isinstance(drips, list) and i in drips)
        if want:
            pts = _points(g, gs, m)
            for _ in range(spec.get("drip_count", 3)):
                xx = rnd.uniform(bb[0] + 14, bb[2] - 14)
                near = [p[1] for p in pts if abs(p[0] - xx) < 7]
                if near:
                    ln = rnd.uniform(.10, .26) * size
                    d += " " + _drip(xx, max(near) - 5, ln, rnd.uniform(.028, .045) * size)
                    bb = (bb[0], bb[1], bb[2], max(bb[3], max(near) + ln + 8))
        chars.append((d, sch, bb))
        x += (b[2] - b[0]) + spacing
    pad = size * .12
    x0 = min(c[2][0] for c in chars) - pad
    y0 = min(c[2][1] for c in chars) - pad
    x1 = max(c[2][2] for c in chars) + pad
    y1 = max(c[2][3] for c in chars) + pad * 1.6
    used = sorted({c[1] for c in chars})
    gid = {sname: f"{uid}g{k}" for k, sname in enumerate(used)}
    sh = spec.get("shadow", True)
    defs = (_shadow(uid, 4, 3.5, sh) if isinstance(sh, float) else _shadow(uid)) + "".join(_grad(gid[sname], scheme(sname)[0]) for sname in used)
    if rough:
        defs += (f'<filter id="{uid}ro" x="-10%" y="-10%" width="120%" height="130%"><feTurbulence type="fractalNoise" '
                 f'baseFrequency=".04" numOctaves="3" seed="4" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="{rough}"/></filter>')
    so = size * spec.get("outline", .075)     # 深色外描边
    sl = size * spec.get("inline", .034)      # 浅色内描边
    sb = size * spec.get("bold", 0)           # 加粗：给字身再描一圈同色边（0.02~0.05）
    body = ""
    for layer in (0, 1, 2):                   # 先画所有字的外描边，避免相邻字互相压住
        for d, sname, _ in chars:
            stops, light, dark = scheme(sname)
            if layer == 0:
                body += f'<path d="{d}" fill="{dark}" stroke="{dark}" stroke-width="{so + sb + (sl if light else 0):.1f}" stroke-linejoin="round"/>'
            elif layer == 1 and light:
                body += f'<path d="{d}" fill="{light}" stroke="{light}" stroke-width="{sl + sb:.1f}" stroke-linejoin="round"/>'
            elif layer == 2:
                extra = f' stroke="url(#{gid[sname]})" stroke-width="{sb:.1f}" stroke-linejoin="round"' if sb else ""
                body += f'<path d="{d}" fill="url(#{gid[sname]})"{extra}/>'
    inner = f'<g filter="url(#{uid}ro)">{body}</g>' if rough else body
    flt = f' filter="url(#{uid}sh)"' if spec.get("shadow", True) else ""
    svg = f'<defs>{defs}</defs><g transform="translate({-x0:.1f} {-y0:.1f})"{flt}>{inner}</g>'
    return {"svg": svg, "w": x1 - x0, "h": y1 - y0}


# --------------------------------------------------------------------------- symbols
_SUITS = {
    "♠": "M0 -50 C-8 -30 -46 -6 -46 20 C-46 40 -22 50 -6 32 C-7 44 -12 52 -18 58 L18 58 C12 52 7 44 6 32 C22 50 46 40 46 20 C46 -6 8 -30 0 -50 Z",
    "♥": "M0 54 C-10 40 -50 14 -50 -18 C-50 -44 -14 -52 0 -26 C14 -52 50 -44 50 -18 C50 14 10 40 0 54 Z",
    "♦": "M0 -58 L40 0 L0 58 L-40 0 Z",
    "♣": "M0 -54 A23 23 0 1 1 15 -12 A23 23 0 1 1 6 24 C7 40 12 50 18 58 L-18 58 C-12 50 -7 40 -6 24 A23 23 0 1 1 -15 -12 A23 23 0 1 1 0 -54 Z",
}


def suit(sym, x, y, size, fill, rot=0):
    return f'<path d="{_SUITS[sym]}" transform="translate({x:.1f} {y:.1f}) rotate({rot}) scale({size / 116:.3f})" fill="{fill}"/>'


# --------------------------------------------------------------------------- cards / chips / neon / seal
def _cards(text, spec, uid):
    key = spec.get("font", "huangyou")
    dark = spec.get("dark", False)            # True = 深色牌面 + 鎏金字
    sz = spec.get("size", 128)
    suits = spec.get("suits", "♠♥♣♦")
    n = len(text)
    step, cw, chh = 164, 148, 208
    W = step * (n - 1) + cw + 60
    H = chh + 70
    body = ""
    for i, ch in enumerate(text):
        x = 30 + cw / 2 + step * i
        y = H / 2 + abs(i - (n - 1) / 2) * 9 - 8
        rot = (i - (n - 1) / 2) * 6.3
        s = suits[i % len(suits)]
        red = s in "♥♦"
        ink = "#b5121b" if red else "#111111"
        face = ("#8f1018" if red else "#141414") if dark else "#f7f1e1"
        deco = "#e9c96a" if dark else ink
        fill = f'url(#{uid}g)" stroke="#2a1a04" stroke-width="1.2' if dark else ink
        body += (f'<g transform="rotate({rot:.1f} {x:.1f} {y:.1f})" filter="url(#{uid}sh)">'
                 f'<rect x="{x - cw / 2:.1f}" y="{y - chh / 2:.1f}" width="{cw}" height="{chh}" rx="13" fill="{face}" stroke="#c9a54e" stroke-width="3"/>'
                 f'<rect x="{x - cw / 2 + 8:.1f}" y="{y - chh / 2 + 8:.1f}" width="{cw - 16}" height="{chh - 16}" rx="9" fill="none" stroke="{deco}" stroke-width="1.2" opacity=".5"/>'
                 + suit(s, x - 50, y - 80, 26, deco) + suit(s, x + 50, y + 80, 26, deco, 180)
                 + f'<path d="{glyph_path(ch, key, x, y + 2, sz, weight=spec.get("weight"))}" fill="{fill}"/></g>')
    return {"svg": f'<defs>{_shadow(uid)}{_grad(uid + "g", SCHEMES["G"][0])}</defs>{body}', "w": W, "h": H}


def _chips(text, spec, uid):
    key = spec.get("font", "serif")
    cols = spec.get("colors", ["#a5121a", "#151515", "#0f6b3c", "#1b3f8f"])
    r, step = 84, 172
    n = len(text)
    W, H = step * (n - 1) + 2 * r + 40, 2 * r + 50
    body = ""
    for i, ch in enumerate(text):
        x, y, c = 20 + r + step * i, H / 2 + (6 if i % 2 else -6), cols[i % len(cols)]
        body += (f'<g filter="url(#{uid}sh)"><circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="#f3e2b0" stroke-width="3"/>'
                 f'<circle cx="{x}" cy="{y}" r="{r - 10}" fill="none" stroke="#f7f1e1" stroke-width="15" stroke-dasharray="{2 * math.pi * (r - 10) / 16:.2f}" stroke-dashoffset="8"/>'
                 f'<circle cx="{x}" cy="{y}" r="{r - 21}" fill="{c}" stroke="#e2b94e" stroke-width="2.5"/>'
                 f'<path d="{glyph_path(ch, key, x, y, spec.get("size", 92), weight=spec.get("weight"))}" fill="url(#{uid}g)" stroke="#2a1a04" stroke-width="1.2"/></g>')
    return {"svg": f'<defs>{_shadow(uid)}{_grad(uid + "g", SCHEMES["G"][0])}</defs>{body}', "w": W, "h": H}


def _neon(text, spec, uid):
    key = spec.get("font", "xiaowei")
    cols = spec.get("colors", ["#ff3b5c", "#ffd86b", "#ffd86b", "#38e8ff"])
    size, step = spec.get("size", 172), 170
    n = len(text)
    W, H = step * n + 40, size + 70
    defs = (f'<filter id="{uid}g" x="-30%" y="-40%" width="160%" height="180%"><feGaussianBlur stdDeviation="7" result="b"/>'
            f'<feGaussianBlur in="SourceGraphic" stdDeviation="2.2" result="c"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/>'
            f'<feMergeNode in="c"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')
    body = ""
    for i, ch in enumerate(text):
        d = glyph_path(ch, key, 20 + step / 2 + step * i, H / 2, size, weight=spec.get("weight"))
        body += (f'<g filter="url(#{uid}g)"><path d="{d}" fill="none" stroke="{cols[i % len(cols)]}" stroke-width="4.2" stroke-linejoin="round"/></g>'
                 f'<path d="{d}" fill="none" stroke="#fff" stroke-width="1.3" opacity=".9"/>')
    return {"svg": f"<defs>{defs}</defs>{body}", "w": W, "h": H}


def _seal(text, spec, uid):
    key = spec.get("font", "mashan")
    n = len(text)
    step = 165
    W, H = step * (n - 1) + 200, 250
    defs = (_shadow(uid) + _grad(uid + "i", SCHEMES["I"][0])
            + f'<filter id="{uid}ro"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="3" seed="3" result="n"/>'
              f'<feDisplacementMap in="SourceGraphic" in2="n" scale="5"/></filter>')
    rnd = random.Random(3)
    body = ""
    for i, ch in enumerate(text[:-1]):
        d = glyph_path(ch, key, 95 + step * i, H / 2 + (i % 2) * 8, rnd.choice([190, 165, 175]), rot=rnd.uniform(-5, 5))
        body += f'<path d="{d}" fill="#0a0a0a" stroke="#0a0a0a" stroke-width="11" stroke-linejoin="round"/><path d="{d}" fill="url(#{uid}i)"/>'
    x, y = 100 + step * (n - 1), H / 2 + 6
    body += (f'<g transform="rotate(6 {x} {y})" filter="url(#{uid}ro)"><rect x="{x - 78}" y="{y - 78}" width="156" height="156" rx="12" fill="#b5121b" stroke="#7a0a10" stroke-width="3"/>'
             f'<rect x="{x - 67}" y="{y - 67}" width="134" height="134" rx="6" fill="none" stroke="#f7e9d0" stroke-width="3"/>'
             f'<path d="{glyph_path(text[-1], spec.get("seal_font", "serif"), x, y, 112)}" fill="#f7e9d0"/></g>')
    return {"svg": f'<defs>{defs}</defs><g filter="url(#{uid}sh)">{body}</g>', "w": W, "h": H}


STYLES = {"gradient": _gradient, "cards": _cards, "chips": _chips, "neon": _neon, "seal": _seal}


def build(text, spec=None, uid="tt"):
    spec = dict(spec or {})
    style = spec.get("style", "gradient")
    if style not in STYLES:
        raise SystemExit(f"未知标题样式 {style!r}；可用：{', '.join(STYLES)}")
    return STYLES[style](text, spec, uid)


def placed(text, spec, cx, cy, max_w, max_h, uid="tt"):
    """SVG fragment scaled to fit inside a max_w × max_h box centred on (cx, cy)."""
    t = build(text, spec, uid)
    k = min(max_w / t["w"], max_h / t["h"]) * (spec or {}).get("scale", 1)
    return f'<g transform="translate({cx - t["w"] * k / 2:.1f} {cy - t["h"] * k / 2:.1f}) scale({k:.4f})">{t["svg"]}</g>'


# 备选标题：python -m botc_sheet titles 会把这些逐个画在标题区上，编号供作者挑选。
# 选中后把对应的字典原样写进 sheet.json 的 "title"。
PRESETS = [
    ("庆科黄油 · 首字血红 + 鎏金", {"style": "gradient", "font": "huangyou", "scheme": "G", "schemes": {"0": "R"}}),
    ("粗宋 · 前半血红 + 黑金，整齐", {"style": "gradient", "font": "serif", "scheme": "K", "schemes": {"0": "R", "1": "R"}, "jitter": 0}),
    ("小薇 · 首字血红 + 象牙白", {"style": "gradient", "font": "xiaowei", "scheme": "I", "schemes": {"0": "R"}}),
    ("毛笔楷书 · 首字血红 + 鎏金", {"style": "gradient", "font": "mashan", "scheme": "G", "schemes": {"0": "R"}, "size": 190}),
    ("庆科黄油 · 幽绿", {"style": "gradient", "font": "huangyou", "scheme": "E", "drips": False}),
    ("快乐体 · 首尾血红 + 鎏金", {"style": "gradient", "font": "kuaile", "scheme": "G", "schemes": {"0": "R", "-1": "R"}}),
    ("粗宋 · 全血红滴血", {"style": "gradient", "font": "serif", "scheme": "R", "drips": True, "rough": 4}),
    ("小薇 · 银蓝", {"style": "gradient", "font": "xiaowei", "scheme": "S", "schemes": {"0": "R"}}),
    ("扑克牌（庆科黄油）", {"style": "cards", "font": "huangyou"}),
    ("扑克牌 · 深色牌面鎏金字", {"style": "cards", "font": "serif", "dark": True, "size": 122}),
    ("筹码", {"style": "chips"}),
    ("霓虹灯招牌", {"style": "neon"}),
    ("毛笔 + 末字朱印", {"style": "seal"}),
    ("狂草 · 首字血红 + 银蓝（难认）", {"style": "gradient", "font": "maocao", "scheme": "S", "schemes": {"0": "R"}, "size": 210}),
]
