"""Lay out a script sheet: script JSON + sheet.json (layout/style) → HTML → screenshot → JPG."""
import base64
import html
import io
import json
import os
import re
import sys

from PIL import Image

from . import background, fonts, icons, title

TEAM_TITLES = {
    "townsfolk": ("善良阵营·镇民", "good"),
    "outsider": ("善良阵营·外来者", "good"),
    "minion": ("邪恶阵营·爪牙", "evil"),
    "demon": ("邪恶阵营·恶魔", "evil"),
    "traveler": ("旅行者", "traveler"),
    "traveller": ("旅行者", "traveler"),
    "fabled": ("传奇角色·说书人", "fabled"),
    "loric": ("奇遇角色", "loric"),
}
TEAM_ORDER = ["townsfolk", "outsider", "minion", "demon", "traveler", "fabled", "loric"]

DEFAULT_STYLE = {
    "good": "#1d4f91",           # 善良角色名 / 小标题
    "evil": "#a3161c",           # 邪恶角色名 / 小标题
    "traveler": "#6b4a8f",
    "fabled": "#a8851f",
    "loric": "#2f7d4f",
    "text": "#2a2522",           # 能力正文
    "english": "#6f6a63",
    "kw_good": "#1d4f91",        # 正文里的关键词
    "kw_evil": "#b3171c",
    "kw_gold": "#b0780c",
    "kw_mad": "#7b3fa0",         # “疯狂”是紫色
    "mark": "♠",                 # 小标题前的符号：♠♥♦♣，或任意字符，或 ""
    "token": "circle",           # 夜晚标记：circle = 月亮/太阳图标 + 红底圆牌的爪/魔；plain = 爪/魔只写字；text = 月/爪/魔/日 全写字
    "strip_label": "#ecd9a0",
    "strip_text": "#f3ead2",
    "byline": "#f3ead2",
    "byline_shadow": "0 1px 3px #000,0 0 6px rgba(0,0,0,.7)",
    "strip": "spread",           # 夜晚条：spread = 图标铺满整条；packed = 两列竖排标题 + 图标紧凑排列（经典风格）
    "rules": "note",             # 额外规则放哪：note = 右上角纸条，bottom = 正文末尾的灰框
    "players_in_header": False,
    "footer": "#f3ead2",
    "note_text": "#3a2c1c",
    "note_name": "#8c1d1d",
    "jinx_bg": "rgba(110,102,90,.26)",
    "name_px": 17.5,             # 角色名字号
    "body_px": 12.6,             # 能力正文字号、行距
    "body_lh": 1.44,
    "museum_marks": True,        # 括号里的说明用斜体，[+1 外来者] 这类加灰底
    "solo_center": True,         # 一行只有一个角色时居中
    "glossary": "auto",          # 底部名词解释框：auto = 放得下才放，False = 不要
    "icon": 46,                  # 角色图标边长（模板像素，会随整体缩放）
    "max_scale": 1.30,           # 内容少时最多放大到多少
    "min_scale": 0.62,
    "columns_gap": 26,
}

DEFAULT_KEYWORDS = {
    "good": ["善良阵营", "善良玩家", "善良角色", "善良的", "善良", "镇民", "外来者"],
    "evil": ["邪恶阵营", "邪恶玩家", "邪恶角色", "邪恶的", "邪恶", "恶魔", "爪牙", "死亡", "处决", "醉酒", "中毒", "起死回生"],
    "gold": ["审判日"],
    "mad": ["“疯狂”", "\"疯狂\"", "「疯狂」", "‘疯狂’", "疯狂"],      # 博物馆连引号一起是紫色
}

MOON = ('<svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="21" fill="#131c3a" stroke="#d9b65e" stroke-width="2.5"/>'
        '<circle cx="24" cy="24" r="16.5" fill="none" stroke="#d9b65e" stroke-width=".8" opacity=".6"/>'
        '<path d="M30 12 A13 13 0 1 0 36 30 A10.5 10.5 0 1 1 30 12 Z" fill="#f4e3a6"/><circle cx="33" cy="15" r="1.3" fill="#f4e3a6"/></svg>')
SUN = ('<svg viewBox="0 0 48 48"><circle cx="24" cy="24" r="21" fill="#3a2408" stroke="#d9b65e" stroke-width="2.5"/>'
       '<g stroke="#f6c54a" stroke-width="2.6" stroke-linecap="round">'
       + "".join(f'<path d="M24 24 m0 -17 v5" transform="rotate({a} 24 24)"/>' for a in range(0, 360, 45))
       + '</g><circle cx="24" cy="24" r="8" fill="#f6c54a"/></svg>')


# ------------------------------------------------------------------------------ data
def load_config(path):
    cfg = json.load(open(path, encoding="utf-8"))
    cfg["_dir"] = os.path.dirname(os.path.abspath(path))
    return cfg


def _p(cfg, rel):
    return rel if os.path.isabs(rel) else os.path.join(cfg["_dir"], rel)


