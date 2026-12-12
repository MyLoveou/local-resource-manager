"""领域层异常。"""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """领域层异常基类。"""


class AppError(Exception):
    """应用层异常：携带 HTTP 语义（状态码 / detail / headers），但不依赖框架。

    应用层（application）只抛本异常；API 边界在 `app/shared/api_envelope.py`
    统一映射为 HTTP 响应。这样用例层可脱离 FastAPI 单测，也不再把 fastapi
    类型泄漏进应用层（审查 F17）。
    """

    def __init__(
        self,
        status_code: int = 400,
        detail: str | dict[str, Any] = "",
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail or f"HTTP {status_code}")
        self.status_code = status_code
        self.detail = detail
        self.headers = headers or {}


class InvalidStateError(DomainError):
    """非法状态迁移（由领域方法在状态机边界处抛出）。"""


class DownloadError(Exception):
    """URL/网络校验错误（SSRF 等；原属 download 应用，D-20261007-01 迁至 shared）。"""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code
