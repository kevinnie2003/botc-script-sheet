"""Command line: python -m botc_sheet <command> …"""
import argparse
import html
import json
import os
import sys

from . import background, build, fonts, icons, render, title


def cmd_render(a):
    render.render(a.config, a.out, a.scale, a.debug)


def cmd_fonts(a):
    fonts.download()
    for k, (rel, desc) in fonts.FONTS.items():
        print(f"{k:10s} {desc}")
    print(f"\n字体目录：{fonts.font_dir()}")


def cmd_init(a):
    """Write a starter sheet.json next to the script JSON."""
    d = os.path.dirname(os.path.abspath(a.script))
    dst = a.out or os.path.join(d, "sheet.json")
    if os.path.exists(dst) and not a.force:
        raise SystemExit(f"{dst} 已存在（加 --force 覆盖）")
    data = json.load(open(a.script, encoding="utf-8"))
    roles = [r for r in data if isinstance(r, dict) and r.get("id") != "_meta" and r.get("name")]
    cfg = {"script": os.path.relpath(a.script, d), "out": "sheet.jpg", "players": "7-15"}
    if a.bg:
        det = background.detect_layout(a.bg) or {}
        cfg["background"] = {"mode": "image", "file": os.path.relpath(a.bg, d)}
        cfg.update(det)
        if not det:
            print("⚠ 没能自动找到纸面区域，请手动填写 layout", file=sys.stderr)
    else:
        cfg["background"] = {"mode": "classic", "theme": a.theme}
    if a.bg:                                         # 经典风格不写 title 就用它自带的毛笔标题
        cfg["title"] = {"style": "gradient", "font": "huangyou", "scheme": "G", "schemes": {"0": "R"}}
    cfg["rules_title"] = "额外规则"
    cfg["rules"] = []
    cfg["english"] = {r["id"]: "" for r in roles}
    cfg["notes"] = {}
    if a.bg:
        cfg["footer"] = ["* 代表非首个夜晚", "非官方玩家自制剧本"]
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print(f"已写入 {dst}。下一步：python -m botc_sheet render {dst} --debug  检查各区域位置")


def cmd_check(a):
    cfg = render.load_config(a.config)
    meta, roles = render.load_script(cfg)
    by_id = {r["id"]: r for r in roles}
    print(f"剧本：{meta.get('name')}　作者：{meta.get('author')}　logo：{'有' if meta.get('logo') else '无'}")
    counts = {}
    for r in roles:
        counts[r.get("team")] = counts.get(r.get("team"), 0) + 1
    print("人数：" + "，".join(f"{k} {v}" for k, v in counts.items()))
    for which, label in (("first", "首个夜晚"), ("other", "其他夜晚")):
        names = [by_id[i]["name"] if i in by_id else {"dusk": "☾", "dawn": "☀", "minioninfo": "爪", "demoninfo": "魔"}.get(i, f"?{i}") for i in render.night_order(roles, cfg, which)]
        print(f"{label}：" + " → ".join(names))
    problems = []
    seen = set()
    for r in roles:
        if r["id"] in seen:
            problems.append(f"id 重复：{r['id']}")
        seen.add(r["id"])
        if not r.get("ability"):
            problems.append(f"{r['name']} 没有能力文本")
        if not r.get("image"):
            problems.append(f"{r['name']} 没有图标")
        for j in r.get("jinxes") or []:
            if j.get("id") not in by_id:
                problems.append(f"{r['name']} 的相克指向不存在的 id：{j.get('id')}")
        ab = r.get("ability", "")
        if ab.startswith("每个夜晚*") and "首个夜晚" not in ab and "[" not in ab and (r.get("firstNight") or 0) > 0:
            problems.append(f"{r['name']} 能力是“每个夜晚*”但 firstNight ≠ 0，请确认首夜是否真的要行动")
    noen = [r["name"] for r in roles if not (cfg.get("english", {}).get(r["id"]) or r.get("englishName"))]
    if noen:
        problems.append("没填英文名（可不填）：" + "、".join(noen))
    for k in list(cfg.get("english", {})) + list(cfg.get("notes", {})):
        if k not in by_id:
            problems.append(f"sheet.json 里有不存在的角色 id：{k}")
    size = os.path.getsize(render._p(cfg, cfg["script"]))
    print(f"JSON 大小：{size / 1024:.0f} KB" + ("（偏大，建议 python -m botc_sheet shrink）" if size > 150_000 else ""))
    print("\n".join("⚠ " + p for p in problems) if problems else "未发现问题")


