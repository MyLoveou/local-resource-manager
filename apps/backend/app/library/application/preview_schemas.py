"""导入预览的请求/响应模型。

单独放一个模块：`schemas.py` 已经接近 500 行目标，预览是新增的一小块，
拆出来比继续把它撑大更好。
"""

from __future__ import annotations
from typing import Literal

from pydantic import Field

from app.library.domain.models import ResourceType
from app.shared.models import ApiModel, StrictApiModel


class ImportPreviewIn(StrictApiModel):
    """预览请求：只支持整目录。"""

    type: ResourceType
    path: str


class PreviewEpisodeOut(ApiModel):
    season: int
    episode: int
    title: str | None = None
    file: str


class PreviewSeasonOut(ApiModel):
    season: int
    episodes: list[PreviewEpisodeOut] = Field(default_factory=list)


class PreviewExtraOut(ApiModel):
    title: str
    file: str


class FileAssignment(StrictApiModel):
    file: str
    kind: Literal["episode", "extra", "exclude"]
    season: int | None = Field(None, ge=0, le=9999)
    episode: int | None = Field(None, ge=0, le=9999)


class PlanRevision(StrictApiModel):
    files: list[FileAssignment]


class IgnoredFileOut(ApiModel):
    """预览里被忽略的文件：相对路径 + 命中原因代码，不返回绝对路径。"""

    file: str
    reason: str


class ImportPreviewOut(ApiModel):
    """预览结果：导入会建成什么样。"""

    ok: bool
    plan_id: str | None = None
    draft_id: str | None = None
    source_files: list[str] = Field(default_factory=list)
    title: str | None = None
    duplicates: list[str] = Field(default_factory=list)
    code: str | None = None
    message: str
    details: list[str] = Field(default_factory=list)
    ignored: list[IgnoredFileOut] = Field(default_factory=list)
    total_files: int = 0
    seasons: list[PreviewSeasonOut] = Field(default_factory=list)
    extras: list[PreviewExtraOut] = Field(default_factory=list)
