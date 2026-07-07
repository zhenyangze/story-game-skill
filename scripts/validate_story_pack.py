#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys

from story_game_engine import StoryGameError, validate_story_data, resolve_story_path, _load_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a story-game-skill story pack")
    parser.add_argument("story_path")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    try:
        story_path = resolve_story_path(args.story_path)
        story = _load_json(story_path)
        errors = validate_story_data(story)
        if errors:
            if args.json:
                print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False, indent=2), file=sys.stderr)
            else:
                print("Story validation failed:", file=sys.stderr)
                for error in errors:
                    print(f"- {error}", file=sys.stderr)
            return 1
        payload = {
            "ok": True,
            "story_id": story["story_id"],
            "version": story["version"],
            "node_count": len(story["nodes"]),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else f"valid story pack: {story['story_id']} ({len(story['nodes'])} nodes)")
        return 0
    except StoryGameError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
