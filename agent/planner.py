"""Agent 控制层的规划器。

当前交付基线采用确定性规则规划器：工具选择由代码规则决定，
每一步都写入日志；可选的 LLM 适配器（agent/llm.py）在未配置
密钥时不会被调用，也不会在输出中伪装为已调用。
"""

from __future__ import annotations


class RulePlanner:
    mode = "rule-based-fallback"

    def build_plan(self) -> list[str]:
        return [
            "record_evidence",
            "grade_answer",
            "analyze_misconception",
            "retrieve_knowledge",
            "generate_feedback",
            "verify_result",
        ]

    def retrieval_query(self, item: dict, grading: dict, misconception: dict) -> str:
        if grading.get("correct"):
            return f"{item.get('title', '')} 等式性质 一元一次方程"
        if misconception.get("misconception_id") == "move-without-sign-change":
            return "移项 变号 一元一次方程"
        return f"{item.get('title', '')} 一元一次方程 常见错误"
