"""命令行 Demo：不启动网页，直接运行一次 Agent 任务。

示例：
    python run_demo.py
    python run_demo.py --answer x=2 --reasoning "2x = 7 - 3 = 4，x = 2"
"""

from __future__ import annotations

import argparse
import json

from agent import MindTraceAgent


def main() -> None:
    parser = argparse.ArgumentParser(description="MindTrace-Agent 命令行演示")
    parser.add_argument("--item", default="eq-2x-plus-3")
    parser.add_argument("--answer", default="x=5")
    parser.add_argument("--reasoning", default="2x = 7 + 3 = 10，两边同除以 2，得 x = 5")
    args = parser.parse_args()

    agent = MindTraceAgent()
    state = agent.run(item_id=args.item, student_answer=args.answer, reasoning=args.reasoning)
    print(json.dumps(state, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
