# 2026-12-20 音频播放器 / 独立歌词 / 音乐归入资源库

## 1. 音频播放器：居中弹层 → 底部常驻 Dock

- 原 `AudioPlayerOverlay` 是 `position:absolute; inset:0; align-items:center; justify-content:center` 的全屏弹层 + 遮罩 + `role=dialog aria-modal=true` + `useFocusTrap`，播放时挡住整个界面。
- 改为 `position:fixed; bottom:0; left:0; right:0` 的底部 Dock（76px，窄屏两行 104px）：
  - 左侧「正在播放 + 标题」；中间 上一首/播放暂停/下一首；进度条 + 当前/总时长；右侧 循环、随机、音量、歌词、关闭
  - 移除遮罩、aria-modal、焦点陷阱；Esc 不再关闭整条播放器
  - 通过 `body.audio-dock-open` 给 `.app-shell__body` 留底部 padding（窄屏 104px），浏览内容不被 Dock 挡住；关闭/卸载时清 class
  - 颜色改用既有 `--sm-reader-dark-bg/panel/text` 等设计令牌，无新增裸 hex
- 保留原有播放进度保存、续播、循环/随机、媒体键/MediaSession、自动下一首逻辑。

## 2. 歌词：从播放器内部 → 独立歌词面板

- 歌词不再挤在播放器里（原 `max-height:200px`）。Dock 上新增「歌词」按钮；打开后是固定在右侧的独立面板：
  - 顶部：歌词标题 + 歌曲名 + 关闭按钮
  - 中部：逐行滚动歌词（当前行高亮放大，点击任意行 seek），或纯文本歌词，或「暂无歌词」空态
  - 底部：歌词偏移 -0.5s/+0.5s/重置、内嵌歌词来源标记
  - 与原 `lyricsRef` 自动滚动、`lyricOffset` 持久化复用；切换歌曲/关闭播放器时面板状态自动收起
- 这是应用内独立面板（非 OS 桌面悬浮歌词窗口）；未做桌面常驻/透明歌词与卡拉 OK 逐字高亮。

## 3. 音乐归入资源库 + 现有音频如何变成音乐

- **同一份数据，不迁移、不重复存放**：数据库里只有一个 `audio` 类型；之前新增的顶级「音乐」分组只是导航。现在：
  - 顶层「音乐」分组删除；`audio` 类型显示名由「音频」改为「音乐」（`libraryTypes.ts` 改用 `audioMusic`）
  - `资源库` 组中「音乐」为一项子菜单，下面含：歌曲（`/library/audio`，原音频列表）、专辑、艺术家、音频时间线 —— 全部在资源库下，不再独立层级；`MenuBar` 继续支持父组高亮
  - 旧音频资源自动成为「音乐」的歌曲；无需「调整/移动」操作
- **旧音频出现在专辑/艺术家页**：此前导入的音频记录早于 0085 标签实体，没有 `audio_tracks` 行，所以不会自动出现在专辑/艺术家页。新增：
  - `POST /library/audio/organize`：仅处理 `type=audio AND active AND 尚无 audio_tracks 行` 的资源，读 primary 文件并用 ffprobe 读取本地标签，写入本地艺术家/专辑/曲目；不联网、不动原文件、跳过缺失/失败项；返回 `{scanned,organized,skipped}`
  - 专辑页按钮「整理现有音频」（`useAudioAlbums.organizeExisting`）触发并刷新；旧音频读不到标签时仍成为单曲轨（无专辑），跳过缺失文件
  - 测试：`tests/test_audio_organization.py::AudioOrganizeExistingTests` 覆盖旧音频补建 + 二次调用为 0；`pnpm check:desktop` 226 tests 通过

## 限制 / 未做

- 未改 InfoPanel 反向曲目块；未做手动改曲目归属/曲序 UI（HTTP 已预留）
- 歌词仅应用内独立面板，不是独立 OS 窗口；未做桌面歌词浮动窗
- 音频播放入口仍保留 `/library/audio` 歌曲列表；专辑、艺术家、时间线顶级路径仍为 `/audio/...` 但菜单已归入资源库
- 未做 Electron 鼠标手验；验证来自 typecheck/lint/单测/门禁 + 后端定向 pytest。