def split_script(data):
    """Script JSON → (meta, roles, rules).

    Jinxes come in two shapes and both end up on the first role's `jinxes` list:
    the official `jinxes: [{id, reason}]` field, and separate entries whose team is
    "a jinxed" and whose name is "角色A & 角色B" (the 集石 format).  Entries that are not
    about two roles of this script, and `_meta.status / state / bootlegger`, are house rules."""
    meta = next((r for r in data if isinstance(r, dict) and r.get("id") == "_meta"), {})
    items = [r for r in data if isinstance(r, dict) and r.get("id") != "_meta" and r.get("name")]
    is_jinx = lambda r: "jinx" in str(r.get("team", "")).lower() or "_meta" in str(r.get("id", ""))   # noqa: E731
    roles = [dict(r, jinxes=list(r.get("jinxes") or []), team="traveler" if r.get("team") == "traveller" else r.get("team"))
             for r in items if not is_jinx(r)]
    by_name = {r["name"]: r for r in roles}
    rules = []
    for key in ("status", "state"):
        for x in meta.get(key) or []:
            if isinstance(x, dict):
                text = x.get("skill") or x.get("stateDescription") or x.get("stateDesc") or ""
                if text:
                    rules.append({"name": x.get("name") or x.get("stateName") or "", "text": re.sub(r"<br\s*/?>", "\n", text).strip()})
    rules += [{"text": x} for x in meta.get("bootlegger") or [] if isinstance(x, str) and x.strip()]
    for j in (r for r in items if is_jinx(r)):
        text = j.get("ability") or ""
        pair = [p.strip() for p in re.split(r"\s*[&＆]\s*", j["name"])]
        if len(pair) == 2 and all(p in by_name for p in pair):
            a, b = by_name[pair[0]], by_name[pair[1]]
            known = [(x["id"], x.get("reason")) for x in a["jinxes"]] + [(a["id"], x.get("reason")) for x in b["jinxes"] if x["id"] == a["id"]]
            if (b["id"], text) not in known and not any(i == b["id"] for i, _ in known):
                a["jinxes"].append({"id": b["id"], "reason": text})
        elif text:
            name = re.sub(r"^特殊规则[:：]\s*", "", j["name"])
            rules.append({"name": name, "text": text})
    return meta, roles, rules


def load_script(cfg):
    data = json.load(open(_p(cfg, cfg["script"]), encoding="utf-8"))
    meta, roles, rules = split_script(data)
    hide = set(cfg.get("hide_roles", []))            # 不印在图上的角色（比如只是用来放规则的传奇角色），按名字或 id
    roles = [r for r in roles if r.get("name") not in hide and r.get("id") not in hide]
    cfg["_meta_rules"] = rules
    cfg["_meta"] = meta
    return meta, roles


