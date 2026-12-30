"""MindTrace-Agent 的真实工具层。

所有工具均为确定性 Python 函数，可单独调用与核验；模型（若接入）
只能提出调用请求，不能代替这些函数产生“已执行”的结果。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import ToolError
from .items import ITEMS, get_item
from .state import PROJECT_ROOT

DEFAULT_KB_PATH = PROJECT_ROOT / "agent" / "knowledge" / "base.json"
MAX_ANSWER_CHARS = 1000
MAX_REASONING_CHARS = 5000

TOOL_SPECS: dict[str, dict] = {
    "record_evidence": {
        "description": "校验并记录学生作答证据（答案与解题过程）。",
        "parameters": {
            "type": "object",
            "properties": {
                "item_id": {"type": "string"},
                "student_answer": {"type": "string"},
                "reasoning": {"type": "string", "default": ""},
            },
            "required": ["item_id", "student_answer"],
        },
        "returns": {"evidence_id": "string", "item_id": "string", "recorded_at": "string"},
    },
    "grade_answer": {
        "description": "解析学生最终答案并与标准答案比对，返回确定性评分。",
        "parameters": {
            "type": "object",
            "properties": {"student_answer": {"type": "string"}, "expected_answer": {"type": "string"}},
            "required": ["student_answer", "expected_answer"],
        },
        "returns": {"correct": "boolean", "student_value": "number", "expected_value": "number"},
    },
    "analyze_misconception": {
        "description": "基于规则对错误作答进行错因推断，并显式标注需教师复核。",
        "parameters": {
            "type": "object",
            "properties": {
                "student_answer": {"type": "string"},
                "reasoning": {"type": "string", "default": ""},
                "expected_answer": {"type": "string"},
            },
            "required": ["student_answer", "expected_answer"],
        },
        "returns": {"misconception_id": "string|null", "label": "string", "confidence": "string", "evidence": "array"},
    },
    "retrieve_knowledge": {
        "description": "从本地知识卡中检索相关条目，返回来源与相关度。",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "top_k": {"type": "integer", "default": 2}},
            "required": ["query"],
        },
        "returns": {"items": "array", "query": "string"},
    },
    "generate_feedback": {
        "description": "依据评分、错因与知识卡生成定制化反馈（规则模板，不伪造模型调用）。",
        "parameters": {
            "type": "object",
            "properties": {
                "grading": {"type": "object"},
                "misconception": {"type": "object"},
                "knowledge": {"type": "array"},
                "expected_answer": {"type": "string"},
            },
            "required": ["grading", "misconception", "knowledge", "expected_answer"],
        },
        "returns": {"feedback": "string", "next_prompt": "string", "cited_knowledge_ids": "array"},
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_value(text: str, *, field: str = "答案") -> float:
    if not isinstance(text, str) or not text.strip():
        raise ToolError("EMPTY_VALUE", f"{field}为空，无法解析。")
    normalized = text.replace("＝", "=").replace("－", "-").replace("＋", "+").strip()
    m = re.search(r"x\s*=\s*(-?\d+(?:\.\d+)?)", normalized, flags=re.I)
    if not m:
        m = re.search(r"(-?\d+(?:\.\d+)?)", normalized)
    if not m:
        raise ToolError("UNPARSEABLE_VALUE", f"无法从“{text[:60]}”中解析出数值。")
    try:
        return float(m.group(1))
    except ValueError as exc:  # pragma: no cover - 正则已保证可转 float
        raise ToolError("UNPARSEABLE_VALUE", f"无法解析数值：{text[:60]}") from exc


def record_evidence(item_id: str, student_answer: str, reasoning: str = "") -> dict:
    """校验并记录学生作答证据。"""

    if not isinstance(item_id, str) or item_id not in ITEMS:
        raise ToolError("UNKNOWN_ITEM", f"题目 {item_id!r} 不在内置题库中。")
    if not isinstance(student_answer, str) or not student_answer.strip():
        raise ToolError("EMPTY_ANSWER", "学生答案不能为空。")
    if len(student_answer.strip()) > MAX_ANSWER_CHARS:
        raise ToolError("ANSWER_TOO_LONG", f"学生答案超过 {MAX_ANSWER_CHARS} 字符上限。")
    if reasoning is not None and not isinstance(reasoning, str):
        raise ToolError("INVALID_REASONING", "解题过程必须是文本。")
    if len((reasoning or "").strip()) > MAX_REASONING_CHARS:
        raise ToolError("REASONING_TOO_LONG", f"解题过程超过 {MAX_REASONING_CHARS} 字符上限。")

    evidence = {
        "evidence_id": f"ev_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        "item_id": item_id,
        "student_answer": student_answer.strip(),
        "reasoning": (reasoning or "").strip(),
        "recorded_at": _now(),
        "source": "student_submission",
    }
    return evidence


def grade_answer(student_answer: str, expected_answer: str) -> dict:
    """解析最终答案并做确定性比对。"""

    student_value = _parse_value(student_answer, field="学生答案")
    expected_value = _parse_value(expected_answer, field="标准答案")
    correct = abs(student_value - expected_value) < 1e-9
    return {
        "correct": bool(correct),
        "student_value": student_value,
        "expected_value": expected_value,
        "normalized_answer": f"x={student_value:g}",
        "expected_answer": expected_answer.strip(),
    }


def analyze_misconception(student_answer: str, reasoning: str, expected_answer: str) -> dict:
    """基于规则推断错因；结果明确标注为推断，不能替代教师判断。"""

    grading = grade_answer(student_answer, expected_answer)
    if grading["correct"]:
        return {
            "misconception_id": None,
            "label": "未发现明显错因",
            "confidence": "none",
            "evidence": ["作答结果与标准答案一致。"],
            "needs_teacher_review": False,
        }

    text = (reasoning or "").replace(" ", "")
    evidence = [f"作答 {grading['normalized_answer']} 与标准答案 {grading['expected_answer']} 不一致。"]
    move_sign = False
    if re.search(r"7\+3|8-1", text):
        move_sign = True
        evidence.append("解题过程中出现疑似移项未变号的算式（如 7+3 或 8-1）。")
    elif abs(grading["student_value"] - (grading["expected_value"] + 3)) < 1e-9:
        move_sign = True
        evidence.append("错误答案恰好等于“常数项未变号”时的结果。")
    elif grading["expected_value"] == 3 and abs(grading["student_value"] - 7 / 3) < 1e-3:
        move_sign = True
        evidence.append("错误答案与“8-1 后再除以 3”一致。")

    if move_sign:
        return {
            "misconception_id": "move-without-sign-change",
            "label": "移项不变号（规则推断）",
            "confidence": "rule",
            "evidence": evidence,
            "needs_teacher_review": True,
        }

    return {
        "misconception_id": "unidentified",
        "label": "未识别的错因（规则推断）",
        "confidence": "rule",
        "evidence": evidence + ["现有规则未匹配到明确错因，需教师进一步判断。"],
        "needs_teacher_review": True,
    }


def _tokenize(text: str) -> set[str]:
    text = (text or "").lower()
    cjk = re.findall(r"[\u4e00-\u9fff]", text)
    grams = {cjk[i] + cjk[i + 1] for i in range(len(cjk) - 1)}
    words = set(re.findall(r"[a-z0-9]+", text))
    return grams | words


def retrieve_knowledge(query: str, top_k: int = 2, kb_path: str | Path | None = None) -> dict:
    """基于字符二元组与词项重叠的本地知识检索。"""

    if not isinstance(query, str) or not query.strip():
        raise ToolError("EMPTY_QUERY", "检索查询不能为空。")
    if not isinstance(top_k, int) or top_k < 1:
        raise ToolError("INVALID_TOP_K", "top_k 必须为正整数。")

    path = Path(kb_path) if kb_path else DEFAULT_KB_PATH
    if not path.is_file():
        raise ToolError("KB_MISSING", f"知识库文件不存在：{path.name}。")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ToolError("KB_INVALID_JSON", "知识库文件不是合法 JSON。") from exc

    cards = data.get("items") or []
    if not cards:
        raise ToolError("KB_EMPTY", "知识库当前没有可用条目。")

    q_tokens = _tokenize(query)
    if not q_tokens:
        raise ToolError("EMPTY_QUERY", "查询中没有可检索的词项。")

    scored = []
    for card in cards:
        doc = " ".join(
            [
                str(card.get("title", "")),
                str(card.get("content", "")),
                " ".join(card.get("tags", []) or []),
            ]
        )
        d_tokens = _tokenize(doc)
        score = len(q_tokens & d_tokens)
        if score > 0:
            scored.append((score, card))
    scored.sort(key=lambda x: (-x[0], str(x[1].get("id"))))

    items = []
    for score, card in scored[:top_k]:
        items.append(
            {
                "id": card.get("id"),
                "title": card.get("title"),
                "content": card.get("content"),
                "source": card.get("source"),
                "tags": card.get("tags", []),
                "score": score,
            }
        )
    return {"query": query, "items": items}


def generate_feedback(grading: dict, misconception: dict, knowledge: list[dict], expected_answer: str) -> dict:
    """使用可审计的规则模板组织反馈。"""

    if not knowledge:
        raise ToolError("NO_KNOWLEDGE", "没有检索到可引用的知识卡，不能生成可追溯反馈。")

    citations = []
    for card in knowledge:
        citations.append(f"《{card.get('title', '未命名知识卡')}》（{card.get('id', 'no-id')}，来源：{card.get('source', '未标注')}）")
    cite_text = "；".join(citations)

    if grading.get("correct"):
        feedback = (
            f"答案 {grading.get('normalized_answer', expected_answer)} 正确。"
            f"相关依据：{cite_text}。继续保持把每一步的依据写清楚。"
        )
        next_prompt = "请尝试下一道同类型题，并写出移项与系数化为 1 的每一步。"
        cited_ids = [c.get("id") for c in knowledge]
    else:
        label = misconception.get("label", "未识别错因")
        feedback = (
            f"你的答案 {grading.get('normalized_answer', '')} 与标准答案 {expected_answer} 不一致；"
            f"当前规则推断的错因是：{label}。相关依据：{cite_text}。"
            "请把解题过程逐步写出，特别检查移项时符号是否改变、方程两边是否同除以系数。"
        )
        next_prompt = "请重新完成本题，并在每一步后面标注依据（移项 / 等式性质 / 系数化为 1）。"
        cited_ids = [c.get("id") for c in knowledge]

    return {
        "feedback": feedback,
        "next_prompt": next_prompt,
        "cited_knowledge_ids": cited_ids,
        "mode": "deterministic-template",
    }
