# 2026-12-20 三组能力落地（音频组织 / 库根与相对路径 / 资源库操作层）

仅实现，不发版。当前桌面门禁 226 tests 通过；后端全量在收尾运行。

## 1. 音频组织（专辑 / 艺术家 / MusicBrainz / 音频时间线）

### 数据与导入
- 新迁移 `0085_audio_organization.sql`：`audio_artists`、`audio_albums`（含 `revision` 乐观锁、`release_group_mbid`、`source`、`cover_path`、`last_scraped_at`）、`audio_album_artists`、`audio_tracks`、`audio_track_artists`。
- 音频导入时从 ffprobe tags 读取 title/artist/albumartist/album/track/disc/date；同一短写事务内建/关联本地歌手、专辑、曲目；无 album 标签只建单曲轨。旧数据不回填、不自动联网。
- 只按「同名 + 同专辑歌手」复用本地专辑；MusicBrainz 专辑只按 release MBID 绑定，不按同名合并。

### API（`/library` 前缀）
- `GET /audio/albums`、`GET /audio/albums/{id}`
- `GET /audio/artists`、`GET /audio/artists/{id}`
- `GET /audio/timeline?limit=&cursor=&year=&month=&artistId=` → 按 YYYY/YYYY-MM/YYYY-MM-DD 倒序分组；未知发行日单独 `unknownAlbums`；keyset `nextCursor/hasMore`
- `PATCH /audio/tracks/{resource_id}`（按 albumId 主键改归属/曲序；`albumId:null` 脱离专辑）
- `POST /audio/albums/{id}/scrape/search`（MusicBrainz 搜索候选，只读）
- `POST /audio/albums/{id}/scrape/preview`（按 MBID 取 release 并映射本地曲目，只读）
- `POST /audio/albums/{id}/scrape/confirm`（必须 `confirmed:true` + 匹配 `expectedRevision`；默认只补缺，`overwrite:true` 才覆盖；旧 revision 或已绑其他 release 返回 409 且零写入）

### MusicBrainz
- 新 `scrape/application/providers/musicbrainz.py` 实现 search/detail（release + recordings + artist-credits + release-groups + date + artist MBID/recording MBID），进程级限速默认 1 秒、User-Agent 可用 `MUSICBRAINZ_USER_AGENT` 配置。
- 已注册 provider/manifest/route；`AUDIO enqueue_after_import=False`，不自动批量刮削；未做 Cover Art 下载/缓存、429 重试、持久候选队列。

### 前端
- 新顶级路由：`/audio/albums`、`/audio/albums/:id`、`/audio/artists`、`/audio/artists/:id`、`/audio/timeline`；侧栏「音乐」分组；原 `/library/audio` 保留。
- 新增 AudioAlbums/AudioAlbumDetail/AudioArtists/AudioArtistDetail/AudioTimeline 页面，复用现有 `audioPlayer` 队列（整张/单曲播放）；专辑详情有 MusicBrainz「搜索候选 → 预览映射 → 确认补齐」；艺术家页/时间线页支持加载更多，未知发行日独立区。
- 限制：未改 InfoPanel 反向曲目块；未做手动改曲目归属/曲序 UI（HTTP 客户端已预留 `patchAudioTrack`）；专辑暂无封面 URL（复用统一占位）；未实际 Electron 手验。

## 2. 库根目录 / 相对路径 / storage-hdd-usb 起步

- 现有设置已有 `library_path`（空库可改；整库迁移走「迁移数据目录」/relocate）。
- 新增 `shared/runtime_paths.LibraryPaths`：库内托管文件存库根相对 POSIX 路径（`files.path`），读取时按当前库根还原绝对路径；旧绝对路径原样透传；拒绝 `..`、盘符相对路径与解析越界；Windows 盘符大小写差异可匹配；换根时相对路径自动指向新根（旧绝对行不自动改写）。
- 写入点统一：新导入/封面/字幕/缩略图等写相对；`_file_to_domain`、ORM 读取与资源 content/thumbnail、封面、歌词、音频、健康回填、小说 OCR、剧集编辑/文件/特典等使用统一解析；路径等值/LIKE 查询兼容旧绝对+新相对两种拼写。
- 新设置 `import_storage_mode = auto | hardlink | copy`（默认 auto）：
  - `auto`：同卷先试 `os.link`（NTFS 硬链接），失败/跨卷回退 copy；`hardlink` 失败也回退 copy；无 move；
  - 仅 owned primary 及 `put_relative` 导入内容用策略；封面/字幕/缩略图/游戏整树仍 copy；
  - 硬链接共享 inode：源文件修改/删除会影响库内副本、删源不释放空间（设置 hint 已说明）。
