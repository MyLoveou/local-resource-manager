# 项目事实基线

> 只写**已确认**的实现与方向。推测标「未确认」。
> 约束/禁止项见 [浓缩基线](baseline.md) / [openspec/baseline.md](../../openspec/baseline.md)。
> 历次拍板见 [decisions.md](decisions.md)。

**最后核对**：2026-12-12 · v0.4.4（漫画 MangaDex + infra 三源刮削与压缩包拆页、AV JavBus 刮削、P1 深度批次收口；comic/model/av capability 已 `ready`；视频 S2/S3、音频进度、漫画章节/卷、游戏存档、设置导入导出/凭证加密/代理/监视排除、智能合集、多站点合并、工作目录文件树已落地）。资源库工作区、照片时间线、合集、角色/扮演者、地图、AI 图片检索与文案、备份恢复、Windows 生产包已实现（D-20261025-01）；下载方向仍为 D-20261007-01（不自建，委托第三方下载器）。仍缺：音频专辑/艺术家与 MusicBrainz、右键菜单/紧凑列表/词表治理、库根路径、代码签名（E2E 已有 4 个 spec，仅 nightly 跑、未在 runner 实跑验证）。2026-12-12 审查批次起，本文把「代码已修」与「发布包已实测」分开标注：B1 路由、B2 迁移事务、隐私面、导入短事务、键盘可达性、F7 打包链路均已按工作树核对；infra 渠道冻结后端 `--check-infra` 通过，但 electron-builder 新安装包未重出，见文末「2026-12-12 能力证据表」。

---

## 一、项目实现（现状）

### 做什么（仓库里真实存在）

- 产品一句话：单机桌面工作台的**第一形态**是本地媒体库（图片/视频）；后续在同一壳里扩展工作上下文、模型/游戏等类型，以及设计系统与 AI 资产。
- 已交付（代码在库内，2026-10-25 完成 Electron 全量手验）：
  - 启动 Electron 窗口；主进程拉起本机 FastAPI；健康检查通过后才开窗。首页按类型计数，并列出进行中工作与最近消费。
  - 十一种类型（图片/视频/电影/番剧/AV/音频/小说/游戏/模型/漫画/工作目录）都能导入并最低打开：图片查看器（含跨页）、视频与番剧/AV 选集播放、音频 Howler、模型 glTF/GLB/OBJ/FBX/STL 预览、小说/漫画内置阅读器（小说支持 EPUB/PDF/MOBI/AZW3/TXT，PDF 扫描版 OCR 由后台任务用内置 RapidOCR 识别（sha256 缓存）与页批注；阅读器「提取文本」走同一套内置 RapidOCR，支持 `chi_sim` / `eng`，无需安装 Tesseract 或语言包；漫画支持页书签/章节/卷）。游戏默认只登记路径。
  - 虚拟网格 + 触底分页；信息栏可保存评分/分类/标签/待办/简介、弹窗编辑、换封面。回收站软删、恢复、彻底删除库内包、批量模式（T10–T16 已手验）。全类型「打开所在位置」。
  - 顶栏导入：选类型与文件/文件夹，复制进库并 sha256 去重。新导入写 `thumbs/grid.webp`；旧资源仍可能拉原图。封面：手选锁定、旁海报、抽帧、音频内嵌、exe/lnk、EPUB/PDF/cbz。图片 EXIF 拍摄时间可手改；机身/镜头/ISO/光圈/快门只读展示（Pillow，不写回文件）。拍摄时间旧库不自动回填（有独立回填接口）。
  - 番剧/AV：作品级 Resource + 季集树（A-min）。整理、字幕组仍 OUT；AV 演员以 `resource_persons` 记录并可写角色名，独立演员页/双列表仍 OUT。
  - 搜排：标题/作者/描述/分类/标签/文件名 LIKE；顶栏跨类型；标签多选 AND。壳层主题：内置 + 一份本机 css，顶栏批量条。
  - 刮削：`/scrape/jobs` 搜索与确认回填。视频 TMDB + B 站公开稿件（BV、链接或名称）。番剧 Bangumi + 蜜柑发现。图片刮削已决定移除（D-20261129-01）。AV 为本地 `avcode` + JavBus 公开页：番号识别后可补标题/发行日/片商/导演/类别/演员/封面；JavBus 需要可用网络/代理且可能遇到年龄门，失败时保留本地番号结果。确认队列按字段勾选。**番剧按季刮削**（D-20261122-01）：`scrape_jobs.season` 记录目标，预览旧值与写入都按季；贴 `bgm.tv/subject/N` 或 `bangumi:N` 可直取条目；作品级档案在第 1 季没有自有档案时同步为第 1 季档案；季封面落 `seasonNN-cover.*`（role=`season_cover`），季面板在季无档案时回退展示作品级档案；蜜柑候选标题/海报按真实搜索结果解析。
  - 下载：**已移除**（D-20261007-01）：不自建下载，统一委托第三方成熟下载器；原 HTTP 直链/磁力第一刀代码与测试已删除。下载产物按下载器自身目录结构存放，本应用不管理；入库只靠监视下载目录增量导入。
  - 设置：刮削凭证、系统路径与备份、按类型的消费渠道（内嵌 / 系统 / 自定义命令；工作目录默认只留在工作台）。自定义命令由主进程拆词执行，`{path}` 单独成参。支持设置 JSON 导出/合并导入（导出凭证需二次确认）、本机密钥加密凭证（换机需重填）、代理/网络模式、监视目录排除规则。
  - 工作目录：顶栏添加本地文件夹（只登记路径，不复制不扫描）。信息栏待办与备注；详情页只读文件树；项目状态（在办/暂停/完成等）与最近文件/上次位置已落库。再次点击不打开文件夹。回收站里的同一路径再次添加会恢复。
  - Notify：`notify` Facade；后端起不来或中途退出时右下角 Push。视图内旧提示已全部迁完（2026-09-27，全库无 `useMessage`）。
  - 导入进度：按阶段展示（校验 → 复制 → 探测 → 封面 → 缩略图 → 入队刮削），前端 ImportWizard 逐步显示。
  - 书签与隐私库：书签支持添加/编辑/删除、分组筛选；支持浏览器 Netscape HTML/JSON 导入导出，以及直接从 Chrome/Edge/Brave `Bookmarks` JSON、Firefox `places.sqlite` 选择配置导入；隐私库改为「隐藏已导入资源」：资源加 `private` 标志（迁移 0064），分类加 `private`（迁移 0077，整棵子树隐藏），密码只存 scrypt 派生值，锁定态下列表/统计/作者/人物/AI 检索/合集成员统一过滤，解锁后回原库查看，批量栏可隐藏/取消隐藏；锁定态不显示隐私动作与菜单入口。
