# 07 · 功能实现与完成度审查

> 审查对象：`D:\Project\资源管理器`（单机桌面媒体库 / 工作台，Electron+Vue3+TS / FastAPI+SQLAlchemy+SQLite）
> 审查日期：2026-12-12　审查员：feature-auditor（只读，不修改源码/测试/配置）
> 方法：文档声称 × 代码事实双向核对；OpenAPI 实测比对前端调用；代码级旅程走查；定向 pytest。
> 结论先行：**声称已交付的功能里有两个在运行时是死的（PDF OCR、音频歌词），根因是同一条路由前缀 bug；其余矩阵格以"已实现"为主，"文档漂移"比"功能缺失"严重得多。**

## 1. 范围与方法

### 1.1 范围

| 面 | 路径 |
|---|---|
| 后端功能域 | `apps/backend/app/{library,scrape,settings,tasks_api,ai}`、`app/main.py` |
| 前端 | `apps/desktop/src/renderer/src`（views / components / hooks / infrastructure / domain） |
| 需求与完成度 | `docs/requirements/{by-type,by-area,features}、功能完成度审计-2026-12.md、收尾清单.md` |
| 事实与定位 | `docs/product/{facts,README,baseline,decisions}.md`、`README.md`、`todo.md` |
| 产品材料（Part B 输入） | `docs/product/{reference-landscape,后续能力规划,容量与性能,module-map}.md`、`openspec/**`、`docs/UI`、`docs/经验总结/01-架构全景.md` |

不在本次范围：代码风格、安全/隐私实现细节（见 03/05 报告）、打包与签名。

### 1.2 方法（四条互相独立、可复现的核对线）

1. **单点事实核对**：逐类型读后端类型档案 `apps/backend/app/library/domain/type_profile.py:96-272` 与前端能力档案 `apps/desktop/src/renderer/src/domain/capabilities.ts:38-109`、`domain/libraryTypes.ts:58-240`，再回到 use case / 组件确认"档案声称的能力有没有实现体"。
2. **契约比对（本次最有效）**：导出后端 OpenAPI（`app.openapi()`，实测 **287 个操作 / 222 条路径**），把前端 236 处 `client.get/post/put/patch/delete` 的字面路径与之比对；反向把后端路径末段与 renderer 全量符号比对，找"API 有但前端无入口"。
3. **旅程走查**：8 条用户旅程，从按钮 → composable → HTTP 函数 → 后端路由 → 持久化，逐段确认"有没有断"。
4. **定向测试**：`pytest tests/test_lyrics.py tests/test_pdf_ocr.py -q` → **11 passed in 39.02s**（这条结果本身就是证据：测试全绿，功能仍 404，见 F-01）。

### 1.3 已运行的验证命令与结果

| 命令 | 结果 | 用途 |
|---|---|---|
| `.venv/Scripts/python.exe -c "from app.main import app; print(len(app.openapi()['paths']))"` | `287 ops / 222 paths`，其中三条为 `/library/library/...` | 证伪路由前缀 |
| `.venv/Scripts/python.exe -m pytest tests/test_lyrics.py tests/test_pdf_ocr.py -q` | `11 passed` | 证明测试层无 HTTP 覆盖 |
| `grep -rn "TODO\|FIXME" apps/backend/app apps/desktop/src/renderer/src` | 2 处（`App.vue:101/113`，均为覆盖层组织想法） | 半成品标记盘点 |
| 类型档案/路由表逐行阅读 | 见 1.2 第 1、2 条 | 矩阵取证 |

> 未执行：Electron 启动、真实媒体导入、全量 pytest、刮削联网调用（约束禁网）。凡"需要真实素材/联网才能确认"的格标 `未验证`。

## 2. 功能矩阵（11 类 × 11 能力）

图例：`✅` 已实现（有 UI 入口 + 有持久化 + 有读回路径）｜`◐` 部分（主链路可用但有一处断点/仅单入口）｜`✗` 缺失（产品不打算做或未做）｜`?` 未验证（代码在但需真实素材/联网才能确认）。