- API `GET /settings` system 新增 `importStorageMode`、`libraryAvailable`、`libraryVolumeSerial`；`PATCH /settings/system` 接受 `importStorageMode`；值存 `settings` KV 的 system 设置，卷序列号只读成功时记录，不比较历史值。
- 前端 Settings→数据目录新增「导入存储方式」下拉（`ImportStorageModeSetting.vue` + `useImportStorageMode`；库根不可用时显示 warning）。
- 未做：独立仅换库根（已有资源时仍用整库迁移）、`move`/`reference` 模式、旧绝对行自动转相对、卷序列号不符告警、真实机械盘/U盘手验。

## 3. 资源库操作层

### 视图
- `viewOptions` 持久化 `layout: 'visual' | 'compact'`（旧值/非法值归一）；BrowseControls 增加网格/紧凑列表切换。
- 新单列虚拟滚动 `ResourceCompactList`（选中、键盘导航、点击/Enter 打开、右键、触底加载、loadingMore/错误重试/全部加载提示）；视觉态保持原 Justified/VirtualGrid 分支。

### 右键菜单
- 新 Teleport `ResourceContextMenu`：视口边缘夹取、点外/Esc/滚动/失焦关闭、键盘导航与焦点恢复；Card/PhotoRow/Justified/VirtualGrid 接通；合集卡不弹，批量模式/隐私态不接管。
- 普通资源：打开、在资源管理器中显示（复用 revealInFolder/showItemInFolder）、编辑（resourceEditIntent，等 InfoPanel 草稿就绪后打开）、移到回收站（确认）；回收站：恢复/彻底删除（确认）。成功后按既有 scope 失效缓存。
- 未做实际鼠标/键盘手验。

### 标签词表与按标签浏览
- 后端：`GET /library/tags/stats`（全库引用数，含回收站/隐私）；`DELETE /library/tags/{id}` 仅允许删零引用标签（有引用返回 409；显式删 resource_tags + tags；不存在 404）。
- 前端：顶级 `/tags` 词表统计管理页（删除仅零引用、确认、清 HTTP 缓存 + pinia tagsRevision）；`/tags/:id` 按标签浏览（强制 qOverride=''、includeCollectedOverride=true，复用 ResourceBrowser + tagIds 筛选）；侧栏/菜单/路由/中英文案/OpenAPI 类型已接。
- 局限：saved_views/collections 规则 JSON 里历史失效 tag_ids 未清理；统计含回收站/隐私而 /tags/:id 列表只显示可见活跃资源，数量可能小于 usageCount。

## 4. 门禁

- `pnpm check:desktop` → **226 tests passed**，typecheck/lint/file-size/design-tokens/i18n/openapi:check 等全绿。
- 聚焦后端 `pytest`（音频+MusicBrainz+标签+路径+存储模式+迁移）→ **50 passed, 6 subtests passed**；compileall 通过。
- 后端全量：**1172 passed, 1 skipped, 160 subtests passed**（819.78s，14 warnings），exit 0。
  - 修过一次全量才暴露的测试顺序隔离问题：`main.py` lifespan 现在每次退出都 `set_library_root(None)`，避免 `with TestClient(app)` 启动真实 lifespan 后把临时库根泄漏给后续测试（之前导致 `test_episode_edit*` 11 项失败及仓库根出现 `anime/` 泄漏；修复后 auth+episode 定向 32 passed，全量通过，测试产物已删除）。
- 本轮未 bump 版本、未打 tag、未发版。
