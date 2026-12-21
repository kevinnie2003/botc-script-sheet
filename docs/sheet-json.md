# sheet.json 字段说明

`sheet.json` 决定一张剧本图怎么排。坐标单位是**模板像素**（模板宽度统一按 1024 计，图片模板一般是 1024×1536），成品按 `scale`（默认 3）倍输出。

```jsonc
{
  "script": "剧本.json",            // 剧本 JSON，相对 sheet.json 所在目录
  "out": "sheet.jpg",
  "players": "7-15",

  // ① 图片模板
  "background": {
    "mode": "image", "file": "bg.png",
    "recolor": {"rects": [[106, 238, 810, 1082]], "target": "#ECE3D0"}   // 把这些矩形里的纸面校成米色
  },
  // ② 经典风格（代码绘制），layout 有内置默认值，一般不用写
  // "background": {"mode": "classic", "theme": "olive"},  // olive / crimson / navy / autumn / forest / plum / ink；不写 title 就按剧本名从经典标题里挑一个（每个剧本不一样）；`titles` 出备选图，作者挑了写 "title": 编号
  //   有额外规则时标题靠左、规则放右上角纸卷（博物馆的排法），太长放不下才回到正文末尾；"style": {"rules": "bottom"} 固定放末尾
  //   "title": {"image": "title.png"} 用作者自己的标题图（透明底 PNG，比如 GPT image 出的美术字），按标题区大小放进去
  //   "style" 里 "name_px" / "body_px" / "body_lh" / "body_weight" / "icon" 调角色名、正文字号行距粗细和图标大小
  //   "style" 里 "strip_icon"（两侧图标最大多大，默认 44）、"strip_center"（两侧从同一高度起排、图标多的一侧整页居中，默认开）、"spare_gap"（内容少时每处最多加多少空白，默认 70）、"bottom_room"（底部给墨迹留多少，默认 24）
  //   （下面几项三种风格都有）
  //   "glossary": false 不要底部的名词解释框（默认自动：能力里有疯狂、复活、可能、中毒/醉酒才放，放不下就不放）；也可以写 [{"name": "…", "text": "…"}] 自己定
  //   "color_role_names": false 能力里的角色名不按阵营上色
  //   "hide_roles": ["某规则"] 不印某个角色（比如只是用来放规则的传奇角色）
  //   可加 "decor": "leaves"（内置简单图案：leaves / stars / suits，默认 none）
  //   可加 "overlays": [{"file": "corner.png", "x": 0, "y": 0, "w": 180, "rot": 0}]（作者自己的装饰图）
  // ③ 波纹风格（代码绘制）
  // "background": {"mode": "wave", "theme": "navy"},      // navy / crimson / forest / plum / ink

  "size": [1024, 1536],
  "crop": [56, 1412],               // 可选：成品只保留这段高度

  "layout": {
    "main":   [134, 258, 756, 1042],   // 正文区 [x, y, 宽, 高]
    "left":   [22, 266, 80, 1016],     // 首个夜晚条
    "right":  [922, 266, 80, 1016],    // 其他夜晚条
    "title":  [326, 124, 400, 168],    // 标题 [中心x, 中心y, 最大宽, 最大高]
    "byline": [328, 208],              // 署名行中心点
    "note":   [650, 106, 296, 100, -3],// 规则纸条 [x, y, 宽, 高, 旋转角度]；没有就不写
    "footer": [510, 1357]              // 页脚中心点
  },

  "title": {"style": "cards", "font": "huangyou"},
  "byline": "作者：{author}<s>|</s>支持 {players} 人",

  "rules_title": "额外规则",        // 纸条小标题，不要就留空
  "rules": [{"name": "军团即成", "text": "……"}, {"text": "没有名字的规则"}],

  "english": {"角色id": "Slayer"},   // 角色英文名，可不填
  "notes":   {"角色id": "补充说明文字"},
  "hide_jinxes": [["角色id", "相克对象id"]],  // 这条相克不在角色下方显示（比如已经写进额外规则）
  "sections": null,                  // 自定义分区，见下
  "night": {"info_after": 100},      // 或 "first": […], "other": […] 写死顺序
  "footer": ["* 代表非首个夜晚", "非官方玩家自制剧本"],
  "style": {"mark": "♠", "token": "circle"},
  "keywords": {"gold": ["审判日"]},
  "icons_dir": "icons",              // icons/<角色id>.png 优先于 JSON 里的 image
  "official_icons_dir": null,        // 图标链接下载不到时，到这个目录找同名文件（如 slayer.png）
  "scale": 3, "quality": 93
}
```

