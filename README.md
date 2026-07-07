# Story Game Skill

A text-first branching story game system with difficulty selection, clue/flag progression, and multi-slot saves.

## Features

- **Branching narratives**: 2~4 choices per key scene
- **Difficulty levels**: Easy, Normal, Hard
- **Clue & flag system**: Track player progress and unlock hidden paths
- **Hidden danger escalation**: Recovery routes for risky decisions
- **Multi-slot saves**: Save and resume across sessions
- **Story pack support**: Built-in themes + custom story JSON files
- **Story scaffolding**: Generate new story skeletons from a single sentence

## Quick Start

```bash
# List available bundled stories
python3 .codex/skills/story-game-skill/scripts/play_story_game.py list-stories

# Start a new game
python3 .codex/skills/story-game-skill/scripts/play_story_game.py new --slot my-run --story-id midnight-inheritance

# Make a choice
python3 .codex/skills/story-game-skill/scripts/play_story_game.py choose --slot my-run --choice 1

# Continue a saved game
python3 .codex/skills/story-game-skill/scripts/play_story_game.py continue --slot my-run

# View all saves
python3 .codex/skills/story-game-skill/scripts/play_story_game.py list-saves
```

## Project Structure

```
story-game-skill/
├── agents/              # Game agent logic
├── assets/
│   ├── demo-story/      # Demo story pack
│   └── story-registry.json
├── references/          # Schema documentation
│   ├── story-schema.md
│   └── save-schema.md
├── runtime/
│   └── saves/           # Save files
├── scripts/
│   ├── play_story_game.py
│   ├── validate_story_pack.py
│   └── test_story_game.py
└── SKILL.md            # Full skill documentation
```

## Generating New Stories

```bash
# Scaffold a new story from a theme
python3 .codex/skills/story-game-skill/scripts/play_story_game.py scaffold-story \
  --prompt "校园规则怪谈，图书馆封楼夜与缺页校规" \
  --story-id campus-rules \
  --register
```

## Validation

```bash
# Validate a story pack
python3 .codex/skills/story-game-skill/scripts/validate_story_pack.py \
  .codex/skills/story-game-skill/assets/demo-story/story.json

# Run tests
python3 .codex/skills/story-game-skill/scripts/test_story_game.py
```

## Requirements

- Python 3.x
- See `references/story-schema.md` for story pack format
