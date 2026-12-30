"""内置题目与标准答案（用于离线 Demo，不依赖外部数据）。"""

ITEMS: dict[str, dict] = {
    "eq-2x-plus-3": {
        "id": "eq-2x-plus-3",
        "title": "解一元一次方程：2x + 3 = 7",
        "subject": "初中数学 · 一元一次方程",
        "expected_answer": "x=2",
        "expected_value": 2.0,
        "standard_steps": "2x = 7 - 3 = 4，两边同除以 2，得 x = 2。",
        "rubric": "最终答案 x=2；过程应体现移项变号和系数化为 1。",
        "common_errors": ["移项不变号", "忘记两边同除以系数"],
        "hint": "先移项，再系数化为 1。",
    },
    "eq-3x-minus-1": {
        "id": "eq-3x-minus-1",
        "title": "解一元一次方程：3x - 1 = 8",
        "subject": "初中数学 · 一元一次方程",
        "expected_answer": "x=3",
        "expected_value": 3.0,
        "standard_steps": "3x = 8 + 1 = 9，两边同除以 3，得 x = 3。",
        "rubric": "最终答案 x=3；过程应体现移项变号和系数化为 1。",
        "common_errors": ["移项不变号", "忘记两边同除以系数"],
        "hint": "把 -1 移到等号右边要变成 +1。",
    },
}


def get_item(item_id: str) -> dict:
    if item_id not in ITEMS:
        raise KeyError(item_id)
    return ITEMS[item_id]