## title

`python -m botc_sheet titles sheet.json` 会列出一批现成配置。常用字段：

| 字段 | 说明 |
| --- | --- |
| `style` | `gradient`（默认）/ `cards` 扑克牌 / `chips` 筹码 / `neon` 霓虹 / `seal` 毛笔+朱印 |
| `font` | `python -m botc_sheet fonts` 列出的名字，或 .ttf 路径 |
| `scheme` | 整体配色：`G` 鎏金 `R` 血红 `I` 象牙白 `K` 黑金 `E` 幽绿 `S` 银蓝 `N` 深蓝 `B` 亮蓝 `D` 黑红 `P` 蓝紫 `T` 墨灰 `C` 砖红 |
| `schemes` | 逐字配色：列表 `["D","D","N","B"]`，或 `{"0": "R", "-1": "R"}`，或 `"half:C"`（后一半的字用 C） |
| `sizes` / `rots` / `dys` | 逐字大小倍率 / 旋转角度 / 上下偏移，写法同上 |
| `jitter` | 0 = 整齐，1 = 大小角度错落（默认） |
| `drips` | 滴血：`"red"`（默认，只给红色字）/ `true` / `false` / 下标列表 |
| `bold` `outline` `inline` `rough` `spacing` | 加粗、外描边、内描边、毛边、字距 |
| `scale` | 在标题框里再整体缩放 |

## sections

默认按 镇民 / 外来者 / 爪牙 / 恶魔 / 旅行者 / 传奇角色 分区，每区两栏；恶魔只有一个且后面有传奇角色时，两者并排。要自己安排时：

```json
"sections": [
  ["townsfolk"], ["outsider"], ["minion"], ["demon"],
  [{"title": "传奇角色·说书人", "kind": "fabled", "roles": ["id1"]},
   {"title": "奇遇角色", "kind": "loric", "roles": ["id2"]}]
]
```

每个子数组是一行；一行里放两个就是左右并排。`kind` 决定颜色：`good / evil / traveler / fabled / loric`。

## style

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `mark` | `♠` | 小标题前的符号：`♠ ♥ ♦ ♣`、任意字符，或空 |
| `token` | `circle` | `circle` 月亮/太阳图标 + 红底圆牌的爪/魔；`ring` 白圈白字的爪/魔（经典风格默认）；`plain` 爪/魔只写字；`text` 月/爪/魔/日全写字 |
| `strip` | `spread` | 夜晚条：`spread` 图标铺满整条；`packed` 竖排标题 + 紧凑图标（经典风格默认） |
| `players_in_header` | `false` | 把“支持 N 人”放到第一行小标题右侧（经典风格默认开） |
| `rules` | `note` | 额外规则位置：`note` 右上角纸条，`bottom` 正文末尾灰框 |
| `good` `evil` `fabled` `loric` | | 角色名和小标题颜色 |
| `kw_good` `kw_evil` `kw_gold` `kw_mad` | | 正文关键词颜色 |
| `icon` | 46 | 角色图标大小 |
| `max_scale` / `min_scale` | 1.30 / 0.62 | 正文自动缩放的范围 |
| `byline` `footer` `strip_label` | | 署名、页脚、夜晚条标题的颜色 |

## 对位

```bash
python -m botc_sheet render sheet.json --debug --scale 1 -o debug.jpg
```

每个 `layout` 区域会画成一个带名字的虚线框，对着模板改数字即可。`init --bg` 会自动猜 `main / left / right`，标题、署名、纸条、页脚需要自己看图填。
