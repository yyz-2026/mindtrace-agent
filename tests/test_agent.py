"""MindTrace-Agent 自动化测试（仅使用标准库 unittest）。"""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent import MindTraceAgent  # noqa: E402
from agent.errors import ToolError  # noqa: E402
from agent.state import load_state  # noqa: E402
from agent.tools import record_evidence  # noqa: E402
from agent.verifier import verify_state  # noqa: E402


class AgentTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="mindtrace_test_"))
        self.agent = MindTraceAgent(task_dir=self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_wrong_answer_has_traceable_chain(self) -> None:
        state = self.agent.run(
            item_id="eq-2x-plus-3",
            student_answer="x=5",
            reasoning="2x = 7 + 3 = 10，两边同除以 2，得 x = 5",
        )
        self.assertEqual(state["status"], "completed")
        self.assertFalse(state["grading"]["correct"])
        self.assertEqual(state["misconception"]["misconception_id"], "move-without-sign-change")
        self.assertTrue(state["misconception"]["needs_teacher_review"])
        self.assertTrue(state["knowledge"]["items"])
        self.assertTrue(all(card["source"] for card in state["knowledge"]["items"]))
        self.assertIn("移项", state["feedback"]["feedback"])
        self.assertTrue(state["verification"]["passed"])
        self.assertEqual(state["teacher_review"]["status"], "pending")
        self.assertGreaterEqual(len(state["tool_log"]), 6)
        self.assertTrue(all(entry["ok"] for entry in state["tool_log"]))

    def test_correct_answer_does_not_force_misconception(self) -> None:
        state = self.agent.run(
            item_id="eq-2x-plus-3",
            student_answer="x=2",
            reasoning="2x = 7 - 3 = 4，两边同除以 2，得 x = 2",
        )
        self.assertEqual(state["status"], "completed")
        self.assertTrue(state["grading"]["correct"])
        self.assertIsNone(state["misconception"]["misconception_id"])
        self.assertTrue(state["verification"]["passed"])

    def test_empty_answer_is_rejected_without_fake_feedback(self) -> None:
        state = self.agent.run(item_id="eq-2x-plus-3", student_answer="", reasoning="")
        self.assertEqual(state["status"], "error")
        self.assertEqual(state["errors"][0]["code"], "EMPTY_ANSWER")
        self.assertIsNone(state["feedback"])
        self.assertFalse(state["verification"]["passed"])

    def test_missing_knowledge_base_blocks_feedback(self) -> None:
        agent = MindTraceAgent(task_dir=self.tmp, kb_path=self.tmp / "no_such_kb.json")
        state = agent.run(item_id="eq-2x-plus-3", student_answer="x=5", reasoning="2x=7+3")
        self.assertEqual(state["status"], "error")
        self.assertEqual(state["errors"][0]["code"], "KB_MISSING")
        self.assertIsNone(state["feedback"])

    def test_unknown_item_is_rejected(self) -> None:
        state = self.agent.run(item_id="no-such-item", student_answer="x=2")
        self.assertEqual(state["status"], "error")
        self.assertEqual(state["errors"][0]["code"], "UNKNOWN_ITEM")

    def test_task_state_is_persisted(self) -> None:
        state = self.agent.run(item_id="eq-2x-plus-3", student_answer="x=5", reasoning="2x=7+3")
        loaded = load_state(state["task_id"], self.tmp)
        self.assertEqual(loaded["task_id"], state["task_id"])
        self.assertEqual(loaded["status"], "completed")

    def test_overlong_answer_is_rejected(self) -> None:
        answer = "x=2（" + "补充说明" * 1200 + "）"
        state = self.agent.run(item_id="eq-2x-plus-3", student_answer=answer, reasoning="2x=7-3=4，x=2")
        self.assertEqual(state["status"], "error")
        self.assertEqual(state["errors"][0]["code"], "ANSWER_TOO_LONG")
        self.assertIsNone(state["feedback"])

    def test_overlong_reasoning_is_rejected(self) -> None:
        state = self.agent.run(
            item_id="eq-2x-plus-3",
            student_answer="x=2",
            reasoning="a" * 6000,
        )
        self.assertEqual(state["status"], "error")
        self.assertEqual(state["errors"][0]["code"], "REASONING_TOO_LONG")
        self.assertIsNone(state["feedback"])

    def test_verifier_rejects_uncited_feedback(self) -> None:
        state = self.agent.run(item_id="eq-2x-plus-3", student_answer="x=5", reasoning="2x=7+3")
        tampered = dict(state)
        tampered["feedback"] = dict(state["feedback"], cited_knowledge_ids=["not-in-knowledge"])
        result = verify_state(tampered)
        self.assertFalse(result["passed"])
        self.assertFalse(next(c for c in result["checks"] if c["name"] == "feedback_traceable")["passed"])

    def test_tool_raises_structured_error(self) -> None:
        with self.assertRaises(ToolError) as ctx:
            record_evidence("unknown", "x=1")
        self.assertEqual(ctx.exception.code, "UNKNOWN_ITEM")


if __name__ == "__main__":
    unittest.main(verbosity=2)
