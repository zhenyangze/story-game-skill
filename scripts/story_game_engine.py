#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SAVE_ROOT = SKILL_ROOT / "runtime" / "saves"
DEFAULT_STORY_REGISTRY = SKILL_ROOT / "assets" / "story-registry.json"
VALID_DIFFICULTIES = ("easy", "normal", "hard")
SUPPORTED_SAVE_SCHEMA_VERSIONS = {1, 2}
SAVE_SCHEMA_VERSION = 2


class StoryGameError(Exception):
    """Raised when the story game skill receives invalid input or state."""


@dataclass
class NodeView:
    node_id: str
    title: str
    text: str
    choices: list[dict[str, Any]]
    ending: bool


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise StoryGameError(f"File not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise StoryGameError(f"Invalid JSON in {path}: {exc}") from exc


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_slot(slot: str) -> str:
    candidate = slot.strip()
    if not candidate:
        raise StoryGameError("Save slot must not be empty")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", candidate):
        raise StoryGameError("Save slot may contain only letters, numbers, '-' and '_'")
    return candidate


def resolve_story_path(story_path: str | Path) -> Path:
    path = Path(story_path)
    if path.is_absolute():
        return path
    cwd_candidate = path.resolve()
    if cwd_candidate.exists():
        return cwd_candidate
    return (SKILL_ROOT / path).resolve()


def _story_selector_is_path_like(story_selector: str | Path) -> bool:
    selector = str(story_selector).strip()
    raw_path = Path(selector)
    return (
        raw_path.is_absolute()
        or raw_path.exists()
        or "/" in selector
        or selector.endswith(".json")
        or selector.startswith(".")
    )


def load_story_registry(registry_path: str | Path | None = None) -> list[dict[str, Any]]:
    path = Path(registry_path) if registry_path else DEFAULT_STORY_REGISTRY
    payload = _load_json(path)
    stories = payload.get("stories")
    if not isinstance(stories, list) or not stories:
        raise StoryGameError("Story registry must define a non-empty 'stories' list")

    seen_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(stories, start=1):
        if not isinstance(item, dict):
            raise StoryGameError(f"Story registry entry #{index} must be an object")
        story_id = item.get("id")
        if not isinstance(story_id, str) or not story_id.strip():
            raise StoryGameError(f"Story registry entry #{index} missing valid id")
        if story_id in seen_ids:
            raise StoryGameError(f"Story registry contains duplicate id '{story_id}'")
        relative_path = item.get("path")
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise StoryGameError(f"Story registry entry '{story_id}' missing valid path")
        story_path = resolve_story_path(relative_path)
        if not story_path.exists():
            raise StoryGameError(f"Story registry entry '{story_id}' points to missing file '{relative_path}'")
        seen_ids.add(story_id)
        normalized.append(
            {
                "id": story_id,
                "title": item.get("title", story_id),
                "summary": item.get("summary", ""),
                "theme": item.get("theme", ""),
                "tags": item.get("tags", []),
                "path": relative_path,
                "recommended_difficulty": item.get("recommended_difficulty", "normal"),
                "featured": bool(item.get("featured", False)),
            }
        )
    return normalized


def get_story_registry_entry(story_id: str, registry_path: str | Path | None = None) -> dict[str, Any]:
    for item in load_story_registry(registry_path):
        if item["id"] == story_id:
            return item
    available = ", ".join(sorted(item["id"] for item in load_story_registry(registry_path)))
    raise StoryGameError(f"Unknown built-in story '{story_id}'. Available stories: {available}")


def find_story_registry_entry(story_selector: str | Path, registry_path: str | Path | None = None) -> dict[str, Any] | None:
    if _story_selector_is_path_like(story_selector):
        return None
    selector = str(story_selector).strip()
    for item in load_story_registry(registry_path):
        if item["id"] == selector:
            return item
    return None


def resolve_story_selector(story_selector: str | Path) -> Path:
    selector = str(story_selector).strip()
    if not selector:
        raise StoryGameError("Story selector must not be empty")

    if _story_selector_is_path_like(selector):
        return resolve_story_path(selector)

    entry = find_story_registry_entry(selector)
    if entry is not None:
        return resolve_story_path(entry["path"])
    registry = load_story_registry()
    available = ", ".join(sorted(item["id"] for item in registry))
    raise StoryGameError(f"Unknown story '{selector}'. Use a valid path or one of: {available}")


def resolve_saved_story_path(story_path: str | Path) -> Path:
    path = Path(story_path)
    if path.is_absolute():
        return path
    candidate = (SKILL_ROOT / path).resolve()
    if SKILL_ROOT.resolve() not in candidate.parents and candidate != SKILL_ROOT.resolve():
        raise StoryGameError("Saved story path escapes the skill root")
    return candidate


def save_root_path(save_root: str | Path | None = None) -> Path:
    root = Path(save_root) if save_root else DEFAULT_SAVE_ROOT
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_path_for_slot(slot: str, save_root: str | Path | None = None) -> Path:
    normalized = normalize_slot(slot)
    return save_root_path(save_root) / f"{normalized}.json"


def story_relative_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(SKILL_ROOT.resolve()))
    except ValueError:
        return str(path.resolve())


def normalize_story_id(candidate: str | None = None) -> str:
    if candidate:
        normalized = re.sub(r"[^a-z0-9-]+", "-", candidate.strip().lower()).strip("-")
        normalized = re.sub(r"-{2,}", "-", normalized)
        if normalized:
            return normalized[:64]
    return f"story-pack-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"


