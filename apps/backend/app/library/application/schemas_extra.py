"""批量、导入与播放进度 DTO。"""
from pydantic import Field

from app.library.domain.models import TagUsage
from app.shared.models import ApiModel, StrictApiModel


class ResourceBatchFailedItem(ApiModel):
    """单条失败原因。"""

    id: int
    message: str


class ResourceBatchResult(ApiModel):
    """批量结果：已成功 id 与失败清单。"""

    ok: list[int] = Field(default_factory=list)
    failed: list[ResourceBatchFailedItem] = Field(default_factory=list)


class TagStats(ApiModel):
    """标签词表统计。"""

    items: list[TagUsage]


class ImportJob(ApiModel):
    """导入进度。"""

    job_id: str
    task_id: str | None = None
    cancelable: bool = False
    cancel_requested: bool = False
    status: str
    phase: str
    total: int
    done: int
    percent: float = 0.0
    eta_seconds: int | None = None
    speed_mbps: float | None = None
    imported: int
    skipped_duplicate: int
    skipped_error: int
    error: str | None = None
    message: str | None = None
    code: str | None = None
    details: list[str] = Field(default_factory=list)


class PlaybackProgressIn(StrictApiModel):
    """上报播放进度。"""

    file_id: int
    position: float = 0.0
    duration: float | None = None


class PlaybackProgressOut(ApiModel):
    """单个文件的播放进度。"""

    file_id: int
    resource_id: int
    position: float
    duration: float | None = None
    completed: bool = False
    updated_at: str | None = None


class ResumeItem(ApiModel):
    """继续观看条目。"""

    resource_id: int
    file_id: int
    title: str
    type: str
    cover_path: str | None = None
    position: float
    duration: float | None = None
    percent: float = 0.0
    season_number: int | None = None
    episode_number: int | None = None
    updated_at: str | None = None


class ResumePage(ApiModel):
    """继续观看列表。"""

    items: list[ResumeItem] = Field(default_factory=list)
    total: int = 0