| 类型 | 导入/解析 | 详情 | 消费 | 编辑/元数据 | 刮削 | 搜索/筛选 | 批量 | 合集 | 隐私 | 删除/恢复 | 打开方式 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 图片 image | ✅ `type_profile.py:96-104`、`import_service.py`、EXIF 时间 | ✅ InfoPanel + `DetailStats` | ✅ `ImageViewerOverlay`（对比/幻灯片/缩放） | ✅ 标签/分类/人物；用户封面 ✗（`allowsUserCover=False`，封面 = 主文件） | ✗ 无路由（`is_scrapeable` 不含，合理） | ✅ FTS5 + format/清晰度/尺寸/时间（`resource_query.py:48-70`） | ✅ | ✅ | ✅ | ✅ | ✅ 内嵌查看器 + 系统打开 |
| 视频 video | ✅ import + ffprobe（音轨三列 `media_probe.py`） | ✅ | ✅ `VideoPlayerOverlay`（续播/倍速/字幕轨/上下集/快捷键） | ✅ + 加字幕 | ✅ tmdb+bilibili，导入后自动入队（`providers/__init__.py:163`） | ✅ 时长/分辨率/码率/编码 + FTS | ✅ | ✅ | ✅ | ✅ | ✅ 内嵌 / 系统打开可配 |
| 电影 movie | ✅ | ✅ | ✅ 同视频（`overlay-video`） | ✅ | ✅ tmdb+bilibili 自动 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 番剧 anime | ✅ 目录 → 剧集（`series`） | ✅ + 角色/人物面板 | ✅ 选集 + 自动连播 | ✅ + 剧集封面/标题 | ✅ bangumi+mikan 自动 | ✅ + 集数排序 | ✅ | ✅ | ✅ | ✅ | ✅（浏览页 `/anime`） |
| AV av | ✅ 目录 → 剧集；番号由 `av_import.py` 补标题/日期/片商 | ✅ AV 专属元数据面板 | ✅ 选集播放 | ✅ + 演员/类别 | ✅ javbus+avcode（**手动**，`enqueue_after_import=False`） | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 音频 audio | ✅ import；专辑/艺术家实体 ✗（`功能完成度审计:99`） | ✅ | ◐ `AudioPlayerOverlay` 播放/队列/后台均可用，但**歌词永远不显示**（F-01） | ✅ | ✗ 无路由 | ✅ 时长 + FTS | ✅ | ✅ | ✅ | ✅ | ✅ |
| 小说 novel | ✅ EPUB/PDF/MOBI/AZW3/TXT（`novels.py:307`） | ✅ | ✅ `views/NovelReader`（原版/文本双模式、目录、搜索） | ✅ 标签；PDF 批注 ✅（`novel_annotations.py:64-160`） | ✅ infra+googlebooks+openlibrary（手动） | ✅ FTS | ✅ | ✅ | ✅ | ✅ | ◐ 内嵌阅读器（后端档案写 `shell-open`，见 F-06） |
| 游戏 game | ✅ 目录 → package（`game_import.py`、`game_detect.py`） | ✅ 启动参数/多启动项/存档面板 | ✅ 启动 + 时长心跳（`game_sessions`） | ✅ | ✅ bangumi（手动） | ◐ 仅 path/标题（`search_keys={path}`） | ✅ | ✅ | ✅ | ✅ | ✅ 系统启动 |
| 模型 model | ✅ OBJ/FBX/STL/glTF/GLB | ✅ | ✅ `ModelPreviewOverlay`/`ModelCanvas`（Three.js 取景/轨道/动画） | ✅ | ✗ 无路由 | ✅ format + FTS | ✅ | ✅ | ✅ | ✅ | ✅ 内嵌 |
| 漫画 comic | ✅ CBZ/ZIP/CBT/TAR/CB7/7Z 拆页（`image_pages`） | ✅ + 章节/卷 | ✅ `views/ComicReader` + 页书签（`comics.py:193-291`） | ✅ 章节页范围/卷号 | ✅ mangadex+infracomic+bangumi 自动 | ✅ 页数排序 + FTS | ✅ | ✅ | ✅ | ✅ | ◐ 同 novel |
| 工作目录 work_dir | ✅ 目录 → INDEXED（不移动文件） | ✅ `WorkDirectoryTree` + 项目状态 | ✅ `WorkDirectoryModal`（无独立路由页） | ◐ 仅标题/标签，无封面（`allowsUserCover=False`） | ✗ 无路由 | ◐ 无 search_keys | ✅ | ✅ | ✗ 设计上不入隐私（`useInfoPanelActions.ts:159-177` 已正确隐藏入口，非 bug） | ✅ | ✅ 工作台 + 系统打开 |

**矩阵读数**：11 类 × 11 列 = 121 格中，`✅ 108 / ◐ 6 / ✗ 7`（缺失格集中在"刮削不适用"与"隐私不适用"这类合理排除）。**广度是真的，缺的是纵向深度与两处收口**。

## 3. 关键用户旅程代码级走查

### J1 首次启动 → 导入图片 → 浏览/合集/隐私（主链路）

