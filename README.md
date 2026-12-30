# MindTrace-Agent

> 学习证据可追溯的教育智能体 —— 人工智能课程设计（2026—2027 学年第 1 学期）

本项目面向“初中数学·一元一次方程”教学场景：教师需要知道学生**为什么**没有理解，而不仅仅是一个分数。MindTrace-Agent 把学生作答变成一条可核验的证据链：**真实工具记录证据 → 确定性评分 → 规则错因推断 → 本地知识检索 → 可追溯反馈 → 规则验证 → 教师复核**。

当前交付版本是**零第三方依赖的确定性基线**：所有工具均在本机真实执行，输出中明确标注“规则推断”和“待教师复核”；未配置大模型密钥时不会伪造任何 LLM 调用。`agent/llm.py` 预留了 OpenAI 兼容接口，可通过环境变量启用。

![Demo 运行截图](docs/demo.png)

## 交付物

- 课程设计报告：完整版通过课程平台提交；公开仓库中为封面已脱敏版本 `docs/人工智能课程设计报告_MindTrace-Agent.docx`（按学校模板填写，含架构图、数据流图、工作流图、测试表与交付清单）。
- 网页 Demo：`python app.py` 后访问 `http://127.0.0.1:8765/`；运行截图 `docs/demo.png`。
- 自动化测试：`python -m unittest discover -s tests -v`（10 项全部通过）。
- 任务日志样本：`docs/tool_log.json`、`data/tasks/<task_id>.json`；开发迭代说明见 `docs/improvement_before_after.md`。

## 1. 问题定义

- **目标用户**：初中数学教师与课后辅导场景。
- **使用情境**：学生提交一道一元一次方程的最终答案和解题过程，教师需要快速定位可能的错因，并决定是否介入。
- **当前痛点**：只看分数无法区分“移项不变号”“系数没有化为 1”等不同错误；纯聊天模型给出的解释缺少可核验的计算过程。
- **Agent 承担的任务**：对一次作答执行工具链，输出证据编号、评分、错因推断（带依据）、知识卡来源、反馈、验证结果与任务日志。

## 2. 系统结构

```text
用户/前端
   │  POST /api/analyze
   ▼
Agent 控制层（规则规划器 RulePlanner；可选 LLM 适配器）
   │  顺序选择并调用真实工具
   ▼
工具层
   ├─ record_evidence        校验并记录作答证据
   ├─ grade_answer           解析并比对标准答案
   ├─ analyze_misconception  规则错因推断（标注待复核）
   ├─ retrieve_knowledge    本地知识卡检索（带来源）
   └─ generate_feedback      规则模板反馈（引用知识卡）
   ▼
验证层 verify_state         检查证据/引用/复核标记/工具日志
   ▼
状态存储 data/tasks/*.json  任务级可追溯日志（教师复核状态：pending）
```

- 正常请求：`POST /api/analyze` → 记录证据 → 评分 → 错因推断 → 检索知识 → 生成反馈 → 验证 → 保存 JSON → 返回。
- 异常请求：工具执行失败（如知识库缺失、答案为空）→ 记录结构化错误 → **不生成最终反馈** → 任务状态 `error`，前端显示错误代码与日志。
- 模型边界：模型只允许提出工具调用建议；确定性评分、检索和验证由 Python 代码执行，日志可复核。

## 3. 快速开始

环境：Python 3.10+（本项目在 Python 3.12 验证），**不需要安装任何第三方包**。

```bash
# 1) 运行自动化测试
python -m unittest discover -s tests -v

# 2) 命令行运行一次（错误答案示例）
python run_demo.py

# 3) 启动网页 Demo
python app.py
# 浏览器打开 http://127.0.0.1:8765/
```

可选环境变量（用于接入 OpenAI 兼容模型端点；未设置即使用确定性规则规划器回退，**不会**发起模型请求）：

```bash
LLM_BASE_URL=https://api.example.com/v1
LLM_API_KEY=...        # 不要写入仓库或报告
LLM_MODEL=...
```

