"""设置 API DTO。"""

from app.shared.models import ApiModel, StrictApiModel


class SecretState(ApiModel):
    configured: bool
    hint: str | None = None
    env_locked: bool = False


class MikanState(ApiModel):
    base_url: str
    env_locked: bool = False


class ScrapeSettingsOut(ApiModel):
    tmdb: SecretState
    bangumi: SecretState
    mikan: MikanState
    providers: dict[str, bool] = {}


class SystemSettingsOut(ApiModel):
    db_path: str
    library_path: str
    log_dir: str
    download_dir: str
    backup_dir: str
    backend_version: str


class ChannelSetting(ApiModel):
    mode: str
    command: str = ""


class ConsumeSettingsOut(ApiModel):
    channels: dict[str, ChannelSetting]


class WatchSettingsOut(ApiModel):
    """监视目录：资源类型 → 目录列表。"""

    dirs: dict[str, list[str]]
    env_locked: bool = False


class ParseRulesOut(ApiModel):
    """视频文件名解析规则（每行一条正则，命名组 title/author/bv/ep/date）。"""

    rules: list[str] = []
    title_with_ep: bool = False
    auto_collection: bool = False


class SettingsView(ApiModel):
    scrape: ScrapeSettingsOut
    system: SystemSettingsOut
    consume: ConsumeSettingsOut
    watch: WatchSettingsOut
    parse: ParseRulesOut


class WatchSettingsPatch(StrictApiModel):
    dirs: dict[str, list[str]]


class ParseRulesPatch(StrictApiModel):
    rules: list[str] | None = None
    title_with_ep: bool | None = None
    auto_collection: bool | None = None


class ConsumeSettingsPatch(StrictApiModel):
    channels: dict[str, ChannelSetting]


class ScrapeSettingsPatch(StrictApiModel):
    tmdb_api_key: str | None = None
    bangumi_access_token: str | None = None
    mikan_base_url: str | None = None
    providers: dict[str, bool] | None = None


class BackupResult(ApiModel):
    path: str


class RestorePrepareRequest(StrictApiModel):
    path: str


class RestorePrepareResult(ApiModel):
    path: str
    restart_required: bool = True


class SystemSettingPatch(StrictApiModel):
    # 渲染进程会把读到的整套 system 回传，其中的只读字段需要容忍（不参与写入）
    backend_version: str | None = None
    db_path: str | None = None
    library_path: str | None = None
    log_dir: str | None = None
    download_dir: str | None = None
    backup_dir: str | None = None


class RelocateRequest(StrictApiModel):
    """数据目录迁移：目标文件夹（必须为空）。"""

    target_dir: str


class ReleaseRelocationRequest(StrictApiModel):
    release_token: str


class RelocateStatusOut(ApiModel):
    """迁移进度：phase 为 idle/preparing/copying/rewriting/done/error。"""

    phase: str
    copied_bytes: int = 0
    total_bytes: int = 0
    current: str | None = None
    message: str | None = None


class RelocateResult(ApiModel):
    release_token: str | None = None
    """迁移完成后的新位置；重启后生效。"""

    data_root: str
    db_path: str
    library_path: str
    copied_bytes: int
