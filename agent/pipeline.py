"""MindTrace-Agent 核心运行管线。

一次任务：接收作答 → 记录证据 → 评分 → 错因推断 → 检索知识 →
生成反馈 → 规则验证 → 保存可追溯状态（教师复核标记为待处理）。
"""

from __future__ import annotations

import time
from pathlib import Path

from . import tools
from .errors import ToolError
from .items import get_item
from .llm import llm_status
from .planner import RulePlanner
from .state import DEFAULT_TASK_DIR, new_task_id, save_state, utc_now
from .verifier import verify_state


def _sanitize(value, limit: int = 600):
    if isinstance(value, str):
        return value if len(value) <= limit else value[:limit] + "…"
    if isinstance(value, list):
        return [_sanitize(v, limit) for v in value]
    if isinstance(value, dict):
        return {k: _sanitize(v, limit) for k, v in value.items()}
    return value


class MindTraceAgent:
    def __init__(self, task_dir: Path | str | None = None, kb_path: Path | str | None = None, planner: RulePlanner | None = None):
        self.task_dir = Path(task_dir) if task_dir else DEFAULT_TASK_DIR
        self.kb_path = Path(kb_path) if kb_path else tools.DEFAULT_KB_PATH
        self.planner = planner or RulePlanner()
        self.llm = llm_status()

    def _call(self, state: dict, tool_name: str, func, **kwargs):
        seq = len(state["tool_log"]) + 1
        start = time.perf_counter()
        args = _sanitize(kwargs)
        try:
            result = func(**kwargs)
        except ToolError as exc:
            state["tool_log"].append(
                {
                    "seq": seq,
                    "tool": tool_name,
                    "args": args,
                    "ok": False,
                    "error": exc.to_dict(),
                    "duration_ms": round((time.perf_counter() - start) * 1000, 3),
                }
            )
            raise
        except Exception as exc:  # pragma: no cover - 防御性兜底
            wrapped = ToolError("TOOL_INTERNAL_ERROR", f"工具 {tool_name} 执行异常：{exc}")
            state["tool_log"].append(
                {
                    "seq": seq,
                    "tool": tool_name,
                    "args": args,
                    "ok": False,
                    "error": wrapped.to_dict(),
                    "duration_ms": round((time.perf_counter() - start) * 1000, 3),
                }
            )
            raise wrapped from exc

        state["tool_log"].append(
            {
                "seq": seq,
                "tool": tool_name,
                "args": args,
                "ok": True,
                "result": _sanitize(result),
                "duration_ms": round((time.perf_counter() - start) * 1000, 3),
            }
        )
        return result

    def run(self, item_id: str, student_answer: str, reasoning: str = "") -> dict:
        task_id = new_task_id()
        state: dict = {
            "task_id": task_id,
            "created_at": utc_now(),
            "stage": "received",
            "status": "running",
            "planner": {"mode": self.planner.mode, "llm": self.llm, "plan": self.planner.build_plan()},
            "input": {"item_id": item_id, "student_answer": student_answer, "reasoning": reasoning},
            "evidence": None,
            "grading": None,
            "misconception": None,
            "knowledge": None,
            "feedback": None,
            "verification": None,
            "teacher_review": {"status": "pending", "reviewer": None, "comment": ""},
            "tool_log": [],
            "errors": [],
        }

        try:
            try:
                item = get_item(item_id)
            except KeyError as exc:
                raise ToolError("UNKNOWN_ITEM", f"题目 {item_id!r} 不在内置题库中。") from exc

            state["evidence"] = self._call(
                state, "record_evidence", tools.record_evidence, item_id=item_id, student_answer=student_answer, reasoning=reasoning
            )
            state["stage"] = "evidence_recorded"

            state["grading"] = self._call(
                state, "grade_answer", tools.grade_answer, student_answer=student_answer, expected_answer=item["expected_answer"]
            )
            state["stage"] = "graded"

            state["misconception"] = self._call(
                state,
                "analyze_misconception",
                tools.analyze_misconception,
                student_answer=student_answer,
                reasoning=reasoning,
                expected_answer=item["expected_answer"],
            )
            state["stage"] = "misconception_analyzed"

            query = self.planner.retrieval_query(item, state["grading"], state["misconception"])
            state["knowledge"] = self._call(
                state, "retrieve_knowledge", tools.retrieve_knowledge, query=query, top_k=2, kb_path=str(self.kb_path)
            )
            state["stage"] = "knowledge_retrieved"

            state["feedback"] = self._call(
                state,
                "generate_feedback",
                tools.generate_feedback,
                grading=state["grading"],
                misconception=state["misconception"],
                knowledge=(state["knowledge"] or {}).get("items", []),
                expected_answer=item["expected_answer"],
            )
            state["stage"] = "feedback_generated"

            verification = verify_state(state)
            state["verification"] = verification
            state["tool_log"].append(
                {
                    "seq": len(state["tool_log"]) + 1,
                    "tool": "verify_result",
                    "args": {},
                    "ok": True,
                    "result": verification,
                    "duration_ms": 0.0,
                }
            )

            if verification["passed"]:
                state["stage"] = "awaiting_teacher_review"
                state["status"] = "completed"
            else:
                state["stage"] = "verification_failed"
                state["status"] = "needs_review"
        except ToolError as exc:
            state["status"] = "error"
            state["stage"] = "error"
            state["errors"].append(exc.to_dict())
            state["verification"] = {
                "passed": False,
                "checks": [],
                "note": "流程提前终止：工具失败时不会生成虚假的最终反馈。",
            }
        finally:
            state["completed_at"] = utc_now() if state["status"] in {"completed", "needs_review", "error"} else None
            save_state(task_id, state, self.task_dir)

        return state
