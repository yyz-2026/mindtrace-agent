"""任务状态与 JSON 持久化（可追溯的任务日志）。"""

from __future__ import annotations

import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TASK_DIR = PROJECT_ROOT / "data" / "tasks"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def new_task_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"task_{stamp}_{secrets.token_hex(3)}"


def ensure_task_dir(task_dir: Path | str) -> Path:
    p = Path(task_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_state(task_id: str, state: dict, task_dir: Path | str = DEFAULT_TASK_DIR) -> Path:
    p = ensure_task_dir(task_dir)
    state["updated_at"] = utc_now()
    target = p / f"{task_id}.json"
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, target)
    return target


def load_state(task_id: str, task_dir: Path | str = DEFAULT_TASK_DIR) -> dict:
    p = Path(task_dir) / f"{task_id}.json"
    if not p.is_file():
        raise FileNotFoundError(task_id)
    return json.loads(p.read_text(encoding="utf-8"))
