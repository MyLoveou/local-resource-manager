"""通用系列 API 的请求 DTO。

列表响应直接复用领域模型 Franchise；这里只放写请求体，避免 schemas.py 继续膨胀。
"""
from pydantic import Field

from app.library.domain.models import Franchise
from app.shared.models import ApiModel, StrictApiModel


class FranchiseCreate(StrictApiModel):
    """新建通用系列。"""

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)


class FranchisePatch(StrictApiModel):
    """更新通用系列（只传需要改的字段）。"""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)


class FranchiseList(ApiModel):
    """通用系列列表。"""

    items: list[Franchise] = Field(default_factory=list)


class FranchiseItemCreate(StrictApiModel):
    """向通用系列添加成员。"""

    resource_id: int = Field(gt=0)
    note: str | None = Field(default=None, max_length=2000)


class FranchiseReorder(StrictApiModel):
    """按 resourceId 顺序重排系列成员；未列出的成员保持原顺序追加在后面。"""

    resource_ids: list[int] = Field(default_factory=list)
