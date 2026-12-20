# 项目决策记忆（压缩）

> 跨会话先读**本文最近条目** + [facts.md](facts.md)。
> 每条 ≤8 行。新条目插在「有效决策」最上面。未拍板不进本文。

---

## 有效决策

### D-20261220-01 · 类型全量开放导入；AV 多条磁力；元数据面板可调宽

- 日期：2026-12-20（v1.0.3 后的未发布修复，用户要求仅修复不发版）。
- 背景：用户反馈批量分类入口消失、手动改分类不刷新、游戏/AV 等不在导入选项、AV 缺多条磁力与复制、元数据面板不能调宽。
- **决定**：
  1. 批量「设置分类」不再按选中类型数量静默隐藏（`ToolBar` 移除 categories 门控；`batchCategoryType` 取选中首类型/路由类型）；刮削门控保留。
  2. 单资源保存发现 categoryIds 变更时，除 categories 外同时 `invalidate({resources:[type]})` 重取列表；其它字段仍原地替换行。
  3. `sectionVisibility` 默认 `hiddenTypes=[]`（全部类型可在导入向导选择）；持久化升级 `visibilitySchema:2`，旧默认隐藏的 av/game/model/comic 放出来，用户隐藏的其他类型保留。
  4. AV 资源增加 `ResourcePatch.magnets: list[str]`（仅 AV；Pydantic 校验 magnet:? 前缀、≤4096/条、≤100 条、去重），存 `extra.magnets`，无新表；`AvMetadataPanel` textarea（每行一条）+ 每条复制按钮，随底部保存。
  5. 元数据栏左缘新增拖动把手（键盘 ←/→、Home/End），宽度 260..720、按视口给主区留 600px，localStorage `sm.infoPanelWidth` 记忆；逻辑拆到 `hooks/useInfoPanelWidth.ts`。
- **不选**：分类按混合类型拆分多棵树（超范围）；把磁力另起表（extra 零迁移）；保持旧默认隐藏让用户逐项去设置里开。
- 状态：已实现待发版；桌面 216 tests + 后端相关 37 passed。

### D-20261219-01 · 未签名安装包也开启自动更新

- 日期：2026-12-19
- 场景：SignPath 申请暂缓、没有代码签名证书；用户要求「注意开启自动更新」。批 5 的 fail-closed（缺 publisherName 停用更新）导致未签名包无法自动更新。
- **决定**：取消「缺 publisherName 即停用」的阻断，未签名安装版恢复开机自动检查/更新（仍 autoDownload=false：点「下载更新」→「重启安装」；`quitAndInstall` 装后重启）。保留 https/显式开关的 `UPDATE_FEED_URL` 限制、sha512 校验和 publisherName 存在时的 electron-updater Authenticode 主体校验；无 publisherName 时跳过 Authenticode 校验，日志记录 warning。
- **不选**：继续停用自动更新（等证书）；把更新源改回可被任意 http 改向。
- **落点**：`apps/desktop/src/main/infrastructure/services/update.ts`、`updatePolicy.ts updateBlockKind()`、`updatePolicy.test.ts`；`docs/requirements/features/app-update/设计.md`。
- 状态：有效（2026-12-19；1.0.2 起生效；1.0.0/1.0.1 仍需手动装一次 1.0.2 才能用新逻辑）。

### D-20261217-01 · 顶栏入口分离：资源搜索 / 命令面板 / AI

- 日期：2026-12-17
- 场景：顶栏唯一搜索框 placeholder 写「搜索资源、命令或 AI」，实际只跳 /search 搜资源；命令面板只存在设计稿未实现；AI 另有独立入口。用户确认不应混在一个输入框。
- **决定**：顶栏搜索框只做资源搜索并改名「搜索资源」；命令面板独立入口，Ctrl/Cmd+K 全局接管（含输入框内）；MVP 命令集＝导航首页+11 类型、导入、设置、主题、打开 AI 入口（AI 入口保持现有 AI 下拉/助手）；不做 NL 意图路由。
- **不选**：一个输入框混三种意图；斜杠命令；把 AI 生成/回答塞进搜索框或命令面板。
- **落点**：docs/requirements/features/topbar-entry-separation/{需求,设计}.md、ToolBar/index.vue、CommandPalette、domain/commands。
- 状态：有效（2026-12-17；用户确认设计）。

### D-20261217-02 · 游戏配置路径选择化 + 识别结果「采用」

- 日期：2026-12-17
- 场景：GameSavePanel 的存档目录/工作目录/启动项 exe 靠手输；识别结果直接覆盖 textarea。
- **决定**：三个路径字段改用系统目录/文件选择器（存档目录改为列表，≤10/去重/绝对路径校验仍由后端）；识别结果里的存档目录、工作目录、启动项候选都提供「采用」按钮，不覆盖用户输入；手动输入保留为次级入口；全仓其余路径已用选择器无需改。
- **不选**：改后端 GameConfig 契约；新通用路径框架/store；改自动备份/恢复逻辑。
- **落点**：docs/requirements/features/game-path-picker/{需求,设计}.md、GameSavePanel.vue、PathPickerField.vue、domain/gamePaths.ts。
- 状态：有效（2026-12-17；用户确认设计）。

### D-20261217-03 · 漫画自动刮削保持三源自动；低危缺陷排下一批

- 日期：2026-12-17
- **决定**：漫画导入后自动刮削保持现状——同时搜 MangaDex + infra 三源（jmcomic/E-Hentai/nhentai，含 18+），不加确认、不做按站点开关；infra_comics 的 L5/L6 边界缺陷与 COMIC consume_kind 真源漂移排下一批修复。
- **不选**：仅 MangaDex+Bangumi；每次导入弹窗确认。
- 状态：有效（2026-12-17；用户确认保持自动三源）。

### D-20261217-04 · 游戏备份缺口排下一批修复

- 日期：2026-12-17
- **决定**：下一批修游戏存档备份的三个缺口——自动备份保留策略（避免 auto-* 无限堆积）、自动备份失败要有可见提示、恢复解压上限按实际写出字节计而非 zip 声明大小；并顺带收口 _zip_paths 逐文件 OSError 吞错。
- 状态：有效（2026-12-17；用户确认排下一批）。

### D-20261212-02 · 漫画元数据接入 infra 三源，MangaDex 保持首选

- 日期：2026-12-12
- 场景：漫画只有 MangaDex + Bangumi 两个来源，禁漫/E-Hentai/nhentai 的作品拿不到标题、简介、标签、分类与封面；infra 已提供这三个源的只读搜索与详情。
- **决定**：新增内置 provider `infracomic`，复用本地 `infra.platforms.comics` 做搜索与作品详情（不下载章节/页面），key 形如 `infracomic:{platform}:{id}`，E-Hentai 把搜索返回的 `raw.token` 编入 key 并在详情回传；COMIC 路由 `mangadex → infracomic → bangumi`。
- **为何**：MangaDex 的作者/别名/状态字段更全，保留首选；infra 补齐三个成人向源且只读，不引入章节下载与正文存储；独立 provider id 让 `provider_for_key` 与设置开关按渠道生效。
- **不选**：把 MangaDex 并入 infra（重复候选、丢字段）；直接抓漫画站点（页面结构、限速与登录成本高）；接入章节下载。
- **落点**：`apps/backend/app/scrape/application/providers/infra_comics.py`、`providers/__init__.py`、`ScrapeSettingsPanel.vue`、`tests/test_infra_comics.py`
- 状态：有效（2026-12-12；infra_comics 6 tests + 相关 11 tests passed；真实搜索 10 条、详情与封面下载成功）。E-Hentai 搜索依赖 infra 上游 selector（`table.itr` 在当前搜索页不存在）返回 0 条，待上游修复。

### D-20261210-01 · 列表省略总数，provider 清单暴露就绪态

- 日期：2026-12-10
- 决策：`GET /library/resources` 默认 `includeTotal=false`，加载更多只靠 `limit+1`；混排页同样按需 count。前端 `useResourcePage` 用 AbortController 取消旧筛选请求。
- provider：`ProviderManifest` 继续作为内核契约；`ScrapeSettingsOut.providerCatalog` 输出 id/支持类型/配置键/启用/就绪（ready/needs_config/disabled），设置页显示状态。
- 门禁：`test_architecture_boundaries.py` 用 `architecture_baseline.json` 锁定 application/api→infrastructure 存量，只允许收紧。
- 证据：`test_library_search_sort.py` 等 56 passed；`test_provider_catalog.py`、`test_settings.py`、`test_architecture_boundaries.py` 18 passed；`pnpm check:desktop` 全绿；build 成功。
- 提交：`0f10207`、`e542f1e`、`3c7d532`。

### D-20261207-02 · 隐私是全局开关，分类可整棵子树隐藏

- 日期：2026-12-07
- 场景：锁定态仍显示“移入隐私库”动作；隐私库被当成侧栏“组织”，分类无法隐藏。
- 决定：隐私是全局解锁状态，不是组织节点；锁定态完全隐藏隐私动作与 `/vault` 菜单入口，工具栏只保留状态按钮。分类新增 `private`（迁移 0077），标记后整棵子树与其中资源在锁定态隐藏；资源 `private` 继续作为单资源开关，有效隐私 = 资源 private 或所属分类祖先 private。
- 落点：`0077_category_privacy.sql`、`resource_query.apply_privacy`、`CategoryService.tree`、`CategoryManageModal`、`CategoryTreePanel`、`ToolBar`、`useInfoPanelActions`。
- 证据：`test_category_privacy.py`、`test_library_workspace.py` 合计 11 passed；`pnpm check:desktop` 全绿。
- 未做：分类隐私不加密，只做可见性；锁定态仍依赖后端进程内状态。

### D-20261207-01 · 元数据渠道以 manifest 描述，外部插件后续子进程隔离

- 日期：2026-12-07
- 场景：音乐/小说/漫画平台众多，硬编码 provider 列表难以逐个适配；设置页也是硬编码开关。
- 决定：内置 provider 先统一 `ProviderManifest`（id/name/version/api_version/resource_types/config_keys/builtin），注册表按资源类型路由；外部插件 v1 采用 manifest + 子进程 JSON-RPC、网络 allowlist、本机密钥加密，不 import 插件代码。
- 落点：`apps/backend/app/scrape/application/providers/manifest.py`、`providers/__init__.py` 的 `provider_manifests()/manifest_for()`；外部宿主未实现。
- 证据：`test_provider_manifests.py` 通过；后续音乐/小说/漫画插件按 manifest 逐个接入。
- 未做：外部插件安装/启停/配置 UI、进程宿主与权限校验。

### D-20261206-08 · 游戏时长由后端轮询自动记录，不依赖详情面板常开

- 日期：2026-12-06
- 场景：游戏启动后只有打开信息栏才会心跳，关闭面板后会话停在 `last_seen_at`，统计时长偏短或为 0。
- 决定：`game_sessions` 表沿用 0057；启动游戏时由 `/game-config/launch` 或 `consumeResource` 创建 `source=launch` 会话；后端 lifespan 启动 `monitor_loop`，每 20 秒检查未结束会话：进程在运行则刷新 `last_seen_at`，进程消失超过 90 秒则按最后心跳关闭；`source=manual` 只由用户手动结束，不参与自动关闭。
- 统计：`GET /library/resources/{id}/game-sessions` 返回 `totalSeconds/currentSeconds/lastEndedAt/sessions`；进行中时长由前端每秒本地累加，避免频繁请求。
- 前端：信息栏游戏卡片显示总时长、本次时长、游玩次数、最近开始/结束、最近 5 次记录，并提供「开始本次游玩 / 结束本次游玩」。
- 证据：`test_game_sessions.py` 7 passed（含轮询关闭/心跳保持/实时 currentSeconds）；`test_game_saves.py` 5 passed；`pnpm check:desktop` 全绿。
- 落点：`apps/backend/app/library/api/game_sessions.py`、`apps/backend/app/library/api/game_saves.py`、`apps/backend/app/main.py`、`apps/desktop/src/renderer/src/hooks/useGameStats.ts`、`apps/desktop/src/renderer/src/components/InfoPanel/GameStats.vue`。

### D-20261206-07 · AI 助手增加 search_library / resource_detail 两个只读工具

- `assistant_tools.py` 新增 `search_library(query,type?,limit?)` 与 `resource_detail(resource_id)`；两者只读 SQLite，失败返回 JSON 错误体交给模型继续组织回答。
- 搜索只查 active 资源，标题 LIKE，类型可选，上限 20；详情返回标题/类型/简介/标签/文件数，已删除或不存在统一「资源不存在」。
- 测试 `apps/backend/tests/test_assistant_tools.py` 4 passed；破坏性工具（如批量删除）仍不做，后续需要确认协议再开。
- `find_similar` 暂不做：相似度依赖向量索引，当前 AI 未配置时无结果，留给 AI 工具独立批次。

### D-20261206-06 · MOBI/AZW3 通过 Calibre ebook-convert 转换后解析

- 不新增 Python 依赖：`parse_novel` 检测 `.mobi/.azw3`，用 `shutil.which('ebook-convert')` 找 Calibre，转成临时 EPUB 后复用现有 EPUB 解析。
- 未安装 Calibre 时抛 `ValueError`（提示安装并加入 PATH），接口层返回 422；转换超时 120 秒，超过或非零退出返回带 stderr 末行的 422。
- 测试 `test_novels.py::test_mobi_requires_calibre` 覆盖缺少转换器场景；真实 MOBI 转换依赖本机 Calibre，不写入自动化测试。

### D-20261206-05 · 界面视觉方向定为「编目台」

- 日期：2026-12-06
- 场景：Naive 默认控件与自绘壳层语言不一；现有浅色/深色令牌只有一套中性灰，缺少选中/焦点/抬升层级。
- 决定：采用方向 A「编目台」；暖中性纸底、墨色文字、钴蓝索引、细线分层、5 列网格；保留三栏骨架与现有信息架构。
- 落地：先 tokens（浅/深）与 Naive 组件 overrides，再改壳层、筛选条、资源卡片、信息栏；逐页迁移，不一次性重写。
- 不做：新功能/新路由/在线字体/整套 UI kit/大动画；B、C 只保留对比稿。
- 落点：`ui/styles/tokens.css`、`ui/themes/{default,dark}.css`、`ui/theme/applyTheme.ts`、`ui/styles/components.css`、`components/Card`、`ui/layouts/*`、`docs/requirements/features/ui-visual-refresh/`。
- 状态：生效（2026-12-06，方向已确认，实施中）。

### D-20261206-04 · GitHub 打包第二层失败：CI 的 8.3 短路径与缺失的提示词种子数据

- 日期：2026-12-06
- 问题：CRLF 修复后 v0.4.3 的 Release Windows 仍失败，Release 步骤在「后端测试」阶段退出；日志 13 failed / 692 passed。
- 两类根因：
  - Windows runner 的 `tempfile` 返回 `C:\Users\RUNNER~1\...` 短路径，应用内 `Path.resolve()` 返回 `C:\Users\runneradmin\...` 长路径；测试用 `relative_to`/字符串比较，导致 `ValueError: ... is not in the subpath of ...`（test_series_ingest、test_import_rules_e2e、test_library_covers、test_relocate、test_health_fix）。
  - `apps/backend/app/prompts/data/*.json` 被 `.gitignore` 的 `data/` 规则排除，CI checkout 没有种子数据，`test_prompts` 期望 20+ 分类/1401 角色等全部为 0。
