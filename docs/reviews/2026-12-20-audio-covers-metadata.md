# 2026-12-20 音乐封面/头像与 MusicBrainz 元数据获取

## 封面 / 艺术家头像

- 迁移 `0087_audio_images.sql`：给 `audio_artists` 增加 `image_path TEXT`；专辑复用已有 `audio_albums.cover_path`；旧行 NULL 正常。
- 音频 DTO：`AudioAlbum.coverPath/coverUrl`、`AudioArtist.imagePath/imageUrl`；URL 指向受签名保护的 `/content` 路径，并带库内副本路径版本号避免旧缓存。
- API：
  - `GET /library/audio/albums/{id}/cover/content`；`PUT | DELETE /library/audio/albums/{id}/cover`
  - `GET /library/audio/artists/{id}/image/content`；`PUT | DELETE /library/audio/artists/{id}/image`
  - `PUT` 接受 JSON `{path}`（本机图片），仅 jpg/jpeg/png/webp、≤15MB、Pillow 可验证；临时文件 + `os.replace` 复制到库内 `audio/albums/{id}/` 或 `audio/artists/{id}/` 唯一文件，DB 存相对路径；提交失败回滚并删新副本。`DELETE` 只删同实体库内副本，不动外部源。
  - 手动封面保护：MusicBrainz 确认/整理不覆盖 `cover_path` / `image_path`；封面变更 bump 专辑 revision。
- 前端：AudioAlbumCard/AudioAlbumDetail 显示封面或占位，专辑详情支持选图设置/更换/移除；AudioArtists/AudioArtistDetail 显示头像或占位，艺术家详情支持设置/更换/移除。通过真实 `window.electron.selectFiles` 选图。
- 未做：自动 Cover Art Archive 抓取（仅手动选本机图），未做裁切/缩放；未实际 Electron 点验选图。

## 艺术家 / 歌曲的 MusicBrainz 元数据

- `musicbrainz.py` 扩展（沿用 UA 与 ≥1s limiter）：
  - artist search/detail（aliases）→ 类型/地区/消歧/别名
  - recording search/detail（artist-credits+releases）→ 艺人/发行/disc/track
- 新 API：
  - `POST /library/audio/artists/{id}/scrape/search|preview|confirm`
  - `POST /library/audio/tracks/{resource_id}/scrape/search|preview|confirm`
- 确认规则：必须 `confirmed:true`；默认只补缺，不覆盖已有非空名称/曲名/曲位/艺人；`overwrite:true` 才替换；艺术家确认可写名称/sort_name/mbid 并同步 creator.mbid/名称；录音确认更新 `audio_tracks.recording_mbid`（+缺失字段）与统一 `resource_credits`，不改 `Resource.title`；目标 MBID 已被其他实体占用/已绑其他 MBID 且不 overwrite → 409 零写入。
- 前端：ArtistDetail 新增「MusicBrainz 艺术家匹配」搜索→预览→确认；AudioAlbumDetail 每首曲目「获取元数据」打开录音搜索/预览/确认 modal，确认后刷新专辑。旧专辑 MusicBrainz 流程保留。新 UI 仅提供默认只补缺，overwrite 仅接口保留。
- 限制：未做批量/自动刮削，未做逐字段勾选/新 UI overwrite 开关；录音 disc/track 仅在 MB 载荷含 release media 时补齐；错误直接显示后端 detail。

## 验证

- 后端相关：`test_audio_images.py`、`test_audio_metadata_scrape.py`、`test_musicbrainz_metadata.py`、`test_creators.py`、迁移、架构边界等 40 passed / 6 subtests（本轮跑法）。
- `pnpm check:desktop`：226 tests passed；openapi:check OK（20718 行）；typecheck/lint/file-size/design-tokens/i18n 全绿。
- compileall app tests 通过；未发版（最新 HEAD 后续 commit 说明），未启动额外 Electron GUI。
