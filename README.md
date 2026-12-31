# botc-script-sheet

给《血染钟楼》自制剧本做**剧本图片（板子）**和**可导入魔典工具的 JSON** 的一套工作流：一份写给 AI 助手的流程（[SKILL.md](SKILL.md)）、图像模型提示词模板，以及把剧本 JSON 排成图片的 Python 脚本。

![示例](docs/preview.jpg)

## 两种风格

| | 图片模板 | 经典风格 |
| --- | --- | --- |
| 背景 | 图像模型（如 GPT image）按提示词生成的空白模板 | 代码绘制：整页纸面、两侧深色窄条和细线；装饰按剧本主题另加 |
| 版式 | 夜晚图标铺满两侧条，规则在右上角纸条 | 接近钟楼剧本博物馆的排法：两侧竖排标题 + 紧凑图标，“剧本作者”在标题下，“支持 7-15 人”在首行右侧，规则在右上角纸卷（太长放不下才到正文末尾） |
| 需要素材 | 一张 1024×1536 的模板图 | 不需要 |
| 适合 | 想要贴合剧本主题的美术 | 快速出图、统一版式 |
| 配置 | `"background": {"mode": "image", "file": "bg.png"}` | `"background": {"mode": "classic", "theme": "olive"}` |

另有一个代码绘制的**波纹风格**（`"mode": "wave"`，深色波纹底 + 米色纸面，版式和图片模板相同）。

几种风格共用同一套排版：角色按阵营分区、两栏；关键词上色；相克规则在角色下方的灰框；两侧是首个夜晚 / 其他夜晚的行动顺序（只放图标）；纸面底色统一为钟楼百科的米色 `#ECE3D0`。文字、图标、标题都由程序排版，图像模型只负责画背景。

## 流程

1. **核对角色文本**，写源文件 `script.src.json`，`build` 生成剧本 JSON（图标自动压缩内嵌）
2. 缺图标的角色：用 [prompts/icons.md](prompts/icons.md) 让图像模型画，`split-icons` 切图
3. 背景：用 [prompts/background.md](prompts/background.md) 生成模板，或直接用经典风格
4. `init` → `render --debug` 对位 → `render` 出图
5. `titles` 出一张带编号的标题备选图，作者挑一个 → `logo` 写进 JSON
6. 交付 `sheet.jpg` + `剧本.json`

每一步的做法、和作者确认什么、常见返工点，都写在 [SKILL.md](SKILL.md) 里。把这个仓库交给 Claude 之类的 AI 助手，让它照着 SKILL.md 做即可；自己手动跑命令也一样。

## 安装

```bash
git clone https://github.com/kevinnie2003/botc-script-sheet && cd botc-script-sheet
pip install -r requirements.txt
python -m playwright install chromium     # 已装 Chrome/Chromium 可跳过
python -m botc_sheet fonts                # 下载开源字体到 ./fonts（约 80 MB）
```

## 用法

```bash
# 做 JSON：写一份源文件（角色、能力、图标、夜晚顺序、相克），其余自动生成
python -m botc_sheet build script.src.json          # 示例见 examples/*/script.src.json

# 经典风格：有剧本 JSON 就能出图
python -m botc_sheet init 我的剧本.json
python -m botc_sheet render sheet.json

# 图片模板
python -m botc_sheet init 我的剧本.json --bg bg.png
python -m botc_sheet render sheet.json --debug --scale 1 -o debug.jpg   # 看各区域位置，改 sheet.json
python -m botc_sheet render sheet.json

# 重新生成示例
python -m botc_sheet render examples/siyouduizheng/sheet.json
```