- 首启：`app/main.py:160-215` lifespan 建库、`recover_pending_purges`、`apply_pending_restore`；**`seed_demo_if_empty` 全仓无调用点**（`library/infrastructure/seed.py:37`，仅定义 + pycache 命中）→ 库为空，只有 `EmptyGuide` 文案。老库才会走 `replace_remote_demo_covers`（把 picsum 远程封面换本地）。
- 导入：`ToolBar` → `ImportWizard` → `hooks/useLibraryImport.ts`（type→source→preview→progress，轮询 `getImportJob:184/188`；series 类型 `needsPlan=true` 走进度计划）。
- 浏览：`views/Photos`（时间线/地图/网格）+ `ResourceBrowser` + `useHomeOverview` 首屏分组。
- 合集/隐私：`InfoPanelCollectionsModal:150 addResourceIds`；`useResourcePrivacy.ts:23 togglePrivate` → 未设密码时 `router.push('/vault')` 引导设密码，`views/Vault` 锁态表单完整。
- **断点**：① 首屏零内容（F-08）；② 导入"预览"接口 `timeout:0`（`imports.ts:46/57`）可长挂，进度轮询无总时长上限，用户可无限等待（与 02 的 H1 同源，不重复计）。

### J2 视频 → 刮削 → 选集播放

- 入口：`ImportWizard` → 导入后 `enqueue_after_import(VIDEO)=True`（`providers/__init__.py:163`）自动建刮削任务 → `HomeTasks` 显示进度 → `ScrapeConfirmQueue`（`:263 previewScrapeCandidate`、`:290 selectScrapeCandidate`、`:344 createScrapeJob`）确认回填 → 详情页 `EpisodeList` + `episodeFiles.ts` 选集 → `VideoPlayerOverlay` 播放，进度写 `playback_progress`。
- **断点**：自动入队 + 无超时网络调用会占住写门（02-H2），用户看到的是"导入卡在 90%"；非功能断点，但影响旅程完成感。

### J3 小说/漫画 → 阅读器 → 进度/书签/章节

- 小说：`views/NovelReader/index.vue:324 useNovelReader`、`:412 useNovelAnnotations`、`:147 @progress→handleNativeProgress`；服务端 `api/novels.py:82 read_novel`，阅读进度/书签由 `library/api/progress.py` + `bookmark_sources.py` 落库。
- 漫画：`views/ComicReader/index.vue:228 useComic`、`:52 ComicBookmarkPanel`；服务端 `api/comics.py` 进度/书签/章节 CRUD 齐全（`GET/POST /resources/{rid}/comic/bookmarks`、`/chapters`）。
- **断点**：① 扫描版 PDF 小说首开在请求线程里同步跑最多 200 页 RapidOCR、无缓存，前端 10s 超时 → **首开必失败**（F-02）；② "提取文本"面板与"OCR 引擎"状态全 404（F-01），且引擎语义是 Tesseract（F-05）。

### J4 游戏 → 登记/启动/存档/时长

- `GameSavePanel:97 启动游戏` → `useGameSaves.ts:82 launchGame`；`useGameStats.ts:31/43` 心跳 + startGameSession；服务端 `library/application/game_saves.py`、`game_sessions` 表。
- **断点**：无（越过了"游戏内运行状态"，定位就是启动器 + 存档快照，与文档一致）。

### J5 AV → 番号识别 → 刮削 → 演员

- 导入：`library/application/av_import.py:13 apply_av_import` 记录来源目录并补番号/日期/片商；详情页 AV 面板触发 `POST /av-metadata`；刮削走 javbus+avcode（`providers/__init__.py:167`，手动）。
- **断点**：番号识别是逐条手工（无批量识别、导入后不入队），对"整目录 AV"这一真实素材形态效率极低（F-09）。

### J6 备份 → 恢复 → 迁移

- 全部有 UI：`SettingsModal/SystemPathsPanel.vue`（539 行）`:371 backupLibrary`、`:443 prepareRestore`（校验后提示重启）、`:274 relocateData`、`:295-306` 迁移完成确认"立即重启"`api.relaunch()`；后端 `settings/application/{backup,restore,relocate}.py`，任务 kind `relocate`（`tasks.ts:43`），超时 override 分别 15min/60min（`settings.ts:156/165/214`）。
- **断点**：① 备份/恢复/迁移已实现，但 `收尾清单:101` 仍写"未实现"（F-04）；② `relocate.py:240` 明确"资源库目录不在当前数据目录内，暂不支持自动迁移"——即"库根目录可配"只对空库成立，与 `storage-hdd-usb` 的前置假设不符。

