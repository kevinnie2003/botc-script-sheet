# 剧本 JSON 规范

最终的 JSON 不用手写：写源文件 `script.src.json`，用 `python -m botc_sheet build` 生成。本页先说源文件，再说生成出来的格式。

## 源文件 script.src.json

| 字段 | 说明 |
| --- | --- |
| `name` `author` `players` | 剧本名、作者、支持人数（默认 7-15） |
| `prefix` | 角色 id 前缀；不写就用剧本名的拼音 |
| `out` | 输出文件名，默认 `<剧本名>.json` |
| `rules_title` `rules` | 额外规则：`[{"name": "可省略", "text": "……"}]`，会写进 `_meta.description` 和 `sheet.json` |
| `description` | 想完全自己写 `_meta.description` 时用 |
| `roles` | 角色列表，见下 |
| `night` | `{"first": [角色名…], "other": [角色名…]}`，按行动先后；首夜用 `"@info"` 标出爪牙/恶魔信息的位置 |
| `jinxes` | `[[角色A, 角色B, 文字], …]` |

每个角色：

| 字段 | 说明 |
| --- | --- |
| `name` | 角色名（必填） |
| `team` | `镇民 / 外来者 / 爪牙 / 恶魔 / 旅行者 / 传奇角色`，或对应英文 |
| `ability` | 能力文本 |
| `icon` | 图标：网址（原样保留），或本地图片路径（压成 128px / 64 色内嵌）。不写时找 `icons/<id>.png` |
| `en` | 英文名，只用于剧本图片 |
| `reminders` `remindersGlobal` | 提示标记 |
| `first` `other` | 首夜 / 其他夜晚给说书人的提示语 |
| `note` | 印在图上的补充说明（不进 JSON） |
| `id` `setup` | 一般不用写：id 自动取 `前缀_拼音`，setup 看能力里有没有方括号 |
| `official` | 官方角色的英文 id，配合 `--official roles.json` 从官方数据取全部字段 |

角色也可以只写一个名字（字符串），表示“官方角色，全部照官方数据”。

`python -m botc_sheet unbuild 剧本.json` 可以把现成的 JSON 转回源文件（内嵌图标会导出到 `icons/`）。

## 生成的 JSON

多数魔典 / 说书人工具都接受这种“自定义剧本”格式：一个数组，第一项是 `_meta`，其后每个角色一项。

```json
[
  {
    "id": "_meta",
    "name": "死有对证",
    "author": "过客",
    "description": "非官方玩家自制剧本 · 支持7-15人。额外规则：……",
    "logo": "data:image/png;base64,……"
  },
  {
    "id": "sydz_lieshou",
    "name": "猎手",
    "team": "townsfolk",
    "edition": "custom",
    "image": "https://……/Slayer.png",
    "ability": "每局游戏限一次，你可以在白天时公开选择一名玩家：如果他是恶魔，他死亡。",
    "setup": false,
    "reminders": ["失去能力"],
    "remindersGlobal": [],
    "firstNight": 0,
    "otherNight": 0,
    "firstNightReminder": "",
    "otherNightReminder": "",
    "jinxes": [{"id": "sydz_xxx", "reason": "相克规则文字"}]
  }
]
```

| 字段 | 说明 |
| --- | --- |
| `id` | 全局唯一。加剧本拼音前缀（`sydz_`），避免覆盖工具内置的同名官方角色——改过能力的官方角色尤其要这样做 |
| `team` | `townsfolk` 镇民 / `outsider` 外来者 / `minion` 爪牙 / `demon` 恶魔 / `traveler` 旅行者 / `fabled` 传奇角色 |
| `ability` | 完整能力文本。设置类说明放方括号，如 `[+1外来者]` |
| `setup` | 能力是否影响开局配置（带方括号设置说明的一般是 `true`） |
| `image` | 图标：网址，或 `data:image/png;base64,…` 内嵌。内嵌的一律 128px、64 色 |
| `reminders` / `remindersGlobal` | 提示标记。官方角色沿用官方的 |
| `firstNight` / `otherNight` | 夜晚行动顺序，0 = 不行动，数字小的先行动 |
| `firstNightReminder` / `otherNightReminder` | 给说书人的夜晚提示语 |
| `jinxes` | 相克规则，写在两个角色中的一个上 |
| `_meta.logo` | 剧本标题图，网址或内嵌；用 `python -m botc_sheet logo` 生成 |

## 夜晚顺序的约定

排版时首夜一侧的顺序是：黄昏 → **序号小于 100 的角色** → 爪牙信息 → 恶魔信息 → **其余角色** → 黎明。所以：

- 需要在爪牙/恶魔信息之前行动的角色（哲学家、失忆者、疯子、卡扎利这类）：`firstNight` 用 3.1、3.2…
- 其余首夜行动的角色：从 3100 起，每个隔 100。
- 其他夜晚：10、20、30…
- 能力写着 `每个夜晚*` 的角色，`firstNight` 应为 0。

别处来的 JSON 用的是另一套编号时，在 `sheet.json` 里改 `night.info_after`，或者直接用 `night.first` / `night.other` 写死顺序。

## 文件大小

有的工具会忽略过大的内嵌图标，或干脆导不进去。经验值：整个文件控制在 150 KB 以内。`python -m botc_sheet shrink 剧本.json` 会把所有内嵌图标和 logo 重新压小。
