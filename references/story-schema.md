# Story Schema

`assets/**/story.json` 使用 JSON 定义剧情包。

内置多题材剧情包由 `assets/story-registry.json` 统一登记；registry 只是索引，不替代单个 `story.json` 的 schema。

## Root fields
- `story_id`: 稳定 id
- `version`: 剧情包版本
- `title`: 展示标题
- `start_node`: 起始节点 id
- `nodes`: 节点映射表

## Node fields
- `title`: 节点标题
- `text`: 默认剧情文本
- `difficulty_text`: 可选。按 difficulty 覆盖/补充的文本对象
- `conditional_text`: 可选。数组；每项形如 `{ "if": <condition>, "text": "..." }`，用于根据线索/危险/历史追加反馈文本
- `choices`: 2~4 个分支选项；若节点是结局则必须为空数组
- `ending`: 结局节点标记，结局节点不可再定义有效 choices

## Choice fields
- `id`: 稳定 choice id，用于 save history
- `label`: 显示给玩家的文本
- `next`: 下一个节点 id
- `allowed_difficulties`: 可选。若存在，仅这些难度可见
- `show_if`: 可选。条件对象；不满足时该分支完全隐藏
- `requires`: 可选。条件对象；不满足时该分支可显示但不可选
- `locked_label`: 可选。`requires` 不满足时展示的替代文案
- `effects`: 可选。效果数组，支持：
  - `{ "type": "grant_clue", "value": "clue_id" }`
  - `{ "type": "grant_flag", "value": "flag_id" }`
  - `{ "type": "remove_flag", "value": "flag_id" }`
  - `{ "type": "adjust_danger", "amount": 1 }`

## Condition object
条件对象是一个非空 JSON object；同层字段按 **AND** 组合。支持：

- `all_clues`: 全部线索都拥有
- `any_clues`: 至少拥有其中一条线索
- `missing_clues`: 这些线索都尚未拥有
- `all_flags`: 全部 flag 都存在
- `any_flags`: 至少存在一个 flag
- `missing_flags`: 这些 flag 都不存在
- `danger_at_least`: 隐藏危险值大于等于给定整数
- `danger_at_most`: 隐藏危险值小于等于给定整数
- `history_includes`: 历史 choice id 全都出现过
- `history_in_order`: 历史 choice id 作为子序列按顺序出现
- `all_of`: 条件数组，全部成立
- `any_of`: 条件数组，至少一个成立
- `not`: 单个条件对象，取反

## Design notes
- `danger` 是内部隐藏状态；建议通过 `conditional_text` 传递“局势变坏”的叙事反馈，而不是直接显示数字
- `history_in_order` 适合做真结局门槛、证据链顺序、先后信任关系等推理型设计
- `show_if` 适合隐藏暗线；`requires` 适合做“看得见但现在还不够格”的策略分支

## Validation rules
- `start_node` 必须存在
- 非 ending 节点必须有 2~4 个 choices
- 所有 `next` 必须指向已存在节点
- 全局至少 2 个 ending 节点
- 所有 `condition` / `effects` 结构必须合法

## Built-in story registry
`assets/story-registry.json` 的 `stories` 数组建议包含：

- `id`: 内置 story id，供 `list-stories` / `new --story-id` 使用
- `title`: 展示标题
- `path`: 指向对应 `story.json` 的 skill 内相对路径
- `theme`: 题材描述
- `summary`: 一句话摘要
- `tags`: 标签数组
- `recommended_difficulty`: 推荐难度
- `featured`: 是否作为默认推荐剧情

## Scaffold guidance
如果要从一句话题材快速生成骨架，建议默认产出：
- 1 个开场节点
- 12+ 个中段节点（信息线 / 风险线 / 同盟线 / 观察线 / 回收线 / 交汇线）
- 1 个最终对质节点
- 至少 4 个结局节点（坏 / 好 / 抽身 / 真）

骨架的目标不是直接替代完整编剧，而是先生成一个**合法、可运行、含 clue/flag/danger/真结局门槛**的基础包，方便后续继续扩写。

若支持题材自适应模板，建议至少区分：
- 线索载体：日志 / 起居注 / 校规 / 门规 / 卷宗
- 同盟角色：医官 / 女官 / 学生 / 师兄 / 线人
- 风险表达：警戒等级 / 宫禁风声 / 被点名风险 / 追杀风声
- 最终核心：核心舱 / 诏匣 / 封存室 / 秘匣 / 密室