def _condense_prompt(theme_prompt: str, limit: int = 24) -> str:
    compact = " ".join(theme_prompt.strip().split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"


def infer_story_title(theme_prompt: str, explicit_title: str | None = None) -> str:
    if explicit_title and explicit_title.strip():
        return explicit_title.strip()
    return f"题材骨架：{_condense_prompt(theme_prompt)}"


def infer_theme_profile(theme_prompt: str) -> dict[str, Any]:
    prompt = theme_prompt.lower()
    profiles = [
        {
            "id": "palace",
            "label": "宫廷权谋",
            "keywords": ["宫廷", "密诏", "后宫", "王朝", "皇城", "朝堂", "诏书"],
            "record_term": "起居注与密档",
            "record_place": "档案阁",
            "ally_term": "掌事女官与近侍",
            "witness_term": "内廷证人",
            "shadow_term": "夜行宫人",
            "watch_term": "宫墙哨位",
            "signal_term": "更鼓与传灯节奏",
            "exchange_term": "屏风后的暗线交换",
            "vault_term": "诏匣核心",
            "scheme_term": "伪诏布局",
            "false_term": "替罪说法",
            "danger_term": "宫禁风声",
            "extra_tags": ["palace", "intrigue"],
        },
        {
            "id": "sci-fi",
            "label": "科幻悬疑",
            "keywords": ["科幻", "太空", "空间站", "飞船", "轨道", "实验舱", "隔离"],
            "record_term": "日志与通行清单",
            "record_place": "日志舱",
            "ally_term": "技术员与值班医官",
            "witness_term": "黑匣子证言",
            "shadow_term": "异常信号与潜伏身影",
            "watch_term": "观测舱哨位",
            "signal_term": "系统节律与巡检窗",
            "exchange_term": "隔离区暗线交换",
            "vault_term": "核心舱门",
            "scheme_term": "调包链路",
            "false_term": "伪事故报告",
            "danger_term": "警戒等级",
            "extra_tags": ["sci-fi", "space"],
        },
        {
            "id": "campus",
            "label": "校园规则怪谈",
            "keywords": ["校园", "校规", "图书馆", "宿舍", "社团", "老师", "学生"],
            "record_term": "校规与借阅记录",
            "record_place": "档案柜与值班室",
            "ally_term": "值班同学与学生干部",
            "witness_term": "目击同学的口供",
            "shadow_term": "走廊尽头的异常身影",
            "watch_term": "顶楼连廊哨位",
            "signal_term": "熄灯广播与巡查节奏",
            "exchange_term": "封楼后的暗线交换",
            "vault_term": "封存室入口",
            "scheme_term": "缺页校规的陷阱",
            "false_term": "替你准备好的违纪叙述",
            "danger_term": "被点名的风险",
            "extra_tags": ["campus", "weird"],
        },
        {
            "id": "wuxia",
            "label": "武侠阴谋",
            "keywords": ["武侠", "江湖", "门派", "镖局", "客栈", "掌门", "秘笈"],
            "record_term": "门规与镖单",
            "record_place": "账房与藏卷阁",
            "ally_term": "师兄弟与江湖线人",
            "witness_term": "活口与口供",
            "shadow_term": "夜行高手",
            "watch_term": "屋脊哨点",
            "signal_term": "更漏与刀光节奏",
            "exchange_term": "后巷暗线交换",
            "vault_term": "秘匣入口",
            "scheme_term": "栽赃局",
            "false_term": "嫁祸说法",
            "danger_term": "追杀风声",
            "extra_tags": ["wuxia", "martial-arts"],
        },
    ]
    for profile in profiles:
        if any(keyword in theme_prompt or keyword in prompt for keyword in profile["keywords"]):
            return profile
    return {
        "id": "mystery",
        "label": "悬疑推理",
        "record_term": "记录与文书",
        "record_place": "档案层",
        "ally_term": "关键同盟",
        "witness_term": "活证言",
        "shadow_term": "异常人影",
        "watch_term": "观察哨点",
        "signal_term": "行动节律",
        "exchange_term": "暗线交换",
        "vault_term": "核心入口",
        "scheme_term": "隐藏布局",
        "false_term": "伪线索",
        "danger_term": "暴露风险",
        "extra_tags": ["mystery"],
    }


def _default_generated_tags(theme_prompt: str, profile: dict[str, Any] | None = None) -> list[str]:
    tags = ["generated", "custom-theme", "story-skeleton"]
    lowered = theme_prompt.lower()
    keyword_tags = {
        "校园": "campus",
        "科幻": "sci-fi",
        "太空": "space",
        "宫廷": "palace",
        "悬疑": "mystery",
        "怪谈": "weird",
        "武侠": "wuxia",
        "末日": "apocalypse",
        "侦探": "detective",
    }
    for keyword, tag in keyword_tags.items():
        if keyword in theme_prompt or keyword in lowered:
            tags.append(tag)
    if profile:
        tags.extend(profile.get("extra_tags", []))
        tags.append(profile["id"])
    deduped: list[str] = []
    for tag in tags:
        if tag not in deduped:
            deduped.append(tag)
    return deduped


def _default_state() -> dict[str, Any]:
    return {
        "clues": [],
        "flags": [],
        "danger": 0,
    }


def _require_string_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, list):
        raise StoryGameError(f"{label} must be a list")
    normalized: list[str] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, str) or not item.strip():
            raise StoryGameError(f"{label} item #{index} must be a non-empty string")
        if item not in normalized:
            normalized.append(item)
    return normalized


def _normalize_state(state: Any) -> dict[str, Any]:
    if state is None:
        return _default_state()
    if not isinstance(state, dict):
        raise StoryGameError("save state must be an object")

    clues = _require_string_list(state.get("clues", []), "save.state.clues")
    flags = _require_string_list(state.get("flags", []), "save.state.flags")
    danger = state.get("danger", 0)
    if not isinstance(danger, int):
        raise StoryGameError("save.state.danger must be an integer")

    return {
        "clues": clues,
        "flags": flags,
        "danger": max(0, danger),
    }


