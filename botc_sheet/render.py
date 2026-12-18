"""Lay out a script sheet: script JSON + sheet.json (layout/style) → HTML → screenshot → JPG."""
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
    "icon": 46,                  # 角色图标边长（模板像素，会随整体缩放）
    "max_scale": 1.30,           # 内容少时最多放大到多少
    "min_scale": 0.62,
    "columns_gap": 26,
}

DEFAULT_KEYWORDS = {
    "good": ["善良阵营", "善良玩家", "善良角色", "善良的", "善良", "镇民", "外来者"],
    "evil": ["邪恶阵营", "邪恶玩家", "邪恶角色", "邪恶的", "邪恶", "恶魔", "爪牙", "死亡", "处决", "醉酒", "中毒", "起死回生"],
    "gold": ["审判日"],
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
    cfg["_meta_rules"] = rules
    cfg["_meta"] = meta
    return meta, roles


def info_positions(meta, roles, cfg=None):
    """Where 爪牙信息 / 恶魔信息 sit among the first-night numbers.  Same rule as botc-storyteller:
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
    return [[s for s in row if s["roles"]] for row in rows if any(s["roles"] for s in row)]


# ------------------------------------------------------------------------------ html pieces
def colorize(text, kw, style):
    """Escape and wrap alignment keywords in coloured spans (longest match first)."""
    table = {}
    for group, cls in (("good", "kg"), ("evil", "ke"), ("gold", "ko")):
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
    return "".join(out)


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


def strip_html(order, label, ic, style):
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
    return f'{lab}<div class="sc">{"".join(cells)}</div>'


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
.sh i{flex:1;height:0;border-top:calc(1.2px*var(--s)) solid currentColor;opacity:.55;margin-left:calc(4px*var(--s))}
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
.nm{font-family:"SheetSerif","Noto Serif CJK SC",serif;font-weight:900;font-size:calc(17.5px*var(--s));letter-spacing:.03em}
.en{font-family:"SheetSerif",Georgia,serif;font-weight:400;font-size:calc(11.5px*var(--s));color:%(english)s;letter-spacing:.04em}
.k-good .nm{color:%(good)s}.k-evil .nm{color:%(evil)s}.k-fabled .nm{color:%(fabled)s}.k-loric .nm{color:%(loric)s}.k-traveler .nm{color:%(traveler)s}
.ab{font-size:calc(12.6px*var(--s));line-height:1.44;margin-top:calc(1.5px*var(--s));text-align:justify;word-break:break-all;line-break:strict}
.ab b{font-weight:600}.kg{color:%(kw_good)s}.ke{color:%(kw_evil)s}.ko{color:%(kw_gold)s}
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
.strip.packed{justify-content:center}
.strip.packed .sc{flex:0 1 auto;justify-content:flex-start;gap:7px}
.strip.packed .tk{flex:0 1 31px}
.strip.packed .tk svg,.strip.packed .tk img{max-height:31px}
.strip.packed .tok{max-height:28px;font-size:15px;border-width:1.5px}
#footer.big div{font-family:"SheetSans",sans-serif;font-weight:900;font-size:16px;letter-spacing:.04em;opacity:1;margin:0;line-height:1.25}
.strip.lined .sl{font-size:13px;padding:0 0 9px;margin-bottom:10px;border-bottom:1px solid rgba(214,196,150,.5);width:78%%;text-align:center}
.dbg{position:absolute;border:2px dashed #ff2bd6;color:#ff2bd6;font:700 12px monospace;background:rgba(255,43,214,.08);z-index:9}
"""

FIT_JS = """
(args) => {
  const main = document.getElementById('main'), fit = document.getElementById('fit');
  let s = args.max;
  const set = v => main.style.setProperty('--s', v.toFixed(3));
  set(s);
  while (fit.scrollHeight > main.clientHeight && s > args.min) { s -= 0.005; set(s); }
  // 还有少量余高时，均匀加在各段之间，避免底部空一截
  const rows = fit.querySelectorAll('.sec-row'), spare = main.clientHeight - fit.scrollHeight;
  if (spare > 0 && rows.length > 1) {
    const add = Math.min(spare / (rows.length - 1), 16 * s);
    rows.forEach((r, i) => { if (i < rows.length - 1) r.style.marginBottom = (5 * s + add) + 'px'; });
  }
  const note = document.getElementById('note');
  if (note) {
    const inner = note.firstElementChild; let n = 1.25;
    const setn = v => note.style.setProperty('--n', v.toFixed(3));
    setn(n);
    while ((inner.scrollHeight > note.clientHeight || inner.scrollWidth > note.clientWidth) && n > 0.5) { n -= 0.02; setn(n); }
  }
  return {scale: s, overflow: fit.scrollHeight - main.clientHeight};
}
"""


def build_html(cfg, scale=3, debug=False):
    meta, roles = load_script(cfg)
    style = {**DEFAULT_STYLE, **cfg.get("style", {})}
    kw = {**DEFAULT_KEYWORDS, **cfg.get("keywords", {})}
    bg = cfg.get("background", {"mode": "classic"})
    lay = dict(cfg.get("layout", {}))
    bg_svg = ""
    if bg.get("mode", "image") in ("classic", "simple"):
        W, H = background.CLASSIC_SIZE
        lay = {**background.CLASSIC_LAYOUT, **lay}
        style = {**DEFAULT_STYLE, **background.CLASSIC_STYLE, **cfg.get("style", {})}
        bg_svg = background.classic_svg(bg.get("theme", "navy"))
        bg_css = ""
    else:
        uri, W, H = background.prepare(_p(cfg, bg["file"]), cfg.get("size", [1024])[0], scale, bg.get("recolor"))
        bg_css = f'url("{uri}")'
    ic = Icons(cfg, roles)
    name = cfg.get("name") or meta.get("name") or "未命名剧本"
    author = cfg.get("author") or meta.get("author") or ""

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
        rows_html.append(f'<div class="sec-row{" half" if one else ""}">{"".join(secs)}</div>')
    rules = cfg["rules"] if "rules" in cfg else cfg.get("_meta_rules", [])     # sheet.json 没写就用剧本 JSON 里的特殊规则
    if rules and (style.get("rules") == "bottom" or not lay.get("note")):
        inner = ""
        for r in rules:
            inner += (f'<h5>{html.escape(r["name"])}</h5>' if r.get("name") else "") + f'<p>{colorize(r["text"], kw, style)}</p>'
        head = f'<h5 class="rt0">{html.escape(cfg["rules_title"])}</h5>' if cfg.get("rules_title") else ""
        rows_html.append(f'<div class="rules-box">{head}{inner}</div>')
        rules = []
    body.append(f'<div id="main" class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><div id="fit">{"".join(rows_html)}</div></div>')
    # 两侧夜晚顺序
    for key, which, label in (("left", "first", "首个夜晚"), ("right", "other", "其他夜晚")):
        if lay.get(key):
            x, y, w, h = lay[key]
            body.append(f'<div class="abs strip {style.get("strip", "spread")}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                        + strip_html(night_order(roles, cfg, which), cfg.get("strip_labels", {}).get(which, label), ic, style) + "</div>")
    # 标题
    if lay.get("title") and cfg.get("title") is not False:
        cx, cy, tw, th = lay["title"]
        body.append(f'<svg class="abs" style="left:0;top:0;overflow:visible" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                    + title.placed(name, cfg.get("title") or {}, cx, cy, tw, th) + "</svg>")
    if lay.get("byline"):
        tpl = cfg.get("byline", "剧本作者：{author}" if style.get("players_in_header") else "作者：{author}<s>|</s>支持 {players} 人")
        text = tpl.format(author=html.escape(author), players=cfg.get("players", "7-15"), name=html.escape(name))
        body.append(f'<div id="byline" class="abs" style="left:{lay["byline"][0]}px;top:{lay["byline"][1]}px">{text}</div>')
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
        lines = cfg.get("footer", background.CLASSIC_FOOTER if style.get("footer_big") else ["* 代表非首个夜晚", "非官方玩家自制剧本"])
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
                 "gap": style["columns_gap"], "byline_px": style.get("byline_px", 12.5)}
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
    img, res = screenshot(doc, size, scale, FIT_JS, {"max": style["max_scale"], "min": style["min_scale"]})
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
