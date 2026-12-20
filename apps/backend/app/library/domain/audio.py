"""音频组织领域模型：艺术家、专辑、曲目及音频时间线。"""

from __future__ import annotations

from pydantic import Field

from app.shared.models import ApiModel, StrictApiModel


class AudioArtist(ApiModel):
    id: int
    name: str
    sort_name: str | None = None
    mbid: str | None = None
    image_path: str | None = None
    image_url: str | None = None
    album_count: int = 0
    track_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class AudioArtistCredit(ApiModel):
    id: int
    name: str
    credit: str | None = None


class AudioArtistDetail(AudioArtist):
    albums: list["AudioAlbum"] = Field(default_factory=list)


class AudioTrack(ApiModel):
    """专辑内曲目。title 是归一声明标题，resource_title 是用户资源行标题。"""

    resource_id: int
    album_id: int | None = None
    title: str
    resource_title: str
    disc_number: int | None = None
    track_number: int | None = None
    recording_mbid: str | None = None
    duration: float | None = None
    format: str | None = None
    artists: list[AudioArtistCredit] = Field(default_factory=list)


class AudioAlbum(ApiModel):
    id: int
    title: str
    release_date: str | None = None
    mbid: str | None = None
    release_group_mbid: str | None = None
    cover_path: str | None = None
    cover_url: str | None = None
    source: str = "local"
    last_scraped_at: str | None = None
    revision: int = 1
    created_at: str | None = None
    updated_at: str | None = None
    artists: list[AudioArtistCredit] = Field(default_factory=list)
    track_count: int = 0
    total_duration: float = 0.0


class AudioAlbumDetail(AudioAlbum):
    tracks: list[AudioTrack] = Field(default_factory=list)


class AudioAlbumPage(ApiModel):
    items: list[AudioAlbum] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0


class AudioArtistPage(ApiModel):
    items: list[AudioArtist] = Field(default_factory=list)
    total: int = 0
    limit: int = 50
    offset: int = 0


class AudioTimelineDay(ApiModel):
    date: str
    count: int
    albums: list[AudioAlbum] = Field(default_factory=list)


class AudioTimeline(ApiModel):
    days: list[AudioTimelineDay] = Field(default_factory=list)
    unknown_count: int = 0
    unknown_albums: list[AudioAlbum] = Field(default_factory=list)
    total: int = 0
    has_more: bool = False
    next_cursor: str | None = None


class AudioTrackPatch(StrictApiModel):
    """仅修改音频归属/曲序；albumId 必须给已有专辑主键，不按名称猜。"""

    album_id: int | None = Field(default=None, ge=1)
    disc_number: int | None = Field(default=None, ge=1)
    track_number: int | None = Field(default=None, ge=1)


class AudioTrackPatchResult(ApiModel):
    resource_id: int
    album_id: int | None = None
    disc_number: int | None = None
    track_number: int | None = None


class AudioAlbumNotFoundError(LookupError):
    """音频专辑主键不存在。"""


class AudioArtistNotFoundError(LookupError):
    """音频艺术家主键不存在或不可见。"""


class AudioTrackNotFoundError(LookupError):
    """不是可更新的音频资源。"""


class AudioRevisionConflictError(RuntimeError):
    """预览后专辑已变化，或已绑定另一个 MusicBrainz release。"""


class AudioScrapeUpstreamError(RuntimeError):
    """MusicBrainz 请求失败、超时或响应无效。"""


class AudioImageError(ValueError):
    """音频封面/头像文件不合法。"""


AudioArtistDetail.model_rebuild()
