"""MindTrace-Agent 本地演示服务（仅使用 Python 标准库）。

启动：
    python app.py
然后访问 http://127.0.0.1:8765/
"""

from __future__ import annotations

import json
import logging
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from agent import MindTraceAgent
from agent import tools
from agent.items import ITEMS
from agent.llm import llm_status
from agent.state import load_state

PROJECT_ROOT = Path(__file__).resolve().parent
WEB_INDEX = PROJECT_ROOT / "web" / "index.html"
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "agent.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("mindtrace")

AGENT = MindTraceAgent()
VERSION = "1.0.0"


class Handler(BaseHTTPRequestHandler):
    server_version = "MindTraceAgent/1.0"

    def log_message(self, fmt, *args):  # noqa: A003 - 标准库签名
        logger.info("http %s", fmt % args)

    # ---------- helpers ----------
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 1_000_000:
            raise ValueError("请求体为空或过大。")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("请求体不是合法 JSON。") from exc
        if not isinstance(data, dict):
            raise ValueError("请求体必须是 JSON 对象。")
        return data

    # ---------- GET ----------
    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/" or path == "/index.html":
            try:
                body = WEB_INDEX.read_bytes()
            except OSError:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "界面文件 web/index.html 不存在。"})
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "version": VERSION,
                    "planner": AGENT.planner.mode,
                    "llm": llm_status(),
                },
            )
            return

        if path == "/api/items":
            self._send_json(
                HTTPStatus.OK,
                {
                    "items": [
                        {"id": i["id"], "title": i["title"], "subject": i["subject"]} for i in ITEMS.values()
                    ]
                },
            )
            return

        if path == "/api/knowledge":
            try:
                data = json.loads(tools.DEFAULT_KB_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "知识库不可用。"})
                return
            self._send_json(HTTPStatus.OK, data)
            return

        if path.startswith("/api/tasks/"):
            task_id = unquote(path[len("/api/tasks/") :])
            if not task_id or "/" in task_id or "\\" in task_id or ".." in task_id:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "非法的任务编号。"})
                return
            try:
                state = load_state(task_id, AGENT.task_dir)
            except FileNotFoundError:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "任务不存在。"})
                return
            self._send_json(HTTPStatus.OK, state)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "未找到该资源。"})

    # ---------- POST ----------
    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        if path != "/api/analyze":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "未找到该资源。"})
            return
        try:
            data = self._read_json()
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        item_id = data.get("item_id")
        student_answer = data.get("student_answer")
        reasoning = data.get("reasoning", "")
        if not isinstance(item_id, str) or not isinstance(student_answer, str):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "item_id 与 student_answer 必须是字符串。"})
            return
        if not isinstance(reasoning, str):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "reasoning 必须是字符串。"})
            return

        try:
            state = AGENT.run(item_id=item_id, student_answer=student_answer, reasoning=reasoning)
        except Exception as exc:  # pragma: no cover - 防御性兜底
            logger.exception("unhandled error")
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"服务内部错误：{exc}"})
            return

        status = HTTPStatus.OK if state.get("status") in {"completed", "needs_review"} else HTTPStatus.BAD_REQUEST
        self._send_json(status, state)


def create_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    server = create_server(host, port)
    print(f"MindTrace-Agent {VERSION} 已启动：http://{host}:{port}/")
    print(f"规划器模式：{AGENT.planner.mode}；LLM：{llm_status()['note']}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
