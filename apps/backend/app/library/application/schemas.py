"""资源库应用 DTO（API 契约，继承 ApiModel 以输出 camelCase）。"""
from enum import Enum
from typing import Literal

from pydantic import Field, field_validator

from app.library.domain.models import SourceKind
from app.shared.models import ApiModel, StrictApiModel
from app.library.application.schemas_extra import (
    ImportJob,
    PlaybackProgressIn,
    PlaybackProgressOut,
    ResourceBatchFailedItem,
    ResourceBatchResult,
    ResumeItem,
    ResumePage,
)
from app.library.domain.models import (
    Category,
    Character,
    Person,
    Resource,
    ResourceType,
    SavedView,
    SavedViewFilters,
    StorageKind,
    Tag,
    TimelineNote,
    Work,
)
from app.shared.value_objects import Rating


class ResourceStats(ApiModel):
    """资源库统计概览。"""

    by_type: dict[str, int] = Field(default_factory=dict)
    previews_by_type: dict[str, list[str]] = Field(default_factory=dict)
    total_size_bytes: int = 0
    trashed_count: int = 0
    lost_count: int = 0


class TaskSummary(ApiModel):
    """进行中任务概览。"""

    running_scrape_jobs: int = 0
    failed_scrape_jobs: int = 0
    active_downloads: int = 0


class ConsumptionItem(ApiModel):
    """最近消费/打开记录。"""

    id: int
    resource_id: int
    title: str
    type: str
    action: str
    thumbnail_path: str | None = None
    duration: float | None = None
    format: str | None = None
    created_at: str | None = None


class Overview(ApiModel):
    """首页聚合：统计 + 最近资源 + 任务 + 工作 + 消费。"""

    stats: ResourceStats
    recent: list[Resource]
    tasks: TaskSummary
    active_work: list[Resource] = Field(default_factory=list)
    recent_consumption: list[ConsumptionItem] = Field(default_factory=list)


class ResourceSortField(str, Enum):
    """列表排序字段（JSON camelCase）。"""

    CREATED_AT = "createdAt"
    UPDATED_AT = "updatedAt"
    TITLE = "title"
    RATING = "rating"
    SIZE = "size"
    WIDTH = "width"
    HEIGHT = "height"
    PIXEL_AREA = "pixelArea"
    TAKEN_AT = "takenAt"
    DURATION = "duration"
    RESOLUTION = "resolution"
    BITRATE = "bitrate"
    PAGE_COUNT = "pageCount"
    EPISODE_COUNT = "episodeCount"


class CollectionCard(ApiModel):
    """全库混排的合集卡。"""

    card_type: Literal["collection"] = "collection"
    id: int
    title: str
    member_count: int = 0
    updated_at: str | None = None
    preview_thumbnails: list[str] = Field(default_factory=list)


class ResourcePage(ApiModel):
    """资源列表分页信封。全库混排时 items 含 Resource 与 CollectionCard。"""

    items: list[Resource | CollectionCard]
    total: int | None = None
    limit: int
    offset: int
    has_more: bool
    next_created_at: str | None = None
    next_id: int | None = None
    next_key: str | None = None


class HomeSummary(Overview):
    """资源工作台聚合。"""

    collections: list[CollectionCard] = Field(default_factory=list)
    saved_timelines: list[SavedView] = Field(default_factory=list)


class CollectionRule(StrictApiModel):
    """智能合集的保存查询；空规则表示普通手动合集。"""

    q: str | None = Field(default=None, max_length=200)
    type: ResourceType | None = None
    tag_ids: list[int] = Field(default_factory=list, max_length=20)
    category_ids: list[int] = Field(default_factory=list, max_length=20)
    sort: Literal["createdAt", "title", "updatedAt"] = "createdAt"


class CollectionCreate(StrictApiModel):
    title: str
    description: str | None = None
    rule: CollectionRule | None = None


class CollectionPatch(StrictApiModel):
    title: str | None = None
    description: str | None = None


class CollectionOut(ApiModel):
    id: int
    title: str
    description: str | None = None
    rule: CollectionRule | None = None
    member_count: int = 0
    preview_thumbnails: list[str] = Field(default_factory=list)
    created_at: str | None = None
    updated_at: str | None = None