- **尚未实现**（需求或路线有，工作区没有可用入口）：
  - 改库根路径、扫描根、适配器表管理、播放器渠道。
  - 右键菜单、紧凑列表、FTS5 独立入口、按标签独立浏览、词表统计与删除。
  - SearXNG、Pixiv 登录、适配器配置表、远程索引。
  - 番剧/AV 第二刀（规范重命名、增删集、字幕组、女优独立页、集封面双列表）。
  - rqbit / yt-dlp（下载委托第三方，D-20261007-01）。
  - 音频专辑/艺术家实体、音频时间线、MusicBrainz；跨页面播放队列仍随播放器打开列表生成。
  - Skill 管理、资产导出包；设计令牌、提示词工作室、设置导出/加密已实现。
  - 常驻文件监视源目录**已实现**（`watch-source-dirs`，2026-10-07）：按类型配置监视目录、事件按类型派发、启动/设置后补扫、自动导入（sha256 去重、攒批并发、**anime/av 目录级增量挂集**）、前端轮询软刷新；待 Electron 手验。
  - **批量打标 + 合集导出已实现**（`batch-tag-export`，2026-10-07）：批量端点扩展 `add_tags`（只加不删、幂等、多标签）；顶栏批量条「打标」输入框；合集成员页「导出」按钮，按成员顺序复制主文件到所选目录，命名 `{序号3位}_{安全标题}{后缀}`，缺失文件跳过计数；命名规则为纯函数算法切片；后端 14 个新单测，待 Electron 手验。漫展返图工作流：**按 coser 建分类**（分类词表既有能力，零开发）。
  - **合集交互收口**（2026-10-18）：加入合集改为「勾选暂存 + 取消/确定」；主列表默认隐藏合集成员（类型页/全库混排/首页 by_type），「显示合集内资源」为全局持久化开关（合集列表页头部/类型页工具栏），搜索与回收站不受影响；合集详情支持按分类/标签（AND）筛选成员；合集详情可删除（只删关系、资源保留）；**批量选中可加入合集**（弹窗选已有/新建，返回 added/skipped/missing，超过 200 项前端分批；只加关系）；普通浏览恢复选中描边、合集卡不可选中；后端 +4 单测（181 passed）。
  - **照片时间线已实现**（`photo-timeline-map`，2026-10-18）：独立「时间线」页（时间线/网格）；时间线为 **Justified 照片流**（粘性年/月 + 日段 + 逐行等高照片，`justified-layout`）；图片类型页/时间线网格同样 Justified（列表附 primary 宽高）；**包含本机拍摄的 video**（ffprobe `creation_time`，内嵌 ffprobe，时长角标，双击播放）；按拍摄日分组 + 未知时间组；每图「计入时间线」三态（默认按 EXIF/creation_time 自动）；年/月/分类/标签筛选；旧图回填（拍摄时间 + GPS，不改原图、不覆盖手动可见性）；导入解析 GPS；导入向导可选「计入时间线」；取消计入后时间线保留滚动位置；图片页批量选择后可继续加载（底部兜底按钮 + nearEnd 重置）；**地图视图已实现**（Leaflet + MarkerCluster + LayersControl，GPS 点聚类、点击打开资源）；后端 201 测试通过。
  - **资源库工作区已实现**（`library-workspace`，2026-10-19）：资源库统一路由 `/library/:type`，类型 tabs + 可折叠分类树 + 网格（资源库地图占位已移除；地图为独立顶级入口）；分类改为**每类型独立树**（`0018` 迁移、多对多 `resource_categories`、最多 4 层、单节点筛选含后代、`待整理分类` 系统根、多分类赋值）；保存时间线 `saved_views`（多分类并集、无成员表、默认排除未知时间）；首页 `/library/home` 聚合最近添加/合集/时间线；首页概览按类型展示最近图片/视频叠图 + 数量，最近消费展示封面/类型/动作/时长/时间；合集 D 叠图卡（`previewThumbnails≤3`）；批量 Ctrl/Shift/Esc；旧类型路由与 `/photos` 重定向；迁移在真实库副本对账通过；198 测试，打包已重出（0.1.2）。数据变更统一走按 scope 的 `library.invalidate`：批量分类后资源列表/分类树/首页自动失效重取，分类树 HTTP 层不再保留第二份缓存。
  - **时间线中心已实现**（`timeline-hub`，2026-10-19）：一级「时间线」入口；保存时间线支持 scope（图片/视频/全部媒体）、图片/视频分类分别包含/排除、标签/日期/未知时间；`/timelines/all` 内置全部媒体；详情竖向 Justified；编辑/删除规则；`/photos` 重定向；首页时间线卡片跳详情；无成员表。
  - **时间线备注与地点已实现**（`timeline-annotations`，2026-10-20）：`0020` 新增 `timeline_notes`；日期备注为全局单条，保存时间线备注为单条；标题/正文/地点名；`/library/timeline-notes` CRUD；时间线日段显示/编辑日期备注，时间线详情显示/编辑备注；地点名不写 EXIF，无反向地理编码；地图使用照片 GPS。
  - **角色 + 作品维度第一刀已实现**（`photo-management-next` R3，2026-10-22）：`0023` 新增 works/characters/character_aliases/resource_characters；角色 CRUD（名称、别名、作品、简介、封面默认取最近关联资源）、资源多角色、批量设置角色、角色合并；`/characters` 聚合图片/视频、时间线和所在合集；类型页/时间线/地图支持按角色筛选；扮演者暂用标签过渡，不建一等实体。
  - **扮演者实体已实现**（`person-dimension`，2026-10-22）：`0024` 新增 persons/person_aliases/resource_persons；扮演者 CRUD、别名、资源多对多、批量设置、合并；`/persons` 人物页聚合图片/视频并显示相关角色；类型页/时间线/地图支持按扮演者筛选；角色↔扮演者通过共同关联资源派生。
  - **地图/GPS 已实现**（`photo-timeline-map` 后续，2026-10-20；2026-10-21 切换引擎并独立入口）：顶级「地图」`/maps` 与 `/maps/:id` 使用 Leaflet + MarkerCluster，内置 LayersControl 切换 OSM/Esri 浅色/深色底图，按 GPS 聚类；地图规则复用 `saved_views` 的 `kind='map'`，可新建/编辑/删除；`resources.map_visible` 独立控制加入地图（NULL=有 GPS 自动纳入，1=加入，0=排除），导入向导与信息栏可设置；图片/视频均解析 GPS（视频读取 ffprobe location/QuickTime ISO6709），地图查询使用 GPS + `map_visible`，不依赖时间线可见性；聚合点取簇内首张缩略图并叠加数量角标，单点使用缩略图圆形标记；点击聚合点查看该位置缩略图，点击缩略图打开资源，打开资源后保留聚合面板；右侧「城市 / 地点」面板使用本地城市库做最近城市分组（不上传坐标），点击城市聚焦；`PhotoTile` 返回 `lat/lng`；不引入反向地理编码或轨迹；OSM/Esri 在线瓦片会暴露当前地图视口/瓦片请求，不上传照片或精确坐标字段。
  - **应用内更新已实现**（`app-update`，2026-10-18）：electron-updater + GitHub Releases；启动/设置页检查、更新公告、下载、重启安装；版本 0.1.1 为首个 updater 版本（需手动装一次），之后 `v*` tag 由 CI 发布 Release；**v0.1.2 Release 已于 2026-10-19 发布成功（5 个资产）**；更新说明清洗、下载速度/剩余时间、手动下载兜底已在工作区实现，**不在 0.1.2 包内，待下个版本发布**；仍未签名，自动更新慢受 GitHub 网络影响；完整更新链路待安装版手验。
  - **分区可见性已实现**（`section-visibility`，2026-10-07；2026-12-05 改为设置开关）：设置 →「界面」按类型开关，持久化到 `sectionVisibility` store（localStorage `hiddenTypes`，默认 `av/game/model`；漫画已从默认隐藏移除）；菜单、路由守卫、类型页、首页概览卡、导入向导统一读该 store，`domain/visibility.ts` 只留纯谓词；侧栏菜单仍由 `domain/capabilities.ts` 的 `status` 派生（`adapting` 标「适配中」，`planned` 不进菜单）。
  - **类型优先 IA 第一刀已实现**（`ia-v2`，2026-11-29）：侧栏改为「资源库（九类）/组织（合集/搜索/回收站）/工具（AI/提示词）」；角色/人物/时间线/地图新增 `/library/:type/...` 入口，列表按关联资源类型过滤（后端 `?type=`，`resourceCount` 只统计该类型）；旧路径保留、详情深链不变；能力表 `domain/capabilities.ts` 为菜单与类型内入口唯一来源；文档见 `docs/requirements/features/ia-v2/设计.md`。
  - **i18n 与搜索真源已收口**（2026-11-29）：1036 个哈希键改为可读 camelCase 键，zh/en 同步补全，en.ts 不再是中文副本；57 处硬编码中文抽为 key；搜索词唯一写入 `browseQuery.setQuery`（顶栏/搜索页/浏览筛选只派生）；合集写入走 `ensureCollection`/`addResourceIds`；实体编辑器、列表页、详情页、播放器骨架抽为共享组件/hook；新增 `check:import-boundaries` 与 `openapi:check` 发布门禁。
  - **A/B 收尾已实现**（`post-audit-backlog`，2026-12-04）：导入忽略规则（fnmatch 路径段 + 最小字节）统一作用于预览、确认导入与目录监视；剧集维护可在入库后追加/移除（去重、同槽 409、清理字幕/进度/孤立封面）；刮削撤销只回滚 title/synopsis 且保留手改；时间线 keyset 分页（`limit`/`cursor`/`hasMore`/`nextCursor`，迁移 0049 索引）与 500/页虚拟网格；地图按视口经纬度过滤；搜索迁移 0050 建 FTS5 trigram 索引（q≥3 走 MATCH，短查询与 tag/分类/路径保留 LIKE），10k 搜索 90.8→61.9ms；50k 基准首屏 103ms、时间线 1.55s；后端 560 passed + 16 subtests，桌面 56 tests。
   - **AI 工作台与导入计划已实现**（`ai-workbench`，2026-12-01）：图片 OCR/视觉向量/描述/标签各自独立运行，索引快照可回退；导入计划可逐文件改季/集/特典/排除；导入/刮削/AI/模型下载/迁移/更新共用一套进度；字幕命中可定位播放并选轨。
   - **设计令牌门禁与 2026-12-05 收尾**（`design-tokens`，2026-12-05）：`scripts/check-design-tokens.mjs` + 基线扫描裸 hex/px 字号，纳入 `check:desktop`；剧集支持改集号与替换文件（迁移字幕/进度）；刮削撤销扩到标签/封面（旧封面保留 `cover_previous`），仅回滚未被手改字段；忽略规则支持扩展名/最大深度并返回 `ignored[]`；近重复阈值 4–16 可调、批量保留/回收站；封面变更改为单行 patch 不刷新列表；设计文档见 `docs/UI/design-system.md`。
  - **Windows 生产包与校验流水线已实现**（`production-packaging`，2026-10-07）：`pnpm release:win` 一条命令产出 NSIS 安装包 + 绿色版 zip + SHA256；后端 PyInstaller onedir 随包（无需用户 Python）；生产态数据/日志落 `%APPDATA%/local-resource-manager`；verify 强制冻结后端 `/health` 冒烟；GitHub Actions `release-windows.yml` 复用同一入口；应用图标已设计（`build/icon.ico`，`build/generate-icon.py` 可复现）；安装目录默认 `%LOCALAPPDATA%\Programs\资源管理器`（可执行名保持 ASCII）；安装器提供「创建桌面快捷方式」复选框（默认勾选，静默安装仍创建）；安装与 dev 手工回归待跑。

