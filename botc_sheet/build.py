"""Build a grimoire-ready script JSON from a short, hand-written source file.

The source (script.src.json) only says what a person has to decide: role names, teams,
abilities, where the icons are, the night order as a list of names, jinxes and house rules.
`build` works out the rest: ids, night-order numbers, `setup`, `_meta`, and it shrinks every
local icon to a small embedded PNG so the file stays light.
"""
import json
import os
import re
import sys

from PIL import Image

from . import icons

TEAMS = {
    "镇民": "townsfolk", "外来者": "outsider", "爪牙": "minion", "恶魔": "demon",
    "旅行者": "traveler", "传奇角色": "fabled", "传奇": "fabled", "奇遇角色": "loric", "奇遇": "loric",
}
VALID_TEAMS = {"townsfolk", "outsider", "minion", "demon", "traveler", "fabled", "loric"}
# 夜晚顺序里的占位。和 botc-storyteller“图片生成剧本”读出来的写法一样：爪牙信息、恶魔信息；@info = 两个连着
INFO, MINION_INFO, DEMON_INFO = "@info", "爪牙信息", "恶魔信息"
JINX_TEAM = "a jinxed"    # 相克规则单独成条时的 team（集石格式，多数中文魔典工具认这个）


def _spread(names, anchors, lo, hi, step):
    """Numbers for `names` (already in the wanted order) inside the open range (lo, hi).
    Roles with a usual number (`anchors`, from official data or the library) keep it when that
    agrees with the order; the others are spaced evenly between their neighbours."""
    keep = {}                                        # 最长的一串“编号本来就递增”的角色，保留原编号
    best = []
    seqs = []
    for i, n in enumerate(names):
        a = anchors.get(n)
        if a is None or not (lo < a < (hi if hi is not None else float("inf"))):
            seqs.append([])
            continue
        prev = max((seqs[j] for j in range(i) if seqs[j] and anchors[names[seqs[j][-1]]] < a), key=len, default=[])
        seqs.append(prev + [i])
        if len(seqs[-1]) > len(best):
            best = seqs[-1]
    for i in best:
        keep[i] = anchors[names[i]]
    out, i = {}, 0
    while i < len(names):
        if i in keep:
            out[names[i]] = keep[i]
            i += 1
            continue
        j = i
        while j < len(names) and j not in keep:
            j += 1
        left = keep[i - 1] if i - 1 in keep else (out[names[i - 1]] if i else lo)
        right = keep[j] if j < len(names) else hi
        n = j - i
        gap = (right - left) / (n + 1) if right is not None else step
        gap = min(gap, step) if right is None or gap > step else gap
        for k in range(n):
            v = left + gap * (k + 1)
            out[names[i + k]] = round(v) if gap >= 1 and float(left).is_integer() else round(v, 3)
        i = j
    return out


def slug(name):
    """猎手 -> lieshou（没装 pypinyin 时返回 None，由调用方改用序号）。"""
    try:
        from pypinyin import lazy_pinyin
    except ImportError:
        return None
    s = re.sub(r"[^a-z0-9]", "", "".join(lazy_pinyin(name)).lower())
    return s or None


def _load_db(path):
    """Official role data (a townsquare-style roles.json) indexed by Chinese name and by id."""
    if not path:
        return {}
    db = {}
    for r in json.load(open(path, encoding="utf-8")):
        if isinstance(r, dict) and r.get("id"):
            db[r["id"]] = r
            if r.get("name"):
                db.setdefault(r["name"], r)
    return db


def _icon(value, base, px, colors, problems, name):
    """Keep URLs and data URIs as they are (re-shrinking data URIs); embed local files."""
    if not value:
        problems.append(f"{name} 没有图标")
        return ""
    if value.startswith("data:"):
        return icons.embed(icons._from_data_uri(value), px, colors)
    if re.match(r"https?://", value):
        return value
    p = value if os.path.isabs(value) else os.path.join(base, value)
    if not os.path.isfile(p):
        problems.append(f"{name} 的图标文件不存在：{value}")
        return ""
    return icons.embed(Image.open(p).convert("RGBA"), px, colors)


