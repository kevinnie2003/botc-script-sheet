# 剧本 JSON 规范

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
