---
name: botc-script-sheet
description: 为血染钟楼（Blood on the Clocktower）自制剧本制作剧本图片（板子）和可导入魔典工具的 JSON。用户给出剧本名、角色表、规则，要求“做板子 / 剧本图片 / 剧本 JSON”时使用。
---

# 血染钟楼剧本图片 + JSON 工作流

输入：剧本名、作者、角色表（角色名或完整能力）、额外规则、相克规则、可选的 TIPS。
输出：`<剧本名>.json`（能导入魔典/说书人工具）和 `sheet.jpg`（剧本图片）。

整个流程是和作者来回确认的过程。**先把文字和 JSON 做对，再做美术。** 每一步交付时说明哪些内容没法核实，不要替作者做规则上的决定。

工具都在本仓库的 `botc_sheet` 里（`python -m botc_sheet --help`），首次使用先装依赖：

```bash
pip install -r requirements.txt && python -m playwright install chromium
python -m botc_sheet fonts          # 下载开源字体到 ./fonts
```

## 0. 开工前先问清楚

只问会改变成品的问题，一次问完：

- 作者署名、支持人数（默认 7-15）。
- 不认识的角色来自哪里（官方 / 奥德赛等社区扩展 / 作者原创）。
- 原创或改动过的角色，能力以作者原话为准；有歧义的句子先问，不要猜。
- 用哪种风格：**图片模板**（AI 生成背景，最贴主题）还是**经典风格**（代码绘制，不需要任何素材）。作者没说就两种都可以先出经典版看内容。
- TIPS 默认不印在图上，也不写进 JSON，除非作者要求。

## 1. 核对角色文本

- **官方角色**：用官方中文原文，一个字都不要自己改写。来源可以是官方角色数据（如集石钟楼百科、各 townsquare 仓库的 `roles.json`）。
- **社区扩展角色（如奥德赛）**：用该扩展自己文档里的原文。
- **引用别的角色的能力**：不要写“使用奥德赛湖中仙女的能力”，把能力完整写出来。
- **作者原创 / 改动角色**：按作者的意思写，但句式向官方靠拢：
  - 说书人决定的死亡：`会有一名玩家死亡`，不要写“说书人选择一名玩家，他死亡”。
  - 非首夜行动：`每个夜晚*`；限一次：`每局游戏限一次`；设置变化放方括号：`[+1外来者]`。
  - 改完把原句和新句都给作者看，由作者确认。
- 作者说“描述没有错”时，就不要动能力文本；只是提醒说书人注意的内容不要印到板子上。
- 作者纠正一处，只改那一处，不顺手改别的。

## 2. 写剧本 JSON

不要手写最终的 JSON。写一份**源文件** `script.src.json`（只写需要人决定的内容），再用 `build` 生成：

```json
{
  "name": "死有对证", "author": "过客", "prefix": "sydz", "players": "7-15",
  "rules_title": "额外规则",
  "rules": [{"text": "为了确保审判日降临，……"}],
  "roles": [
    {"name": "猎手", "en": "Slayer", "team": "镇民",
     "ability": "每局游戏限一次，你可以在白天时公开选择一名玩家：如果他是恶魔，他死亡。",
     "icon": "https://……/Slayer.png", "reminders": ["失去能力"]},
    {"name": "上膛左轮", "en": "Loaded Revolver", "team": "恶魔",
     "ability": "每个夜晚*，你要选择一项：……", "icon": "icons/sydz_shangtangzuolun.png",
     "other": "上膛左轮选择一项。……"}
  ],
  "night": {"first": ["@info", "斯芬克斯", "刀客"], "other": ["约翰提托", "斯芬克斯", "曲作家"]},
  "jinxes": [["浪人", "上膛左轮", "相克规则文字"]]
}
```

```bash
python -m botc_sheet build script.src.json
```

`build` 会自动完成：