def build(src_path, out=None, official=None, px=128, colors=64, update_sheet=True):
    base = os.path.dirname(os.path.abspath(src_path))
    src = json.load(open(src_path, encoding="utf-8"))
    name = src.get("name") or "未命名剧本"
    prefix = src.get("prefix") or slug(name) or "custom"
    db = _load_db(official or src.get("official_roles"))
    problems, roles, by_name = [], [], {}

    for i, s in enumerate(src.get("roles", [])):
        if isinstance(s, str):                       # 只写名字 = 官方角色，全部取自官方数据
            s = {"name": s}
        ref = db.get(s.get("official") or "") or (db.get(s.get("name", "")) if "ability" not in s else None)
        rname = s.get("name") or (ref or {}).get("name")
        if not rname:
            problems.append(f"第 {i + 1} 个角色没有名字")
            continue
        if not ref and "ability" not in s:
            problems.append(f"{rname} 没有能力文本" + ("，官方数据里也没找到这个名字" if db else "（官方角色可用 --official 指定官方数据自动补全）"))
        g = lambda k, d=None: s.get(k, (ref or {}).get(k, d))   # noqa: E731  源文件优先，其次官方数据
        team = TEAMS.get(g("team", ""), g("team", ""))
        if team == "traveller":
            team = "traveler"
        if team not in VALID_TEAMS:
            problems.append(f"{rname} 的 team 不认识：{g('team')!r}")
        ability = g("ability", "")
        rid = s.get("id") or f"{prefix}_{slug(rname) or i + 1}"
        if any(r["id"] == rid for r in roles):
            rid = f"{rid}{i + 1}"
        icon = s.get("icon") or s.get("image")
        if not icon and os.path.isfile(os.path.join(base, "icons", rid + ".png")):
            icon = os.path.join("icons", rid + ".png")
        odir = os.environ.get("BOTC_OFFICIAL_ICONS")     # 官方角色没写图标时，到本地官方图标目录里找
        if not icon and ref and odir and os.path.isfile(os.path.join(odir, ref["id"] + ".png")):
            icon = os.path.join(odir, ref["id"] + ".png")
        role = {
            "id": rid,
            "name": rname,
            "team": team,
            "image": _icon(icon, base, px, colors, problems, rname),
            "edition": "custom",
            "ability": ability,
            "setup": bool(g("setup", "[" in ability)),
            "reminders": list(g("reminders", [])),
            "remindersGlobal": list(g("remindersGlobal", [])),
            "firstNight": 0,
            "otherNight": 0,
            "firstNightReminder": s.get("first", g("firstNightReminder", "")) or "",
            "otherNightReminder": s.get("other", g("otherNightReminder", "")) or "",
        }
        role["_en"] = s.get("en") or (ref["id"].replace("_", " ").title() if ref else "")
        role["_note"] = s.get("note", "")
        role["_ref_first"] = s.get("firstNight") or (ref or {}).get("firstNight", 0) or 0
        role["_ref_other"] = s.get("otherNight") or (ref or {}).get("otherNight", 0) or 0
        roles.append(role)
        by_name[rname] = role

    # ---- 夜晚顺序：源文件里是名字列表，这里换成数字
    # 没有惯用编号可参考时：爪牙信息在 2000、恶魔信息在 3000，角色按先后排在它们前后（1010… / 2010… / 3010…），其他夜晚 100、200…
    night = dict(src.get("night") or {})
    for which in ("first", "other"):                 # 也认顶层的 first / other
        if which in src and which not in night:
            night[which] = src[which]
    for which, key in (("first", "firstNight"), ("other", "otherNight")):
        order = night.get(which)
        if order is None:                            # 没写顺序：全是官方角色时沿用官方数字的先后
            acting = sorted((r for r in roles if r[f"_ref_{which}"] > 0), key=lambda r: r[f"_ref_{which}"])
            order = [r["name"] for r in acting]
            if which == "first":
                order = [INFO] + order               # 官方数字无法判断谁在信息之前，统一放在信息之后
            custom = [r["name"] for r in roles if not r[f"_ref_{which}"] and r[f"{key}Reminder"]]
            if custom:
                problems.append(f"没写 night.{which}，这些带夜晚提示语的角色没排进顺序：{'、'.join(custom)}")
        # 有惯用编号的角色（官方数据里的，或源文件里直接写了 firstNight / otherNight 的）尽量保留原编号，
        # 这样和剧本库里其他剧本的编号是同一套；没有的排在前后两个之间
        anchors = {r["name"]: r[f"_ref_{which}"] for r in roles if r[f"_ref_{which}"] > 0}
        valid, seen = [], set()
        for item in order:
            if item in (INFO, MINION_INFO, DEMON_INFO):
                if which == "first":
                    valid.append(item)
                continue
            if item not in by_name:
                problems.append(f"night.{which} 里的“{item}”不是本剧本的角色")
            elif item in seen:
                problems.append(f"night.{which} 里“{item}”出现了两次")
            else:
                seen.add(item)
                valid.append(item)
        if which == "other":
            vals = sorted(anchors[n] for n in valid if n in anchors)
            small = bool(vals) and vals[len(vals) // 2] <= 200
            numbers = _spread(valid, anchors, 0, None, 1 if small else 100)
        else:
            vals = sorted(anchors[n] for n in valid if n in anchors)
            small = bool(vals) and vals[len(vals) // 2] <= 200      # 一两位数那套编号：信息在 4.5、7.5
            mi, di = (4.5, 7.5) if small else (2000, 3000)
            has_info = any(x in valid for x in (INFO, MINION_INFO, DEMON_INFO))
            segs, cur = {0: [], 1: [], 2: []}, 0 if has_info else 2    # 没标信息位置的，都算在信息之后
            for item in valid:
                if item == MINION_INFO:
                    cur = 1
                elif item in (INFO, DEMON_INFO):
                    cur = 2
                else:
                    segs[cur].append(item)
            step = 1 if small else 10
            numbers = {**_spread(segs[0], anchors, (0 if small else 1000), mi, step), **_spread(segs[1], anchors, mi, di, step),
                       **_spread(segs[2], anchors, di, None, step)}
        for n, v in numbers.items():
            by_name[n][key] = v
        if which == "first":
            for r in roles:
                if r[key] and r["ability"].startswith("每个夜晚*") and "首个夜晚" not in r["ability"] and "[" not in r["ability"]:
                    problems.append(f"{r['name']} 的能力是“每个夜晚*”，却排进了首个夜晚，请确认")

    # ---- 相克：既挂在角色的 jinxes 上（官方格式），也各写成一条 team 为 "a jinxed" 的条目（集石格式），两类工具都能显示
    jinx_items = []
    for j in src.get("jinxes", []):
        if isinstance(j, dict):
            a, b, reason = j.get("a"), j.get("b"), j.get("reason") or j.get("text")
        else:
            a, b, reason = j
        if a not in by_name or b not in by_name:
            problems.append(f"相克里的角色不在剧本中：{a} / {b}")
            continue
        by_name[a].setdefault("jinxes", []).append({"id": by_name[b]["id"], "reason": reason})
        jinx_items.append({"id": f"{prefix}_jinx_{len(jinx_items) + 1}", "name": f"{a} & {b}", "team": JINX_TEAM, "ability": reason})

    # ---- _meta
    rules = [{"name": r.get("name", ""), "text": r.get("text") or r.get("skill", "")} for r in src.get("rules", [])]
    rules = [{k: v for k, v in r.items() if v} for r in rules if r["text"]]
    desc = src.get("description")
    if desc is None:
        desc = f"非官方玩家自制剧本 · 支持{src.get('players', '7-15')}人"
        if rules:
            desc += "。" + (src.get("rules_title") or "额外规则") + "：" + " ".join(
                (f"【{r['name']}】" if r.get("name") else "") + r["text"] for r in rules)
    meta = {"id": "_meta", "name": name, "author": src.get("author", ""), "description": desc}
    if rules:                                        # 魔典工具把 status 当作剧本的特殊规则显示
        title = src.get("rules_title") or "额外规则"
        meta["status"] = [{"name": r.get("name") or title, "skill": r["text"]} for r in rules]
    out = out or os.path.join(base, src.get("out") or f"{name}.json")
    if os.path.isfile(out):                          # 重新生成时保留已经写进去的 logo
        try:
            old = json.load(open(out, encoding="utf-8"))
            logo = next((r.get("logo") for r in old if isinstance(r, dict) and r.get("id") == "_meta"), None)
            if logo:
                meta["logo"] = logo
        except (ValueError, OSError):
            pass
    if src.get("logo"):
        meta["logo"] = src["logo"]

    english = {r["id"]: r.pop("_en") for r in roles}
    notes = {r["id"]: r.pop("_note") for r in roles}
    for r in roles:
        r.pop("_ref_first"), r.pop("_ref_other")
        if not r["remindersGlobal"]:
            r.pop("remindersGlobal")
    with open(out, "w", encoding="utf-8") as f:
        json.dump([meta] + roles + jinx_items, f, ensure_ascii=False, indent=1)

    # ---- sheet.json：英文名、规则、补充说明跟着源文件走
    sheet = os.path.join(base, src.get("sheet", "sheet.json"))
    if update_sheet and os.path.isfile(sheet):
        cfg = json.load(open(sheet, encoding="utf-8"))
        cfg["script"] = os.path.relpath(out, base)
        cfg["players"] = src.get("players", cfg.get("players", "7-15"))
        cfg["english"] = {k: v for k, v in english.items() if v}
        cfg["notes"] = {k: v for k, v in notes.items() if v}
        cfg["rules"] = rules
        if "rules_title" in src:
            cfg["rules_title"] = src["rules_title"]
        with open(sheet, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)

    counts = {}
    for r in roles:
        counts[r["team"]] = counts.get(r["team"], 0) + 1
    embedded = sum(1 for r in roles if r["image"].startswith("data:"))
    size = os.path.getsize(out)
    print(f"已生成 {out}　{size / 1024:.0f} KB　" + "，".join(f"{k} {v}" for k, v in counts.items())
          + f"　内嵌图标 {embedded} 个（{px}px / {colors} 色）", file=sys.stderr)
    for which, key, label in (("first", "firstNight", "首个夜晚"), ("other", "otherNight", "其他夜晚")):
        acting = sorted((r for r in roles if r[key]), key=lambda r: r[key])
        names = [r["name"] for r in acting]
        if which == "first":
            from .render import info_positions
            mi, di = info_positions(meta, roles)
            k1, k2 = sum(1 for r in acting if r[key] < mi), sum(1 for r in acting if r[key] < di)
            names = names[:k1] + [MINION_INFO] + names[k1:k2] + [DEMON_INFO] + names[k2:]
        print(f"{label}：" + " → ".join(names), file=sys.stderr)
    if size > 150_000:
        problems.append(f"文件 {size / 1024:.0f} KB，偏大：减少内嵌图标，或把 --px 调小")
    for p in problems:
        print("⚠ " + p, file=sys.stderr)
    return out, problems


def unbuild(script_path, out=None, sheet=None, icons_dir="icons", keep_numbers=False):
    """Turn an existing script JSON back into a source file (embedded icons go to icons/<id>.png)."""
    base = os.path.dirname(os.path.abspath(script_path))
    data = json.load(open(script_path, encoding="utf-8"))
    from .render import info_positions, split_script
    meta, roles, meta_rules = split_script(data)
    cfg = {}
    sheet = sheet or os.path.join(base, "sheet.json")
    if os.path.isfile(sheet):
        cfg = json.load(open(sheet, encoding="utf-8"))
    by_id = {r["id"]: r for r in roles}
    prefixes = {r["id"].split("_")[0] for r in roles if "_" in r["id"]}
    src = {"name": meta.get("name", ""), "author": meta.get("author", ""), "players": cfg.get("players", "7-15"),
           "out": os.path.basename(script_path)}
    if len(prefixes) == 1:
        src["prefix"] = prefixes.pop()
    if cfg.get("rules") or meta_rules:
        if "rules_title" in cfg:
            src["rules_title"] = cfg["rules_title"]
        src["rules"] = cfg.get("rules") or meta_rules
    else:
        src["description"] = meta.get("description", "")
    out_roles = []
    for r in roles:
        s = {"name": r["name"]}
        if r["id"] != f"{src.get('prefix')}_{slug(r['name'])}":
            s["id"] = r["id"]
        en = cfg.get("english", {}).get(r["id"])
        if en:
            s["en"] = en
        s["team"] = r.get("team", "")
        s["ability"] = r.get("ability", "")
        im = r.get("image") or ""
        if im.startswith("data:"):
            os.makedirs(os.path.join(base, icons_dir), exist_ok=True)
            p = os.path.join(icons_dir, r["id"] + ".png")
            if not os.path.isfile(os.path.join(base, p)):       # 已有高清原图就不覆盖
                icons._from_data_uri(im).save(os.path.join(base, p))
            s["icon"] = p
        elif im:
            s["icon"] = im
        if bool(r.get("setup")) != ("[" in s["ability"]):
            s["setup"] = bool(r.get("setup"))
        for k in ("reminders", "remindersGlobal"):
            if r.get(k):
                s[k] = r[k]
        if r.get("firstNightReminder"):
            s["first"] = r["firstNightReminder"]
        if r.get("otherNightReminder"):
            s["other"] = r["otherNightReminder"]
        if keep_numbers:                             # 保留原来的夜晚编号，重新生成时尽量沿用
            for k in ("firstNight", "otherNight"):
                if r.get(k):
                    s[k] = r[k]
        if cfg.get("notes", {}).get(r["id"]):
            s["note"] = cfg["notes"][r["id"]]
        out_roles.append(s)
    src["roles"] = out_roles
    mi, di = info_positions(meta, roles, cfg)
    first = sorted((r for r in roles if (r.get("firstNight") or 0) > 0), key=lambda r: r["firstNight"])
    f1 = [r["name"] for r in first if r["firstNight"] < mi]
    f2 = [r["name"] for r in first if mi <= r["firstNight"] < di]
    f3 = [r["name"] for r in first if r["firstNight"] >= di]
    src["night"] = {
        "first": f1 + ([MINION_INFO] + f2 + [DEMON_INFO] if f2 else [INFO]) + f3,
        "other": [r["name"] for r in sorted((r for r in roles if (r.get("otherNight") or 0) > 0), key=lambda r: r["otherNight"])],
    }
    jx = [[r["name"], by_id[j["id"]]["name"], j.get("reason", "")] for r in roles for j in r.get("jinxes") or [] if j.get("id") in by_id]
    if jx:
        src["jinxes"] = jx
    out = out or os.path.join(base, "script.src.json")
    with open(out, "w", encoding="utf-8") as f:
        f.write(_pretty(src))
    print(f"已生成 {out}（{len(out_roles)} 个角色）", file=sys.stderr)
    return out


def _pretty(src):
    """JSON with one role per block and short lists on one line — meant to be edited by hand."""
    lines = ["{"]
    keys = list(src)
    for ki, k in enumerate(keys):
        v, comma = src[k], "," if ki < len(keys) - 1 else ""
        if k == "roles":
            lines.append('  "roles": [')
            for ri, r in enumerate(v):
                parts = [f"      {json.dumps(a, ensure_ascii=False)}: {json.dumps(b, ensure_ascii=False)}" for a, b in r.items()]
                lines.append("    {\n" + ",\n".join(parts) + "\n    }" + ("," if ri < len(v) - 1 else ""))
            lines.append("  ]" + comma)
        elif k in ("jinxes", "rules"):
            lines.append(f'  "{k}": [')
            lines += [f"    {json.dumps(x, ensure_ascii=False)}" + ("," if i < len(v) - 1 else "") for i, x in enumerate(v)]
            lines.append("  ]" + comma)
        elif k == "night":
            lines.append('  "night": {')
            lines.append(f'    "first": {json.dumps(v["first"], ensure_ascii=False)},')
            lines.append(f'    "other": {json.dumps(v["other"], ensure_ascii=False)}')
            lines.append("  }" + comma)
        else:
            lines.append(f"  {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}{comma}")
    lines.append("}")
    return "\n".join(lines) + "\n"