### 怎么做的（路径级）

| 层 | 技术 | 目录 / 入口 | 备注 |
|----|------|-------------|------|
| 桌面壳 | Electron 44 + TS | `apps/desktop/src/main` | `spawn` uvicorn；动态端口；`additionalArguments` 注入 URL/token |
| UI | Vue 3 + Vite + naive-ui + Pinia + vue-router | `apps/desktop/src/renderer/src` | 四层：`ui` / `application` / `domain` / `infrastructure` |
| 后端 | FastAPI + uvicorn | `apps/backend/app/main.py` | **一个进程**，`include_router`：`/library` `/scrape` `/ai` `/settings` |
| 数据 | SQLite + SQLAlchemy async + aiosqlite | `apps/backend/app/shared/db` | WAL；启动 `ensure_db`；**新库不再 demo seed** |
| 鉴权 | 主进程生成 token，axios Bearer | `apps/backend/app/shared/middleware/auth.py` | 后端校验 Bearer；媒体 `/content` 使用短期 path-bound 签名 URL |

- 主数据流：渲染进程 axios → `http://127.0.0.1:<port>/library/...` → `LibraryQueryService` → `ResourceRepository` → SQLite。
- 关键模块：
  - `apps/desktop/src/main/infrastructure/services/` — 端口、配置、spawn、停进程
  - `apps/backend/app/library/api/` — health / overview / resources / imports
  - `apps/desktop/src/renderer/src/hooks/useResourcePage.ts` — 分页列表状态
  - `apps/desktop/src/renderer/src/application/stores/selection.ts` — 当前选中 id
  - `apps/backend/app/scrape/` — 刮削任务与渠道；确认回填走 library 封面与仓储
  - `apps/backend/app/ai/` — CLIP/YOLO 索引、VLM/WD14 文案、检索与相似图