### J7 工作目录 → 文件树 → 项目状态/最近上下文

- `WorkDirectoryModal` + `InfoPanel/workdir` 面板 → `GET /resources/{id}/tree`（`library/api/workbench.py`、`application/workbench.py`）；项目状态与最近 10 个文件落库。
- **断点**：无独立路由页（只能从顶栏弹窗进），与"11 类型对等"的心智不一致（属设计取舍，记为观察）。

### J8 AI 工作台（图片）

- `views/AI` + `components/AI*` → `app/ai/application/{search,text_recall}.py`；`capabilities.ts` 仅 image `ai:true`。
- **断点**：AI 只覆盖图片（OCR/向量/描述/标签），对视频/音频/小说/漫画零能力——与"AI 原生工作台"的对外叙事有落差（Part B B2 会用到这个事实）。

## 4. 半成品 / 死路清单

| 类别 | 实例 | 证据 | 影响 |
|---|---|---|---|
| **前端调用不存在的路由（真·死路）** | 小说 OCR 引擎探测、小说 OCR 提取、音频歌词 | `lyrics.ts:15`、`novels.ts:85/257` vs OpenAPI 实测 `/library/library/...` | 两个"已交付"功能运行时 100% 不可用（F-01） |
| stub / 未实现后端能力 | 外部插件宿主 | `scrape/application/providers/manifest.py:3`「外部插件宿主尚未实现」 | 刮削只能内置源，扩展性叙事落空 |
| 明确的"暂不支持" | 库根目录迁移、监视删除事件 | `settings/application/relocate.py:240`、`shared/utils/watch_bridge.py:346`（"监视删除事件暂不处理"） | 与"备份迁移/监视"叙事有缝 |
| 两套实现并存 | OCR：内置 RapidOCR（`pdf_ocr.py`）vs 外部 Tesseract（`ocr.py`） | 见 F-05 | 语义/依赖前提分裂，文档只写一套 |
| 能力"ready"但核心动作缺失 | 音频歌词（UI 有面板、后端有 API、连不上） | `AudioPlayerOverlay:13` + F-01 | capability 表不可作为验收依据 |
| 隐藏开关后的功能 | infra 漫画渠道（默认开启、依赖未装） | `ScrapeSettingsPanel` + `providers.py:9-38` | 用户以为开了就能用（F-07） |
| 文档声称已实现但代码是另一套 | 小说 PDF OCR = Tesseract（`ocr.py`），文档写 RapidOCR（`功能完成度审计:36`） | 见 F-05 | 复现问题的人找不到代码 |
| TODO/FIXME 标记 | 全仓仅 2 处（`App.vue:101/113`） | grep 实测 | 代码层面"未完成"几乎不可见，全部沉在文档里（F-14） |

**反向结论（重要）**：后端 287 个操作的路径末段在 renderer 中全都有引用（唯一漏网 `/prompts/history/{id}/pin` 是尾段过短导致的误判）；`infrastructure/http` 的 270 个导出函数 100% 被上层引用。也就是说**本仓的问题不是"API 有但前端没入口"，而是前端入口指向了错误的 URL**——方向正好相反，这也解释了为什么单看代码"很完整"。

## 5. 跨类型一致性

| 能力 | 11 类行为差异 | 判定 |
|---|---|---|
| 打开方式 | 11 类都有通道行（`ConsumeSettingsPanel.vue:9-21` 按 type 渲染 mode+command），`consumeResource.ts:84 getConsumeChannels` 读取并生效 | ✅ 一致 |
| 隐私 | `work_directory` 不入隐私，且菜单项已按类型隐藏（`useInfoPanelActions.ts:159-177` 同时排除 `trashed`） | ✅ 一致，非静默失败 |
| 回收站 | `trash/restore/purge` 类型无关（`use_cases.py:445/449/463`）；purge 对 package 走 `purge_package` 移文件 | ✅ 一致 |
| 批量 | 统一 `POST /library/resources/batch`（`use_cases.py:469`），前端按 200 分片（`ResourceBrowser:241`）并汇总 ok/failed | ◐ 一致，但失败原因不展示（F-11） |
| 封面 | `allowsUserCover` 前端已按类型门控（`useInfoPanelDraft.ts:101`）；`cover_fallback` 仅 anime/av/comic（`type_profile.py`） | ◐ 一致，但视频/电影/音频无兜底封面策略（`未验证`：首帧封面是否可用） |
| 排序/筛选 | 每类专属 sort keys（image 4 个、novel 0 个、game 仅 path）；类型无 search_keys 时 FTS 仅命中标题/标签 | ◐ 有意差异，但 UI 未标注"该类不支持此筛选" |
| 分类 | 分类带 type，批量加分类跨类逐条失败（`use_cases.py:536-541 "category type mismatch"`），前端只显示失败条数 | ◐ 一致但有静默感 |
| 刮削 | 7 类有源、4 类（image/audio/model/work_dir）无源且 `capabilities.ts` 同步为 `scrape: null` | ✅ 一致 |
| capabilities 声称 | 前端全 10 类 `ready`（work_directory 无 capability 项） | ◐ `audio` 的歌词、`novel/comic` 的 OCR 与"ready"不符 |