def _header_doc(cfg, variants, scale=1):
    """Contact sheet: each title variant drawn on the header part of the background."""
    meta, roles = render.load_script(cfg)
    name = cfg.get("name") or meta.get("name") or "未命名剧本"
    bg = cfg.get("background", {"mode": "classic"})
    lay = dict(cfg.get("layout", {}))
    if bg.get("mode", "image") in ("classic", "simple"):
        W, H = background.CLASSIC_SIZE
        lay = {**background.CLASSIC_LAYOUT, **lay}
        back = background.classic_svg(bg.get("theme", "olive"), bg.get("decor", "none"), bg.get("overlays"), cfg["_dir"])
    elif bg.get("mode") == "wave":
        W, H = background.WAVE_SIZE
        lay = {**background.WAVE_LAYOUT, **lay}
        back = background.wave_svg(bg.get("theme", "navy"))
    else:
        uri, W, H = background.prepare(render._p(cfg, bg["file"]), cfg.get("size", [1024])[0], 2, bg.get("recolor"))
        back = f'<img src="{uri}" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px">'
    hh = int(lay["main"][1]) + 6
    cx, cy, tw, th = lay["title"]
    cells = []
    for i, (label, spec) in enumerate(variants):
        missing = title.has_glyphs(spec.get("font", "huangyou"), name) if spec.get("style", "gradient") != "chips" else []
        if missing:
            inner = f'<text x="{cx}" y="{cy}" fill="#fff" font-size="18" text-anchor="middle">该字体缺字：{"".join(missing)}</text>'
        else:
            inner = title.placed(name, spec, cx, cy, tw, th, uid=f"t{i}")
        cells.append(f'<div class="c">{back}<svg style="position:absolute;left:0;top:0" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{inner}</svg>'
                     f'<b>{i + 1}　{html.escape(label)}</b></div>')
    cols = 2
    rows = (len(cells) + cols - 1) // cols
    css = (f"body{{margin:0;background:#000;width:{cols * (W + 4)}px;font-size:0}}"
           f".c{{position:relative;display:inline-block;width:{W}px;height:{hh}px;overflow:hidden;margin:0 4px 4px 0}}"
           '.c b{position:absolute;right:10px;bottom:8px;font:700 17px "Noto Sans CJK SC",sans-serif;color:#ffe9a8;background:rgba(0,0,0,.8);padding:3px 10px;border-radius:6px}')
    doc = f'<!doctype html><meta charset="utf-8"><style>{css}</style><body>{"".join(cells)}</body>'
    return doc, (cols * (W + 4), rows * (hh + 4))


def cmd_titles(a):
    cfg = render.load_config(a.config)
    variants = list(title.PRESETS)
    classic = cfg.get("background", {}).get("mode", "classic") in ("classic", "simple")
    if classic:                                      # 经典风格：纸面上用的那一组，颜色跟着主题
        variants = background.classic_titles(cfg.get("background", {}).get("theme", "olive"))
    if a.presets:
        variants = [(p.get("label", f"自定义 {i + 1}"), p) for i, p in enumerate(json.load(open(a.presets, encoding="utf-8")))]
    doc, size = _header_doc(cfg, variants)
    img, _ = render.screenshot(doc, size, 1)
    out = a.out or render._p(cfg, "title-options.jpg")
    img.convert("RGB").save(out, quality=90)
    print(f"已生成 {out}（共 {len(variants)} 个，编号从 1 起）")
    for i, (label, spec) in enumerate(variants):
        print(f'{i + 1:2d}  {label}\n    "title": {i + 1 if classic and not a.presets else json.dumps(spec, ensure_ascii=False)}')


