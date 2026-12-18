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
| `night` | `{"first": [角色名…], "other": [角色名…]}`，按行动先后；首夜用 `"爪牙信息"`、`"恶魔信息"`（或一个 `"@info"`）标出信息的位置。也可以直接写在顶层的 `first` / `other` |
| `jinxes` | `[[角色A, 角色B, 文字], …]`，或 `[{"a": …, "b": …, "text": …}]` |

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
| `jinxes` | 相克规则，写在两个角色中的一个上；另有一条 `team: "a jinxed"` 的同内容条目 |
| `_meta.logo` | 剧本标题图，网址或内嵌；用 `python -m botc_sheet logo` 生成 |

## 和魔典工具对齐的几处

生成的 JSON 按 [botc-storyteller](https://github.com/kevinnie2003/botc-storyteller)（说书人魔典工具）读剧本的方式来写，其他常见的中文魔典工具也是这一套：

- **夜晚顺序**：行动先后以源文件里写的顺序为准，编号怎么取有两种情况。
  - 有惯用编号可参考的角色保留原编号：用 `--official roles.json` 补全的官方角色用官方数据里的编号，源文件里给角色直接写了 `firstNight` / `otherNight` 的（比如从剧本库的 JSON `unbuild --keep-numbers` 得来）用写的那个。这样同一个角色在不同剧本里编号一致。其余角色排在前后两个角色的编号之间；原编号和你写的先后冲突时，以先后为准、重新取号。
  - 没有可参考的：首夜“爪牙信息”在 2000、“恶魔信息”在 3000，角色按先后排在它们前后（信息之前 1010、1020…，两条信息之间 2010…，之后 3010…）；其他夜晚 100、200…。
  - 两套常见编号都认：一两位数的那套（信息在 4.5、7.5）和几百几千的那套（信息在 2000、3000），看参考编号是哪一套。源文件里用 `"爪牙信息"`、`"恶魔信息"` 标位置，两条连着时写一个 `"@info"` 就行。
- **相克规则**写两份：挂在角色的 `jinxes: [{id, reason}]` 上（官方剧本工具的格式），同时各写成一条 `{"name": "角色A & 角色B", "team": "a jinxed", "ability": "……"}`（集石格式）。两类工具都能显示。
- **额外规则**写进 `_meta.status: [{name, skill}]`，魔典工具会把它列在“特殊规则”里；`_meta.description` 里也带一份给人看。
- **内嵌图标**每张不超过 1 万字（128px、64 色基本都够，不够时自动减色、再缩小）。超过这个大小，botc-storyteller 不会把图标传到玩家手机上。
- 能力写着 `每个夜晚*` 的角色不应排进首夜，`build` 会提醒。

排剧本图片时用的是同一套规则，所以别处拿来的 JSON（包括 botc-storyteller“图片生成剧本”导出的）可以直接 `init` + `render`：`_meta.minionInfo / demonInfo` 写了就按它放“爪”“魔”，没写就看编号是哪一套（一两位数的放 4.5、7.5，几百几千的放 2000、3000）。

## 文件大小

有的工具会忽略过大的内嵌图标，或干脆导不进去。经验值：整个文件控制在 150 KB 以内。`python -m botc_sheet shrink 剧本.json` 会把所有内嵌图标和 logo 重新压小。
