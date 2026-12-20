"""AI 助手模型调用：Ollama / OpenAI 兼容，支持本地工具调用（tool_calls）。

- `chat_with_tools` 先带 tools 请求一次；模型要求调用工具时执行本地 SQL，
  把结果作为 tool 消息回传，最多 2 次请求（1 次工具 + 1 次最终回答）。
- 服务端明确拒绝 tools（4xx）或返回异常结构时返回 `retry_plain=True`，
  由上层退回普通（无工具）回复；网络 / 5xx 失败不再重试，直接走内置兜底。
- 测试通过 `TRANSPORT` 注入 `httpx.MockTransport`，注入后不再受 pytest 网络保护影响，
  因此工具调用与二次请求可以在完全离线的情况下被真实覆盖。
"""

from __future__ import annotations

import os

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.assistant_tools import TOOL_SCHEMAS, execute_tool
from app.shared.log import logger

DEFAULT_TIMEOUT = 30.0
MAX_TOOL_REQUESTS = 2
OPENAI_PROVIDERS = frozenset({"openai", "openai-compatible", "lmstudio", "llamacpp"})
# 这些 4xx 代表服务端不认识 tools/请求体，值得退回普通回复再试一次
RETRY_PLAIN_STATUS = frozenset({400, 404, 405, 422})

# 测试注入点：非 None 时所有请求走该 transport（如 httpx.MockTransport）。
TRANSPORT: httpx.AsyncBaseTransport | None = None


def _testing() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def _provider(config: dict[str, str]) -> str:
    return (config.get("provider") or "ollama").strip().lower()


def _is_openai(config: dict[str, str]) -> bool:
    return _provider(config) in OPENAI_PROVIDERS


def _endpoint(config: dict[str, str]) -> str | None:
    base = (config.get("base_url") or "").strip().rstrip("/")
    if not base or not (config.get("model") or "").strip():
        return None
    if _is_openai(config):
        return base if base.endswith("/chat/completions") else f"{base}/chat/completions"
    return f"{base}/api/chat"


def _headers(config: dict[str, str]) -> dict[str, str]:
    api_key = (config.get("api_key") or "").strip()
    return {"Authorization": f"Bearer {api_key}"} if api_key else {}


async def _post(config: dict[str, str], payload: dict) -> tuple[dict | None, bool]:
    """发一次模型请求，返回 (JSON 响应, 是否值得退回普通回复)。"""
    endpoint = _endpoint(config)
    if endpoint is None:
        return None, True
    if TRANSPORT is None and _testing():
        return None, True
    try:
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, transport=TRANSPORT) as client:
            response = await client.post(endpoint, json=payload, headers=_headers(config))
    except Exception as exc:  # noqa: BLE001 - 模型不可用是降级，不是错误
        logger.info("AI 助手模型不可用，使用内置说明: %s", type(exc).__name__)
        return None, False
    if response.status_code >= 400:
        logger.info("AI 助手模型返回 %s，退回普通回复", response.status_code)
        return None, response.status_code in RETRY_PLAIN_STATUS
    try:
        data = response.json()
    except ValueError:
        return None, True
    return (data if isinstance(data, dict) else None), True


def _clean(content: object) -> str | None:
    return content.strip() if isinstance(content, str) and content.strip() else None


def _openai_message(data: dict) -> dict | None:
    try:
        message = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return None
    return message if isinstance(message, dict) else None


def _call_parts(call: object) -> tuple[str, object, str]:
    """从一次 tool_call 里取出 (工具名, 参数, tool_call_id)。"""
    if not isinstance(call, dict):
        return "", {}, ""
    function = call.get("function")
    function = function if isinstance(function, dict) else {}
    return str(function.get("name") or ""), function.get("arguments"), str(call.get("id") or "")


async def plain_chat(config: dict[str, str], messages: list[dict[str, str]]) -> str | None:
    """普通聊天（不带 tools），工具调用失败时作为退路，也保留给既有测试 patch。"""
    payload: dict = {"model": config.get("model") or "", "messages": list(messages)}
    if _is_openai(config):
        payload["temperature"] = 0.2
    else:
        payload["stream"] = False
    data, _retry = await _post(config, payload)
    if data is None:
        return None
    if _is_openai(config):
        message = _openai_message(data)
        return _clean(message.get("content")) if message else None
    message = data.get("message")
    return _clean(message.get("content")) if isinstance(message, dict) else None


async def _openai_chat(
    session: AsyncSession, config: dict[str, str], messages: list[dict[str, str]]
) -> tuple[str | None, bool]:
    payload = {
        "model": config.get("model") or "",
        "messages": list(messages),
        "temperature": 0.2,
        "tools": TOOL_SCHEMAS,
    }
    requests = 0
    for _ in range(MAX_TOOL_REQUESTS):
        data, retry_plain = await _post(config, payload)
        requests += 1
        if data is None:
            # 只有第一次请求就失败（如服务端不支持 tools）才值得退回普通回复；
            # 2 轮用尽后不再发起第 3 次请求。
            return None, retry_plain and requests == 1
        message = _openai_message(data)
        if message is None:
            return None, requests == 1
        content = _clean(message.get("content"))
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            return content, retry_plain and requests == 1
        if not isinstance(tool_calls, list):
            return None, requests == 1
        payload["messages"] = [
            *payload["messages"],
            {"role": "assistant", "content": content or "", "tool_calls": tool_calls},
        ]
        for call in tool_calls:
            name, arguments, call_id = _call_parts(call)
            result = await execute_tool(session, name, arguments)
            payload["messages"].append(
                {"role": "tool", "tool_call_id": call_id, "content": result}
            )
    return None, False


async def _ollama_chat(
    session: AsyncSession, config: dict[str, str], messages: list[dict[str, str]]
) -> tuple[str | None, bool]:
    payload = {
        "model": config.get("model") or "",
        "messages": list(messages),
        "stream": False,
        "tools": TOOL_SCHEMAS,
    }
    requests = 0
    for _ in range(MAX_TOOL_REQUESTS):
        data, retry_plain = await _post(config, payload)
        requests += 1
        if data is None:
            return None, retry_plain and requests == 1
        message = data.get("message")
        if not isinstance(message, dict):
            return None, requests == 1
        content = _clean(message.get("content"))
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            return content, retry_plain and requests == 1
        if not isinstance(tool_calls, list):
            return None, requests == 1
        payload["messages"] = [*payload["messages"], message]
        for call in tool_calls:
            name, arguments, _call_id = _call_parts(call)
            result = await execute_tool(session, name, arguments)
            tool_message: dict = {"role": "tool", "content": result}
            if name:
                # 新版 Ollama 用 tool_name 关联工具结果；旧版会忽略该字段。
                tool_message["tool_name"] = name
            payload["messages"].append(tool_message)
    return None, False


async def chat_with_tools(
    session: AsyncSession, config: dict[str, str], messages: list[dict[str, str]]
) -> tuple[str | None, bool]:
    """带工具调用的回答；返回 (文本, 是否退回普通回复)。"""
    if _is_openai(config):
        return await _openai_chat(session, config, messages)
    return await _ollama_chat(session, config, messages)