- 构建 / 启动：见浓缩基线。

### 实现边界（已确认）

- 本仓负责：桌面壳、本机后端、SQLite 资源库、后续自建抓取与内置下载编排。
- 本仓不负责：移动端、多用户账号、在线流媒体服务、资源分享。
- 已知债（有路径）：
  - `useResourceHandle.refreshResourceList` 不更新 `useResourcePage.items` — 已由按 scope 的 `library.invalidate` 让资源列表 reset（待手工验网格）。
  - README 仍写「无业务代码 / mount 双应用」，与现状不符。
  - 路线图 `docs/design/00-路线图与里程碑.md` 进度表仍是 **2026-09-23** 基线，未逐项重写；2026-12-09 的 P0/P1 收口以本文件与《功能完成度审计-2026-12》第五节为准，路线图里的“设置未做/AV 不做”等旧判断不再代表现状。
  - 导入 `phase=probe`：Pillow 宽高与 **EXIF 拍摄时间**；ffprobe 视频字段。图片拍摄可 PATCH 手改。缺列面板「—」。开发阶段以清库重导代替回填。

---

## 二、项目方向（已确认 · 2026-09-12 叠加 L1）

### 要成为什么

- **近端（A · 媒体库）**：每种库类型先具备 **导入 + 最低消费**。类型含图片、视频、电影、番剧、AV、音频、小说、游戏、模型、**漫画**。漫画为本刀独立 type（D-20260917-02）。小说/漫画内置阅读器已实现；音频/模型用成熟库内置播/预览。游戏默认扫描登记源路径（D-20260917-03）。合集仍后置。抓取与下载只提前了第一刀，不等于原文 M3/M5 做完。
- **中段（B · 不完整工作台）**：在 A 可用之后，加工作目录 + 消费渠道（按类型打开），**不是** WCH 草案的完整形态。
- **远期可扩展类型**：模型文件（含预览）、游戏（单机 / Gal / 黄油等）。菜单占位可早出现，能力按类型插件化加。
- **功能模块骨架**（规划用，未逐项定稿）：见 [module-map.md](module-map.md)。
- **远期资产域**（不挡 A）：设计系统管理、AI 提示词、Skill、导出。
- 明确不做（方向级）：在线播放平台、移动端、多用户、对外社交分享；下载不含 ED2K/WebDAV。