- 结论：测试统一对 `TemporaryDirectory` 根做 `Path(...).resolve()`；`.gitignore` 增加 `!apps/backend/app/prompts/data/` 与 `!apps/backend/app/prompts/data/*.json`，把 15 个 JSON 种子一起提交（约 2 MB），保证 CI 打包与本地一致。
- 证据：本地复跑 6 个失败文件 77 passed；全量待复跑；CI 失败日志末尾 `13 failed, 692 passed ... 3250.45s`。
- 预防：CI 失败先抓 job log 定位到具体测试/步骤；新增测试涉及临时路径时统一 resolve；运行时种子数据必须入库或由流水线显式生成。新增 `pnpm preflight:ci`（CRLF/index、提示词数据、backend.spec、SUBST 短路径 6 个测试）；发版前先在 GitHub Actions 手动触发 Release Windows 做 dry-run，再打 tag。
- 结果：提交 `ba10c71`、tag v0.4.3 移至该提交后，Release Windows run 47616328543 成功（57m47s），产物 setup 267,071,017 B、zip 347,701,744 B 已上传 GitHub Release；提示词数据随 `backend.spec` 的 datas 进入冻结后端。
### D-20261206-03 · GitHub Actions 打包失败的固定根因：Windows checkout 的 CRLF

- 日期：2026-12-06
- 问题：v0.4.2/v0.4.3 的 Release Windows 均失败；日志显示 `eslint` 报 65,759 个 `Delete ␍`，卡在 `desktop@0.4.3 lint`，不是打包工具或签名问题。
- 根因：仓库没有 `.gitattributes`，GitHub Actions 的 windows-latest 默认 `core.autocrlf=true`，checkout 把 LF 转成 CRLF；Prettier 配置 `endOfLine: lf` 与 ESLint `prettier/prettier` 因此全量报错。本地 `core.autocrlf=false`，所以本地门禁通过。
- 结论：新增根 `.gitattributes`（`* text=auto eol=lf`，`*.ps1/*.bat/*.cmd` 为 CRLF，二进制标记 binary）；release workflow 在 checkout 后加 `Normalize line endings`（`git config --global core.autocrlf false` + `git checkout-index -a -f`）；coding-conventions 增加换行符规则。
- 证据：失败 run 47564494526，job log 末尾 `✖ 65759 problems`；修复后需重跑 release workflow 验证。
- 预防：以后新增 CI 失败先下载 job log 定位步骤，不凭猜测重跑；发布 tag 只在流水线绿后保留。
### D-20261206-02 · P1 深度批次：人物资料 UI、合集描述、AI 工具/流式、库健康修复、RAW 识别

- 日期：2026-12-06
- 问题：人物资料只有后端；合集只能改名；AI 助手无历史/工具/流式且未配置也显示入口；库健康只读；HEIC 提示未覆盖 RAW。
- 结论：
  - 人物资料复用 `person_profiles` 表，`PersonDetail` 接入 `PersonProfileModal`（头像/简介/链接）。
  - 合集重命名弹窗同时编辑描述，`PATCH /library/collections/{id}` 传 title+description。
  - AI 助手：迁移 `0066_assistant_history.sql`（保留最近 200 条）；`/ai/assistant/{chat,stream,history,settings}`；OpenAI/Ollama 工具调用（library_stats/recent_resources），服务端不支持 tools 时退回普通回复；前端 SSE 流式、历史加载/清空，未配置模型时隐藏入口。
  - 库健康：`POST /library/health/fix`（missing_cover/unscraped，dry_run、按 id 过滤）与 `GET /library/health/issues/{key}`；前端卡片「批量修复」+「查看全部」跳转。
  - RAW：`isLikelyUnsupportedInlineFormat` 覆盖 arw/cr2/cr3/nef/dng/raf/orf/rw2/pef/srw，提示改为 HEIC/RAW。
- 落点：`api/assistant.py`、`assistant_history.py`、`assistant_tools.py`、`assistant_llm.py`、`api/health.py`、`PersonProfileModal`、`Health`、`AssistantChatModal`、`ToolBar`。
- 证据：定向 `test_ai_assistant* + test_health_fix + test_library_health` 19 passed；`pnpm check:desktop` 全绿（59 tests、openapi 14490 行）；全量后端 **707 passed + 21 subtests**（1369s）。
- 未做：电影手验、小说联动/MOBI/AZW3/OCR/批注/清理预览、RAW 解码、特典批量/筛选/元数据、系列统一元数据编辑。

### D-20261206-01 · P1 内容深度：内嵌歌词、连拍堆叠、人物资料与隐私分支合并

- 日期：2026-12-06
- 问题：0.4.1 后仍有内容深度缺口：音乐只有 sidecar 歌词、图片没有连拍归组、人物只有名称/关联、隐私分支未进主线。
- 结论：合并 `feat/privacy-vault`（迁移重号 0064）；歌词接口在 sidecar 缺失时读 ID3 USLT / FLAC VORBIS `LYRICS` / MP4 `©lyr`（新增 `source` 字段，前端无时间戳时按纯文本渲染）；新增 `GET /library/photos/bursts`（按拍摄时间 ≤2s 分组，limit 1–200，返回组与缩略图）；新增 `person_profiles`（迁移 0065，GET/PUT `/library/persons/{id}/profile`）。
- 落点：`api/lyrics.py`、`api/photo_bursts.py`、`api/person_profiles.py`、`requirements.txt`（mutagen、pypdf）、`PhotoBurstsPanel/Trigger`、`usePhotoBursts`、`PersonDetail`（已有资料头）。
- 证据：`test_lyrics.py` 10、`test_photo_bursts.py` 10、`test_person_profiles.py` 4 passed；`pnpm check:desktop` 全绿（59 tests、openapi 14194 行）。
- 未做：AI 工具/持久化/流式、库健康批量修复、电影类型手验、人物资料前端弹窗（复用现有编辑器）。

### D-20261205-24 · 分区可见性从编译期常量改为设置页开关

- 日期：2026-12-05
- 问题：`HIDDEN_SECTIONS` 是写死的 TS 常量，隐藏哪些资源类型只能改代码再重启，用户没法自己关掉用不到的类型。
- 结论：改为界面持久化 store `sectionVisibility`（localStorage 存 `hiddenTypes`，默认仍是 `av/comic/game/model`）；设置弹窗新增「界面」标签，逐类型开关 + 恢复默认；菜单、路由守卫、类型页、首页概览卡、导入向导统一读这个 store，`domain/visibility.ts` 只留纯谓词 `isSectionHidden(path, hiddenSections)`。
- 落点：`application/stores/sectionVisibility.ts`、`components/SettingsModal/InterfaceSettingsPanel.vue`、`domain/menu.ts`、`router/index.ts`、`hooks/useLibraryWorkspace.ts`、`hooks/useHomeOverview.ts`、`components/ImportWizard`。
- 证据：`typecheck`/`lint`/`desktop test` 通过；`i18n:auto` 已同步。
- 未做：不动后端/DB；能力表 `planned` 状态仍然决定类型不可用。

### D-20261205-23 · 隐私库改为「隐藏已导入资源」+ 后端密码闸门

- 日期：2026-12-05
- 问题：原隐私库是独立的加密副本库（Electron 侧 scrypt + AES-GCM 文件），资源要再导入一份、解锁后也只能在隐私页看；用户要的是「把库里已有的东西藏起来，解锁后回原来的库看」。
- 结论：删掉整条加密副本链路（`privateVault.ts` / `vaultIpc.ts` / preload `vault` / 主进程锁定钩子）；资源加 `private` 标志（迁移 0064，合并后避开 0061 冲突），密码只存 scrypt 派生值到 settings KV `privacy`；锁定态下列表/统计/作者/人物/AI 检索/合集成员统一 `private = 0`，解锁态不过滤；新增 `/library/privacy`（state、password、unlock、lock、resources），批量动作加 `hide`/`unhide`，复用批量栏。
- 落点：`0064_private_resources.sql`、`infrastructure/privacy_gate.py`、`application/privacy.py`、`api/privacy.py`、`resource_query.apply_privacy`、`use_cases.batch`、`views/Vault`、`ToolBar/BatchBar`、`stores/privacy.ts`。
- 证据：`test_privacy_vault.py` 11 passed；类型重新生成后 `typecheck`/`lint`/`desktop test` 通过。
- 未做：解锁态只在后端进程内，后端重启即回锁定；没有多用户/远程解锁。

### D-20261205-22 · 小说原生阅读、双模式与清理规则集

- 日期：2026-12-05
- 问题：文本提取会丢 EPUB/PDF 版式；下载站页眉页脚混入正文；替换/编辑缺少统一审计。
- 结论：阅读器改为「原版 + 文本」双模式：PDF 用 Chromium 内置 viewer（iframe + `#page=`），EPUB 用 epub.js 渲染原格式（禁脚本/远程资源，CFI 定位）；文本模式保留分章、搜索、改写。新增 `novel_rules`（可配置正则、内置 5 条下载站清理规则、命中统计）、`novel_progress`（mode + locator_type + locator + percent，PDF 页码/EPUB CFI/文本章节）、`novel_edit_log`（保存/恢复审计）；`read_novel` 先应用规则再叠加章节覆盖层，规则可预览。
- 落点：`shared/db/migrations/0062_novel_reader.sql`、`library/api/novel_common.py`、`novel_rules.py`、`novel_progress.py`、`novels.py`、`components/NovelNativeViewer`、`NovelRulesDrawer`、`NovelReaderSettings`、`NovelReaderSearch`、`NovelParseRules`、`hooks/useNovelReader.ts`。
- 证据：`test_novels.py` + `test_novel_reader.py` 12 passed；`check:desktop` 全绿（60 tests、openapi 13625 行）；迁移 0062 已应用到开发库，内置规则 5 条。
- 未做：PDF 批注/扫描版 OCR、EPUB CFI 精确回填到章节、MOBI/AZW3；原生模式下的搜索/替换仅文本模式可用。

### D-20261205-21 · 小说改写持久化、PDF、纯阅读窗口与浏览器书签直导

- 日期：2026-12-05
- 问题：章节编辑/替换只在会话内；PDF 无法阅读；独立窗口仍是完整工作台；书签需先导出再导入。
- 结论：新增 `novel_chapter_edits` 覆盖层（迁移 0061，按 resource+chapter 唯一），`PUT/DELETE /library/resources/{rid}/novel/chapters/{index}` 保存/恢复原文；阅读页改为「保存后写入书库」并保留「恢复原文」。PDF 用 `pypdf` 按页提取（无文本层报错）；`NOVEL_EXTENSIONS` 已含 `.pdf`。独立窗口 URL 带 `?reader=1`，`App.vue` 只渲染阅读器，不挂顶栏/侧栏/元数据面板。左侧菜单支持折叠、拖宽（160–360）与滚动，宽度/折叠状态存 localStorage。书签新增 `GET /library/bookmarks/browser-sources` 与 `POST /library/bookmarks/browser-import`，直接读 Chrome/Edge/Brave 的 `Bookmarks` JSON 与 Firefox `places.sqlite`（复制到临时目录再查，不改浏览器数据），前端弹窗选择配置导入。
- 落点：`shared/db/migrations/0061_novel_chapter_edits.sql`、`library/api/novels.py`、`library/application/novels.py`、`library/application/bookmark_sources.py`、`library/api/bookmarks.py`、`views/NovelReader/index.vue`、`views/Bookmarks/index.vue`、`ui/layouts/MenuBar/index.vue`、`App.vue`、`main/index.ts`。
- 证据：`test_novels.py` 7 passed、`test_bookmarks.py` 3 passed；`check:desktop` 全绿（60 tests、openapi 13153 行）。
- 未做：PDF 扫描版 OCR、跨章节批量替换、书签导入去重按 URL（保留）。

### D-20261205-20 · 小说阅读器补全 + 书签导入导出

- 日期：2026-12-05
- 问题：阅读器缺搜索/替换/编辑/样式/翻页/独立窗口；上一/下一章置灰；书签 404，且只能逐条添加、不能从浏览器迁移。
- 结论：阅读器改为 `chapters` 单一真源，上一/下一章按实际章节夹取并在切换后重置正文滚动；补滚动/翻页模式、字号/行距/字体/主题/版心（localStorage）、全书搜索、本章替换、本章编辑（仅会话内生效）、独立窗口；书签 URL 放宽到 HTTP(S)，新增 `POST /library/bookmarks/import`（按 URL 去重）与前端 Netscape HTML/JSON 导入、HTML/JSON 导出。
- 落点：`views/NovelReader/index.vue`、`domain/bookmarks.ts`、`infrastructure/http/bookmarks.ts`、`hooks/useBookmarks.ts`、`views/Bookmarks/index.vue`、`library/api/bookmarks.py`、`library/infrastructure/bookmarks.py`。
- 证据：`test_bookmarks.py` 2 passed、`test_novels.py` 5 passed；`check:desktop` 全绿（60 tests、openapi 12948 行）。
- 未做：MOBI/AZW3、第三方阅读引擎、跨章节替换；书签去重按 URL 而非标题。

### D-20261205-19 · 图片元数据：ICC/色彩空间/主色入库

- 日期：2026-12-05
- 问题：图片详情只有 EXIF 拍摄参数，没有 ICC/色彩空间/主色；路线图要求图片深度。
- 结论：files 增 `icc_profile`/`color_space`/`dominant_color`（迁移 0058，避开已发布的 0057）；导入探测用 Pillow 读 ICC 描述、`image.mode`、量化主色（#rrggbb）；详情信息栏显示主色块与「ICC · 模式」。
- 落点：`shared/db/migrations/0058_image_metadata.sql`、`library/application/media_probe.py`、`import_service.py`、`repositories_resources.py`、`repositories_common.py`、`domain/models.py`、`InfoPanelDetailTab.vue`。
- 证据：`test_image_metadata.py` 3 passed；`check:desktop` 全绿（59 tests、openapi 12557 行）。
- 未做：连拍堆叠、双图对比、RAW；旧图不回填。

### D-20261205-18 · AI 助手：可配置模型 + 离线兜底

- 日期：2026-12-05
- 问题：路线图要求 AI 助手，但本机不保证有可用的 Ollama/OpenAI 服务。
- 结论：配置存 `ai_preferences.assistant_config`（provider/base_url/model/api_key），不新增迁移；调用 Ollama `/api/chat` 或 OpenAI 兼容 `/chat/completions`，失败返回内置说明并标 `fallback`；顶栏 AI 菜单入口，设置 → AI 助手可改模型。
- 落点：后端 `app/ai/application/assistant.py`、`app/ai/api/router.py`；前端 `infrastructure/http/assistant.ts`、`hooks/useAssistant.ts`、`components/AssistantChatModal`、`SettingsModal/AssistantSettingsPanel`、`ToolBar`。
- 证据：`test_ai_assistant.py` 3 passed；`check:desktop` 全绿（59 tests、openapi 12551 行）。
- 未做：工具调用、对话持久化、流式输出。

### D-20261205-01 · 设计令牌门禁、剧集替换、刮削撤销扩展、导入规则扩展、近重复阈值

