---
name: story-game-skill
description: Create, run, continue, and validate branching text-story game sessions with difficulty selection and multi-slot saves. Use when Codex needs to play or maintain a story-driven interactive game skill, resume a saved narrative, validate story JSON, or extend the bundled demo story without adding UI or complex combat.
---

# Story Game Skill

Use this skill for a text-first branching story game that supports:
- starting a new run
- choosing one bundled theme/story pack or pointing to a custom story pack
- generating a new story pack skeleton from one sentence of theme input
- choosing difficulty
- stepping through 2~4 branch choices per key scene
- clue / flag progression
- hidden danger escalation with recovery routes
- visible locked choices and hidden conditional branches
- saving and resuming across sessions with multiple slots
- validating or extending story packs

## Quick routing
- If the user wants to **start a new story**, run `scripts/play_story_game.py new ...`
- If the user wants to **browse available built-in themes**, run `scripts/play_story_game.py list-stories`
- If the user wants to **read one theme's intro / recommended difficulty**, run `scripts/play_story_game.py show-story ...`
- If the user wants to **generate a new theme skeleton from one sentence**, run `scripts/play_story_game.py scaffold-story ...`
- If the user wants to **continue an existing story**, run `list-saves`, `show-save`, then `continue`
- If the user wants to **advance the current run**, run `choose --slot <slot> --choice <index-or-id>`
- If the user wants to **edit or add a story pack**, first read `references/story-schema.md`, then run `scripts/validate_story_pack.py`
- If the user asks for UI, graphics, or battle mechanics, keep scope aligned: this skill is text-only and intentionally avoids complex combat

## Default assets
- Demo story: `assets/demo-story/story.json`
- Built-in story registry: `assets/story-registry.json`
- Save directory: `runtime/saves/`

## Gameplay workflow
1. Decide whether the user wants `new`, `continue`, `choose`, `list-saves`, or `show-save`
2. For a new run, choose:
   - `--slot <slot>`
   - optional `--difficulty easy|normal|hard`
   - optional `--story-id <built-in-id>` or `--story <built-in-id-or-story.json>`; default is the featured bundled story
   - if `--difficulty` is omitted for a built-in theme, the engine auto-uses that theme's `recommended_difficulty`
3. Present the returned node text and visible choices to the user
4. When the user picks one branch, run `choose`
5. Repeat until the script reports an ending node

## Commands

### Browse bundled themes
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py list-stories
```

### Inspect one theme before starting
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py show-story \
  --story-id vermilion-edict
```

### Start a new game
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py new \
  --slot first-run \
  --story-id midnight-inheritance
```

若省略 `--difficulty`，内置题材会自动使用推荐难度。

### Start a custom theme pack
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py new \
  --slot custom-run \
  --difficulty hard \
  --story path/to/story.json
```

### Generate a new story skeleton from one sentence
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py scaffold-story \
  --prompt "校园规则怪谈，图书馆封楼夜与缺页校规" \
  --story-id campus-rules \
  --register
```

这个命令会生成一个**合法可验证**的剧情包骨架，内含：
- 起始节点
- 20+ 节点的增强骨架
- 信息线 / 风险线 / 同盟线 / 回收线 / 最终对质线
- 按题材类型自适应的节点命名与文风（悬疑 / 宫廷 / 科幻 / 校园 / 武侠等）
- 隐藏危险值反馈
- 普通好结局 + 坏结局 + 真结局门槛
- 可继续扩写的 clue / flag / 顺序判定结构

### Continue a save
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py continue --slot first-run
```

### Make a choice
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py choose \
  --slot first-run \
  --choice 1
```

### Inspect saves
```bash
python3 .codex/skills/story-game-skill/scripts/play_story_game.py list-saves
python3 .codex/skills/story-game-skill/scripts/play_story_game.py show-save --slot first-run
```

### Validate a story pack
```bash
python3 .codex/skills/story-game-skill/scripts/validate_story_pack.py \
  .codex/skills/story-game-skill/assets/demo-story/story.json
```

## Story authoring rules
- Keep story data in JSON
- Use stable node ids and choice ids
- Keep non-ending nodes at 2~4 choices
- For bundled multi-theme support, register built-in packs in `assets/story-registry.json`
- Use `allowed_difficulties` only when difficulty should hide/show a branch
- Use `show_if` to hide branches until state conditions are met
- Use `requires` + `locked_label` when a branch should stay visible but temporarily unavailable
- Use `effects` to grant clues / flags or adjust hidden danger
- Use `conditional_text` for state-driven narrative feedback without exposing raw danger numbers
- Re-run `validate_story_pack.py` after edits
- Read `references/story-schema.md` for the full contract

## Save behavior
- Multi-slot saves are built in
- Saves persist current node, choice history, difficulty, story metadata, timestamps, and lightweight state (`clues`, `flags`, hidden `danger`)
- This skill intentionally does **not** track inventory, combat stats, or map state
- Read `references/save-schema.md` before changing save behavior

## Validation
- Skill metadata validation:
  `python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-creator/scripts/quick_validate.py" .codex/skills/story-game-skill`
- End-to-end tests:
  `python3 .codex/skills/story-game-skill/scripts/test_story_game.py`