### 原则（已拍板）

- 产品：单机本地优先；先闭环媒体库，再长工作台；类型与资产域可插拔，避免为远期功能改死核心模型。
- 导入：用户选择文件或目录**一次**；媒体默认**复制**进库并写库、算元数据；**游戏默认只登记路径**（可选手动复制）。**新导入 owned 包内生成网格缩略图**（`thumbs/grid.webp`）；前端只选路径。**允许对用户显式添加的源目录做常驻监视**（D-20260927-01，事件增量），**不把源目录登记为可再扫的根**。
- 分类与标签为**独立词表**；资源面板可新建词条并点保存挂上。词条统计/删除管理的需求已于 2026-09-27 定稿（`D-20260927-02`），**尚未实现**。
- **资源组织后续（2026-10-19）**：角色/人脸（R3/R4）、反向地理编码/轨迹、时间线成员表仍 OUT；当前已落地「资源为底层 + 每类型分类树 + 资源库视图 + 保存筛选时间线 + GPS 地图 + 日期/时间线备注」。
- 三栏信息栏默认不折叠（L1，未改口）。
- 技术：Electron+Vue；单一 FastAPI 进程；SQLite。抓取直连官方 API 与页面 Open Graph（SearXNG 未做，D-20260923-05）。下载：**不自建，委托第三方成熟下载器**（D-20261007-01）；下载产物经监视目录入库。
- 契约：DB snake_case ↔ API JSON camelCase。JSON 业务响应统一信封 `{ code, status, message, data }`（成功 `code=0`）；文件流与 OpenAPI 不包；前端 axios 解开 `data`。

### 近期顺序

1. **A-min（所有库最低消费）**：各类型导入策略 + 列表/详情/回收站 + 该类型基本打开方式（图看、视频播、番剧/AV 选集播、音频播、小说读、游戏启动、模型预览或系统打开）。
2. 收口已有图/视频闭环缺口（列表与删除一致、播放稳定）。
3. **A-plus**：搜排 LIKE、抓取（视频/番剧/AV/漫画页面链接）已手验；下载已改道（D-20261007-01 不自建）。**已实现并手验**：合集（`library-collections`：跨类型多对多、手动排序、全库视图混排合集卡、监视视频目录自动归集、bilidown EP 前缀）、监视目录自动导入（`watch-source-dirs`）、设置导入导出/凭证加密/代理/监视排除、智能合集与分类并集。**需求已定稿待实现**：词表治理（`D-20260927-02`）、主题令牌后续。仍后置：系列整理与档案、画廊沉浸、SearXNG、远程索引（D-20260919-09）、音频专辑/艺术家与 MusicBrainz。
4. **B 不完整工作台**：需求已于 2026-09-27 定稿（`D-20260927-05`），主体已编码并手验，不再返工。
5. 设计系统、提示词、Skill、导出：远期资产域，单独立项。

与单功能稿冲突时：以本文**已确认**方向为准。WCH 已定稿（`D-20260927-05`）；高级能力不得插队挡住「某类型还不能打开」。

---

## 未确认