- 日期：2026-12-05
- 问题：设计系统只有文档，代码仍大量裸 hex/px 且回退值过期；剧集只能追加/移除，不能改集号或换文件；刮削撤销只回 title/synopsis；导入忽略规则只有 pattern+最小字节；近重复扫描阈值固定 8、无批量动作；封面更换仍整页刷新。
- 结论：新增 `scripts/check-design-tokens.mjs` 与基线，`check:desktop` 纳入门禁；剧集支持 `PATCH` 改季/集与 `POST .../replace`（sha256 去重、迁移字幕/进度、保留封面、删旧文件）；刮削撤销快照扩到 tags/cover（旧封面保留为 `cover_previous`）且只回滚未被手改的字段，季与作品级隔离，前端 30 秒可撤销提示；忽略规则支持扩展名与最大深度，preview 返回 `ignored[]` 原因；近重复阈值 4–16、批量保留/回收站；封面变更改单行 patch。
- 落点：`scripts/check-design-tokens.mjs`、`scripts/design-tokens-baseline.json`、`library/api/episode_edit.py`、`scrape/application/text_undo.py`、`library/application/import_rules.py`、`ai/api/router.py`、`useInfoPanelDraft.ts`、`components/ImportWizard/ImportRulesPanel.vue`、`components/AI/DuplicateScan.vue`、`components/ScrapeConfirmQueue/index.vue`。
- 证据：`pnpm check:desktop` 全绿（56 tests、openapi 10618 行）；后端定向 33/27/18/9 passed；全量 pytest 582 passed + 20 subtests（15:19）。
- 未做：图片评估指标未改善（35 条 top1 42.9%，瓶颈在标签 prompt 与词表）；Home 媒体遮罩缺 on-media 令牌；TimelineDetail 未套 sm-page 容器。


### D-20261204-01 · A/B 收尾：导入规则、剧集维护、刮削撤销、时间线分页、FTS

- 日期：2026-12-04
- 问题：导入忽略规则只在预览生效；入库后不能追加/移除剧集；刮削结果不能安全撤销；时间线/地图一次取全量，大库卡顿；搜索用多列 LIKE，5 万资源下线性变慢。
- 结论：忽略规则在 preview、confirmed import、watcher 三条链路统一走 `ImportRules.classify`；剧集维护支持追加（复制进库、sha256 去重、同槽 409）与移除（清理字幕/进度/无人引用封面，只删库内包文件）；刮削撤销只回滚 title/synopsis 且仅当值未被手改；时间线 keyset 分页（`limit`/`cursor`/`hasMore`/`nextCursor`，迁移 0049 索引），前端 500/页 + 虚拟网格；地图按视口 4 参数过滤；搜索迁移 0050 建 FTS5 trigram 外部内容索引 + 触发器，q≥3 走 MATCH，短查询与 tag/category/路径保留 LIKE。
- 证据：后端 560 passed + 16 subtests；桌面 56 tests；`pnpm check:desktop` 全绿；50k 基准首屏 103ms、时间线 1.55s、搜索 449ms（FTS 前 90.8ms→61.9ms @10k）。
- 落点：`library/application/import_rules.py`、`import_service.py`、`watch_bridge.py`、`library/api/episode_edit.py`、`scrape/application/text_undo.py`、`library/application/photos_timeline.py`、`library/infrastructure/repositories_timeline.py`、`library/infrastructure/resource_query.py`、`migrations/0049-0050`、`domain/gridWindow.ts`、`components/PhotoMap/viewport.ts`、`hooks/useTimelinePaging.ts`。
- 未做：无字幕视频转写、文档检索、跨媒体结果历史；FTS 短查询仍全表 LIKE；地图 EXIF 坐标索引待补。

### D-20261129-03 · i18n 键可读、搜索单一真源、重复实现收口

- 日期：2026-11-29
- 问题：i18n 键是 16 位哈希（不可 grep），en.ts 是中文副本，模板仍有硬编码中文；搜索词有 5 个所有者；合集写入、筛选加载、播放器骨架、列表页/详情页/编辑器各有 2-4 份重复；视图可直接依赖 infrastructure/store，且前端类型靠手写镜像后端。
- 结论：1036 个哈希键改为由英文文案派生的可读 camelCase 键（不含点号，避免被 vue-i18n 当路径解析），zh/en 同步；57 处硬编码中文抽为 `hardcodedA/B/C` 前缀 key；搜索词唯一写入 `browseQuery.setQuery`，ToolBar/Search/BrowseControls 只派生；重复实现合并为 `useEntityOptions`、`useOverlayEscape`、`usePlayerResource`、`useSavedViewCards`、`useSavedViewDetail`、`useEntityEditor` 与 `EntityEditorModal`、`SavedViewGrid`，合集写入收口到 `ensureCollection`/`addResourceIds`；新增分层边界与 OpenAPI 类型门禁。
- 落点：`apps/desktop/src/locales/*`、`domain`/`hooks` 新增文件、`browseQuery.ts`、`ToolBar`、`views/Search`、`BrowseControls`、`infrastructure/http/collections.ts`、`scripts/check-import-boundaries.mjs`、`scripts/gen-api-types.mjs`。
- 证据：typecheck、lint 0/0、29 tests、build、format:check、file-size、sfc-blocks、i18n-usage、openapi:check、import-boundaries 均通过。
- 未做：播放器舞台内核与 imageViewer/audioPlayer store 合并放第二阶段；相对路径 import 不扫描；en 译文为机器初翻，需母语校对。

### D-20261129-02 · 导航改为类型优先，类型能力由一张表派生

- 日期：2026-11-29
- 问题：一级导航按「浏览/视图/组织/工具」的功能轴组织，类型只能进资源库后再切页签；`/characters`、`/persons`、`/timelines`、`/maps` 是全局页面，没有类型上下文；能力差异散在 6 处白名单。
- 结论：一级导航改为「资源库（九类）+ 组织（合集/搜索/回收站）+ 工具（AI/提示词）」；角色/人物/时间线/地图改为类型内入口（`/library/:type/...`），实体仍全局存；合集保持跨类型；时间线/地图只服务 image/video。
- 能力表：`apps/desktop/src/renderer/src/domain/capabilities.ts` 声明每类型 `status / nav / relations / ai`，菜单与类型内入口从表派生；`status=adapting` 的菜单项禁用，`planned` 不出现。
- 兼容：旧列表路径保留可访问、不进菜单；详情页深链不断；`/photos` 与 legacy 类型路径保留重定向。
- 落点：`domain/capabilities.ts`、`domain/menu.ts`、`router/route.ts`、`views/LibraryWorkspace`、`views/{Characters,Persons,Timelines,Maps}`、`docs/requirements/features/ia-v2/设计.md`。
- 证据：typecheck / lint / 29 tests / build / file-size / sfc-blocks / i18n-usage 通过；后端 489 passed（含新增类型过滤用例）。
- 暂缓：后端挂接校验、InfoPanel 选择器收窄、漫画阅读器、work_directory、旧列表路径下线。

### D-20261129-01 · 图片刮削不做并移除，AV 刮削在接入前标记「未接入」

- 日期：2026-11-29
- 问题：刮削白名单三处不一致（后端 providers 含 IMAGE、ToolBar 只留 video/anime、`domain/scrape.ts` 又给 AV 声明 provider）；图片刮削长期没有专用适配器，产品上已无必要；AV 没有适配器，批量刮削必失败，容易被当成回归。
- 结论：图片刮削**不做**——移除图片专用 provider、入口与相关测试；通用 Open Graph 页面抓取是否保留由后续清理决定。AV 刮削标**「未接入」**——入口禁用或隐藏并给「尚未接入」文案，不再把资源送进队列后报错。刮削的承诺范围收敛为「视频 + 番剧」。
- 落点：`apps/backend/app/scrape/application/providers/__init__.py`、`apps/desktop/src/renderer/src/ui/layouts/ToolBar/index.vue`、`apps/desktop/src/renderer/src/domain/scrape.ts`、`docs/requirements/by-area/metadata-and-scraping.md`。
- 不做：不新增图片适配器；不把 AV 刮削报错当回归；本次只记录方向，不动已入库资源的刮削字段。

### D-20261128-02 · 格式统一走 Prettier，i18n 边界用清单 + 门禁守住

- 日期：2026-11-28
- 问题：i18n 自动转换顺带用另一套打印风格改了 94 个文件；保存格式化与仓库原有风格（无分号、单引号、100 列）不一致，模板也被重排过。
- 结论：`.prettierrc.json` 作为唯一格式来源（`semi: false` / `singleQuote` / `printWidth: 100` / LF）；ESLint 关闭版式规则并接入 `prettier/prettier`，保存时走 `source.fixAll.eslint`；改完文件必须跑 `pnpm --filter desktop format`。
- i18n 边界：`apps/desktop/i18n-auto.config.mjs` 声明哪些文件不能出现 `useI18n`（主进程、preload、渲染进程非组件目录、测试）；`scripts/check-i18n-usage.mjs` 按清单检查并接入发布门禁。转换器官方 CLI 不认这份清单，禁止直接跑。
- 回归教训：转换器除注入外还会重排模板（`v-for` 丢 `index`）与在 `defineProps` 默认值里调用 `t()`；再跑转换后必须跑 typecheck/test。
- 落点：`.prettierrc.json`、`apps/desktop/eslint.config.mjs`、`apps/desktop/i18n-auto.config.mjs`、`scripts/check-i18n-usage.mjs`。
- 证据：`format:check`、`lint`（0 error 0 warning）、`check:i18n-usage`、`check:sfc-blocks` 通过。

### D-20261128-01 · i18n 只在组件里用 `useI18n()`，模块与主进程走各自的 `t`

- 日期：2026-11-28
- 问题：`vue-i18n-auto-plugin` 把 `import { useI18n }` + `const { t } = useI18n()` 注入到 27 个非组件 `.ts`（含 Electron 主进程）。`useI18n()` 只能在组件 `setup()` 内调用，主进程模块一加载就抛错，`pnpm dev` 直接起不来。
- 结论：渲染进程只保留一个实例 `src/renderer/src/i18n.ts`（`createI18n` + 导出全局 `t`），`main.ts` 复用它；非组件模块 `import { t } from '@/i18n'`；组件里仍用 `useI18n()`（必须在 `<script setup>` 顶层）。
- 主进程：不引入 vue-i18n（不要把 Vue 打进主进程），用 `src/main/i18n.ts` 的纯函数 `t`，读同一份 `src/locales/*`，只做 `{name}` 插值。
- 禁止：`.ts` 模块顶层调用 `useI18n()`；把 `t()` 写进 `defineProps` 的默认值（会被提升出 setup，编译期报错，`EmptyGuide` 已改为 computed 兜底）。
- 自动转换回归：`views/AI` 的 fusion 循环被丢了 `index`（typecheck 抓到）；`EmptyGuide` 默认值引用 `t()`（build 抓到）。再跑自动转换插件要逐项复核模板。
- 落点：`src/renderer/src/i18n.ts`、`src/main/i18n.ts`、`main.ts`、`tsconfig.web.json`。
- 证据：typecheck / lint / 29 tests / build / sfc-blocks 通过；隔离 user-data 启动构建产物，后端 ready、渲染进程正常取数。

### D-20261122-01 · 番剧刮削以「季」为一等目标，作品级档案同步第 1 季

- 日期：2026-11-22
- 问题：番剧刮削三处断裂——季弹窗没有确认面板（只有候选 + 使用）；`/scrape/jobs/{id}/select` 丢掉 `season`，把季数据写到作品上；季的 `catalog/cover/synopsis` 没进 `SeriesSeason`，被 Pydantic 静默丢弃，界面永远「未刮」。
- 结论：`scrape_jobs.season` 记录目标；`select` / `preview` / `latest-job` 按 `(resource, season)` 区分；`seasons` 增加 `scraped_source` / `last_scraped_at`；季封面用独立 role `season_cover` 并走 `library_root`；季刮削复用同一确认面板（候选 + 预览 + 字段勾选 + 封面），不再单独维护一套弹窗。
- B 规则：作品级刮削写 `resources`，并在第 1 季**没有自有档案**时把 catalog/简介同步到第 1 季；季面板在季无档案时回退展示作品级档案并标注。
- 搜索：番剧允许改搜索词；贴 `bgm.tv/subject/N` 或 `bangumi:N` 直取；蜜柑标题取 `an-text[title]`、海报取 `data-src`；Bangumi 候选相关度按命中顺序，不再用 subject id。
- 不改：不按季拆资源（一个目录仍是一部作品）；季上没有作者/标签列。
- 落点：`0040_season_scrape.sql`、`scrape/api/router.py`、`scrape/application/{jobs,apply}.py`、`SeasonScrape` → `ScrapeConfirmQueue`、`SeasonPanel`。
- 证据：后端 486 passed；新增 `test_scrape_season_target.py`、`test_scrape_provider_parse.py`；typecheck / lint / build / 文件规模通过。

### D-20261110-01 · 提示词按「存档=资源、工作台=工具」定位，统一抽象暂缓

- 日期：2026-11-10
- 问题：提示词工作台加入后，「一条提示词存档」该算资源还是工具？若算资源，是否要并入
  `resources`？
- 结论：**分层看待**——`prompt_saves`（一条存档）按资源语义建模（独立 id、收藏、标签、
  预览图、可导出），工作台与内置库属于工具/参考数据；但**暂不并入 `resources` 表**，
  也不做全局搜索、关联作品、导出。
- 理由：`resources` 是文件中心（files / 播放 / 季集 / 导入），提示词没有文件，硬塞会污染
  导入、刮削与播放的查询。
- 延期条件：等**非实体资源**（网站收藏、笔记等）开始接入时，一并设计统一的资源抽象
  （实体文件 / 非实体条目），再回头迁移 `prompt_saves`。
- 现状：`prompt_saves` 已有 id、favorite、`prompt_save_tags`、`image_data`、`resource_id`
  预留列；检索仅限提示词模块内。

### D-20261031-01 · 元数据挂到「季」，不拆资源

- 日期：2026-10-31
- 问题：一个文件夹里常有 S1、S2、多个 OVA，但站点上每季/每个 OVA 是独立条目；
  元数据原先只挂在资源上，多季只能选一条，集数校验必然不符。
- 结论：`seasons` 增加 `catalog_json` 与 `cover_file_id`，刮削可指定 `season`，
  只写那一季；`resources.catalog` 保留为主作品（通常第 1 季）。
- 取舍：不按作品拆资源——保留「一个文件夹一部作品」的浏览与导入模型，改动集中在刮削与展示。
- 现状：按季写入与季封面已落地（448a630）；HTTP 层漏传 `season`、季字段未进 API 的问题见 `D-20261122-01`。

### D-20261029-01 · 开启 AI 时由模型主导导入结构与标题

- 日期：2026-10-29
- 结论：`smart_import_ai` 开启时，**季/集/特典的拆分由模型决定**（`series_plan_ai`），
  标题清洗同样由模型主导；规则层只做校验与落盘，模型不可用或结果不合法才退回规则。
- 理由：规则无法穷举发布组命名（`Sekai II`、`Music01`、`GNCA-021002`），
  结构判错会让整目录导入直接失败（`duplicate_episode`）。
- 边界：模型只能给**已存在的文件**打标签，不能改名/增删；校验不通过整份丢弃。

### D-20261025-02 · 智能导入是「建议层」，不是自动跑 AI

- 日期：2026-10-25
- 场景：用户提「导入时分析是否需要 AI 介入」，展开后真实诉求是改名清洗 + 分类建议 + 自己选择是否采纳
- **决定**：智能导入 = 按类型注册的**导入动作** → 产出**带置信度与理由**的建议 → 落库 → 用户审阅采纳/忽略；`ai` 只是建议来源之一。**S1 不依赖任何模型**。源名称落 `resources.source_name`（迁移 `0032`）；规则优先、CLIP 兜底；目录名优先于文件名；分档 `≥0.85` 默认勾选、`0.5–0.85` 展示不勾、`<0.5` 折叠。审阅在向导内与「待审阅」面板**两处都可**，但导入任务不暂停
- **为何**：用户要的是「可解释的候选」而不是黑箱自动执行；没有理由的建议不展示，清洗只改库内标题不动磁盘文件名
- **不选**：导入时自动执行 VLM；建议放内存（关掉向导即丢）；塞 `resources.extra`
- **落点**：`docs/requirements/features/smart-import/{需求,实现方案}.md`
- 状态：有效（L1 定稿、S1 L3 已出，待实现）

