"""可选的 OpenAI 兼容模型适配器。

默认环境不配置任何密钥，此时状态明确返回 configured=False，
Agent 使用确定性规则规划器运行；不会伪造“模型已执行”的记录。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


def llm_status() -> dict[str, Any]:
    base_url = os.environ.get("LLM_BASE_URL", "").strip()
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()
    configured = bool(base_url and api_key and model)
    return {
        "configured": configured,
        "base_url": base_url or None,
        "model": model or None,
        "mode": "openai-compatible" if configured else "rule-based-fallback",
        "note": (
            "已配置兼容接口；当前实现仍以确定性工具链为准。"
            if configured
            else "未配置 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL，使用确定性规则规划器回退。"
        ),
    }


def chat(messages: list[dict], *, timeout: int = 20, max_tokens: int = 400) -> str:
    """向 OpenAI 兼容 /chat/completions 端点发起一次真实请求。

    未配置时抛出 RuntimeError，调用方必须回退或显式报错，
    不能把回退结果写成“模型已返回”。
    """

    status = llm_status()
    if not status["configured"]:
        raise RuntimeError(status["note"])
    url = status["base_url"].rstrip("/") + "/chat/completions"
    body = json.dumps({"model": status["model"], "messages": messages, "max_tokens": max_tokens, "temperature": 0}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.environ.get('LLM_API_KEY', '')}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"模型服务不可用：{exc}") from exc
    try:
        return payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("模型返回格式不符合 OpenAI 兼容规范。") from exc