class CollectionList(ApiModel):
    items: list[CollectionOut]


class CollectionAddItem(StrictApiModel):
    resource_id: int


class CollectionAddItems(StrictApiModel):
    """批量加入合集；忽略重复成员。"""

    resource_ids: list[int] = Field(min_length=1, max_length=200)


class CollectionAddItemsResult(ApiModel):
    added: int
    skipped: int
    missing: int


class CollectionRemoveItemsResult(ApiModel):
    removed: int


class CollectionMove(StrictApiModel):
    direction: Literal["up", "down"]


class ResourcePatch(StrictApiModel):
    """资源部分更新。tag_names 若出现则替换标签；category_ids 为空数组时清空分类。"""

    title: str | None = None
    description: str | None = None
    synopsis: str | None = None
    author: str | None = None
    rating: Rating | None = None
    category_ids: list[int] | None = None
    tag_names: list[str] | None = None
    exif_taken_at: str | None = None
    timeline_visible: bool | None = None
    map_visible: bool | None = None
    character_ids: list[int] | None = None
    person_ids: list[int] | None = None
    # AV 专用：可保存多条磁力链接（空白行忽略、去重、保留输入顺序）；存进 extra.magnets。
    magnets: list[str] | None = None

    @field_validator("magnets")
    @classmethod
    def _validate_magnets(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for raw in value:
            text = raw.strip()
            if not text:
                continue
            if len(text) > 4096:
                raise ValueError("magnet link too long")
            if not text.lower().startswith("magnet:?") or len(text) <= 8:
                raise ValueError("invalid magnet link")
            if text not in cleaned:
                cleaned.append(text)
        if len(cleaned) > 100:
            raise ValueError("too many magnet links")
        return cleaned


class PhotoTile(ApiModel):
    id: int
    title: str = ""
    kind: Literal["image", "video"] = "image"
    width: int | None = None
    height: int | None = None
    duration: float | None = None
    thumbnail_path: str | None = None
    taken_at: str | None = None
    lat: float | None = None
    lng: float | None = None


class PhotoTimelineDay(ApiModel):
    date: str
    count: int
    photos: list[PhotoTile] = Field(default_factory=list)


class PhotoTimeline(ApiModel):
    days: list[PhotoTimelineDay] = Field(default_factory=list)
    unknown_count: int = 0
    unknown_photos: list[PhotoTile] = Field(default_factory=list)
    total: int = 0
    # 分页窗口：不带 limit 时保持旧行为（has_more=False、next_cursor=None）。
    has_more: bool = False
    next_cursor: str | None = None


class PhotoBackfillResult(ApiModel):
    scanned: int = 0
    taken_at_updated: int = 0
    gps_updated: int = 0
    skipped: int = 0
    failed: int = 0


class ThumbnailBackfillResult(ApiModel):
    scanned: int = 0
    repaired: int = 0
    skipped: int = 0
    failed: int = 0


class CoverReplace(StrictApiModel):
    """更换封面：本机已存在的图片路径。"""

    path: str


class SubtitleAdd(StrictApiModel):
    """添加字幕：本机已存在的字幕路径；`episode_id` 为空表示资源级（视频）。"""

    path: str
    episode_id: int | None = None


class TodoCreate(StrictApiModel):
    """新增待办。"""

    content: str


class TodoPatch(StrictApiModel):
    """待办部分更新。"""

    content: str | None = None
    done: bool | None = None


class CategoryNode(ApiModel):
    id: int
    type: ResourceType
    parent_id: int | None = None
    name: str
    sort: int = 0
    is_system: bool = False
    private: bool = False
    count: int = 0
    children: list["CategoryNode"] = Field(default_factory=list)


class CategoryList(ApiModel):
    """分类树（含计数）。"""

    items: list[CategoryNode]


class CategoryCreate(StrictApiModel):
    type: ResourceType
    parent_id: int | None = None
    name: str
    sort: int = 0
    private: bool = False


class CategoryPatch(StrictApiModel):
    name: str | None = None
    parent_id: int | None = None
    sort: int | None = None
    private: bool | None = None


class TimelineNoteUpsert(StrictApiModel):
    title: str = Field(default="", max_length=200)
    body: str | None = Field(default=None, max_length=5000)
    location_name: str | None = Field(default=None, max_length=200)


class TimelineNoteList(ApiModel):
    items: list[TimelineNote] = Field(default_factory=list)


class SavedViewCreate(StrictApiModel):
    kind: Literal["timeline", "map"] = "timeline"
    scope: Literal["image", "video", "media"] = "image"
    # 兼容旧客户端；新客户端只发 scope
    type: ResourceType | None = None
    name: str
    filters: SavedViewFilters = Field(default_factory=SavedViewFilters)
    sort: str = "takenAt"


class SavedViewPatch(StrictApiModel):
    scope: Literal["image", "video", "media"] | None = None
    name: str | None = None
    filters: SavedViewFilters | None = None
    sort: str | None = None


class SavedViewList(ApiModel):
    items: list[SavedView]


class CharacterCreate(StrictApiModel):
    name: str = Field(min_length=1, max_length=200)
    work_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    cover_resource_id: int | None = None
    aliases: list[str] = Field(default_factory=list)


class CharacterPatch(StrictApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    work_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    cover_resource_id: int | None = None
    aliases: list[str] | None = None


class CharacterMergeRequest(StrictApiModel):
    source_id: int


class CharacterList(ApiModel):
    items: list[Character] = Field(default_factory=list)


class PersonCreate(StrictApiModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    cover_resource_id: int | None = None
    aliases: list[str] = Field(default_factory=list)


class PersonPatch(StrictApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    cover_resource_id: int | None = None
    aliases: list[str] | None = None


class PersonMergeRequest(StrictApiModel):
    source_id: int


class PersonList(ApiModel):
    items: list[Person] = Field(default_factory=list)


class WorkList(ApiModel):
    items: list[Work] = Field(default_factory=list)


class TagList(ApiModel):
    """标签词表只读列表。"""

    items: list[Tag]


class ImportCreate(StrictApiModel):
    """创建导入任务。"""

    type: ResourceType
    source_kind: SourceKind
    paths: list[str] = Field(min_length=1)
    plan_id: str | None = None
    storage_kind: StorageKind | None = None
    timeline_visible: bool | None = None
    map_visible: bool | None = None
    category_ids: list[int] | None = None
    tag_names: list[str] | None = None


class ImportJobCreated(ApiModel):
    """已接受的导入任务。"""

    job_id: str


class ResourceBatchRequest(StrictApiModel):
    """批量操作（移回收站/恢复/彻底删除/批量打标）；ids 去重后逐条处理，200 返回每项结果。"""

    action: Literal[
        "trash",
        "restore",
        "purge",
        "add_tags",
        "add_categories",
        "remove_categories",
        "add_characters",
        "remove_characters",
        "add_persons",
        "remove_persons",
        "hide",
        "unhide",
    ]
    ids: list[int] = Field(min_length=1, max_length=200)
    tag_names: list[str] | None = None
    category_ids: list[int] | None = None
    character_ids: list[int] | None = None
    person_ids: list[int] | None = None


class AvMetadataBatchRequest(StrictApiModel):
    """批量本地识别 AV 番号：ids 去重后逐条处理（上限 200，与通用批量一致）。"""

    ids: list[int] = Field(min_length=1, max_length=200)


class SeedDemoResult(ApiModel):
    """空库示例种子结果：created 为本次写入条数（已有内容时为 0），total 为写入后资源总数。"""

    created: int
    total: int


class CollectionExportRequest(StrictApiModel):
    target_dir: str


class CollectionExportResult(ApiModel):
    exported: int
    skipped: int
    target_dir: str
    # 全量与幂等的明细：existing 是目标已存在且大小一致而跳过的份数
    total: int = 0
    existing: int = 0
    overwritten: int = 0
    failed: int = 0
    cleaned: int = 0
    cancelled: bool = False


class CollectionExportProgress(ApiModel):
    """导出进度：running/cancelled 时前端据此画进度条与取消按钮。"""

    collection_id: int
    state: str
    total: int
    done: int
    percent: int
    running: bool
    target_dir: str
    error: str | None = None
