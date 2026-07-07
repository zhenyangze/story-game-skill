#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys

from story_game_engine import (
    StoryGameError,
    choose,
    continue_game,
    create_new_game,
    list_saves,
    list_stories,
    describe_story,
    scaffold_story_pack,
    show_save,
)


def format_scene(payload: dict) -> str:
    node = payload["node"]
    save = payload["save"]
    story_details = payload.get("story_details", {})
    lines = [
        f"slot: {save['slot']}",
        f"story: {save['story_title']} ({save['difficulty']})",
        f"story-id: {save['story_id']}@{save['story_version']}",
    ]
    if story_details.get("theme"):
        lines.append(f"theme: {story_details['theme']}")
    if story_details.get("summary"):
        lines.append(f"hook: {story_details['summary']}")
    if payload.get("difficulty_source") == "recommended":
        lines.append(f"difficulty-source: auto-recommended ({save['difficulty']})")
    elif payload.get("difficulty_source") == "default":
        lines.append(f"difficulty-source: defaulted to {save['difficulty']}")
    lines.extend(
        [
            f"node: {node['title']} [{node['node_id']}]",
        node['text'],
        ]
    )
    if node['ending']:
        lines.append("\n[ending] This path has reached an ending.")
    else:
        lines.append("\nChoices:")
        for choice in node['choices']:
            lock_prefix = "[locked] " if choice.get("locked") else ""
            lines.append(f"  {choice['index']}. {lock_prefix}{choice['label']} ({choice['id']})")
    return "\n".join(lines)


def format_story_details(payload: dict) -> str:
    lines = [
        f"id: {payload['id']}",
        f"title: {payload['title']}",
        f"theme: {payload['theme']}",
        f"recommended difficulty: {payload['recommended_difficulty']}",
        f"story-id: {payload['story_id']}@{payload['version']}",
        f"nodes: {payload['node_count']}",
        f"path: {payload['path']}",
    ]
    if payload.get("featured"):
        lines.append("featured: yes")
    if payload.get("summary"):
        lines.append(f"summary: {payload['summary']}")
    if payload.get("tags"):
        lines.append(f"tags: {', '.join(payload['tags'])}")
    lines.append("")
    lines.append("start command:")
    if payload.get("builtin"):
        lines.append(
            f"  python3 .codex/skills/story-game-skill/scripts/play_story_game.py new --slot my-run --story-id {payload['id']}"
        )
        lines.append("  # omit --difficulty to use the recommended difficulty automatically")
    else:
        lines.append(
            f"  python3 .codex/skills/story-game-skill/scripts/play_story_game.py new --slot my-run --story {payload['path']}"
        )
    return "\n".join(lines)