## 6. 发现

> 编号 F-xx；严重度按"是否阻断已承诺的用户动作"判定；置信度 `高` = 有代码/实测证据，`中` = 静态推断需实测，`低` = 需外部核实。

### Blocker

#### F-01 三处 HTTP 路由前缀重复，PDF OCR 与音频歌词运行时全部 404
- **证据**：`apps/backend/app/library/api/lyrics.py:22` `APIRouter(prefix='/library')`，而 `apps/backend/app/main.py:301` 又 `include_router(library_router, prefix="/library")`；同文件路由 `@router.get('/resources/{resource_id}/lyrics')` 于是注册为 `/library/library/resources/{id}/lyrics`。`api/novel_ocr.py:36` `@router.get('/library/novel/ocr/engine')`、`:94` `@router.post('/library/novel/ocr')` 自带 `/library` 段，同样双前缀。OpenAPI 实测 287 个操作里只有 `/library/library/...` 三条，无正确路径。
- **前端**：`infrastructure/http/lyrics.ts:15` 调 `/library/resources/${id}/lyrics`（404 被 catch 成 `null`）；`infrastructure/http/novels.ts:85` POST `/library/novel/ocr`、`:257` GET `/library/novel/ocr/engine`。生成的类型契约已把错误路径固化：`domain/api-schema.d.ts:523/540/2389`。
- **影响**：`功能完成度审计:36/91`、`facts.md:18`、`by-type/novel.md:13` 声称已交付的"PDF 扫描版 OCR / 批注"中，批注可用、OCR 不可用；`功能完成度审计:71` 声称已交付的"音频歌词（内嵌/LRC/VTT/偏移）"在任何机器上都拿不到数据。副作用更坏：`loadOcr()` 无 catch（`useNovelAnnotations.ts:96-103`），404 变成未处理 Promise 拒绝，OCR 面板渲染为空。
- **建议**：路由定义统一为相对路径（同文件 `novel_ocr.py:213` 的 `/resources/{rid}/pdf-annotations` 就是正确写法），删掉 `lyrics.py:22` 的 prefix 或删掉三处硬编码 `/library`；补一条 HTTP 级契约测试：遍历 `infrastructure/http/*.ts` 中的字面路径断言存在于 `app.openapi()["paths"]`；`openapi:check` 增加该断言（当前只比对生成文件，天然对不上"手写调用"）。
- **置信度**：高（OpenAPI 实测 + 前端字面路径 + 11 个单测全绿但无 HTTP 层覆盖）。

### High

#### F-02 扫描版 PDF 小说首开在请求线程内同步 OCR 最多 200 页、无缓存，前端 10s 超时
- **证据**：`library/application/novels.py:307 _read_pdf`（"扫描版会退回本地 OCR"），`:327-329` 调 `ocr_pdf_pages`；`library/application/pdf_ocr.py:11-14` `MAX_PAGES=200`、`RENDER_SCALE=2.0`，逐页 `pypdfium2` 渲染 + `recognize_image`；调用链 `api/novels.py:82 read_novel` → `:97` 路由，**无 `asyncio.to_thread`**；前端 `infrastructure/http/client.ts:34 timeout: 10000`，`novels.ts` 的 `getNovelBook` 未 override。
- **影响**：一页 RapidOCR 通常 0.3–2s，200 页即数十秒到数分钟：前端 10s 必断，后端继续跑并占住事件循环（同期所有 API 变慢）；且每次打开都重跑（该路径无 `novel_ocr_cache` 命中，缓存只服务手动面板）。
- **建议**：把 OCR 变成后台任务（复用 `tasks` 基础设施），`GET /novel` 只返回"有文字层/正在 OCR/已完成"三态并附进度；结果按 `sha256` 缓存（`novel_ocr_cache` 已有 schema）；OCR 调用至少 `to_thread`。
- **置信度**：高（静态推演，耗时未实测）。