### D-20261025-01 · 图片库阶段手验通过；进入视频阶段并定切片

- 日期：2026-10-25
- 场景：`facts.md` 长期挂着 9 处「待手验」；用户已在真实 Electron 中完成全量手验；图片管理收口，下一步做视频
- **决定**：图片库阶段**验收通过**（启动/导入/浏览/查看器/时间线/地图/合集/角色/回收站/设置/刮削/AI 检索，T10–T16 一并过）；视频阶段收用户确认的 5 块范围（播放进度与续播、播放器体验、字幕管理、视频专属筛选维度、刮削增强），但**拆成 S1→S2→S3 纵向切片**推进；播放进度落**新迁移 `0031`**，不用 `extra` 也不用前端本地存储
- **为何**：手验已过就该从基线撤掉「待手验」，否则后续判断都建在过期前提上；5 块一次实现违反纵向切片，且 S1 单独就能喂饱「继续观看」
- **不选**：把 5 块并成一次提交；进度存 `extra` 或 localStorage（换机即丢、后端统计拿不到）
- **落点**：`docs/product/facts.md`、`docs/requirements/by-type/anime.md`、`docs/requirements/features/video-management/需求.md`
- 状态：有效（文档已更新；S1 待 L3 方案）

### D-20260927-06 · 平台债 D2/D4 口径：媒体豁免 + 空 token 放行

- 日期：2026-09-27
- 场景：批次 3 的 Q1–Q5 —— token 校验与导入事件循环的实现口径
- **决定**：**Q1** token 为空 = 未启用鉴权（启动打 `WARN`；Electron 路径始终注入 token，故发布态始终校验）。**Q2** 媒体端点走**豁免**：`*/content` 与 `/scrape/proxy-image` 免请求头。**Q3** 既有 159 项测试不改造，另建 `test_auth.py`。**Q4** 只补齐 `to_thread` + 核对表，导入搬进程另立项。**Q5** 不写进 baseline 常规验收，改为「线程探针」确定性单测 + 手验顺带看。
- **为何**：`img`/`video`/`model-viewer` 无法带请求头，豁免是唯一不改前端媒体主路径的方案；空 token 放行保住 `pnpm backend:start` 手测与既有测试；线程探针（断言调用线程 ≠ 事件循环线程）比计时更快更可证。
- **不选**：fail-closed（裸跑后端与既有测试会全 401）；前端取 blob；签名 URL；本刀把导入搬进独立进程。
- **落点**：`openspec/changes/platform-debt/`；`shared/middleware/auth.py`、`shared/constants.py`、`shared/config.py`；`tests/test_auth.py`、`tests/test_import_concurrency.py`
- 状态：有效（D2/D4 已落地；文件流豁免与空 token 语义可随时单点改回 fail-closed）

> 补充（同日）：CORS 预检 `OPTIONS` 必须放行，且 **CORS 中间件注册在最外层**，否则预检被 401、401 响应又缺 CORS 头，渲染进程只会看到 `Network Error`。踩坑记录见 `docs/经验总结/05-CORS跨域配置.md`。

### D-20260927-05 · WCH 定稿：模型以 3D 为主

- 日期：2026-09-27
- 场景：`work-consumption-hub` 的 4 个开放问题阻碍定稿；其主体已编码待手验
- **决定**：`model` 类型以 **3D（gltf/glb，已内嵌预览）** 为准；AI 权重（safetensors/ckpt）不并入，留给 P5「模型管理」。待办/备注**仅应用内**存储，不导出、不同步外部笔记。**不改仓库名**。M7/M8 顺序问题**失效**（已同批完成）。
- **为何**：`facts.md` 已把模型 A-min 定义为内置 gltf 预览；权重涉及版本/来源/校验，属另一能力；导出属 P6。
- **不选**：权重并入 `model`；待办备注同步 Obsidian/Notion；改产品名；为顺序问题返工。
- **落点**：`work-consumption-hub.md` / `wch-modules.md` / `wch-ui.md`；`todo.md` P5
- 状态：有效（需求已定稿；MS5/MS6 只剩手验）

### D-20260927-04 · quality-and-deploy 拆分定稿：只留主题一条

- 日期：2026-09-27
- 场景：七条意图捆在一份草案里，多数缺可观察的失败与可测验收
- **决定**：**S3 主题**单独立项 `theme-tokens`（补齐令牌覆盖）；**S4 Docker/远程后端冻结为不做**；**S1 设置页、S2 下载/刮削弹层退回观察**（真有问题时按 fix/style 单独立项）；**S5 实现、S6 架构、S7 算法保持 OUT**。
- **为何**：无复现/无指标的「更好」不是验收标准；S4 与「只绑本机、媒体复制在库内、磁力依赖本机 aria2c」三条已拍板冲突，且依赖 token 校验先落地。
- **不选**：七条捆成一次编码；未拍板就加 Dockerfile 或远程后端地址；为「更好」平行另起一套分层。
- **落点**：`docs/requirements/features/quality-and-deploy/需求.md` §7；新需求 `docs/requirements/features/theme-tokens/`
- 状态：有效

### D-20260927-03 · 合集定稿：分组，不是作品

- 日期：2026-09-27
- 场景：`library-collections` 的设计与 4 个开放问题待确认
- **决定**：按 L2 默认全部通过 —— 一条资源可进多个合集、**允许跨类型**、成员**手动 `position` 排序**、封面取第一张仍 active 成员的 `thumbnailPath`（**不落封面文件**）、**软删保留成员行**（恢复后回原位）、`/collections` 进侧栏而 `/collections/:id` 不进。新表 `collections` + `collection_items`，落在现有 `library`，不新建顶层包。
- **为何**：标签不能表达顺序、也不能单独打开成一页；合集是"用户起的一组资源"，必须与系列的季/集结构严格分开。
- **不选**：智能合集/规则引擎；合集嵌套；把合集做成 `ResourceType`；合集自己的刮削、下载、连播；单独上传合集封面。
- **落点**：`docs/requirements/features/library-collections/`
- 状态：有效（需求 + L2 设计已定稿，待 L3）

### D-20260927-02 · 词表治理定稿：统计 + 删除

- 日期：2026-09-27
- 场景：`tag-category-hygiene` 轮次 1 的 6 个开放问题
- **决定**：分类 = **独立受控词表**（Q1，已拍板）；删除仍被引用的词条 = **二次确认后级联摘标**并显示引用数；管理入口 = **设置弹窗新页签**；引用统计**只算 `active`**，删除时提示「回收站中另有 N 条」；提供**「一键清理 0 引用」**（二次确认 + 单事务）；**重命名/合并 OUT，另立项**。
- **为何**：schema 已是 `ON DELETE CASCADE`，删词条天然摘标；0 引用清理是词表治理存在的理由；把回收站算进统计会给用户错误阻力；合并需定大小写/近义/冲突顺序，属另一量级。
- **不选**：禁止删除有引用的词条；管理入口放左侧类型菜单（那是库类型语义）；回收站计入统计；本刀做重命名/合并。
- **落点**：`docs/requirements/features/tag-category-hygiene.md`；路线图 MS4.1
- 状态：有效（需求已定稿，待 L2/L3）

### D-20260927-01 · 放开「常驻文件监视」禁令

- 日期：2026-09-27
- 场景：`apps/backend/app/shared/utils/fileWatcher.py` 草稿做源目录常驻监视，与基线禁止项冲突；用户明确要求保留该能力
- **决定**：放开常驻文件监视禁令。允许对**用户显式添加**的源目录用 watchdog 常驻监视，事件驱动地发现新文件并按类型入库。
- **边界（未放开）**：入库仍是**复制进 owned 包** + sha256 去重；**不把源目录登记为可反复全量重扫的库根**——本次只放开「监视」，没有放开「持久扫描根」。
- **不选**：周期性全库重扫；把源目录当库根持久化；用监视取代导入向导。
- **落点**：需求与 L2 待立项（`docs/requirements/features/<id>/`）；草稿 `shared/utils/fileWatcher.py` 尚未实现（`watchdog` 不在 `requirements.txt`）
- 状态：有效（**方向已放开，实现未立项**）

### D-20260923-06 · 磁力走本机 aria2，HTTP 仍用 httpx

- 日期：2026-09-23
- 场景：MS7 原文要贴 HTTP 和磁力都能进库；第一刀只做了直链
- **决定**：磁力用本机 `aria2c`（PATH 或 `ARIA2C_PATH`），RPC 只听 127.0.0.1。拒绝带直链参数和内网 tracker 的磁力。下完仍复制进视频库。HTTP 直链继续 httpx。
- **为何**：补上原文缺口，又不把已通的直链换成另一套引擎。
- **不选**：内嵌 rqbit；应用自己下载 aria2；HTTP 改走 aria2；磁力搜索。
- **落点**：`docs/requirements/features/download-magnet-aria2/`
- 状态：有效（已编码，待手验）

### D-20260923-05 · 抓取里程碑：图片走页面 Open Graph

- 日期：2026-09-23
- 场景：视频与番剧已能确认回填；完成定义还要求一张图
- **决定**：图片在信息栏填写公网 http(s) 页面链接，读 Open Graph 标题与封面，走同一确认队列。封面下载须过公网校验。导入图片不自动搜索。
- **为何**：没有页面地址就无法猜作品；不靠 SearXNG 也能让一张图跑通获取 → 选候选 → 标题和封面进库。
- **不选**：SearXNG、以图搜图、Pixiv 登录、AV 刮削、远程索引、适配器配置表。
- **落点**：`app/scrape/application/providers/og.py`；信息栏图片输入
- 状态：有效（已编码，待手验）

### D-20260923-04 · 设置第一刀：刮削凭证与备份

- 日期：2026-09-23
- 场景：TMDB Key 只能靠环境变量；库路径与备份无处看
- **决定**：顶栏设置两页签（刮削/系统）。凭证写入 `settings` KV，env 优先且锁定。GET 只给掩码。备份用 SQLite backup API 到 `data/backups/`。不改库根、不上扫描根。
- **为何**：先让刮削能在应用内配 Key，并有可打开的路径与可恢复副本。
- **不选**：四空页签；改 `db_path`；adapters 管理页；主题进设置。
- **落点**：`docs/requirements/features/app-settings-first/`
- 状态：有效（已编码，待手验）

### D-20260923-03 · 再归档四项已确认收口的 change

- 日期：2026-09-23
- 场景：用户确认手验门禁可收口
- **决定**：归档 `app-performance`、`image-viewer-ux`、`fix-image-consume-ui`、`metadata-panel`。查看器占位以「只盖主网格」写入主 spec。`image-consume` 去掉已被取代的左右分栏布局描述。
- **为何**：任务与代码已落地；继续留在进行中列表会挡住下一刀。
- **不选**：把仍差 Electron 手验、用户未点名的 change 一起归档。
- **落点**：`openspec/changes/archive/2026-09-23-*`；主 spec `platform-performance`、`desktop-image-viewer`、`library-resource-metadata`、`desktop-metadata-panel`
- 状态：有效

### D-20260923-02 · 下载第一刀仅 HTTP(S) 直链并复制入库

- 日期：2026-09-23
- 场景：M5 原文要双引擎+磁力，一刀做不完；入库禁止再扫根
- **决定**：`/download` 用 httpx 流式拉 HTTP(S) 视频直链，暂存后走 `ImportService` 进视频库。顶栏抽屉。拒绝磁力/私网。完成后自动入库；sha256 重复挂已有资源。
- **为何**：先闭环「贴链接 → 能播」，引擎与蜜柑后置。
- **不选**：aria2/rqbit/yt-dlp；扫描下载目录；独立下载页；完成后二次确认。
- **落点**：`docs/requirements/features/download-http-ingest/`
- 状态：有效（已编码，待手验）

### D-20260923-01 · 三个早期 change 归档进主 spec

- 日期：2026-09-23
- 场景：用户要求分析需求并对已完成项归档
- **决定**：归档 `align-resource-api`、`assemble-api-routers`、`shell-layout-selection`。任务已全部勾完，不变量已在基线。其余 change 仍有未勾手验或下一刀，不归档。
- **为何**：门禁写明这三个等用户要求后再 archive；继续留在进行中列表会和未完成需求混在一起。
- **不选**：把「代码已写、手验未做」的 change 一并归档。
- **落点**：`openspec/changes/archive/2026-09-23-*`；主 spec `library-resource-api`、`desktop-shell-selection`
- 状态：有效

### D-20260922-03 · 视频增加 B 站渠道；可手填 BV 获取元数据

- 日期：2026-09-22
- 场景：B 站下载件对不上 TMDB；标题里也常常没有 BV
- **决定**：`video` 刮削 = TMDB + B 站公开稿件（不登录）。能解析 BV/av 则直取并排在候选前。信息栏/确认队列可填 BV、av 或视频链接，非空必须能解析否则 400 且 force 新 job。无手填时仍吃标题+文件名。`anime` 不挂 B 站。无 TMDB Key 但 B 站有候选则任务成功。空 `author` 才写 UP。
- **为何**：片源经常是投稿而不是电影；用户知道 BV 时应能直接取，而不是只靠文件名碰运气。
- **不选**：应用内登录；下载原片；批量逐条填 BV；用 B 站替换 TMDB；番剧本刀出 B 站候选。
- **落点**：`docs/requirements/features/bilibili-scrape/`
- 状态：有效（已编码，待手验）

### D-20260922-02 · 简介与评价分列；确认页选封面；站点档案进 catalog

- 日期：2026-09-22
- 场景：Bangumi 确认页不能选封面；`description` 被当作品简介覆盖；已有导入封面刮削后看不见换封面
- **决定**：全类型 Resource 增加 `synopsis`（作品简介）。`description` 只表示用户评价，刮削不改。站点字段写入 `extra.catalog`（`WorkCatalog`：原名/中文名/放送日/平台/集数/站点评分/infobox）。确认弹层预览封面并勾选写入；导入/抽帧封面默认可覆盖；仅 `coverOrigin=user` 需再勾「覆盖我手动指定的封面」。封面 URL 走 `/scrape/proxy-image`，http 升 https。
- **为何**：评价与站点文案混在一起会丢笔记；lain.bgm.tv 直链在 img 里常裂且旧逻辑拒 http。
- **不选**：把 Bangumi 全部 infobox 摊成独立 SQL 列；刮削改用户评价。
- **落点**：`0011_resource_synopsis.sql`；`ScrapeConfirmQueue`；`apply_scrape_detail`
- 状态：有效（已编码）

### D-20260922-01 · 刮削渠道不唯一；番剧 Bangumi 为主、蜜柑为附加

- 日期：2026-09-22
- 场景：用户要求渠道不能唯一；蜜柑计划可作为番剧来源
- **决定**：SearchProvider 按类型返回**列表**。番剧先 Bangumi 再蜜柑（`MIKAN_BASE_URL`，默认 `https://mikanani.kas.pub`）。候选带 `source`；select 按键前缀走对应 provider。蜜柑详情优先解析 bgm.tv 再拉 Bangumi。蜜柑不写种子、不做登录、不进下载模块。
- **为何**：文件名/字幕组标题 TMDB/Bangumi 可能空，蜜柑能补发现；作品简介仍以 Bangumi 为准。
- **不选**：用蜜柑替换 Bangumi；HTML 日历当主库；应用内下磁力。
- **落点**：`providers_for` / `MikanProvider`
- 状态：有效（已编码发现层）

