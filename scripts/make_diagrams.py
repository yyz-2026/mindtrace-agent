"""生成课程设计报告所需的架构图与工作流图（Pillow 绘制，无外部素材）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
OUT.mkdir(exist_ok=True)

FONT = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def font(size: int, bold: bool = False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


BG = (247, 250, 247)
INK = (20, 40, 28)
MUTED = (92, 111, 99)
GREEN = (20, 108, 67)
GREEN_LIGHT = (232, 245, 236)
AMBER = (161, 92, 0)
AMBER_LIGHT = (255, 244, 224)
WHITE = (255, 255, 255)
LINE = (201, 230, 211)


def rounded(draw, box, fill, outline, width=2, radius=18):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def center_text(draw, box, text, fnt, fill=INK, spacing=6):
    x0, y0, x1, y1 = box
    lines = text.split("\n")
    heights = [draw.textbbox((0, 0), line, font=fnt)[3] for line in lines]
    total = sum(heights) + spacing * (len(lines) - 1)
    y = y0 + (y1 - y0 - total) / 2
    for line, h in zip(lines, heights):
        w = draw.textlength(line, font=fnt)
        draw.text((x0 + (x1 - x0 - w) / 2, y), line, font=fnt, fill=fill)
        y += h + spacing


def arrow(draw, start, end, color=GREEN, width=4, head=14):
    import math

    x1, y1 = start
    x2, y2 = end
    draw.line((x1, y1, x2, y2), fill=color, width=width)
    ang = math.atan2(y2 - y1, x2 - x1)
    left = (x2 - head * math.cos(ang - math.pi / 7), y2 - head * math.sin(ang - math.pi / 7))
    right = (x2 - head * math.cos(ang + math.pi / 7), y2 - head * math.sin(ang + math.pi / 7))
    draw.polygon([(x2, y2), left, right], fill=color)


def architecture():
    W, H = 1300, 760
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((60, 36), "MindTrace-Agent 系统总体架构", font=font(34, True), fill=INK)
    d.text((60, 86), "用户输入 → Agent 控制 / LLM 适配 → 真实工具与知识 → 结果验证 → 用户反馈", font=font(18), fill=MUTED)

    # user + front-end
    b_user = (430, 140, 870, 210)
    rounded(d, b_user, WHITE, LINE)
    center_text(d, b_user, "用户 / 前端 web/index.html（作答提交、结果展示）", font(18))
    # API
    b_api = (380, 250, 920, 320)
    rounded(d, b_api, WHITE, LINE)
    center_text(d, b_api, "HTTP API · app.py\n/api/analyze · /api/health · /api/tasks/{id}", font(18))
    # control
    b_ctrl = (380, 360, 920, 440)
    rounded(d, b_ctrl, GREEN_LIGHT, GREEN)
    center_text(d, b_ctrl, "Agent 控制层 · RulePlanner\n（可选 LLM 适配器，未配置时确定性回退）", font(18, True))
    # tools row
    tools = [
        ("record_evidence\n证据记录", 70),
        ("grade_answer\n确定性评分", 310),
        ("analyze_misconception\n规则错因推断", 550),
        ("retrieve_knowledge\n知识检索", 790),
        ("generate_feedback\n反馈模板", 1030),
    ]
    tool_boxes = []
    for label, x in tools:
        box = (x, 500, x + 200, 590)
        rounded(d, box, WHITE, LINE)
        center_text(d, box, label, font(15))
        tool_boxes.append((box, label))
    # verification / state / review
    b_ver = (150, 640, 450, 710)
    rounded(d, b_ver, AMBER_LIGHT, (241, 217, 174))
    center_text(d, b_ver, "验证层 verify_state\n证据 · 引用 · 复核标记", font(16))
    b_state = (520, 640, 820, 710)
    rounded(d, b_state, WHITE, LINE)
    center_text(d, b_state, "状态存储 data/tasks/*.json\n任务编号 · 阶段 · 工具日志", font(16))
    b_review = (880, 640, 1180, 710)
    rounded(d, b_review, GREEN_LIGHT, LINE)
    center_text(d, b_review, "教师复核\nteacher_review.status = pending", font(16))

    # knowledge
    b_kb = (1010, 130, 1240, 230)
    rounded(d, b_kb, WHITE, LINE)
    center_text(d, b_kb, "知识卡 base.json\n4 张知识卡 · 带 source", font(15))

    arrow(d, (650, 210), (650, 250))
    arrow(d, (650, 320), (650, 360))
    # control -> tools (vertical bus)
    d.line((650, 440, 650, 465), fill=GREEN, width=4)
    d.line((170, 465, 1130, 465), fill=GREEN, width=4)
    for box, _ in tool_boxes:
        cx = (box[0] + box[2]) // 2
        arrow(d, (cx, 465), (cx, 500), width=3, head=10)
    # tools -> verification bus
    d.line((170, 590, 170, 615), fill=GREEN, width=4)
    d.line((170, 615, 1130, 615), fill=GREEN, width=4)
    arrow(d, (300, 615), (300, 640), width=3, head=10)
    arrow(d, (670, 615), (670, 640), width=3, head=10)
    arrow(d, (1030, 615), (1030, 640), width=3, head=10)
    # retrieve <-> knowledge
    arrow(d, (1130, 545), (1200, 230), color=GREEN, width=2, head=8)

    d.text((60, 726), "说明：确定性计算交给真实工具；任何错误诊断都标注“规则推断”并进入教师复核。", font=font(14), fill=MUTED)
    img.save(OUT / "architecture.png")


def workflow():
    W, H = 1300, 720
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((60, 36), "MindTrace-Agent 任务执行工作流", font=font(34, True), fill=INK)
    d.text((60, 86), "输入 → 规划 → 调用工具 → 观察结果 → 验证 → 继续或退出", font=font(18), fill=MUTED)

    steps = [
        ("1 输入校验\nitem_id / answer / reasoning", 60, 170),
        ("2 记录证据\nrecord_evidence", 330, 170),
        ("3 确定性评分\ngrade_answer", 600, 170),
        ("4 错因推断\nanalyze_misconception", 870, 170),
        ("5 知识检索\nretrieve_knowledge", 600, 340),
        ("6 反馈生成\ngenerate_feedback", 330, 340),
        ("7 规则验证\nverify_state", 60, 340),
        ("8 保存状态\n待教师复核", 60, 510),
    ]
    boxes = []
    for label, x, y in steps:
        box = (x, y, x + 230, y + 96)
        rounded(d, box, WHITE, LINE)
        center_text(d, box, label, font(15))
        boxes.append((box, label))

    # row 1 arrows right
    for i in range(3):
        arrow(d, (boxes[i][0][2], boxes[i][0][1] + 48), (boxes[i + 1][0][0], boxes[i + 1][0][1] + 48))
    # 4 -> 5 (down then left)
    d.line((985, 266, 985, 300), fill=GREEN, width=4)
    d.line((985, 300, 715, 300), fill=GREEN, width=4)
    arrow(d, (715, 300), (715, 340), head=10)
    # 5 -> 6 left
    arrow(d, (600, 388), (560, 388))
    # 6 -> 7 left
    arrow(d, (330, 388), (290, 388))
    # 7 -> 8 down
    arrow(d, (175, 436), (175, 510))
    # failure branch
    fail = (990, 470, 1280, 590)
    rounded(d, fail, AMBER_LIGHT, (241, 217, 174))
    center_text(d, fail, "工具异常 / 输入为空\n记录结构化错误，停止\n不生成虚假最终反馈", font(15))
    d.line((1100, 198, 1210, 198), fill=AMBER, width=3)
    d.line((1210, 198, 1210, 440), fill=AMBER, width=3)
    arrow(d, (1210, 440), (1210, 470), color=AMBER, head=10)
    d.text((1110, 208), "失败分支", font=font(14), fill=AMBER)

    d.text((60, 650), "知识卡检索在 retrieve_knowledge 内完成（见架构图）；验证通过后才进入 awaiting_teacher_review，教师复核状态保存在任务 JSON 中。", font=font(14), fill=MUTED)
    img.save(OUT / "workflow.png")


def dataflow():
    W, H = 1300, 820
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((60, 36), "MindTrace-Agent 模块结构与关键数据流", font=font(34, True), fill=INK)
    d.text((60, 86), "正常请求：POST → 工具链 → 验证 → 任务 JSON；异常请求：ToolError → status=error，不生成反馈", font=font(18), fill=MUTED)

    # top row
    a = (60, 150, 330, 240)
    b = (390, 150, 650, 240)
    c = (710, 140, 1240, 260)
    rounded(d, a, WHITE, LINE)
    center_text(d, a, "前端 web/index.html\n提交作答 · 渲染结果", font(16))
    rounded(d, b, WHITE, LINE)
    center_text(d, b, "HTTP API app.py\n/api/analyze · /api/health\n/api/tasks/{task_id}", font(15))
    rounded(d, c, GREEN_LIGHT, GREEN)
    center_text(d, c, "Agent 控制层 MindTraceAgent.run\nagent/pipeline.py · agent/planner.py\n规划工具 · 记录日志 · 异常处理", font(16, True))
    arrow(d, (330, 195), (390, 195))
    arrow(d, (650, 195), (710, 195))

    # response box
    resp = (60, 360, 330, 560)
    rounded(d, resp, WHITE, LINE)
    center_text(d, resp, "HTTP 响应（JSON）\n\n正常 200：task_id、证据、评分、\n错因、知识引用、验证、工具日志\n\n异常 400：error 代码（如\nEMPTY_ANSWER / KB_MISSING）\nfeedback = None", font(13))
    d.line((650, 210, 360, 210), fill=GREEN, width=4)
    d.line((360, 210, 360, 460), fill=GREEN, width=4)
    arrow(d, (360, 460), (330, 460), head=10)

    # tools / knowledge / verifier / state
    tools = (710, 300, 1240, 400)
    kb = (710, 440, 1240, 530)
    ver = (390, 300, 650, 400)
    state = (390, 460, 650, 560)
    rounded(d, tools, WHITE, LINE)
    center_text(d, tools, "真实工具层 agent/tools.py\nrecord_evidence · grade_answer · analyze_misconception\nretrieve_knowledge · generate_feedback", font(14))
    rounded(d, kb, GREEN_LIGHT, LINE)
    center_text(d, kb, "知识库 agent/knowledge/base.json\n4 张知识卡（id / title / content / source / tags）", font(14))
    rounded(d, ver, AMBER_LIGHT, (241, 217, 174))
    center_text(d, ver, "验证层 agent/verifier.py\nverify_state：证据、引用、复核、日志 6 项规则", font(13))
    rounded(d, state, WHITE, LINE)
    center_text(d, state, "状态与日志 data/tasks/<task_id>.json\nlogs/agent.log · 教师复核 pending", font(14))
    # control -> tools
    arrow(d, (900, 260), (900, 300))
    # control -> verifier (orthogonal)
    d.line((900, 260, 900, 280), fill=GREEN, width=4)
    d.line((900, 280, 520, 280), fill=GREEN, width=4)
    arrow(d, (520, 280), (520, 300), head=10)
    # control -> state (left route)
    d.line((710, 200, 360, 200), fill=GREEN, width=3)
    d.line((360, 200, 360, 510), fill=GREEN, width=3)
    arrow(d, (360, 510), (390, 510), head=10)
    # tools <-> knowledge
    arrow(d, (900, 400), (900, 440), width=3, head=10)
    arrow(d, (1050, 440), (1050, 400), width=3, head=10)
    d.text((910, 408), "检索/返回", font=font(12), fill=MUTED)
    # verifier -> state
    arrow(d, (520, 400), (520, 460), width=3, head=10)

    d.text((60, 760), "说明：正常请求必须经过工具调用、知识引用与规则验证；任何工具失败都会记录结构化错误并停止，不会伪造最终反馈。", font=font(14), fill=MUTED)
    img.save(OUT / "dataflow.png")


if __name__ == "__main__":
    architecture()
    workflow()
    dataflow()
    print("saved", OUT / "architecture.png", OUT / "workflow.png", OUT / "dataflow.png")