- 导出的第一刀导出什么（资源库备份 / 设计系统包 / 提示词与 Skill 包）。
- 设计系统、提示词、Skill 是独立顶栏域，还是「资源类型」的一种。
- `theme-tokens` 的令牌覆盖面（Q1–Q4，见 `docs/requirements/features/theme-tokens/需求.md`）。
- `quality-and-deploy` 的 S1（设置页）/ S2（下载与刮削弹层）具体现象：未给出前保持 OUT。
- 新能力是否一律 `features/<id>/需求.md`。三个早期 change 已归档（D-20260923-01）。
- metadata-panel 的 T7–T12 已按用户授权归档（D-20260923-03），本会话未重跑 Electron。
- 参考产品全功能对照与路线见 [reference-landscape.md](reference-landscape.md)；A-min 已拍板（D-20260917-01）。库类型打开方式见 D-20260917-02。
- 后续还能加哪些能力、建议顺序见 [后续能力规划.md](后续能力规划.md)（草案，未拍板）。

改实现或改方向：先记 `decisions.md`，再改本文对应句。

## 2026-12-06 P1 深度批次

- AI 助手：`/ai/assistant/{chat,stream,history,settings}`；对话落 `assistant_messages`（最近 200 条）；OpenAI/Ollama 工具调用 `library_stats`、`recent_resources`；`tools` 不受支持时退回普通回复；未配置模型时工具栏隐藏入口、设置页仍可配置。
- 库健康：`POST /library/health/fix`（missing_cover/unscraped，支持 dry_run 与 resource_ids）与 `GET /library/health/issues/{key}`；健康页可批量修复并查看条目跳转。
- 人物资料：`person_profiles` + `GET/PUT /library/persons/{id}/profile`；人物详情可编辑头像/简介/链接。
- 合集：重命名弹窗可同时编辑描述。
- RAW：应用内用相机内嵌 JPEG 生成预览/网格缩略图（ARW/CR2/CR3/NEF/DNG/RAF/ORF/RW2/PEF/SRW）；无内嵌预览时提示用系统看图打开。

## 2026-12-09 P0/P1 收口与 AV 刮削

- **AV**：本地番号解析（FC2/HEYZO/标准番号）+ JavBus 公开页；`avcode`/`javbus` 双来源，补标题/发行日/片商/导演/类别/演员/封面；导入时可写本地番号元数据；详情有 AV 专属元数据面板；`resource_persons.character` 记录角色名。JavBus 需要可用网络/代理，年龄门或超时回退本地番号。
- **漫画**：阅读器、页级书签、手动章节页范围、卷号；MangaDex 专用刮削 + infra 三源（禁漫/E-Hentai/nhentai，只读搜索与详情，不下载章节）+ Bangumi 兜底，导入后自动入队（2026-12-12：冻结后端打包链路已修，`--check-infra` 通过；electron-builder 新安装包未重出，旧 0.4.4 包实测缺渠道，见文末证据表）；CBZ/ZIP、CBT/TAR、CB7/7Z 自动拆页，CBR/RAR 依赖外部 UnRAR；`comic` capability 已 `ready`，默认可见。
- **模型**：Three.js 预览 glTF/GLB/OBJ/FBX/STL，自动取景、轨道控制、GLTF/FBX 首段动画；capability 已 `ready`。
- **视频**：S2 上下集/自动连播/空格与方向键/音量/F 快捷键；S3 ffprobe 采集音轨编码/声道/语言，信息栏展示，列表支持编码/音轨/分辨率/时长/码率/帧率筛选。
- **音频**：播放进度复用 `playback_progress`，打开续播，5 秒/暂停/切歌保存，95% 看完从头。
- **设置**：JSON 导出/合并导入（凭证导出二次确认）、本机密钥加密、代理/网络模式、监视目录排除规则、系统路径备份恢复。
- **资源库**：批量加入/移出多个合集、智能合集、分类多节点并集、时间线网格；隐私库锁定态过滤列表/统计/作者/人物/AI/合集成员。
- **工作目录**：只读文件树、项目状态、待办/备注、上次位置、最近 10 个文件。
- **元数据**：多站点字段合并（空值不覆盖）、角色/演员结构化、AV/漫画/游戏路由到各自来源。
- **刮削交互**：搜索中显示加载骨架/进度，不再用空占位；封面缩略图与候选字段对照。
- **仍缺**：音频专辑/艺术家与 MusicBrainz、音频时间线、右键菜单、紧凑列表、按标签独立浏览、词表统计/删除、库根路径、发布签名、差分更新验证、完整 E2E 与 11 项 Electron 手验。

## 2026-12-12 审查修复批次：能力证据表与口径校正

> 目的：消除 F10（文档漂移）——把「声称已落地」改成「能力 → 状态 → 证据（path:line / 测试名）」。
> 口径：状态三档 **可用 / 有条件可用 / 未落地**；证据行号取 2026-12-12 工作树（含本批未提交修复）。完整 API 清单见 [api-inventory.md](../architecture/api-inventory.md)。
> 原则：**代码已写 ≠ 发布包已实测**；未验证的写「未验证」，不写「已完成」。

