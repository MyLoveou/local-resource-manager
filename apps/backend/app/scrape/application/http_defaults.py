"""刮削渠道的统一 HTTP 超时默认值。

审查 F6：各渠道过去把 `timeout=20.0` 直接写进 `httpx.AsyncClient(...)`，只有总时长、
没有连接阶段上限，且值散落在 8 个文件里无法统一调整。这里收口成一个可配置的默认值：

- `SCRAPE_HTTP_TIMEOUT`：单次请求总时长（秒），默认 60；
- `SCRAPE_CONNECT_TIMEOUT`：建连阶段上限（秒），默认 10。

两层上限配合队列的作业级超时（`SCRAPE_JOB_TIMEOUT`，默认 120）：
单请求先失败并进入下一渠道，整个作业仍有剩余预算，不会一个卡住的连接吃掉全部时间。
环境变量在调用时读取，测试可直接 patch `os.environ`。
"""

from __future__ import annotations

import os

import httpx

DEFAULT_TOTAL_TIMEOUT = 60.0
DEFAULT_CONNECT_TIMEOUT = 10.0


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def http_timeout() -> httpx.Timeout:
    """单请求超时：总时长 + 连接阶段上限，均可由环境变量覆盖。"""
    return httpx.Timeout(
        _env_float("SCRAPE_HTTP_TIMEOUT", DEFAULT_TOTAL_TIMEOUT),
        connect=_env_float("SCRAPE_CONNECT_TIMEOUT", DEFAULT_CONNECT_TIMEOUT),
    )