def cmd_logo(a):
    cfg = render.load_config(a.config)
    meta, _ = render.load_script(cfg)
    name = cfg.get("name") or meta.get("name")
    spec = cfg.get("title") or {}
    if not isinstance(spec, dict) or (not spec and cfg.get("background", {}).get("mode", "classic") in ("classic", "simple")):
        m, _ = render.load_script(cfg)
        spec = background.classic_title(cfg.get("name") or m.get("name") or "", cfg.get("background", {}).get("theme", "olive"), spec if isinstance(spec, int) else None)
    if isinstance(spec, dict) and spec.get("image"):       # 作者自己的标题图，直接拿来当 logo
        from PIL import Image
        img = Image.open(render._p(cfg, spec["image"])).convert("RGBA")
    else:
        t = title.build(name, spec)
        w, h = int(t["w"]) + 2, int(t["h"]) + 2
        doc = (f'<!doctype html><body style="margin:0;background:transparent"><svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
               f'viewBox="0 0 {w} {h}">{t["svg"]}</svg></body>')
        img, _ = render.screenshot(doc, (w, h), 2, transparent=True)
        img = img.convert("RGBA")
    img = img.crop(img.getbbox())
    out = a.out or render._p(cfg, "logo.png")
    img.save(out)
    print(f"已生成 {out}  {img.width}×{img.height}")
    if not a.no_embed:
        sp = render._p(cfg, cfg["script"])
        data = json.load(open(sp, encoding="utf-8"))
        m = next((r for r in data if isinstance(r, dict) and r.get("id") == "_meta"), None)
        if m is None:
            m = {"id": "_meta", "name": name}
            data.insert(0, m)
        m["logo"] = icons.logo_uri(img, a.width)
        with open(sp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        print(f"已写入 {sp} 的 _meta.logo（{len(m['logo']) / 1024:.0f} KB）")


def cmd_shrink(a):
    n, size = icons.shrink_json(a.script, a.out, a.px, a.colors)
    print(f"已压缩 {n} 个内嵌图标，文件 {size / 1024:.0f} KB")


def cmd_split(a):
    made = icons.split_sheet(a.image, a.grid, a.names.split(","), a.out, a.tolerance)
    print("已切出：\n" + "\n".join(made))


def cmd_embed(a):
    """Put icons/<id>.png into the script JSON as small data URIs."""
    data = json.load(open(a.script, encoding="utf-8"))
    from PIL import Image
    n = 0
    for r in data:
        if isinstance(r, dict) and r.get("id") and r.get("id") != "_meta":
            p = os.path.join(a.icons, r["id"] + ".png")
            if os.path.isfile(p) and (a.all or not r.get("image")):
                r["image"] = icons.embed(Image.open(p).convert("RGBA"), a.px, a.colors)
                n += 1
    with open(a.script, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"已内嵌 {n} 个图标，文件 {os.path.getsize(a.script) / 1024:.0f} KB")


def cmd_build(a):
    build.build(a.source, a.out, a.official, a.px, a.colors, not a.no_sheet)


def cmd_unbuild(a):
    build.unbuild(a.script, a.out, keep_numbers=a.keep_numbers)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m botc_sheet", description="血染钟楼剧本图片排版工具")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build", help="由源文件 script.src.json 生成剧本 JSON（自动编号、排夜晚顺序、压缩并内嵌图标）")
    p.add_argument("source"); p.add_argument("-o", "--out")
    p.add_argument("--official", help="官方角色数据（townsquare 格式的 roles.json），用来补全只写了名字的官方角色")
    p.add_argument("--px", type=int, default=128); p.add_argument("--colors", type=int, default=64)
    p.add_argument("--no-sheet", action="store_true", help="不要同步更新同目录的 sheet.json")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("unbuild", help="把现成的剧本 JSON 转回源文件 script.src.json")
    p.add_argument("script"); p.add_argument("-o", "--out")
    p.add_argument("--keep-numbers", action="store_true", help="把原来的夜晚编号写进源文件，重新生成时尽量沿用")
    p.set_defaults(fn=cmd_unbuild)
    p = sub.add_parser("render", help="按 sheet.json 生成剧本图片")
    p.add_argument("config"); p.add_argument("-o", "--out"); p.add_argument("--scale", type=int)
    p.add_argument("--debug", action="store_true", help="画出各布局区域的边框，用来对位")
    p.set_defaults(fn=cmd_render)
    p = sub.add_parser("init", help="根据剧本 JSON（和背景图）生成 sheet.json 初稿")
    p.add_argument("script"); p.add_argument("--bg", help="AI 生成的背景模板；不给则用代码背景")
    p.add_argument("--theme", default="olive", help="经典风格主题：" + " / ".join(background.THEMES))
    p.add_argument("-o", "--out"); p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_init)
    p = sub.add_parser("check", help="检查剧本 JSON：人数、夜晚顺序、缺图标、相克等")
    p.add_argument("config"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("titles", help="生成标题备选图（编号供挑选）")
    p.add_argument("config"); p.add_argument("-o", "--out"); p.add_argument("--presets", help="自定义备选列表的 JSON 文件")
    p.set_defaults(fn=cmd_titles)
    p = sub.add_parser("logo", help="把标题导出为透明 PNG，并写进剧本 JSON 的 _meta.logo")
    p.add_argument("config"); p.add_argument("-o", "--out"); p.add_argument("--width", type=int, default=360)
    p.add_argument("--no-embed", action="store_true"); p.set_defaults(fn=cmd_logo)
    p = sub.add_parser("shrink", help="把剧本 JSON 里的内嵌图标压到 128px/64 色")
    p.add_argument("script"); p.add_argument("-o", "--out"); p.add_argument("--px", type=int, default=128)
    p.add_argument("--colors", type=int, default=64); p.set_defaults(fn=cmd_shrink)
    p = sub.add_parser("split-icons", help="把 AI 生成的图标拼图切成透明 PNG")
    p.add_argument("image"); p.add_argument("--grid", required=True, help="列x行，如 2x2、3x1")
    p.add_argument("--names", required=True, help="逗号分隔的角色 id，从左到右、从上到下；用 - 跳过")
    p.add_argument("-o", "--out", default="icons"); p.add_argument("--tolerance", type=int, default=26)
    p.set_defaults(fn=cmd_split)
    p = sub.add_parser("embed-icons", help="把 icons/<id>.png 内嵌进剧本 JSON")
    p.add_argument("script"); p.add_argument("--icons", default="icons"); p.add_argument("--all", action="store_true", help="已有 image 的也替换")
    p.add_argument("--px", type=int, default=128); p.add_argument("--colors", type=int, default=64); p.set_defaults(fn=cmd_embed)
    p = sub.add_parser("fonts", help="下载字体并列出可用字体")
    p.set_defaults(fn=cmd_fonts)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