def format_scaffold_result(payload: dict) -> str:
    entry = payload["registry_entry"]
    lines = [
        "generated story scaffold:",
        f"  id: {entry['id']}",
        f"  title: {entry['title']}",
        f"  theme: {entry['theme']}",
        f"  recommended difficulty: {entry['recommended_difficulty']}",
        f"  story path: {payload['story_path']}",
    ]
    if payload.get("registry_written_to"):
        lines.append(f"  registered in: {payload['registry_written_to']}")
    lines.append("")
    lines.append("next steps:")
    lines.append(f"  1. python3 .codex/skills/story-game-skill/scripts/validate_story_pack.py {payload['story_path']}")
    lines.append(f"  2. python3 .codex/skills/story-game-skill/scripts/play_story_game.py show-story --story {payload['story_path']}")
    lines.append(f"  3. python3 .codex/skills/story-game-skill/scripts/play_story_game.py new --slot draft-run --story {payload['story_path']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the story-game-skill text story engine")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    parser.add_argument("--save-root", help="Override the save directory")
    sub = parser.add_subparsers(dest="command", required=True)

    new_p = sub.add_parser("new", help="Start a new game")
    new_p.add_argument("--story", default="midnight-inheritance", help="Built-in story id or path to story.json")
    new_p.add_argument("--story-id", help="Explicit built-in story id")
    new_p.add_argument("--slot", required=True)
    new_p.add_argument("--difficulty", help="easy|normal|hard; omit to use built-in recommendation or default normal")
    new_p.add_argument("--overwrite", action="store_true")

    continue_p = sub.add_parser("continue", help="Continue from a save slot")
    continue_p.add_argument("--slot", required=True)

    choose_p = sub.add_parser("choose", help="Choose one branch from the current node")
    choose_p.add_argument("--slot", required=True)
    choose_p.add_argument("--choice", required=True, help="Choice index or choice id")

    sub.add_parser("list-saves", help="List all save slots")
    sub.add_parser("list-stories", help="List bundled built-in stories")

    story_p = sub.add_parser("show-story", help="Show one built-in or custom story pack summary")
    story_p.add_argument("--story", default="midnight-inheritance", help="Built-in story id or path to story.json")
    story_p.add_argument("--story-id", help="Explicit built-in story id")

    scaffold_p = sub.add_parser("scaffold-story", help="Generate a new story pack skeleton from one theme sentence")
    scaffold_p.add_argument("--prompt", required=True, help="One-sentence theme prompt, e.g. '校园规则怪谈，图书馆封楼夜'")
    scaffold_p.add_argument("--story-id", help="Optional built-in style story id; auto-generated when omitted")
    scaffold_p.add_argument("--title", help="Optional display title")
    scaffold_p.add_argument("--recommended-difficulty", default="normal", help="easy|normal|hard")
    scaffold_p.add_argument("--output-dir", help="Output root directory; defaults to assets/generated within the skill")
    scaffold_p.add_argument("--register", action="store_true", help="Append or replace this scaffold in a story registry")
    scaffold_p.add_argument("--registry-path", help="Registry JSON path used with --register")
    scaffold_p.add_argument("--force", action="store_true", help="Overwrite scaffold file or registry entry when ids collide")

    show_p = sub.add_parser("show-save", help="Show one save slot")
    show_p.add_argument("--slot", required=True)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "new":
            story_selector = args.story_id or args.story
            payload = create_new_game(args.slot, args.difficulty, story_selector, args.save_root, overwrite=args.overwrite)
            print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else format_scene(payload))
            return 0
        if args.command == "continue":
            payload = continue_game(args.slot, args.save_root)
            print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else format_scene(payload))
            return 0
        if args.command == "choose":
            payload = choose(args.slot, args.choice, args.save_root)
            print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else format_scene(payload))
            return 0
        if args.command == "list-saves":
            payload = list_saves(args.save_root)
            print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else "\n".join(json.dumps(item, ensure_ascii=False) for item in payload))
            return 0
        if args.command == "list-stories":
            payload = list_stories()
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                lines = []
                for item in payload:
                    featured = " [featured]" if item.get("featured") else ""
                    lines.append(f"{item['id']}{featured}")
                    lines.append(f"  title: {item['title']}")
                    lines.append(f"  theme: {item['theme']}")
                    lines.append(f"  nodes: {item['node_count']}  recommended: {item['recommended_difficulty']}")
                    lines.append(f"  path: {item['path']}")
                    if item.get("summary"):
                        lines.append(f"  summary: {item['summary']}")
                    if item.get("tags"):
                        lines.append(f"  tags: {', '.join(item['tags'])}")
                print("\n".join(lines))
            return 0
        if args.command == "show-story":
            story_selector = args.story_id or args.story
            payload = describe_story(story_selector)
            print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else format_story_details(payload))
            return 0
        if args.command == "scaffold-story":
            payload = scaffold_story_pack(
                theme_prompt=args.prompt,
                story_id=args.story_id,
                title=args.title,
                recommended_difficulty=args.recommended_difficulty,
                output_dir=args.output_dir,
                register=args.register,
                registry_path=args.registry_path,
                force=args.force,
            )
            print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else format_scaffold_result(payload))
            return 0
        if args.command == "show-save":
            payload = show_save(args.slot, args.save_root)
            print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else json.dumps(payload['save'], ensure_ascii=False, indent=2))
            return 0
        parser.error(f"Unknown command: {args.command}")
        return 2
    except StoryGameError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