- **id**：`前缀_拼音`（`sydz_lieshou`），避免和工具内置角色撞车；`edition: "custom"`。
- **夜晚顺序**：`night` 里按行动先后写角色名即可，自动换成数字。首夜用 `"@info"`（或分开写 `"爪牙信息"`、`"恶魔信息"`）标出信息的位置，在它前面的角色会排在信息之前。官方角色（`--official`）和直接写了 `firstNight` / `otherNight` 的角色保留原来的编号，其余排在它们之间。
- **图标**：`icon` 是网址就原样保留；是本地图片就**压成 128px / 64 色内嵌**，每张不超过 1 万字（超过的话 trident-botc 不会把图标传到玩家手机上）。没写 `icon` 时会找 `icons/<id>.png`。
- **setup**：能力里有方括号就是 `true`。
- **_meta**：名称、作者、描述；额外规则同时写进 `_meta.status`，魔典工具会列在“特殊规则”里；重新生成时保留已有的 logo。
- **相克**：写成 `[角色A, 角色B, 文字]`，生成时官方格式（角色的 `jinxes`）和集石格式（单独一条 `a jinxed`）各写一份，两类魔典工具都能显示。相克规则不是额外规则，两者不要混。
- 同目录有 `sheet.json` 时，同步其中的英文名、额外规则、补充说明（角色的 `"note"`）。
- 最后打印人数、两晚的行动顺序和发现的问题——**把行动顺序念给作者确认**。

官方角色可以只写名字：`"roles": ["洗衣妇", "共情者", …]`，再用 `--official roles.json` 指向一份官方角色数据（townsquare 格式），能力、标记、提示语都从里面取，保证是官方原文。源文件里写了的字段优先，所以“改过能力的官方角色”只需补一个 `ability`。

其他要点：