### D-20260919-10 · 元数据第一刀：视频+番剧直连；确认覆盖文案；导入只搜不写

- 日期：2026-09-19
- 场景：`metadata-scrape` 开放问题
- **决定**：本刀只刮 **视频（TMDB）与番剧（Bangumi）**，直连官方 API，不上 SearXNG。人选候选后**覆盖标题和简介**；标签只加不删；`coverOrigin=user` 不换封面。支持批量逐条确认/跳过。导入成功后自动 search，**不回填**，有候选再让人确认。
- **为何**：先打通确认闭环；自动写库会盖掉文件名且打爆 API。
- **不选**：本刀 AV/图片；应用内登录；导入完成即改标题。
- **落点**：`docs/requirements/features/metadata-scrape/`
- 状态：有效（已落地）

### D-20260919-09 · 抓取可演进为远程索引 + 本地落盘；爬虫不进桌面、不自动写库

- 日期：2026-09-19
- 场景：MS3 抓取定位；对照绿管「刮削库」是本地可交换包，网上刮站仍是他们的规划
- **决定**：第一刀仍是本机 FastAPI `/scrape`、用户触发、候选确认后写 Resource。适配器接口必须能换成「远程索引」（自建爬取服务或他人数据包）。远程侧只产出**可落本地的快照**（候选/封面字节），客户端再确认或只填空。爬取进程**单独部署、可定时**，不进 Electron、不与 library 同进程。禁止默认定时把结果写入用户库。
- **为何**：AV 等公开检索差，需要以后能养索引；桌面单机不能当爬虫农场；和封面 `user` 锁定、未选不写库一致。
- **不选**：第一刀就上云爬虫；客户端定时全库刮；绿管式群友 db 交换当第一刀（可作更后的数据包形态）。
- **落点**：`docs/design/00-路线图与里程碑.md` MS3；实现时 SearchProvider 本地/远程可切换
- 状态：有效（方向；未编码）

### D-20260919-08 · 查看器切图与当前列表分页同源

- 日期：2026-09-19
- 场景：`image-viewer-cross-page`
- **决定**：playlist = `useResourcePage.items` 里的图片 id。末张下一张走同一 `loadMore`（keyset 80）。不环绕、不另拉全库 id。封面入口用已绑定列表。bump 关闭查看器。
- **为何**：原先只切已加载 80 张，列表背后已能翻页。
- **不选**：beforeKey、画廊沉浸、查看器自己打 REST。
- **落点**：`docs/requirements/features/image-viewer-cross-page/`
- 状态：有效（已落地）

### D-20260919-07 · 全类型封面自动源收口；不回填

- 日期：2026-09-19
- 场景：`library-covers-complete`
- **决定**：新导入按 手选 > 旁海报/同名图 > 类型专用。EPUB 走 OPF/cover 文件名；PDF 渲首页（pypdfium2）；cbz 抽第一张图；cbr 不抽。旧库不回填。
- **为何**：九种类型卡面策略补齐，列表仍只吃 thumbnailPath。
- **不选**：刮削、3D 截图、unrar、回填。
- **落点**：`docs/requirements/features/library-covers-complete/`
- 状态：有效（已落地）

### D-20260919-05 · 音频新导入抽内嵌封面；EPUB 仍后置

- 日期：2026-09-19
- 场景：`audio-embedded-cover`
- **决定**：PATH 上 ffmpeg 抽第一条附加图流写入包内 cover，`coverOrigin=embedded`。无图/无 ffmpeg 不挡导入。不回填、不写回文件、不加 mutagen。EPUB 仍 OUT。
- **为何**：与已验过的视频抽帧同一工具；很多 mp3/flac/m4a 自带专辑图。
- **不选**：mutagen；目录当一张专辑卡；本刀做 EPUB。
- **落点**：`docs/requirements/features/audio-embedded-cover/`
- 状态：有效（已落地）

### D-20260919-04 · 图片拍摄时间：新导入探测并可手改；不回填

- 日期：2026-09-19
- 场景：`image-exif-taken`（图片深化 D1）
- **决定**：导入用 Pillow 读 EXIF 写入 `files.exif_taken_at`。信息栏可手改，PATCH 只动图片 primary。开发库不回填。不写回文件。
- **为何**：排序键 `takenAt` 已有但列空；手改覆盖错误 EXIF。
- **不选**：旧库扫描；完整 EXIF 档案；视频 creation_time。
- **落点**：`docs/requirements/features/image-exif-taken/`
- 状态：有效（已落地）

### D-20260919-03 · 封面治理：非图片可换；游戏海报优于 exe；抽帧本刀；手指定锁定

- 日期：2026-09-19
- 场景：`library-covers` 开放问题
- **决定**：除图片外均可手选封面。游戏优先级：手指定 > 目录海报 > exe 图标 > 无。视频/番剧/AV 无海报则导入时抽一帧。`.lnk` 解析到目标 exe 再抽。手指定后自动源不可覆盖。旧库不回填。音频内嵌图与 EPUB 封面不进本刀。
- **为何**：网格大量无封面；游戏安装版没有 poster 文件；用户海报不能被图标顶掉。
- **不选**：仅视频能换封面；展示时现抽图标；旧库批量补；本刀做音频/EPUB 内嵌图。
- **落点**：`docs/requirements/features/library-covers/实现方案.md`
- 状态：有效（已落地；Electron 手测待重启应用）

### D-20260919-02 · 打开所在位置是所有资源共用能力

- 日期：2026-09-19
- 场景：信息栏「打开所在位置」原先只挂在图片 / shell-open / 模型
- **决定**：定位磁盘文件与 consumeKind 无关。所有当前类型（含视频、番剧/AV、音频、回收站）信息栏常驻「打开所在位置」。路径：launch → primary → episode → extra → page，再回退其它非封面/字幕/缩略图文件。系统打开/选应用仍按类型最低消费。
- **为何**：用户要在资源管理器里找到任意作品的文件，不依赖内置播放器。
- **不选**：仅部分类型提供；把 reveal 绑死 primary。
- **落点**：`InfoPanel`；`revealPath.ts`
- 状态：有效

### D-20260919-01 · 库内搜排：LIKE；顶栏跨类型；标签多选且关键词可命中

- 日期：2026-09-19
- 场景：`library-search-sort` 开放问题
- **决定**：共用搜索=标题/作者/描述/分类/标签/文件名。顶栏跨类型搜索与类型页同一套字段。共用排序=创建/更新时间、标题、评分、体积（默认创建降序）。需求表内分类型键全部进本刀，其余后补；女优/字幕组 OUT。本刀 SQLite **LIKE**，不上 FTS5。排序与标签多选等按类型（scope）localStorage 记住。标签：**独立多选（AND）** 且关键词仍可命中标签名。回收站同一套控件只搜已删除；顶栏不搜回收站。
- **为何**：先能搜到；FTS 要同步表与分词。跨类型与本类都要。标签既要点选也要打字。
- **不选**：本刀 FTS5；只做类型页不做顶栏；只靠关键词或只靠多选之一；女优/字幕组检索。
- **落点**：`docs/requirements/features/library-search-sort/实现方案.md`
- 状态：有效（规划已记；实现待「可以按此实现」）

### D-20260918-01 · 壳层换肤：本机一份 css；顶栏主题与批量；信息栏分区

- 日期：2026-09-18
- 场景：`ui-theme-shell` 需求开放问题按默认假设收口并写 L3
- **决定**：外置主题=任意本机路径、同时仅一份 `.css`。内置 default+dark。入口=顶栏主题菜单（不做设置页）。批量删除/恢复/清空在 **ToolBar 右侧**。InfoPanel 身份/技术/编辑分区，底栏固定操作，封面仍在顶。主题选择 persist 在渲染进程 localStorage（Pinia），不写后端 settings。主进程读 css 文本注入，上限 256KiB；失败回滚上一套。
- **为何**：设置页与主题市场未做；CSP 不便 `file://` 链样式；批量条与网格抢高。
- **不选**：扫描主题目录/多文件叠加/远程皮肤；批量底悬浮或信息栏顶；主题进 API 表。
- **落点**：`docs/requirements/features/ui-theme-shell/实现方案.md`
- 状态：有效（实现中；待 Electron 手工验）

### D-20260917-03 · 游戏默认扫描登记；漫画本刀无阅读器；类型页抽离

- 日期：2026-09-17
- 场景：`library-type-platform` 详细设计评审
- **决定**：游戏默认 `storageKind=indexed`（只登记源路径与 launch，不 copytree）；向导可选 owned 复制（便携小游戏）。彻底删除 indexed **不得**删源盘。漫画本刀与小说一样系统打开，**不做**内置翻页/阅读器。类型网格只保留 `TypeBrowse`，删除按类型复制的 views。D-20260912-06 对图/视频/番剧/音频/小说/模型/漫画仍为 owned 复制；**不**恢复持久 library_roots。
- **为何**：安装版/Steam 库无法整盘复制（GRM/Bakabase/Vnite 均记路径启动）；views 克隆违反开闭；阅读器范围大。
- **不选**：游戏一律复制进库；本刀漫画 ImageViewer 翻页；为每个 type 新建 `views/*/index.vue`。
- **落点**：`docs/requirements/features/library-type-platform/实现方案.md`
- 状态：有效（规划已记；实现待 apply）

### D-20260917-02 · 库类型平台：漫画进本刀；打开方式拍板

- 日期：2026-09-17
- 场景：`library-type-platform` 开放问题
- **决定**：本切片新增 `comic`。游戏最低消费=系统打开启动文件。模型最低消费=**内置预览**。小说只做导入与列表，**内置阅读器另立项**（本刀可用系统打开作最低打开）。音频=内置 overlay，必须接成熟第三方库，不自写解码播放器。
- **为何**：漫画是独立库不能并进图片；模型预览才算能用；阅读器范围大；音频库成熟避免自研坑。
- **不选**：漫画 OUT；游戏只入库不启动；模型仅系统打开；本刀做完整阅读器；自写 audio 元素当播放器产品。
- **落点**：`docs/requirements/features/library-type-platform/`
- 状态：有效（规划已记；实现待 apply）

### D-20260917-01 · A 阶段先做「所有库最低消费」，高级后置

- 日期：2026-09-17
- 场景：对照参考产品后划路线；用户要求先导入+基本打开/读取/播放
- **决定**：媒体库 A 的第一刀是**每种库类型**都能导入（复制进库）和**最低消费**（打开、阅读、播放或启动）。抓取、下载、合集、画廊沉浸、词表治理、系列整理/规范名/字幕组/女优等 **高级能力后做**。不挡类型：图片、视频、番剧、AV、音频、小说、游戏、模型都先具备最低消费，而不是做完图视频再长期空置其它库。
- **为何**：先让所有库「能进能用」，避免一个类型做深、其它类型菜单空转。
- **不选**：A0 只做图+视频、其它类型整体推迟到 A5；先做刮削/下载再补播放。
- **落点**：`docs/product/facts.md` · `module-map.md` · `reference-landscape.md`
- 状态：有效

### D-20260915-01 · 番剧/AV 是作品级系列，不是每集一资源

- 日期：2026-09-15
- 场景：`anime-av-types` 规划；用户否定无季/集树
- **决定**：网格一部作品一张封面；信息栏展示专用档案、季/集、特典；选集或特典才播放。作品用 Resource 外壳 + `anime_profiles`/`av_profiles` + seasons/episodes/extras。菜单「番剧」，API 建议 `anime`。已有 video 不迁移。特典不计入正片集数。
- **为何**：单文件 Resource 无法同时当列表单位和播放单位；特典会污染正片集。
- **不选**：每集一条 Resource；只扩 extra JSON；本切片刮削；改旧视频类型。
- **落点**：`docs/requirements/features/anime-av-types/`
- 状态：有效（规划中）

### D-20260916-01 · 系列：规范包、整理、字幕组、女优多值、集封面双展示

- 日期：2026-09-16
- 场景：`anime-av-types` 第二轮拍板
- **决定**：来源目录只做解析；确认后写入 `SxxExx` 规范包。支持预览改映射、系列内增删集、批量规范命名。番剧字幕组（作品默认+集覆盖）+ 外挂字幕 files。AV 女优 `performers` M2M。每集可有封面；信息栏封面/序号两种列表。每集按视频探测。
- **为何**：下载源结构不一；导入会错；同一系列集封面不齐。
- **不选**：原样镜像网盘目录；女优逗号字段；只能整部删除来纠错。
- **落点**：`docs/requirements/features/anime-av-types/`
- 状态：有效（规划中）

### D-20260912-18 · 查看器只盖中间栏；信息栏动收进「更多」

- 日期：2026-09-12
- 场景：`image-viewer-ux`；用户确认可以按此实现
- **决定**：查看器只覆盖 `main`；壳右侧 InfoPanel 不卸。关闭在图右上，切张在图左右中部。底部主按钮保存/编辑/回收站，打开位置与外部应用等进「更多」。仍用 Viewer.js，封装内关过渡、少重建。
- **为何**：全窗罩难看且卡；按钮墙挤。
- **不选**：中央小弹窗；本轮换库；罩内再复制左栏。
- **落点**：`docs/requirements/features/image-viewer-ux/`
- 状态：有效（实现中）

### D-20260912-17 · 图片消费：Viewer.js 封装 + 默认/其他应用打开

- 日期：2026-09-12
- 场景：`image-consume`；用户确认可以按此实现，并要求第三方封装
- **决定**：覆盖层左元数据右看图；看图只用 Viewer.js 且**仅** `createInlineImageViewer` 可 import。默认 `openPath`，选择其他走系统打开方式。二次点击已选中图片打开。
- **为何**：S1 嵌栏 + S2 旋转/适应现成；渲染不读盘。
- **不选**：PhotoSwipe 灯箱；OpenSeadragon；业务组件直接 new Viewer。
- **落点**：`docs/requirements/features/image-consume/`
- 状态：有效（实现中）

### D-20260912-16 · 批量删除须先进入模式

- 日期：2026-09-12
- 场景：用户否定 Ctrl/Shift 随时多选
- **决定**：类型页上方「批量删除」进入选择模式；该模式下单击切换选中，再点「移入回收站」（确认）才软删。取消退出模式。平时单击只看信息栏。回收站用「批量选择」同样进模式后再恢复/彻底删除。
- **为何**：避免浏览时误选、误删。
- **不选**：默认 Ctrl/Shift 多选、有选中就出删除条。
- **落点**：`library-trash` 需求 US-T.4；`ResourceBrowser`
- 状态：有效

### D-20260912-15 · 回收站彻底删除删库内包；混排；无右键本轮

- 日期：2026-09-12
- 场景：`library-trash`；用户确认可以按此实现
- **决定**：`DELETE` 仍软删。彻底删除先删 `{library}/{type}/{id}/` 再 DROP 行，不碰导入源文件。回收站一页混排。本轮多选+批量条，不做右键菜单。清空回收站本轮做。
- **为何**：库内是副本；DELETE 语义已拍板；独立 trash 表无必要。
- **不选**：只删库留盘；按类型拆回收站页；本轮完整右键菜单。
- **落点**：`docs/requirements/features/library-trash/`
- 状态：有效（实现中）