| 能力 / 修复 | 状态 | 证据（路由 / 测试） | 限制 |
|---|---|---|---|
| B1 音频歌词路由 | 可用（修复后） | `library/api/lyrics.py:116`（去 prefix，路径 `/resources/{rid}/lyrics`）；`tests/test_lyrics.py`、`tests/test_http_contract.py::test_b1_endpoints_mounted_once_under_library` | 修复前实际挂载 `/library/library/...`，运行时 404 |
| B1 扫描版 PDF OCR 路由 | 可用 | `library/api/novel_ocr.py`（`prefix='/novel/ocr'`）、`library/application/ocr.py`、`pdf_ocr.py`、`ocr_jobs.py`；`tests/test_novel_ocr.py`、`test_pdf_ocr.py`、`test_ocr_engine.py`、`test_ocr_jobs.py`、`test_ocr_job_persistence.py`、`test_http_contract.py::test_b1_endpoints_mounted_once_under_library` | 后台任务 + `novel_ocr_cache` sha256 缓存；自动阅读与手动提取统一走内置 RapidOCR（`ai/infrastructure/image_ocr.py`），语言仅 `chi_sim` / `eng`，`psm` 仅兼容保留；真实扫描件识别准确率未评估（`image_ocr.py` 有 UNVERIFIED 标记） |
| 路由契约门禁 | 可用 | `tests/test_http_contract.py`（无双 `/library` 前缀、B1 三端点、前端字面路径 ⊆ OpenAPI）；CI `check.yml:124` 跑 `test_http_contract*.py` | 只校验字面路径，动态拼接仍靠类型 |
| B2 迁移事务 + 升级前快照 | 可用 | `shared/db/migrations.py`（脚本 + `schema_version` 同事务、失败 ROLLBACK；升级前 `backup_database`，快照失败拒绝迁移）；`tests/test_db_migration_transaction.py`（6 条） | 76 条迁移脚本；旧实现已造成漂移的库重放仍会报 duplicate column（现在原子回滚 + 带快照 + 可读错误） |
| F4 隐私内容守卫 | 可用 | `library/api/resources.py:169`、`:184` 取文件前 `is_visible()`（`repositories_resources.py:377`）；`tests/test_privacy_content_gate.py::test_locked_content_is_404_and_unlocked_is_200` | 锁定态 404 与「文件不存在」同文案，不泄露存在性 |
| F4 CORS `null` Origin | 可用 | `shared/config.py:24-33` 移除 `null`；新增 `shared/middleware/file_origin.py`（`main.py:302` 注册）；`test_privacy_content_gate.py::test_null_origin_without_token_gets_no_cors_header`、`::test_null_origin_preflight_is_answered` | 打包版 `loadFile()` Origin 为 `null`，仅正确 token / 合法媒体签名放行；dev `localhost:5173` 仍由 CORSMiddleware 放行 |
| F4 解锁限速 | 可用 | `library/infrastructure/privacy_gate.py`（5 次/30s 窗口、`Retry-After`）；`test_privacy_content_gate.py::test_repeated_failures_back_off` | 未配置与密码错返回同一 403；`lock()` 不重置退避（避免成为绕过口） |
| F3 导入短事务 + 失败清理 | 可用 | `library/application/import_service.py`（复制/probe 到 `.staging-<token>` 后短事务；`_run_pooled` 用 `asyncio.wait(FIRST_EXCEPTION)` 取消兄弟任务并清理）；`tests/test_import_short_transaction.py`（4 条） | 锁不再覆盖复制/ffprobe；`IntegrityError` → skipped_duplicate，`OSError` → skipped_error |
| F6 刮削超时 | 可用 | 默认 total 60s / connect 10s（`SCRAPE_HTTP_TIMEOUT` / `SCRAPE_CONNECT_TIMEOUT` 可覆盖）；业务超时 120s（`SCRAPE_JOB_TIMEOUT`，0 关闭）；网络阶段移出 `background_write`；`tests/test_scrape_timeout.py`（6 条） | 需网络未实测真实站点；超时错误文案已统一 |
| F7 infra 三源渠道 | **有条件可用** | `apps/backend/vendor/infra/*.whl`（core/platforms 0.5.1）+ `requirements.txt`/`requirements.lock` + `packaging/backend.spec` + `scripts/verify-release.mjs --check-infra`；`test_infra_comics.py`（6 passed，t16）、`test_infra_novels.py` | 冻结后端 `--check-infra` 通过；**electron-builder 新安装包未重出**，旧 0.4.4 包实测缺渠道（`verify-release` exit 1）。发布包是否含渠道：未验证 |
| F7 依赖锁定与安装口径 | 可用 | `apps/backend/requirements.lock`（78 行运行时）/`requirements-dev.lock`（87 行 test 依赖）；`scripts/install-backend-deps.mjs`（CI/release 唯一安装入口，`--check` 离线比对锁文件，`--dev` 装 test 依赖；有 `uv` 走 `uv pip sync`，否则 `pip install -r`）；`apps/backend/vendor/infra/*.whl` 由脚本直接装，不从 PyPI 解析 | 锁文件是 2026-12-12 一次性冻结（未接 dependabot 自动更新）；`install-backend-deps.mjs --dev` 会把开发机 venv 的 editable infra 换成 wheel 版，恢复命令见 `apps/backend/vendor/infra/README.md` |
| F7 发布校验（真实安装包） | **有条件可用** | `scripts/verify-release.mjs`：产物齐全 → `latest.yml`/blockmap → `tag ↔ package.json` 版本 → 签名（`Get-AuthenticodeSignature`） → 安装 NSIS → 启动 Electron 冒烟 → 安装后的后端 `--check-infra`/`/health` → 卸载残留；2026-12-12 对 0.4.4 产物实测：安装 OK、Electron 冒烟 OK（进程存活且写日志）、卸载无残留、blockmap OK、签名 NotSigned（warn） | 默认需 20 分钟 electron 构建才产新包；无 tag 时该项 warn；卸载器异步收尾，脚本轮询 15s 等进程消失 |
| F7 `--check-infra` 判定口径 | 可用 | `apps/backend/run_server.py:_check_infra()`：5 个渠道模块 import 自检 + `editable` 标记（PEP 610 `direct_url.json`，回退按是否在 `site-packages`）+ 冻结包要求 infra 位于 `_MEIPASS`；源码态实测 `editable: true` 且 stderr 告警，冻结后端实测 `ok: true`、5 模块 true | `editable: true` 只证明源码态可用，**不能**当发布包证据；发布证据须对冻结产物跑 `verify-release --backend-only` |
| F9 键盘可达性（打开媒体） | 可用（代码） | `components/PhotoTimeline/index.vue:183-192`（Enter/Space → `open`）、`components/ResourceBrowser/index.vue:22`（补 `@open`）、`views/CollectionDetail/index.vue:112`（补 `@card-open`） | 无组件测试基建（无 @vue/test-utils/jsdom），未补自动化键盘用例；合集/网格键盘「选中」语义仍缺（遗留） |
| F1/F2 CI 门禁 | 可用 | `.github/workflows/check.yml` 三 job：desktop `:23`、backend-contract `:80`、backend-tests `:142`；`nightly.yml` 已接 e2e | e2e 未在 windows-latest 实跑（t14 未验证）；签名需证书（未配则 warn） |