def info_positions(meta, roles, cfg=None):
    """Where 爪牙信息 / 恶魔信息 sit among the first-night numbers.  Same rule as trident-botc:
    the script may say so (`_meta.minionInfo` / `demonInfo`); otherwise it depends on which of the
    two common numbering schemes the script uses (one- or two-digit numbers vs hundreds and thousands)."""
    night = (cfg or {}).get("night", {})
    if "info_after" in night:
        return night["info_after"], night["info_after"]
    num = lambda v: v if isinstance(v, (int, float)) else 0    # noqa: E731
    orders = sorted(r["firstNight"] for r in roles
                    if r.get("team") in ("townsfolk", "outsider", "minion", "demon") and num(r.get("firstNight")) > 0)
    default = (2000, 3000) if orders and orders[len(orders) // 2] > 200 else (4.5, 7.5)
    return num(meta.get("minionInfo")) or default[0], num(meta.get("demonInfo")) or default[1]


def night_order(roles, cfg, which):
    """Ids/tokens top→bottom.  Tokens: dusk, minioninfo, demoninfo, dawn."""
    night = cfg.get("night", {})
    if night.get(which):
        return night[which]
    key = "firstNight" if which == "first" else "otherNight"
    acting = sorted((r for r in roles if (r.get(key) or 0) > 0), key=lambda r: r[key])
    out = ["dusk"]
    if which == "first":
        mi, di = info_positions(cfg.get("_meta", {}), roles, cfg)
        out += ([r["id"] for r in acting if r[key] < mi] + ["minioninfo"] + [r["id"] for r in acting if mi <= r[key] < di]
                + ["demoninfo"] + [r["id"] for r in acting if r[key] >= di])
    else:
        out += [r["id"] for r in acting]
    return out + ["dawn"]


def build_sections(roles, cfg):
    """Rows of sections.  Each row is 1 (full width, two columns) or 2 (side by side) sections."""
    by_team = {}
    for r in roles:
        by_team.setdefault((r.get("team") or "").lower(), []).append(r)
    by_id = {r["id"]: r for r in roles}

    def sec(spec):
        if isinstance(spec, str):
            t, kind = TEAM_TITLES.get(spec, (spec, "good"))
            return {"title": t, "kind": kind, "roles": by_team.get(spec, [])}
        return {"title": spec["title"], "kind": spec.get("kind", "good"),
                "roles": [by_id[i] for i in spec["roles"] if i in by_id] if "roles" in spec else by_team.get(spec.get("team"), [])}

    if cfg.get("sections"):
        rows = [[sec(s) for s in (row if isinstance(row, list) else [row])] for row in cfg["sections"]]
    else:
        teams = [t for t in TEAM_ORDER if by_team.get(t)] + [t for t in by_team if t not in TEAM_ORDER and t not in ("traveller",)]
        rows = [[sec(t)] for t in teams]
        # 恶魔只有一个、后面还有传奇/奇遇角色时，把它们并排放，省一行
        for i in range(len(rows) - 1):
            a, b = rows[i][0], rows[i + 1][0]
            if a["kind"] == "evil" and a["title"].endswith("恶魔") and len(a["roles"]) == 1 and b["kind"] in ("fabled", "loric") and len(b["roles"]) == 1:
                rows[i:i + 2] = [[a, b]]
                break
        # 奇遇角色和传奇角色并排（博物馆的排法：奇遇在左，传奇在右）
        flat = [r[0]["kind"] if len(r) == 1 else "" for r in rows]
        if "fabled" in flat and "loric" in flat:
            f, l = rows[flat.index("fabled")][0], rows[flat.index("loric")][0]
            rows = [r for r in rows if not (len(r) == 1 and r[0]["kind"] in ("fabled", "loric"))] + [[l, f]]
    return [[s for s in row if s["roles"]] for row in rows if any(s["roles"] for s in row)]


# ------------------------------------------------------------------------------ html pieces
def colorize(text, kw, style):
    """Escape and wrap alignment keywords in coloured spans (longest match first)."""
    table = {}
    for group, cls in (("good", "kg"), ("evil", "ke"), ("gold", "ko"), ("mad", "km")):
        for w in kw.get(group, []):
            table[w] = cls
    if not table:
        return html.escape(text)
    rx = re.compile("|".join(re.escape(w) for w in sorted(table, key=len, reverse=True)))
    out, pos = [], 0
    for m in rx.finditer(text):
        out.append(html.escape(text[pos:m.start()]))
        out.append(f'<b class="{table[m.group()]}">{html.escape(m.group())}</b>')
        pos = m.end()
    out.append(html.escape(text[pos:]))
    res = "".join(out)
    if style.get("museum_marks"):                    # 博物馆的排法：括号里的补充说明用斜体，[+1 外来者] 这类配置变动加灰底
        res = re.sub(r"（[^（）]*）|\([^()]*\)", lambda m: f'<i class="pa">{m.group()}</i>', res)
        res = re.sub(r"\[[^\[\]]*\]", lambda m: f'<span class="su{" nw" if len(re.sub("<[^>]+>", "", m.group())) <= 12 else ""}">{m.group()}</span>', res)
    res = re.sub(r"晚\*|\[[+-]\d+(?:~\d+)?", lambda m: f'<span class="nb">{m.group()}</span>', res)     # “夜晚*”的星号、“[+0~2”不从中间断行
    return res


def mark_html(mark, color):
    if not mark:
        return ""
    if mark in title._SUITS:
        return f'<svg class="mk" viewBox="-60 -62 120 124">{title.suit(mark, 0, 0, 116, color)}</svg>'
    return f'<span class="mkt" style="color:{color}">{html.escape(mark)}</span>'


class Icons:
    def __init__(self, cfg, roles):
        self.cfg, self.cache, self.missing = cfg, {}, []
        self.by_id = {r["id"]: r for r in roles}
        self.dir = _p(cfg, cfg.get("icons_dir", "icons"))
        self.official = cfg.get("official_icons_dir") or os.environ.get("BOTC_OFFICIAL_ICONS")
        self.cache_dir = os.environ.get("BOTC_SHEET_CACHE") or os.path.join(cfg["_dir"], ".icon-cache")

    def get(self, rid, px=176, gray=False):
        k = (rid, px, gray)
        if k not in self.cache:
            r = self.by_id.get(rid, {})
            img = None
            local = os.path.join(self.dir, rid + ".png")       # icons/<id>.png 优先，可放高清原图
            if os.path.isfile(local):
                img = Image.open(local).convert("RGBA")
            if img is None:
                img = icons.load(r.get("image"), self.cache_dir, self.official, self.cfg.get("offline", False), (self.cfg["_dir"],))
            if img is None:
                if rid not in self.missing:
                    self.missing.append(rid)
                self.cache[k] = None
            else:
                self.cache[k] = icons.data_uri(img, px, gray)
        return self.cache[k]

    def img(self, rid, cls="", px=176, gray=False):
        uri = self.get(rid, px, gray)
        if uri:
            return f'<img class="{cls}" src="{uri}">'
        name = self.by_id.get(rid, {}).get("name", "?")
        return f'<span class="{cls} noicon">{html.escape(name[:1])}</span>'


def role_html(r, cfg, ic, style, kw, kind):
    en = cfg.get("english", {}).get(r["id"]) or r.get("englishName") or r.get("name_en") or ""
    out = [f'<div class="role k-{kind}">', ic.img(r["id"], "ri"), '<div class="rt">',
           f'<div class="rn"><span class="nm">{html.escape(r["name"])}</span>'
           + (f'<span class="en">{html.escape(en)}</span>' if en else "") + "</div>",
           f'<div class="ab">{colorize(r.get("ability", ""), kw, style)}</div>']
    merged = {}                                   # 文字相同的相克合并成一条，图标并排
    hidden = [tuple(h) for h in cfg.get("hide_jinxes", [])]   # 已经写进额外规则、不想在角色下重复的相克
    for j in r.get("jinxes") or []:
        if (r["id"], j["id"]) in hidden:
            continue
        merged.setdefault(j.get("reason", ""), []).append(j["id"])
    for reason, ids in merged.items():
        label = cfg.get("jinx_label", "相克规则")
        pics = "".join(ic.img(i, "ji", 96, gray=True) for i in ids)
        out.append(f'<div class="jx">{pics}<span>（{label}：{html.escape(reason)}）</span></div>')
    note = cfg.get("notes", {}).get(r["id"])
    if note:
        out.append(f'<div class="jx nt"><span>（{cfg.get("note_label", "补充说明")}：{html.escape(note)}）</span></div>')
    out.append("</div></div>")
    return "".join(out)


def strip_html(order, label, ic, style, height=0):
    cells = []
    for item in order:
        if item in ("dusk", "dawn") and style["token"] == "text":
            cells.append(f'<div class="tk"><span class="tok plain">{"月" if item == "dusk" else "日"}</span></div>')
        elif item == "dusk":
            cells.append(f'<div class="tk">{MOON}</div>')
        elif item == "dawn":
            cells.append(f'<div class="tk">{SUN}</div>')
        elif item in ("minioninfo", "demoninfo"):
            ch = "爪" if item == "minioninfo" else "魔"
            cells.append(f'<div class="tk"><span class="tok {"plain" if style["token"] == "text" else style["token"]}">{ch}</span></div>')
        else:
            cells.append(f'<div class="tk">{ic.img(item, "si", 128)}</div>')
    if style.get("strip") == "packed" and len(label) == 4:      # 两列竖排：首个｜夜晚
        lab = f'<div class="sl"><span>{html.escape(label[0])}<br>{html.escape(label[1])}</span><span>{html.escape(label[2])}<br>{html.escape(label[3])}</span></div>'
    else:
        lab = f'<div class="sl">{html.escape(label)}</div>'
    var = ""
    if style.get("strip") == "packed" and height:              # 图标按数量定大小（最大 44），从窄条顶上往下排
        size = max(16, min(style.get("strip_icon", 44), (height - 60) // max(1, len(cells)) - 7))
        var = f' style="--tk:{size}px;gap:{min(7, size / 4):.1f}px"'
    return f'{lab}<div class="sc"{var}>{"".join(cells)}</div>'


CSS = r"""
@font-face{font-family:"SheetSans";src:url("file://%(sans)s");font-weight:100 900}
@font-face{font-family:"SheetSerif";src:url("file://%(serif)s");font-weight:200 900}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{width:%(W)spx;height:%(H)spx;position:relative;overflow:hidden;background:#111 %(bg)s;background-size:100%% 100%%;
  font-family:"SheetSans","Noto Sans CJK SC","Source Han Sans SC","PingFang SC","Microsoft YaHei",sans-serif;color:%(text)s;
  -webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}
.abs{position:absolute}
#main{--s:1;overflow:hidden}
#fit{width:100%%}
.sec-row{display:flex;gap:calc(%(gap)spx*var(--s));margin-bottom:calc(5px*var(--s))}
.sec{flex:1 1 0;min-width:0}
.sh{display:flex;align-items:center;gap:calc(7px*var(--s));margin:calc(3px*var(--s)) 0 calc(5px*var(--s));
  font-family:"SheetSerif","Noto Serif CJK SC",serif;font-weight:900;font-size:calc(21px*var(--s));letter-spacing:.06em;line-height:1.15}
.sh i{flex:1;height:0;border-top:calc(1.2px*var(--s)) solid %(header_line)s;opacity:%(header_line_op)s;margin-left:calc(4px*var(--s))}
.mk{width:calc(20px*var(--s));height:calc(21px*var(--s));flex:none}
.mkt{font-size:calc(20px*var(--s));line-height:1}
.cols{column-count:2;column-gap:calc(%(gap)spx*var(--s))}
.sec-row.half .cols{column-count:1}
.role{display:flex;gap:calc(9px*var(--s));break-inside:avoid;padding:calc(2.5px*var(--s)) calc(5px*var(--s)) calc(4.5px*var(--s)) calc(8px*var(--s))}
.ri{width:calc(%(icon)spx*var(--s));height:calc(%(icon)spx*var(--s));flex:none;object-fit:contain;margin-top:calc(1px*var(--s))}
.noicon{display:flex;align-items:center;justify-content:center;border:1.5px dashed #9a8f7c;border-radius:50%%;color:#9a8f7c;
  font:700 calc(18px*var(--s)) "SheetSerif",serif}
.rt{flex:1;min-width:0}
.rn{display:flex;align-items:baseline;gap:calc(9px*var(--s));line-height:1.2}
.nm{font-family:"SheetSerif","Noto Serif CJK SC",serif;font-weight:900;font-size:calc(%(name_px)spx*var(--s));letter-spacing:.03em}
.en{font-family:"SheetSerif",Georgia,serif;font-weight:400;font-size:calc(11.5px*var(--s));color:%(english)s;letter-spacing:.04em}
.k-good .nm{color:%(good)s}.k-evil .nm{color:%(evil)s}.k-fabled .nm{color:%(fabled)s}.k-loric .nm{color:%(loric)s}.k-traveler .nm{color:%(traveler)s}
.ab{font-weight:%(body_weight)s;font-size:calc(%(body_px)spx*var(--s));line-height:%(body_lh)s;margin-top:calc(1.5px*var(--s));text-align:justify;word-break:break-all;line-break:strict}
.ab .pa{font-style:italic}.ab .su b{color:inherit;font-weight:inherit}.ab .su.nw,.ab .nb{white-space:nowrap}.ab .su{background:rgba(110,102,90,.22);border-radius:2px;padding:0 .15em}
.ab{letter-spacing:%(body_ls)sem}
.sec-row.solo .cols{width:72%%;margin:0 auto}
.gloss{margin:calc(10px*var(--s)) calc(70px*var(--s)) 0;padding:calc(6px*var(--s)) calc(16px*var(--s)) calc(7px*var(--s));border:calc(2px*var(--s)) solid #6d665c;
  border-radius:calc(10px*var(--s));background:rgba(120,112,100,.30)}
.gloss h5{margin:calc(2px*var(--s)) 0 0;font-family:"SheetSerif",serif;font-weight:900;font-size:calc(15px*var(--s));line-height:1.2}
.gloss p{margin:0 0 calc(2px*var(--s));font-weight:%(body_weight)s;font-size:calc(11.4px*var(--s));line-height:1.3;letter-spacing:%(body_ls)sem}
.gloss p b{font-weight:700}
.ab b{font-weight:%(kw_weight)s}.kg{color:%(kw_good)s}.ke{color:%(kw_evil)s}.ko{color:%(kw_gold)s}.km{color:%(kw_mad)s}
.jx{display:flex;align-items:center;gap:calc(7px*var(--s));margin-top:calc(4px*var(--s));padding:calc(3.5px*var(--s)) calc(10px*var(--s));
  background:%(jinx_bg)s;border-radius:calc(7px*var(--s));font-size:calc(10px*var(--s));line-height:1.35;font-weight:700;font-style:italic;color:#2f2a25}
.jx.nt{padding-left:calc(14px*var(--s))}
.ji{width:calc(21px*var(--s));height:calc(21px*var(--s));flex:none;object-fit:contain;opacity:.85}
.ji.noicon{font-size:calc(10px*var(--s))}
.strip{display:flex;flex-direction:column;align-items:center}
.sl{font-family:"SheetSerif",serif;font-weight:900;font-size:12px;letter-spacing:.08em;color:%(strip_label)s;white-space:nowrap;
  text-shadow:0 1px 2px #000;padding:2px 0 10px}
.sc{flex:1;min-height:0;width:100%%;display:flex;flex-direction:column;align-items:center;justify-content:space-between}
.tk{flex:0 1 46px;min-height:0;width:100%%;display:flex;align-items:center;justify-content:center}
.tk svg,.tk img,.tk .noicon{height:100%%;max-height:44px;aspect-ratio:1;width:auto;object-fit:contain;filter:drop-shadow(0 1px 2px rgba(0,0,0,.6))}
.tk .noicon{font-size:14px;color:#ddd;border-color:#bbb}
.tok{height:100%%;max-height:40px;aspect-ratio:1;display:flex;align-items:center;justify-content:center;
  font-family:"SheetSerif",serif;font-weight:900;font-size:20px;color:%(strip_text)s}
.tok.circle{border-radius:50%%;background:radial-gradient(circle at 40%% 35%%,#9a1d22,#5c0b10);border:2px solid #d9b65e;box-shadow:0 1px 3px rgba(0,0,0,.6)}
.tok.plain{font-size:26px;text-shadow:0 1px 3px #000}
#byline{transform:translate(-50%%,-50%%);white-space:nowrap;font-family:"SheetSerif",serif;font-weight:900;font-size:%(byline_px)spx;
  letter-spacing:.12em;color:%(byline)s;text-shadow:%(byline_shadow)s}
#byline s{text-decoration:none;opacity:.55;margin:0 .9em;font-weight:400}
#topnote{box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;padding:6px 18px;font-family:"SheetSerif",serif;color:#3a2f22;
  background:linear-gradient(180deg,#e3cfa6,#d9c297 60%%,#d2b98b);border:1px solid #b79f72;border-radius:3px 9px 4px 8px;
  box-shadow:0 2px 5px rgba(60,40,10,.28),inset 0 0 14px rgba(120,90,40,.22)}
#topnote h4{margin:0 0 3px;text-align:center;font-weight:900;font-size:17px;letter-spacing:.14em;display:flex;align-items:center;justify-content:center;gap:12px}
#topnote h4 i{width:8px;height:8px;background:#6b5536;transform:rotate(45deg)}
#topnote p{margin:0 0 2px;font-weight:700;font-size:var(--fs);line-height:1.42;text-align:justify}
#topnote p b{font-weight:900}
#note{display:flex;flex-direction:column;justify-content:center;font-family:"SheetSerif",serif;color:%(note_text)s;--n:1}
#note h4{margin:0 0 calc(5px*var(--n));text-align:center;font-weight:900;font-size:calc(15px*var(--n));letter-spacing:.22em}
#note h4::before,#note h4::after{content:"✥";font-size:.8em;margin:0 .7em;opacity:.7;letter-spacing:0}
#note p{margin:0 0 calc(3px*var(--n));font-weight:600;font-size:calc(12.5px*var(--n));line-height:1.5;text-align:justify}
#note p b{color:%(note_name)s;font-weight:900}
#footer{transform:translate(-50%%,-50%%);text-align:center;white-space:nowrap;font-family:"SheetSerif",serif;color:%(footer)s;text-shadow:0 1px 3px #000}
#footer div:first-child{font-weight:900;font-size:13.5px;letter-spacing:.14em}
#footer div+div{font-weight:600;font-size:9.5px;letter-spacing:.12em;opacity:.85;margin-top:3px}
.sh em{font-style:normal;font-family:"SheetSans",sans-serif;font-weight:700;font-size:calc(15px*var(--s));color:%(text)s;letter-spacing:.08em;margin-left:calc(6px*var(--s))}
.rules-box{margin:calc(8px*var(--s)) calc(60px*var(--s)) 0;padding:calc(8px*var(--s)) calc(16px*var(--s));border:calc(2px*var(--s)) solid #6d665c;
  border-radius:calc(10px*var(--s));background:rgba(120,112,100,.30)}
.rules-box h5{margin:calc(3px*var(--s)) 0 0;font-family:"SheetSerif",serif;font-weight:900;font-size:calc(15px*var(--s));color:%(evil)s}
.rules-box h5.rt0{text-align:center;color:%(text)s;letter-spacing:.2em;margin-bottom:calc(2px*var(--s))}
.rules-box p{margin:0 0 calc(3px*var(--s));font-size:calc(12.2px*var(--s));line-height:1.45}
.rules-box p b{font-weight:600}
.strip.packed .sl{display:flex;gap:2px;font-family:"SheetSans",sans-serif;font-weight:900;font-size:17px;line-height:1.1;letter-spacing:0;color:#fff;padding:0 0 10px;white-space:normal}
.strip.packed{justify-content:flex-start}
.strip.packed .sc{flex:0 1 auto;justify-content:flex-start;gap:7px}
.strip.packed .tk{flex:0 0 var(--tk,31px)}
.strip.packed .tk svg,.strip.packed .tk img,.strip.packed .tk .noicon{max-height:var(--tk,31px)}
.strip.packed .tok{max-height:calc(var(--tk,31px)*.9);font-size:calc(var(--tk,31px)*.48);border-width:1.5px}
#footer.big div{font-family:"SheetSans",sans-serif;font-weight:900;font-size:16px;letter-spacing:.04em;opacity:1;margin:0;line-height:1.25}
.strip.lined .sl{font-size:13px;padding:0 0 9px;margin-bottom:10px;border-bottom:1px solid rgba(214,196,150,.5);width:78%%;text-align:center}
.tok.ring{border-radius:50%%;border:1.6px solid rgba(255,255,255,.85);color:#fff;background:rgba(255,255,255,.06);font-weight:700}
#byline.plain{font-family:"SheetSans",sans-serif;font-weight:500;letter-spacing:.06em}
.dbg{position:absolute;border:2px dashed #ff2bd6;color:#ff2bd6;font:700 12px monospace;background:rgba(255,43,214,.08);z-index:9}
"""

FIT_JS = """
(args) => {
  const main = document.getElementById('main'), fit = document.getElementById('fit');
  let s = args.max;
  const set = v => main.style.setProperty('--s', v.toFixed(3));
  set(s);
  const room = main.clientHeight - (args.room || 0);   // 底部留给墨迹的位置，最后一个框不会贴着它、被裁掉
  while (fit.scrollHeight > room && s > args.min) { s -= 0.005; set(s); }
  const gloss = fit.querySelector('.gloss[data-auto="1"]');
  if (gloss && s < 0.99) {                           // 名词解释框挤得正文要缩小时，不要它
    gloss.remove(); s = args.max; set(s);
    while (fit.scrollHeight > room && s > args.min) { s -= 0.005; set(s); }
  }
  // 方括号整块落到下一行时，上一行会被两端对齐拉得很开：在它前面明确换行，上一行就按正常字距排
  fit.querySelectorAll('.ab .su').forEach(e => {
    const t = e.previousSibling; if (!t || t.nodeType !== 3 || !t.data.length) return;
    const r = document.createRange(); r.setStart(t, t.data.length - 1); r.setEnd(t, t.data.length);
    const last = [...r.getClientRects()].pop();
    if (last && e.getClientRects()[0].top > last.top + last.height / 2) e.before(document.createElement('br'));
  });
  // 还有余高时，平均加在各段之间，不让底部空一大截
  const rows = fit.querySelectorAll('.sec-row'), spare = room - fit.scrollHeight;
  if (spare > 0 && rows.length > 1) {
    const add = Math.min(spare / (rows.length - 1), (args.spare || 16) * s);
    rows.forEach((r, i) => { if (i < rows.length - 1) r.style.marginBottom = (5 * s + add) + 'px'; });
  }
  const note = document.getElementById('note');
  if (note) {
    const inner = note.firstElementChild; let n = 1.25;
    const setn = v => note.style.setProperty('--n', v.toFixed(3));
    setn(n);
    while ((inner.scrollHeight > note.clientHeight || inner.scrollWidth > note.clientWidth) && n > 0.5) { n -= 0.02; setn(n); }
  }
  return {scale: s, overflow: fit.scrollHeight - room};
}
"""


def build_html(cfg, scale=3, debug=False):
    meta, roles = load_script(cfg)
    style = {**DEFAULT_STYLE, **cfg.get("style", {})}
    kw = {**DEFAULT_KEYWORDS, **cfg.get("keywords", {})}
    if True:                                         # 三种风格都一样上色
        kw = {**DEFAULT_KEYWORDS, **{k: DEFAULT_KEYWORDS.get(k, []) + v for k, v in background.CLASSIC_KEYWORDS.items()}}
        if cfg.get("color_role_names", True):        # 能力里提到本剧本的角色名，按那个角色的阵营上色（两个字以上的名字才认）
            for r in roles:
                g = {"townsfolk": "good", "outsider": "good", "minion": "evil", "demon": "evil"}.get((r.get("team") or "").lower())
                if g and len(r.get("name", "")) >= 2 and not any(r["name"] in v for v in kw.values()):
                    kw[g] = kw[g] + [r["name"]]
        kw = {**kw, **cfg.get("keywords", {})}
    bg = cfg.get("background", {"mode": "classic"})
    lay = dict(cfg.get("layout", {}))
    bg_svg, mode = "", bg.get("mode", "image")
    title_spec, footer_default = cfg.get("title"), ["* 代表非首个夜晚", "非官方玩家自制剧本"]
    if mode in ("classic", "simple"):
        W, H = background.CLASSIC_SIZE
        lay = {**background.CLASSIC_LAYOUT, **lay}
        style = {**DEFAULT_STYLE, **background.CLASSIC_STYLE, **cfg.get("style", {})}
        bg_svg, bg_css = background.classic_svg(bg.get("theme", "olive"), bg.get("decor", "none"), bg.get("overlays"), cfg["_dir"]), ""
        footer_default = background.CLASSIC_FOOTER
    elif mode == "wave":
        W, H = background.WAVE_SIZE
        lay = {**background.WAVE_LAYOUT, **lay}
        style = {**DEFAULT_STYLE, **background.WAVE_STYLE, **cfg.get("style", {})}
        bg_svg, bg_css = background.wave_svg(bg.get("theme", "navy")), ""
        footer_default = background.WAVE_FOOTER
    else:
        uri, W, H = background.prepare(_p(cfg, bg["file"]), cfg.get("size", [1024])[0], scale, bg.get("recolor"))
        bg_css = f'url("{uri}")'
    ic = Icons(cfg, roles)
    name = cfg.get("name") or meta.get("name") or "未命名剧本"
    author = cfg.get("author") or meta.get("author") or ""

    rules = cfg["rules"] if "rules" in cfg else cfg.get("_meta_rules", [])     # sheet.json 没写就用剧本 JSON 里的特殊规则
    top_fs = 0
    if mode in ("classic", "simple"):
        if not isinstance(title_spec, dict) and title_spec is not False:   # 不写就按剧本名挑一个；写数字是 titles 备选图上的编号
            title_spec = background.classic_title(name, bg.get("theme", "olive"), title_spec if isinstance(title_spec, int) else None)
        if rules and style.get("rules") in ("auto", "top"):
            n = sum(len(r.get("text", "")) + len(r.get("name", "")) + 2 for r in rules)
            tw, th = background.CLASSIC_LAYOUT_RULES["topnote"][2:]
            fs = min(12.5, ((tw - 36) * (th - (34 if cfg.get("rules_title") or len(rules) == 1 else 14)) / (1.5 * max(n, 1))) ** .5)
            if fs >= 8.4 or style.get("rules") == "top":
                top_fs = max(fs, 7.2)
                lay = {**lay, **background.CLASSIC_LAYOUT_RULES, **cfg.get("layout", {})}

    body = [bg_svg]
    # 正文
    x, y, w, h = lay["main"]
    rows_html = []
    first = True
    for row in build_sections(roles, cfg):
        half = len(row) > 1
        secs = []
        for s in row:
            color = style.get(s["kind"], style["good"])
            tail = f'<em>支持{cfg.get("players", "7-15")}人</em>' if first and style.get("players_in_header") else ""
            first = False
            secs.append(f'<div class="sec"><div class="sh" style="color:{color}">{mark_html(style["mark"], color)}'
                        f'<span>{html.escape(s["title"])}</span><i></i>{tail}</div><div class="cols">'
                        + "".join(role_html(r, cfg, ic, style, kw, s["kind"]) for r in s["roles"]) + "</div></div>")
        one = half or len(row[0]["roles"]) == 1          # 只有一个角色时让它占满整行
        solo = style.get("solo_center") and len(row) == 1 and len(row[0]["roles"]) == 1 and len(row[0]["roles"][0].get("ability", "")) < 90
        rows_html.append(f'<div class="sec-row{" half" if one else ""}{" solo" if solo else ""}">{"".join(secs)}</div>')
    if top_fs:
        x0, y0, w0, h0 = lay["topnote"]
        inner = f'<h4><i></i>{html.escape(cfg["rules_title"])}<i></i></h4>' if cfg.get("rules_title") else ""
        for r in rules:
            nm = f'<b>{html.escape(r["name"])}：</b>' if r.get("name") and (len(rules) > 1 or cfg.get("rules_title")) else ""
            if r.get("name") and not nm:
                inner += f'<h4><i></i>{html.escape(r["name"])}<i></i></h4>'
            inner += f'<p>{nm}{colorize(r["text"], kw, style)}</p>'
        body.append(f'<div id="topnote" class="abs" style="left:{x0}px;top:{y0}px;width:{w0}px;height:{h0}px;--fs:{top_fs:.2f}px">{inner}</div>')
        rules = []
    if rules and (style.get("rules") in ("bottom", "auto", "top") or not lay.get("note")):
        inner = ""
        for r in rules:
            inner += (f'<h5>{html.escape(r["name"])}</h5>' if r.get("name") else "") + f'<p>{colorize(r["text"], kw, style)}</p>'
        head = f'<h5 class="rt0">{html.escape(cfg["rules_title"])}</h5>' if cfg.get("rules_title") else ""
        rows_html.append(f'<div class="rules-box">{head}{inner}</div>')
        rules = []
    gl = cfg.get("glossary", style.get("glossary", False))
    if gl:                                           # 底部的名词解释框（博物馆的官方剧本都有）；放不下时自动去掉
        text_all = " ".join(r.get("ability", "") for r in roles)
        terms = [t for t in background.GLOSSARY if (gl is True or gl == "auto" or t[0] in gl) and any(k in text_all for k in t[1])]
        if isinstance(gl, list):
            terms += [(g["name"], [], g["text"], g.get("kind", "evil")) for g in gl if isinstance(g, dict)]
        else:                                        # 自动：疯狂、复活、可能里放最靠前的一个，再加中毒/醉酒，最多两条
            terms = terms[:1] + [t for t in terms[1:] if t[0].startswith("中毒")] if terms and not terms[0][0].startswith("中毒") else terms[:1]
        if terms:
            inner = "".join(f'<h5 style="color:{style.get(kind, style["evil"]) if kind in ("good", "evil") else kind}">{html.escape(nm)}</h5><p>{colorize(tx, kw, style)}</p>'
                            for nm, _, tx, kind in terms[:3])
            rows_html.append(f'<div class="gloss" data-auto="{0 if isinstance(gl, list) else 1}">{inner}</div>')
    body.append(f'<div id="main" class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><div id="fit">{"".join(rows_html)}</div></div>')
    # 两侧夜晚顺序
    shift = 0
    if style.get("strip") == "packed" and style.get("strip_center", True):
        # 博物馆的排法：两侧从同一高度起排，较长的一侧在整页上下居中
        tall, top = 0, None
        for key, which in (("left", "first"), ("right", "other")):
            if lay.get(key):
                n = max(1, len(night_order(roles, cfg, which)))
                size = max(16, min(style.get("strip_icon", 44), (lay[key][3] - 60) // n - 7))
                tall = max(tall, 50 + n * size + (n - 1) * min(7, size / 4))
                top = lay[key][1] if top is None else min(top, lay[key][1])
        if top is not None:
            shift = max(0, round(H / 2 - tall / 2 - top))
    for key, which, label in (("left", "first", "首个夜晚"), ("right", "other", "其他夜晚")):
        if lay.get(key):
            x, y, w, h = lay[key]
            if shift:
                y, h = y + shift, h - shift
            body.append(f'<div class="abs strip {style.get("strip", "spread")}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                        + strip_html(night_order(roles, cfg, which), cfg.get("strip_labels", {}).get(which, label), ic, style, h) + "</div>")
    # 标题
    if lay.get("title") and cfg.get("title") is not False:
        cx, cy, tw, th = lay["title"]
        if isinstance(title_spec, dict) and title_spec.get("image"):       # 作者自己的标题图（透明底 PNG），按标题区大小放进去
            with open(_p(cfg, title_spec["image"]), "rb") as f:
                uri = "data:image/png;base64," + base64.b64encode(f.read()).decode()
            k = title_spec.get("scale", 1)
            body.append(f'<img class="abs" src="{uri}" style="left:{cx - tw * k / 2}px;top:{cy - th * k / 2}px;width:{tw * k}px;height:{th * k}px;object-fit:contain">')
        else:
          body.append(f'<svg class="abs" style="left:0;top:0;overflow:visible" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                      + title.placed(name, title_spec or {}, cx, cy, tw, th) + "</svg>")
    if lay.get("byline") and (author.strip() or "byline" in cfg or not style.get("players_in_header")):   # 没写作者就不写“剧本作者：”
        tpl = cfg.get("byline", "剧本作者：{author}" if style.get("players_in_header") else "作者：{author}<s>|</s>支持 {players} 人")
        text = tpl.format(author=html.escape(author), players=cfg.get("players", "7-15"), name=html.escape(name))
        body.append(f'<div id="byline" class="abs{" plain" if style.get("byline_plain") else ""}" style="left:{lay["byline"][0]}px;top:{lay["byline"][1]}px">{text}</div>')
    # 右上角规则纸条
    if lay.get("note") and rules:
        x, y, w, h = lay["note"][:4]
        rot = lay["note"][4] if len(lay["note"]) > 4 else 0
        inner = f'<h4>{html.escape(cfg["rules_title"])}</h4>' if cfg.get("rules_title") else ""
        for r in rules:
            nm = f'<b>{html.escape(r["name"])}：</b>' if r.get("name") else ""
            inner += f'<p>{nm}{html.escape(r["text"])}</p>'
        body.append(f'<div id="note" class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;transform:rotate({rot}deg)"><div>{inner}</div></div>')
    # 页脚
    if lay.get("footer"):
        lines = cfg.get("footer", footer_default)
        body.append(f'<div id="footer" class="abs{" big" if style.get("footer_big") else ""}" style="left:{lay["footer"][0]}px;top:{lay["footer"][1]}px">'
                    + "".join(f"<div>{html.escape(t)}</div>" for t in lines) + "</div>")
    if debug:
        for k, v in lay.items():
            if not v:
                continue
            if len(v) >= 4 and k not in ("title",):
                body.append(f'<div class="dbg" style="left:{v[0]}px;top:{v[1]}px;width:{v[2]}px;height:{v[3]}px">{k}</div>')
            elif k == "title":
                body.append(f'<div class="dbg" style="left:{v[0] - v[2] / 2}px;top:{v[1] - v[3] / 2}px;width:{v[2]}px;height:{v[3]}px">title</div>')
            else:
                body.append(f'<div class="dbg" style="left:{v[0] - 60}px;top:{v[1] - 9}px;width:120px;height:18px">{k}</div>')
    css = CSS % {**style, "sans": fonts.font_path("sans"), "serif": fonts.font_path("serif"), "W": W, "H": H, "bg": bg_css,
                 "gap": style["columns_gap"], "byline_px": style.get("byline_px", 12.5),
                 "header_line": style.get("header_line") or "currentColor", "header_line_op": 1 if style.get("header_line") else .55,
                 "body_weight": style.get("body_weight", 400), "kw_weight": 700, "body_ls": style.get("body_ls", 0)}
    doc = f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>{css}</style></head><body>{"".join(body)}</body></html>'
    return doc, (W, H), style, ic


def _chrome():
    for p in (os.environ.get("BOTC_SHEET_CHROME"), "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if p and os.path.isfile(p):
            return p
    return None


def screenshot(doc, size, scale, js=None, js_arg=None, transparent=False, clip=None):
    from playwright.sync_api import sync_playwright
    tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"botc-sheet-{os.getpid()}.html")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(doc)
    with sync_playwright() as p:
        exe = _chrome()
        b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
        pg = b.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=scale)
        pg.goto("file://" + tmp)
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(300)
        res = pg.evaluate(js, js_arg) if js else None
        png = pg.screenshot(type="png", omit_background=transparent, clip=clip)
        b.close()
    os.remove(tmp)
    return Image.open(io.BytesIO(png)), res


def render(cfg_path, out=None, scale=None, debug=False):
    cfg = load_config(cfg_path)
    scale = scale or cfg.get("scale", 3)
    doc, size, style, ic = build_html(cfg, scale, debug)
    img, res = screenshot(doc, size, scale, FIT_JS, {"max": style["max_scale"], "min": style["min_scale"], "spare": style.get("spare_gap", 16), "room": style.get("bottom_room", 0)})
    if cfg.get("crop"):
        y0, y1 = cfg["crop"]
        img = img.crop((0, int(y0 * scale), img.width, int(y1 * scale)))
    out = out or _p(cfg, cfg.get("out", "sheet.jpg"))
    if out.lower().endswith(".png"):
        img.save(out)
    else:
        img.convert("RGB").save(out, quality=cfg.get("quality", 93), subsampling=0)
    print(f"已生成 {out}  {img.width}×{img.height}  正文缩放 {res['scale']:.2f}", file=sys.stderr)
    if res["overflow"] > 0:
        print(f"  ⚠ 正文放不下，还超出 {res['overflow']}px：加大 layout.main、调小 style.min_scale 或精简文字", file=sys.stderr)
    if icons._FAILED:
        print(f"  {len(icons._FAILED)} 个图标链接下载失败（网络不通时会改用 official_icons_dir 里的同名图标）", file=sys.stderr)
    if ic.missing:
        names = [ic.by_id.get(i, {}).get("name", i) for i in ic.missing]
        print(f"  ⚠ 这些角色没取到图标（已用占位符）：{'、'.join(names)}", file=sys.stderr)
    return out, res, ic.missing