| 命令 | 作用 |
| --- | --- |
| `build` | 由源文件 `script.src.json` 生成剧本 JSON：自动编 id、排夜晚顺序、压缩并内嵌图标 |
| `unbuild` | 把现成的剧本 JSON 转回源文件，方便修改 |
| `init` | 根据剧本 JSON（和模板图）生成 `sheet.json` 初稿 |
| `check` | 检查人数、夜晚顺序、缺图标、相克指向、文件大小 |
| `render` | 出图；`--debug` 画出布局框 |
| `titles` | 标题备选图，每个带编号和对应配置 |
| `logo` | 标题导出为透明 PNG，并写入 `_meta.logo` |
| `split-icons` | 把图像模型生成的图标拼图切成透明 PNG |
| `embed-icons` | 把 `icons/<id>.png` 压小后内嵌进 JSON |
| `shrink` | 把 JSON 里已有的内嵌图标压到 128px / 64 色 |
| `fonts` | 下载并列出字体 |

配置说明：[docs/sheet-json.md](docs/sheet-json.md)（版式）、[docs/script-json.md](docs/script-json.md)（剧本 JSON）。

### 关于图标

剧本 JSON 里的 `image` 可以是网址或内嵌图片，排版时会下载并缓存。本仓库**不包含官方角色图标**。如果图标网址在你的网络下打不开，可以准备一个按英文 id 命名的图标目录（`slayer.png`、`virgin.png`…），用环境变量 `BOTC_OFFICIAL_ICONS` 或 `sheet.json` 的 `official_icons_dir` 指过去作为后备。

## 示例

`examples/` 里是剧本作者**过客**的七个剧本（经作者同意作为示例），和**小鸭鸭**的《愿赌服输》：

| 剧本 | 目录 | 风格 |
| --- | --- | --- |
| 死有对证 | `examples/siyouduizheng` | 图片模板（赌场），扑克牌标题；附 `title-options.jpg` |
| 军团征兵 | `examples/juntuanzhengbing` | 图片模板（军营），带规则纸条和补充说明 |
| 天外来客 | `examples/tianwailaike` | 图片模板（夜空），无纸条，成品裁切 |
| 逆流而下 | `examples/niliuerxia` | 图片模板（海浪）`sheet.json`；经典风格 `sheet-classic.json`；波纹风格 `sheet-wave.json` |
| 血染阿瓦隆 | `examples/xueranawalong` | 图片模板（王宫），私货规则纸条；角色名后标注原型角色 |
| 人格游行 | `examples/rengeyouxing` | 图片模板（深夜的假面游行）`sheet.json`；经典风格 `sheet-classic.json`；标题是作者用 GPT 出的美术字 `title.png` |
| 击鼓传花 | `examples/jiguchuanhua` | 5-6 人小板子；图片模板（元宵灯会）`sheet.json`；经典风格 `sheet-classic.json`；标题是作者用 GPT 出的美术字 `title.png`，深色横幅上用加了浅金边的 `title-light.png` |
| 愿赌服输 | `examples/yuandufushu` | 经典风格（墨绿），官方加《奥德赛》角色；附 `title-options.jpg` |

每个目录里有源文件 `script.src.json`、剧本 JSON、`sheet.json`、背景模板 `bg.png` 和成品 `sheet.jpg`。

`extras/json-from-sheet-image/` 是另一个方向的流程：拿到一张现成的剧本图片，照着它写出 JSON。[三叉戟](https://github.com/kevinnie2003/trident-botc) 里有现成的“图片生成剧本”功能可以直接用。

生成的 JSON 按 trident-botc 读剧本的方式来写（夜晚编号、相克条目、特殊规则、图标大小），细节见 [docs/script-json.md](docs/script-json.md)。

## 说明

- 代码和文档以 MIT 协议发布；`examples/` 下的剧本内容和美术归作者过客所有，不在 MIT 范围内。
- 《血染钟楼》（Blood on the Clocktower）是 Steven Medway 与 The Pandemonium Institute 的商标。本项目是非官方的玩家自制工具，与官方无关。
- 版式参考了社区里常见的剧本图片排法，背景和标题为自行绘制 / 生成，不含第三方 logo 或水印。