#### F-03 合集导出只导主文件、同步阻塞、无进度，前端用 10s 默认超时
- **证据**：`library/application/collection_export.py:19-56 export_collection`：`for` 循环 `shutil.copy2`，只取 `FILE_ROLE_PRIMARY`（`get_file_by_role`），无任务/进度/取消；剧集其余文件在 `import_service.py:506-519` 被标为 `episode`/`extra`；前端 `infrastructure/http/collections.ts:125 exportCollection` 无 timeout override。
- **影响**：番剧/AV/漫画/工作目录的"导出这个合集"导出的是**不完整副本**（第 1 集 / 第 1 页）；稍大合集前端先报超时、后端仍在拷，用户重试产生第二份拷贝。
- **建议**：导出走 `tasks`（复用 backup/relocate 的任务与进度条）；按文件角色全量导出或明确 UI 文案"仅导出主文件"；前端超时 override。
- **置信度**：高（静态）。

#### F-04 文档与代码双向漂移，且文档没有"证据列"，无法作为验收或排期依据
- **证据（文档低估实现）**：`收尾清单:101` 写"改库根路径/扫描根/适配器表/播放器渠道 未实现"，实际 `SystemPathsPanel.vue:274/371/443` 有迁移/备份/恢复、`ConsumeSettingsPanel.vue:9-21` 有 11 类打开方式；`功能完成度审计:5` 自己也承认"大量未完成其实是文档漂移"。
- **证据（文档高估实现）**：`功能完成度审计:36/91`、`facts.md:18`、`by-type/novel.md:13` 声称 OCR 已实现（实际 404）；`功能完成度审计:71` 声称歌词已实现（实际 404）。
- **影响**：排期会重做已完成项、验收会放过坏功能；本文 F-01/F-02 正是被"文档声称已交付"掩盖的典型。
- **建议**：能力表每行加"证据"列（`path:line` + 测试名/命令），并加一条 CI：文档中引用的路径必须存在；任何"已实现"必须能指向一个可执行验证（API 级测试或 E2E），不能只指向模块名。
- **置信度**：高（逐条比对）。

### Medium

#### F-05 两套 OCR 栈并存，文档只写一套，UI 只讲另一套
- **证据**：内置栈 `library/application/pdf_ocr.py:7/30` → `app/ai/infrastructure/image_ocr.py:11-13`（`rapidocr:3.10.0/pp-ocrv6-ch`，`requirements.txt:17` 已打包，**无需安装**）；外部栈 `library/application/ocr.py:1/36-53`（`tesseract` 子进程 + `--psm`，缺语言包直接报错）。手动面板走外部栈（`api/novel_ocr.py:19-22` 导入 `run_text_ocr`），自动路径走内置栈（`novels.py:327`）。UI 文案只讲 Tesseract：`views/NovelReader/index.vue:264` "已检测到 Tesseract"、`:283` "本机需安装 Tesseract 与语言包"。
- **影响**：同一功能两种依赖前提；无 tesseract 的机器上"自动 OCR 可用、手动提取不可用"，用户从 UI 无法得知；文档（`facts.md:18`）与代码（`ocr.py`）描述不一致。
- **建议**：收敛为一套（推荐 RapidOCR 全内置，tesseract 作为可选增强并在设置里显式），UI 文案与文档统一，`SUPPORTED_LANGUAGES` 与引擎能力对齐。
- **置信度**：高。

#### F-06 类型能力"真源"分裂四处，且已出现漂移
- **证据**：后端 `library/domain/type_profile.py:96-272`（`consume` 字段全仓无人读，`grep "\.consume"` 仅命中 settings 的 `ConsumeSettingsOut`）；前端 `domain/capabilities.ts:38-109`（导航/scrape/ai）；前端 `domain/libraryTypes.ts:58-240`（11 类，`allowsUserCover` 等）；前端 `infrastructure/consume/consumeResource.ts:16-30`（`DEFAULT_MODE`）。漂移实例：后端档案把 novel/comic 的 `consume` 写成 `shell-open`，前端实际走 `embedded` 阅读器。
- **影响**：任何"加一类/改一类行为"要改 4 处；本次已发现 1 处语义冲突，后续必再犯；后端字段无人消费说明设计意图未落地。
- **建议**：能力由后端单一档案下发（前端只做展示层），或前端档案作为唯一真源并由脚本生成后端校验；删除或接线 `consume` 字段。
- **置信度**：高。