def _validate_condition_shape(condition: Any, label: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(condition, dict) or not condition:
        return [f"{label} must be a non-empty object"]

    list_fields = {
        "all_clues",
        "any_clues",
        "missing_clues",
        "all_flags",
        "any_flags",
        "missing_flags",
        "history_includes",
        "history_in_order",
    }
    number_fields = {"danger_at_least", "danger_at_most"}
    compound_fields = {"all_of", "any_of"}
    unary_fields = {"not"}
    allowed_fields = list_fields | number_fields | compound_fields | unary_fields

    for key, value in condition.items():
        field_label = f"{label}.{key}"
        if key not in allowed_fields:
            errors.append(f"{label} uses unsupported condition key '{key}'")
            continue
        if key in list_fields:
            if not isinstance(value, list) or not value:
                errors.append(f"{field_label} must be a non-empty list")
            elif not all(isinstance(item, str) and item.strip() for item in value):
                errors.append(f"{field_label} must contain only non-empty strings")
        elif key in number_fields:
            if not isinstance(value, int):
                errors.append(f"{field_label} must be an integer")
        elif key in compound_fields:
            if not isinstance(value, list) or not value:
                errors.append(f"{field_label} must be a non-empty list")
            else:
                for index, nested in enumerate(value, start=1):
                    errors.extend(_validate_condition_shape(nested, f"{field_label}[{index}]"))
        elif key in unary_fields:
            errors.extend(_validate_condition_shape(value, field_label))

    return errors


def _validate_effect_shape(effect: Any, label: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(effect, dict):
        return [f"{label} must be an object"]
    effect_type = effect.get("type")
    if effect_type not in {"grant_clue", "grant_flag", "remove_flag", "adjust_danger"}:
        return [f"{label}.type must be one of: grant_clue, grant_flag, remove_flag, adjust_danger"]

    if effect_type in {"grant_clue", "grant_flag", "remove_flag"}:
        value = effect.get("value")
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{label}.value must be a non-empty string")
    if effect_type == "adjust_danger":
        amount = effect.get("amount")
        if not isinstance(amount, int):
            errors.append(f"{label}.amount must be an integer")
    return errors


def _history_choice_ids(save: dict[str, Any]) -> list[str]:
    choice_ids: list[str] = []
    for item in save.get("choice_history", []):
        if isinstance(item, dict):
            choice_id = item.get("choice_id")
            if isinstance(choice_id, str):
                choice_ids.append(choice_id)
    return choice_ids


def _history_in_order(history: list[str], sequence: list[str]) -> bool:
    if not sequence:
        return True
    pointer = 0
    for item in history:
        if item == sequence[pointer]:
            pointer += 1
            if pointer == len(sequence):
                return True
    return False


def evaluate_condition(condition: dict[str, Any] | None, save: dict[str, Any]) -> bool:
    if not condition:
        return True

    state = save.get("state", _default_state())
    clues = set(state.get("clues", []))
    flags = set(state.get("flags", []))
    danger = int(state.get("danger", 0))
    history = _history_choice_ids(save)

    checks: list[bool] = []
    for key, value in condition.items():
        if key == "all_clues":
            checks.append(set(value).issubset(clues))
        elif key == "any_clues":
            checks.append(any(item in clues for item in value))
        elif key == "missing_clues":
            checks.append(all(item not in clues for item in value))
        elif key == "all_flags":
            checks.append(set(value).issubset(flags))
        elif key == "any_flags":
            checks.append(any(item in flags for item in value))
        elif key == "missing_flags":
            checks.append(all(item not in flags for item in value))
        elif key == "danger_at_least":
            checks.append(danger >= value)
        elif key == "danger_at_most":
            checks.append(danger <= value)
        elif key == "history_includes":
            checks.append(all(item in history for item in value))
        elif key == "history_in_order":
            checks.append(_history_in_order(history, value))
        elif key == "all_of":
            checks.append(all(evaluate_condition(item, save) for item in value))
        elif key == "any_of":
            checks.append(any(evaluate_condition(item, save) for item in value))
        elif key == "not":
            checks.append(not evaluate_condition(value, save))
        else:
            raise StoryGameError(f"Unsupported condition key during evaluation: {key}")
    return all(checks)


def apply_effects(save: dict[str, Any], effects: list[dict[str, Any]] | None) -> None:
    if not effects:
        return
    state = save.setdefault("state", _default_state())
    for effect in effects:
        effect_type = effect["type"]
        if effect_type == "grant_clue":
            value = effect["value"]
            if value not in state["clues"]:
                state["clues"].append(value)
        elif effect_type == "grant_flag":
            value = effect["value"]
            if value not in state["flags"]:
                state["flags"].append(value)
        elif effect_type == "remove_flag":
            value = effect["value"]
            state["flags"] = [item for item in state["flags"] if item != value]
        elif effect_type == "adjust_danger":
            state["danger"] = max(0, state["danger"] + effect["amount"])
        else:
            raise StoryGameError(f"Unsupported effect type during execution: {effect_type}")


def validate_story_data(story: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required_root = ["story_id", "version", "title", "start_node", "nodes"]
    for key in required_root:
        if key not in story:
            errors.append(f"Missing root field: {key}")

    nodes = story.get("nodes")
    if not isinstance(nodes, dict) or not nodes:
        errors.append("'nodes' must be a non-empty object")
        return errors

    start_node = story.get("start_node")
    if start_node not in nodes:
        errors.append(f"start_node '{start_node}' does not exist in nodes")

    endings = 0
    for node_id, node in nodes.items():
        if not isinstance(node, dict):
            errors.append(f"Node '{node_id}' must be an object")
            continue
        if not node.get("title"):
            errors.append(f"Node '{node_id}' missing title")
        if not node.get("text"):
            errors.append(f"Node '{node_id}' missing text")
        is_ending = bool(node.get("ending", False))
        if is_ending:
            endings += 1
        choices = node.get("choices", [])
        if not is_ending:
            if not isinstance(choices, list) or not 2 <= len(choices) <= 4:
                errors.append(f"Node '{node_id}' must have 2~4 choices unless it is an ending")
        elif choices:
            errors.append(f"Ending node '{node_id}' must not define choices")

        for idx, choice in enumerate(choices, start=1):
            if not isinstance(choice, dict):
                errors.append(f"Node '{node_id}' choice #{idx} must be an object")
                continue
            for key in ("id", "label", "next"):
                if not choice.get(key):
                    errors.append(f"Node '{node_id}' choice #{idx} missing {key}")
            next_node = choice.get("next")
            if next_node and next_node not in nodes:
                errors.append(f"Node '{node_id}' choice '{choice.get('id', idx)}' points to missing node '{next_node}'")
            allowed = choice.get("allowed_difficulties")
            if allowed is not None:
                if not isinstance(allowed, list) or not allowed:
                    errors.append(f"Node '{node_id}' choice '{choice.get('id', idx)}' allowed_difficulties must be a non-empty list")
                elif not all(isinstance(item, str) for item in allowed):
                    errors.append(f"Node '{node_id}' choice '{choice.get('id', idx)}' allowed_difficulties must contain only strings")
                else:
                    invalid = sorted(set(allowed) - set(VALID_DIFFICULTIES))
                    if invalid:
                        errors.append(f"Node '{node_id}' choice '{choice.get('id', idx)}' has invalid difficulties: {', '.join(invalid)}")
            if "show_if" in choice:
                errors.extend(_validate_condition_shape(choice["show_if"], f"Node '{node_id}' choice '{choice.get('id', idx)}'.show_if"))
            if "requires" in choice:
                errors.extend(_validate_condition_shape(choice["requires"], f"Node '{node_id}' choice '{choice.get('id', idx)}'.requires"))
            if "locked_label" in choice and (not isinstance(choice["locked_label"], str) or not choice["locked_label"].strip()):
                errors.append(f"Node '{node_id}' choice '{choice.get('id', idx)}' locked_label must be a non-empty string")
            effects = choice.get("effects")
            if effects is not None:
                if not isinstance(effects, list):
                    errors.append(f"Node '{node_id}' choice '{choice.get('id', idx)}' effects must be a list")
                else:
                    for effect_index, effect in enumerate(effects, start=1):
                        errors.extend(_validate_effect_shape(effect, f"Node '{node_id}' choice '{choice.get('id', idx)}'.effects[{effect_index}]"))

        difficulty_text = node.get("difficulty_text", {})
        if difficulty_text is not None and not isinstance(difficulty_text, dict):
            errors.append(f"Node '{node_id}' difficulty_text must be an object when present")
        elif isinstance(difficulty_text, dict):
            for difficulty, text in difficulty_text.items():
                if difficulty not in VALID_DIFFICULTIES:
                    errors.append(f"Node '{node_id}' difficulty_text uses invalid difficulty '{difficulty}'")
                if not isinstance(text, str) or not text.strip():
                    errors.append(f"Node '{node_id}' difficulty_text '{difficulty}' must be a non-empty string")

        conditional_text = node.get("conditional_text")
        if conditional_text is not None:
            if not isinstance(conditional_text, list):
                errors.append(f"Node '{node_id}' conditional_text must be a list when present")
            else:
                for text_index, entry in enumerate(conditional_text, start=1):
                    label = f"Node '{node_id}' conditional_text[{text_index}]"
                    if not isinstance(entry, dict):
                        errors.append(f"{label} must be an object")
                        continue
                    if not isinstance(entry.get("text"), str) or not entry["text"].strip():
                        errors.append(f"{label}.text must be a non-empty string")
                    errors.extend(_validate_condition_shape(entry.get("if"), f"{label}.if"))

    if endings < 2:
        errors.append("Story must provide at least 2 ending nodes")
    return errors


def load_story(story_path: str | Path) -> tuple[dict[str, Any], Path]:
    path = resolve_story_selector(story_path)
    story = _load_json(path)
    errors = validate_story_data(story)
    if errors:
        joined = "\n- ".join(errors)
        raise StoryGameError(f"Story validation failed:\n- {joined}")
    return story, path


def list_visible_choices(node: dict[str, Any], difficulty: str, save: dict[str, Any]) -> list[dict[str, Any]]:
    visible: list[dict[str, Any]] = []
    for index, choice in enumerate(node.get("choices", []), start=1):
        allowed = choice.get("allowed_difficulties", list(VALID_DIFFICULTIES))
        if difficulty in allowed:
            if not evaluate_condition(choice.get("show_if"), save):
                continue
            available = evaluate_condition(choice.get("requires"), save)
            label = choice.get("locked_label") if (not available and choice.get("locked_label")) else choice["label"]
            visible.append(
                {
                    "index": index,
                    "id": choice["id"],
                    "label": label,
                    "next": choice["next"],
                    "available": available,
                    "locked": not available,
                    "effects": choice.get("effects", []),
                }
            )
    return visible


def render_current_node(story: dict[str, Any], save: dict[str, Any]) -> NodeView:
    nodes = story["nodes"]
    node_id = save["current_node"]
    difficulty = save["difficulty"]
    if node_id not in nodes:
        raise StoryGameError(f"Current node '{node_id}' does not exist in story")
    node = nodes[node_id]
    parts = [node["text"]]
    diff_text = node.get("difficulty_text", {}).get(difficulty)
    if diff_text:
        parts.append(f"[{difficulty}] {diff_text}")
    for entry in node.get("conditional_text", []):
        if evaluate_condition(entry["if"], save):
            parts.append(entry["text"])
    choices = list_visible_choices(node, difficulty, save)
    return NodeView(
        node_id=node_id,
        title=node.get("title", node_id),
        text="\n\n".join(parts),
        choices=choices,
        ending=bool(node.get("ending", False)),
    )


def _story_summary(story: dict[str, Any], story_file: Path) -> dict[str, Any]:
    return {
        "story_id": story["story_id"],
        "story_version": story["version"],
        "story_title": story["title"],
        "story_asset_path": story_relative_path(story_file),
    }


def build_story_scaffold(
    theme_prompt: str,
    story_id: str | None = None,
    title: str | None = None,
    recommended_difficulty: str = "normal",
) -> tuple[dict[str, Any], dict[str, Any]]:
    prompt = " ".join(theme_prompt.strip().split())
    if not prompt:
        raise StoryGameError("Theme prompt must not be empty")
    if recommended_difficulty not in VALID_DIFFICULTIES:
        raise StoryGameError(
            f"Invalid recommended difficulty '{recommended_difficulty}'. Expected one of: {', '.join(VALID_DIFFICULTIES)}"
        )

    normalized_story_id = normalize_story_id(story_id or prompt)
    resolved_title = infer_story_title(prompt, title)
    profile = infer_theme_profile(prompt)
    record_term = profile["record_term"]
    record_place = profile["record_place"]
    ally_term = profile["ally_term"]
    witness_term = profile["witness_term"]
    shadow_term = profile["shadow_term"]
    watch_term = profile["watch_term"]
    signal_term = profile["signal_term"]
    exchange_term = profile["exchange_term"]
    vault_term = profile["vault_term"]
    scheme_term = profile["scheme_term"]
    false_term = profile["false_term"]
    danger_term = profile["danger_term"]
    registry_entry = {
        "id": normalized_story_id,
        "title": resolved_title,
        "path": f"assets/generated/{normalized_story_id}/story.json",
        "theme": f"{profile['label']} / {prompt}",
        "summary": f"根据「{profile['label']}」题材自动生成的 20+ 节点增强推理骨架：{_condense_prompt(prompt, 36)}",
        "tags": _default_generated_tags(prompt, profile),
        "recommended_difficulty": recommended_difficulty,
        "featured": False,
    }

    story = {
        "story_id": normalized_story_id,
        "version": "0.1.0",
        "title": resolved_title,
        "theme_prompt": prompt,
        "theme_style": profile["label"],
        "summary": registry_entry["summary"],
        "start_node": "opening",
        "nodes": {
            "opening": {
                "title": f"{profile['label']}开局",
                "text": f"你被卷入一场关于「{prompt}」的局。真正的关键不在表面冲突，而在谁先拿到{record_term}里的第一块碎片，谁先在{danger_term}里暴露自己。",
                "difficulty_text": {
                    "easy": f"你很快意识到现场至少留下了两类可交叉验证的痕迹，其中一类藏在{record_place}里。",
                    "hard": f"任何一次误判都可能让幕后人提前收束证据，并借{danger_term}把你推成最早出局的人。"
                },
                "choices": [
                    {
                        "id": "inspect-record",
                        "label": f"先查最容易被篡改的{record_term}",
                        "next": "archive_room",
                        "effects": [{"type": "grant_clue", "value": "evidence_fragment"}],
                    },
                    {
                        "id": "secure-ally",
                        "label": f"先去找可能愿意帮你的{ally_term}",
                        "next": "ally_scene",
                        "effects": [{"type": "grant_flag", "value": "early_contact"}],
                    },
                    {
                        "id": "trail-disturbance",
                        "label": f"立刻追查最危险的{shadow_term}",
                        "next": "side_route",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "archive_room": {
                "title": f"{record_term}缺口",
                "text": f"与「{prompt}」直接相关的{record_term}并未消失，而是被人改成了更容易误导你的顺序；真正的异常藏在{record_place}的第二层。",
                "choices": [
                    {
                        "id": "decode-pattern",
                        "label": f"拆出{record_term}里的重复规律与伪装顺序",
                        "next": "second_archive",
                        "effects": [{"type": "grant_clue", "value": "access_key"}],
                    },
                    {
                        "id": "inspect-margins",
                        "label": f"检查{record_place}边角批注与被挪动的顺序",
                        "next": "pattern_room",
                        "effects": [{"type": "grant_flag", "value": "notes_secured"}],
                    },
                    {
                        "id": "confront-gatekeeper",
                        "label": f"直接逼问掌握{record_place}入口的人",
                        "next": "hazard_scene",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "second_archive": {
                "title": f"{record_place}深层索引",
                "text": f"你发现「{prompt}」真正关键的不是表层{record_term}，而是第二层索引怎么被人故意拆散，好让{scheme_term}看起来像自然发生。",
                "choices": [
                    {
                        "id": "copy-index",
                        "label": f"抄下被拆散的索引与编号",
                        "next": "ally_scene",
                        "effects": [{"type": "grant_clue", "value": "index_copy"}],
                    },
                    {
                        "id": "follow-seal-trail",
                        "label": f"追查索引背后的封记和转手路径",
                        "next": "watch_post",
                        "effects": [{"type": "grant_flag", "value": "shadow_route"}],
                    },
                    {
                        "id": "pocket-burn-note",
                        "label": f"带走被毁去一半的旁证便签",
                        "next": "false_lead",
                        "effects": [{"type": "grant_clue", "value": "burned_note"}],
                    },
                ],
            },
            "ally_scene": {
                "title": f"{ally_term}的试探",
                "text": f"有人知道「{prompt}」背后的真相，但只会把完整版本交给值得信任的人；对这类{ally_term}来说，你的话术本身就是立场。",
                "choices": [
                    {
                        "id": "win-trust",
                        "label": f"先用现有证据换取{ally_term}信任",
                        "next": "witness_hideout",
                        "effects": [{"type": "grant_flag", "value": "ally_support"}],
                    },
                    {
                        "id": "protect-witness",
                        "label": f"先保住{witness_term}与退路，避免被抢先灭口",
                        "next": "safe_room",
                        "effects": [{"type": "grant_flag", "value": "witness_safe"}],
                    },
                    {
                        "id": "pressure-witness",
                        "label": f"施压逼出{witness_term}的答案",
                        "next": "pressure_room",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "witness_hideout": {
                "title": f"{witness_term}藏点",
                "text": f"你终于接触到与「{prompt}」有关的{witness_term}，但它并不完整，必须和前面的碎片互相校对。",
                "choices": [
                    {
                        "id": "compare-testimony",
                        "label": f"把{witness_term}和{record_term}碎片逐句对照",
                        "next": "shadow_exchange",
                        "effects": [
                            {"type": "grant_clue", "value": "witness_code"},
                            {"type": "grant_flag", "value": "witness_safe"},
                        ],
                    },
                    {
                        "id": "move-witness",
                        "label": f"先把{witness_term}转移到更隐蔽的位置",
                        "next": "safe_room",
                        "effects": [{"type": "grant_flag", "value": "witness_safe"}],
                    },
                    {
                        "id": "use-decoy-route",
                        "label": f"用诱饵路线扰乱盯梢{shadow_term}的人",
                        "next": "watch_post",
                        "effects": [{"type": "grant_flag", "value": "decoy_route"}, {"type": "adjust_danger", "amount": -1}],
                    },
                ],
            },
            "side_route": {
                "title": f"{shadow_term}侧线",
                "text": f"你从正面剧情外切出去，追查「{prompt}」里最容易被忽略的{shadow_term}。很多题材的真相都藏在主舞台之外。",
                "choices": [
                    {
                        "id": "chase-shadow",
                        "label": f"继续追紧那道{shadow_term}",
                        "next": "watch_post",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                    {
                        "id": "search-backdoor",
                        "label": f"检查可能的后门与备用通路",
                        "next": "shadow_exchange",
                        "effects": [{"type": "grant_flag", "value": "backdoor_seen"}],
                    },
                    {
                        "id": "retreat-and-plan",
                        "label": "先退一步，把追踪变成伏击",
                        "next": "safe_room",
                        "effects": [{"type": "adjust_danger", "amount": -1}],
                    },
                ],
            },
            "watch_post": {
                "title": watch_term,
                "text": f"你找到了一处能俯瞰局势变化的位置。这里决定你是继续被动追着「{prompt}」跑，还是开始反过来读懂对手的{signal_term}。",
                "choices": [
                    {
                        "id": "map-patrols",
                        "label": f"把巡逻与异动节奏记成一张图",
                        "next": "signal_room",
                        "effects": [{"type": "grant_flag", "value": "patrol_map"}],
                    },
                    {
                        "id": "tail-courier",
                        "label": "尾随传递关键物件的人",
                        "next": "clue_crossroad",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                    {
                        "id": "slip-undetected",
                        "label": "趁对方视线交错时无声撤出",
                        "next": "safe_room",
                        "effects": [{"type": "adjust_danger", "amount": -1}],
                    },
                ],
            },
            "signal_room": {
                "title": signal_term,
                "text": f"你意识到「{prompt}」背后的很多动作不是随机的，而是按照一套固定节律在运作；只要看懂这套{signal_term}，就能抢回一步先手。",
                "choices": [
                    {
                        "id": "reconstruct-rhythm",
                        "label": f"复原这套节律，判断真正的关键窗口",
                        "next": "pattern_room",
                        "effects": [{"type": "grant_clue", "value": "route_rhythm"}],
                    },
                    {
                        "id": "broadcast-false-lead",
                        "label": "故意放出假线索误导搜捕方向",
                        "next": "recovery_route",
                        "effects": [{"type": "grant_flag", "value": "misdirected_search"}, {"type": "adjust_danger", "amount": -1}],
                    },
                    {
                        "id": "rush-through-static",
                        "label": "不等分析完，顶着噪音强冲下去",
                        "next": "hazard_scene",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "shadow_exchange": {
                "title": exchange_term,
                "text": f"这里汇聚了关于「{prompt}」的零碎说法、谣言和半真半假的交易条件。真正有用的信息往往藏在谁急着否认什么里。",
                "choices": [
                    {
                        "id": "trade-rumor",
                        "label": f"用一条次级情报换取更核心的说法",
                        "next": "signal_room",
                        "effects": [{"type": "grant_clue", "value": "market_password"}],
                    },
                    {
                        "id": "mark-broker",
                        "label": "给最可疑的中间人做上标记",
                        "next": "false_lead",
                        "effects": [{"type": "grant_flag", "value": "broker_marked"}],
                    },
                    {
                        "id": "force-truth",
                        "label": "试图强逼出真话",
                        "next": "hazard_scene",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "pressure_room": {
                "title": "高压问答",
                "text": f"你把局面推到了对方几乎无法回避的程度，但这种压力也可能反过来伤害你对「{prompt}」整体布局的控制。",
                "choices": [
                    {
                        "id": "apologize-and-reset",
                        "label": "及时收手，改用更稳的方式重建信任",
                        "next": "witness_hideout",
                        "effects": [{"type": "adjust_danger", "amount": -1}],
                    },
                    {
                        "id": "keep-squeezing",
                        "label": "继续施压到底",
                        "next": "ending-bad",
                    },
                    {
                        "id": "bait-confession",
                        "label": "故意给出错误结论，诱导对方纠正你",
                        "next": "false_lead",
                        "effects": [{"type": "grant_clue", "value": "cracked_story"}, {"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "false_lead": {
                "title": false_term,
                "text": f"你拿到了一段看似完美解释「{prompt}」的说法，但越完整的故事越像是提前写好给你看的。",
                "choices": [
                    {
                        "id": "spot-contradiction",
                        "label": "专找这套说法内部最不自然的矛盾",
                        "next": "second_archive",
                        "effects": [{"type": "grant_clue", "value": "contradiction_note"}],
                    },
                    {
                        "id": "chase-fabrication",
                        "label": "先沿着伪线索追到底",
                        "next": "hazard_scene",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                    {
                        "id": "cut-losses",
                        "label": "及时止损，带着疑点转入回收路线",
                        "next": "recovery_route",
                    },
                ],
            },
            "safe_room": {
                "title": "短暂整合",
                "text": "你暂时脱离了正面视线，终于能把前面的碎片线索放到同一张桌面上重组。",
                "choices": [
                    {
                        "id": "review-evidence",
                        "label": "整理前面拿到的证据和说法",
                        "next": "pattern_room",
                        "effects": [{"type": "adjust_danger", "amount": -1}],
                    },
                    {
                        "id": "relocate-cache",
                        "label": "把关键物件与退路一起重新安放",
                        "next": "recovery_route",
                        "effects": [{"type": "grant_flag", "value": "cache_hidden"}],
                    },
                    {
                        "id": "rush-finale",
                        "label": "不再拖延，直接去最后对质点",
                        "next": "final_gate",
                    },
                ],
            },
            "pattern_room": {
                "title": "模式闭环",
                "text": f"你开始看清「{prompt}」不是单点事件，而是一条被刻意切碎的行动链；真正的关键是{scheme_term}如何把每一层证据串起来。",
                "choices": [
                    {
                        "id": "line-up-fragments",
                        "label": "把几条独立线索拼成同一张时间线",
                        "next": "clue_crossroad",
                        "effects": [{"type": "grant_clue", "value": "core_truth"}],
                    },
                    {
                        "id": "revisit-records",
                        "label": "回到档案层确认最初漏掉的细节",
                        "next": "second_archive",
                    },
                    {
                        "id": "gamble-shortcut",
                        "label": "少做一步验证，赌自己已经够接近答案",
                        "next": "hazard_scene",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "recovery_route": {
                "title": "回收路线",
                "text": f"你没有完全脱离危险，但至少重新掌握了节奏，可以把「{prompt}」的风险线慢慢拉回可控范围。",
                "choices": [
                    {
                        "id": "hide-and-recover",
                        "label": "先降风险，再把主线接回正确位置",
                        "next": "clue_crossroad",
                        "effects": [{"type": "adjust_danger", "amount": -1}],
                    },
                    {
                        "id": "loop-back",
                        "label": "回到安全点重新组织说法与证据",
                        "next": "safe_room",
                    },
                    {
                        "id": "burn-search-time",
                        "label": "故意拖延对手搜索节奏，换一口气",
                        "next": "hazard_scene",
                        "effects": [{"type": "adjust_danger", "amount": -1}],
                    },
                ],
            },
            "hazard_scene": {
                "title": "风险回声",
                "text": f"你已经被卷入「{prompt}」最危险的侧面。这里的失误不会立刻结束故事，但会让{danger_term}与代价迅速升高。",
                "conditional_text": [
                    {
                        "if": {"danger_at_least": 2},
                        "text": f"周围的节奏明显开始针对你变化，说明对手已大致判断出你的推进方式，{danger_term}正在变得具体。"
                    }
                ],
                "choices": [
                    {
                        "id": "lower-profile",
                        "label": "暂时压低存在感，争取回收节奏",
                        "next": "recovery_route",
                        "effects": [{"type": "adjust_danger", "amount": -1}],
                    },
                    {
                        "id": "double-down",
                        "label": "继续硬顶，赌对方先露错",
                        "next": "ending-bad",
                    },
                    {
                        "id": "find-secret-exit",
                        "label": "借一条不体面的退路硬切回关键点",
                        "next": "vault_entry",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "clue_crossroad": {
                "title": "线索交汇口",
                "text": f"你手上的几条支线终于开始互相证明或互相拆穿。这里决定你是得到一个够用的解释，还是得到能刺穿「{prompt}」布局的完整证明。",
                "choices": [
                    {
                        "id": "combine-three-threads",
                        "label": "把记录、证言和节奏线交叉重构",
                        "next": "vault_entry",
                        "show_if": {"all_clues": ["core_truth"]},
                    },
                    {
                        "id": "secure-last-proof",
                        "label": "再补最后一块能封死退路的证明",
                        "next": "vault_entry",
                        "requires": {"all_clues": ["access_key", "witness_code", "route_rhythm"]},
                        "locked_label": "你还缺少把三条线真正锁死在一起的最后证明。",
                        "effects": [{"type": "grant_clue", "value": "final_proof"}],
                    },
                    {
                        "id": "push-alone",
                        "label": "不等更多支撑，独自往最终点推进",
                        "next": "final_gate",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                ],
            },
            "vault_entry": {
                "title": vault_term,
                "text": f"你已经来到「{prompt}」最关键的入口前。若这里判断正确，前面收集的一切会连成闭环；若判断错误，所有人都会提前开始替{scheme_term}补锅。",
                "choices": [
                    {
                        "id": "unlock-core",
                        "label": "按掌握到的规律打开真正核心",
                        "next": "final_gate",
                        "requires": {"all_clues": ["route_rhythm", "final_proof"]},
                        "locked_label": "你还没有足够把握，贸然打开只会把最后优势送回去。",
                        "effects": [{"type": "grant_flag", "value": "vault_open"}],
                    },
                    {
                        "id": "shadow-bypass",
                        "label": "不走正路，试图从侧面绕进最终点",
                        "next": "final_gate",
                        "effects": [{"type": "adjust_danger", "amount": 1}],
                    },
                    {
                        "id": "retreat-prepare",
                        "label": "先回收信息，再决定要不要在这里摊牌",
                        "next": "recovery_route",
                    },
                ],
            },
            "final_gate": {
                "title": "最终对质",
                "text": f"你终于来到「{prompt}」的收束点。现在决定结局的，不是你知道多少，而是你能否按正确顺序拿出足够有力的链条，刺穿整套{scheme_term}。",
                "conditional_text": [
                    {
                        "if": {"danger_at_least": 2},
                        "text": f"你能感觉到对方已经提前准备了反制版本，只等你先说错第一句，让{danger_term}彻底倒向你。"
                    }
                ],
                "choices": [
                    {
                        "id": "assemble-case",
                        "label": "拼出完整证据链，冲击真结局",
                        "next": "ending-true",
                        "show_if": {"all_clues": ["core_truth", "final_proof"]},
                        "requires": {
                            "all_of": [
                                {"all_flags": ["ally_support", "witness_safe", "vault_open"]},
                                {"danger_at_most": 1},
                                {"history_in_order": ["inspect-record", "decode-pattern", "win-trust", "compare-testimony", "trade-rumor", "reconstruct-rhythm", "line-up-fragments", "secure-last-proof", "unlock-core"]}
                            ]
                        },
                        "locked_label": "你已经摸到真相边缘，但还没形成足以一击定局的完整链条。"
                    },
                    {
                        "id": "submit-partial-proof",
                        "label": "提交部分证据，争取普通好结局",
                        "next": "ending-good",
                        "requires": {"all_clues": ["evidence_fragment"]},
                        "locked_label": "你连最基础的关键碎片都还没拿稳。"
                    },
                    {
                        "id": "walk-away",
                        "label": "带着残缺真相抽身离场",
                        "next": "ending-escape",
                    },
                    {
                        "id": "accuse-wrong-target",
                        "label": "强行点名一个最像替罪羊的人",
                        "next": "ending-trap",
                    },
                ],
            },
            "ending-bad": {
                "title": "结局：失控代价",
                "text": f"你在「{prompt}」里押错了最关键的一步。故事没有立刻结束，但主动权已经完全转到对手手里，{scheme_term}开始按对方的版本固化。",
                "ending": True,
                "choices": [],
            },
            "ending-good": {
                "title": "结局：保住一半真相",
                "text": f"你没能彻底打穿「{prompt}」背后的完整布局，但至少保住了足够多的证据，让局势从必败变成可追。对{profile['label']}题材来说，这已经足以撑起后续长篇。", 
                "ending": True,
                "choices": [],
            },
            "ending-escape": {
                "title": "结局：带着疑点离开",
                "text": f"你保住了自己，却没能让「{prompt}」的真相在此刻落地。剩下的部分，只能交给以后。", 
                "ending": True,
                "choices": [],
            },
            "ending-trap": {
                "title": "结局：错置的矛头",
                "text": f"你太急着给「{prompt}」找一个能立即解释一切的人。真正的布局者借你这一指，把所有证据重新整理成对他有利的版本，让{false_term}看起来像唯一真相。",
                "ending": True,
                "choices": [],
            },
            "ending-true": {
                "title": "结局：题材骨架真结局",
                "text": f"你按正确顺序拼起了「{prompt}」所需的关键线索、同盟信任与风险控制，最终刺穿了整套{scheme_term}。这个增强骨架已经接近半可试玩状态，也具备继续扩写成长篇{profile['label']}剧情的核心结构。", 
                "ending": True,
                "choices": [],
            },
        },
    }

    errors = validate_story_data(story)
    if errors:
        joined = "\n- ".join(errors)
        raise StoryGameError(f"Generated scaffold is invalid:\n- {joined}")
    return story, registry_entry


def _save_story_registry(stories: list[dict[str, Any]], registry_path: str | Path | None = None) -> Path:
    path = Path(registry_path) if registry_path else DEFAULT_STORY_REGISTRY
    _write_json(path, {"stories": stories})
    return path


def _upsert_registry_entry(
    entry: dict[str, Any],
    registry_path: str | Path | None = None,
    force: bool = False,
) -> Path:
    resolved_registry_path = Path(registry_path) if registry_path else DEFAULT_STORY_REGISTRY
    stories = load_story_registry(resolved_registry_path) if resolved_registry_path.exists() else []
    updated: list[dict[str, Any]] = []
    replaced = False
    for existing in stories:
        if existing["id"] == entry["id"]:
            if not force:
                raise StoryGameError(f"Story registry already contains id '{entry['id']}'. Use --force to replace it")
            updated.append(entry)
            replaced = True
        else:
            updated.append(existing)
    if not replaced:
        updated.append(entry)
    return _save_story_registry(updated, resolved_registry_path)


def scaffold_story_pack(
    theme_prompt: str,
    story_id: str | None = None,
    title: str | None = None,
    recommended_difficulty: str = "normal",
    output_dir: str | Path | None = None,
    register: bool = False,
    registry_path: str | Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    story, entry = build_story_scaffold(
        theme_prompt=theme_prompt,
        story_id=story_id,
        title=title,
        recommended_difficulty=recommended_difficulty,
    )

    if output_dir is None:
        story_path = SKILL_ROOT / entry["path"]
    else:
        output_root = Path(output_dir)
        story_path = output_root / entry["id"] / "story.json"
        entry["path"] = story_relative_path(story_path.resolve())
    if story_path.exists() and not force:
        raise StoryGameError(f"Story scaffold already exists at '{story_path}'. Use --force to replace it")

    _write_json(story_path, story)
    registry_written_to = None
    if register:
        registry_written_to = str(_upsert_registry_entry(entry, registry_path=registry_path, force=force))

    return {
        "story": story,
        "story_path": str(story_path),
        "registry_entry": entry,
        "registry_written_to": registry_written_to,
    }


def _resolve_new_game_difficulty(difficulty: str | None, story_selector: str | Path, registry_entry: dict[str, Any] | None = None) -> tuple[str, str]:
    if difficulty:
        if difficulty not in VALID_DIFFICULTIES:
            raise StoryGameError(f"Invalid difficulty '{difficulty}'. Expected one of: {', '.join(VALID_DIFFICULTIES)}")
        return difficulty, "explicit"

    if registry_entry is not None:
        recommended = registry_entry.get("recommended_difficulty", "normal")
        if recommended not in VALID_DIFFICULTIES:
            raise StoryGameError(
                f"Built-in story '{registry_entry['id']}' has invalid recommended difficulty '{recommended}'"
            )
        return recommended, "recommended"

    return "normal", "default"


def describe_story(story_selector: str | Path) -> dict[str, Any]:
    story, story_file = load_story(story_selector)
    registry_entry = find_story_registry_entry(story_selector)
    details = {
        "id": story["story_id"],
        "title": story["title"],
        "summary": story.get("summary", ""),
        "theme": story.get("theme_prompt", "custom"),
        "tags": [],
        "path": story_relative_path(story_file),
        "recommended_difficulty": "normal",
        "featured": False,
        "builtin": registry_entry is not None,
        "story_id": story["story_id"],
        "version": story["version"],
        "node_count": len(story["nodes"]),
    }
    if registry_entry is not None:
        details.update(registry_entry)
        details["version"] = story["version"]
        details["node_count"] = len(story["nodes"])
        details["builtin"] = True
    return details


def create_new_game(
    slot: str,
    difficulty: str | None,
    story_path: str | Path,
    save_root: str | Path | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    registry_entry = find_story_registry_entry(story_path)
    resolved_difficulty, difficulty_source = _resolve_new_game_difficulty(difficulty, story_path, registry_entry)
    story, story_file = load_story(story_path)
    save_path = save_path_for_slot(slot, save_root)
    if save_path.exists() and not overwrite:
        raise StoryGameError(f"Save slot '{normalize_slot(slot)}' already exists. Use --overwrite to replace it")

    save = {
        "schema_version": SAVE_SCHEMA_VERSION,
        "slot": normalize_slot(slot),
        "difficulty": resolved_difficulty,
        "current_node": story["start_node"],
        "choice_history": [],
        "state": _default_state(),
        "created_at": _utc_now(),
        "updated_at": _utc_now(),
        **_story_summary(story, story_file),
    }
    save_path.write_text(json.dumps(save, ensure_ascii=False, indent=2), encoding="utf-8")
    node_view = render_current_node(story, save)
    return {
        "save": save,
        "node": node_view.__dict__,
        "save_path": str(save_path),
        "difficulty_source": difficulty_source,
        "story_details": describe_story(story_path),
    }


def _validate_loaded_save(save: dict[str, Any], slot: str) -> None:
    for key in ("schema_version", "slot", "difficulty", "current_node", "choice_history", "story_asset_path", "story_id", "story_version"):
        if key not in save:
            raise StoryGameError(f"Corrupted save slot '{normalize_slot(slot)}': missing field '{key}'")
    if save["schema_version"] not in SUPPORTED_SAVE_SCHEMA_VERSIONS:
        raise StoryGameError(f"Corrupted save slot '{normalize_slot(slot)}': unsupported schema_version '{save['schema_version']}'")
    if save["difficulty"] not in VALID_DIFFICULTIES:
        raise StoryGameError(f"Corrupted save slot '{normalize_slot(slot)}': invalid difficulty '{save['difficulty']}'")
    if not isinstance(save["choice_history"], list):
        raise StoryGameError(f"Corrupted save slot '{normalize_slot(slot)}': choice_history must be a list")
    if save["schema_version"] >= 2 and "state" not in save:
        raise StoryGameError(f"Corrupted save slot '{normalize_slot(slot)}': missing field 'state'")
    try:
        save["state"] = _normalize_state(save.get("state"))
    except StoryGameError as exc:
        raise StoryGameError(f"Corrupted save slot '{normalize_slot(slot)}': {exc}") from exc


def _migrate_save_if_needed(save: dict[str, Any]) -> bool:
    changed = False
    if save.get("schema_version") == 1:
        save["schema_version"] = SAVE_SCHEMA_VERSION
        changed = True
    if "state" not in save:
        save["state"] = _default_state()
        changed = True
    else:
        normalized = _normalize_state(save["state"])
        if normalized != save["state"]:
            save["state"] = normalized
            changed = True
    return changed


def _load_save(slot: str, save_root: str | Path | None = None) -> tuple[dict[str, Any], Path]:
    path = save_path_for_slot(slot, save_root)
    try:
        save = _load_json(path)
    except StoryGameError as exc:
        if "Invalid JSON" in str(exc):
            raise StoryGameError(f"Corrupted save slot '{normalize_slot(slot)}': invalid save JSON") from exc
        raise StoryGameError(f"Save slot '{normalize_slot(slot)}' not found") from exc

    _validate_loaded_save(save, slot)
    if _migrate_save_if_needed(save):
        path.write_text(json.dumps(save, ensure_ascii=False, indent=2), encoding="utf-8")
    return save, path


def continue_game(slot: str, save_root: str | Path | None = None) -> dict[str, Any]:
    save, path = _load_save(slot, save_root)
    story_path = resolve_saved_story_path(save["story_asset_path"])
    story, _ = load_story(story_path)
    if story["story_id"] != save["story_id"] or story["version"] != save["story_version"]:
        raise StoryGameError(f"Save slot '{normalize_slot(slot)}' points to a mismatched story version")
    node_view = render_current_node(story, save)
    return {"save": save, "node": node_view.__dict__, "save_path": str(path)}


def choose(slot: str, choice: str, save_root: str | Path | None = None) -> dict[str, Any]:
    save, path = _load_save(slot, save_root)
    story_path = resolve_saved_story_path(save["story_asset_path"])
    story, _ = load_story(story_path)
    if story["story_id"] != save["story_id"] or story["version"] != save["story_version"]:
        raise StoryGameError(f"Save slot '{normalize_slot(slot)}' points to a mismatched story version")
    node_view = render_current_node(story, save)
    if node_view.ending:
        raise StoryGameError(f"Save slot '{slot}' is already at an ending node")

    selected = None
    for item in node_view.choices:
        if choice == item["id"] or choice == str(item["index"]):
            selected = item
            break
    if selected is None:
        raise StoryGameError(f"Invalid choice '{choice}' for slot '{slot}'")
    if not selected["available"]:
        raise StoryGameError(f"Choice '{selected['id']}' is currently locked for slot '{slot}'")

    save["choice_history"].append(
        {
            "from_node": save["current_node"],
            "choice_id": selected["id"],
            "to_node": selected["next"],
            "chosen_at": _utc_now(),
        }
    )
    apply_effects(save, selected.get("effects"))
    save["current_node"] = selected["next"]
    save["updated_at"] = _utc_now()
    path.write_text(json.dumps(save, ensure_ascii=False, indent=2), encoding="utf-8")
    new_node_view = render_current_node(story, save)
    return {"save": save, "node": new_node_view.__dict__, "save_path": str(path)}


def list_saves(save_root: str | Path | None = None) -> list[dict[str, Any]]:
    root = save_root_path(save_root)
    summaries: list[dict[str, Any]] = []
    for save_file in sorted(root.glob('*.json')):
        slot = save_file.stem
        try:
            save = json.loads(save_file.read_text(encoding='utf-8'))
            _validate_loaded_save(save, slot)
        except (json.JSONDecodeError, StoryGameError) as exc:
            summaries.append({
                'slot': slot,
                'status': 'corrupted',
                'path': str(save_file),
                'error': str(exc),
            })
            continue
        summaries.append({
            'slot': save.get('slot', slot),
            'story_title': save.get('story_title'),
            'difficulty': save.get('difficulty'),
            'current_node': save.get('current_node'),
            'updated_at': save.get('updated_at'),
            'path': str(save_file),
            'status': 'ok',
        })
    return summaries


def show_save(slot: str, save_root: str | Path | None = None) -> dict[str, Any]:
    save, path = _load_save(slot, save_root)
    return {'save': save, 'save_path': str(path)}


def list_stories(registry_path: str | Path | None = None) -> list[dict[str, Any]]:
    stories = load_story_registry(registry_path)
    summaries: list[dict[str, Any]] = []
    for item in stories:
        story, _ = load_story(item["id"])
        summaries.append(
            {
                **item,
                "story_id": story["story_id"],
                "version": story["version"],
                "node_count": len(story["nodes"]),
            }
        )
    return summaries