### D-20260912-14 · 导入时在资源包内生成网格缩略图

- 日期：2026-09-12
- 场景：`grid-media-performance`；网格拉原图、窗口缩放卡
- **决定**：导入 copy/probe 后生成一档网格 WebP，路径 `{store}/{type}/{id}/thumbs/grid.webp`，`files.role=thumbnail`。列表用 `thumbnailPath`；`coverPath` 仍是原封面。无封面视频不抽帧、不造空文件。不回填旧库。失败不挡导入。
- **为何**：小图必须跟资源走，删除/回滚才干净；改 cover_path 会糊掉信息栏。
- **不选**：浏览时现算；库根 `_cache/{hash}`；根目录 `thumb.webp` 与 primary/cover 混放。
- **落点**：`grid-media-performance` 需求 §7 / 实现方案
- 状态：有效（规范已记；实现待 apply）


### D-20260912-13 · JSON 接口统一信封

- 日期：2026-09-12
- 场景：接口直接返回资源体，缺少 code/status/message
- **决定**：所有 JSON 响应包 `{ code, status, message, data }`。成功 code=0、status=success；错误 status=error 且 code=HTTP 状态。文件内容与 OpenAPI 文档不包。渲染进程 axios 解开 data。
- **为何**：调用方需要稳定判断成败和展示文案，不能每个接口形状不同。
- **不选**：HTTP 一律 200 只靠业务码；在每个路由手写信封。
- **落点**：`shared/api_envelope.py`、`infrastructure/http/client.ts`
- 状态：有效

### D-20260912-12 · 类型过滤与不变量配置化

- 日期：2026-09-12
- 场景：导入对话框 `image ? IMAGE_FILTER : VIDEO_FILTER` 硬编码
- **决定**：资源类型→扩展名/对话框过滤/中文名用映射表；字幕/封面过滤、文件角色、探测超时、清晰度/画质阈值等同理进常量模块。调用只查表或引用常量。新增类型只改映射，不改 if 链。
- **为何**：硬编码分支无法扩展模型/游戏等类型，扩展名会在前后端各写一份还容易分叉。
- **不选**：在 hook/组件里维护平行的 IMAGE_FILTER / VIDEO_FILTER。
- **落点**：`mediaTypes.ts`、`shared/media_types.py`；编码约定
- 状态：有效（已落地 `change/metadata-panel-fields`）

### D-20260912-11 · 导入探测用 Pillow/ffprobe；视频增加帧率码率画质

- 日期：2026-09-12
- 场景：`metadata-panel-fields` 轮次 3
- **决定**：新导入时图片用 Pillow 写宽高，视频用 ffprobe 写宽高/时长/帧率/码率/编码。面板只读已有列。视频面板增加帧率、码率、画质；画质用 bpp 分档（HEVC/AV1/VP9 加权），与清晰度分开。无 ffprobe 不挡导入。本切片不内嵌 FFmpeg、不回填旧库。
- **为何**：宽高时长本应入库时有；画质描述压缩程度，不能和 1080p 混成一个词。
- **不选**：打开详情再探测；用手填画质；图片显示帧率/码率。
- **落点**：`metadata-panel-fields` 需求轮次 3
- 状态：有效（已落地代码，`change/metadata-panel-fields`；桌面手工待验）

### D-20260912-10 · 元数据扩展：立刻待办、多语言字幕、原始视频名、面板不补探测

- 日期：2026-09-12
- 场景：关闭 `metadata-panel-fields` 首轮开放问题
- **决定**：资源待办增删改勾立刻请求。视频字幕允许多语言；库内名对齐**导入时原始视频文件名** + 可选语言后缀。面板只展示 `files` 已有宽高/时长，打开详情不补探测。清晰度不手填，用标准分辨率对 + 短边档位（竖屏按短边，避免只看 height 错档）。
- **为何**：待办与面板「保存」混会丢勾选；播放器按片源名匹配字幕；宽高本应在导入 probe 写入（上一轮后置，见 D-20260912-07）。
- **不选**：待办跟保存一起提交；只用 `primary.srt`；字幕沿用源文件全名；GET 时探测；手填清晰度。
- **落点**：`metadata-panel-fields` 需求轮次 2
- 状态：有效（规范已记；实现待 apply）
- 未决：导入 probe 是否并入本切片

### D-20260912-09 · 元数据面板：独立词表、点保存、5 星、弹窗换封面

- 日期：2026-09-12
- 场景：关闭 metadata-panel 开放问题
- **决定**：分类做独立词表（资源单选）。评分/分类/标签都是草稿，点保存才写库。评分 5 星（半星，×2 为 0–10）。编辑弹窗也有更换封面。删除要确认框。标签/分类保存时允许新建词条。词条治理不在本切片，沿用 `tag-category-hygiene`。
- **为何**：整理要用受控词表，但本轮只要能挂到资源上；管理页后做。即时 PATCH 与「保存」按钮冲突。
- **不选**：分类自由文本；改星/Enter 即写库；无确认删除；本切片做词表管理页。
- **落点**：`metadata-panel` 需求 §7
- 状态：有效（已落地，2026-09-12 合入 master）

### D-20260912-08 · 标签：Enter 切词，改完再一次性提交

- 日期：2026-09-12
- 场景：元数据面板标签交互
- **决定**：输入框监听 Enter 把当前文本切成一枚标签（本地草稿）。增删标签都不在每次 Enter 时请求后端；修改完成后**一次** `PATCH tagNames` 整表替换。
- **为何**：连打多个标签不应打出多次写库。
- **不选**：每按一次 Enter 就保存；每个芯片单独 POST。
- **落点**：`metadata-panel` 需求 §2/§4/§5
- 状态：有效（已落地，2026-09-12 合入 master）

### D-20260912-07 · 导入第三轮收口：多选、视频专项后置、布局封装

- 日期：2026-09-12
- 场景：用户关闭导入开放问题并要求封装目录结构
- **决定**：文件模式允许单选与多选。视频字幕/封面抽帧等专项后做，本轮视频只复制 primary。库根路径本轮不进设置。旧演示数据不管。包布局用通用 ResourcePackage（含 cover 等跨类型角色方法）+ 按类型 Layout。
- **为何**：封面等多类型都会有，不能每个导入器各写一套路径；视频复杂度单独切，避免挡住图片闭环。
- **不选**：本轮抄字幕/抽帧；本轮做 userData 库路径；导入器手写 `{type}/{id}`。
- **落点**：`import-directory-scan` 需求 §9、实现方案 packages/
- 状态：有效（已落地，2026-09-12 合入 master）

### D-20260912-06 · 导入是复制入库，前端只选路径

- 日期：2026-09-12
- 场景：导入需求第二轮（9 条口令）
- **决定**：导入向导先选类型再选文件或目录；目录只用于这一次收集来源，不登记为库根、不再扫。前端/主进程只选路径。后端负责复制进 `{library_store}/{type}/{id}/`、算元数据、写库。图片包内单文件即封面；作者/分类不建物理目录。文件复制/移动/重命名集中在共享 `FileOps`。类型用可插拔导入策略。
- **为何**：后续视频附件、其它类型不能靠「记账源路径 + 持久根」；组织信息会变，不应写死在文件夹树上。
- **不选**：持久 library_roots；只记源路径不复制；渲染进程做文件 IO；按作者/分类建库内文件夹。
- **落点**：`docs/requirements/features/import-directory-scan/`；OpenSpec 同名 change（评审中）
- 状态：有效（已落地，2026-09-12 合入 master）

### D-20260912-05 · 功能模块目录作为规划骨架

- 日期：2026-09-12
- 场景：用户口头划分功能模块
- **决定**：长期模块按 [module-map.md](module-map.md) 管理：导入、回收站、消费、画廊、分类标签、合集、系列、下载器、元数据、主题、加密资源/空间，外加已拍板的设计系统/提示词/Skill/导出。逐项验收仍要单独立项。
- **为何**：产品可扩展面大，先有一张模块地图，避免把所有能力挤进媒体库 MVP。
- **不选**：把该列表当成 v0.1 开工范围。
- **落点**：`docs/product/module-map.md`、`facts.md` §二
- 状态：有效

### D-20260912-04 · 产品分阶段：先 A 后不完整 B，远期可扩展

- 日期：2026-09-12
- 场景：口头拍板产品目标
- **决定**：先媒体库（A），再做不完整工作台（B）；B 不等于 WCH 全量。后续类型含模型（预览）、游戏（单机/Gal/黄油等）。另规划设计系统管理、AI 提示词、Skill、以及必要的导出；架构要可扩展。
- **为何**：当前要用起来的是本地图/视频库；工作台与 AI/设计资产是同一产品的后段，不能挡第一闭环。
- **不选**：一上来按完整 WCH 开工；把模型/游戏/设计系统塞进媒体库 MVP。
- **落点**：`facts.md` §二
- 状态：有效

### D-20260830-01 · L1 产品与栈定稿

- 日期：2026-08-30
- 场景：`local-resource-manager` 需求定稿
- **决定**：Electron+Vue 桌面；单一 FastAPI 进程内分 library/scrape/download；SQLite；MVP 图片+视频；扫描手动触发；下载 aria2c+rqbit；抓取自建+SearXNG。
- **为何**：单机场景不需要多后端进程抢 SQLite；引擎子进程才是隔离边界。
- **不选**：多用户、移动端、常驻文件监视、ED2K/WebDAV。
- **落点**：`docs/requirements/features/local-resource-manager.md`、`facts.md` §二
- 状态：有效（其中「不做常驻文件监视」一条已被 D-20260927-01 取代）

### D-20260912-01 · 资源 HTTP 用复数路径 + PATCH + 软删

- 日期：2026-09-12
- 场景：change `align-resource-api`（已落地代码）
- **决定**：集合 `/library/resources`；写操作为 PATCH（title/description/rating）与 DELETE=trashed；去掉公开 `/dev/seed`。
- **为何**：原先单复数路径分裂，删除绕过状态机。
- **不选**：URL `/v1`；PUT 整份 Resource；HTTP 灌演示数据。
- **落点**：`openspec/changes/archive/2026-09-23-align-resource-api/`、`facts.md` §一
- 状态：有效

### D-20260912-02 · 根应用 APIRouter 装配

- 日期：2026-09-12
- 场景：change `assemble-api-routers`（已落地代码）
- **决定**：根 FastAPI `include_router(prefix=...)`，不再 `mount` 三个子 FastAPI；library 按 health/overview/resources 拆文件。
- **为何**：同进程同库，嵌套应用只增加 OpenAPI 碎片。
- **不选**：继续 mount；本轮上 `/api/v1`。
- **落点**：`apps/backend/app/main.py`、`facts.md` §一
- 状态：有效

### D-20260912-03 · 壳层三栏 + 选中 id 进 Pinia

- 日期：2026-09-12
- 场景：change `shell-layout-selection`（已落地代码）
- **决定**：InfoPanel 挂在 App 壳；选中只存 id；详情 GET；删除成功 `clear()`。
- **为何**：浏览组件内嵌右栏导致首页/其它路由无法共享当前项。
- **不选**：嵌套 vue-router 命名视图（本轮）。
- **落点**：`App.vue`、`stores/selection.ts`、`facts.md` 已知债（列表未刷新）
- 状态：有效

### D-20261007-01 · 下载不自建，委托第三方成熟下载器；产物经监视入库

- 日期：2026-10-07
- 场景：审查 todo.md，拍板下载方向
- **决定**：移除所有自建下载功能（已编码的 HTTP 直链 httpx / 磁力 aria2c 第一刀废弃待清理）；后续下载统一委托第三方成熟下载器（qBittorrent / Motrix 等）；下载产物的目录结构与命名由下载器决定，本应用**不管理**；入库只通过把下载目录加入监视、增量导入（watch-source-dirs）
- **为何**：下载渠道多样、目录命名/结构无法统一；自建下载器维护成本高，第三方下载器成熟稳定
- **不选**：继续维护自建下载第一刀；对下载产物做结构/命名规范；内嵌 rqbit / yt-dlp
- **落点**：`todo.md` P4 与「不做」、`docs/product/facts.md` §一/§二
- 状态：有效

---

### D-20261007-02 · 漫展返图工作流：按 coser 建分类；补批量打标与合集导出

- 日期：2026-10-07
- 场景：漫展 coser 照片管理需求（`features/batch-tag-export/`）
- **决定**：
  1. 组织方式**按 coser 建分类**（每个 coser 一个分类），复用分类词表既有能力，零开发
  2. 批量打标走既有批量端点扩展 `add_tags`：只加不删、幂等；空标签整批失败明细 `empty tags`
  3. 合集导出按成员顺序复制**主文件**到用户所选目录，命名 `{序号3位}_{安全标题}{后缀}`（安全标题清理文件系统非法字符、80 字符截断、空标题兜底 untitled）；缺失文件跳过计数、目标目录不可写时先校验
  4. 导出命名规则是纯函数算法切片（`export_naming.py`），不建 zip、不改库
- **为何**：返图打包只需主文件与稳定顺序；批量打标消除逐张重复操作；纯函数切片可单测
- **不选**：zip 打包；导出附属文件（封面/字幕）；批量删/替换标签；按拍摄日分组、双图对比、连拍堆叠（后置另立项）
- **落点**：`facts.md` §一、`features/batch-tag-export/` 需求/设计/实现方案
- 状态：有效

---

### D-20261007-03 · 分区可见性用代码配置，统一隐藏未完成分区入口

- 日期：2026-10-07
- 场景：部分分区未实现/未完整实现，菜单仍占位；需求 `section-visibility`
- **决定**：
  1. 单一 TS 常量 `HIDDEN_SECTIONS`（key = 路由 path）+ 纯谓词 `isSectionHidden`，重启生效
  2. 全链路一致：菜单不渲染、直达 URL 重定向 `/`、导入向导不提供该类型、首页概览不出该卡
  3. 默认隐藏 `/av` `/novel` `/comic` `/game` `/model`；直接隐藏不灰显；`/` 不可隐藏；未知 key 忽略
  4. 搜索与合集混排 v1 不过滤；不改后端/DB/资源类型，清空配置即恢复
- **为何**：代码配置零新增持久化与 API；同一判定四处复用避免入口不一致
- **不选**：设置页开关/环境变量；后端过滤契约；通配符；单功能级开关
- **落点**：`facts.md` §一、`docs/requirements/features/section-visibility/`、`openspec/changes/section-visibility/`
- 状态：有效

---

### D-20261007-04 · Windows 生产包：NSIS + 绿色版 zip，PyInstaller 冻结后端，一键校验

- 日期：2026-10-07
- 场景：需要可在无 Python/Node 的 Windows 机器安装运行的生产包与打包/校验流水线
- **决定**：
  1. 产物 = NSIS 安装包（per-user、可选目录、开始菜单、卸载保留数据）+ 绿色版 zip；同一次构建
  2. 后端 PyInstaller onedir 随包（`resources/backend`），migrations 随包；用户机器无需 Python
  3. 生产态以 `app.isPackaged` 切换：DB/库包/日志落 `%APPDATA%/local-resource-manager`；开发态不变
  4. 版本单一来源 `apps/desktop/package.json`（0.1.0），主进程注入 `BACKEND_VERSION`
  5. `pnpm release:win`：门禁 → 构建 → 冻结 → electron-builder → verify（产物/版本/冻结后端 `/health`/SHA256），失败阻断；GitHub Actions 复用同一入口上传 artifact
  6. 不签名、不自动更新、v1 默认图标；渲染层依赖归 devDependencies（Vite 已打包），asar 197.9MB → 9.8MB