#### F-07 未提交的 infra 漫画渠道：开关→候选→回填→封面的旅程在"依赖缺失"处不闭合
- **证据（旅程本身是通的）**：`scrape/application/providers/infra_comics.py`（224 行，未提交）定义 `KEY_PREFIX="infracomic"`、`PLATFORMS=("jmcomic","ehentai","nhentai")`，`search/detail` 都产 `SearchHit`/`ScrapeDetail`；`providers/__init__.py:151` 注册 `"infracomic": InfraComicProvider`、`:116-123` 有 manifest（`resource_types=(COMIC,)`、**无 `config_keys`**）、`:171` 把 `infracomic` 放进 `COMIC` 路由且 `enqueue_after_import=True`；前端 `SettingsModal/ScrapeSettingsPanel.vue:74-88` 有开关+说明、`:261/:313` 默认开、`ScrapeConfirmQueue/ScrapeCandidateList.vue:72` 有来源标签；`tests/test_infra_comics.py` 12 项通过（用 `hub_factory` 注入假 hub）。
- **证据（缺口在依赖与状态，不在链路）**：`:135 from infra.platforms.comics import Comics` 是**未声明依赖**——`requirements.txt`/`requirements-packaging.txt`（只有 `pyinstaller==6.22.3`）均无它；本机实际靠 editable 安装 `apps/backend/.venv/Lib/site-packages/__editable__.myloveou_infra_core-0.5.0.pth` 指向 `D:\Project\infra\infra-core\src`。`settings/application/providers.py:12-19` 的状态只由「开关 + apiKey」推导，无可用性探测 → 该渠道恒为 `status="ready"`。失败时的实际后果是**该渠道静默 0 候选**（`jobs.py:201-211` 逐渠道 `try/except: continue`，仅在所有渠道全失败时才 `raise`，`:222-226`），不是整单任务被污染（更正先前推测）。`by-type/comic.md` 未写依赖说明。
- **影响**：装好的桌面版（PyInstaller 打包不带 infra）里，开关显示"就绪"、候选里永远没有禁漫/EH/nhentai 三条源，且没有任何提示；维护者需要在两个仓库（本仓 + `D:\Project\infra`）之间对齐版本。
- **建议**：`provider_catalog` 增加 import 探测（`importlib.util.find_spec("infra")`），状态加 `needs_dependency` 并在设置页提示安装方式；`_open()` 收进 `try` 转 `ProviderError`；`requirements.txt` 用可选组（`extras`）声明 `infra` 并给版本上限；打包脚本显式决定是否内置。
- **置信度**：高（依赖声明、状态推导、容错分支均已读码确认；"打包产物缺 infra"由 `requirements-packaging.txt` 内容推断，未跑打包）。

#### F-08 首启零内容：种子数据函数无调用点，首屏价值为 0
- **证据**：`library/infrastructure/seed.py:37 seed_demo_if_empty` 无调用点；`app/main.py:160-215` 只在 `not is_new` 时 `replace_remote_demo_covers`。`EmptyGuide` 只给文案。
- **影响**：评估者/新用户第一次打开看不到任何东西，需自备媒体才能感知 11 类能力；与"第一形态是本地媒体库"的定位相互拖累（Part B 会再提）。
- **建议**：首启提供两条一键路径——"扫描本机图片目录"与"导入示例素材"；或空态里内嵌 3 张内置示例卡（随包分发、可删）。
- **置信度**：高（静态）。

#### F-09 AV 番号识别是逐条手工，未享受"导入后自动入队"
- **证据**：`library/application/av_import.py:13-27`（导入时补标题/番号/日期/片商，注释"即便没有番号也要落下来源目录"）；`providers/__init__.py:167` AV `enqueue_after_import=False`；识别入口在详情页 AV 面板（`POST /av-metadata`）。
- **影响**：AV 用户的真实素材形态是整目录数百条，当前必须逐条打开详情点"识别番号"；与自动入队的 video/anime/comic 体验不一致。
- **建议**：详情页/列表增加"批量识别番号"（本地解析，无需联网即可做），导入后提供默认关闭的"自动识别并刮削"开关。
- **置信度**：中（列表是否有隐藏批量入口未穷尽，`grep av-metadata` 只命中详情面板）。

#### F-11 批量失败只回计数，不展示原因，跨类型操作像"静默失败"
- **证据**：`use_cases.py:536-541` 失败项带 `message="category type mismatch"`；`infrastructure/http/resources.ts:166` 已把 `failed` 数组返回；`ResourceBrowser/index.vue:255-256` 只累加 `ok += / failed +=`，随后只弹计数。
- **影响**：用户在"混合类型选择 + 加分类"时看到"失败 3 项"，无从判断是权限、类型还是数据问题。
- **建议**：批量结果面板列出前 N 条失败原因（含 resource 标题），或至少按 reason 聚合。
- **置信度**：高。

