"""结果验证层：检查工具结果与解释之间是否有可追溯的证据链。"""

from __future__ import annotations


def verify_state(state: dict) -> dict:
    """对一次 Agent 运行做规则校验，返回逐项检查结果。

    验证只基于真实工具结果；任何缺少证据、缺少知识引用或把推断
    当成结论的输出都会被标记为不通过。
    """

    checks: list[dict] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    evidence = state.get("evidence") or {}
    add(
        "evidence_recorded",
        bool(evidence.get("evidence_id")) and bool(evidence.get("student_answer")),
        "证据已记录并带唯一编号。" if evidence.get("evidence_id") else "缺少证据编号。",
    )

    grading = state.get("grading") or {}
    add(
        "grading_is_boolean",
        isinstance(grading.get("correct"), bool),
        "评分结果来自 grade_answer 工具的布尔输出。" if isinstance(grading.get("correct"), bool) else "评分结果缺失。",
    )

    knowledge = state.get("knowledge") or {}
    items = knowledge.get("items") if isinstance(knowledge, dict) else knowledge
    items = items or []
    knowledge_ok = bool(grading.get("correct")) or (
        len(items) > 0 and all(bool(c.get("source")) for c in items)
    )
    add(
        "knowledge_sources_present",
        knowledge_ok,
        "作答正确，知识引用为增强项。" if grading.get("correct") else "错误作答必须有带来源的知识引用。",
    )

    feedback = state.get("feedback") or {}
    cited = feedback.get("cited_knowledge_ids") or []
    knowledge_ids = {c.get("id") for c in items}
    add(
        "feedback_traceable",
        bool(feedback.get("feedback")) and bool(cited) and set(cited).issubset(knowledge_ids),
        "反馈非空，且引用的知识卡均来自本次检索结果。" if feedback.get("feedback") else "缺少反馈内容。",
    )

    misconception = state.get("misconception") or {}
    teacher_review = state.get("teacher_review") or {}
    add(
        "teacher_review_pending",
        teacher_review.get("status") == "pending" and (grading.get("correct") or misconception.get("needs_teacher_review") is True),
        "错误诊断明确标记为待教师复核，未被包装成最终结论。"
        if teacher_review.get("status") == "pending"
        else "缺少教师复核状态或错误诊断未标记复核。",
    )

    tool_log = state.get("tool_log") or []
    add(
        "all_tool_calls_ok",
        bool(tool_log) and all(bool(entry.get("ok")) for entry in tool_log),
        "所有工具调用均成功并留有日志。" if tool_log else "工具日志为空。",
    )

    passed = all(c["passed"] for c in checks)
    return {"passed": passed, "checks": checks}
