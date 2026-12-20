"""隐私库的响应 / 请求模型。

单独成文件是为了不让 `schemas.py` 继续超过 500 行软目标（与
`schemas_franchises.py`、`preview_schemas.py` 同一处理方式）。
"""

from __future__ import annotations

from .schemas import ApiModel, StrictApiModel


class PrivacyState(ApiModel):
    """隐私库状态：是否已设置密码、当前是否解锁、空闲超时。"""

    configured: bool = False
    unlocked: bool = False
    unlocked_until: str | None = None
    idle_minutes: int = 30


class PrivacyPasswordIn(StrictApiModel):
    """设置/修改隐私密码。"""

    password: str
    current_password: str | None = None


class PrivacyUnlockIn(StrictApiModel):
    """输入隐私密码解锁。"""

    password: str