### Low

#### F-12 无右键菜单 / 紧凑列表 / 按标签独立浏览 / 词表统计删除
- **证据**：`grep -rln "contextmenu"` 在 renderer 下 0 命中；`views/` 无 Tags 视图（标签仅作为 `BrowseControls` 过滤条件，`ResourceBrowser:146 tagIds`）；`收尾清单:100` 自认未实现。
- **影响**：标签治理（重命名合并、删除、看使用次数）缺失，库规模上去后是主要摩擦点（Part B table stakes）。
- **建议**：先做"标签管理弹窗"（列表 + 使用次数 + 删除/合并），成本低于右键菜单。
- **置信度**：高。

#### F-13 类型专属元数据字段的 UI 门控靠前端 `libraryTypes.ts` 复制，缺一致性测试
- **证据**：`useInfoPanelDraft.ts:101` 依赖 `profileFor(type).allowsUserCover`；后端同一语义在 `type_profile.py`（`allows_user_cover`）。两侧各自维护 11 条。
- **影响**：任一侧改动即产生"按钮出现但接口拒绝/文件不接受"或反之；当前未发现线上不一致，属结构性风险。
- **建议**：加快照测试比对前后端档案（字段级）。
- **置信度**：高。

#### F-14 "未验证"承诺没有代码标记，后续维护者会当已完成
- **证据**：`TODO/FIXME` 全仓仅 2 处（`App.vue:101/113`）；而 `功能完成度审计:102-103` 有"差分更新验证/完整 E2E/11 项人工验收"等待办，`收尾清单` 的 11 项 Electron 手工验收也未落成 issue 或注释。
- **影响**：`F-01` 这类"文档说完成、实际 404"的缺陷会被反复生产。
- **建议**：把未验证项写进 `todo.md` 并在对应代码处留 `// UNVERIFIED:` 标记，CI 统计数量。
- **置信度**：高。

## 7. 未覆盖

1. **真实素材端到端**：未启动 Electron、未导入真实媒体，播放器/阅读器/模型预览只做了接线核对（`未验证` 格）。
2. **联网刮削**：tmdb/bangumi/javbus/mangadex/infra 均未真实调用，候选质量、超时、回填字段完整性未验证（约束禁网）。
3. **未提交改动**：`git status` 里 infra 漫画相关文件未纳入版本控制，我按工作区现状读取；其"是否会被合入"是决策问题（Part B 讨论）。
4. **性能与容量**：未跑大库（本仓 `docs/product/容量与性能.md` 的结论未复核）。
5. **移动/多端**：明确 OUT，未评估。
6. **AI 能力质量**：OCR/向量/描述的实际准确率未评（只看链路）。

## 8. 结论

1. **广度成立、深度分层**：11 类 × 11 能力的矩阵里 108 格可用，真正的功能缺失只有"刮削不适用"这类合理排除；这不是一个"PPT 产品"。
2. **但有两处宣称已交付的功能在运行时是死的**：PDF OCR 与音频歌词，根因是 `main.py:301` 的前缀叠加造成 `/library/library/...`（F-01，Blocker）。
3. **测试体系给了虚假安全感**：`test_lyrics.py`/`test_pdf_ocr.py` 11 passed，但它们直调函数、不经 HTTP；`openapi:check` 只校验生成文件，正好绕过手写调用的错误路径。
4. **第二类缺陷是"请求内做重活"**：扫描版 PDF 同步 OCR 200 页（F-02）、合集导出同步拷贝（F-03），都撞在 10s 默认超时上，表现为"功能时好时坏/大文件必坏"。
5. **文档漂移是本仓最大的功能风险**，且方向双向：既低估已实现（迁移/备份/打开方式），又高估未实现（OCR/歌词），路线图因此失真（F-04）。
6. **类型能力有四处真源**（F-06），已出现语义冲突（后端说 shell-open、前端走内嵌），是"加第 12 类"时最可能翻车的地方。
7. **一致性整体好于预期**：隐私/回收站/打开方式/封面在 11 类上的门控都做了，静默失败集中在"批量原因不展示"与"未装依赖的渠道显示就绪"。
8. **修复优先级**：F-01（改三行路由 + 一条契约测试）→ F-02/F-03（挪进任务队列）→ F-04（文档加证据列）→ F-06（合并真源）→ F-07（依赖探测）。
