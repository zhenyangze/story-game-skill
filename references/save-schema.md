# Save Schema

存档目录默认在 `runtime/saves/`。

## Save file naming
- 文件名为 `<slot>.json`
- `slot` 只能包含字母、数字、`-`、`_`
- 默认不允许同名静默覆盖；需显式 `--overwrite`

## Save fields
- `schema_version`: 当前为 `2`；读取时兼容旧版 `1` 并自动迁移
- `slot`: 槽位名
- `difficulty`: `easy | normal | hard`
- `current_node`: 当前节点 id
- `choice_history`: 已做选择数组
- `state`: 轻量状态对象
  - `clues`: 已获得线索 id 数组
  - `flags`: 已触发 flag id 数组
  - `danger`: 隐藏危险值整数（默认 0，不向普通文本玩家直接展示）
- `story_id`: 剧情包 id
- `story_version`: 剧情包版本
- `story_title`: 剧情标题
- `story_asset_path`: skill 内相对路径或绝对路径
- `created_at` / `updated_at`: ISO8601 UTC 时间戳

## Choice history entry
- `from_node`: 选择发生时所在节点
- `choice_id`: 选择 id
- `to_node`: 跳转到的节点 id（v2 新增）
- `chosen_at`: ISO8601 UTC 时间戳

## Error behavior
- 缺失槽位：返回 `slot not found`
- 非法 JSON：返回 `corrupted save`
- 缺字段或非法难度：返回 `corrupted save`
