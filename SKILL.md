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

JSON 是一个数组，第一项是 `_meta`，后面每个角色一项。完整字段说明见 [docs/script-json.md](docs/script-json.md)，要点：

- `id` 加剧本前缀（如 `sydz_lieshou`），避免和工具内置角色撞车；`edition: "custom"`。
- `team`：`townsfolk / outsider / minion / demon / traveler / fabled`。
- `firstNight / otherNight`：0 = 不行动；数字越小越早。本工作流的约定：首夜在爪牙/恶魔信息**之前**行动的用小于 100 的数（如 3.1、3.2），之后的从 3100 起；其他夜晚用 10、20、30…
- `reminders`：官方角色沿用官方标记，不要自己发明；原创角色按需要加。
- 相克规则写在其中一个角色的 `jinxes: [{"id": 另一角色id, "reason": "…"}]`。相克规则不是额外规则，两者不要混。
- 额外规则（私货）写进 `_meta.description`，同时写进 `sheet.json` 的 `rules`。
- `image`：官方角色用图标链接；没有现成图标的角色先留空，第 3 步补。

写完跑一遍检查，把夜晚顺序念给作者确认：

```bash
python -m botc_sheet init 剧本.json            # 生成 sheet.json 初稿（经典风格）
python -m botc_sheet check sheet.json          # 人数、夜晚顺序、缺图标、相克指向
```

## 3. 补图标

缺图标的角色，按 [prompts/icons.md](prompts/icons.md) 给用户一段提示词（附一张官方图标风格参考图），让用户用 GPT image 之类的工具生成一张拼图发回来。拿到后：

```bash
python -m botc_sheet split-icons 拼图.png --grid 2x2 --names id1,id2,id3,id4 -o icons
python -m botc_sheet embed-icons 剧本.json --icons icons     # 以 128px/64 色内嵌进 JSON
```

`icons/<角色id>.png` 存在时，排版会优先用它（高清），JSON 里放的是压小的版本。

**JSON 要小。** 有的魔典工具会忽略过大的图标或拒绝过大的文件。内嵌图标一律 128px、64 色；已经偏大的文件用 `python -m botc_sheet shrink 剧本.json` 压一遍。

## 4. 背景

两种风格都保留，由作者选：

**A. 图片模板（AI 生成背景）**
按 [prompts/background.md](prompts/background.md) 写提示词，说明主题和要带的参考图，让用户生成一张 1024×1536 的**空白模板**（只有边框、纸面和装饰，没有任何文字和图标）发回来。文字、图标、标题全部由程序排上去——不要让图像模型写字。
模板不满意时，用同一份文档里的“返修提示词”让用户改图，而不是自己用程序硬修；程序只负责把纸面颜色校到统一的米色（`background.recolor`）。

**B. 经典风格（代码绘制）**
`"background": {"mode": "classic", "theme": "navy"}`：深色波纹底、米色纸面；版式接近钟楼剧本博物馆的排法——两侧是竖排的“首个夜晚 / 其他夜晚”和紧凑排列的图标，“剧本作者”在标题下方，“支持 7-15 人”在第一行小标题右侧，底部是“*代表 非首个夜晚”，额外规则在正文末尾的灰框里。主题色：`navy / crimson / forest / plum / ink`。不需要任何图片。

无论哪种风格，**纸面底色必须是钟楼百科那种米色（`#ECE3D0` 左右）**，不能偏黄、偏灰或偏白：经典风格已内置；图片模板用 `background.recolor` 校色，或让用户按返修提示词重出。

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
- 额外规则：图片模板放右上角纸条，经典风格放正文末尾。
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