- **为何**：一条命令可重复；冒烟验证真正分发的后端；安装目录只读由 userData 解决
- **不选**：内嵌 Python 源码、Nuitka、安装/卸载自动冒烟、签名/更新框架
- **落点**：`facts.md` §一、`docs/requirements/features/production-packaging/`、`openspec/changes/production-packaging/`
- 状态：有效

---

### D-20261007-05 · 安装包反馈三项收口：番剧默认隐藏、应用图标、安装目录用软件名

- 日期：2026-10-07
- 场景：安装包实测反馈（`section-visibility` / `production-packaging`）
- **决定**：
  1. `/anime` 加入默认隐藏清单（番剧第二刀未做）；菜单/路由/导入/首页四处一致
  2. 设计应用图标（渐变圆角 + 媒体文件夹/播放符号），产物 `build/icon.ico`，生成脚本 `build/generate-icon.py`；安装器与 exe 使用同一图标
  3. NSIS 安装目录默认用软件显示名「资源管理器」（`build/installer.nsh` 覆盖 `APP_FILENAME`）；可执行文件与产物名保持 ASCII
  4. 修复菜单图标缺失：番剧 `television-classic`、合集 `folder-multiple`、AV `movie-open`（隐藏项仍修正）
- **为何**：未完成能力不应占位；安装目录与开始菜单/卸载项命名一致；图标缺失会显得未完成
- **不选**：把可执行文件改中文名（ASCII 更利于脚本/杀软/日志）
- **落点**：`facts.md` §一、`section-visibility` 与 `production-packaging` 文档
- 状态：有效

---

### D-20261018-01 · 合集=默认归集：主列表隐藏成员、可切换；加入合集需确认；合集内可筛选

- 日期：2026-10-18
- 场景：安装包反馈收口（ISSUE-20261007-01/02/03）
- **决定**：
  1. 资源加入合集后，主列表（类型页/全库混排/首页 by_type）默认不显示；类型页工具栏「显示合集内资源」可切换；搜索与回收站不受影响
  2. 「加入合集」弹窗改为勾选暂存 + 取消/确定，确定后统一提交
  3. 合集详情支持按分类/标签（AND）筛选成员，客户端过滤
  4. 普通浏览也显示选中描边；合集卡不可选中（避免集合 id 与资源 id 撞车误高亮）
- **为何**：合集承担归类语义，主库保持干净；可切换避免「资源消失」；确认按钮避免误操作
- **不选**：完全隐藏不可切换；搜索也隐藏；服务端成员筛选（成员已全量加载，v1 客户端足够）
- **落点**：`facts.md` §一、`docs/requirements/features/library-collections/设计.md`、`docs/requirements/issues/2026-10-07-安装包反馈.md`
- 状态：有效

---

### D-20261018-02 · 安装器提供「创建桌面快捷方式」复选框

- 日期：2026-10-18
- 场景：安装包实测反馈
- **决定**：NSIS 安装目录页之后增加「创建桌面快捷方式」复选框（默认勾选）；取消则安装完成后删除桌面快捷方式；静默安装不弹页，保持创建
- **为何**：用户需要可控；默认行为不变，兼容既有安装/升级
- **不选**：永远创建 / 永远不创建；独立的组件页
- **落点**：`apps/desktop/build/installer.nsh`、`facts.md` §一、`production-packaging` 文档
- 状态：有效

---

### D-20261018-03 · 照片时间线 v1：独立照片页 + 三态可见性 + 旧图回填（含 GPS）

- 日期：2026-10-18
- 场景：旅游/漫展照片需要按时间线组织；`photo-timeline-map`
- **决定**：
  1. v1 只做时间线；独立「照片」页（时间线/网格），与「图片」入口并存；地图下一刀（MapLibre+OSM）
  2. 每图「计入时间线」三态：NULL=按 EXIF 自动、1=强制计入、0=强制排除；时间线提供「显示全部照片」
  3. 无拍摄时间进「未知时间」组；时间线包含合集成员；支持年/月/分类/标签筛选
  4. 旧图回填：重读 EXIF 写回拍摄时间与 GPS，不复制/不改原图、不清空已有值、不覆盖手动可见性
  5. 导入时解析 GPS（WGS84）落库，为地图刀准备
- **为何**：网图与自拍需可控区分；三态保留自动与手动；GPS 一次回填避免地图刀重扫
- **不选**：来源枚举字段；只按 EXIF 不可覆盖；地图与时间线同刀
- **落点**：`facts.md` §一、`docs/requirements/features/photo-timeline-map/`、`openspec/changes/photo-timeline-map/`
- 状态：有效

---

### D-20261018-04 · 照片时间线改为 Justified 照片流

- 日期：2026-10-18
- 场景：时间线实测「按天小行列表」不够现代，照片不成主角
- **决定**：
  1. 视觉：粘性年/月 + 日段 + 逐行 Justified 照片流（Google Photos/Immich 式）；不做 Apple 年/月三层
  2. 库：`justified-layout`（ISC）+ 现有 TanStack 虚拟化/选中；不引入 `@egjs/vue3-infinitegrid`
  3. 数据：时间线接口直接返回每日照片瓦片（id/宽高/缩略图/拍摄时间）；v1 全量，>2000 再按月懒加载
  4. 交互：单击选中、双击打开查看器，与网格一致；日标题保留「查看当天」
- **为何**：现代照片流、滚动直达；纯布局库不接管滚动，改造成本最低
- **不选**：Apple 三层大拼贴；EGJS 整套布局抽象；瀑布流（无 Justified/虚拟化）
- **落点**：`docs/requirements/features/photo-timeline-map/界面方向.md`、`设计.md` §11
- 状态：有效（v2 待实现）

---

### D-20261018-05 · 应用内更新：electron-updater + GitHub Releases

- 日期：2026-10-18
- 场景：每次改动都要手动重装安装包；更新功能未实现
- **决定**：
  1. Windows 安装版接入 `electron-updater`；GitHub Releases 为更新源（`latest.yml` + NSIS + blockmap）
  2. 启动 8s 静默检查 + 设置页手动检查；发现新版本展示公告，用户确认后下载，完成后重启安装
  3. 版本单一来源 `apps/desktop/package.json`；本次 **0.1.1** 为首个 updater 版本（0.1.0 无 updater，需手动装一次）；之后 tag `v*` 由 CI 发布 Release
  4. 不做签名/公证、灰度、强制更新、差分、macOS/Linux；绿色 zip 不自动更新
  5. 未签名：接受 SmartScreen；后续可补签名
- **为何**：不再每次手动重装；公告与用户确认分离，可控；GitHub 仓库已有
- **不选**：自建更新服务器；静默强制更新；Squirrel
- **落点**：`facts.md` §一、`docs/requirements/features/app-update/`、`openspec/changes/app-update/`
- 状态：有效（v0.1.2 已于 2026-10-19 发布；更新说明清洗、速度/剩余展示、手动下载已在工作区实现，待下个版本发布；仍未签名）

---

### D-20261018-06 · 时间线纳入本机拍摄视频；入口改名「时间线」；内嵌 ffprobe

- 日期：2026-10-18
- 场景：时间线只有照片；录制的视频也应进入同一条时间线
- **决定**：
  1. 时间线媒体类型 = `image + video`（排除 anime/av/audio）；入口由「照片」改名「时间线」
  2. 视频拍摄时间取 ffprobe `format.tags.creation_time` 并转本地时间；无则未知时间/手动计入
  3. **内嵌 ffprobe**（`@ffprobe-installer/win32-x64`，GPL-3.0，随包附 LICENSE）；主进程注入 `FFPROBE_BIN`
  4. 视频瓦片显示时长，双击进播放器；日网格照片/视频混排（`timelineMedia` 过滤）
  5. 回填扩到 image+video；视频只补时间，不解析 GPS
- **为何**：旅游/漫展既有照片也有录像；内嵌 ffprobe 保证安装机可读 creation_time
- **不选**：仅照片；依赖用户机器 ffprobe；解析视频 GPS/轨迹
- **落点**：`facts.md` §一、`docs/requirements/features/photo-timeline-map/`、`openspec/changes/photo-timeline-map/`
- 状态：有效（安装包体积增加约 77MB）

---

### D-20261018-07 · 图片列表 Justified、导入可见性、时间线刷新、合集删除与全局开关

- 日期：2026-10-18
- 场景：0.1.1 实测反馈（`docs/requirements/issues/2026-10-18-时间线反馈.md`）
- **决定**：
  1. 图片类型页/时间线网格改用 Justified 照片流（列表接口附带 primary 宽高），保留选中/批量/打开
  2. 导入向导新增「计入时间线（默认按拍摄时间）」；取消则写 `timeline_visible=0`，勾选保持自动
  3. 时间线监听 `library.resourceRevision`（2026-10-19 起为按 scope 失效总线），刷新前后保存/恢复滚动位置
  4. 合集详情新增「删除合集」+ 确认；只删关系、资源保留
  5. 「显示合集内资源」改为全局持久化开关（合集列表页头部 + 类型页工具栏）
  6. 图片页增加底部「加载更多」兜底；列表 ID 签名变化时重置 nearEnd 去重，批量选择中/退出后均可继续加载
- **为何**：图片页与时间线视觉一致；导入时可排除；删除/开关需可发现；批量选择后加载不能卡死
- **不选**：图片页保持固定 3:4；导入后批量排除；在客户端内做模糊搜索；只靠滚动触发加载
- **落点**：`facts.md` §一、issues 文档、UI/合集/时间线文档
- 状态：有效（本地 0.1.1 包，待发版手验）

### D-20261018-08 · 批量选中加入合集：单目标 + 批量端点

- 日期：2026-10-18
- 场景：R1 落地；批量选中后无法加入合集
- **决定**：批量工具栏加「加入合集」；弹窗只选**一个**已有合集或新建一个；后端 `POST /collections/{id}/items/batch` 幂等追加，返回 `added/skipped/missing`；前端 >200 项分批；成功后退出批量并刷新
- **为何**：复用合集成员关系，不移动资源；单目标交互最简；批量端点避免 N 次请求与部分失败失控
- **不选**：一次加入多个合集；把“加入”做成移动/移出；前端循环单条接口
- **落点**：`photo-management-next/需求.md` R1、`facts.md`、后端 collections API/repo、ToolBar
- 状态：有效（待发版手验）

### D-20261018-09 · 资源库工作区：资源底层、每类型分类树、时间线/地图为视图

- 日期：2026-10-18
- 场景：图片/合集/时间线/角色持续增加，菜单、工具栏、信息栏开始膨胀
- **决定**：
  1. Resource 为唯一内容实体；时间线/地图是视图，合集是手动关系；时间线保存筛选器，无成员表
  2. 每个类型独立分类树，最多 4 层；资源可多分类；MVP 筛选单节点并包含后代
  3. 导航采用「资源库 + 类型 tabs + 分类树 + 视图切换」；时间线/地图收进视图
  4. 合集跨类型，详情按类型 tabs；老分类按使用类型迁移，未使用进图片树「待整理分类」
  5. 合集卡 D（叠层封面 + hover/focus 展开）；首页改资源工作台；批量 Ctrl/Shift/Esc
- **为何**：分类/合集/时间线/角色是不同轴，不能各自长成一套目录；资源只存一份
- **不选**：物理目录镜像；全局分类树；多节点筛选；时间线成员表；Ctrl+A
- **落点**：`docs/requirements/features/library-workspace/`、`facts.md`
- 状态：有效（已落地，待发版手验）

### D-20261018-10 · 资源库工作区 L2 细化：地图占位、时间线多分类、筛选重置

- 日期：2026-10-18
- 场景：L2 开放问题回收
- **决定**：地图首版只做入口/空态；时间线保存筛选器支持**多分类并集**，分类删除后从筛选器清空该 ID；切换类型重置全部筛选（视图保留）；首页最近缩略图**只打开当前一张**，不建立播放序列；分类树可折叠、默认展开第一层；时间线默认不含未知时间；「待整理分类」非空才显示、不可删除、子节点可移出。
- **为何**：避免地图拖住主路径；多分类时间线是用户真实场景；类型切换重置避免跨树 ID 失效；首页缩略图先看内容；待整理分类只收纳旧分类，不污染顶级树。
- **不选**：MapLibre 首版；时间线成员表；类型切换保留旧筛选；首页点击缩略图先跳资源库或建立播放序列；默认展示未知时间。
- **落点**：`library-workspace/需求.md`、`设计.md`、`handoff.md`
- 状态：有效（已落地，待发版手验）

### D-20261019-01 · library-workspace 迁移与旧列回滚

- 日期：2026-10-19
- 场景：分类树迁移涉及旧 `resources.category_id` 与多类型分类复制
- **决定**：`0018_category_tree.sql` 重建分类表并复制多类型节点；`0019_saved_views.sql` 建保存视图；旧 `category_id` 本版停止读写但保留一版回滚，下一版删除；迁移在真实库副本对账通过；地图只做入口/空态。
- **为何**：避免同版重建 resources 的高风险；旧列保留一版可在异常时回滚。
- **不选**：迁移当版删除旧列；物理目录；时间线成员表。
- **落点**：`apps/backend/app/shared/db/migrations/0018_*`、`0019_*`、`facts.md`
- 状态：有效（198 tests；安装包已重出）

### D-20261019-02 · 时间线中心：一等智能视图 + 分类型规则

- 日期：2026-10-19
- 场景：多时间线、图片+视频、分类筛选与排除在资源库视图里难以承载
- **决定**：时间线升为一级入口；`SavedView.scope=image|video|media`；规则按类型存图片/视频 include/exclude；`/timelines/all` 内置全部媒体；详情竖向 Justified；编辑/删除规则；无成员表。
- **为何**：时间线是事件/故事，不是临时筛选器；分类型规则避免合并两棵分类树。
- **不选**：合并跨类型分类树；时间线成员表；把多时间线继续塞进资源库下拉。
- **落点**：`saved_views` API/repo、`/library/photos/timeline`、`views/Timelines`、`views/TimelineDetail`、`TimelineEditorModal`
- 状态：有效（198 tests；待发版手验）

### D-20261019-03 · 数据变更统一按 scope 失效，不再手动刷新

- 日期：2026-10-19
- 场景：批量加分类后“未分类”列表与左侧计数不更新；各页面靠零散 `bump`/`load(..., true)` 刷新
- **决定**：`library.invalidate` 按 `resources(type)/categories(type)/collections/savedViews/home/tags` 记录修订号；列表、分类树、首页、合集、时间线、标签筛选各自订阅；分类树 HTTP 层不再维护第二份缓存，缓存只归 Pinia store。
- **为何**：写操作只声明“影响哪些查询”，避免遗漏与过度刷新；页面保持现有滚动/选择状态，不整页 reload。
- **不选**：全局单一 revision（无法区分类型/页面）；每个 mutation 后页面手动刷新；引入完整查询库。
- **落点**：`application/stores/library.ts`、`useResourcePage`、`LibraryWorkspace`、`InfoPanel`、`Home`、`CollectionDetail`、`Timelines`、`TimelineEditorModal`、`ResourceBrowser`
- 状态：有效（2026-10-19；typecheck/build/lint 通过，批量分类回归测试通过）

### D-20261020-01 · 时间线备注与 GPS 地图

