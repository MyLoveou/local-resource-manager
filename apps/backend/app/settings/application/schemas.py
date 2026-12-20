"""设置 API DTO。"""

from typing import Literal

from pydantic import Field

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
    provider_catalog: list["ProviderStatus"] = []


class ProviderStatus(ApiModel):
    """内置渠道的插件清单与就绪状态；外部插件后续复用同一契约。"""

    id: str
    name: str
    version: str
    api_version: int
    description: str = ""
    resource_types: list[str] = []
    config_keys: list[str] = []
    builtin: bool = True
    enabled: bool = True
    status: Literal["ready", "needs_config", "disabled"] = "ready"


class SystemSettingsOut(ApiModel):
    db_path: str
    library_path: str
    library_available: bool = True
    library_volume_serial: str | None = None
    import_storage_mode: Literal["auto", "hardlink", "copy"] = "auto"
    log_dir: str
    download_dir: str
    backup_dir: str
    backend_version: str
    game_backup_keep: int = 20
    game_backup_interval_minutes: int = 30


class ChannelSetting(ApiModel):
    mode: str
    command: str = ""


class ConsumeSettingsOut(ApiModel):
    channels: dict[str, ChannelSetting]


class WatchSettingsOut(ApiModel):
    """监视目录：资源类型 → 目录列表；excludes 为相对路径 glob。"""

    dirs: dict[str, list[str]]
    excludes: list[str] = []
    env_locked: bool = False


class NetworkSettingsOut(ApiModel):
    """网络代理：system 跟随系统，manual 使用 proxy_url，off 直连。"""

    mode: Literal["system", "manual", "off"] = "system"
    proxy_url: str = ""
    no_proxy: str = ""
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
    network: NetworkSettingsOut


class WatchSettingsPatch(StrictApiModel):
    dirs: dict[str, list[str]]
    excludes: list[str] | None = None


class NetworkSettingsPatch(StrictApiModel):
    mode: Literal["system", "manual", "off"] | None = None
    proxy_url: str | None = None
    no_proxy: str | None = None
    # 导出文件带回的只读字段：允许出现但不参与写入（旧版导出→导入因此不再 422）
    env_locked: bool | None = Field(default=None, exclude=True)


class ParseRulesPatch(StrictApiModel):
    rules: list[str] | None = None
    title_with_ep: bool | None = None
    auto_collection: bool | None = None


SECRETS_ENCRYPTION_FORMAT = "fernet-pbkdf2-sha256"
SECRETS_KDF_ITERATIONS = 390_000


class EncryptedSecrets(ApiModel):
    """导出文件里的加密凭证信封：口令经 PBKDF2 派生密钥，Fernet 加密载荷。"""

    format: Literal["fernet-pbkdf2-sha256"] = SECRETS_ENCRYPTION_FORMAT
    version: Literal[1] = 1
    iterations: int = Field(
        default=SECRETS_KDF_ITERATIONS, ge=100_000, le=2_000_000
    )
    salt: str
    token: str


class SettingsExport(ApiModel):
    """可导入导出的设置快照。

    默认导出不含凭证（secrets 为空）；只有用户显式选择导出凭证并设置口令时，
    才会用成对加密的 secrets_encrypted 携带。secrets 字段保留用于兼容旧导入。
    """

    version: Literal[1] = 1
    exported_at: str
    providers: dict[str, bool] = {}
    channels: dict[str, ChannelSetting] = {}
    watch_dirs: dict[str, list[str]] = {}
    watch_excludes: list[str] = []
    parse: ParseRulesOut
    network: NetworkSettingsOut
    secrets: dict[str, str] = {}
    secrets_encrypted: EncryptedSecrets | None = None


class SettingsExportRequest(StrictApiModel):
    """显式导出加密凭证时的口令。"""

    passphrase: str


class SettingsImport(StrictApiModel):
    version: int = 1
    # 导出文件自带的时间戳：导入时容忍（StrictApiModel 会拒绝未知字段）
    exported_at: str | None = None
    providers: dict[str, bool] | None = None
    channels: dict[str, ChannelSetting] | None = None
    watch_dirs: dict[str, list[str]] | None = None
    watch_excludes: list[str] | None = None
    parse: ParseRulesPatch | None = None
    network: NetworkSettingsPatch | None = None
    # 旧版导出文件里的明文凭证：仍可导入
    secrets: dict[str, str] | None = None
    # 新版加密凭证信封与解开它所需的口令（口令不落盘）
    secrets_encrypted: EncryptedSecrets | None = None
    passphrase: str | None = None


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
    import_storage_mode: Literal["auto", "hardlink", "copy"] | None = None
    library_volume_serial: str | None = None
    library_available: bool | None = None
    game_backup_keep: int | None = None
    game_backup_interval_minutes: int | None = None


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
