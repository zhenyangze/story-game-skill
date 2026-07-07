#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
PLAY = SCRIPT_DIR / "play_story_game.py"
VALIDATE = SCRIPT_DIR / "validate_story_pack.py"
STORY = SKILL_ROOT / "assets" / "demo-story" / "story.json"
REGISTRY = SKILL_ROOT / "assets" / "story-registry.json"
PYTHON = sys.executable


class StoryGameSkillTests(unittest.TestCase):
    def run_cmd(self, *args: str, expect_ok: bool = True, save_root: Path | None = None):
        cmd = [PYTHON, str(args[0])]
        if save_root is not None and "play_story_game.py" in str(args[0]):
            cmd.extend(["--save-root", str(save_root)])
        cmd.extend(args[1:])
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=SKILL_ROOT)
        if expect_ok and result.returncode != 0:
            self.fail(f"Command failed: {' '.join(cmd)}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}")
        if not expect_ok and result.returncode == 0:
            self.fail(f"Command unexpectedly succeeded: {' '.join(cmd)}\nSTDOUT:\n{result.stdout}")
        return result

    def write_story(self, path: Path, story_data: dict) -> Path:
        path.write_text(json.dumps(story_data, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def build_recovery_story(self) -> dict:
        return {
            "story_id": "mechanics-recovery",
            "version": "1.0.0",
            "title": "Mechanics Recovery",
            "start_node": "start",
            "nodes": {
                "start": {
                    "title": "Start",
                    "text": "Pick a lead.",
                    "choices": [
                        {"id": "inspect-ledger", "label": "Inspect ledger", "next": "witness_room", "effects": [{"type": "grant_clue", "value": "ledger"}]},
                        {"id": "rush-guard", "label": "Rush past the guard", "next": "risky_hall", "effects": [{"type": "adjust_danger", "amount": 2}]},
                    ],
                },
                "witness_room": {
                    "title": "Witness Room",
                    "text": "A witness waits.",
                    "choices": [
                        {"id": "trust-witness", "label": "Trust witness", "next": "code_room", "effects": [{"type": "grant_flag", "value": "ally"}]},
                        {"id": "accuse-witness", "label": "Accuse witness", "next": "ending-bad"},
                    ],
                },
                "code_room": {
                    "title": "Code Room",
                    "text": "A coded panel blocks the way.",
                    "choices": [
                        {"id": "decode-psalm", "label": "Decode the panel", "next": "risky_hall", "effects": [{"type": "grant_clue", "value": "code"}, {"type": "adjust_danger", "amount": 2}]},
                        {"id": "wait-and-report", "label": "Report with partial evidence", "next": "final_gate"},
                    ],
                },
                "risky_hall": {
                    "title": "Risky Hall",
                    "text": "Patrols are closing in.",
                    "conditional_text": [
                        {"if": {"danger_at_least": 2}, "text": "The patrol clearly knows where you are."}
                    ],
                    "choices": [
                        {"id": "hide-and-recover", "label": "Hide and recover", "next": "final_gate", "effects": [{"type": "adjust_danger", "amount": -2}]},
                        {"id": "keep-running", "label": "Keep running", "next": "ending-bad"},
                    ],
                },
                "final_gate": {
                    "title": "Final Gate",
                    "text": "One last decision remains.",
                    "choices": [
                        {
                            "id": "assemble-case",
                            "label": "Assemble the full case",
                            "next": "ending-true",
                            "show_if": {"all_clues": ["ledger", "code"]},
                            "requires": {
                                "all_of": [
                                    {"all_flags": ["ally"]},
                                    {"danger_at_most": 1},
                                    {"history_in_order": ["inspect-ledger", "trust-witness", "decode-psalm"]},
                                ]
                            },
                            "locked_label": "You can see the full theory, but the setup is still wrong.",
                        },
                        {
                            "id": "partial-report",
                            "label": "Give a partial report",
                            "next": "ending-good",
                            "requires": {"all_clues": ["ledger"]},
                            "locked_label": "You do not even have the ledger yet.",
                        },
                        {"id": "flee", "label": "Flee", "next": "ending-bad"},
                    ],
                },
                "ending-bad": {"title": "Bad", "text": "You lose the case.", "ending": True, "choices": []},
                "ending-good": {"title": "Good", "text": "You save some evidence.", "ending": True, "choices": []},
                "ending-true": {"title": "True", "text": "You prove everything.", "ending": True, "choices": []},
            },
        }

    def build_order_story(self) -> dict:
        return {
            "story_id": "mechanics-order",
            "version": "1.0.0",
            "title": "Mechanics Order",
            "start_node": "start",
            "nodes": {
                "start": {
                    "title": "Start",
                    "text": "You can prepare the case in different orders.",
                    "choices": [
                        {"id": "inspect-ledger", "label": "Inspect ledger", "next": "witness_room", "effects": [{"type": "grant_clue", "value": "ledger"}]},
                        {"id": "slip-into-choir", "label": "Slip into the choir loft", "next": "code_room"},
                        {"id": "enter-final-gate", "label": "Go to the final gate", "next": "final_gate"},
                    ],
                },
                "witness_room": {
                    "title": "Witness Room",
                    "text": "The witness will work with you if trusted.",
                    "choices": [
                        {"id": "trust-witness", "label": "Trust witness", "next": "start", "effects": [{"type": "grant_flag", "value": "ally"}]},
                        {"id": "accuse-witness", "label": "Accuse witness", "next": "ending-bad"},
                    ],
                },
                "code_room": {
                    "title": "Code Room",
                    "text": "The final code is here.",
                    "choices": [
                        {"id": "decode-psalm", "label": "Decode psalm", "next": "start", "effects": [{"type": "grant_clue", "value": "code"}]},
                        {"id": "retreat-to-foyer", "label": "Retreat", "next": "start"},
                    ],
                },
                "final_gate": {
                    "title": "Final Gate",
                    "text": "Only the right order opens the perfect ending.",
                    "choices": [
                        {
                            "id": "assemble-case",
                            "label": "Assemble the full case",
                            "next": "ending-true",
                            "show_if": {"all_clues": ["ledger", "code"]},
                            "requires": {
                                "all_of": [
                                    {"all_flags": ["ally"]},
                                    {"history_in_order": ["inspect-ledger", "trust-witness", "decode-psalm"]},
                                ]
                            },
                            "locked_label": "Your evidence exists, but the trust chain was built in the wrong order.",
                        },
                        {
                            "id": "partial-report",
                            "label": "Give a partial report",
                            "next": "ending-good",
                            "requires": {"all_clues": ["ledger"]},
                            "locked_label": "You do not have enough to report.",
                        },
                        {"id": "flee", "label": "Flee", "next": "ending-bad"},
                    ],
                },
                "ending-bad": {"title": "Bad", "text": "You fail.", "ending": True, "choices": []},
                "ending-good": {"title": "Good", "text": "You salvage part of the truth.", "ending": True, "choices": []},
                "ending-true": {"title": "True", "text": "You crack the case.", "ending": True, "choices": []},
            },
        }

    def test_story_pack_is_valid(self):
        result = self.run_cmd(str(VALIDATE), str(STORY))
        self.assertIn("valid story pack", result.stdout)
        payload = json.loads(STORY.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(payload["nodes"]), 25)

    def test_all_registered_story_packs_validate(self):
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        for item in registry["stories"]:
            story_path = SKILL_ROOT / item["path"]
            result = self.run_cmd(str(VALIDATE), str(story_path))
            self.assertIn("valid story pack", result.stdout)

    def test_new_game_creates_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            result = self.run_cmd(str(PLAY), "new", "--slot", "case1", "--difficulty", "hard", "--story", str(STORY), save_root=save_root)
            self.assertIn("slot: case1", result.stdout)
            save_file = save_root / "case1.json"
            self.assertTrue(save_file.exists())
            payload = json.loads(save_file.read_text(encoding="utf-8"))
            self.assertEqual(payload["difficulty"], "hard")
            self.assertEqual(payload["current_node"], "foyer")
            self.assertEqual(payload["schema_version"], 2)
            self.assertEqual(payload["state"], {"clues": [], "flags": [], "danger": 0})

    def test_new_game_accepts_builtin_story_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            result = self.run_cmd(str(PLAY), "new", "--slot", "builtin1", "--difficulty", "normal", "--story-id", "orbital-quarantine", save_root=save_root)
            self.assertIn("轨道隔离令", result.stdout)
            payload = json.loads((save_root / "builtin1.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["story_id"], "orbital-quarantine")

    def test_new_game_uses_recommended_difficulty_when_omitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            result = self.run_cmd(str(PLAY), "new", "--slot", "builtin2", "--story-id", "vermilion-edict", save_root=save_root)
            self.assertIn("difficulty-source: auto-recommended (hard)", result.stdout)
            payload = json.loads((save_root / "builtin2.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["difficulty"], "hard")

    def test_branch_progress_persists_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            self.run_cmd(str(PLAY), "new", "--slot", "case2", "--difficulty", "normal", "--story", str(STORY), save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "case2", "--choice", "enter-study", save_root=save_root)
            save = json.loads((save_root / "case2.json").read_text(encoding="utf-8"))
            self.assertEqual(save["current_node"], "study")
            self.assertEqual(save["choice_history"][0]["choice_id"], "enter-study")

    def test_multiple_save_slots_coexist(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            self.run_cmd(str(PLAY), "new", "--slot", "slot-a", "--difficulty", "easy", "--story", str(STORY), save_root=save_root)
            self.run_cmd(str(PLAY), "new", "--slot", "slot-b", "--difficulty", "hard", "--story", str(STORY), save_root=save_root)
            result = self.run_cmd(str(PLAY), "list-saves", save_root=save_root)
            self.assertIn("slot-a", result.stdout)
            self.assertIn("slot-b", result.stdout)

    def test_list_stories_reports_multiple_builtins(self):
        result = self.run_cmd(str(PLAY), "--json", "list-stories")
        payload = json.loads(result.stdout)
        ids = {item["id"] for item in payload}
        self.assertIn("midnight-inheritance", ids)
        self.assertIn("orbital-quarantine", ids)
        self.assertIn("vermilion-edict", ids)
        featured = next(item for item in payload if item["id"] == "midnight-inheritance")
        self.assertTrue(featured["featured"])

    def test_show_story_reports_intro_and_recommendation(self):
        result = self.run_cmd(str(PLAY), "show-story", "--story-id", "orbital-quarantine")
        self.assertIn("theme: 科幻隔离 / 空间站阴谋", result.stdout)
        self.assertIn("recommended difficulty: normal", result.stdout)
        self.assertIn("summary: 围绕样本调包与站内隔离展开的科幻推理题材。", result.stdout)

    def test_scaffold_story_generates_valid_story_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "generated"
            result = self.run_cmd(
                str(PLAY),
                "scaffold-story",
                "--prompt",
                "校园规则怪谈，图书馆封楼夜与缺页校规",
                "--story-id",
                "campus-rules",
                "--output-dir",
                str(output_dir),
            )
            story_path = output_dir / "campus-rules" / "story.json"
            self.assertTrue(story_path.exists())
            self.assertIn("generated story scaffold", result.stdout)
            validate = self.run_cmd(str(VALIDATE), str(story_path))
            self.assertIn("valid story pack", validate.stdout)
            payload = json.loads(story_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["story_id"], "campus-rules")
            self.assertGreaterEqual(len(payload["nodes"]), 20)
            self.assertIn("校园规则怪谈", payload["nodes"]["opening"]["text"])
            shown = self.run_cmd(str(PLAY), "show-story", "--story", str(story_path))
            self.assertIn("theme: 校园规则怪谈，图书馆封楼夜与缺页校规", shown.stdout)
            self.assertIn("new --slot my-run --story ", shown.stdout)
            self.assertIn("campus-rules/story.json", shown.stdout)

    def test_scaffold_story_can_register_into_custom_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "generated"
            registry_path = Path(tmp) / "registry.json"
            self.run_cmd(
                str(PLAY),
                "scaffold-story",
                "--prompt",
                "废土列车推理，最后一节车厢藏着伪证",
                "--story-id",
                "wasteland-train",
                "--output-dir",
                str(output_dir),
                "--register",
                "--registry-path",
                str(registry_path),
            )
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            entry = next(item for item in registry["stories"] if item["id"] == "wasteland-train")
            self.assertEqual(entry["recommended_difficulty"], "normal")
            self.assertIn("generated", entry["tags"])
            story_path = Path(entry["path"])
            self.assertTrue(story_path.exists())

    def test_scaffold_story_adapts_to_theme_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "generated"
            self.run_cmd(
                str(PLAY),
                "scaffold-story",
                "--prompt",
                "空间站隔离阴谋，黑匣子日志与调包样本",
                "--story-id",
                "station-case",
                "--output-dir",
                str(output_dir),
            )
            self.run_cmd(
                str(PLAY),
                "scaffold-story",
                "--prompt",
                "宫廷失诏案，深夜有人调换起居注",
                "--story-id",
                "palace-case",
                "--output-dir",
                str(output_dir),
            )
            station = json.loads((output_dir / "station-case" / "story.json").read_text(encoding="utf-8"))
            palace = json.loads((output_dir / "palace-case" / "story.json").read_text(encoding="utf-8"))
            self.assertEqual(station["theme_style"], "科幻悬疑")
            self.assertEqual(palace["theme_style"], "宫廷权谋")
            self.assertIn("日志与通行清单", station["nodes"]["archive_room"]["title"])
            self.assertIn("黑匣子证言", station["nodes"]["witness_hideout"]["title"])
            self.assertIn("起居注与密档", palace["nodes"]["archive_room"]["title"])
            self.assertIn("掌事女官与近侍", palace["nodes"]["ally_scene"]["title"])

    def test_continue_resumes_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            self.run_cmd(str(PLAY), "new", "--slot", "resume1", "--difficulty", "normal", "--story", str(STORY), save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "resume1", "--choice", "enter-study", save_root=save_root)
            result = self.run_cmd(str(PLAY), "continue", "--slot", "resume1", save_root=save_root)
            self.assertIn("封尘书房", result.stdout)

    def test_difficulty_affects_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            easy = self.run_cmd(str(PLAY), "new", "--slot", "easy-slot", "--difficulty", "easy", "--story", str(STORY), save_root=save_root)
            hard = self.run_cmd(str(PLAY), "new", "--slot", "hard-slot", "--difficulty", "hard", "--story", str(STORY), save_root=save_root)
            self.assertIn("一路延向钟楼", easy.stdout)
            self.assertNotIn("一路延向钟楼", hard.stdout)

    def test_missing_save_slot_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cmd(str(PLAY), "continue", "--slot", "missing-slot", expect_ok=False, save_root=Path(tmp))
            self.assertIn("not found", result.stderr.lower())

    def test_corrupted_save_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            (save_root / "broken.json").write_text("{not-json", encoding="utf-8")
            result = self.run_cmd(str(PLAY), "continue", "--slot", "broken", expect_ok=False, save_root=save_root)
            self.assertIn("corrupted save", result.stderr.lower())

    def test_invalid_difficulty_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cmd(str(PLAY), "new", "--slot", "bad", "--difficulty", "impossible", "--story", str(STORY), expect_ok=False, save_root=Path(tmp))
            self.assertIn("invalid difficulty", result.stderr.lower())

    def test_list_saves_marks_corrupted_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            (save_root / "broken.json").write_text(json.dumps({"slot": "broken"}, ensure_ascii=False), encoding="utf-8")
            result = self.run_cmd(str(PLAY), "list-saves", save_root=save_root)
            self.assertIn('"status": "corrupted"', result.stdout)

    def test_unsupported_schema_version_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            self.run_cmd(str(PLAY), "new", "--slot", "versioned", "--difficulty", "easy", "--story", str(STORY), save_root=save_root)
            save_file = save_root / "versioned.json"
            payload = json.loads(save_file.read_text(encoding="utf-8"))
            payload["schema_version"] = 999
            save_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            result = self.run_cmd(str(PLAY), "continue", "--slot", "versioned", expect_ok=False, save_root=save_root)
            self.assertIn("unsupported schema_version", result.stderr.lower())

    def test_non_string_allowed_difficulties_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken_story = Path(tmp) / "broken-difficulty-shape.json"
            story_data = json.loads(STORY.read_text(encoding="utf-8"))
            story_data["nodes"]["foyer"]["choices"][0]["allowed_difficulties"] = [{"bad": True}]
            broken_story.write_text(json.dumps(story_data, ensure_ascii=False, indent=2), encoding="utf-8")
            result = self.run_cmd(str(VALIDATE), str(broken_story), expect_ok=False)
            self.assertIn("only strings", result.stderr.lower())

    def test_broken_story_graph_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken_story = Path(tmp) / "broken-story.json"
            story_data = json.loads(STORY.read_text(encoding="utf-8"))
            story_data["nodes"]["foyer"]["choices"][0]["next"] = "missing-node"
            broken_story.write_text(json.dumps(story_data, ensure_ascii=False, indent=2), encoding="utf-8")
            result = self.run_cmd(str(VALIDATE), str(broken_story), expect_ok=False)
            self.assertIn("missing node", result.stderr.lower())

    def test_true_choice_hidden_without_required_clue(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            story_path = self.write_story(Path(tmp) / "recovery-story.json", self.build_recovery_story())
            self.run_cmd(str(PLAY), "new", "--slot", "recovery-a", "--difficulty", "normal", "--story", str(story_path), save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "recovery-a", "--choice", "inspect-ledger", save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "recovery-a", "--choice", "trust-witness", save_root=save_root)
            result = self.run_cmd(str(PLAY), "--json", "choose", "--slot", "recovery-a", "--choice", "wait-and-report", save_root=save_root)
            payload = json.loads(result.stdout)
            choice_ids = [choice["id"] for choice in payload["node"]["choices"]]
            self.assertNotIn("assemble-case", choice_ids)
            self.assertIn("partial-report", choice_ids)

    def test_hidden_danger_recovery_can_restore_true_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            story_path = self.write_story(Path(tmp) / "recovery-story.json", self.build_recovery_story())
            self.run_cmd(str(PLAY), "new", "--slot", "recovery-b", "--difficulty", "normal", "--story", str(story_path), save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "recovery-b", "--choice", "inspect-ledger", save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "recovery-b", "--choice", "trust-witness", save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "recovery-b", "--choice", "decode-psalm", save_root=save_root)
            final_gate = self.run_cmd(str(PLAY), "--json", "choose", "--slot", "recovery-b", "--choice", "hide-and-recover", save_root=save_root)
            payload = json.loads(final_gate.stdout)
            self.assertEqual(payload["save"]["state"]["danger"], 0)
            assemble = next(choice for choice in payload["node"]["choices"] if choice["id"] == "assemble-case")
            self.assertTrue(assemble["available"])
            ending = self.run_cmd(str(PLAY), "choose", "--slot", "recovery-b", "--choice", "assemble-case", save_root=save_root)
            self.assertIn("True", ending.stdout)

    def test_true_choice_locked_when_order_wrong(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            story_path = self.write_story(Path(tmp) / "order-story.json", self.build_order_story())
            self.run_cmd(str(PLAY), "new", "--slot", "order-bad", "--difficulty", "normal", "--story", str(story_path), save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "order-bad", "--choice", "slip-into-choir", save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "order-bad", "--choice", "decode-psalm", save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "order-bad", "--choice", "inspect-ledger", save_root=save_root)
            self.run_cmd(str(PLAY), "choose", "--slot", "order-bad", "--choice", "trust-witness", save_root=save_root)
            final_gate = self.run_cmd(str(PLAY), "--json", "choose", "--slot", "order-bad", "--choice", "enter-final-gate", save_root=save_root)
            payload = json.loads(final_gate.stdout)
            assemble = next(choice for choice in payload["node"]["choices"] if choice["id"] == "assemble-case")
            self.assertTrue(assemble["locked"])
            locked_attempt = self.run_cmd(str(PLAY), "choose", "--slot", "order-bad", "--choice", "assemble-case", expect_ok=False, save_root=save_root)
            self.assertIn("locked", locked_attempt.stderr.lower())

    def test_demo_story_true_ending_route_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            save_root = Path(tmp)
            self.run_cmd(str(PLAY), "new", "--slot", "demo-true", "--difficulty", "normal", "--story", str(STORY), save_root=save_root)
            route = [
                "enter-study",
                "inspect-fireplace",
                "pocket-seal",
                "take-servant-stairs",
                "visit-maid-quarters",
                "knock-and-talk",
                "show-burnt-seal",
                "follow-broken-glass",
                "double-back-servants-way",
                "return-foyer-from-stairs",
                "enter-study",
                "search-ledger",
                "take-ledger-copy",
                "slip-into-chapel",
                "inspect-hymn-board",
                "decode-psalm",
                "head-bell-tower",
                "signal-lawyer",
                "present-complete-case",
            ]
            result = None
            for choice_id in route:
                result = self.run_cmd(str(PLAY), "choose", "--slot", "demo-true", "--choice", choice_id, save_root=save_root)
            self.assertIsNotNone(result)
            self.assertIn("结局：灰烬证词", result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