- 日期：2026-10-20
- 场景：图片/视频时间线需要按天或按保存时间线记录备注、地点；已有 GPS 无法在地图消费
- **决定**：新增 `timeline_notes`（日期备注全局一条、保存时间线备注一条，标题/正文/地点名）；`PhotoTile` 返回 GPS；时间线详情接入 MapLibre + OSM，GPS 聚类、点击打开资源
- **为何**：备注让时间线有人类语义；地图直接消费已有 EXIF GPS，不另造位置数据
- **不选**：反向地理编码、地点写回 EXIF、地图选点、日期多备注、时间线成员表
- **落点**：`0020_timeline_notes.sql`、`/library/timeline-notes`、`PhotoTimeline`、`TimelineDetail`、`PhotoMap`、`TimelineNoteModal`
- 状态：有效（2026-10-20；201 tests，typecheck/build 通过，Electron 手验待跑）

### D-20261021-01 · 图片优先级调整与 EXIF 只读详情

- 日期：2026-10-21
- 场景：图片主路径已闭环；需要决定下一批图片能力
- **决定**：图片站点刮削、旧库缩略图回填降为 P3；EXIF 只读详情升为 P1（相机/镜头/ISO/光圈/快门）；R3/R4、时间线网格、动图/HEIC/回收站验收为 P2
- **为何**：EXIF 详情是低风险、直接提升图片库信息密度的能力；刮削依赖站点且不确定性高；旧缩略图先确认实际影响
- **不选**：复制 digiKam 的 C++/Qt/Exiv2 实现；EXIF 写回文件；把 CLIP/OCR 等候选塞进本轮
- **落点**：`0022_exif_camera.sql`、`media_probe.probe_image`、`InfoPanel`、`docs/requirements/by-type/image.md`
- 状态：有效（2026-10-21 已落地 EXIF 只读详情；不写回文件）

### D-20261021-02 · 地图引擎改为 Leaflet + MarkerCluster

- 日期：2026-10-21
- 场景：MapLibre 首版地图的聚合样式不理想；浅色/深色底图切换依赖自定义 raster 图层可见性，存在时序和交互问题
- **决定**：地图改用 Leaflet + `leaflet.markercluster` + 内置 `L.control.layers`；底图使用 OSM/Esri 浅色/深色；聚合点用自定义 `iconCreateFunction`，点击聚合点保留缩略图面板，点击单点/缩略图走 `openResource`；右侧「城市 / 地点」面板用本地城市库做最近城市分组，不请求外部地理编码
- **为何**：`L.control.layers` 是 Leaflet 内置底图控件，切换底图不重载地图/source，不会丢聚合点；MarkerCluster 的聚合、点击、边界缩放和动画成熟；当前仅数百个 GPS 点，Leaflet DOM 标记足够
- **不选**：继续维护 MapLibre 自定义图层切换；Mapbox GL（token/许可）；OpenLayers（过重）；用第三方 MapLibre style-switcher fork（peer 版本旧、仍需自定义重挂 source）
- **落点**：`apps/desktop/src/renderer/src/components/PhotoMap/index.vue`、`apps/desktop/package.json`、`apps/desktop/src/renderer/index.html`
- 状态：有效（2026-10-21；typecheck/build/lint 通过，Electron 手验待跑）

### D-20261021-03 · 资源库移除地图占位入口

- 日期：2026-10-21
- 场景：`/library/:type` 的「地图」只是首版占位空态；完整地图已在时间线详情，两个入口造成“资源库也有地图”的误解
- **决定**：移除资源库的网格/地图切换、`?view=map` 查询和占位空态；资源库只保留网格；地图入口迁到独立顶级「地图」（见 D-20261021-04）
- **为何**：地图不是资源类型或分类，不应在资源库再实现一套；避免占位入口与真实地图并存
- **不选**：把地图做成资源库内独立视图；把地图当资源实体；保留空占位文案
- **落点**：`apps/desktop/src/renderer/src/views/LibraryWorkspace/index.vue`、`components/LibraryWorkspace/ViewSwitch.vue`（已移除）
- 状态：有效（2026-10-21；typecheck/build 通过）

### D-20261021-04 · 地图独立入口、地图可见性与保存规则

- 日期：2026-10-21
- 场景：地图不应只是时间线详情的附属视图；导入时需要选择是否加入地图；地图规则需要和时间线一样可保存、编辑、删除
- **决定**：新增顶级「地图」入口（`/maps`、`/maps/:id`）；地图规则使用 `saved_views.kind='map'`，编辑/删除规则与时间线一致；新增 `resources.map_visible`（NULL=有 GPS 自动纳入，1=强制加入，0=强制排除）；导入向导增加「加入地图」，信息栏增加「加入地图」；地图查询按 GPS + `map_visible` 过滤，不依赖 `timeline_visible`；时间线详情移除地图切换
- **为何**：地图是独立的资源视图，不是时间线成员；地图可见性独立后，可以从时间线移除但仍保留地图，或反过来；保存地图规则复用现有 saved view 模型
- **不选**：把地图做成时间线附属页；用 `timeline_visible` 复用地图开关；把地图当资源实体；地图删除资源
- **落点**：`0021_map_visibility.sql`、`PhotoMap`、`Maps`、`MapDetail`、`ImportWizard`、`InfoPanel`、`saved_views`
- 状态：有效（2026-10-21；204 tests，typecheck/build/lint 通过，Electron 手验待跑）

### D-20261022-01 · 角色 + 作品维度第一刀

- 日期：2026-10-22
- 场景：cosplay/漫展照片需要按角色和作品组织；现有分类/标签无法提供角色聚合页和角色筛选
- **决定**：先建立 `works`、`characters`、`character_aliases`、`resource_characters`；角色支持名称/别名/作品/简介/封面（默认取最近关联资源），资源多角色关联，支持批量设置、合并；角色页聚合图片/视频、时间线和所在合集；类型页/时间线/地图支持按角色筛选；扮演者暂用标签过渡，不建一等实体
- **为何**：角色和作品是 cosplay 内容的核心维度；先把内容维度做通，再决定扮演者实体和人脸识别
- **不选**：把 coser 塞进 characters；把角色当普通标签；本轮做人脸识别/自动人物聚类；把作品做成复杂系列模型
- **落点**：`0023_character_dimension.sql`、`characters.py`、`CharacterEditorModal`、`Characters`、`CharacterDetail`、`InfoPanel`、`BrowseControls`、`PhotoTimeline`
- 状态：有效（2026-10-22；后端 213 tests，前端 typecheck/build/lint 通过，UI 手验待跑）

### D-20261206-02 · 图片方向判定收敛为共享实现

- 日期：2026-12-06
- 场景：生产包上传图片搜索报 500；`AIService.similar_file()` 调用了模块拆分后已不存在的 `self._orientation()`。索引侧和查询侧各自维护 1.05 阈值，拆分时只留在索引侧，测试也只覆盖索引侧。
- **决定**：新增 `app/ai/application/orientation.py`，统一 `orientation_of(width,height)` 与 `orientation_label(value)`；索引写入与查询洞察都调用同一函数；用整数比较实现 1.05 边界（`width*100 >= height*105`），不再各写浮点判断。
- **为何**：方向判定是跨索引/查询的领域规则，必须单一实现；只补一个私有方法会让两份逻辑继续漂移。上传搜索此前没有服务层用例，补 9 个用例锁住检测/无人/空文件/不可读/未安装/依赖缺失/labels/扩展名归一化/临时文件清理。
- **不选**：只在 `AIService` 补 `_orientation()`；复制一份阈值判断；只加一个“检测到人物”的 happy path 测试。
- **落点**：`apps/backend/app/ai/application/orientation.py`、`image_index.py`、`search.py`、`tests/test_ai_orientation.py`、`tests/test_ai_similar_file.py`
- 状态：有效（2026-12-06；新增/相关 AI 测试 29 passed + 4 subtests；全量后端 774 passed，3 个 P1 遗留的 provider 断言已更新并通过）

### D-20261209-01 · AV 刮削采用 avcode + JavBus 双源

- 日期：2026-12-09
- 场景：AV 类型已有系列/选集/播放器，但缺少公开元数据与封面；需要在不抓正文/图集的前提下补齐番号、标题、发行日、片商、类别、演员、封面。
- **决定**：本地 `avcode` 负责番号识别与离线兜底；`javbus` 负责公开详情页。AV 路由为 `("javbus", "avcode")`，候选确认后写入；网络/年龄门失败时保留本地结果，不阻断导入。
- **为何**：番号是 AV 的稳定键；本地解析可离线工作，JavBus 覆盖常见商业番号；只取公开元数据，风险可控。
- **不选**：把 AV 合入 anime；抓取正文/图集/视频流；默认启用成人站点插件；要求用户先配置代理才能导入。
- **落点**：`apps/backend/app/library/domain/av_metadata.py`、`apps/backend/app/scrape/application/providers/{avcode,javbus}.py`、`AVMetadataPanel`、`POST /library/resources/{id}/av-metadata`
- 状态：有效（2026-12-09；AV 相关 API/解析/前端组件测试通过；JavBus live 用例在无网络时跳过）

### D-20261209-02 · P1 深度批次按“类型可用 + 工作流闭环”收口

- 日期：2026-12-09
- 场景：审计后仍有大量“已立项/未实现”条目，用户要求一次补齐图片、小说、漫画、游戏、设置、资源库、元数据、工作目录的深度能力。
- **决定**：按可验收能力分多刀提交：漫画/AV/模型/视频/音频 → 设置/合集/分类 → 多站点/角色 → 工作目录 → 漫画章节/卷与游戏/漫画刮削 → PDF 批注/OCR；每刀跑门禁并提交。
- **为何**：避免一个巨型分支长期不可回归；每刀保持后端测试、前端 typecheck/build 和 OpenAPI 同步。
- **不选**：等所有能力做完再统一验证；把发布签名/E2E 与功能实现混在同一刀。
- **落点**：`master` 上 `9fdaa2c`、`bf572d8`、`e84ca74`、`4ba0db5`、`92f5f7d`、`5e9ac15`、`48f261b`、`38e95cb` 等提交
- 状态：有效（2026-12-09；前端 65 tests、后端 774+，最终门禁/build 通过）

### D-20261209-03 · 漫画章节先做手动页范围与卷号

- 日期：2026-12-09
- 场景：CBZ/CBR 没有统一章节元数据，自动拆章需要猜测页边界；用户需要先能组织长篇漫画。
- **决定**：`comic_chapters` 存标题、起止页、卷号；阅读器面板可新建/删除章节，点击章节跳起始页；不做自动拆章、不做跨卷合并。
- **为何**：手动页范围可验证、可回退，不依赖压缩包目录结构；先满足长篇漫画定位。
- **不选**：按文件名/目录自动拆章；把章节写进 CBZ；引入卷实体表。
- **落点**：`0070_comic_chapters.sql`、`0071_comic_chapter_volume.sql`、`apps/backend/app/library/api/comics.py`、`ComicBookmarkPanel`
- 状态：有效（2026-12-09；漫画 API 10 passed，前端门禁通过）

### D-20261209-04 · 刮削来源按类型路由，音乐/小说/漫画平台后续插件化

- 日期：2026-12-09
- 场景：视频、番剧、AV、漫画、游戏的公开元数据来源不同；音乐/小说/漫画平台众多，不能把单站逻辑写死进核心。
- **决定**：核心只保留 `MetadataProvider` 契约与按类型路由（视频 TMDB+B 站、番剧 Bangumi、AV JavBus+avcode、漫画/游戏 Bangumi 手动确认）；音乐/小说/漫画的多平台适配后续做插件，不在本轮接 MusicBrainz/起点等单站。
- **为何**：先稳定“候选搜索 → 字段确认 → 合并写入”主链路；插件化避免核心反复改路由。
- **不选**：本轮接 MusicBrainz/豆瓣/起点；把 provider 配置做成数据库表；自动抓未确认内容。
- **落点**：`apps/backend/app/scrape/application/providers/__init__.py`、`apps/backend/app/scrape/domain/providers.py`、`docs/requirements/features/scrape-plugin-architecture/需求.md`
- 状态：有效（2026-12-09；插件化仅为方向，未实现）

### D-20261209-05 · 设置导入导出、凭证加密、代理与监视排除

- 日期：2026-12-09
- 场景：用户换机/重装需要迁移设置；刮削凭证此前明文存 SQLite；外部刮削需要代理；监视目录需要排除规则。
- **决定**：设置 JSON 导出/合并导入；凭证用本机密钥加密（换机需重填）；网络模式 system/manual/off 并写环境变量；监视目录支持相对 glob 排除。
- **为何**：设置是跨机迁移的最小单元；本机密钥避免把主密码写进导出包；代理与排除规则直接影响刮削/导入可用性。
- **不选**：导出凭证明文；把凭证放系统钥匙串（本轮不做）；只支持全量覆盖导入。
- **落点**：`apps/backend/app/settings/`、`apps/backend/app/shared/secret_box.py`、`SettingsTransferPanel`、`NetworkSettingsPanel`、`ingest/excludes.py`
- 状态：有效（2026-12-09；设置相关 16 tests，前端 typecheck/build 通过）

### D-20261209-06 · 工作目录先做只读文件树 + 项目状态 + 最近上下文

- 日期：2026-12-09
- 场景：工作目录类型已有登记/待办/备注，但缺少文件树和项目状态，不能作为“工作台”入口。
- **决定**：后端 `GET /library/resources/{id}/tree` 返回只读树；前端详情页展示树；项目状态/上次位置/最近 10 个文件落库；不做编辑器、不做项目/里程碑系统。
- **为何**：只读树和最近上下文足以支撑“回到上次工作”，编辑器与项目系统是更大范围。
- **不选**：内置代码编辑器；完整项目管理；默认移动 indexed 目录。
- **落点**：`apps/backend/app/library/api/workbench.py`、`WorkDirectoryTree`、`WorkProjectPanel`
- 状态：有效（2026-12-09；工作树/项目状态测试通过）

### D-20261212-01 · 漫画接 MangaDex + 压缩包自动拆页

- 日期：2026-12-12
- 场景：漫画只有 Bangumi 通用条目搜索，导入后不自动刮削；CBZ/CBR 仅登记单文件，阅读器没有页。
- **决定**：漫画首选 MangaDex 公开 API（无需 key），Bangumi 保留为第二源；漫画导入默认入队刮削。压缩包支持 CBZ/ZIP、CBT/TAR、CB7/7Z，CBR/RAR 走 rarfile + 外部 UnRAR；只读取图片成员并按自然序拆页。
- **为何**：MangaDex 的标题/作者/标签/封面字段最全；拆页后阅读器、页书签、进度和封面都复用现有漫画链路，不需要新的阅读格式。
- **不选**：接多个漫画站点；在线漫画源；只支持 CBZ 一种格式；把压缩包原文件当唯一页。
- **落点**：`apps/backend/app/scrape/application/providers/mangadex.py`、`apps/backend/app/library/application/ingest/comic_archive.py`、`apps/backend/app/library/application/import_service.py`
- 状态：有效（2026-12-12；MangaDex provider 2 tests、压缩包 4 tests、漫画导入 2 tests 通过）

---

## 已撤销 / 被取代

### D-20260830-mount · 子应用用 FastAPI.mount

- 状态：已撤销 → 被 `D-20260912-02` 取代
- 原决定（一句）：单进程用 `app.mount` 挂 scrape/download 子应用（L1/技术栈原文；实现已改为 include_router，并增加 /library）。

---

## 压缩规则

- 同一主题已有有效条：改旧条或撤销后写新条。
- 改变实现或方向：同一轮更新 `facts.md`。
- 未拍板：写 change 开放问题，不要进本文。