- `reminders`：官方角色沿用官方标记，不要自己发明；原创角色按需要加。
- 已有成品 JSON 想改：`python -m botc_sheet unbuild 剧本.json` 转回源文件，改完再 `build`。
- **只有一张现成的剧本图片**：[三叉戟](https://tridentbotc.com/)（仓库 trident-botc）的“图片生成剧本”可以直接读图出 JSON（图标、提示、标记从它的剧本库补），导出后 `unbuild` 就能接着改；没有它时按 [extras/json-from-sheet-image](extras/json-from-sheet-image/SKILL.md) 手工照图写源文件。它读图得到的结构（`roles`、`first`、`other`、`rules: [{name, skill}]`、`jinxes: [{a, b, text}]`）`build` 也直接认。
- 完整字段见 [docs/script-json.md](docs/script-json.md)。

```bash
python -m botc_sheet init 剧本.json            # 生成 sheet.json 初稿（经典风格）
python -m botc_sheet check sheet.json          # 人数、夜晚顺序、缺图标、相克指向
```

## 3. 补图标

缺图标的角色，按 [prompts/icons.md](prompts/icons.md) 给用户一段提示词（附一张官方图标风格参考图），让用户用 GPT image 之类的工具生成一张拼图发回来。拿到后：

```bash
python -m botc_sheet split-icons 拼图.png --grid 2x2 --names id1,id2,id3,id4 -o icons
python -m botc_sheet build script.src.json                   # 重新生成，自动压缩并内嵌 icons/<id>.png
```

`icons/<角色id>.png` 存在时，排版会优先用它（高清），JSON 里放的是压小的版本。

**JSON 要小。** 有的魔典工具会忽略过大的图标或拒绝过大的文件。`build` 生成的内嵌图标一律 128px、64 色；别处拿来的偏大的 JSON 用 `python -m botc_sheet shrink 剧本.json` 压一遍。

## 4. 背景

两种风格都保留，由作者选：

**A. 图片模板（AI 生成背景）**
按 [prompts/background.md](prompts/background.md) 写提示词，说明主题和要带的参考图，让用户生成一张 1024×1536 的**空白模板**（只有边框、纸面和装饰，没有任何文字和图标）发回来。文字、图标、标题全部由程序排上去——不要让图像模型写字。
模板不满意时，用同一份文档里的“返修提示词”让用户改图，而不是自己用程序硬修；程序只负责把纸面颜色校到统一的米色（`background.recolor`）。

**B. 经典风格（代码绘制）**
`"background": {"mode": "classic", "theme": "olive"}`：版式照钟楼剧本博物馆的排法——整页纸面，两侧深色窄条加一道细线；两侧是竖排的“首个夜晚 / 其他夜晚”和紧凑排列的图标，“爪”“魔”是白圈白字；毛笔标题居中，“剧本作者”在标题右下，“支持 7-15 人”在第一行小标题右侧；底部一块墨迹里写“*代表 非首个夜晚”；有额外规则时标题靠左，规则放右上角的纸卷里，太长放不下才到正文末尾的灰框。主题色：`olive / crimson / navy / autumn / forest / plum / ink`。不需要任何图片。

经典风格**默认没有装饰**。四角的枝叶、标题旁的小物件这类装饰，每个剧本都不一样，按作者和剧本主题来：问作者要什么，按 [prompts/background.md](prompts/background.md) 末尾的提示词让用户出透明底小图，用 `background.overlays` 放上去。不要照搬别的剧本图上的装饰，也不加 logo、水印。

另有**波纹风格**（`"mode": "wave"`，主题 `navy / crimson / forest / plum / ink`）：深色波纹底加米色纸面，版式和图片模板一样，也不需要图片。

纸面底色要对：图片模板和波纹风格用钟楼百科的米色（`#ECE3D0` 左右），经典风格用博物馆那种米色（`#E8DECD` 左右，已内置）。图片模板偏黄、偏灰时用 `background.recolor` 校色，或让用户按返修提示词重出。

可以借鉴已有剧本图片的版式，但不要照搬别人的美术，也不要加第三方的 logo 或水印。

## 5. 排版

```bash
python -m botc_sheet init 剧本.json --bg bg.png      # 图片模板：自动猜纸面和两侧条的位置
python -m botc_sheet render sheet.json --debug --scale 1 -o debug.jpg
```

`--debug` 会把 `layout` 里每个区域画成虚线框。**打开 debug 图看一眼**，对着模板调整 `sheet.json` 的坐标（单位是模板像素，宽 1024），直到正文、两侧夜晚条、标题、署名、规则纸条、页脚都落在该在的地方。然后正式出图：

```bash
python -m botc_sheet render sheet.json               # 3 倍输出，约 3072×4608
```

正文会自动缩放到刚好填满 `layout.main`。`sheet.json` 全部字段见 [docs/sheet-json.md](docs/sheet-json.md)。

版式约定（作者没有另外要求时照做）：

- 两侧夜晚顺序**只放图标，不写角色名**；黄昏/黎明用月亮、太阳图标；首夜的爪牙信息、恶魔信息用“爪”“魔”。
- 相克规则放在对应角色下方的灰框里；补充说明同理（`notes`），但只印作者明确要印的。
- 额外规则：图片模板放右上角纸条，经典风格放右上角纸卷（太长放不下才到正文末尾）。
- 页脚：`* 代表非首个夜晚` 和 `非官方玩家自制剧本`。
- 英文名（`english`）可选，官方角色用官方英文名。

出图后**自己把成品图打开检查**：有没有文字被裁、图标缺失（终端会列出）、标题压到署名、规则纸条溢出。局部放大看一两处。

## 6. 标题

```bash
python -m botc_sheet titles sheet.json            # 生成 title-options.jpg，十几个编号备选
```

把备选图发给作者挑编号；终端会打印每个编号对应的 `"title": {...}`，选中后原样写进 `sheet.json`。作者想要“某个样式换个字体”时，另写一个备选列表用 `--presets` 再出一张。
日文装饰字体缺部分简体字（如“对”“证”），备选图里会标出缺字，这类字体不要选。

定稿后生成 logo 并写进 JSON：

```bash
python -m botc_sheet logo sheet.json              # logo.png + 写入 _meta.logo
```

## 7. 交付

每次交付都给两样：`sheet.jpg` 和 `剧本.json`，并用几句话说明：

- 这次改了什么；
- 哪些是你按自己理解写的、需要作者确认（原创角色的夜晚顺序、措辞、相克是否要随之改写等）；
- 哪些没能核实（查不到原文的角色、下载不到的图标）。

改动能力文本后，图和 JSON 要一起更新；只改图上内容（如补充说明）时说明 JSON 不用换。

## 常见返工点

| 现象 | 处理 |
| --- | --- |
| 魔典工具导入后图标不显示 | JSON 太大：`shrink`，内嵌图标保持 128px |
| 工具里没有剧本 logo | 跑 `logo`，确认 `_meta.logo` 有值 |
| 标题缺字 | 换字体；`python -m botc_sheet fonts` 看列表 |
| 正文太挤 / 被裁 | 加大 `layout.main`，或调小 `style.min_scale`，或和作者商量精简 |
| 图标拼图抠不干净 | `split-icons --tolerance` 调大或调小；让用户用纯白底重出 |
| 模板纸面偏黄 / 偏灰 | `background.recolor` 指定纸面矩形和目标色 |
| 模板“AI 味”重、反光太多 | 用返修提示词让用户重出，不要程序硬修 |