### 口径校正（同一份数据不同说法时以此为准）

| 项 | 旧口径 | 本次实测 | 证据 |
|---|---|---|---|
| SQL 迁移数量 | 151 | **79**（`apps/backend/app/shared/db/migrations/*.sql`，批 2 新增 0078/0079/0080）；dist 打包副本 75 未重建（151 = 原 76 + 75） | `ls app/shared/db/migrations/*.sql \| wc -l`；`docs/reviews/2026-12-12-audit/00-总览.md` 复核段 |
| 外键缺最左索引 | 18 列 | 基线 **21 条真缺口**（29 含 rowid 别名；84 张表），含 `resource_tags.tag_id`、`ai_index_version_*` 的 `resource_id`、`consumption_events.resource_id`、`timeline_notes.saved_view_id`；0078 补 16 + 0080 补 5，测试 `test_fk_indexes.py` 改为全库枚举断言 | `docs/reviews/2026-12-12-audit/13-batch2-f11-rerun.md`（复核枚举/EQP） |
| 后端大文件行数 | 1001 / 868 / 1279 / 853 | 审查基线（修复前）**1000 / 745 / 1255 / 773**；当前工作树 1000 / 745 / **1267** / **853** | `wc -l`：`ai/application/service.py`、`library/application/use_cases.py`、`library/infrastructure/repositories_resources.py`、`library/application/import_service.py` |
| OpenAPI 规模 | — | **222 paths**（工作树） | `python -c "from app.main import app; print(len(app.openapi()['paths']))"` |
| infra 是否「已随包发布」 | facts.md 旧文暗示已落地 | 代码与冻结后端链路已修；**新安装包未重出**，旧包缺渠道 | `docs/reviews/2026-12-12-audit/06-engineering-process.md`；`scripts/verify-release.mjs --check-infra`；`release-windows.yml` 打包前 preflight |


## 2026-12-17 功能审查与方向确认

- **图像人脸识别**：未实现（无 face detection/embedding/聚类）；现有的是 YOLOv8n 人数检测（ai/infrastructure/person_detector.py，只数人框）、Chinese-CLIP 语义向量/以图搜图、dHash、OCR/WD14/VLM 文案。人脸识别仅 P2/P3 候选（todo.md:127、image-similarity/设计.md、photo-management-next/需求.md R4）。见 docs/reviews/2026-12-17-functional-review.md。
- **游戏存档备份**：每游戏 zip 快照（手动 + 启动前自动 + 恢复前自动），存 <backup_dir>/game-saves/<resourceId>/；缺口（无保留策略、自动备份失败静默、恢复 2GB 上限用声明大小等）已列审查报告并排下一批（D-20261217-04）。
- **顶栏入口分离**（D-20261217-01）：搜索框只做资源搜索（改名「搜索资源」）；独立命令面板 Ctrl/Cmd+K 全局接管（含输入框），MVP=导航首页/11 类型、导入、设置、主题、打开 AI 入口；AI 保持独立入口。设计已定稿：docs/requirements/features/topbar-entry-separation/。
- **游戏路径选择化**（D-20261217-02）：GameSavePanel 三处路径字段改系统选择器；识别结果的存档目录/工作目录/启动项候选都有「采用」按钮；设计已定稿：docs/requirements/features/game-path-picker/。
- **漫画**（D-20261217-03）：自动刮削保持三源自动（含 18+）；低危 provider 边界缺陷与 consume_kind 漂移排下一批修复。当前无阻断级缺陷（f53a5b3 已修 VirtualGrid TDZ）。