健康检查：`GET /api/health` 会返回当前规划器模式和 LLM 配置状态（不返回密钥）。

## 4. 目录结构

```text
.
├─ app.py                      标准库 HTTP 演示服务
├─ run_demo.py                 命令行 Demo
├─ agent/
│  ├─ pipeline.py              Agent 运行管线与工具日志
│  ├─ planner.py               规则规划器（工具选择与检索查询）
│  ├─ tools.py                 5 个真实工具 + 工具 Schema
│  ├─ verifier.py              证据链与复核规则验证
│  ├─ llm.py                   OpenAI 兼容适配器（可选，默认回退）
│  ├─ state.py                 任务状态持久化
│  ├─ items.py                 内置题目与标准答案
│  └─ knowledge/base.json      4 张可追溯知识卡
├─ web/index.html              演示前端（无外部 CDN）
├─ tests/test_agent.py         unittest 自动化测试
├─ docs/                       架构图、工作流图、截图、测试输出、权属清单
├─ data/tasks/                 运行时生成的任务 JSON（每次运行独立文件）
└─ logs/                       服务访问日志
```

## 5. 工具与 Schema

`agent/tools.py` 的 `TOOL_SPECS` 描述了每个工具的参数与返回结构，可被模型或前端直接读取。所有工具都是确定性 Python 函数：

| 工具 | 作用 | 失败行为 |
|---|---|---|
| `record_evidence` | 校验题目与答案，记录证据 | 空答案 `EMPTY_ANSWER`；未知题目 `UNKNOWN_ITEM` |
| `grade_answer` | 解析 `x=...` 并比对标准答案 | 无法解析 `UNPARSEABLE_VALUE` |
| `analyze_misconception` | 基于规则推断错因（如移项不变号） | 不产生虚假结论；无法识别时返回“未识别的错因（规则推断）” |
| `retrieve_knowledge` | 本地知识卡检索，返回来源 | 知识库缺失 `KB_MISSING`；空查询 `EMPTY_QUERY` |
| `generate_feedback` | 组合评分、错因、知识卡生成反馈 | 无知识引用时 `NO_KNOWLEDGE` |

## 6. 知识来源与更新

`agent/knowledge/base.json` 包含 4 张知识卡（移项要变号、系数化为 1、等式的性质、常见错误），内容依据人教版初中数学七年级上册“一元一次方程”知识框架由项目作者整理，`source` 字段标注来源。更新方式是直接修改 JSON 并提交 Git；检索结果会返回知识卡 `id` 与 `source`，前端与报告均据此引用。

## 7. 安全与边界

- 不保存任何密码、Token、私钥；本项目不需要 GitHub 凭据即可运行。
- 工具参数做类型与非空校验；任务日志只记录本次作答内容与工具结果。
- 错因诊断明确标注 `confidence: rule` 与 `needs_teacher_review: true`，不作为最终教学结论。
- 未配置模型密钥时 `llm_status()` 返回 `rule-based-fallback`，不会将回退结果写成模型输出。
- 所有结果均可在 `data/tasks/<task_id>.json` 中复核。

## 8. 版本与测试

- 基线版本：`main` 分支首个提交（完整可运行的确定性基线）。
- 改进提交：`feature/evidence-validation` 分支（见 PR）——增加作答/过程长度上限校验与回归测试，防止超长输入进入证据链。
- 测试：`python -m unittest discover -s tests -v`，10 项测试全部通过（输出见 `docs/test_output.txt`）。
- 改进前后对比：见 `docs/improvement_before_after.md`。
- PR 与提交记录：见 GitHub 仓库的 Pull Requests 与 Commits 页面。

## 9. 权属

所有代码、文档与示意图均为本项目原创；知识卡内容为对教材知识点的重新表述。详见 `docs/ownership.md`。

本项目仅用于课程学习与教学演示，不对学习结果作未经教师确认的自动化判断。
