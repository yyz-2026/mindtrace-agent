# 最小改进前后对比（feature/evidence-validation）

## 问题

基线版本对 `student_answer` 与 `reasoning` 没有长度上限。超长输入会被完整写入证据链，
既占用任务 JSON 空间，也会让后续规则解析与展示变得不可控。

## 改进

在 `agent/tools.py` 的 `record_evidence` 中增加可配置上限：

- `student_answer` 去首尾空白后不超过 1000 字符，否则抛出 `ANSWER_TOO_LONG`；
- `reasoning` 去首尾空白后不超过 5000 字符，否则抛出 `REASONING_TOO_LONG`；
- 失败时流程转入 `error`，不生成最终反馈，并在工具日志中留下结构化错误。

## 实测（同一输入）

输入答案：`x=2（` + `补充说明` × 1200 + `）`（长度 4805 字符），过程为正确推导。

| 版本 | 状态 | 证据长度 / 错误 | 反馈 |
|---|---|---|---|
| 基线（main 首个提交） | `completed` | 证据长度 4805，无错误 | 正常生成 |
| 改进（feature/evidence-validation） | `error` | `ANSWER_TOO_LONG` | `None`（不造假） |

过程长度 6000 字符时，改进版本返回 `REASONING_TOO_LONG`。

## 回归

`python -m unittest discover -s tests -v`：**10 项测试全部通过**。原有 8 项测试未改动并继续通过，
新增 2 项超长输入测试（见 `tests/test_agent.py`、`docs/test_output.txt`）。
